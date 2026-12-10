"""Zenginleştirme uç noktaları: yetki dışı mantık, çakışma/anahtar kontrolleri, çıktı biçimi (SQLite, iş parçacığı taklit edilir)."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from agent import enrich as en
from agent import enrich_router as er
from agent import tavily_client as tv
from database import Base, CategoryModel, Lead, LeadEnrichment, LeadSignal, SignalFeedback

USER = SimpleNamespace(id=1)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Lead.__table__, LeadEnrichment.__table__, LeadSignal.__table__, SignalFeedback.__table__, CategoryModel.__table__])
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(tv, "is_configured", lambda: True)


class FakeThread:
    started: list[dict] = []

    def __init__(self, target, args, daemon, name):
        FakeThread.started.append({"target": target, "args": args, "name": name})

    def start(self):
        pass


@pytest.fixture(autouse=True)
def no_real_threads(monkeypatch):
    FakeThread.started = []
    monkeypatch.setattr(er.threading, "Thread", FakeThread)


def add_lead(db, name="Sultan Berber", category="berber", durum="Yeni"):
    lead = Lead(user_id=1, category=category, isletme_adi=name, sehir="Eskişehir", whatsapp="0532 111 22 33", durum=durum)
    db.add(lead)
    db.commit()
    return lead


def test_run_without_tavily_key_is_503(db, monkeypatch):
    monkeypatch.setattr(tv, "is_configured", lambda: False)
    with pytest.raises(HTTPException) as info:
        er.post_enrich_run(er.EnrichRunRequest(), db=db, user=USER)
    assert info.value.status_code == 503 and FakeThread.started == []


def test_run_queues_leads_and_starts_one_worker(db):
    a, b = add_lead(db, "A Berber"), add_lead(db, "B Berber")
    out = er.post_enrich_run(er.EnrichRunRequest(limit=10), db=db, user=USER)
    assert out["queued"] == 2 and out["batch_id"]
    assert len(FakeThread.started) == 1 and FakeThread.started[0]["args"][2] == out["batch_id"]
    rows = db.query(LeadEnrichment).all()
    assert {r.lead_id for r in rows} == {a.id, b.id} and all(r.status == "pending" for r in rows)


def test_second_run_while_active_is_409(db):
    add_lead(db)
    er.post_enrich_run(er.EnrichRunRequest(), db=db, user=USER)
    with pytest.raises(HTTPException) as info:
        er.post_enrich_run(er.EnrichRunRequest(), db=db, user=USER)
    assert info.value.status_code == 409 and len(FakeThread.started) == 1


def test_run_with_no_eligible_leads_starts_nothing(db):
    add_lead(db, durum="Müşteri")
    out = er.post_enrich_run(er.EnrichRunRequest(), db=db, user=USER)
    assert out["queued"] == 0 and out["batch_id"] is None and FakeThread.started == []


def test_status_reports_progress_failures_and_totals(db):
    leads = [add_lead(db, f"Berber {i}") for i in range(3)]
    batch = en.queue_batch(db, 1, leads)
    rows = {r.lead_id: r for r in db.query(LeadEnrichment).all()}
    rows[leads[0].id].status, rows[leads[0].id].searches_used, rows[leads[0].id].finished_at = "done", 2, datetime.utcnow()
    rows[leads[1].id].status, rows[leads[1].id].last_error, rows[leads[1].id].finished_at = "failed", "page_mismatch", datetime.utcnow()
    db.commit()

    out = er.get_enrich_status(db=db, user=USER)
    b = out["batch"]
    assert b["batch_id"] == batch and b["total"] == 3 and b["done"] == 1 and b["failed"] == 1 and b["pending"] == 1
    assert b["active"] is True and b["finished_at"] is None
    assert out["failures"][0]["error"] == "page_mismatch" and out["failures"][0]["name"] == "Berber 1"
    assert out["totals"] == {"leads_done": 1, "searches_used": 2} and out["tavily_configured"] is True


def test_status_without_any_batch(db):
    out = er.get_enrich_status(db=db, user=USER)
    assert out["batch"] is None and out["failures"] == [] and out["totals"]["leads_done"] == 0


def _add_signals(db, lead_id):
    now = datetime.utcnow()
    db.add_all(
        [
            LeadSignal(user_id=1, lead_id=lead_id, signal_type="website", value="https://x.com/", confidence="verified", source_kind="web_page", source_url="https://x.com/", quote="Sultan Berber", created_at=now),
            LeadSignal(user_id=1, lead_id=lead_id, signal_type="instagram", value="@x", confidence="inferred", source_kind="search_result", source_url="https://instagram.com/x", quote="Sultan Berber", created_at=now),
            LeadSignal(user_id=1, lead_id=lead_id, signal_type="booking_system", value="tespit edilmedi", confidence="not_found", source_kind="agent", quote="1 sayfa okundu", created_at=now),
            # eski (yerine geçilmiş) sinyal gösterilmemeli
            LeadSignal(user_id=1, lead_id=lead_id, signal_type="website", value="https://eski.com/", confidence="verified", source_kind="web_page", source_url="https://eski.com/", quote="eski", created_at=now, superseded_at=now),
        ]
    )
    db.commit()


def test_lead_signals_are_sorted_by_confidence_and_hide_superseded(db):
    lead = add_lead(db)
    db.add(LeadEnrichment(user_id=1, lead_id=lead.id, status="done", finished_at=datetime.utcnow()))
    _add_signals(db, lead.id)
    out = er.get_lead_signals(lead.id, db=db, user=USER)
    assert [s["confidence"] for s in out["signals"]] == ["verified", "inferred", "not_found"]
    assert all(s["value"] != "https://eski.com/" for s in out["signals"])
    first = out["signals"][0]
    assert first["source_url"] and first["quote"] and out["status"] == "done"


def test_lead_signals_of_another_org_is_404(db):
    lead = add_lead(db)
    with pytest.raises(HTTPException) as info:
        er.get_lead_signals(lead.id, db=db, user=SimpleNamespace(id=2))
    assert info.value.status_code == 404


def test_results_summarise_best_signal_per_kind(db):
    lead = add_lead(db)
    db.add(LeadEnrichment(user_id=1, lead_id=lead.id, status="done", signals_found=2, finished_at=datetime.utcnow() - timedelta(minutes=1)))
    _add_signals(db, lead.id)
    item = er.get_enrich_results(limit=10, db=db, user=USER)["items"][0]
    assert item["name"] == "Sultan Berber"
    assert item["website"]["value"] == "https://x.com/" and item["website"]["confidence"] == "verified"
    assert item["instagram"]["confidence"] == "inferred"
    assert item["booking"]["confidence"] == "not_found"


def add_signal(db, lead, value="@x", confidence="inferred", kind="instagram"):
    row = LeadSignal(user_id=1, lead_id=lead.id, signal_type=kind, value=value, confidence=confidence,
                     source_kind="search_result", source_url="https://www.instagram.com/x", quote="x quote")
    db.add(row)
    db.commit()
    return row


def test_wrong_feedback_deletes_signal_and_keeps_a_snapshot(db):
    lead = add_lead(db)
    sig = add_signal(db, lead, "@baska_sehir")
    out = er.post_signal_feedback(sig.id, er.FeedbackRequest(verdict="wrong", reason="başka şehir"), db=db, user=USER)
    assert out["removed"] is True
    assert db.query(LeadSignal).filter_by(id=sig.id).first() is None
    fb = db.query(SignalFeedback).one()
    assert (fb.verdict, fb.value, fb.business_name, fb.city, fb.reason) == ("wrong", "@baska_sehir", "Sultan Berber", "Eskişehir", "başka şehir")


def test_correct_feedback_keeps_signal_and_shows_in_lead_signals(db):
    lead = add_lead(db)
    sig = add_signal(db, lead)
    er.post_signal_feedback(sig.id, er.FeedbackRequest(verdict="correct"), db=db, user=USER)
    er.post_signal_feedback(sig.id, er.FeedbackRequest(verdict="correct"), db=db, user=USER)  # tekrar: yinelenen kayıt yok
    assert db.query(SignalFeedback).count() == 1
    shown = er.get_lead_signals(lead.id, db=db, user=USER)["signals"]
    assert shown[0]["feedback"] == "correct"


def test_correct_feedback_fills_empty_lead_field(db):
    lead = add_lead(db)
    ig = add_signal(db, lead, "@sultan.berber")
    assert er.get_lead_signals(lead.id, db=db, user=USER)["signals"][0]["lead_status"] == "empty"
    out = er.post_signal_feedback(ig.id, er.FeedbackRequest(verdict="correct"), db=db, user=USER)
    assert out["applied_field"] == "instagram"
    db.refresh(lead)
    assert lead.instagram == "sultan.berber"
    shown = er.get_lead_signals(lead.id, db=db, user=USER)["signals"][0]
    assert (shown["lead_field"], shown["lead_status"], shown["feedback"]) == ("instagram", "same", "correct")


def test_correct_feedback_marks_same_value_and_keeps_different_one(db):
    lead = add_lead(db)  # kayıtta 0532 111 22 33
    same = add_signal(db, lead, "905321112233", "verified", "phone")
    other = add_signal(db, lead, "05449998877", "verified", "whatsapp")
    nolink = add_signal(db, lead, "bağlantı", "verified", "whatsapp")
    site = add_signal(db, lead, "https://sultan.example", "verified", "website")
    status = {s["id"]: s["lead_status"] for s in er.get_lead_signals(lead.id, db=db, user=USER)["signals"]}
    assert status == {same.id: "same", other.id: "different", nolink.id: None, site.id: None}
    out = er.post_signal_feedback(other.id, er.FeedbackRequest(verdict="correct"), db=db, user=USER)
    db.refresh(lead)
    assert out["applied_field"] is None and lead.whatsapp == "0532 111 22 33"
    out = er.post_signal_feedback(other.id, er.FeedbackRequest(verdict="correct", replace=True), db=db, user=USER)
    db.refresh(lead)
    assert out["applied_field"] == "whatsapp" and lead.whatsapp == "05449998877"


def test_wrong_feedback_never_touches_lead(db):
    lead = add_lead(db)
    ig = add_signal(db, lead, "@baska")
    er.post_signal_feedback(ig.id, er.FeedbackRequest(verdict="wrong"), db=db, user=USER)
    db.refresh(lead)
    assert lead.instagram in ("", None)


def test_feedback_rejects_not_found_unknown_and_other_org(db):
    lead = add_lead(db)
    nf = add_signal(db, lead, "tespit edilmedi", "not_found", "website")
    with pytest.raises(HTTPException) as e1:
        er.post_signal_feedback(nf.id, er.FeedbackRequest(verdict="wrong"), db=db, user=USER)
    assert e1.value.status_code == 400
    with pytest.raises(HTTPException) as e2:
        er.post_signal_feedback(9999, er.FeedbackRequest(verdict="wrong"), db=db, user=USER)
    assert e2.value.status_code == 404
    sig = add_signal(db, lead)
    with pytest.raises(HTTPException) as e3:
        er.post_signal_feedback(sig.id, er.FeedbackRequest(verdict="wrong"), db=db, user=SimpleNamespace(id=2))
    assert e3.value.status_code == 404


def test_feedback_summary_computes_precision_by_type(db):
    lead = add_lead(db)
    for verdict in ("correct", "correct", "wrong"):
        er.post_signal_feedback(add_signal(db, lead).id, er.FeedbackRequest(verdict=verdict), db=db, user=USER)
    out = er.get_feedback_summary(db=db, user=USER)
    assert (out["correct"], out["wrong"], out["precision"]) == (2, 1, 0.667)
    assert out["by_type"]["instagram"] == {"correct": 2, "wrong": 1}


def add_lead_full(db, name, category, city, durum="Yeni"):
    lead = Lead(user_id=1, category=category, isletme_adi=name, sehir=city, durum=durum)
    db.add(lead)
    db.commit()
    return lead


def seed_options(db):
    db.add_all([
        CategoryModel(user_id=1, id="berber", label="Berberler"),
        CategoryModel(user_id=1, id="dovme", label="Dövme"),
        CategoryModel(user_id=1, id="guzellik", label="Güzellik", paused=True),
    ])
    for i in range(3):
        add_lead_full(db, f"B{i}", "berber", "Eskişehir")
    add_lead_full(db, "B3", "berber", "İstanbul")
    add_lead_full(db, "D1", "dovme", "Eskişehir")
    add_lead_full(db, "G1", "guzellik", "Eskişehir")  # beklemede: taranmaz
    add_lead_full(db, "C1", "berber", "Eskişehir", durum="İletişime Geçildi")  # Yeni değil: taranmaz


def test_preview_counts_filters_and_skips_paused_and_contacted(db):
    seed_options(db)
    out = er.get_enrich_preview(db=db, user=USER)
    assert out["eligible"] == 5 and out["paused_skipped"] == 1
    cats = {c["id"]: c for c in out["categories"]}
    assert cats["berber"]["eligible"] == 4 and cats["dovme"]["eligible"] == 1 and cats["guzellik"]["paused"] is True
    assert {c["value"]: c["count"] for c in out["cities"]} == {"Eskişehir": 4, "İstanbul": 1}
    only = er.get_enrich_preview(category="berber", city="Eskişehir", db=db, user=USER)
    assert only["eligible"] == 3
    # kategori filtresi şehir listesini, şehir filtresi kategori sayılarını daraltır
    assert {c["value"] for c in only["cities"]} == {"Eskişehir", "İstanbul"}
    assert {c["id"]: c["eligible"] for c in only["categories"]}["berber"] == 3


def test_run_respects_category_and_city_filters(db):
    seed_options(db)
    out = er.post_enrich_run(er.EnrichRunRequest(category="berber", city="Eskişehir", limit=10), db=db, user=USER)
    assert out["queued"] == 3
    queued = {r.lead_id for r in db.query(LeadEnrichment).all()}
    names = {l.isletme_adi for l in db.query(Lead).filter(Lead.id.in_(queued))}
    assert names == {"B0", "B1", "B2"}


def test_preview_is_isolated_per_org(db):
    seed_options(db)
    assert er.get_enrich_preview(db=db, user=SimpleNamespace(id=2))["eligible"] == 0
