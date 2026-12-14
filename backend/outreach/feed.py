"""Mesaj hattı sayfası için okunur özetler: sistem günlüğü ve yarın önizlemesi (yalnızca okur)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app_timezone import APP_TZ
from database import Lead, LeadActivity, OutreachMessage
from outreach import planner
from outreach.config import minutes

LOG_DAYS = 3
LOG_LIMIT = 40


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def build_log(db: Session, org_id: int, today: date) -> list[dict[str, Any]]:
    """Son günlerin olayları, yeniden eskiye: parti hazırlandı/onaylandı, gönderim, hata, atlama, cevap."""
    since = (today - timedelta(days=LOG_DAYS - 1)).isoformat()
    rows = (
        db.query(OutreachMessage, Lead.isletme_adi)
        .join(Lead, Lead.id == OutreachMessage.lead_id)
        .filter(OutreachMessage.organization_id == org_id, OutreachMessage.batch_date >= since)
        .all()
    )
    events: list[tuple[datetime, str, str]] = []  # (utc, tür, metin)
    batches: dict[str, dict[str, Any]] = {}
    for m, name in rows:
        b = batches.setdefault(m.batch_date, {"created": [], "approved": []})
        b["created"].append(m.created_at)
        if m.approved_at:
            b["approved"].append(m.approved_at)
        if m.sent_at:
            events.append((m.sent_at, "sent", f"{name} kişisine gönderildi"))
        if m.status == "failed":
            events.append((m.sent_at or m.created_at, "failed", f"{name}: gönderilemedi ({m.error or 'hata'})"))
        elif m.status == "skipped":
            events.append((m.created_at, "skipped", f"{name}: atlandı ({m.error or 'sığmadı'})"))
    for day, b in batches.items():
        if b["created"]:
            events.append((min(b["created"]), "batch", f"Parti hazırlandı: {len(b['created'])} mesaj"))
        if b["approved"]:
            events.append((min(b["approved"]), "approve", f"{len(b['approved'])} mesaj onaylandı"))
    lead_ids = {m.lead_id for m, _ in rows}
    if lead_ids:
        names = {m.lead_id: name for m, name in rows}
        start_utc = datetime(today.year, today.month, today.day, tzinfo=APP_TZ).astimezone(timezone.utc).replace(tzinfo=None) - timedelta(days=LOG_DAYS - 1)
        for a in db.query(LeadActivity).filter(
            LeadActivity.lead_id.in_(lead_ids), LeadActivity.activity_type == "cevap_geldi", LeadActivity.created_at >= start_utc
        ):
            events.append((a.created_at, "reply", f"{names.get(a.lead_id, 'Müşteri')} cevap yazdı"))
    events.sort(key=lambda e: e[0], reverse=True)
    return [{"at": _iso(t), "kind": kind, "text": text} for t, kind, text in events[:LOG_LIMIT]]


def next_batch_preview(
    db: Session, org_id: int, cfg: dict[str, Any], today: date, now_min: int | None = None
) -> dict[str, Any]:
    """Sıradaki parti: bugün henüz hazırlanmadıysa ve pencere bitmediyse "bugün", aksi halde "yarın"."""
    has_today = (
        db.query(OutreachMessage.id)
        .filter(OutreachMessage.organization_id == org_id, OutreachMessage.batch_date == today.isoformat())
        .first()
        is not None
    )
    if now_min is None:
        local = datetime.now(timezone.utc).astimezone(APP_TZ)
        now_min = local.hour * 60 + local.minute
    is_today = not has_today and now_min < minutes(cfg["window_end"])
    day = today if is_today else today + timedelta(days=1)
    cap = planner.effective_cap(cfg, day)
    people = planner.eligible_leads(db, org_id, cfg, limit=1000)
    return {
        "day": "today" if is_today else "tomorrow",
        "cap": cap,
        "eligible": len(people),
        "next": [lead.isletme_adi for lead, _ in people[:3]],
        "count": min(cap, len(people)),
    }
