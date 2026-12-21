"""Gönderici: saati gelen onaylı mesajı sınırlara uyarak Evolution'dan yollar. Cron dakikada bir çağırır, her çağrıda en çok 1 mesaj.

Güvenlik sırası (biri tutmazsa göndermez): mod "on" → duraklatılmamış → gönderim penceresi → günlük (ısınmalı) sınır →
son gönderimden en az `min_delay_min` → bağlantı "open" → lead hâlâ "Yeni" ve daha önce yazılmamış → numara WhatsApp'ta kayıtlı.
En fazla bir kez gönderim: istek atılmadan önce durum "sending" yazılır; sonucu belirsiz hatada yeniden denenmez.
Art arda 3 başarısız deneme otomatik duraklatır.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from activities import log_activity
from app_timezone import APP_TZ
from database import Lead, LeadActivity, OutreachMessage
from outreach import planner
from outreach.config import minutes
from outreach.evolution import EvolutionClient, EvolutionError, EvolutionNotConfigured

FAIL_STREAK_PAUSE = 3


def _local(now_utc: datetime) -> datetime:
    return now_utc.replace(tzinfo=timezone.utc).astimezone(APP_TZ)


def _result(action: str, **extra: Any) -> dict[str, Any]:
    return {"action": action, **extra}


def sent_today(db: Session, org_id: int, day_iso: str) -> int:
    return (
        db.query(OutreachMessage)
        .filter(
            OutreachMessage.organization_id == org_id,
            OutreachMessage.batch_date == day_iso,
            OutreachMessage.status.in_(("sending", "sent", "replied")),
        )
        .count()
    )


def _fail_streak(db: Session, org_id: int) -> bool:
    last = (
        db.query(OutreachMessage.status)
        .filter(
            OutreachMessage.organization_id == org_id,
            OutreachMessage.status.in_(("sent", "replied", "failed")),
            OutreachMessage.sent_at.isnot(None),
        )
        .order_by(OutreachMessage.sent_at.desc())
        .limit(FAIL_STREAK_PAUSE)
        .all()
    )
    return len(last) == FAIL_STREAK_PAUSE and all(s == "failed" for (s,) in last)


def send_due(
    db: Session, org_id: int, *, client: Optional[EvolutionClient] = None, now_utc: Optional[datetime] = None
) -> dict[str, Any]:
    now_utc = now_utc or datetime.utcnow()
    local = _local(now_utc)
    day_iso = local.date().isoformat()
    row, cfg = planner.get_settings(db, org_id)
    if not row or row.mode != "on":
        return _result("kapalı")
    if cfg["paused"]:
        return _result("duraklatılmış")

    # Önceki günden kalan onaylılar gönderilmez
    db.query(OutreachMessage).filter(
        OutreachMessage.organization_id == org_id, OutreachMessage.status == "approved", OutreachMessage.batch_date < day_iso
    ).update({"status": "skipped", "error": "Gün geçti, gönderilmedi"}, synchronize_session=False)
    db.commit()

    minute = local.hour * 60 + local.minute
    if not (minutes(cfg["window_start"]) <= minute <= minutes(cfg["window_end"])):
        return _result("pencere dışı")
    if sent_today(db, org_id, day_iso) >= planner.effective_cap(cfg, local.date()):
        return _result("günlük sınır doldu")

    last = (
        db.query(OutreachMessage.sent_at)
        .filter(OutreachMessage.organization_id == org_id, OutreachMessage.status.in_(("sent", "replied")))
        .order_by(OutreachMessage.sent_at.desc())
        .first()
    )
    if last and last[0] and now_utc - last[0] < timedelta(minutes=cfg["min_delay_min"]):
        return _result("bekleme süresi")

    msg = (
        db.query(OutreachMessage)
        .filter(
            OutreachMessage.organization_id == org_id,
            OutreachMessage.status == "approved",
            OutreachMessage.scheduled_at <= now_utc,
        )
        .order_by(OutreachMessage.scheduled_at.asc(), OutreachMessage.id.asc())
        .first()
    )
    if not msg:
        return _result("sırada mesaj yok")

    try:
        client = client or EvolutionClient()
    except EvolutionNotConfigured as exc:
        return _result("yapılandırma yok", detail=str(exc))

    lead = db.get(Lead, msg.lead_id)
    already = (
        db.query(LeadActivity.id)
        .filter(LeadActivity.lead_id == msg.lead_id, LeadActivity.activity_type == "mesaj_gonderildi")
        .first()
    )
    if not lead or lead.durum != "Yeni" or already:
        msg.status, msg.error = "skipped", "Lead durumu değişti ya da daha önce yazılmış"
        db.commit()
        return _result("atlandı", message_id=msg.id, reason=msg.error)

    try:
        if client.connection_state() != "open":
            return _result("bağlı değil")
        if not client.is_registered(msg.phone):
            msg.status, msg.error = "skipped", planner.NOT_ON_WHATSAPP
            db.commit()
            return _result("atlandı", message_id=msg.id, reason=msg.error)
    except EvolutionError as exc:  # ön kontrol hatası: mesaj denenmedi, bir sonraki dakikada yeniden bakılır
        return _result("kontrol hatası", detail=str(exc))

    # Atomik talep: iki süreç aynı mesajı aynı anda alamaz.
    claimed = (
        db.query(OutreachMessage)
        .filter(OutreachMessage.id == msg.id, OutreachMessage.status == "approved")
        .update({"status": "sending", "sent_at": now_utc}, synchronize_session=False)
    )
    db.commit()
    if not claimed:
        return _result("başka süreç aldı")
    db.refresh(msg)
    try:
        res = client.send_text(msg.phone, msg.body, delay_ms=random.randint(1500, 4000))
    except EvolutionError as exc:
        msg.status = "failed"
        msg.error = (str(exc) if exc.definite else "Sonuç belirsiz, yeniden gönderilmedi: " + str(exc))[:255]
        db.commit()
        if _fail_streak(db, org_id):
            planner.save_settings(db, org_id, config={"paused": True})
            return _result("otomatik duraklatıldı", message_id=msg.id, reason=f"Art arda {FAIL_STREAK_PAUSE} hata")
        return _result("hata", message_id=msg.id, detail=msg.error)

    msg.status = "sent"
    msg.error = None
    # Müşteri kartı: gönderilen ilk mesaj "iletişime geçildi" sayılır; elle girilmiş değerlerin üzerine yazılmaz.
    sent_local = datetime.utcnow().replace(tzinfo=timezone.utc).astimezone(APP_TZ)
    lead.durum = "İletişime Geçildi"
    if not lead.ilk_iletisim_kanali:
        lead.ilk_iletisim_kanali = "WhatsApp"
    if not lead.ilk_mesaj_tarihi:
        lead.ilk_mesaj_tarihi = sent_local.date().isoformat()
    if not lead.ilk_mesaj_saati:
        lead.ilk_mesaj_saati = sent_local.strftime("%H:%M")
    log_activity(
        db,
        user_id=org_id,
        lead_id=msg.lead_id,
        activity_type="mesaj_gonderildi",
        title="Mesaj gönderildi",
        description="Kanal: whatsapp (otomatik)",
        message_variant=msg.variant,
        message_body=msg.body,
        channel="whatsapp",
    )
    db.commit()
    return _result("gönderildi", message_id=msg.id, external_id=res.message_id)
