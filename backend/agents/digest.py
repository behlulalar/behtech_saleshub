"""Sabah e-postasının ajan bölümü (ajan tasarımı §8, adım 6).

Son 24 saatteki çalışmalar, onay bekleyen öneriler ve bu ayki harcama. Gölge moddaki ajan tek satırla ve
"(gölge mod, deneme)" notuyla yazılır; aday listesi e-postaya dökülmez, karar gelen kutusunda verilir.
Kapalı ve bekleyen önerisi olmayan ajanlar yazılmaz. Bölüm salt okunurdur: hiçbir satırı değiştirmez.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from agents.budget import _month_start_utc, agent_tokens_used_this_month
from agents.constants import AGENTS, FINDING_TYPE_LABELS
from agents.store import get_settings, load_json
from app_timezone import local_now
from config import settings
from database import AgentFinding, AgentRun

WINDOW_HOURS = 24
FAILED_STATUSES = ("failed",)


def _num(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _type_counts(rows: list[AgentFinding]) -> str:
    counts: dict[str, int] = {}
    for f in rows:
        counts[f.type] = counts.get(f.type, 0) + 1
    parts = []
    for t, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        label = FINDING_TYPE_LABELS.get(t, t).lower()
        parts.append(f"{n} {label}")
    return ", ".join(parts)


def _agent_line(db: Session, org_id: int, key: str, since: datetime) -> Optional[str]:
    row = get_settings(db, org_id, key)
    pending = (
        db.query(func.count(AgentFinding.id))
        .filter(AgentFinding.organization_id == org_id, AgentFinding.agent_key == key,
                AgentFinding.status == "new")
        .scalar()
        or 0
    )
    if row.mode == "off" and not pending:
        return None

    label = AGENTS[key]["label"]
    if row.mode == "shadow":
        label += " (gölge mod, deneme)"

    runs = (
        db.query(AgentRun)
        .filter(AgentRun.organization_id == org_id, AgentRun.agent_key == key,
                AgentRun.started_at >= since, AgentRun.status != "skipped_locked")
        .all()
    )
    fresh = (
        db.query(AgentFinding)
        .filter(AgentFinding.organization_id == org_id, AgentFinding.agent_key == key,
                AgentFinding.created_at >= since)
        .all()
    )

    if not runs:
        what = "son 24 saatte çalışmadı"
    elif any(r.status == "skipped_budget" for r in runs) and not fresh:
        what = "bütçe doldu, çalışmadı"
    elif all(r.status in FAILED_STATUSES for r in runs):
        what = "çalışma başarısız oldu, günlüğe bakılmalı"
    elif fresh:
        verified = sum(1 for f in fresh if f.confidence == "verified")
        what = f"{_type_counts(fresh)} yeni"
        if verified:
            what += ", hepsi doğrulandı" if verified == len(fresh) else f", {verified} doğrulandı"
    else:
        what = "çalıştı, yeni öneri yok"
    return f"  • {label}: {what}. Onay bekleyen: {pending}."


def format_agent_digest_lines(db: Session, org_id: int, now: Optional[datetime] = None) -> list[str]:
    """Sabah e-postası için ajan bölümü. Gösterilecek ajan yoksa boş liste."""
    from lead_discovery import get_usage_summary

    now = now or datetime.utcnow()
    since = now - timedelta(hours=WINDOW_HOURS)
    agent_lines = [line for key in AGENTS if (line := _agent_line(db, org_id, key, since))]
    if not agent_lines:
        return []

    pending_total = (
        db.query(func.count(AgentFinding.id))
        .filter(AgentFinding.organization_id == org_id, AgentFinding.status == "new")
        .scalar()
        or 0
    )

    today = local_now().date()
    month_runs = (
        db.query(AgentRun)
        .filter(AgentRun.organization_id == org_id, AgentRun.started_at >= _month_start_utc(today))
        .all()
    )
    agent_places = sum(int(load_json(r.spent_json, {}).get("places", 0) or 0) for r in month_runs)
    agent_tavily = sum(int(load_json(r.spent_json, {}).get("tavily", 0) or 0) for r in month_runs)
    places = get_usage_summary(db, org_id)
    budget = f"Places {_num(places['used'])}/{_num(places['free_quota'])} (ajanlar {agent_places})"
    if agent_tavily:
        budget += f", Tavily {agent_tavily}"
    tokens = agent_tokens_used_this_month(db, org_id, today)
    budget += f", ajan jetonu {_num(tokens)}/{_num(settings.agent_monthly_token_quota)}"

    return [
        "",
        "Ajanlar (son 24 saat):",
        *agent_lines,
        f"  • Bu ay: {budget}.",
        f"Gelen kutusunda onay bekleyen: {pending_total} → Asistan › Ajanlar",
    ]
