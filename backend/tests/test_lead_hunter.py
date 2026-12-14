"""Ajan ekibi adım 5: müşteri avcısı — sabit Places yanıtlarıyla (gerçek API çağrılmaz)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import agents.lead_hunter as hunter
from agents.orchestrator import RUNNERS, run_agent
from agents.store import _dump, get_settings, set_mode
from config import settings
from database import (
    AgentFinding, AgentRun, ApiUsageLog, Base, CategoryModel, FindingEvidence, Lead, LeadDiscoveryScan, User,
)
from lead_discovery import DiscoveryError

ORG = 1


def _place(pid, name, phone="0264 111 22 33", count=40, rating=4.6, status="OPERATIONAL", website=""):
    return {
        "google_place_id": pid, "business_name": name, "address": f"{name} Sk. No:1, Serdivan/Sakarya",
        "phone_number": phone, "rating": rating, "rating_count": count, "latitude": 40.7, "longitude": 30.3,
        "business_status": status, "website": website, "maps_url": f"https://maps.google.com/?cid={pid}",
    }


@pytest.fixture()
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner"))
    s.add(CategoryModel(user_id=ORG, id="berber", label="Berberler", icon="scissors"))
    s.add(CategoryModel(user_id=ORG, id="yuzme", label="Yüzme kulüpleri", icon="building-2"))
    s.commit()
    monkeypatch.setattr(settings, "agent_lock_path", str(tmp_path / "agents.lock"))
    monkeypatch.setattr(settings, "google_places_api_key", "test-key")
    saved = dict(RUNNERS)
    RUNNERS.clear()
    RUNNERS["lead_hunter"] = hunter.run
    yield s
    RUNNERS.clear()
    RUNNERS.update(saved)
    s.close()


def _configure(db, segments, daily_candidates=15):
    row = get_settings(db, ORG, "lead_hunter")
    row.config_json = _dump({"segments": segments, "daily_candidates": daily_candidates})
    set_mode(db, ORG, "lead_hunter", "shadow")
    db.commit()


SEG = {"sector": "berber", "city": "Sakarya", "district": "", "category": "berber", "priority": "yuksek"}


def _fake_search(results, calls):
    def fake(api_key, *, text_query, center=None, radius_m=2500, page_token=None, field_mask=""):
        calls.append(text_query)
        assert "businessStatus" in field_mask
        return results, None
    return fake


def test_finds_candidates_skips_known_and_inactive(db, monkeypatch):
    db.add(Lead(user_id=ORG, isletme_adi="Eski Berber", category="berber", sehir="Sakarya", google_place_id="p-known"))
    db.add(Lead(user_id=ORG, isletme_adi="Telefon Berber", category="berber", sehir="Sakarya", whatsapp="0264 999 88 77"))
    db.commit()
    results = [
        _place("p1", "Alaz Berber", count=80, website="https://alaz.example"),
        _place("p2", "Makas Kuaför", phone="0264 222 33 44", count=3, rating=3.9),
        _place("p-known", "Eski Berber"),
        _place("p3", "Aynı Telefon", phone="0264 999 88 77"),
        _place("p4", "Kapalı Berber", phone="0264 555 00 00", status="CLOSED_PERMANENTLY"),
        _place("p5", "Sessiz Berber", phone="", website=""),
        _place("p6", "Yorumsuz Berber", phone="0264 777 00 00", count=0),
    ]
    calls: list[str] = []
    monkeypatch.setattr(hunter, "search_text", _fake_search(results, calls))
    _configure(db, [SEG])

    run = run_agent(db, ORG, "lead_hunter")

    assert run.status == "success", run.log_json
    titles = [f.title for f in db.query(AgentFinding).order_by(AgentFinding.id.desc())]
    assert titles == ["Alaz Berber", "Makas Kuaför"]  # en iyisi en son yazılır, gelen kutusunda üstte
    alaz = db.query(AgentFinding).filter(AgentFinding.title == "Alaz Berber").one()
    assert alaz.confidence == "verified" and alaz.type == "lead_candidate"
    assert '"category": "berber"' in alaz.payload_json and '"google_place_id": "p1"' in alaz.payload_json
    assert "Neden önerildi" in alaz.summary
    ev = db.query(FindingEvidence).filter(FindingEvidence.finding_id == alaz.id).all()
    assert {e.field for e in ev} == {"isletme_adi", "adres", "whatsapp"} and all(e.verified_by_code for e in ev)
    # Places: ajan bütçesi ve kuruluşun genel sayacı aynı sayıda düşer
    assert calls and '"places": %d' % len(calls) in run.spent_json
    assert db.query(ApiUsageLog).one().query_count == len(calls)
    assert db.query(LeadDiscoveryScan).count() == 1
    assert "kapalı görünüyor" in run.log_json and "zaten listede" in run.log_json


def test_second_run_does_not_repeat_and_respects_rescan(db, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(hunter, "search_text", _fake_search([_place("p1", "Alaz Berber")], calls))
    _configure(db, [SEG])
    run_agent(db, ORG, "lead_hunter")
    first_calls = len(calls)
    run2 = run_agent(db, ORG, "lead_hunter")
    assert len(calls) == first_calls  # 24 saat dolmadan aynı hedef taranmaz
    assert "sırası gelen hedef yok" in run2.log_json
    # 2 gün sonra yeniden taranır ama aynı işletme tekrar önerilmez
    db.query(LeadDiscoveryScan).update({LeadDiscoveryScan.scanned_at: datetime.utcnow() - timedelta(days=2)})
    db.commit()
    run3 = run_agent(db, ORG, "lead_hunter")
    assert len(calls) > first_calls
    assert run3.findings_created == 0 and run3.findings_skipped_duplicate == 1
    assert db.query(AgentFinding).count() == 1


def test_daily_candidate_limit(db, monkeypatch):
    results = [_place(f"p{i}", f"Berber {i}", phone=f"0264 100 00 {i:02d}") for i in range(10)]
    monkeypatch.setattr(hunter, "search_text", _fake_search(results, []))
    _configure(db, [SEG], daily_candidates=3)
    run = run_agent(db, ORG, "lead_hunter")
    assert run.findings_created == 3


def test_paused_category_and_empty_targets(db, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(hunter, "search_text", _fake_search([_place("p1", "Alaz Berber")], calls))
    _configure(db, [])
    assert "Hedef listesi boş" in run_agent(db, ORG, "lead_hunter").log_json
    db.query(CategoryModel).filter(CategoryModel.id == "berber").update({CategoryModel.paused: True})
    db.commit()
    _configure(db, [SEG])
    run = run_agent(db, ORG, "lead_hunter")
    assert "beklemede" in run.log_json and calls == []


def test_places_auth_error_stops_service(db, monkeypatch):
    def boom(*a, **k):
        raise DiscoveryError("Google Places API anahtarı geçersiz veya yetkisiz", status_code=403)

    monkeypatch.setattr(hunter, "search_text", boom)
    _configure(db, [SEG])
    run = run_agent(db, ORG, "lead_hunter")
    assert run.status == "failed" and run.error_code == "service_abort:places"


def test_budget_runs_out_mid_run(db, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(hunter, "search_text", _fake_search([_place("p1", "Alaz Berber")], calls))
    row = get_settings(db, ORG, "lead_hunter")
    row.daily_budget_json = _dump({"places": 2, "tavily": 0, "model_calls": 0})
    _configure(db, [SEG])
    run = run_agent(db, ORG, "lead_hunter")
    assert len(calls) == 2 and run.status == "partial"
    assert run.findings_created == 1  # elde edilenler yine yazılır


def test_priority_order_and_rotation():
    now = datetime(2026, 12, 8, 4, 0)
    low = {**SEG, "city": "Bolu", "priority": "dusuk"}
    mid = {**SEG, "city": "Kocaeli", "priority": "orta"}
    high = {**SEG, "priority": "yuksek"}
    scans = {hunter.segment_key(high): now - timedelta(hours=30)}
    chosen, _ = hunter.pick_segments([low, mid, high], scans, set(), now)
    assert [s["city"] for s in chosen] == ["Sakarya", "Kocaeli"]
    scans[hunter.segment_key(low)] = now - timedelta(days=2)  # düşük öncelik 4 günde bir
    chosen, notes = hunter.pick_segments([low], scans, set(), now)
    assert chosen == []
    assert notes == ["berber / Bolu: son tarama 2 gün önce; düşük öncelik 4 günde bir taranır, sırası gelmedi"]


def test_daily_target_is_not_skipped_by_a_few_seconds():
    """Gece 04:00 çalışması dün 04:00:05'te taranan günlük hedefi 1 saniye farkla atlamamalı."""
    high = {**SEG, "priority": "yuksek"}
    now = datetime(2026, 12, 10, 1, 0, 4)
    scans = {hunter.segment_key(high): datetime(2026, 12, 9, 1, 0, 5)}
    chosen, notes = hunter.pick_segments([high], scans, set(), now)
    assert chosen == [high] and notes == []
    # Aynı gün elle taranmışsa (8 saat önce) sırası gelmez ve gerekçesi yazılır
    scans = {hunter.segment_key(high): now - timedelta(hours=8)}
    chosen, notes = hunter.pick_segments([high], scans, set(), now)
    assert chosen == [] and "son tarama 8 saat önce" in notes[0]


def test_keyword_stuffed_duplicate_phone_is_dropped():
    p = _place("x", "Sakarya Berber Kuaför Saç Sakal Ucuz")
    assert hunter.inactive_reason(p, {"2641112233": 2}) is not None
    assert hunter.inactive_reason(p, {"2641112233": 1}) is None
    assert not hunter.looks_keyword_stuffed("Alaz Erkek Kuaförü")


def test_validate_config(db):
    ok = hunter.validate_config(db, ORG, {"segments": [SEG], "daily_candidates": 10})
    assert ok["segments"] == [{**SEG, "active": True}]
    with pytest.raises(ValueError, match="Kategori bulunamadı"):
        hunter.validate_config(db, ORG, {"segments": [{**SEG, "category": "yok"}]})
    with pytest.raises(ValueError, match="iki kez"):
        hunter.validate_config(db, ORG, {"segments": [SEG, SEG]})
    with pytest.raises(ValueError, match="sektör ve şehir"):
        hunter.validate_config(db, ORG, {"segments": [{"category": "berber", "city": "Sakarya"}]})


def test_instagram_in_website_field_goes_to_instagram():
    assert hunter.split_web_presence("https://instagram.com/olympiaswimm?igshid=ZDdkNTZiNTM=") == ("", "@olympiaswimm")
    assert hunter.split_web_presence("https://www.instagram.com/swimming_academy54") == ("", "@swimming_academy54")
    assert hunter.split_web_presence("https://www.instagram.com/p/Cx1/") == ("", "")
    assert hunter.split_web_presence("https://kobasyuzme.com/?utm_source=gmb&lang=tr") == ("https://kobasyuzme.com/?lang=tr", "")
    assert hunter.split_web_presence("") == ("", "")


def test_candidate_payload_separates_instagram(db, monkeypatch):
    results = [_place("p1", "Olympia Yüzme", website="https://instagram.com/olympiaswimm?igshid=x")]
    monkeypatch.setattr(hunter, "search_text", _fake_search(results, []))
    _configure(db, [SEG])
    run_agent(db, ORG, "lead_hunter")
    f = db.query(AgentFinding).one()
    assert '"instagram": "@olympiaswimm"' in f.payload_json and '"website": ""' in f.payload_json
    assert "Instagram: @olympiaswimm" in f.summary and "Instagram'ı var" in f.summary


def test_instagram_only_business_is_not_dropped():
    p = _place("x", "Insta Yüzme", phone="", website="https://instagram.com/insta_yuzme")
    assert hunter.inactive_reason(p, {}) is None


LOW = {"sector": "yüzme kulübü", "city": "Sakarya", "district": "", "category": "yuzme", "priority": "dusuk"}


def test_manual_scan_runs_only_the_chosen_target(db, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(hunter, "search_text", _fake_search([_place("p1", "Dalga Yüzme")], calls))
    _configure(db, [SEG, LOW])
    # Düşük öncelikli hedef dün tarandı: sıraya göre bugün gelmezdi, elle başlatınca yine taranır.
    db.add(LeadDiscoveryScan(user_id=ORG, region_key=hunter.segment_key(LOW), city="Sakarya", district="",
                             sector_keyword="yüzme kulübü", scanned_at=datetime.utcnow() - timedelta(hours=30)))
    db.commit()

    run = run_agent(db, ORG, "lead_hunter", force=True, options={"only_segment": hunter.segment_key(LOW)})

    assert run.status == "success", run.log_json
    assert calls and all("yüzme" in q.lower() for q in calls)  # berber hedefi taranmadı
    assert "Elle başlatıldı" in run.log_json
    assert db.query(AgentFinding).one().title == "Dalga Yüzme"
    # Kayıtlı ayar değişmedi
    assert "only_segment" not in get_settings(db, ORG, "lead_hunter").config_json


def test_scan_now_endpoint(db, monkeypatch):
    from fastapi.testclient import TestClient

    from auth import verify_token
    from database import get_db
    from main import app

    monkeypatch.setattr(hunter, "search_text", _fake_search([_place("p1", "Alaz Berber")], []))
    _configure(db, [SEG])
    db.add(User(id=2, username="emp", email="e@x.test", password_hash="x", role="employee", owner_id=ORG))
    db.commit()
    who = {"id": ORG}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[verify_token] = lambda: db.get(User, who["id"])
    try:
        c = TestClient(app)
        key = {k: SEG[k] for k in ("sector", "city", "district")}
        who["id"] = 2
        assert c.post("/api/agents/lead_hunter/scan", json=key).status_code == 403
        who["id"] = ORG
        assert c.post("/api/agents/lead_hunter/scan", json={"sector": "kasap", "city": "Sakarya"}).status_code == 404
        r = c.post("/api/agents/lead_hunter/scan", json=key)
        assert r.status_code == 200 and r.json()["status"] == "success" and r.json()["findings_created"] == 1
        # Aynı gün ikinci kez: hak boşa gitmesin diye reddedilir
        r2 = c.post("/api/agents/lead_hunter/scan", json=key)
        assert r2.status_code == 409 and "saat sonra" in r2.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(verify_token, None)


def test_scan_now_reports_lock_problem(db, monkeypatch):
    from fastapi.testclient import TestClient

    from auth import verify_token
    from database import get_db
    from main import app

    _configure(db, [SEG])
    monkeypatch.setattr(settings, "agent_lock_path", "/proc/yazilamaz/agents.lock")
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[verify_token] = lambda: db.get(User, ORG)
    try:
        r = TestClient(app).post("/api/agents/lead_hunter/scan", json={k: SEG[k] for k in ("sector", "city", "district")})
        assert r.status_code == 503 and "kilidi" in r.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(verify_token, None)


def test_default_lock_lives_in_app_folder():
    from pathlib import Path

    import config

    assert Path(config.Settings().agent_lock_path).parent == Path(config.__file__).resolve().parent


def test_inactive_segment_is_never_picked():
    now = datetime(2026, 12, 14, 12, 0)
    passive = {**SEG, "sector": "dövme", "active": False}
    active = {**SEG, "active": True}
    assert hunter.clean_segment({**SEG, "active": False})["active"] is False
    assert hunter.clean_segment(SEG)["active"] is True
    chosen, _ = hunter.pick_segments([passive, active], {}, set(), now)
    assert chosen == [active]
