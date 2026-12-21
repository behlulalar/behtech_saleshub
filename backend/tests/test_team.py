"""Ekip: atama, çalışanın görebildikleri, temas kaydı, Bugün ekranı ve ekip özeti."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app_timezone import local_today
from auth import create_access_token
from database import BusinessEvent, CategoryModel, Lead, LeadActivity, SessionLocal, Task, User
from main import app
from migrate_auth import run_migrations
from outreach import planner
from security import hash_password

client = TestClient(app)


def _auth(user: User) -> dict:
    token, _ = create_access_token(user.id, user.username, token_version=user.token_version or 0)
    return {"Authorization": f"Bearer {token}"}


class Org:
    def __init__(self, db):
        self.db = db
        self.tag = uuid.uuid4().hex[:8]
        self.owner = self._user("own", role="owner")
        self.ali = self._user("ali", role="employee", owner_id=self.owner.id, display_name="Ali")
        self.ece = self._user("ece", role="employee", owner_id=self.owner.id)
        db.add(CategoryModel(user_id=self.owner.id, id="berber", label="Berber"))
        db.add(CategoryModel(user_id=self.owner.id, id="kafe", label="Kafe"))
        db.commit()

    def _user(self, name, **kw):
        user = User(
            username=f"{name}_{self.tag}", email=f"{name}_{self.tag}@example.com",
            password_hash=hash_password("TestPass123!"), account_type="company", email_verified=True, **kw,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def lead(self, name="Usta Berber", **kw):
        lead = Lead(user_id=self.owner.id, isletme_adi=name, **{"category": "berber", "durum": "Yeni", **kw})
        self.db.add(lead)
        self.db.commit()
        self.db.refresh(lead)
        return lead

    def tasks(self, lead):
        self.db.expire_all()
        return self.db.query(Task).filter(Task.lead_id == lead.id).order_by(Task.id).all()

    def acts(self, lead):
        self.db.expire_all()
        return self.db.query(LeadActivity).filter(LeadActivity.lead_id == lead.id).order_by(LeadActivity.id).all()


@pytest.fixture
def org():
    db = SessionLocal()
    run_migrations(db)
    o = Org(db)
    owner_id = o.owner.id
    try:
        yield o
    finally:
        db.rollback()
        db.query(Task).filter(Task.organization_id == owner_id).delete(synchronize_session=False)
        db.query(BusinessEvent).filter(BusinessEvent.user_id == owner_id).delete(synchronize_session=False)
        for model in (LeadActivity, Lead, CategoryModel):
            db.query(model).filter(model.user_id == owner_id).delete(synchronize_session=False)
        db.query(User).filter(User.owner_id == owner_id).delete(synchronize_session=False)
        db.query(User).filter(User.id == owner_id).delete(synchronize_session=False)
        db.commit()
        db.close()


def _contact(user, lead, **body):
    return client.post(f"/api/team/leads/{lead.id}/contact", json={"channel": "call", "outcome": "reached", **body}, headers=_auth(user))


# --- görünürlük -------------------------------------------------------------


def test_employee_sees_only_assigned_leads_everywhere(org):
    mine = org.lead("Benim", assigned_user_id=org.ali.id)
    other = org.lead("Başkasının", assigned_user_id=org.ece.id)
    free = org.lead("Sahibinin", category="kafe")
    h = _auth(org.ali)

    everything = client.get("/api/leads?category=_all", headers=h).json()
    assert [x["id"] for x in everything["items"]] == [mine.id]
    assert client.get("/api/leads?category=berber", headers=h).json()["total"] == 1
    assert client.get("/api/stats/_all", headers=h).json()["total"] == 1
    cats = {c["id"]: c["lead_count"] for c in client.get("/api/categories", headers=h).json()}
    assert cats == {"berber": 1, "kafe": 0}

    assert client.get(f"/api/leads/{mine.id}", headers=h).status_code == 200
    base = {"isletme_adi": "Ele geçirdim"}
    for lead in (other, free):
        url = f"/api/leads/{lead.id}"
        assert client.get(url, headers=h).status_code == 404
        assert client.put(url, json=base, headers=h).status_code == 404
        assert client.get(f"{url}/activities", headers=h).status_code == 404
        assert client.post(f"{url}/activities", json={"activity_type": "diger"}, headers=h).status_code == 404
        assert client.post(f"{url}/payments", json={"amount": 10}, headers=h).status_code == 404
        assert client.delete(f"{url}/offer", headers=h).status_code == 404
        assert _contact(org.ali, lead).status_code == 404
        assert client.post("/api/tasks", json={"title": "x", "lead_id": lead.id}, headers=h).status_code == 400
        assert client.post("/api/ai/suggest-message", json={"lead_id": lead.id, "template_id": "intro"}, headers=h).status_code in (404, 503)


def test_company_wide_pages_stay_closed_to_employee(org):
    h = _auth(org.ali)
    for path in ("/api/intelligence/kpis", "/api/intelligence/insights", "/api/ai/conversations", "/api/team", "/api/dashboard"):
        assert client.get(path, headers=h).status_code == 403, path
    lead = org.lead(assigned_user_id=org.ali.id)
    assert client.delete(f"/api/leads/{lead.id}", headers=h).status_code == 403
    assert client.post("/api/team/assign", json={"lead_ids": [lead.id]}, headers=h).status_code == 403


# --- çalışanın yetkileri ----------------------------------------------------


def test_employee_creates_edits_and_records_payment(org):
    h = _auth(org.ali)
    made = client.post("/api/leads", json={"category": "berber", "isletme_adi": "Yeni Yer", "whatsapp": "0532 111 22 33"}, headers=h)
    assert made.status_code == 201, made.text
    body = made.json()
    assert (body["assigned_user_id"], body["assignee_name"]) == (org.ali.id, "Ali")

    dup = client.post("/api/leads", json={"category": "berber", "isletme_adi": "Aynı", "whatsapp": "+90 532 111 2233"}, headers=h)
    assert dup.status_code == 409

    url = f"/api/leads/{body['id']}"
    assert client.put(url, json={"isletme_adi": "Yeni Yer", "durum": "Takip Bekliyor"}, headers=h).json()["durum"] == "Takip Bekliyor"
    assert client.post(f"{url}/payments", json={"amount": 500}, headers=h).json()["satis_tutari"] == 500
    acts = client.get(f"{url}/activities", headers=_auth(org.owner)).json()
    assert {a["actor_name"] for a in acts} == {"Ali"}


def test_employee_edits_only_own_activity(org):
    lead = org.lead(assigned_user_id=org.ali.id)
    url = f"/api/leads/{lead.id}/activities"
    owners = client.post(url, json={"activity_type": "diger"}, headers=_auth(org.owner)).json()
    own = client.post(url, json={"activity_type": "diger"}, headers=_auth(org.ali)).json()
    assert client.patch(f"{url}/{owners['id']}", json={"description": "x"}, headers=_auth(org.ali)).status_code == 403
    assert client.patch(f"{url}/{own['id']}", json={"description": "x"}, headers=_auth(org.ali)).status_code == 200


def test_history_built_from_old_data_has_no_actor(org):
    lead = org.lead(assigned_user_id=org.ali.id)
    client.get(f"/api/leads/{lead.id}/activities", headers=_auth(org.ali))
    assert [a.actor_user_id for a in org.acts(lead)] == [None]


# --- atama ------------------------------------------------------------------


def test_assign_and_take_back(org):
    a, b = org.lead("A"), org.lead("B")
    h = _auth(org.owner)
    res = client.post("/api/team/assign", json={"lead_ids": [a.id, b.id], "assignee_user_id": org.ali.id}, headers=h)
    assert res.json() == {"updated": 2}
    assert client.get(f"/api/leads?category=_all&assignee={org.ali.id}", headers=h).json()["total"] == 2
    _contact(org.ali, a, next_date=(local_today() + timedelta(days=1)).isoformat())

    client.post("/api/team/assign", json={"lead_ids": [a.id], "assignee_user_id": org.ece.id}, headers=h)
    assert org.tasks(a)[0].assignee_user_id == org.ece.id
    client.post("/api/team/assign", json={"lead_ids": [a.id, b.id], "assignee_user_id": None}, headers=h)
    assert client.get("/api/leads?category=_all&assignee=none", headers=h).json()["total"] == 2
    assert org.tasks(a)[0].assignee_user_id == org.owner.id


def test_assign_rejects_foreign_people_and_leads(org):
    lead = org.lead()
    db = org.db
    stranger = org._user("yabanci", role="owner")
    foreign = Lead(user_id=stranger.id, category="berber", isletme_adi="Yabancı")
    db.add(foreign)
    db.commit()
    h = _auth(org.owner)
    try:
        assert client.post("/api/team/assign", json={"lead_ids": [lead.id], "assignee_user_id": stranger.id}, headers=h).status_code == 404
        assert client.post("/api/team/assign", json={"lead_ids": [foreign.id], "assignee_user_id": org.ali.id}, headers=h).status_code == 404
    finally:
        db.delete(foreign)
        db.delete(stranger)
        db.commit()


def test_deleting_employee_returns_leads_to_owner(org):
    lead = org.lead(assigned_user_id=org.ece.id)
    assert client.delete(f"/api/employees/{org.ece.id}", headers=_auth(org.owner)).status_code == 200
    org.db.expire_all()
    assert org.db.get(Lead, lead.id).assigned_user_id is None


def test_message_line_skips_assigned_leads(org):
    org.lead("Atanmış", whatsapp="0532 000 00 01", assigned_user_id=org.ali.id)
    free = org.lead("Boşta", whatsapp="0532 000 00 02")
    rows = planner.eligible_leads(org.db, org.owner.id, {"categories": ["berber"]}, 10)
    assert [lead.id for lead, _ in rows] == [free.id]


# --- temas kaydı ------------------------------------------------------------


def test_reached_call_moves_status_and_plans_followup(org):
    lead = org.lead(assigned_user_id=org.ali.id)
    day = local_today() + timedelta(days=2)
    res = _contact(org.ali, lead, note="Perşembe arayalım", next_date=day.isoformat())
    assert res.status_code == 201, res.text
    assert res.json()["durum"] == "İletişime Geçildi"
    assert [(a.activity_type, a.actor_user_id) for a in org.acts(lead)] == [
        ("telefon_gorusmesi", org.ali.id), ("durum_degisti", org.ali.id)]
    task = org.tasks(lead)[0]
    assert (task.assignee_user_id, task.due_date, task.title) == (org.ali.id, day, "Usta Berber — tekrar ara")

    # Yeniden arayınca eski hatırlatma kapanır.
    _contact(org.ali, lead, outcome="missed")
    assert [t.completed_at is not None for t in org.tasks(lead)] == [True]


def test_missed_call_keeps_status_and_lost_needs_reason(org):
    lead = org.lead(assigned_user_id=org.ali.id)
    assert _contact(org.ali, lead, outcome="missed").json()["durum"] == "Yeni"
    assert _contact(org.ali, lead, durum="Olumsuz", olumsuz_sebep="ilgisiz").json()["durum"] == "Olumsuz"
    org.db.expire_all()
    assert org.db.get(Lead, lead.id).olumsuz_sebep == "ilgisiz"
    assert _contact(org.ali, lead, durum="Uydurma").status_code == 400
    past = (local_today() - timedelta(days=1)).isoformat()
    assert _contact(org.ali, lead, next_date=past).status_code == 400


# --- ekranlar ---------------------------------------------------------------


def test_my_day_lists_each_lead_once(org):
    fresh = org.lead("Yeni atanan", assigned_user_id=org.ali.id)
    waiting = org.lead("Bekleyen", durum="Takip Bekliyor", assigned_user_id=org.ali.id)
    called = org.lead("Arandı", assigned_user_id=org.ali.id)
    org.lead("Başkasının", assigned_user_id=org.ece.id)
    _contact(org.ali, called, outcome="missed", next_date=local_today().isoformat())

    day = client.get("/api/team/today", headers=_auth(org.ali)).json()
    assert [x["id"] for x in day["new_leads"]] == [fresh.id]
    assert [x["id"] for x in day["followups"]] == [waiting.id]
    assert (day["new_total"], day["lead_total"], day["counts"]["calls"]) == (1, 3, 1)
    assert client.get("/api/team/today", headers=_auth(org.owner)).status_code == 403

    today = client.get("/api/tasks/today", headers=_auth(org.ali)).json()
    assert [t["lead_id"] for t in today["today"]] == [called.id]


def test_team_overview_counts_per_person(org):
    a = org.lead("A", assigned_user_id=org.ali.id)
    org.lead("B", assigned_user_id=org.ali.id, durum="Müşteri")
    org.lead("C")
    _contact(org.ali, a)
    _contact(org.ali, a, channel="visit", outcome="missed")
    _contact(org.owner, org.lead("D"))

    data = client.get("/api/team?days=7", headers=_auth(org.owner)).json()
    rows = {m["id"]: m for m in data["members"]}
    assert data["members"][0]["is_owner"] is True
    ali = rows[org.ali.id]
    assert (ali["leads"], ali["customers"], ali["calls"], ali["visits"]) == (2, 1, 1, 1)
    assert rows[org.owner.id]["leads"] == 2 and rows[org.owner.id]["calls"] == 1
    assert rows[org.ece.id]["last_activity_at"] is None
    assert {f["actor_name"] for f in data["feed"]} == {"Ali"}
