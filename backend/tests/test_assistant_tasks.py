"""Asistanın salt okunur görev aracı (list_tasks): görünürlük, görünümler ve araç çağrısı."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai import crm_tools
from ai.capabilities.chat_tools import SYSTEM_TOOLS
from ai.crm_tools import CRM_TOOL_DEFINITIONS, execute_crm_tool
from database import Base, Board, BoardColumn, Lead, Task, User

TODAY = date(2026, 12, 7)


@pytest.fixture()
def db(monkeypatch):
    monkeypatch.setattr("app_timezone.local_today", lambda: TODAY)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(
        engine, tables=[User.__table__, Lead.__table__, Board.__table__, BoardColumn.__table__, Task.__table__]
    )
    s = sessionmaker(bind=engine)()
    s.add_all([
        User(id=1, username="sahip", email="a@x.test", password_hash="x", role="owner", display_name="Behlül"),
        User(id=2, username="ali", email="b@x.test", password_hash="x", role="employee", display_name="Ali"),
        User(id=3, username="baska", email="c@x.test", password_hash="x", role="owner"),
    ])
    s.add(Lead(id=10, user_id=1, category="dovme", isletme_adi="Roof Tattoo", durum="Teklif Verildi"))
    s.add(Board(id=1, organization_id=1, owner_user_id=1, name="Ekip", kind="team"))
    s.add(Board(id=2, organization_id=1, owner_user_id=2, name="Ali'nin", kind="personal"))

    def task(i, title, assignee, creator=None, due=None, done=False, board=None, lead=None, org=1):
        return Task(
            id=i, organization_id=org, created_by_user_id=creator or assignee, assignee_user_id=assignee,
            title=title, due_date=due, board_id=board, lead_id=lead,
            completed_at=datetime(2026, 12, 6) if done else None,
        )

    s.add_all([
        task(1, "Roof'u ara", 1, due=TODAY - timedelta(days=2), lead=10),
        task(2, "Teklif hazırla", 1, due=TODAY),
        task(3, "Haftalık rapor", 1, due=TODAY + timedelta(days=5)),
        task(4, "Ali'nin özel işi", 2, due=TODAY, board=2),
        task(5, "Ekip toplantısı", 2, due=TODAY, board=1),
        task(6, "Biten iş", 1, due=TODAY - timedelta(days=1), done=True),
        task(7, "Başka kuruluş", 3, due=TODAY, org=3),
    ])
    s.commit()
    yield s
    s.close()


def _titles(out):
    return [t["title"] for t in out["tasks"]]


def test_owner_sees_own_and_team_tasks_not_employee_private(db):
    out = crm_tools.list_tasks(db, 1, viewer_user_id=1, view="open")
    assert _titles(out) == ["Roof'u ara", "Teklif hazırla", "Ekip toplantısı", "Haftalık rapor"]
    assert "Ali'nin özel işi" not in _titles(out) and "Başka kuruluş" not in _titles(out)


def test_employee_sees_own_private_and_team_tasks(db):
    out = crm_tools.list_tasks(db, 1, viewer_user_id=2, view="today")
    assert _titles(out) == ["Ali'nin özel işi", "Ekip toplantısı"]
    assert out["tasks"][0]["assignee"] == "sen"


def test_views_overdue_today_week_done(db):
    assert _titles(crm_tools.list_tasks(db, 1, viewer_user_id=1, view="overdue")) == ["Roof'u ara"]
    today = crm_tools.list_tasks(db, 1, viewer_user_id=1, view="today")
    assert _titles(today) == ["Roof'u ara", "Teklif hazırla", "Ekip toplantısı"]
    assert today["tasks"][0]["overdue_days"] == 2 and today["tasks"][0]["business_name"] == "Roof Tattoo"
    assert "Haftalık rapor" in _titles(crm_tools.list_tasks(db, 1, viewer_user_id=1, view="week"))
    assert _titles(crm_tools.list_tasks(db, 1, viewer_user_id=1, view="done")) == ["Biten iş"]


def test_filter_by_business(db):
    assert _titles(crm_tools.list_tasks(db, 1, viewer_user_id=1, lead_id=10)) == ["Roof'u ara"]


def test_dispatch_and_prompt(db):
    res = execute_crm_tool(db, 1, "list_tasks", {"view": "today"}, viewer_user_id=1)
    assert res["ok"] and res["result"]["total"] == 3
    assert execute_crm_tool(db, 1, "list_tasks", {"view": "yarin"})["ok"] is False
    assert execute_crm_tool(db, 1, "list_tasks", {"user_id": 2})["error"] == "forbidden_arg"
    assert any(d["function"]["name"] == "list_tasks" for d in CRM_TOOL_DEFINITIONS)
    assert "list_tasks" in SYSTEM_TOOLS
