"""Gelen WhatsApp cevaplarının işlenmesi."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, CategoryModel, Lead, LeadActivity, OutreachMessage, Task, User
from outreach import feed, inbound
from outreach.classify import classify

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


# --- Otomatik yanıt / demo isteği ayrımı --------------------------------------------------------------

AUTO_TEXT = "Merhaba! Berber Dükkanı'na hoş geldiniz. Size en kısa sürede dönüş yapacağım."


def _sent(db, seconds_ago):
    db.query(OutreachMessage).one().sent_at = datetime.utcnow() - timedelta(seconds=seconds_ago)
    db.commit()


def _acts(db, kind):
    return db.query(LeadActivity).filter_by(activity_type=kind).count()


@pytest.mark.parametrize("text,seconds,kind", [
    ("Merhaba! Men's Hair® hoş geldiniz. Randevu için lütfen alacağınız hizmeti, gün ve saatleri belirtiniz.", 6, "auto"),
    ("Selam Behlül! Sunduğun randevu sistemi kulağa harika geliyor ancak şu an sadece müşterilerimize hizmet veriyoruz.", 13, "auto"),
    ("Thank you for contacting Vip! Please let us know how we can help you.", 8, "auto"),
    ("Merhaba, mesajınız için teşekkürler. Sizi ekibimize yönlendirdim, bu chat üzerinden size dönüş yapacaklar.", 3600, "auto"),
    ("Sağol ağbim", 153, "other"),
    ("Merhaba teşekkürler kendimi programlamayı seviyorum.şuan düşünmüyorum. İyi çalışmalar dilerim", 56935, "negative"),
    ("Videoyu atın", 12, "demo"),
    ("VİDEO GÖNDERİN", 400, "demo"),
    ("Olur, gönderin", 400, "demo"),
    ("Merhaba, evet lütfen", 400, "demo"),
    ("Gerek yok, direkt fiyat verin", 400, "other"),
    ("Gerek yok teşekkürler", 400, "negative"),
    ("Bir daha anlatır mısınız?", 400, "other"),
    ("Mesaj atmanıza sevindim", 400, "other"),
    ("İLGİLENMİYORUM", 5, "negative"),
    ("Video istemiyorum", 400, "negative"),
    ("Aylık ne kadar?", None, "other"),
])
def test_classify(text, seconds, kind):
    assert classify(text, seconds) == kind


def test_auto_reply_is_not_a_reply_and_real_one_after_it_counts(db):
    _sent(db, 8)
    assert inbound.handle_payload(db, payload(AUTO_TEXT))["matched"] == 1
    assert db.query(OutreachMessage).one().status == "sent"
    assert (_acts(db, "otomatik_yanit"), _acts(db, "cevap_geldi")) == (1, 0)
    _sent(db, 900)
    assert inbound.handle_payload(db, payload("Merhaba, yarın konuşalım"))["matched"] == 1
    assert db.query(OutreachMessage).one().status == "replied"
    assert db.query(Task).count() == 0


def test_demo_request_opens_one_task_even_after_old_auto_reply(db):
    # Eski kayıt: otomatik yanıt "cevap geldi" diye yazılmış, sahip "cevap yok" ile kapatmış
    _sent(db, 5000)
    msg, lead = db.query(OutreachMessage).one(), db.get(Lead, 10)
    msg.status, lead.durum, lead.olumsuz_sebep = "replied", "Olumsuz", "cevap_yok"
    db.add(LeadActivity(user_id=ORG, lead_id=10, activity_type="cevap_geldi", title="x", description=AUTO_TEXT,
                        created_at=msg.sent_at + timedelta(seconds=8)))
    db.commit()
    assert feed.totals(db, ORG, feed.reply_kinds(db, ORG)) == {"sent": 1, "real": 0, "demo": 0, "auto": 1}
    inbound.handle_payload(db, payload("Videoyu atar mısınız"))
    inbound.handle_payload(db, payload("video bekliyorum"))
    task = db.query(Task).one()
    assert task.lead_id == 10 and "demo videosunu gönder" in task.title and task.completed_at is None
    assert (lead.durum, lead.olumsuz_sebep) == ("İletişime Geçildi", "")
    assert feed.waiting_replies(db, ORG)[0]["kind"] == "demo"
    assert feed.totals(db, ORG, feed.reply_kinds(db, ORG))["demo"] == 1


def test_owner_video_marks_demo_sent_and_first_reply_after_it_is_kept(db):
    _sent(db, 5000)
    inbound.handle_payload(db, payload("Olur gönderin"))
    video = payload(from_me=True)
    video["data"]["message"] = {"videoMessage": {}}
    assert inbound.handle_payload(db, video)["matched"] == 1
    assert inbound.handle_payload(db, video)["matched"] == 0
    lead = db.get(Lead, 10)
    assert lead.durum == "Demo Gönderildi" and lead.demo_gonderildi and lead.demo_tarihi
    assert db.query(Task).one().completed_at is not None
    assert feed.waiting_replies(db, ORG) == []
    db.query(LeadActivity).filter_by(activity_type="demo_gonderildi").one().created_at = datetime.utcnow() - timedelta(hours=1)
    db.query(LeadActivity).filter_by(activity_type="cevap_geldi").one().created_at = datetime.utcnow() - timedelta(hours=2)
    db.commit()
    assert inbound.handle_payload(db, payload("İzledim, güzelmiş"))["matched"] == 1
    assert inbound.handle_payload(db, payload("haftaya konuşalım"))["matched"] == 0
    assert lead.durum == "Demo Gönderildi"


def test_customer_status_is_never_changed_by_a_reply(db):
    db.get(Lead, 10).durum = "Müşteri"
    db.commit()
    inbound.handle_payload(db, payload("artık istemiyorum"))
    assert db.get(Lead, 10).durum == "Müşteri"
