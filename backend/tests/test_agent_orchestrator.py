"""Ajan ekibi adım 2: orkestratör, bütçe (ayrı jeton havuzu), kilit, takvim."""

from __future__ import annotations

from datetime import date, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import agents.budget as budget_mod
from agents import orchestrator
from agents.orchestrator import RUNNERS, ServiceAbort, agent_lock, due_agents, run_agent
from agents.schedule import last_fire_within, matches, parse_cron
from agents.store import EvidenceIn, _dump, set_mode
from config import settings
from database import AgentFinding, AgentRun, AgentSetting, Base, FindingEvidence, Lead, User

ORG = 1
PAGE = "Alaz Berber, Serdivan. Tel 0532 111 22 33"


@pytest.fixture()
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=[User.__table__, Lead.__table__, AgentSetting.__table__,
                                             AgentRun.__table__, AgentFinding.__table__, FindingEvidence.__table__])
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner"))
    s.commit()
    monkeypatch.setattr(settings, "agent_lock_path", str(tmp_path / "agents.lock"))
    saved = dict(RUNNERS)
    RUNNERS.clear()
    yield s
    RUNNERS.clear()
    RUNNERS.update(saved)
    s.close()


def _finding(ctx, key="place:1"):
    ctx.add_finding(finding_type="lead_candidate", title="Alaz Berber", dedupe_key=key,
                    evidence=[EvidenceIn(source_kind="places", source_url="https://maps/1", quote="Alaz Berber", source_text=PAGE)])


def test_off_agent_does_not_run(db):
    RUNNERS["lead_hunter"] = lambda ctx: _finding(ctx)
    assert run_agent(db, ORG, "lead_hunter") is None
    assert db.query(AgentRun).count() == 0


def test_shadow_run_records_findings_and_spend(db):
    def runner(ctx):
        ctx.require("places")
        ctx.spend("places")
        ctx.spend("tokens", 1200)
        ctx.log("Serdivan berberleri arandı")
        _finding(ctx)

    RUNNERS["lead_hunter"] = runner
    set_mode(db, ORG, "lead_hunter", "shadow")
    run = run_agent(db, ORG, "lead_hunter")
    assert run.status == "success" and run.mode == "shadow"
    assert run.findings_created == 1
    assert '"places": 1' in run.spent_json and '"tokens": 1200' in run.spent_json
    assert "Serdivan" in run.log_json
    assert db.query(AgentFinding).filter(AgentFinding.run_id == run.id).count() == 1


def test_force_runs_off_agent_in_shadow(db):
    RUNNERS["sales_follower"] = lambda ctx: None
    run = run_agent(db, ORG, "sales_follower", force=True)
    assert run.status == "success" and run.mode == "shadow"


def test_unwritten_agent_is_recorded_as_failed(db):
    set_mode(db, ORG, "market_researcher", "on")
    run = run_agent(db, ORG, "market_researcher")
    assert run.status == "failed"


def test_token_quota_blocks_start(db, monkeypatch):
    RUNNERS["lead_hunter"] = lambda ctx: _finding(ctx)
    set_mode(db, ORG, "lead_hunter", "on")
    monkeypatch.setattr(settings, "agent_monthly_token_quota", 1000)
    db.add(AgentRun(organization_id=ORG, agent_key="sales_follower", status="success",
                    spent_json=_dump({"tokens": 1000})))
    db.commit()
    run = run_agent(db, ORG, "lead_hunter")
    assert run.status == "skipped_budget" and "jeton" in run.log_json
    assert db.query(AgentFinding).count() == 0


def test_daily_resource_budget_blocks_start_and_stops_midway(db):
    calls = []

    def runner(ctx):
        while True:
            ctx.require("places")
            ctx.spend("places")
            calls.append(1)

    RUNNERS["lead_hunter"] = runner
    set_mode(db, ORG, "lead_hunter", "on")
    run = run_agent(db, ORG, "lead_hunter")
    assert run.status == "partial"
    assert len(calls) == 10  # günlük sınır 10, aylık 300/kalan gün daha büyükse
    again = run_agent(db, ORG, "lead_hunter")
    assert again.status == "skipped_budget"


def test_monthly_budget_spreads_over_remaining_days(db, monkeypatch):
    set_mode(db, ORG, "lead_hunter", "on")
    db.add(AgentRun(organization_id=ORG, agent_key="lead_hunter", status="success",
                    started_at=datetime(2026, 12, 2, 9, 0), spent_json=_dump({"places": 295})))
    db.commit()
    b = budget_mod.daily_budget(db, ORG, "lead_hunter", today=date(2026, 12, 30))
    assert b["places"].limit == 3  # (300 - 295) / 2 gün → 3
    m = budget_mod.daily_budget(db, ORG, "lead_hunter", today=date(2026, 12, 30), manual=True)
    assert m["places"].limit == 5  # elle tarama: aylık kalan (günlük sınır 10 üstünde değil)


def test_manual_scan_is_not_limited_by_even_spread(db):
    set_mode(db, ORG, "lead_hunter", "on")
    db.add(AgentRun(organization_id=ORG, agent_key="lead_hunter", status="success",
                    started_at=datetime(2026, 12, 2, 9, 0), spent_json=_dump({"places": 250})))
    db.commit()
    day = date(2026, 12, 15)
    assert budget_mod.daily_budget(db, ORG, "lead_hunter", today=day)["places"].limit == 3  # 50 kalan / 17 gün
    assert budget_mod.daily_budget(db, ORG, "lead_hunter", today=day, manual=True)["places"].limit == 10  # günlük sınır


def test_service_abort_stops_agents_using_that_service(db):
    def boom(ctx):
        raise ServiceAbort("places", "anahtar geçersiz")

    RUNNERS["lead_hunter"] = boom
    set_mode(db, ORG, "lead_hunter", "on")
    run = run_agent(db, ORG, "lead_hunter")
    assert run.status == "failed" and run.error_code == "service_abort:places"
    RUNNERS["lead_hunter"] = lambda ctx: None
    assert run_agent(db, ORG, "lead_hunter").status == "skipped_budget"
    RUNNERS["sales_follower"] = lambda ctx: None  # places kullanmıyor
    set_mode(db, ORG, "sales_follower", "on")
    assert run_agent(db, ORG, "sales_follower").status == "success"


def test_runner_crash_is_contained(db):
    def bad(ctx):
        raise RuntimeError("beklenmedik")

    RUNNERS["lead_hunter"] = bad
    set_mode(db, ORG, "lead_hunter", "on")
    run = run_agent(db, ORG, "lead_hunter")
    assert run.status == "failed" and run.error_code == "RuntimeError" and run.finished_at


def test_lock_allows_one_agent_at_a_time(db, tmp_path):
    RUNNERS["lead_hunter"] = lambda ctx: None
    set_mode(db, ORG, "lead_hunter", "on")
    with agent_lock(str(tmp_path / "agents.lock")) as got:
        assert got
        run = run_agent(db, ORG, "lead_hunter")
        assert run.status == "skipped_locked"
    assert run_agent(db, ORG, "lead_hunter").status == "success"


def test_cron_matching():
    parse_cron("0 4 * * *")
    with pytest.raises(ValueError):
        parse_cron("0 25 * * *")
    with pytest.raises(ValueError):
        parse_cron("* * *")
    assert matches("0 4 * * *", datetime(2026, 12, 9, 4, 0))
    assert not matches("0 4 * * *", datetime(2026, 12, 9, 4, 1))
    assert matches("0 5 * * 0", datetime(2026, 12, 13, 5, 0))  # Pazar
    assert matches("0 5 * * 7", datetime(2026, 12, 13, 5, 0))
    assert not matches("0 5 * * 0", datetime(2026, 12, 14, 5, 0))
    assert matches("*/15 8-18 * * 1-5", datetime(2026, 12, 9, 9, 45))
    assert last_fire_within("0 4 * * *", datetime(2026, 12, 9, 4, 10), 15) == datetime(2026, 12, 9, 4, 0)
    assert last_fire_within("0 4 * * *", datetime(2026, 12, 9, 4, 20), 15) is None


def test_due_agents_once_per_fire(db):
    RUNNERS["lead_hunter"] = lambda ctx: None
    set_mode(db, ORG, "lead_hunter", "on")
    db.commit()
    now = datetime(2026, 12, 9, 4, 5)  # yerel; 04:00 tetiklendi
    assert due_agents(db, ORG, now) == ["lead_hunter"]
    db.add(AgentRun(organization_id=ORG, agent_key="lead_hunter", status="success",
                    started_at=datetime(2026, 12, 9, 1, 2)))  # UTC 01:02 = İstanbul 04:02
    db.commit()
    assert due_agents(db, ORG, now) == []


def test_manual_scan_does_not_reduce_scheduled_daily_share(db):
    set_mode(db, ORG, "lead_hunter", "on")
    now = datetime(2026, 12, 15, 9, 0)
    db.add(AgentRun(organization_id=ORG, agent_key="lead_hunter", status="success", started_at=now,
                    spent_json=_dump({"places": 5}), log_json=_dump([{"msg": "Elle başlatıldı: Berber / Kocaeli"}])))
    db.commit()
    day = date(2026, 12, 15)
    sched = budget_mod.daily_budget(db, ORG, "lead_hunter", today=day)["places"]
    assert sched.used_today == 0  # elle tarama zamanlanmış payı düşürmez
    man = budget_mod.daily_budget(db, ORG, "lead_hunter", today=day, manual=True)["places"]
    assert man.used_today == 5  # elle taramalar günlük sınırı birlikte kullanır
