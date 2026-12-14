"""Gelen WhatsApp cevaplarını yakalar (Evolution webhook) ve lead kartına işler.

Evolution'ın gelen mesaj biçimi belgelerde net değil; bu yüzden ayrıştırma savunmalıdır:
birden çok olası alan denenir, tanınmayan her şey sessizce yok sayılır (hata fırlatmaz).

Davranış:
- Yalnızca bizim gönderdiğimiz ("sent") bir mesajın muhatabından gelen cevap işlenir.
- Yalnızca İLK cevap kaydedilir (sohbet telefonda sürer); sonraki mesajlar sadece açık ret ise işlenir.
- Cevap: mesaj durumu "replied", lead "İletişime Geçildi" (henüz "Yeni" ise), aktivite kaydı.
- Açık ret ("ilgilenmiyorum", "yazmayın" ...): lead "Olumsuz" (sebep: ilgisiz).
- Ajan/otomasyon hiçbir yanıt göndermez.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from activities import log_activity
from database import Lead, LeadActivity, OutreachMessage
from outreach.render import to_msisdn

logger = logging.getLogger("behtech.outreach")

NEGATIVE_PATTERNS = [
    r"ilgilenmiyorum", r"ilgilenmiyoruz", r"istemiyorum", r"istemiyoruz", r"yazma(yın|yin|)\b",
    r"rahatsız etme", r"mesaj atma", r"bir daha", r"numaramı sil", r"\bstop\b", r"gerek yok", r"ihtiyacım yok",
]
NEGATIVE_RE = re.compile("|".join(NEGATIVE_PATTERNS), re.IGNORECASE)


def is_negative(text: str) -> bool:
    return bool(NEGATIVE_RE.search(text or ""))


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


def _text(item: dict) -> str:
    msg = item.get("message") if isinstance(item.get("message"), dict) else {}
    ext = msg.get("extendedTextMessage") if isinstance(msg.get("extendedTextMessage"), dict) else {}
    for cand in (msg.get("conversation"), ext.get("text"), item.get("text"), item.get("body")):
        if isinstance(cand, str) and cand.strip():
            return cand.strip()
    for kind, label in (("imageMessage", "[görsel]"), ("audioMessage", "[ses]"), ("videoMessage", "[video]"), ("documentMessage", "[belge]")):
        if kind in msg:
            return label
    return ""


def handle_payload(db: Session, payload: Any, resolver: Optional[Resolver] = None) -> dict[str, int]:
    """Kaç mesajın ilgili bir gönderime eşlendiğini döndürür."""
    event = str((payload or {}).get("event", "")) if isinstance(payload, dict) else ""
    out = {"seen": 0, "matched": 0}
    if event and "upsert" not in event.lower():
        return out
    for item in _items(payload):
        key = item.get("key") if isinstance(item.get("key"), dict) else {}
        if key.get("fromMe") is True:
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
        if _apply_reply(db, msg, _text(item)):
            out["matched"] += 1
    db.commit()
    return out


def _apply_reply(db: Session, msg: OutreachMessage, text: str) -> bool:
    lead = db.query(Lead).filter(Lead.id == msg.lead_id, Lead.user_id == msg.organization_id).first()
    if not lead:
        return False
    negative = is_negative(text)
    # Sohbet telefonda sürer: ilk cevap kaydedilir; sonrakiler yalnızca açık ret ise işlenir.
    if msg.status == "replied" and not (negative and lead.durum != "Olumsuz"):
        return False
    snippet = text[:500]
    dup = (
        db.query(LeadActivity.id)
        .filter(LeadActivity.lead_id == lead.id, LeadActivity.activity_type == "cevap_geldi", LeadActivity.description == snippet)
        .first()
    )
    if dup:
        return False  # webhook yeniden denemesi
    msg.status = "replied"
    log_activity(
        db, user_id=lead.user_id, lead_id=lead.id, activity_type="cevap_geldi",
        title="Cevap geldi (WhatsApp)", description=snippet, channel="whatsapp",
        activity_date=datetime.utcnow(),
    )
    if negative:
        lead.durum = "Olumsuz"
        lead.olumsuz_sebep = "ilgisiz"
    elif lead.durum == "Yeni":
        lead.durum = "İletişime Geçildi"
    return True
