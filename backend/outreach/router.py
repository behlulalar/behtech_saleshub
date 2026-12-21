"""Gönderim API'si (/api/outreach) — yalnızca şirket sahibi.

- GET   /api/outreach            ayarlar, bugünün kuyruğu, sayaçlar
- PATCH /api/outreach            mod ve ayarlar (doğrulamalı)
- GET   /api/outreach/replies    bildirim çanı: demo isteyenler ve yeni yazanlar
- POST  /api/outreach/prepare    bugünün partisini hazırla (planlandı)
- POST  /api/outreach/approve    planlıları onayla (ids yoksa bugünün hepsi)
- POST  /api/outreach/cancel     planlı/onaylı mesajları iptal et
"""

from __future__ import annotations

from typing import Any, Literal, Optional

import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app_timezone import local_today
from database import Lead, OutreachMessage, User, get_db
from config import settings
from outreach import feed, inbound, planner
from outreach.config import DEFAULTS, MODES
from outreach.evolution import EvolutionClient, EvolutionError, EvolutionNotConfigured
from roles import get_org_id, require_owner

router = APIRouter()


class SettingsPatch(BaseModel):
    mode: Optional[Literal["off", "dry", "on"]] = None
    config: Optional[dict[str, Any]] = None


class IdsIn(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=200)


class ApproveIn(BaseModel):
    ids: Optional[list[int]] = Field(None, max_length=200)


def _msg_out(m: OutreachMessage, lead_name: str, reply: Optional[str]) -> dict[str, Any]:
    return {
        "reply": reply,  # demo | real | auto | None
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
    kinds = feed.reply_kinds(db, org)
    # Otomatik yanıt "cevap geldi" sayılmaz (eski kayıtların durumu "replied" kalmış olabilir)
    autos = sum(m.status == "replied" and kinds.get(m.lead_id) == "auto" for m, _ in rows)
    if autos:
        counts["replied"] -= autos
        counts["sent"] = counts.get("sent", 0) + autos
    return {
        "mode": row.mode if row else "off",
        "config": cfg,
        "defaults": DEFAULTS,
        "today_cap": planner.effective_cap(cfg, today),
        "counts": counts,
        "eligible_count": len(planner.eligible_leads(db, org, cfg, limit=1000)),
        "queue": [_msg_out(m, name, kinds.get(m.lead_id) if m.sent_at else None) for m, name in rows],
        "totals": feed.totals(db, org, kinds),
        "log": feed.build_log(db, org, today),
        "next_batch": feed.next_batch_preview(db, org, cfg, today),
    }


@router.get("/replies")
def replies(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    return {"items": feed.waiting_replies(db, get_org_id(user))}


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


def _client() -> EvolutionClient:
    try:
        return EvolutionClient()
    except EvolutionNotConfigured:
        raise HTTPException(status_code=503, detail="WhatsApp bağlantısı sunucuda tanımlı değil") from None


@router.get("/connection")
def connection(user: User = Depends(require_owner)):
    """WhatsApp numarasının bağlantı durumu: open | connecting | close | unknown."""
    try:
        return {"configured": True, "state": _client().connection_state()}
    except HTTPException:
        return {"configured": False, "state": "unknown"}
    except EvolutionError as exc:
        return {"configured": True, "state": "unknown", "error": str(exc)[:200]}


@router.post("/connection/qr")
def connection_qr(user: User = Depends(require_owner)):
    """Yeni eşleştirme QR'ı. Numara bağlıysa QR dönmez."""
    client = _client()
    try:
        state = client.connection_state()
        if state == "open":
            return {"state": "open", "qr": None, "pairing_code": None}
        return {"state": state, **client.connect_qr()}
    except EvolutionError as exc:
        raise HTTPException(status_code=502, detail=f"Evolution: {str(exc)[:160]}") from None


@router.post("/connection/logout")
def connection_logout(user: User = Depends(require_owner)):
    """Numaranın SalesHub oturumunu kapatır (telefonda 'bağlı cihaz' listesinden düşer)."""
    try:
        _client().logout()
    except EvolutionError as exc:
        raise HTTPException(status_code=502, detail=f"Evolution: {str(exc)[:160]}") from None
    return {"state": "close"}


@router.post("/webhook/{secret}")
async def webhook(secret: str, request: Request, db: Session = Depends(get_db)):
    """Evolution'dan gelen olaylar. Kimlik doğrulama: adresteki gizli anahtar. Hata durumunda bile 200 döner
    (Evolution tekrar denemesin); tanınmayan içerik yok sayılır."""
    expected = settings.outreach_webhook_secret
    if not expected or not hmac.compare_digest(secret, expected):
        raise HTTPException(status_code=404, detail="Not found")
    try:
        payload = await request.json()
        try:
            resolver = EvolutionClient().phone_for_lid
        except EvolutionNotConfigured:
            resolver = None
        return {"ok": True, **inbound.handle_payload(db, payload, resolver)}
    except Exception:  # noqa: BLE001 - webhook hiçbir zaman 5xx dönmemeli
        db.rollback()
        return {"ok": False}
