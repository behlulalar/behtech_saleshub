"""Ajan ekibi adım 6: sabah e-postasının ajan bölümü."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agents.digest import format_agent_digest_lines
from agents.store import get_settings
from database import AgentFinding, AgentRun, AgentSetting, ApiUsageLog, Base, User
from lead_discovery import SKU_TYPE, current_month


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[
        User.__table__, ApiUsageLog.__table__, AgentSetting.__table__, AgentRun.__table__, AgentFinding.__table__,
    ])
    s = sessionmaker(bind=engine)()
    s.add_all([
        User(id=1, username="owner", email="o@x.test", password_hash="x", role="owner"),
        User(id=9, username="other", email="z@x.test", password_hash="x", role="owner"),
    ])
    s.commit()
    yield s
    s.close()


def _mode(db, key: str, mode: str, org: int = 1) -> None:
    get_settings(db, org, key).mode = mode
    db.commit()


def _run(db, key="lead_hunter", status="success", hours_ago=4, spent=None, org=1) -> AgentRun:
    run = AgentRun(organization_id=org, agent_key=key, mode="shadow", status=status,
                   started_at=datetime.utcnow() - timedelta(hours=hours_ago),
                   spent_json=json.dumps(spent or {}))
    db.add(run)
    db.commit()
    return run


def _finding(db, n: int, key="lead_hunter", status="new", confidence="verified", hours_ago=4, org=1) -> None:
    db.add(AgentFinding(organization_id=org, agent_key=key, type="lead_candidate", status=status,
                        title=f"Aday {n}", dedupe_key=f"{key}-{org}-{n}", confidence=confidence,
                        created_at=datetime.utcnow() - timedelta(hours=hours_ago)))
    db.commit()


def test_no_section_when_all_agents_off(db):
    assert format_agent_digest_lines(db, 1) == []


def test_shadow_hunter_line_with_fresh_candidates_and_budget(db):
    _mode(db, "lead_hunter", "shadow")
    _run(db, spent={"places": 5, "tokens": 0})
    for i in range(3):
        _finding(db, i)
    db.add(ApiUsageLog(user_id=1, month=current_month(), sku_type=SKU_TYPE, query_count=14))
    db.commit()

    text = "\n".join(format_agent_digest_lines(db, 1))
    assert "Ajanlar (son 24 saat):" in text
    assert "Müşteri avcısı (gölge mod, deneme): 3 aday işletme yeni, hepsi doğrulandı. Onay bekleyen: 3." in text
    assert "Places 14/1.000 (ajanlar 5)" in text
    assert "ajan jetonu 0/300.000" in text
    assert "Tavily" not in text
    assert "Gelen kutusunda onay bekleyen: 3" in text
    # Kapalı ve bekleyeni olmayan ajanlar yazılmaz; aday adları e-postaya dökülmez.
    assert "Satış takipçisi" not in text
    assert "Aday 0" not in text


def test_partial_verification_and_old_pending(db):
    _mode(db, "lead_hunter", "on")
    _run(db)
    _finding(db, 1, confidence="verified")
    _finding(db, 2, confidence="partial")
    _finding(db, 3, hours_ago=40)  # dünden kalan, hâlâ bekliyor

    text = "\n".join(format_agent_digest_lines(db, 1))
    assert "Müşteri avcısı: 2 aday işletme yeni, 1 doğrulandı. Onay bekleyen: 3." in text
    assert "gölge" not in text


def test_run_states(db):
    _mode(db, "lead_hunter", "shadow")
    assert "son 24 saatte çalışmadı" in "\n".join(format_agent_digest_lines(db, 1))

    _run(db, hours_ago=30)  # pencere dışında
    assert "son 24 saatte çalışmadı" in "\n".join(format_agent_digest_lines(db, 1))

    run = _run(db, status="skipped_budget")
    assert "bütçe doldu, çalışmadı" in "\n".join(format_agent_digest_lines(db, 1))

    run.status = "failed"
    db.commit()
    assert "çalışma başarısız oldu" in "\n".join(format_agent_digest_lines(db, 1))

    run.status = "success"
    db.commit()
    assert "çalıştı, yeni öneri yok" in "\n".join(format_agent_digest_lines(db, 1))


def test_off_agent_with_pending_still_listed_and_orgs_separate(db):
    _finding(db, 1)  # avcı kapalı ama bekleyen önerisi var
    _mode(db, "lead_hunter", "shadow", org=9)
    _finding(db, 2, org=9)
    _finding(db, 3, org=9)

    mine = "\n".join(format_agent_digest_lines(db, 1))
    assert "Müşteri avcısı: son 24 saatte çalışmadı. Onay bekleyen: 1." in mine
    assert "Gelen kutusunda onay bekleyen: 1" in mine
    other = "\n".join(format_agent_digest_lines(db, 9))
    assert "Gelen kutusunda onay bekleyen: 2" in other


def test_tavily_shown_when_spent(db):
    _mode(db, "lead_hunter", "shadow")
    _run(db, spent={"places": 2, "tavily": 7})
    assert "Tavily 7" in "\n".join(format_agent_digest_lines(db, 1))


def test_morning_digest_includes_agent_section(db, monkeypatch):
    import automation

    monkeypatch.setattr(automation, "build_dashboard", lambda db, uid: {})
    monkeypatch.setattr(automation, "format_todo_lines", lambda db, uid: [])
    monkeypatch.setattr(automation, "format_activity_lines", lambda *a, **k: [])
    monkeypatch.setattr(automation, "_optional_ai_paragraph", lambda db, uid: "")

    assert automation.build_morning_digest_text(db, 1, include_revenue=False) is None

    _mode(db, "lead_hunter", "shadow")
    _run(db)
    _finding(db, 1)
    body = automation.build_morning_digest_text(db, 1, include_revenue=False)
    assert body and "Müşteri avcısı (gölge mod, deneme)" in body


def test_agent_section_failure_does_not_break_email(db, monkeypatch):
    import automation
    import agents.digest

    def boom(*a, **k):
        raise RuntimeError("x")

    monkeypatch.setattr(agents.digest, "format_agent_digest_lines", boom)
    assert automation.format_agent_lines(db, 1) == []
