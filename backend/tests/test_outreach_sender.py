"""Gönderici: sınırlar, tek seferlik gönderim, ön kontroller, otomatik duraklatma (sahte Evolution istemcisi)."""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app_timezone import APP_TZ
from database import Base, CategoryModel, CustomMessageTemplate, Lead, LeadActivity, OutreachMessage, User
from outreach import planner
from outreach.evolution import EvolutionClient, EvolutionError
from outreach.sender import send_due

ORG = 1
DAY = date(2026, 12, 15)


def utc(hh: int, mm: int = 0) -> datetime:
    return datetime(DAY.year, DAY.month, DAY.day, hh, mm, tzinfo=APP_TZ).astimezone(timezone.utc).replace(tzinfo=None)


class FakeClient:
    def __init__(self, state="open", registered=True, fail=None):
        self.state, self.registered, self.fail, self.sent = state, registered, fail, []

    def connection_state(self):
        return self.state

    def is_registered(self, number):
        return self.registered

    def send_text(self, number, text, delay_ms=0):
        if self.fail:
            raise self.fail
        self.sent.append((number, text))

        class R:
            message_id = "WAID1"

        return R()


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner", display_name="Behlül"))
    s.add(CategoryModel(user_id=ORG, id="berber", label="Berberler", icon="x"))
    s.add(CustomMessageTemplate(user_id=ORG, name="Tanıtım A", body="{hitap}, selamlar!"))
    s.commit()
    planner.save_settings(s, ORG, mode="on", config={"categories": ["berber"], "template_ids": [1]})
    yield s
    s.close()


def queue(db, n=3):
    for i in range(n):
        db.add(Lead(user_id=ORG, isletme_adi=f"B{i}", category="berber", durum="Yeni", whatsapp=f"053211122{i:02d}", yetkili="Ali"))
    db.commit()
    planner.prepare_batch(db, ORG, now_utc=utc(8), rng=random.Random(1))
    planner.approve(db, ORG, now_utc=utc(9), rng=random.Random(2))


def test_sends_once_logs_activity_and_respects_min_delay(db):
    queue(db)
    c = FakeClient()
    r = send_due(db, ORG, client=c, now_utc=utc(19, 0))
    assert r["action"] == "gönderildi" and len(c.sent) == 1
    assert c.sent[0][0].startswith("90532")
    act = db.query(LeadActivity).one()
    assert act.activity_type == "mesaj_gonderildi" and act.channel == "whatsapp" and act.message_variant == "Tanıtım A"
    lead = db.get(Lead, act.lead_id)
    assert lead.durum == "İletişime Geçildi" and lead.ilk_iletisim_kanali == "WhatsApp"
    assert lead.ilk_mesaj_tarihi and len(lead.ilk_mesaj_saati) == 5
    assert send_due(db, ORG, client=c, now_utc=utc(19, 1))["action"] == "bekleme süresi"
    assert len(c.sent) == 1


def test_off_paused_outside_window_and_cap(db):
    queue(db)
    c = FakeClient()
    assert send_due(db, ORG, client=c, now_utc=utc(10))["action"] == "pencere dışı"
    planner.save_settings(db, ORG, config={"paused": True})
    assert send_due(db, ORG, client=c, now_utc=utc(19))["action"] == "duraklatılmış"
    planner.save_settings(db, ORG, config={"paused": False}, mode="dry")
    assert send_due(db, ORG, client=c, now_utc=utc(19))["action"] == "kapalı"
    assert c.sent == []


def test_daily_cap_with_warmup(db):
    queue(db, 3)
    planner.save_settings(db, ORG, config={"daily_cap": 1, "warmup_start_cap": 1})
    c = FakeClient()
    assert send_due(db, ORG, client=c, now_utc=utc(19, 0))["action"] == "gönderildi"
    assert send_due(db, ORG, client=c, now_utc=utc(20, 0))["action"] == "günlük sınır doldu"


def test_disconnected_or_unregistered(db):
    queue(db, 2)
    assert send_due(db, ORG, client=FakeClient(state="close"), now_utc=utc(19))["action"] == "bağlı değil"
    assert db.query(OutreachMessage).filter_by(status="approved").count() == 2  # denenmedi
    r = send_due(db, ORG, client=FakeClient(registered=False), now_utc=utc(19))
    assert r["action"] == "atlandı" and db.query(OutreachMessage).filter_by(status="skipped").count() == 1


def test_lead_changed_meanwhile_is_skipped(db):
    queue(db, 1)
    db.query(Lead).update({"durum": "Müşteri"})
    db.commit()
    c = FakeClient()
    assert send_due(db, ORG, client=c, now_utc=utc(19))["action"] == "atlandı" and c.sent == []


def test_uncertain_failure_is_never_resent_and_three_failures_pause(db):
    queue(db, 5)
    c = FakeClient(fail=EvolutionError("zaman aşımı", definite=False))
    t = utc(19, 0)
    first = send_due(db, ORG, client=c, now_utc=t)
    assert first["action"] == "hata"
    m = db.query(OutreachMessage).filter_by(status="failed").one()
    assert m.error.startswith("Sonuç belirsiz")
    send_due(db, ORG, client=c, now_utc=t + timedelta(minutes=10))
    r = send_due(db, ORG, client=c, now_utc=t + timedelta(minutes=20))
    assert r["action"] == "otomatik duraklatıldı"
    assert planner.get_settings(db, ORG)[1]["paused"] is True
    assert db.query(OutreachMessage).filter_by(status="sent").count() == 0


def test_yesterdays_approved_messages_expire(db):
    queue(db, 1)
    r = send_due(db, ORG, client=FakeClient(), now_utc=utc(19) + timedelta(days=1))
    assert db.query(OutreachMessage).one().status == "skipped"


def test_client_uses_flat_then_nested_body_and_hides_key():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json as _j
        body = _j.loads(request.content)
        calls.append(body)
        assert request.headers["apikey"] == "SECRETKEY"
        if "textMessage" not in body:
            return httpx.Response(400, text="textMessage required SECRETKEY")
        return httpx.Response(201, json={"key": {"id": "ABC"}})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    c = EvolutionClient("http://evo", "salehub", "SECRETKEY", http=http)
    assert c.send_text("905321112233", "x").message_id == "ABC"
    assert "textMessage" not in calls[0] and "textMessage" in calls[1]
    c.send_text("905321112233", "y")  # hatırlandı: doğrudan iç içe
    assert len(calls) == 3

    def boom(request):
        return httpx.Response(401, text="bad key SECRETKEY")

    bad = EvolutionClient("http://evo", "i", "SECRETKEY", http=httpx.Client(transport=httpx.MockTransport(boom)))
    with pytest.raises(EvolutionError) as e:
        bad.send_text("905321112233", "z")
    assert "SECRETKEY" not in str(e.value) and e.value.definite


def test_client_connect_qr_and_logout():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.url.path.endswith("/instance/connect/i"):
            return httpx.Response(200, json={"base64": "AAA", "pairingCode": "ABCD1234", "count": 1})
        return httpx.Response(200, json={})

    c = EvolutionClient("http://evo", "i", "K", http=httpx.Client(transport=httpx.MockTransport(handler)))
    r = c.connect_qr()
    assert r["qr"] == "data:image/png;base64,AAA" and r["pairing_code"] == "ABCD1234"
    c.logout()
    assert ("DELETE", "/instance/logout/i") in seen


def test_client_phone_for_lid_reads_remote_jid_alt():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[
            {"key": {"fromMe": False, "remoteJid": "1@lid"}},
            {"key": {"fromMe": True, "remoteJid": "1@lid", "remoteJidAlt": "905305885409@s.whatsapp.net"}},
        ])

    c = EvolutionClient("http://evo", "i", "K", http=httpx.Client(transport=httpx.MockTransport(handler)))
    assert c.phone_for_lid("1@lid") == "905305885409"
