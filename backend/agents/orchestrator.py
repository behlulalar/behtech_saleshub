"""Orkestratör (ajan tasarımı §3, §7): ajanı çalıştıran kod. Ajanın içini bilmez.

Sıra: mod kontrolü → kilit (aynı anda tek ajan) → eskimiş bulguları kapat → bütçe kontrolü →
çalışma kaydı → ajanın `run(ctx)`'i → sonuç kaydı.

- Bütçe yetmiyorsa ajan hiç başlamaz; çalışma `skipped_budget` olarak kaydedilir.
- Kilit alınamazsa (başka ajan çalışıyor) `skipped_locked` kaydedilir; sonraki takvimde yeniden denenir.
- Ajan CRM'e yazamaz: tek çıktısı `ctx.add_finding(...)` ile gelen kutusudur.
- Model çağrıları ajanın kendi jeton havuzundan düşülür (`ctx.spend("tokens", n)`), asistanınkinden değil.
"""

from __future__ import annotations

import fcntl
import grp
import logging
import os
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Callable, Iterator, Optional

from sqlalchemy.orm import Session

from agents.budget import ResourceBudget, budget_block_reason, daily_budget, token_quota_remaining
from agents.constants import AGENTS, STALE_RUN_HOURS
from agents.store import EvidenceIn, _dump, expire_stale_findings, get_settings, load_json, record_finding
from config import settings
from database import AgentFinding, AgentRun

logger = logging.getLogger("behtech.agents")

MAX_LOG_LINES = 200


class BudgetExhausted(Exception):
    """Çalışma sırasında bir kaynağın hakkı bitti: ajan durur, çalışma `partial` sayılır."""


class ServiceAbort(Exception):
    """Dış servis kota/anahtar hatası: o servisi kullanan ajanlar o gün durur."""

    def __init__(self, service: str, message: str = ""):
        super().__init__(message or service)
        self.service = service


class AgentContext:
    """Ajanın orkestratörden aldığı tek arayüz."""

    def __init__(self, db: Session, run: AgentRun, budgets: dict[str, ResourceBudget], config: dict):
        self.db = db
        self.run = run
        self.org_id = run.organization_id
        self.agent_key = run.agent_key
        self.mode = run.mode
        self.config = config
        self._budgets = budgets
        self._spent: dict[str, int] = {}
        self._log: list[dict] = []
        self.partial = False

    # Bütçe
    def remaining(self, resource: str) -> int:
        if resource == "tokens":
            return token_quota_remaining(self.db, self.org_id) - self._spent.get("tokens", 0)
        b = self._budgets.get(resource)
        if b is None or b.limit <= 0:
            return 0
        return b.remaining - self._spent.get(resource, 0)

    def can_spend(self, resource: str, amount: int = 1) -> bool:
        return self.remaining(resource) >= amount

    def require(self, resource: str, amount: int = 1) -> None:
        """Harcamadan önce çağrılır; hak yoksa BudgetExhausted."""
        if not self.can_spend(resource, amount):
            raise BudgetExhausted(resource)

    def spend(self, resource: str, amount: int = 1) -> None:
        self._spent[resource] = self._spent.get(resource, 0) + max(0, int(amount))
        self.run.spent_json = _dump(self._spent)

    # Günlük (sahibe gösterilebilir Türkçe)
    def log(self, message: str, **data) -> None:
        if len(self._log) < MAX_LOG_LINES:
            self._log.append({"at": datetime.utcnow().isoformat(timespec="seconds"), "msg": message, **data})
            self.run.log_json = _dump(self._log)

    # Tek çıktı kanalı
    def add_finding(self, **kwargs) -> Optional[AgentFinding]:
        return record_finding(self.db, org_id=self.org_id, agent_key=self.agent_key, run=self.run, **kwargs)


Runner = Callable[[AgentContext], None]
RUNNERS: dict[str, Runner] = {}


def register(agent_key: str) -> Callable[[Runner], Runner]:
    if agent_key not in AGENTS:
        raise ValueError(f"Bilinmeyen ajan: {agent_key}")

    def deco(fn: Runner) -> Runner:
        RUNNERS[agent_key] = fn
        return fn

    return deco


def _share_lock(fd: int) -> None:
    """Zamanlayıcı (root) ile uygulama (servis kullanıcısı) aynı kilidi kullanır: dosya yalnız servis grubuna açılır."""
    try:
        gid = grp.getgrnam(settings.agent_lock_group).gr_gid if settings.agent_lock_group else None
    except KeyError:
        gid = None  # geliştirme makinesinde grup yok
    if gid is None:
        return
    try:
        if os.geteuid() == 0:
            os.fchown(fd, -1, gid)
        if os.fstat(fd).st_gid == gid:
            os.fchmod(fd, 0o660)
    except PermissionError:
        pass


@contextmanager
def agent_lock(path: Optional[str] = None) -> Iterator[bool]:
    """Sunucu genelinde tek ajan: dosya kilidi (bloklamadan). Alınamazsa False verir."""
    path = path or settings.agent_lock_path
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        _share_lock(fd)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def close_stale_runs(db: Session, org_id: int, now: Optional[datetime] = None) -> int:
    """Süreç çöktüyse "running" kalan çalışmaları kapatır."""
    now = now or datetime.utcnow()
    return (
        db.query(AgentRun)
        .filter(
            AgentRun.organization_id == org_id,
            AgentRun.status == "running",
            AgentRun.started_at < now - timedelta(hours=STALE_RUN_HOURS),
        )
        .update({AgentRun.status: "failed", AgentRun.error_code: "stale", AgentRun.finished_at: now},
                synchronize_session=False)
    )


def _aborted_services_today(db: Session, org_id: int) -> set[str]:
    since = datetime.utcnow() - timedelta(hours=24)
    rows = (
        db.query(AgentRun.error_code)
        .filter(AgentRun.organization_id == org_id, AgentRun.started_at >= since,
                AgentRun.error_code.like("service_abort:%"))
        .all()
    )
    return {code.split(":", 1)[1] for (code,) in rows if code}


def _record_skip(db: Session, org_id: int, agent_key: str, mode: str, status: str, reason: str) -> AgentRun:
    now = datetime.utcnow()
    run = AgentRun(organization_id=org_id, agent_key=agent_key, mode=mode, status=status,
                   started_at=now, finished_at=now, log_json=_dump([{"msg": reason}]))
    db.add(run)
    db.commit()
    logger.info("agent %s org=%s %s: %s", agent_key, org_id, status, reason)
    return run


def run_agent(
    db: Session, org_id: int, agent_key: str, *, force: bool = False, options: Optional[dict] = None
) -> Optional[AgentRun]:
    """Ajanı bir kez çalıştırır. Mod `off` ise (force değilse) hiçbir şey yapmaz, None döner.

    `options` yalnız bu çalışmanın ayarına eklenir (ör. elle başlatılan tek hedef); kayıtlı ayar değişmez.
    """
    row = get_settings(db, org_id, agent_key)
    db.commit()
    if row.mode == "off" and not force:
        return None
    mode = row.mode if row.mode != "off" else "shadow"
    runner = RUNNERS.get(agent_key)
    if runner is None:
        return _record_skip(db, org_id, agent_key, mode, "failed", "Bu ajan henüz yazılmadı")

    with agent_lock() as locked:
        if not locked:
            return _record_skip(db, org_id, agent_key, mode, "skipped_locked", "Başka bir ajan çalışıyor")

        close_stale_runs(db, org_id)
        expire_stale_findings(db, org_id)
        db.commit()

        manual = bool((options or {}).get("only_segment"))  # sahibin "Şimdi tara"sı
        reason = budget_block_reason(db, org_id, agent_key, manual=manual)
        budgets = daily_budget(db, org_id, agent_key, manual=manual)
        if reason is None:
            needed = {res for res, b in budgets.items() if b.limit > 0}
            blocked = needed & _aborted_services_today(db, org_id)
            if blocked:
                reason = f"{', '.join(sorted(blocked))} servisi bugün hata verdi"
        if reason:
            return _record_skip(db, org_id, agent_key, mode, "skipped_budget", reason)

        run = AgentRun(organization_id=org_id, agent_key=agent_key, mode=mode, status="running")
        db.add(run)
        db.commit()
        ctx = AgentContext(db, run, budgets, {**load_json(row.config_json, {}), **(options or {})})
        try:
            runner(ctx)
            run.status = "partial" if ctx.partial else "success"
        except BudgetExhausted as exc:
            ctx.log(f"Hak bitti: {exc}")
            run.status = "partial"
        except ServiceAbort as exc:
            ctx.log(f"{exc.service} servisi hata verdi; bugün bu servisi kullanan ajanlar durdu")
            run.status = "failed"
            run.error_code = f"service_abort:{exc.service}"[:50]
        except Exception as exc:  # noqa: BLE001 — ajan hatası orkestratörü düşürmesin
            db.rollback()
            run = db.get(AgentRun, run.id)
            logger.exception("agent %s org=%s failed", agent_key, org_id)
            run.status = "failed"
            run.error_code = type(exc).__name__[:50]
        run.finished_at = datetime.utcnow()
        db.commit()
        return run


def due_agents(db: Session, org_id: int, now_local: datetime, window_minutes: int = 15) -> list[str]:
    """Takvimi son `window_minutes` içinde tetiklenmiş ve o tetiklemeden beri çalışmamış ajanlar."""
    from agents.schedule import last_fire_within
    from app_timezone import APP_TZ
    from datetime import timezone

    out = []
    for key in AGENTS:
        row = get_settings(db, org_id, key)
        if row.mode == "off" or not row.schedule:
            continue
        try:
            fired = last_fire_within(row.schedule, now_local, window_minutes)
        except ValueError:
            logger.warning("agent %s org=%s invalid schedule %r", key, org_id, row.schedule)
            continue
        if fired is None:
            continue
        fired_utc = fired.replace(tzinfo=APP_TZ).astimezone(timezone.utc).replace(tzinfo=None)
        already = (
            db.query(AgentRun.id)
            .filter(AgentRun.organization_id == org_id, AgentRun.agent_key == key,
                    AgentRun.started_at >= fired_utc, AgentRun.status != "skipped_locked")
            .first()
        )
        if not already:
            out.append(key)
    db.commit()
    return out
