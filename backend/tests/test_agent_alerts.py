"""Panodaki ajan bildirimleri: çalışmayan, hata veren ya da öneri çıkarmayan açık ajanlar."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agents.alerts import agent_alerts, last_fire
from agents.store import _dump, get_settings
from database import AgentRun, AgentSetting, Base, User

ORG = 1
# 10 Aralık 2026 13:00 İstanbul = 10:00 UTC; avcının takvimi 04:00 (01:00 UTC)
NOW = datetime(2026, 12, 10, 10, 0)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[User.__table__, AgentSetting.__table__, AgentRun.__table__])
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner"))
    s.commit()
    yield s
    s.close()


def _enable(db, key="lead_hunter", schedule="0 4 * * *"):
    row = get_settings(db, ORG, key)
    row.mode = "shadow"
    row.schedule = schedule
    db.commit()


def _run(db, status="success", found=0, at=datetime(2026, 12, 10, 1, 0, 4), log=(), error=None, key="lead_hunter"):
    db.add(AgentRun(organization_id=ORG, agent_key=key, mode="shadow", status=status, started_at=at, finished_at=at,
                    findings_created=found, log_json=_dump([{"msg": m} for m in log]), error_code=error))
    db.commit()


def test_last_fire_finds_previous_trigger():
    assert last_fire("0 4 * * *", datetime(2026, 12, 10, 13, 0)) == datetime(2026, 12, 10, 4, 0)
    assert last_fire("0 4 * * *", datetime(2026, 12, 10, 3, 59)) == datetime(2026, 12, 9, 4, 0)
    assert last_fire("0 6 * * 1", datetime(2026, 12, 10, 13, 0)) == datetime(2026, 12, 7, 6, 0)  # Pazartesi


def test_off_agents_and_productive_runs_have_no_alert(db):
    _run(db, found=3)
    assert agent_alerts(db, ORG, NOW) == []  # kapalı
    _enable(db)
    assert agent_alerts(db, ORG, NOW) == []  # öneri çıkardı


def test_idle_run_explains_why(db):
    _enable(db)
    _run(db, log=["Sakarya: son tarama 8 saat önce; sırası gelmedi", "Bugün sırası gelen hedef yok"])
    [a] = agent_alerts(db, ORG, NOW)
    assert (a["agent_key"], a["level"], a["label"]) == ("lead_hunter", "info", "Müşteri avcısı")
    assert a["reasons"][-1] == "Bugün sırası gelen hedef yok"


def test_missed_schedule_is_an_error(db):
    _enable(db)
    _run(db, found=5, at=datetime(2026, 12, 9, 1, 0, 5))  # dün çalıştı, bugün hiç çalışmadı
    [a] = agent_alerts(db, ORG, NOW)
    assert a["level"] == "error" and "10.12 04:00" in a["title"]
    # Takvim yeni tetiklendiyse (40 dakika dolmadan) henüz uyarı yok
    assert agent_alerts(db, ORG, datetime(2026, 12, 10, 1, 20)) == []


def test_failed_and_budget_skips(db):
    _enable(db)
    _run(db, status="failed", error="service_abort:places")
    [a] = agent_alerts(db, ORG, NOW)
    assert a["level"] == "error" and "places" in a["title"]
    _run(db, status="skipped_budget", at=datetime(2026, 12, 10, 1, 15), log=["Bu ayki places hakkı bitti"])
    [b] = agent_alerts(db, ORG, NOW)
    assert b["level"] == "warning" and b["reasons"] == ["Bu ayki places hakkı bitti"]


def test_errors_sort_first(db):
    _enable(db)
    _enable(db, "sales_follower", "30 4 * * *")
    _run(db, key="sales_follower", at=datetime(2026, 12, 10, 1, 30), log=["Takip zamanı gelmiş müşteri yok"])
    _run(db, status="failed", error="stale")
    levels = [a["level"] for a in agent_alerts(db, ORG, NOW)]
    assert levels == ["error", "info"]
