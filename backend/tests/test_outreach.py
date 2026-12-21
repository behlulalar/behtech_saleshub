"""Otomatik ilk mesaj gönderimi: planlayıcı, ısınma, pencere, onay, doğrulama (gerçek gönderim yok)."""

from __future__ import annotations

import random
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app_timezone import APP_TZ
from database import Base, CategoryModel, CustomMessageTemplate, Lead, LeadActivity, OutreachMessage, User
from outreach import planner
from outreach.config import validate_config
from outreach.render import fill_template, format_hitap, to_msisdn

ORG = 1
DAY = date(2026, 12, 15)


def utc(day: date, hh: int, mm: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=APP_TZ).astimezone(timezone.utc).replace(tzinfo=None)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner", display_name="Behlül"))
    s.add(CategoryModel(user_id=ORG, id="berber", label="Berberler", icon="x"))
    s.add(CategoryModel(user_id=ORG, id="guzellik", label="Güzellik", icon="x", paused=True))
    s.add(CustomMessageTemplate(user_id=ORG, name="Tanıtım A", body="{hitap}, selamlar! Ben {personel_adi}."))
    s.add(CustomMessageTemplate(user_id=ORG, name="Tanıtım B", body="{salamlama}, kısa bir tanıtım."))
    s.commit()
    planner.save_settings(s, ORG, mode="dry", config={"categories": ["berber"], "template_ids": [1, 2]})
    yield s
    s.close()


def lead(db, name, phone="0532 111 22 33", category="berber", durum="Yeni", yetkili=""):
    row = Lead(user_id=ORG, isletme_adi=name, category=category, durum=durum, whatsapp=phone, yetkili=yetkili, sehir="Sakarya")
    db.add(row)
    db.commit()
    return row


def test_phone_and_hitap_rules():
    assert to_msisdn("0532 111 22 33") == "905321112233"
    assert to_msisdn("+90 (532) 111-22-33") == "905321112233"
    assert to_msisdn("0264 123 45 67") is None  # sabit hat
    assert to_msisdn("") is None
    assert format_hitap("ismail yılmaz", "X") == "İsmail bey"
    assert format_hitap("AYŞE HANIM", "X") == "Ayşe hanım"
    assert fill_template("{salamlama}", yetkili="Ayşe Hanım", isletme_adi="A", sehir="", personel_adi="B") == "Merhaba Ayşe Hanım"
    assert format_hitap("", "Kuaför Ali") == "Kuaför Ali"
    assert fill_template("{hitap} {x}", yetkili="Ali", isletme_adi="A", sehir="", personel_adi="B") == "Ali bey {x}"


def test_validation_rejects_unsafe_values():
    with pytest.raises(ValueError):
        validate_config({"daily_cap": 500})
    with pytest.raises(ValueError):
        validate_config({"min_delay_min": 0})
    with pytest.raises(ValueError):
        validate_config({"min_delay_min": 9, "max_delay_min": 5})
    with pytest.raises(ValueError):
        validate_config({"window_start": "20:00", "window_end": "20:10"})
    assert validate_config({})["window_start"] == "18:30"


def test_warmup_ramps_weekly_and_caps():
    cfg = validate_config({"warmup_start": "2026-12-01"})
    assert planner.effective_cap(cfg, date(2026, 12, 3)) == 5
    assert planner.effective_cap(cfg, date(2026, 12, 9)) == 10
    assert planner.effective_cap(cfg, date(2027, 3, 1)) == 20
    assert planner.effective_cap(validate_config({}), DAY) == 5  # henüz onay yok


def test_prepare_spreads_slots_inside_window_and_rotates_templates(db):
    for i in range(8):
        lead(db, f"Berber {i}", phone=f"053211122{i:02d}", yetkili="Ali")
    r = planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9), rng=random.Random(1))
    assert r["created"] == 5  # ısınma: ilk gün 5
    msgs = db.query(OutreachMessage).order_by(OutreachMessage.scheduled_at).all()
    assert all(m.status == "planned" for m in msgs)
    assert msgs[0].scheduled_at >= utc(DAY, 18, 30)
    assert msgs[-1].scheduled_at <= utc(DAY, 20, 30)
    gaps = [(b.scheduled_at - a.scheduled_at).total_seconds() / 60 for a, b in zip(msgs, msgs[1:])]
    assert all(4 <= g <= 10 for g in gaps)
    assert [m.variant for m in msgs[:2]] == ["Tanıtım A", "Tanıtım B"]
    assert msgs[0].body == "Ali bey, selamlar! Ben Behlül."


def test_eligibility_filters(db):
    ok = lead(db, "Uygun")
    lead(db, "Sabit hat", phone="0264 123 45 67")
    lead(db, "Yeni değil", durum="Takip Bekliyor")
    lead(db, "Beklemede kategori", category="guzellik")
    messaged = lead(db, "Daha önce yazıldı", phone="0533 222 33 44")
    db.add(LeadActivity(user_id=ORG, lead_id=messaged.id, activity_type="mesaj_gonderildi", title="x"))
    db.commit()
    lead(db, "Aynı numara", phone="+90 532 111 22 33")  # uygun lead ile aynı numara
    planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9), rng=random.Random(1))
    assert [m.lead_id for m in db.query(OutreachMessage).all()] == [ok.id]


def test_no_double_planning_and_cancel_frees_lead(db):
    row = lead(db, "Tek")
    planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9), rng=random.Random(1))
    assert planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9), rng=random.Random(2))["created"] == 0
    m = db.query(OutreachMessage).one()
    assert planner.cancel(db, ORG, [m.id]) == 1
    planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9), rng=random.Random(3))
    assert db.query(OutreachMessage).filter_by(lead_id=row.id, status="planned").count() == 1


def test_approve_in_the_morning_keeps_evening_window_and_sets_warmup(db):
    for i in range(3):
        lead(db, f"B{i}", phone=f"053211122{i:02d}")
    planner.prepare_batch(db, ORG, now_utc=utc(DAY, 8), rng=random.Random(1))
    r = planner.approve(db, ORG, now_utc=utc(DAY, 9), rng=random.Random(4))
    assert r == {"approved": 3, "skipped": 0}
    msgs = db.query(OutreachMessage).all()
    assert all(m.status == "approved" and m.scheduled_at >= utc(DAY, 18, 30) for m in msgs)
    assert planner.get_settings(db, ORG)[1]["warmup_start"] == DAY.isoformat()


def test_late_approval_skips_what_does_not_fit_the_window(db):
    for i in range(4):
        lead(db, f"B{i}", phone=f"053211122{i:02d}")
    planner.prepare_batch(db, ORG, now_utc=utc(DAY, 8), rng=random.Random(1))
    r = planner.approve(db, ORG, now_utc=utc(DAY, 20, 25), rng=random.Random(5))
    assert r["approved"] >= 1 and r["skipped"] >= 1
    assert db.query(OutreachMessage).filter_by(status="skipped").count() == r["skipped"]


def test_paused_and_missing_template_do_nothing(db):
    lead(db, "X")
    planner.save_settings(db, ORG, config={"paused": True})
    assert planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9))["created"] == 0
    planner.save_settings(db, ORG, config={"paused": False, "template_ids": []})
    assert planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9))["reason"] == "Şablon seçilmemiş"


def test_unknown_variable_is_not_sent(db):
    db.add(CustomMessageTemplate(user_id=ORG, name="Bozuk", body="{hitap} {fiyat} TL"))
    db.commit()
    lead(db, "X")
    planner.save_settings(db, ORG, config={"template_ids": [3]})
    r = planner.prepare_batch(db, ORG, now_utc=utc(DAY, 9))
    assert r["created"] == 0 and r["skipped_unresolved"] == 1


def test_auto_plan_prepares_once_a_day_inside_window(db):
    for i in range(3):
        lead(db, f"Salon {i}", phone=f"0532 111 22 3{i}")
    assert planner.auto_plan(db, ORG, now_utc=utc(DAY, 10))["action"] == "pencere dışı"
    first = planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 40), rng=random.Random(1))
    assert first["action"] == "hazırlandı" and first["created"] == 3
    assert db.query(OutreachMessage).filter_by(status="planned").count() == 3  # onay kutusu kapalı: onay bekler
    assert planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 45))["action"] == "bugün hazırlandı"


def test_auto_plan_with_auto_approve_approves(db):
    lead(db, "Salon", phone="0532 111 22 30")
    planner.save_settings(db, ORG, config={"auto_approve": True})
    res = planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 40), rng=random.Random(1))
    assert res["action"] == "hazırlandı ve onaylandı"
    assert db.query(OutreachMessage).filter_by(status="approved").count() == 1


def test_auto_plan_respects_pause(db):
    lead(db, "Salon")
    planner.save_settings(db, ORG, config={"paused": True})
    assert planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 40))["action"] == "yok"


def test_auto_plan_approves_manually_prepared_batch_when_auto_approve(db):
    lead(db, "Salon", phone="0532 111 22 30")
    planner.prepare_batch(db, ORG, now_utc=utc(DAY, 10), rng=random.Random(1))  # elle hazırlandı, onay bekliyor
    assert db.query(OutreachMessage).filter_by(status="planned").count() == 1
    assert planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 40))["action"] == "bugün hazırlandı"  # kutu kapalı
    planner.save_settings(db, ORG, config={"auto_approve": True})
    assert planner.auto_plan(db, ORG, now_utc=utc(DAY, 10))["action"] == "pencere dışı"
    res = planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 40), rng=random.Random(2))
    assert res["action"] == "onaylandı" and res["approved"]["approved"] == 1
    assert db.query(OutreachMessage).filter_by(status="approved").count() == 1


def test_feed_log_and_tomorrow_preview(db):
    from outreach import feed

    for i in range(3):
        lead(db, f"Salon {i}", phone=f"0532 111 22 3{i}")
    planner.save_settings(db, ORG, config={"auto_approve": True})
    planner.auto_plan(db, ORG, now_utc=utc(DAY, 18, 40), rng=random.Random(1))
    log = feed.build_log(db, ORG, DAY)
    kinds = {e["kind"] for e in log}
    assert {"batch", "approve"} <= kinds
    assert log[0]["at"] >= log[-1]["at"]
    cfg = planner.get_settings(db, ORG)[1]
    prev = feed.next_batch_preview(db, ORG, cfg, DAY, now_min=19 * 60)
    assert prev["day"] == "tomorrow" and prev["eligible"] == 0 and prev["next"] == []  # bugün zaten hazırlandı
    lead(db, "Yeni Salon", phone="0532 111 22 99")
    prev = feed.next_batch_preview(db, ORG, cfg, DAY, now_min=19 * 60)
    assert prev["eligible"] == 1 and prev["next"] == ["Yeni Salon"] and prev["count"] == 1


def test_next_batch_is_today_until_batch_exists_and_window_ends(db):
    from outreach import feed

    lead(db, "Salon")
    cfg = planner.get_settings(db, ORG)[1]
    assert feed.next_batch_preview(db, ORG, cfg, DAY, now_min=2 * 60)["day"] == "today"
    assert feed.next_batch_preview(db, ORG, cfg, DAY, now_min=21 * 60)["day"] == "tomorrow"  # pencere bitti


def test_unregistered_number_and_stuck_sending_are_not_planned_again(db):
    a, b = lead(db, "Kayıtsız", "0532 111 11 11"), lead(db, "Yarıda kalan", "0532 222 22 22")
    db.add(OutreachMessage(organization_id=ORG, lead_id=a.id, phone="905321111111", body="x", status="skipped",
                           error=planner.NOT_ON_WHATSAPP, batch_date="2026-12-14"))
    db.add(OutreachMessage(organization_id=ORG, lead_id=b.id, phone="905322222222", body="x", status="sending", batch_date="2026-12-14"))
    db.commit()
    _, cfg = planner.get_settings(db, ORG)
    assert planner.eligible_leads(db, ORG, cfg, 10) == []
    a.whatsapp = "0532 333 33 33"  # numara düzeltildi
    db.commit()
    assert [x.id for x, _ in planner.eligible_leads(db, ORG, cfg, 10)] == [a.id]
