"""Ajan ekibi adım 3: gelen kutusu API'si ve onay etkileri."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agents.store import EvidenceIn, get_settings, load_json, record_finding
from auth import verify_token
from database import (
    AgentFinding,
    AgentRun,
    AgentSetting,
    Base,
    CategoryModel,
    FindingEvidence,
    Lead,
    LeadActivity,
    Task,
    User,
    get_db,
)
from main import app

PAGE = "Kılıç Berber — Serdivan, Sakarya. Telefon 0532 111 22 33"


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[
        User.__table__, CategoryModel.__table__, Lead.__table__, LeadActivity.__table__, Task.__table__,
        AgentSetting.__table__, AgentRun.__table__, AgentFinding.__table__, FindingEvidence.__table__,
    ])
    s = sessionmaker(bind=engine)()
    s.add_all([
        User(id=1, username="owner", email="o@x.test", password_hash="x", role="owner"),
        User(id=2, username="emp", email="e@x.test", password_hash="x", role="employee", owner_id=1),
        User(id=9, username="other", email="z@x.test", password_hash="x", role="owner"),
    ])
    s.add(CategoryModel(user_id=1, id="berber", label="Berberler", icon="scissors"))
    s.add(Lead(id=10, user_id=1, category="berber", isletme_adi="Alaz Berber"))
    s.commit()
    yield s
    s.close()


@pytest.fixture()
def as_user(db):
    state = {"id": 1}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[verify_token] = lambda: db.get(User, state["id"])
    client = TestClient(app)

    def switch(user_id: int) -> TestClient:
        state["id"] = user_id
        return client

    yield switch
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(verify_token, None)


def _candidate(db, key="place:abc", org=1):
    f = record_finding(
        db, org_id=org, agent_key="lead_hunter", finding_type="lead_candidate", title="Kılıç Berber",
        summary="Serdivan'da, Google'da 4,7 puan", dedupe_key=key,
        payload={"isletme_adi": "Kılıç Berber", "category": "berber", "sehir": "Sakarya",
                 "whatsapp": "0532 111 22 33", "google_place_id": key},
        evidence=[EvidenceIn(source_kind="places", source_url="https://maps.example/abc", quote="0532 111 22 33",
                             field="phone", source_text=PAGE)],
    )
    db.commit()
    return f


def _followup(db):
    f = record_finding(
        db, org_id=1, agent_key="sales_follower", finding_type="followup_task", title="Alaz Berber'i ara",
        summary="Teklif 6 gündür yanıtsız", dedupe_key="lead:10:2026-12-08", lead_id=10,
        payload={"lead_id": 10, "title": "Alaz Berber'i ara", "due_date": "2026-12-09"},
        evidence=[EvidenceIn(source_kind="crm", quote="Teklif verildi: 2026-12-02", trusted=True)],
    )
    db.commit()
    return f


def test_list_agents_defaults_off(as_user):
    r = as_user(1).get("/api/agents")
    assert r.status_code == 200
    body = r.json()
    keys = [a["key"] for a in body["agents"]]
    assert keys[0] == "lead_hunter" and all(a["mode"] == "off" for a in body["agents"])
    assert body["tokens"]["quota"] == 300_000
    assert any(x["id"] == "yanlis_bilgi" for x in body["reject_reasons"])


def test_agents_api_owner_only(as_user):
    assert as_user(2).get("/api/agents").status_code == 403
    assert as_user(2).get("/api/agents/findings").status_code == 403


def test_unwritten_agent_cannot_be_switched_on(as_user, monkeypatch):
    from agents.orchestrator import RUNNERS

    monkeypatch.delitem(RUNNERS, "lead_hunter", raising=False)
    c = as_user(1)
    assert c.patch("/api/agents/lead_hunter", json={"mode": "shadow"}).status_code == 400
    assert c.patch("/api/agents/lead_hunter", json={"mode": "off"}).status_code == 200
    hunter = next(a for a in c.get("/api/agents").json()["agents"] if a["key"] == "lead_hunter")
    assert hunter["implemented"] is False


def test_patch_settings_validates(as_user, monkeypatch):
    from agents.orchestrator import RUNNERS

    monkeypatch.setitem(RUNNERS, "lead_hunter", lambda ctx: None)
    c = as_user(1)
    r = c.patch("/api/agents/lead_hunter", json={"mode": "shadow", "schedule": "30  3 * * *", "daily_budget": {"places": 5}})
    assert r.status_code == 200
    a = r.json()
    assert a["mode"] == "shadow" and a["schedule"] == "30 3 * * *" and a["daily_budget"]["places"] == 5
    assert c.patch("/api/agents/lead_hunter", json={"schedule": "99 * * * *"}).status_code == 422
    assert c.patch("/api/agents/lead_hunter", json={"mode": "turbo"}).status_code == 422
    assert c.patch("/api/agents/lead_hunter", json={"daily_budget": {"gpu": 3}}).status_code == 422
    assert c.patch("/api/agents/nope", json={"mode": "on"}).status_code == 404


def test_inbox_lists_with_evidence_and_is_org_scoped(as_user, db):
    _candidate(db)
    _candidate(db, key="place:other", org=9)
    rows = as_user(1).get("/api/agents/findings").json()
    assert len(rows) == 1
    f = rows[0]
    assert f["type_label"] == "Aday işletme" and f["confidence"] == "verified"
    assert f["evidence"][0]["quote"] == "0532 111 22 33" and f["evidence"][0]["verified"] is True
    assert "sehir" in f["editable_fields"]
    assert as_user(9).post(f"/api/agents/findings/{f['id']}/approve", json={}).status_code == 404


def test_approve_lead_candidate_creates_lead(as_user, db):
    f = _candidate(db)
    r = as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "approved" and out["effect_ref"].startswith("lead:")
    lead = db.query(Lead).filter(Lead.google_place_id == "place:abc").one()
    assert lead.isletme_adi == "Kılıç Berber" and lead.source == "agent:lead_hunter" and lead.user_id == 1
    assert db.query(LeadActivity).filter(LeadActivity.lead_id == lead.id, LeadActivity.title == "Ajan önerisi onaylandı").count() == 1
    # İkinci karar verilemez
    assert as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={}).status_code == 400


def test_approve_with_edits_marks_edited(as_user, db):
    f = _candidate(db)
    r = as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={"edits": {"sehir": "Serdivan"}, "note": "ilçe"})
    assert r.json()["status"] == "edited"
    assert db.query(Lead).filter(Lead.google_place_id == "place:abc").one().sehir == "Serdivan"
    f2 = _candidate(db, key="place:zzz")
    bad = as_user(1).post(f"/api/agents/findings/{f2.id}/approve", json={"edits": {"google_place_id": "x"}})
    assert bad.status_code == 400


def test_duplicate_place_is_refused(as_user, db):
    db.add(Lead(user_id=1, category="berber", isletme_adi="Kılıç Berber", google_place_id="place:abc"))
    db.commit()
    f = _candidate(db)
    assert as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={}).status_code == 409
    assert db.get(AgentFinding, f.id).status == "new"


def test_approve_followup_creates_task(as_user, db):
    f = _followup(db)
    r = as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={})
    assert r.status_code == 200, r.text
    task = db.query(Task).one()
    assert task.lead_id == 10 and task.source == "agent" and task.assignee_user_id == 1
    assert task.due_date.isoformat() == "2026-12-09"


def test_message_draft_is_logged_not_sent(as_user, db):
    f = record_finding(db, org_id=1, agent_key="sales_follower", finding_type="message_draft", title="Hatırlatma",
                       dedupe_key="draft:10:1", lead_id=10,
                       payload={"lead_id": 10, "channel": "WhatsApp", "body": "Merhaba, teklifimizi hatırlatmak isteriz."},
                       evidence=[EvidenceIn(source_kind="crm", quote="Teklif verildi", trusted=True)])
    db.commit()
    r = as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={"edits": {"body": "Merhaba, teklifimizi hatırlatırız."}})
    assert r.json()["status"] == "edited"
    act = db.query(LeadActivity).filter(LeadActivity.lead_id == 10).one()
    assert act.title == "Mesaj taslağı (gönderilmedi)" and act.message_body == "Merhaba, teklifimizi hatırlatırız."


def test_segment_suggestion_updates_hunter_targets(as_user, db):
    seg = {"sector": "berber", "city": "Sakarya", "district": "", "category": "berber", "priority": "orta"}
    f = record_finding(db, org_id=1, agent_key="market_researcher", finding_type="segment_suggestion",
                       title="Yüzme kulüpleri", dedupe_key="seg:yuzme:sakarya", payload={"segment": seg},
                       evidence=[EvidenceIn(source_kind="web_page", source_url="https://x", quote="yüzme", source_text="yüzme kulübü")])
    db.commit()
    as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={})
    assert load_json(get_settings(db, 1, "lead_hunter").config_json, {})["segments"] == [{**seg, "active": True}]


def test_reject_and_bulk_reject(as_user, db):
    f = _candidate(db)
    c = as_user(1)
    assert c.post(f"/api/agents/findings/{f.id}/reject", json={"reason": "uydurma"}).status_code == 400
    r = c.post(f"/api/agents/findings/{f.id}/reject", json={"reason": "ilgisiz", "note": "zincir dükkan"})
    assert r.json()["status"] == "rejected" and r.json()["decision_reason"] == "ilgisiz"
    _candidate(db, key="place:2")
    _candidate(db, key="place:3")
    assert c.post("/api/agents/lead_hunter/reject-pending", json={"reason": "zamani_degil"}).json() == {"rejected": 2}
    assert c.get("/api/agents/findings").json() == []
    assert len(c.get("/api/agents/findings?status=rejected").json()) == 3
    agents = c.get("/api/agents").json()["agents"]
    hunter = next(a for a in agents if a["key"] == "lead_hunter")
    assert hunter["approval_rate_30d"] == 0.0 and hunter["decided_30d"] == 3


def test_old_hunter_finding_moves_instagram_from_website_on_approve(as_user, db):
    f = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate", title="Olympia Yüzme",
                       dedupe_key="place:olympia", payload={"isletme_adi": "Olympia Yüzme", "category": "berber",
                       "website": "https://instagram.com/olympiaswimm?igshid=ZDdk", "google_place_id": "olympia"},
                       evidence=[EvidenceIn(source_kind="places", source_url="https://maps/o", quote="Olympia Yüzme", source_text="Olympia Yüzme")])
    db.commit()
    assert as_user(1).post(f"/api/agents/findings/{f.id}/approve", json={}).status_code == 200
    lead = db.query(Lead).filter(Lead.google_place_id == "olympia").one()
    assert lead.instagram == "@olympiaswimm"


def test_bulk_approve_continues_past_failures(as_user, db):
    db.add(Lead(user_id=1, category="berber", isletme_adi="Kılıç Berber", google_place_id="place:dup"))
    db.commit()
    ok1 = _candidate(db, key="place:b1")
    dup = _candidate(db, key="place:dup")  # zaten müşteri listesinde → onaylanamaz
    ok2 = _followup(db)
    other = _candidate(db, key="place:other", org=2)  # başka kuruluş
    c = as_user(1)
    r = c.post("/api/agents/findings/bulk", json={"action": "approve", "ids": [ok1.id, dup.id, ok2.id, other.id]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["done"] == [ok1.id, ok2.id]
    assert {x["id"] for x in out["failed"]} == {dup.id, other.id}
    assert any("zaten müşteri listesinde" in x["detail"] for x in out["failed"])
    assert db.get(AgentFinding, dup.id).status == "new"
    assert db.get(AgentFinding, other.id).status == "new"
    assert db.query(Lead).filter(Lead.google_place_id == "place:b1").count() == 1


def test_bulk_reject_needs_reason_and_limits(as_user, db):
    a, b = _candidate(db, key="place:r1"), _candidate(db, key="place:r2")
    c = as_user(1)
    assert c.post("/api/agents/findings/bulk", json={"action": "reject", "ids": [a.id]}).status_code == 400
    assert c.post("/api/agents/findings/bulk", json={"action": "sil", "ids": [a.id]}).status_code == 400
    assert c.post("/api/agents/findings/bulk", json={"action": "reject", "ids": []}).status_code == 422
    r = c.post("/api/agents/findings/bulk", json={"action": "reject", "ids": [a.id, b.id, a.id], "reason": "ilgisiz"})
    assert r.json() == {"done": [a.id, b.id], "failed": []}
    assert db.get(AgentFinding, b.id).decision_reason == "ilgisiz"
