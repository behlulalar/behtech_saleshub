"""Gelen WhatsApp cevaplarının işlenmesi."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, CategoryModel, Lead, LeadActivity, OutreachMessage, User
from outreach import inbound

ORG = 1


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner", display_name="B"))
    s.add(CategoryModel(user_id=ORG, id="berber", label="Berberler", icon="x"))
    s.add(Lead(id=10, user_id=ORG, category="berber", isletme_adi="Usta", whatsapp="0530 588 54 09", durum="Yeni"))
    s.add(OutreachMessage(organization_id=ORG, lead_id=10, phone="905305885409", body="x", status="sent", batch_date="2026-12-15"))
    s.commit()
    yield s
    s.close()


def payload(text="Merhaba, detay alabilir miyim?", jid="905305885409@s.whatsapp.net", from_me=False, **extra):
    data = {"key": {"remoteJid": jid, "fromMe": from_me, "id": "A1"}, "message": {"conversation": text}}
    data["key"].update(extra)
    return {"event": "messages.upsert", "instance": "saleshub", "data": data}


def test_reply_marks_message_lead_and_logs_activity(db):
    assert inbound.handle_payload(db, payload()) == {"seen": 1, "matched": 1}
    assert db.query(OutreachMessage).one().status == "replied"
    lead = db.get(Lead, 10)
    assert lead.durum == "İletişime Geçildi"
    act = db.query(LeadActivity).filter_by(activity_type="cevap_geldi").one()
    assert "detay" in act.description


def test_negative_reply_sets_olumsuz(db):
    inbound.handle_payload(db, payload("İlgilenmiyorum, yazmayın lütfen"))
    lead = db.get(Lead, 10)
    assert lead.durum == "Olumsuz" and lead.olumsuz_sebep == "ilgisiz"


def test_own_messages_unknown_numbers_and_lid_are_ignored(db):
    assert inbound.handle_payload(db, payload(from_me=True))["matched"] == 0
    assert inbound.handle_payload(db, payload(jid="905001112233@s.whatsapp.net"))["matched"] == 0
    assert inbound.handle_payload(db, payload(jid="123456789@lid"))["matched"] == 0
    assert db.get(Lead, 10).durum == "Yeni"


def test_lid_with_alt_phone_matches(db):
    p = payload(jid="123456789@lid", remoteJidAlt="905305885409@s.whatsapp.net")
    assert inbound.handle_payload(db, p)["matched"] == 1


def test_only_first_reply_is_logged_but_later_refusal_is_applied(db):
    inbound.handle_payload(db, payload("Merhaba"))
    assert inbound.handle_payload(db, payload("yarın bakarız"))["matched"] == 0
    assert db.query(LeadActivity).filter_by(activity_type="cevap_geldi").count() == 1
    assert db.get(Lead, 10).durum == "İletişime Geçildi"
    assert inbound.handle_payload(db, payload("aslında ilgilenmiyorum"))["matched"] == 1
    assert db.get(Lead, 10).durum == "Olumsuz"
    assert db.query(LeadActivity).filter_by(activity_type="cevap_geldi").count() == 2


def test_retry_does_not_duplicate_and_does_not_reopen_status(db):
    inbound.handle_payload(db, payload())
    assert inbound.handle_payload(db, payload())["matched"] == 0
    assert db.query(LeadActivity).filter_by(activity_type="cevap_geldi").count() == 1


def test_garbage_and_other_events_never_raise(db):
    for bad in (None, [], "x", {"data": 5}, {"event": "connection.update", "data": {"state": "open"}}, {"data": {"key": 3}}):
        inbound.handle_payload(db, bad)
    assert db.get(Lead, 10).durum == "Yeni"


def test_lid_without_alt_is_resolved_via_resolver(db):
    p = payload(jid="223651932672007@lid")
    assert inbound.handle_payload(db, p)["matched"] == 0
    assert inbound.handle_payload(db, payload(jid="223651932672007@lid"), lambda lid: "905305885409")["matched"] == 1


def test_resolver_failure_is_swallowed(db):
    def boom(lid):
        raise RuntimeError("evolution down")

    assert inbound.handle_payload(db, payload(jid="1@lid"), boom)["matched"] == 0
