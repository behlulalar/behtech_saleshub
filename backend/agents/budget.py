"""Ajan bütçesi (ajan tasarımı §7).

- Ayrı aylık jeton havuzu: `settings.agent_monthly_token_quota` (asistanın 400k havuzundan bağımsız).
  Biterse yalnızca ajanlar durur; asistan ve sabah e-postası etkilenmez.
- Kaynak başına günlük sınır (places, tavily, model_calls). Aylık hak tanımlıysa günlük sınır
  `min(günlük sınır, kalan aylık hak / kalan gün)` olur: ay sonuna doğru hak birikirse sınır kendiliğinden artar.
- Harcama `agent_runs.spent_json`'dan toplanır; ayrı sayaç tablosu yok.
"""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from agents.constants import AGENTS, RESOURCES
from agents.store import get_settings, load_json
from app_timezone import APP_TZ, local_now
from config import settings
from database import AgentRun


def _to_utc_naive(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _utc_bounds_for_local_day(day: date) -> tuple[datetime, datetime]:
    """Yerel (İstanbul) günün UTC sınırları; agent_runs.started_at UTC tutulur."""
    start_local = datetime(day.year, day.month, day.day, tzinfo=APP_TZ)
    return _to_utc_naive(start_local), _to_utc_naive(start_local + timedelta(days=1))


def _month_start_utc(day: date) -> datetime:
    return _to_utc_naive(datetime(day.year, day.month, 1, tzinfo=APP_TZ))


def _sum_spent(runs: list[AgentRun], key: str) -> int:
    return sum(int(load_json(r.spent_json, {}).get(key, 0) or 0) for r in runs)


def _is_manual_run(run: AgentRun) -> bool:
    """Sahibin "Şimdi tara"sı: ajan günlüğüne "Elle başlatıldı" yazar (ayrı sütun yok, şema değişmez)."""
    return "Elle başlatıldı" in (run.log_json or "")


def _runs_since(db: Session, org_id: int, since: datetime, agent_key: Optional[str] = None) -> list[AgentRun]:
    q = db.query(AgentRun).filter(AgentRun.organization_id == org_id, AgentRun.started_at >= since)
    if agent_key:
        q = q.filter(AgentRun.agent_key == agent_key)
    return q.all()


def agent_tokens_used_this_month(db: Session, org_id: int, today: Optional[date] = None) -> int:
    today = today or local_now().date()
    return _sum_spent(_runs_since(db, org_id, _month_start_utc(today)), "tokens")


def token_quota_remaining(db: Session, org_id: int, today: Optional[date] = None) -> int:
    return max(0, settings.agent_monthly_token_quota - agent_tokens_used_this_month(db, org_id, today))


@dataclass
class ResourceBudget:
    limit: int  # bugünkü sınır
    used_today: int

    @property
    def remaining(self) -> int:
        return max(0, self.limit - self.used_today)


def daily_budget(
    db: Session, org_id: int, agent_key: str, today: Optional[date] = None, manual: bool = False
) -> dict[str, ResourceBudget]:
    """manual=True (sahibin "Şimdi tara"sı): ayın kalanı günlere bölünmez; yalnızca günlük sınır ve aylık kalan geçerlidir."""
    today = today or local_now().date()
    row = get_settings(db, org_id, agent_key)
    daily = load_json(row.daily_budget_json, {}) or {}
    monthly = (AGENTS.get(agent_key) or {}).get("monthly_budget", {})
    day_start, day_end = _utc_bounds_for_local_day(today)
    runs_today = [r for r in _runs_since(db, org_id, day_start, agent_key) if r.started_at < day_end]
    runs_month = _runs_since(db, org_id, _month_start_utc(today), agent_key)
    # Zamanlanmış çalışmanın günlük payı, elle taramalardan etkilenmez (aylık toplam yine ikisini de sayar).
    counted_today = runs_today if manual else [r for r in runs_today if not _is_manual_run(r)]
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_left = days_in_month - today.day + 1

    out: dict[str, ResourceBudget] = {}
    for res in RESOURCES:
        limit = int(daily.get(res, 0) or 0)
        if res in monthly and limit > 0:
            used_before_today = _sum_spent(runs_month, res) - _sum_spent(runs_today, res)
            month_left = max(0, int(monthly[res]) - used_before_today)
            # Haftalık ajanlar ayın kalanını güne bölmez; yalnızca aylık kalanla sınırlanır
            per_run = (AGENTS.get(agent_key) or {}).get("budget_per_run")
            limit = min(limit, month_left if (per_run or manual) else math.ceil(month_left / days_left))
        out[res] = ResourceBudget(limit=limit, used_today=_sum_spent(counted_today, res))
    return out


def budget_block_reason(
    db: Session, org_id: int, agent_key: str, today: Optional[date] = None, manual: bool = False
) -> str | None:
    """Ajan başlamadan: bütçe yetmiyorsa nedeni (Türkçe), yetiyorsa None."""
    if token_quota_remaining(db, org_id, today) <= 0:
        return "Ajanların aylık jeton hakkı doldu"
    for res, b in daily_budget(db, org_id, agent_key, today, manual).items():
        if b.limit > 0 and b.remaining <= 0:
            return f"Bugünkü {res} hakkı doldu"
    return None
