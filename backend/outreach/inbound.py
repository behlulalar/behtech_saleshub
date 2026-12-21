"""Gelen WhatsApp cevaplarını yakalar (Evolution webhook) ve lead kartına işler.

Evolution'ın gelen mesaj biçimi belgelerde net değil; bu yüzden ayrıştırma savunmalıdır:
birden çok olası alan denenir, tanınmayan her şey sessizce yok sayılır (hata fırlatmaz).

Davranış (tür ayrımı: outreach/classify.py):
- Yalnızca bizim gönderdiğimiz ("sent") bir mesajın muhatabından gelen cevap işlenir.
- Otomatik yanıt (karşılama mesajı, Meta AI) cevap sayılmaz: bir kez "Otomatik yanıt" diye geçmişe yazılır,
  mesaj "sent" kalır ve gerçek cevap beklenir.
- Sohbet telefonda sürer; yalnızca İLK gerçek cevap, demodan sonraki ilk cevap, demo isteği ve açık ret kaydedilir.
- Demo isteği: sahibe "demo videosunu gönder" görevi; "cevap yok" diye kapatılmış lead yeniden açılır.
- Telefondan video gönderilince (kendi mesajımız) lead "Demo Gönderildi" olur ve görev tamamlanır.
- Açık ret: lead "Olumsuz" (sebep: ilgisiz).
- Ajan/otomasyon hiçbir yanıt göndermez.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from activities import log_activity
from app_timezone import local_today
from database import Lead, LeadActivity, OutreachMessage, Task
from lead_automation import DEMO_EARLY_STATUSES
from outreach.classify import AUTO, DEMO, NEGATIVE, classify
from outreach.render import to_msisdn

logger = logging.getLogger("behtech.outreach")

REPLY = "cevap_geldi"
AUTO_REPLY = "otomatik_yanit"
TASK_SOURCE = "outreach"


def _items(payload: Any) -> list[dict]:
    """Webhook gövdesinden mesaj kayıtlarını çıkarır: data bir sözlük, liste veya {messages:[...]} olabilir."""
    if not isinstance(payload, dict):
        return []
    data = payload.get("data", payload)
    if isinstance(data, dict) and isinstance(data.get("messages"), list):
        data = data["messages"]
    if isinstance(data, dict):
        data = [data]
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def _phone_from_jid(jid: Any) -> Optional[str]:
    if not isinstance(jid, str) or "@" not in jid:
        return None
    user, _, server = jid.partition("@")
    if server.startswith("lid"):
        return None  # LID gerçek numara değildir
    return to_msisdn(user.split(":")[0])


Resolver = Callable[[str], Optional[str]]


def _sender_phone(item: dict, resolver: Optional[Resolver] = None) -> Optional[str]:
    key = item.get("key") if isinstance(item.get("key"), dict) else {}
    for cand in (
        key.get("remoteJid"), key.get("remoteJidAlt"), key.get("senderPn"),
        key.get("participantPn"), item.get("senderPn"), item.get("sender"),
    ):
        phone = _phone_from_jid(cand)
        if phone:
            return phone
    lid = key.get("remoteJid")
    if resolver and isinstance(lid, str) and lid.endswith("@lid"):
        try:
            return to_msisdn(resolver(lid) or "")
        except Exception:  # noqa: BLE001 - çözülemezse mesaj yok sayılır
            logger.info("outreach inbound: LID çözülemedi")
    return None


def _content(item: dict) -> dict:
    msg = item.get("message") if isinstance(item.get("message"), dict) else {}
    inner = msg.get("ephemeralMessage")
    if isinstance(inner, dict) and isinstance(inner.get("message"), dict):  # kaybolan mesaj sarmalı
        return inner["message"]
    return msg


def _text(item: dict) -> str:
    msg = _content(item)
    ext = msg.get("extendedTextMessage") if isinstance(msg.get("extendedTextMessage"), dict) else {}
    for cand in (msg.get("conversation"), ext.get("text"), item.get("text"), item.get("body")):
        if isinstance(cand, str) and cand.strip():
            return cand.strip()
    for kind, label in (("imageMessage", "[görsel]"), ("audioMessage", "[ses]"), ("videoMessage", "[video]"), ("documentMessage", "[belge]")):
        if kind in msg:
            return label
    return ""


def _received_at(item: dict) -> datetime:
    """Mesajın WhatsApp zamanı (naive UTC); yoksa ya da anlamsızsa şimdi."""
    now = datetime.utcnow()
    try:
        ts = datetime.utcfromtimestamp(int(item.get("messageTimestamp")))
    except (TypeError, ValueError, OverflowError, OSError):
        return now
    return ts if timedelta(0) <= now - ts <= timedelta(days=2) else now


def handle_payload(db: Session, payload: Any, resolver: Optional[Resolver] = None) -> dict[str, int]:
    """Kaç mesajın ilgili bir gönderime eşlendiğini döndürür."""
    event = str((payload or {}).get("event", "")) if isinstance(payload, dict) else ""
    out = {"seen": 0, "matched": 0}
    if event and "upsert" not in event.lower():
        return out
    for item in _items(payload):
        key = item.get("key") if isinstance(item.get("key"), dict) else {}
        own = key.get("fromMe") is True
        if own and "videoMessage" not in _content(item):
            continue
        out["seen"] += 1
        phone = _sender_phone(item, resolver)
        if not phone:
            logger.info("outreach inbound: numara çözülemedi (anahtarlar=%s)", sorted(key.keys()))
            continue
        msg = (
            db.query(OutreachMessage)
            .filter(OutreachMessage.phone == phone, OutreachMessage.status.in_(("sent", "replied")))
            .order_by(OutreachMessage.sent_at.desc().nullslast(), OutreachMessage.id.desc())
            .first()
        )
        if not msg:
            continue
        lead = db.query(Lead).filter(Lead.id == msg.lead_id, Lead.user_id == msg.organization_id).first()
        if not lead:
            continue
        done = _apply_demo_sent(db, lead) if own else _apply_reply(db, msg, lead, _text(item), _received_at(item))
        if done:
            out["matched"] += 1
            db.flush()
    db.commit()
    return out


def _activities(db: Session, lead_id: int, kind: str):
    return db.query(LeadActivity).filter(LeadActivity.lead_id == lead_id, LeadActivity.activity_type == kind)


def seconds_between(start: Optional[datetime], end: Optional[datetime]) -> Optional[float]:
    if start is None or end is None or end < start:
        return None
    return (end - start).total_seconds()


def _set_status(db: Session, lead: Lead, status: str, reason: str = "") -> None:
    if lead.durum == status:
        return
    log_activity(
        db, user_id=lead.user_id, lead_id=lead.id, activity_type="durum_degisti", title="Durum değişti",
        description=f"{lead.durum} → {status}",
    )
    lead.durum = status
    lead.olumsuz_sebep = reason


def _open_demo_tasks(db: Session, lead: Lead) -> list[Task]:
    return (
        db.query(Task)
        .filter(Task.lead_id == lead.id, Task.source == TASK_SOURCE, Task.completed_at.is_(None), Task.archived_at.is_(None))
        .all()
    )


def _apply_demo_sent(db: Session, lead: Lead) -> bool:
    """Sahip telefondan video gönderdi: demo tarihi, durum ve açık görev güncellenir."""
    if lead.demo_gonderildi or not (lead.durum in DEMO_EARLY_STATUSES or lead.durum == "Olumsuz"):
        return False
    lead.demo_gonderildi = True
    lead.demo_tarihi = local_today().isoformat()
    log_activity(
        db, user_id=lead.user_id, lead_id=lead.id, activity_type="demo_gonderildi",
        title="Demo gönderildi", description="WhatsApp'tan video gönderildi", channel="whatsapp",
    )
    _set_status(db, lead, "Demo Gönderildi")
    for task in _open_demo_tasks(db, lead):
        task.completed_at = datetime.utcnow()
    return True


def _apply_reply(db: Session, msg: OutreachMessage, lead: Lead, text: str, at: datetime) -> bool:
    snippet = text[:500]
    if (
        db.query(LeadActivity.id)
        .filter(
            LeadActivity.lead_id == lead.id, LeadActivity.activity_type.in_((REPLY, AUTO_REPLY)),
            LeadActivity.description == snippet, LeadActivity.created_at >= datetime.utcnow() - timedelta(days=1),
        )
        .first()
    ):
        return False  # webhook yeniden denemesi

    demo_act = _activities(db, lead.id, "demo_gonderildi").order_by(LeadActivity.created_at.desc()).first()
    demo_at = demo_act.created_at if demo_act else None
    last_ours = max((t for t in (msg.sent_at, demo_at) if t), default=None)
    kind = classify(text, seconds_between(last_ours, at))
    if kind == AUTO:
        if msg.status == "replied" or _activities(db, lead.id, AUTO_REPLY).first():
            return False
        log_activity(
            db, user_id=lead.user_id, lead_id=lead.id, activity_type=AUTO_REPLY,
            title="Otomatik yanıt (WhatsApp)", description=snippet, channel="whatsapp",
        )
        return True

    # Eski kayıtlarda otomatik yanıtlar da "cevap_geldi" idi; onlar gerçek cevap sayılmaz.
    real = [a for a in _activities(db, lead.id, REPLY) if classify(a.description, seconds_between(msg.sent_at, a.created_at)) != AUTO]
    first = not real
    after_demo = lead.durum == "Demo Gönderildi" and demo_at is not None and not any(a.created_at >= demo_at for a in real)
    wants_demo = kind == DEMO and not lead.demo_gonderildi and not (
        db.query(Task.id).filter(Task.lead_id == lead.id, Task.source == TASK_SOURCE).first()
    )
    refuses = kind == NEGATIVE and lead.durum != "Olumsuz"
    if not (first or after_demo or wants_demo or refuses):
        return False

    msg.status = "replied"
    log_activity(
        db, user_id=lead.user_id, lead_id=lead.id, activity_type=REPLY,
        title="Cevap geldi (WhatsApp)", description=snippet, channel="whatsapp",
    )
    if lead.durum == "Müşteri":
        return True
    if refuses:
        _set_status(db, lead, "Olumsuz", "ilgisiz")
        return True
    if lead.durum == "Yeni" or (wants_demo and lead.durum == "Olumsuz" and lead.olumsuz_sebep in ("", None, "cevap_yok")):
        _set_status(db, lead, "İletişime Geçildi")
    if wants_demo and lead.durum != "Olumsuz":
        db.add(
            Task(
                organization_id=lead.user_id, created_by_user_id=lead.user_id, assignee_user_id=lead.assigned_user_id or lead.user_id,
                lead_id=lead.id, title=f"{lead.isletme_adi.strip()} — demo videosunu gönder"[:255],
                description=f"WhatsApp'tan yazdı: “{snippet}”", due_date=local_today(), priority="yuksek", source=TASK_SOURCE,
            )
        )
    return True
