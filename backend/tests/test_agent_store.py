"""Ajan ekibi ortak temeli (adım 1): ayarlar, bulgu kaydı, kanıt doğrulama, tekrar engeli."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agents.store import (
    EvidenceIn,
    expire_stale_findings,
    get_settings,
    quote_in_source,
    record_finding,
    set_mode,
)
from database import AgentFinding, AgentRun, AgentSetting, Base, FindingEvidence, Lead, User

PAGE = "Hoş geldiniz! Alaz Berber — İletişim: 0532 111 22 33. Pazartesi–Cumartesi 09:00–20:00 açığız."


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Lead.__table__,
            AgentSetting.__table__,
            AgentRun.__table__,
            AgentFinding.__table__,
            FindingEvidence.__table__,
        ],
    )
    s = sessionmaker(bind=engine)()
    s.add_all([
        User(id=1, username="owner", email="o@x.test", password_hash="x", role="owner"),
        User(id=9, username="other", email="z@x.test", password_hash="x", role="owner"),
    ])
    s.commit()
    yield s
    s.close()


def _web(quote: str, text: str = PAGE) -> EvidenceIn:
    return EvidenceIn(source_kind="web_page", source_url="https://alaz.example/iletisim", quote=quote, field="phone", source_text=text)


def test_settings_default_off_and_mode_change(db):
    row = get_settings(db, 1, "lead_hunter")
    assert row.mode == "off" and row.schedule == "0 4 * * *"
    assert get_settings(db, 1, "lead_hunter").id == row.id
    set_mode(db, 1, "lead_hunter", "shadow")
    assert get_settings(db, 1, "lead_hunter").mode == "shadow"
    with pytest.raises(ValueError):
        set_mode(db, 1, "lead_hunter", "turbo")
    with pytest.raises(ValueError):
        get_settings(db, 1, "unknown_agent")


def test_quote_matching_is_case_space_and_turkish_aware():
    assert quote_in_source("iletişim: 0532 111 22 33", PAGE)
    assert quote_in_source("ALAZ   BERBER", PAGE)
    assert quote_in_source("İLETİŞİM", PAGE)
    assert not quote_in_source("0532 999 00 00", PAGE)
    assert not quote_in_source("a", PAGE)  # çok kısa alıntı kanıt sayılmaz


def test_finding_requires_evidence(db):
    with pytest.raises(ValueError):
        record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                       title="Alaz Berber", dedupe_key="place:1", evidence=[])
    with pytest.raises(ValueError):  # dış kaynakta adres zorunlu
        record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                       title="Alaz Berber", dedupe_key="place:1",
                       evidence=[EvidenceIn(source_kind="web_page", quote="Alaz Berber")])
    with pytest.raises(ValueError):
        record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="bogus",
                       title="x", dedupe_key="k", evidence=[_web("Alaz Berber")])


def test_confidence_verified_only_when_every_quote_found(db):
    ok = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                        title="Alaz Berber", dedupe_key="place:1",
                        evidence=[_web("0532 111 22 33"), _web("Alaz Berber")])
    assert ok.confidence == "verified"
    partial = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                             title="Başka", dedupe_key="place:2",
                             evidence=[_web("Alaz Berber"), _web("uydurma telefon 0500")])
    assert partial.confidence == "partial"
    no_text = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                             title="Metinsiz", dedupe_key="place:3",
                             evidence=[EvidenceIn(source_kind="search_result", source_url="https://x", quote="Alaz")])
    assert no_text.confidence == "partial"
    crm = record_finding(db, org_id=1, agent_key="sales_follower", finding_type="followup_task",
                         title="Takip", dedupe_key="lead:10:2026-12-08",
                         evidence=[EvidenceIn(source_kind="crm", quote="Teklif 6 gün önce verildi", trusted=True)])
    assert crm.confidence == "verified"
    db.commit()
    assert db.query(FindingEvidence).count() == 6


def test_duplicate_is_skipped_and_counted_even_after_rejection(db):
    run = AgentRun(organization_id=1, agent_key="lead_hunter")
    db.add(run)
    db.flush()
    first = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                           title="Alaz Berber", dedupe_key="place:1", evidence=[_web("Alaz Berber")], run=run)
    first.status = "rejected"
    db.commit()
    again = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                           title="Alaz Berber", dedupe_key="place:1", evidence=[_web("Alaz Berber")], run=run)
    assert again is None
    assert run.findings_created == 1 and run.findings_skipped_duplicate == 1
    # Başka kuruluş aynı anahtarı kullanabilir
    other = record_finding(db, org_id=9, agent_key="lead_hunter", finding_type="lead_candidate",
                           title="Alaz Berber", dedupe_key="place:1", evidence=[_web("Alaz Berber")])
    assert other is not None


def test_stale_findings_expire(db):
    now = datetime(2026, 12, 8, 12, 0)
    f = record_finding(db, org_id=1, agent_key="lead_hunter", finding_type="lead_candidate",
                       title="Alaz Berber", dedupe_key="place:1", evidence=[_web("Alaz Berber")], now=now)
    db.commit()
    assert f.expires_at == now + timedelta(days=14)
    assert expire_stale_findings(db, 1, now=now + timedelta(days=13)) == 0
    assert expire_stale_findings(db, 1, now=now + timedelta(days=15)) == 1
    db.commit()
    db.refresh(f)
    assert f.status == "expired"
