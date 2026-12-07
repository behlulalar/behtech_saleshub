"""Görevler (K1): görünürlük, atama, lead bağlama, tekrarlama, Bugün görünümü ve sabah e-postası bölümü."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import automation
import dashboard
import tasks
from auth import verify_token
from database import Base, Lead, Task, User, get_db
from main import app
from tasks import next_due_date

TODAY = date(2026, 12, 9)  # Çarşamba


@pytest.fixture()
def db(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[User.__table__, Lead.__table__, Task.__table__])
    s = sessionmaker(bind=engine)()
    s.add_all([
        User(id=1, username="owner", email="o@x.test", password_hash="x", role="owner"),
        User(id=2, username="emp", email="e@x.test", password_hash="x", role="employee", owner_id=1),
        User(id=3, username="emp2", email="e2@x.test", password_hash="x", role="employee", owner_id=1),
        User(id=9, username="other", email="z@x.test", password_hash="x", role="owner"),
    ])
    s.add_all([
        Lead(id=10, user_id=1, category="kuafor", isletme_adi="Alaz Kuaför"),
        Lead(id=90, user_id=9, category="kuafor", isletme_adi="Başka Firma"),
    ])
    s.commit()
    monkeypatch.setattr(tasks, "local_today", lambda: TODAY)
    monkeypatch.setattr(automation, "local_today", lambda: TODAY)
    monkeypatch.setattr(
        dashboard, "build_dashboard",
        lambda _db, _org: {"bugunku_gorevler_liste": [{"isletme_adi": "Alaz Kuaför"}],
                           "yaklasan_takipler": [{"isletme_adi": "X", "days_until": 1}, {"isletme_adi": "Y", "days_until": 3}]},
    )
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


# --- Tekrarlama -----------------------------------------------------------------------------------


def test_next_due_date_rules():
    assert next_due_date(TODAY, "daily", TODAY) == date(2026, 12, 10)
    assert next_due_date(date(2026, 12, 11), "weekdays", date(2026, 12, 11)) == date(2026, 12, 14)  # Cuma → Pazartesi
    assert next_due_date(TODAY, "weekly", TODAY) == date(2026, 12, 16)
    assert next_due_date(date(2027, 1, 31), "monthly", date(2027, 1, 31)) == date(2027, 2, 28)
    assert next_due_date(date(2026, 12, 31), "monthly", date(2026, 12, 31)) == date(2027, 1, 31)
    # Geciken günlük görev tamamlanınca sonraki bugüne gelir (geçmiş günler yığılmaz)
    assert next_due_date(date(2026, 12, 5), "daily", TODAY) == TODAY
    assert next_due_date(None, "daily", TODAY) == date(2026, 12, 10)


# --- Oluşturma, görünürlük, atama -----------------------------------------------------------------


def test_create_defaults_to_self_and_is_private(as_user):
    c = as_user(2)
    r = c.post("/api/tasks", json={"title": "  Teklifi hazırla  ", "due_date": "2026-12-09", "due_time": "14:30"})
    assert r.status_code == 201, r.text
    task = r.json()
    assert task["title"] == "Teklifi hazırla" and task["assignee_user_id"] == 2 and task["priority"] == "orta"
    assert [t["id"] for t in c.get("/api/tasks").json()] == [task["id"]]
    # Aynı ekipten başka biri ve başka kuruluş göremez
    assert as_user(3).get(f"/api/tasks/{task['id']}").status_code == 404
    assert as_user(9).get(f"/api/tasks/{task['id']}").status_code == 404
    assert as_user(1).get("/api/tasks").json() == []


def test_assign_within_team_only(as_user):
    c = as_user(1)
    r = c.post("/api/tasks", json={"title": "Demo kur", "assignee_user_id": 2})
    assert r.status_code == 201
    tid = r.json()["id"]
    assert [t["id"] for t in as_user(2).get("/api/tasks").json()] == [tid]  # atanan görür
    assert as_user(1).get(f"/api/tasks/{tid}").status_code == 200  # oluşturan görür
    assert as_user(1).post("/api/tasks", json={"title": "x", "assignee_user_id": 9}).status_code == 400
    assert as_user(1).patch(f"/api/tasks/{tid}", json={"assignee_user_id": 9}).status_code == 400


def test_lead_link_must_be_same_org(as_user):
    c = as_user(1)
    r = c.post("/api/tasks", json={"title": "Alaz'ı ara", "lead_id": 10})
    assert r.status_code == 201 and r.json()["lead_name"] == "Alaz Kuaför"
    assert c.get("/api/tasks", params={"lead_id": 10}).json()[0]["lead_id"] == 10
    assert c.post("/api/tasks", json={"title": "x", "lead_id": 90}).status_code == 400
    r2 = c.patch(f"/api/tasks/{r.json()['id']}", json={"clear_lead": True})
    assert r2.json()["lead_id"] is None


def test_validation(as_user):
    c = as_user(1)
    assert c.post("/api/tasks", json={"title": "   "}).status_code == 422
    assert c.post("/api/tasks", json={"title": "x", "due_time": "25:00"}).status_code == 422
    assert c.post("/api/tasks", json={"title": "x", "priority": "acil"}).status_code == 422
    assert c.post("/api/tasks", json={"title": "x", "recurrence": "hourly"}).status_code == 422


# --- Tamamlama, tekrarlama, arşiv -----------------------------------------------------------------


def test_complete_recurring_creates_next_once(as_user, db):
    c = as_user(1)
    tid = c.post("/api/tasks", json={"title": "Sabah mailleri", "due_date": "2026-12-07", "recurrence": "daily"}).json()["id"]
    r = c.post(f"/api/tasks/{tid}/complete").json()
    assert r["task"]["completed"] is True
    assert r["next_task"]["due_date"] == "2026-12-09" and r["next_task"]["recurrence"] == "daily"
    again = c.post(f"/api/tasks/{tid}/complete").json()
    assert again["next_task"] is None
    assert db.query(Task).count() == 2
    assert [t["id"] for t in c.get("/api/tasks", params={"view": "done"}).json()] == [tid]
    assert c.post(f"/api/tasks/{tid}/reopen").json()["completed"] is False


def test_archive_hides_task(as_user):
    c = as_user(1)
    tid = c.post("/api/tasks", json={"title": "Sil beni"}).json()["id"]
    assert c.delete(f"/api/tasks/{tid}").status_code == 204
    assert c.get("/api/tasks", params={"view": "all"}).json() == []
    assert c.get(f"/api/tasks/{tid}").status_code == 404


# --- Bugün görünümü ve sabah e-postası ------------------------------------------------------------


def test_today_view_groups_tasks_and_lead_followups(as_user):
    c = as_user(1)
    for title, due in (("Geçti", "2026-12-08"), ("Bugün", "2026-12-09"), ("Yarın", "2026-12-10"), ("Sonra", "2026-12-20")):
        c.post("/api/tasks", json={"title": title, "due_date": due})
    c.post("/api/tasks", json={"title": "Tarihsiz"})
    c.post("/api/tasks", json={"title": "Başkasına", "due_date": "2026-12-09", "assignee_user_id": 2})
    data = c.get("/api/tasks/today").json()
    assert data["date"] == "2026-12-09"
    assert [t["title"] for t in data["overdue"]] == ["Geçti"]
    assert [t["title"] for t in data["today"]] == ["Bugün"]  # başkasına atanan görev benim Bugün listemde yok
    assert [t["title"] for t in data["tomorrow"]] == ["Yarın"]
    assert data["lead_followups_today"] == [{"isletme_adi": "Alaz Kuaför"}]
    assert [i["isletme_adi"] for i in data["lead_followups_tomorrow"]] == ["X"]


def test_morning_email_lists_overdue_and_today_tasks(as_user, db):
    c = as_user(1)
    c.post("/api/tasks", json={"title": "Faturayı kes", "due_date": "2026-12-06"})
    c.post("/api/tasks", json={"title": "Alaz'ı ara", "due_date": "2026-12-09", "due_time": "10:00"})
    c.post("/api/tasks", json={"title": "Yarınki iş", "due_date": "2026-12-10"})
    lines = automation.format_todo_lines(db, 1)
    assert lines[1] == "Yapılacakların (2, 1 gecikmiş):"
    assert lines[2] == "  • Faturayı kes — 3 gün gecikti"
    assert lines[3] == "  • Alaz'ı ara — bugün 10:00"
    assert automation.format_todo_lines(db, 2) == []
