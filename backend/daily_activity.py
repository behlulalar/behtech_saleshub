"""Günlük aktivite sayıları (iletişim / demo / teklif / olumsuz) ve durum toplamları."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from analytics import CONTACT_ACTIVITY_TYPES, _parse_lead_date
from app_timezone import utc_naive_to_local_date
from database import Lead, LeadActivity

STATUS_CONTACTED = "İletişime Geçildi"
STATUS_DEMO = "Demo Gönderildi"
STATUS_OFFER = "Teklif Verildi"
STATUS_NEGATIVE = "Olumsuz"

TRACKED_STATUSES = (STATUS_CONTACTED, STATUS_DEMO, STATUS_OFFER, STATUS_NEGATIVE)

_TRACKED_ACTIVITY_TYPES = set(CONTACT_ACTIVITY_TYPES) | {"teklif_verildi", "durum_degisti"}


def build_activity_counts(db: Session, user_id: int, day: date) -> dict[str, int]:
    """Seçilen günde (İstanbul takvimi) işlem yapılan benzersiz lead sayıları."""
    contacted: set[int] = set()
    demo: set[int] = set()
    offer: set[int] = set()
    negative: set[int] = set()

    for lead_id, first_msg in db.query(Lead.id, Lead.ilk_mesaj_tarihi).filter(Lead.user_id == user_id):
        if _parse_lead_date(first_msg or "") == day:
            contacted.add(lead_id)

    # UTC saklanan zamanlar için güvenli bir pencere; kesin süzme yerel güne göre yapılır.
    start = datetime.combine(day - timedelta(days=1), datetime.min.time())
    end = datetime.combine(day + timedelta(days=2), datetime.min.time())
    rows = (
        db.query(
            LeadActivity.lead_id,
            LeadActivity.activity_type,
            LeadActivity.description,
            LeadActivity.activity_date,
        )
        .join(Lead, Lead.id == LeadActivity.lead_id)
        .filter(
            Lead.user_id == user_id,
            LeadActivity.activity_type.in_(_TRACKED_ACTIVITY_TYPES),
            LeadActivity.activity_date >= start,
            LeadActivity.activity_date < end,
        )
        .all()
    )
    for lead_id, activity_type, description, activity_date in rows:
        if not activity_date or utc_naive_to_local_date(activity_date) != day:
            continue
        if activity_type in CONTACT_ACTIVITY_TYPES:
            contacted.add(lead_id)
        if activity_type == "demo_gonderildi":
            demo.add(lead_id)
        elif activity_type == "teklif_verildi":
            offer.add(lead_id)
        elif activity_type == "durum_degisti" and (description or "").strip().endswith(f"→ {STATUS_NEGATIVE}"):
            negative.add(lead_id)

    return {
        "iletisim": len(contacted),
        "demo": len(demo),
        "teklif": len(offer),
        "olumsuz": len(negative),
    }


def build_status_totals(db: Session, user_id: int) -> dict[str, int]:
    """Şu an ilgili durumda bulunan toplam lead sayıları."""
    counts: dict[str, int] = defaultdict(int)
    for (durum,) in db.query(Lead.durum).filter(Lead.user_id == user_id):
        if durum in TRACKED_STATUSES:
            counts[durum] += 1
    return {status: counts.get(status, 0) for status in TRACKED_STATUSES}
