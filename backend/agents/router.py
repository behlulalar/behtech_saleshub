"""Ajan ekibi API'si (/api/agents) — yalnızca şirket sahibi.

- GET    /api/agents                         ajanlar: görev tanımı, mod, takvim, bütçe, bu ayki harcama, onay oranı
- PATCH  /api/agents/{key}                   mod / takvim / günlük bütçe / ayar
- GET    /api/agents/runs                    son çalışmalar (günlüğüyle)
- GET    /api/agents/alerts                  panodaki bildirimler: çalışmayan / öneri çıkarmayan ajanlar ve nedeni
- GET    /api/agents/findings                gelen kutusu (varsayılan: bekleyenler)
- POST   /api/agents/findings/{id}/approve   onayla (isteğe bağlı düzeltmeyle)
- POST   /api/agents/findings/{id}/reject    reddet (neden zorunlu)
- POST   /api/agents/{key}/reject-pending    bu ajandan bekleyenlerin hepsini reddet ("hepsini onayla" yok)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal, Optional

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from agents import inbox, runners  # noqa: F401 — runners ajanları RUNNERS'a kaydeder
from agents.budget import agent_tokens_used_this_month, daily_budget, _month_start_utc
from agents.orchestrator import RUNNERS
from agents.constants import AGENTS, FINDING_STATUSES, FINDING_TYPE_LABELS, FINDING_TYPES, RESOURCES
from agents.schedule import parse_cron
from agents.store import _dump, get_settings, load_json
from app_timezone import local_now
from config import settings
from database import AgentFinding, AgentRun, FindingEvidence, User, get_db
from roles import get_org_id, require_owner

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_CONFIG_BYTES = 20_000


class SettingsPatch(BaseModel):
    mode: Optional[Literal["off", "shadow", "on"]] = None
    schedule: Optional[str] = Field(None, max_length=60)
    daily_budget: Optional[dict[str, int]] = None
    config: Optional[dict[str, Any]] = None

    @field_validator("schedule")
    @classmethod
    def _cron(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = " ".join(v.split())
        try:
            parse_cron(v)
        except ValueError as exc:
            raise ValueError(f"Geçersiz takvim: {exc}") from None
        return v

    @field_validator("daily_budget")
    @classmethod
    def _budget(cls, v: Optional[dict[str, int]]) -> Optional[dict[str, int]]:
        if v is None:
            return v
        unknown = set(v) - set(RESOURCES)
        if unknown:
            raise ValueError(f"Bilinmeyen kaynak: {', '.join(sorted(unknown))}")
        if any(n < 0 or n > 1000 for n in v.values()):
            raise ValueError("Günlük sınır 0–1000 arası olmalı")
        return v


class ApproveIn(BaseModel):
    edits: Optional[dict[str, Any]] = None
    note: str = Field("", max_length=2000)


class BulkIn(BaseModel):
    action: str
    ids: list[int] = Field(..., min_length=1, max_length=100)
    reason: str = ""
    note: str = Field("", max_length=2000)


class ScanIn(BaseModel):
    sector: str = Field(..., min_length=1, max_length=80)
    city: str = Field(..., min_length=1, max_length=60)
    district: str = Field("", max_length=60)


class RemoveIn(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=50)


class RejectIn(BaseModel):
    reason: str
    note: str = Field("", max_length=2000)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def _run_out(r: AgentRun, with_log: bool = False) -> dict:
    out = {
        "id": r.id,
        "agent_key": r.agent_key,
        "mode": r.mode,
        "status": r.status,
        "started_at": _iso(r.started_at),
        "finished_at": _iso(r.finished_at),
        "spent": load_json(r.spent_json, {}),
        "findings_created": r.findings_created or 0,
        "findings_skipped_duplicate": r.findings_skipped_duplicate or 0,
        "error_code": r.error_code,
    }
    if with_log:
        out["log"] = load_json(r.log_json, [])
    return out


def _finding_out(f: AgentFinding, evidence: list[FindingEvidence]) -> dict:
    return {
        "id": f.id,
        "agent_key": f.agent_key,
        "agent_label": AGENTS.get(f.agent_key, {}).get("label", f.agent_key),
        "run_id": f.run_id,
        "type": f.type,
        "type_label": FINDING_TYPE_LABELS.get(f.type, f.type),
        "status": f.status,
        "title": f.title,
        "summary": f.summary,
        "payload": load_json(f.payload_json, {}),
        "editable_fields": list(inbox.EDITABLE.get(f.type, ())),
        "confidence": f.confidence,
        "lead_id": f.lead_id,
        "decision_reason": f.decision_reason,
        "decision_note": f.decision_note,
        "decided_at": _iso(f.decided_at),
        "effect_ref": f.effect_ref,
        "expires_at": _iso(f.expires_at),
        "created_at": _iso(f.created_at),
        "evidence": [
            {
                "field": e.field,
                "source_kind": e.source_kind,
                "source_url": e.source_url,
                "quote": e.quote,
                "verified": bool(e.verified_by_code),
                "fetched_at": _iso(e.fetched_at),
            }
            for e in evidence
        ],
    }


def _findings_out(db: Session, rows: list[AgentFinding]) -> list[dict]:
    ids = [f.id for f in rows]
    by_finding: dict[int, list[FindingEvidence]] = {i: [] for i in ids}
    if ids:
        for e in db.query(FindingEvidence).filter(FindingEvidence.finding_id.in_(ids)).order_by(FindingEvidence.id):
            by_finding[e.finding_id].append(e)
    return [_finding_out(f, by_finding[f.id]) for f in rows]


def _agent_out(db: Session, org_id: int, key: str) -> dict:
    row = get_settings(db, org_id, key)
    spec = AGENTS[key]
    month_runs = (
        db.query(AgentRun)
        .filter(AgentRun.organization_id == org_id, AgentRun.agent_key == key,
                AgentRun.started_at >= _month_start_utc(local_now().date()))
        .all()
    )
    month_spent: dict[str, int] = {}
    for r in month_runs:
        for k, v in load_json(r.spent_json, {}).items():
            month_spent[k] = month_spent.get(k, 0) + int(v or 0)
    since = datetime.utcnow() - timedelta(days=30)
    decided = dict(
        db.query(AgentFinding.status, func.count(AgentFinding.id))
        .filter(AgentFinding.organization_id == org_id, AgentFinding.agent_key == key,
                AgentFinding.decided_at >= since)
        .group_by(AgentFinding.status)
        .all()
    )
    approved = decided.get("approved", 0) + decided.get("edited", 0)
    total_decided = approved + decided.get("rejected", 0)
    pending = (
        db.query(func.count(AgentFinding.id))
        .filter(AgentFinding.organization_id == org_id, AgentFinding.agent_key == key, AgentFinding.status == "new")
        .scalar()
    )
    last = (
        db.query(AgentRun)
        .filter(AgentRun.organization_id == org_id, AgentRun.agent_key == key)
        .order_by(AgentRun.started_at.desc(), AgentRun.id.desc())
        .first()
    )
    today = daily_budget(db, org_id, key)
    return {
        "key": key,
        "label": spec["label"],
        "description": spec["description"],
        "implemented": key in RUNNERS,
        "mode": row.mode,
        "schedule": row.schedule,
        "config": load_json(row.config_json, {}),
        "daily_budget": load_json(row.daily_budget_json, {}),
        "today": {res: {"limit": b.limit, "used": b.used_today} for res, b in today.items()},
        "month_spent": month_spent,
        "pending": int(pending or 0),
        "approval_rate_30d": round(approved / total_decided, 2) if total_decided else None,
        "decided_30d": total_decided,
        "last_run": _run_out(last) if last else None,
    }


@router.get("")
def list_agents(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org_id = get_org_id(user)
    agents = [_agent_out(db, org_id, key) for key in AGENTS]
    db.commit()  # varsayılan ayar satırları ilk açılışta oluşur
    used = agent_tokens_used_this_month(db, org_id)
    return {
        "agents": agents,
        "tokens": {"used": used, "quota": settings.agent_monthly_token_quota},
        "reject_reasons": [{"id": k, "label": v} for k, v in inbox.REJECT_REASONS.items()],
    }


@router.patch("/{agent_key}")
def patch_agent(agent_key: str, data: SettingsPatch, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    if agent_key not in AGENTS:
        raise HTTPException(status_code=404, detail="Ajan bulunamadı")
    org_id = get_org_id(user)
    row = get_settings(db, org_id, agent_key)
    if data.mode is not None:
        if data.mode != "off" and agent_key not in RUNNERS:
            raise HTTPException(status_code=400, detail="Bu ajan henüz yazılmadı; açılamaz")
        row.mode = data.mode
    if data.schedule is not None:
        row.schedule = data.schedule
    if data.daily_budget is not None:
        current = load_json(row.daily_budget_json, {})
        current.update(data.daily_budget)
        row.daily_budget_json = _dump(current)
    if data.config is not None:
        config = data.config
        if agent_key == "lead_hunter":
            from agents.lead_hunter import validate_config

            try:
                config = validate_config(db, org_id, config)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from None
        elif agent_key == "sales_follower":
            from agents.sales_follower import validate_config as validate_follower

            try:
                config = validate_follower(config)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from None
        elif agent_key == "marketing_drafter":
            from agents.marketing_drafter import validate_config as validate_marketing

            try:
                config = validate_marketing(config)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from None
        raw = _dump(config)
        if len(raw.encode()) > MAX_CONFIG_BYTES:
            raise HTTPException(status_code=400, detail="Ayar çok büyük")
        row.config_json = raw
    db.commit()
    return _agent_out(db, org_id, agent_key)


@router.get("/runs")
def list_runs(
    agent_key: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_owner),
):
    q = db.query(AgentRun).filter(AgentRun.organization_id == get_org_id(user))
    if agent_key:
        q = q.filter(AgentRun.agent_key == agent_key)
    rows = q.order_by(AgentRun.started_at.desc(), AgentRun.id.desc()).limit(limit).all()
    return [_run_out(r, with_log=True) for r in rows]


@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    from agents.alerts import agent_alerts

    return {"alerts": agent_alerts(db, get_org_id(user))}


@router.get("/findings")
def list_findings(
    status: str = Query("new"),
    agent_key: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(require_owner),
):
    statuses = [s for s in status.split(",") if s]
    if not statuses or any(s not in FINDING_STATUSES for s in statuses):
        raise HTTPException(status_code=400, detail="Geçersiz durum")
    if type and type not in FINDING_TYPES:
        raise HTTPException(status_code=400, detail="Geçersiz bulgu türü")
    org_id = get_org_id(user)
    q = db.query(AgentFinding).filter(AgentFinding.organization_id == org_id, AgentFinding.status.in_(statuses))
    if agent_key:
        q = q.filter(AgentFinding.agent_key == agent_key)
    if type:
        q = q.filter(AgentFinding.type == type)
    rows = q.order_by(AgentFinding.created_at.desc(), AgentFinding.id.desc()).limit(limit).all()
    return _findings_out(db, rows)


@router.post("/findings/{finding_id}/approve")
def approve_finding(finding_id: int, data: ApproveIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    f = inbox.approve(db, user, get_org_id(user), finding_id, data.edits, data.note)
    return _findings_out(db, [f])[0]


@router.post("/findings/{finding_id}/reject")
def reject_finding(finding_id: int, data: RejectIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    f = inbox.reject(db, user, get_org_id(user), finding_id, data.reason, data.note)
    return _findings_out(db, [f])[0]


@router.post("/findings/bulk")
def bulk_findings(data: BulkIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    return inbox.bulk_decide(db, user, get_org_id(user), data.action, data.ids, data.reason, data.note)


@router.post("/findings/remove-archived")
def remove_archived(data: RemoveIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    return {"removed": inbox.remove_from_archive(db, user, get_org_id(user), data.ids)}


@router.post("/{agent_key}/reject-pending")
def reject_pending(agent_key: str, data: RejectIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    count = inbox.reject_all_from_agent(db, user, get_org_id(user), agent_key, data.reason, data.note)
    return {"rejected": count}


@router.post("/lead_hunter/scan")
def scan_segment_now(data: ScanIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    """Sahibin seçtiği tek hedefi hemen tarar; sonuç gelen kutusuna düşer. Mod kapalıysa da çalışır (gölge gibi)."""
    from agents.lead_hunter import clean_segment, scan_block_reason, segment_key
    from agents.orchestrator import run_agent

    org_id = get_org_id(user)
    config = load_json(get_settings(db, org_id, "lead_hunter").config_json, {})
    wanted = segment_key({"sector": data.sector, "city": data.city, "district": data.district})
    seg = None
    for raw in config.get("segments") or []:
        try:
            cand = clean_segment(raw)
        except ValueError:
            continue
        if segment_key(cand) == wanted:
            seg = cand
            break
    if seg is None:
        raise HTTPException(status_code=404, detail="Hedef bulunamadı; önce hedefleri kaydedin")
    reason = scan_block_reason(db, org_id, seg)
    if reason:
        raise HTTPException(status_code=409, detail=reason)
    try:
        run = run_agent(db, org_id, "lead_hunter", force=True, options={"only_segment": wanted})
    except OSError:
        logger.exception("agent lock unavailable")
        raise HTTPException(status_code=503, detail="Ajan kilidi açılamadı; tarama başlatılamadı. Lütfen bize bildirin.") from None
    return _run_out(run, with_log=True)
