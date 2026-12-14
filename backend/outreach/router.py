"""Gönderim API'si (/api/outreach) — yalnızca şirket sahibi.

- GET   /api/outreach            ayarlar, bugünün kuyruğu, sayaçlar
- PATCH /api/outreach            mod ve ayarlar (doğrulamalı)
- POST  /api/outreach/prepare    bugünün partisini hazırla (planlandı)
- POST  /api/outreach/approve    planlıları onayla (ids yoksa bugünün hepsi)
- POST  /api/outreach/cancel     planlı/onaylı mesajları iptal et
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app_timezone import local_today
from database import Lead, OutreachMessage, User, get_db
from outreach import planner
from outreach.config import DEFAULTS, MODES
from roles import get_org_id, require_owner

router = APIRouter()


class SettingsPatch(BaseModel):
    mode: Optional[Literal["off", "dry", "on"]] = None
    config: Optional[dict[str, Any]] = None


class IdsIn(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=200)


class ApproveIn(BaseModel):
    ids: Optional[list[int]] = Field(None, max_length=200)


def _msg_out(m: OutreachMessage, lead_name: str) -> dict[str, Any]:
    return {
        "id": m.id, "lead_id": m.lead_id, "lead_name": lead_name, "phone": m.phone, "body": m.body,
        "variant": m.variant, "status": m.status, "scheduled_at": m.scheduled_at.isoformat() if m.scheduled_at else None,
        "sent_at": m.sent_at.isoformat() if m.sent_at else None, "error": m.error,
    }


@router.get("")
def overview(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org = get_org_id(user)
    row, cfg = planner.get_settings(db, org)
    today = local_today()
    rows = (
        db.query(OutreachMessage, Lead.isletme_adi)
        .join(Lead, Lead.id == OutreachMessage.lead_id)
        .filter(OutreachMessage.organization_id == org, OutreachMessage.batch_date == today.isoformat())
        .order_by(OutreachMessage.scheduled_at.asc(), OutreachMessage.id.asc())
        .all()
    )
    counts = dict(
        db.query(OutreachMessage.status, func.count())
        .filter(OutreachMessage.organization_id == org, OutreachMessage.batch_date == today.isoformat())
        .group_by(OutreachMessage.status)
        .all()
    )
    return {
        "mode": row.mode if row else "off",
        "config": cfg,
        "defaults": DEFAULTS,
        "today_cap": planner.effective_cap(cfg, today),
        "counts": counts,
        "queue": [_msg_out(m, name) for m, name in rows],
    }


@router.patch("")
def update_settings(body: SettingsPatch, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org = get_org_id(user)
    if body.mode is not None and body.mode not in MODES:
        raise HTTPException(status_code=400, detail="Geçersiz mod")
    try:
        planner.save_settings(db, org, mode=body.mode, config=body.config)
    except (ValueError, TypeError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return overview(db, user)


def _require_enabled(db: Session, org: int) -> None:
    row, _ = planner.get_settings(db, org)
    if not row or row.mode == "off":
        raise HTTPException(status_code=400, detail="Gönderim kapalı; önce modu açın")


@router.post("/prepare")
def prepare(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org = get_org_id(user)
    _require_enabled(db, org)
    return planner.prepare_batch(db, org)


@router.post("/approve")
def approve(body: ApproveIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org = get_org_id(user)
    _require_enabled(db, org)
    return planner.approve(db, org, body.ids)


@router.post("/cancel")
def cancel(body: IdsIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    return {"cancelled": planner.cancel(db, get_org_id(user), body.ids)}
