"""Mesaj hattı sayfası için okunur özetler: sistem günlüğü, cevap dökümü ve yarın önizlemesi (yalnızca okur)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app_timezone import APP_TZ
from database import Lead, LeadActivity, OutreachMessage, Task
from outreach import planner
from outreach.classify import AUTO, DEMO, classify
from outreach.config import minutes
from outreach.inbound import AUTO_REPLY, REPLY, TASK_SOURCE, seconds_between

LOG_DAYS = 3
LOG_LIMIT = 40


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _kind(a: LeadActivity, sent_at: datetime | None) -> str:
    """Eski kayıtlarda otomatik yanıtlar da "cevap_geldi" idi; burada metin ve süreye göre ayrılır, satır değişmez."""
    if a.activity_type == AUTO_REPLY:
        return AUTO
    return classify(a.description or "", seconds_between(sent_at, a.created_at))


def reply_kinds(db: Session, org_id: int) -> dict[int, str]:
    """Mesaj gönderilen lead → gelen cevabın türü: "demo" > "real" > "auto". Cevap gelmeyen lead listede yoktur."""
    sent_at = {
        lead_id: at
        for lead_id, at in db.query(OutreachMessage.lead_id, OutreachMessage.sent_at).filter(
            OutreachMessage.organization_id == org_id, OutreachMessage.status.in_(("sent", "replied"))
        )
    }
    rank = {"auto": 0, "real": 1, "demo": 2}
    out: dict[int, str] = {}
    for a in db.query(LeadActivity).filter(
        LeadActivity.user_id == org_id, LeadActivity.activity_type.in_((REPLY, AUTO_REPLY))
    ):
        if a.lead_id not in sent_at:
            continue
        kind = _kind(a, sent_at[a.lead_id])
        kind = kind if kind in (AUTO, DEMO) else "real"
        if rank[kind] >= rank.get(out.get(a.lead_id, ""), -1):
            out[a.lead_id] = kind
    return out


def totals(db: Session, org_id: int, kinds: dict[int, str]) -> dict[str, int]:
    """Baştan beri: gönderilen, gerçek cevap (demo isteyenler dahil), demo isteyen, otomatik yanıt."""
    sent = (
        db.query(OutreachMessage.id)
        .filter(OutreachMessage.organization_id == org_id, OutreachMessage.status.in_(("sent", "replied")))
        .count()
    )
    values = list(kinds.values())
    return {
        "sent": sent,
        "real": sum(v != "auto" for v in values),
        "demo": values.count("demo"),
        "auto": values.count("auto"),
    }


def waiting_replies(db: Session, org_id: int, now_utc: datetime | None = None) -> list[dict[str, Any]]:
    """Bildirim çanı: demo isteyenler (video gönderilene kadar) ve son 2 günde yazan gerçek kişiler."""
    now_utc = now_utc or datetime.utcnow()
    out: list[dict[str, Any]] = []
    seen: set[int] = set()
    tasks = (
        db.query(Task, Lead)
        .join(Lead, Lead.id == Task.lead_id)
        .filter(Task.organization_id == org_id, Task.source == TASK_SOURCE, Task.completed_at.is_(None), Task.archived_at.is_(None))
        .order_by(Task.created_at.desc())
        .all()
    )
    for task, lead in tasks:
        if lead.id not in seen:
            seen.add(lead.id)
            out.append({"lead_id": lead.id, "lead_name": lead.isletme_adi, "kind": "demo", "text": "Demo videosu istiyor", "at": _iso(task.created_at)})
    sent_at = dict(
        db.query(OutreachMessage.lead_id, OutreachMessage.sent_at)
        .filter(OutreachMessage.organization_id == org_id, OutreachMessage.status == "replied")
        .all()
    )
    rows = (
        db.query(LeadActivity, Lead)
        .join(Lead, Lead.id == LeadActivity.lead_id)
        .filter(
            Lead.user_id == org_id, LeadActivity.activity_type == REPLY,
            LeadActivity.created_at >= now_utc - timedelta(days=2), Lead.durum != "Olumsuz",
        )
        .order_by(LeadActivity.created_at.desc())
        .all()
    )
    for a, lead in rows:
        # Demo isteği görevle izlenir: görev kapandıysa iş bitmiştir.
        if lead.id in seen or lead.id not in sent_at or _kind(a, sent_at[lead.id]) in (AUTO, DEMO):
            continue
        seen.add(lead.id)
        out.append({"lead_id": lead.id, "lead_name": lead.isletme_adi, "kind": "reply", "text": (a.description or "")[:120], "at": _iso(a.created_at)})
    return out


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
        sent_at = {m.lead_id: m.sent_at for m, _ in rows if m.sent_at}
        for a in db.query(LeadActivity).filter(
            LeadActivity.lead_id.in_(lead_ids), LeadActivity.activity_type.in_((REPLY, AUTO_REPLY)), LeadActivity.created_at >= start_utc
        ):
            name = names.get(a.lead_id, "Müşteri")
            kind = _kind(a, sent_at.get(a.lead_id))
            if kind == AUTO:
                events.append((a.created_at, "auto_reply", f"{name}: otomatik yanıt geldi"))
            else:
                events.append((a.created_at, "reply", f"{name} demo istedi" if kind == DEMO else f"{name} cevap yazdı"))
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
