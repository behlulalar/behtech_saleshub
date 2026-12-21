"""Gönderim planlayıcı: uygun lead'leri seçer, şablonu doldurur, mesajları pencereye yayar, partiyi onaylar.

Model kullanmaz; tamamen kurallıdır. Gerçek gönderim burada yoktur (gönderici ayrı adım).
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app_timezone import APP_TZ, local_now
from category_pause import paused_category_ids
from database import CategoryModel, CustomMessageTemplate, Lead, LeadActivity, OutreachMessage, OutreachSettings, User
from outreach.config import load_config, minutes, validate_config
from outreach.render import fill_template, to_msisdn, unresolved_variables

# Bu durumdaki kayıt varsa lead tekrar planlanmaz. İptal/atlanmış kayıt lead'i serbest bırakır.
# "sending": süreç gönderim anında çöktüyse mesaj gitmiş olabilir; aynı kişiye ikinci kez yazılmaz.
BLOCKING = ("planned", "approved", "sending", "sent", "failed", "replied")
NOT_ON_WHATSAPP = "Numara WhatsApp'ta kayıtlı değil"
FALLBACK_SENDER = "BehTech ekibi"


def get_settings(db: Session, org_id: int) -> tuple[Optional[OutreachSettings], dict[str, Any]]:
    row = db.get(OutreachSettings, org_id)
    return row, load_config(row)


def save_settings(db: Session, org_id: int, *, mode: Optional[str] = None, config: Optional[dict] = None) -> OutreachSettings:
    row = db.get(OutreachSettings, org_id)
    if not row:
        row = OutreachSettings(organization_id=org_id, mode="off", config_json="{}")
        db.add(row)
    if config is not None:
        merged = {**load_config(row), **config}
        row.config_json = json.dumps(validate_config(merged), ensure_ascii=False)
    if mode is not None:
        row.mode = mode
    db.commit()
    return row


def effective_cap(cfg: dict[str, Any], today: date) -> int:
    """Isınma: ilk hafta başlangıç sınırı, sonra her hafta +adım; günlük sınırı aşmaz."""
    cap = int(cfg["daily_cap"])
    start = cfg.get("warmup_start")
    if not start:
        return min(cap, int(cfg["warmup_start_cap"]))
    weeks = max(0, (today - date.fromisoformat(start)).days // 7)
    return min(cap, int(cfg["warmup_start_cap"]) + weeks * int(cfg["warmup_step"]))


def _local_to_utc_naive(day: date, minute_of_day: int) -> datetime:
    local = datetime(day.year, day.month, day.day, tzinfo=APP_TZ) + timedelta(minutes=minute_of_day)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def make_slots(
    cfg: dict[str, Any], day: date, count: int, now_utc: datetime, rng: random.Random
) -> list[datetime]:
    """Pencere içinde, rastgele aralıklı en çok `count` zaman; geçmişe ve pencere sonrasına zaman vermez."""
    end = _local_to_utc_naive(day, minutes(cfg["window_end"]))
    cursor = max(_local_to_utc_naive(day, minutes(cfg["window_start"])), now_utc + timedelta(minutes=1))
    slots: list[datetime] = []
    while len(slots) < count and cursor <= end:
        slots.append(cursor)
        cursor += timedelta(seconds=rng.randint(cfg["min_delay_min"] * 60, cfg["max_delay_min"] * 60))
    return slots


def eligible_leads(db: Session, org_id: int, cfg: dict[str, Any], limit: int) -> list[tuple[Lead, str]]:
    """(lead, 905... numara) listesi; en eski kayıt önce."""
    if not cfg["categories"] or limit <= 0:
        return []
    paused = set(paused_category_ids(db, org_id))
    categories = [c for c in cfg["categories"] if c not in paused]
    if not categories:
        return []
    queued = {
        lead_id
        for (lead_id,) in db.query(OutreachMessage.lead_id).filter(
            OutreachMessage.organization_id == org_id, OutreachMessage.status.in_(BLOCKING)
        )
    }
    # WhatsApp'ta olmayan numara her gün yeniden denenmez; numara düzeltilirse lead yine uygun olur.
    dead_phones = {
        phone
        for (phone,) in db.query(OutreachMessage.phone).filter(
            OutreachMessage.organization_id == org_id, OutreachMessage.status == "skipped",
            OutreachMessage.error == NOT_ON_WHATSAPP,
        )
    }
    messaged = {
        lead_id
        for (lead_id,) in db.query(LeadActivity.lead_id).filter(
            LeadActivity.user_id == org_id, LeadActivity.activity_type == "mesaj_gonderildi"
        )
    }
    leads = (
        db.query(Lead)
        .filter(
            Lead.user_id == org_id, Lead.category.in_(categories), Lead.durum == "Yeni",
            Lead.assigned_user_id.is_(None),  # çalışana verilen müşteriye hat kendiliğinden yazmaz
        )
        .order_by(Lead.created_at.asc(), Lead.id.asc())
        .all()
    )
    out: list[tuple[Lead, str]] = []
    seen_phones: set[str] = set()
    for lead in leads:
        phone = to_msisdn(lead.whatsapp)
        if not phone or lead.id in queued or lead.id in messaged or phone in seen_phones or phone in dead_phones:
            continue
        seen_phones.add(phone)
        out.append((lead, phone))
        if len(out) >= limit:
            break
    return out


def prepare_batch(
    db: Session, org_id: int, *, now_utc: Optional[datetime] = None, rng: Optional[random.Random] = None
) -> dict[str, Any]:
    """Bugünün partisini hazırlar (durum "planlandı"). Aynı gün tekrar çağrılırsa kalan hakkı doldurur."""
    rng = rng or random.Random()
    now_utc = now_utc or datetime.utcnow()
    local = now_utc.replace(tzinfo=timezone.utc).astimezone(APP_TZ)
    day = local.date()
    row, cfg = get_settings(db, org_id)
    if cfg["paused"]:
        return {"created": 0, "reason": "Gönderim duraklatılmış"}
    templates = (
        db.query(CustomMessageTemplate)
        .filter(CustomMessageTemplate.user_id == org_id, CustomMessageTemplate.id.in_(cfg["template_ids"] or [0]))
        .all()
    )
    by_id = {t.id: t for t in templates}
    ordered = [by_id[i] for i in cfg["template_ids"] if i in by_id]
    if not ordered:
        return {"created": 0, "reason": "Şablon seçilmemiş"}

    already = (
        db.query(OutreachMessage)
        .filter(
            OutreachMessage.organization_id == org_id,
            OutreachMessage.batch_date == day.isoformat(),
            OutreachMessage.status.in_(BLOCKING),
        )
        .count()
    )
    room = effective_cap(cfg, day) - already
    slots = make_slots(cfg, day, room, now_utc, rng)
    if not slots:
        return {"created": 0, "reason": "Bugün için pencere kapalı ya da hak doldu"}

    owner = db.get(User, org_id)
    sender = (owner.display_name or "").strip() if owner else ""
    created = skipped = 0
    rotation = already
    for (lead, phone), slot in zip(eligible_leads(db, org_id, cfg, len(slots)), slots):
        tpl = ordered[rotation % len(ordered)]
        rotation += 1
        body = fill_template(
            tpl.body,
            yetkili=lead.yetkili or "",
            isletme_adi=lead.isletme_adi,
            sehir=lead.sehir or "",
            personel_adi=sender or FALLBACK_SENDER,
        )
        if unresolved_variables(body):  # bilinmeyen {değişken} kalan metin gönderilmez
            skipped += 1
            continue
        db.add(
            OutreachMessage(
                organization_id=org_id, lead_id=lead.id, phone=phone, body=body, variant=tpl.name[:120],
                status="planned", batch_date=day.isoformat(), scheduled_at=slot,
            )
        )
        created += 1
    db.commit()
    return {"created": created, "skipped_unresolved": skipped, "cap": effective_cap(cfg, day), "date": day.isoformat()}


def approve(
    db: Session, org_id: int, ids: Optional[list[int]] = None, *,
    now_utc: Optional[datetime] = None, rng: Optional[random.Random] = None,
) -> dict[str, int]:
    """Planlı mesajları onaylar (ids verilmezse bugünün tüm planlıları). Saatleri şimdiden itibaren yeniden yayar;
    pencereye sığmayanlar "atlandı" olur ve ertesi gün yeniden uygun hale gelir."""
    rng = rng or random.Random()
    now_utc = now_utc or datetime.utcnow()
    day = now_utc.replace(tzinfo=timezone.utc).astimezone(APP_TZ).date()
    q = db.query(OutreachMessage).filter(OutreachMessage.organization_id == org_id, OutreachMessage.status == "planned")
    q = q.filter(OutreachMessage.id.in_(ids)) if ids else q.filter(OutreachMessage.batch_date == day.isoformat())
    msgs = q.order_by(OutreachMessage.scheduled_at.asc(), OutreachMessage.id.asc()).all()
    _, cfg = get_settings(db, org_id)
    slots = make_slots(cfg, day, len(msgs), now_utc, rng)
    approved = skipped = 0
    for i, msg in enumerate(msgs):
        if i < len(slots):
            msg.status, msg.scheduled_at, msg.approved_at, msg.batch_date = "approved", slots[i], now_utc, day.isoformat()
            approved += 1
        else:
            msg.status, msg.error = "skipped", "Gönderim penceresine sığmadı"
            skipped += 1
    if approved and not cfg.get("warmup_start"):
        save_settings(db, org_id, config={"warmup_start": day.isoformat()})
    db.commit()
    return {"approved": approved, "skipped": skipped}


def auto_plan(db: Session, org_id: int, *, now_utc: Optional[datetime] = None, rng: Optional[random.Random] = None) -> dict[str, Any]:
    """Günde bir kez (o gün hiç kayıt yoksa) partiyi kendiliğinden hazırlar; "auto_approve" açıksa onaylar da.
    Cron her dakika çağırır; pencere dışında, duraklatılmışken ya da bugün zaten parti varsa bir şey yapmaz."""
    now_utc = now_utc or datetime.utcnow()
    local = now_utc.replace(tzinfo=timezone.utc).astimezone(APP_TZ)
    _, cfg = get_settings(db, org_id)
    if cfg["paused"] or not cfg["categories"] or not cfg["template_ids"]:
        return {"action": "yok"}
    now_min = local.hour * 60 + local.minute
    if not minutes(cfg["window_start"]) <= now_min < minutes(cfg["window_end"]):
        return {"action": "pencere dışı"}
    today = db.query(OutreachMessage.id).filter(
        OutreachMessage.organization_id == org_id, OutreachMessage.batch_date == local.date().isoformat()
    ).first()
    if today:
        # Sahip partiyi elle hazırladıysa ve otomatik onay açıksa, onay bekleyenler pencerede onaylanır.
        if cfg.get("auto_approve") and db.query(OutreachMessage.id).filter(
            OutreachMessage.organization_id == org_id,
            OutreachMessage.batch_date == local.date().isoformat(),
            OutreachMessage.status == "planned",
        ).first():
            return {"action": "onaylandı", "approved": approve(db, org_id, now_utc=now_utc, rng=rng)}
        return {"action": "bugün hazırlandı"}
    result = prepare_batch(db, org_id, now_utc=now_utc, rng=rng)
    out: dict[str, Any] = {"action": "hazırlandı", **result}
    if result.get("created") and cfg.get("auto_approve"):
        out["approved"] = approve(db, org_id, now_utc=now_utc, rng=rng)
        out["action"] = "hazırlandı ve onaylandı"
    return out


def cancel(db: Session, org_id: int, ids: list[int]) -> int:
    n = (
        db.query(OutreachMessage)
        .filter(
            OutreachMessage.organization_id == org_id,
            OutreachMessage.id.in_(ids),
            OutreachMessage.status.in_(("planned", "approved")),
        )
        .update({"status": "cancelled"}, synchronize_session=False)
    )
    db.commit()
    return n
