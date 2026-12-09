"""Kademe 3a: pazar araştırmacısı — arama, sayfa ve modeller sahte (gerçek API çağrılmaz)."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import agents.llm as agent_llm
import agents.market_researcher as mr
from agent import tavily_client
from agent.web_fetch import FetchedPage, FetchError
from agents.budget import daily_budget
from agents.orchestrator import RUNNERS, run_agent
from agents.store import set_mode
from config import settings
from database import AgentFinding, AgentRun, Base, FindingEvidence, User

ORG = 1

HOME = (
    "KulüpPro spor kulübü yönetim yazılımı. Yüzme okulları için yoklama, aidat ve veli bildirimi tek panelde. "
    "Fiyatlar sayfamıza göz atın."
)
PRICES = "Başlangıç paketi aylık 1.250 TL. Pro paket aylık 2.400 TL, sınırsız öğrenci. Yıllık alımda 2 ay hediye."
NEWS = "Yüzme şampiyonası sonuçları açıklandı. Kulüpler madalya kazandı."


def page(url, text, links=()):
    return FetchedPage(url=url, status=200, title="", text=text, links=list(links))


PAGES = {
    "https://kulupro.com.tr/": page("https://kulupro.com.tr/", HOME, [("https://kulupro.com.tr/fiyatlar", "Fiyatlar")]),
    "https://kulupro.com.tr/fiyatlar": page("https://kulupro.com.tr/fiyatlar", PRICES),
    "https://haber.example/yuzme": page("https://haber.example/yuzme", NEWS),
}

EXTRACT = {
    "rakip_mi": True,
    "urun": "KulüpPro",
    "firma": "Uydurma Yazılım AŞ",
    "iddialar": [
        {"tur": "fiyat", "iddia": "Başlangıç paketi aylık 1.250 TL", "alinti": "Başlangıç paketi aylık 1.250 TL"},
        {"tur": "fiyat", "iddia": "Pro paket aylık 2.400 TL", "alinti": "Pro paket aylık 2.400 TL, sınırsız öğrenci"},
        {"tur": "fiyat", "iddia": "Kurumsal paket 9.900 TL", "alinti": "Pro paket aylık 2.400 TL"},  # sayı alıntıda yok
        {"tur": "ozellik", "iddia": "Yoklama ve aidat takibi", "alinti": "yoklama, aidat ve veli bildirimi"},
        {"tur": "paket", "iddia": "Kurumsal paket var", "alinti": "Kurumsal paket iletişime geçin"},  # sayfada yok
    ],
}


@pytest.fixture()
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner"))
    s.commit()
    monkeypatch.setattr(settings, "agent_lock_path", str(tmp_path / "agents.lock"))
    monkeypatch.setattr(settings, "groq_api_key", "test")
    monkeypatch.setattr(settings, "nvidia_api_key", "")
    monkeypatch.setattr(settings, "tavily_api_key", "test")
    saved = dict(RUNNERS)
    RUNNERS.clear()
    RUNNERS["market_researcher"] = mr.run
    yield s
    RUNNERS.clear()
    RUNNERS.update(saved)
    s.close()


@pytest.fixture()
def fakes(monkeypatch):
    calls = {"search": [], "fetch": [], "models": []}

    def search(db, *, query, **kw):
        calls["search"].append(query)
        hits = [
            tavily_client.SearchHit("KulüpPro", "https://www.kulupro.com.tr/", "", 0.9),
            tavily_client.SearchHit("Instagram", "https://instagram.com/kulupro", "", 0.8),
            tavily_client.SearchHit("Haber", "https://haber.example/yuzme", "", 0.5),
        ]
        return tavily_client.SearchResponse(hits=hits, credits=1, duration_ms=1, run_id=1)

    def fetch(url):
        calls["fetch"].append(url)
        key = url.replace("www.", "")
        if key not in PAGES:
            raise FetchError("http_error")
        return PAGES[key]

    def call(choice, *, system, user, max_tokens):
        calls["models"].append(choice.model)
        if system is mr.VERIFY_SYSTEM:
            n = user.count("İddia:")
            return json.dumps(["evet"] * n), 50
        return json.dumps(EXTRACT), 400

    monkeypatch.setattr(tavily_client, "search", search)
    monkeypatch.setattr(mr, "fetch_page", fetch)
    monkeypatch.setattr(agent_llm, "call", call)
    return calls


def run(db):
    set_mode(db, ORG, "market_researcher", "shadow")
    db.commit()
    return run_agent(db, ORG, "market_researcher")


def test_run_creates_verified_competitor_note(db, fakes):
    r = run(db)
    assert r.status == "success", r.log_json
    notes = db.query(AgentFinding).filter_by(type="market_note").all()
    assert len(notes) == 1
    f = notes[0]
    payload = json.loads(f.payload_json)
    assert f.title == "Rakip: KulüpPro"
    assert payload["vendor"] == ""  # firma adı sayfada geçmiyor: kullanılmaz
    kinds = [c["tur"] for c in payload["claims"]]
    assert kinds == ["fiyat", "fiyat", "ozellik"]  # uydurma sayı ve sayfada olmayan alıntı elendi
    assert "1.250 TL" in payload["text"] and "9.900" not in payload["text"]
    ev = db.query(FindingEvidence).filter_by(finding_id=f.id).all()
    assert all(e.verified_by_code for e in ev)
    assert {e.source_url for e in ev if e.field == "fiyat"} == {"https://kulupro.com.tr/fiyatlar"}
    assert f.confidence == "verified"
    # Instagram atlanır; haber sitesi yazılım değil, modele gitmez
    assert not any("instagram" in u for u in fakes["fetch"])
    assert fakes["models"].count("openai/gpt-oss-120b") == 1  # çıkarma
    assert "qwen/qwen3.8-27b" in fakes["models"]  # doğrulama farklı modelle


def test_unchanged_prices_not_repeated(db, fakes):
    run(db)
    r2 = run_agent(db, ORG, "market_researcher")
    assert db.query(AgentFinding).filter_by(type="market_note").count() == 1
    assert r2.findings_skipped_duplicate == 1


def test_second_model_rejection_drops_claims(db, fakes, monkeypatch):
    def call(choice, *, system, user, max_tokens):
        if system is mr.VERIFY_SYSTEM:
            return json.dumps(["hayir"] * user.count("İddia:")), 50
        return json.dumps(EXTRACT), 400

    monkeypatch.setattr(agent_llm, "call", call)
    run(db)
    assert db.query(AgentFinding).count() == 0


def test_not_competitor(db, fakes, monkeypatch):
    monkeypatch.setattr(agent_llm, "call", lambda choice, **kw: ('{"rakip_mi": false}', 100))
    r = run(db)
    assert r.status == "success"
    assert db.query(AgentFinding).count() == 0


def test_tavily_quota_aborts(db, fakes, monkeypatch):
    def boom(db, **kw):
        raise tavily_client.TavilyError("tavily_quota_exceeded", "kota")

    monkeypatch.setattr(tavily_client, "search", boom)
    r = run(db)
    assert r.status == "failed" and r.error_code == "service_abort:tavily"


def test_weekly_budget_not_split_by_days(db):
    budgets = daily_budget(db, ORG, "market_researcher")
    assert budgets["tavily"].limit == 40


def test_check_claims_numbers_and_quotes():
    source = "Aylık 1.250 TL. Yıllık 12.000 TL."
    kept, dropped = mr.check_claims(
        [
            {"tur": "fiyat", "iddia": "Aylık 1250 TL", "alinti": "Aylık 1.250 TL"},
            {"tur": "fiyat", "iddia": "Yıllık 10.000 TL", "alinti": "Yıllık 12.000 TL"},
            {"tur": "bilinmez", "iddia": "x", "alinti": "Aylık 1.250 TL"},
        ],
        source,
    )
    assert [c.text for c in kept] == ["Aylık 1250 TL"]
    assert len(dropped) == 2


def test_skip_hosts_and_price_link():
    assert mr.skip_host("tr.instagram.com") and mr.skip_host("meb.gov.tr") and not mr.skip_host("kulupro.com.tr")
    p = PAGES["https://kulupro.com.tr/"]
    assert mr.price_link(p, "kulupro.com.tr") == "https://kulupro.com.tr/fiyatlar"


def test_all_queries_used_with_per_query_cap(db, fakes):
    run(db)
    assert len(fakes["search"]) == len(mr.DEFAULT_QUERIES)


def test_market_page_becomes_price_range_note(db, fakes, monkeypatch):
    market = {
        "sayfa": "piyasa",
        "iddialar": [
            {"tur": "fiyat", "iddia": "Başlangıç paketi aylık 1.250 TL", "alinti": "Başlangıç paketi aylık 1.250 TL"},
            {"tur": "ozellik", "iddia": "Yoklama ve aidat", "alinti": "yoklama, aidat ve veli bildirimi"},
        ],
    }

    def call(choice, *, system, user, max_tokens):
        if system is mr.VERIFY_SYSTEM:
            return json.dumps(["evet"] * user.count("İddia:")), 50
        return json.dumps(market), 300

    monkeypatch.setattr(agent_llm, "call", call)
    run(db)
    f = db.query(AgentFinding).one()
    payload = json.loads(f.payload_json)
    assert f.title == "Piyasa fiyatları: kulupro.com.tr"
    assert payload["kind"] == "market_range"
    assert [c["tur"] for c in payload["claims"]] == ["fiyat"]


def test_other_page_kind_skipped(db, fakes, monkeypatch):
    monkeypatch.setattr(agent_llm, "call", lambda choice, **kw: ('{"sayfa": "diger"}', 100))
    run(db)
    assert db.query(AgentFinding).count() == 0


def test_price_without_amount_dropped():
    kept, dropped = mr.check_claims(
        [{"tur": "fiyat", "iddia": "Fiyat projeye özel", "alinti": "Fiyat: Projeye özel"}], "Fiyat: Projeye özel →"
    )
    assert kept == [] and "tutarsız fiyat" in dropped[0]


def test_prompt_excludes_clubs_own_pages():
    assert "yazılımın müşterisidir" in mr.EXTRACT_SYSTEM and '"diger"' in mr.EXTRACT_SYSTEM


def test_fallback_model_logged_and_page_kept(db, fakes, monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "test")

    def call(choice, *, system, user, max_tokens):
        if system is mr.VERIFY_SYSTEM:
            return json.dumps(["evet"] * user.count("İddia:")), 50
        if choice.model == "openai/gpt-oss-120b":
            raise RuntimeError("rate limit")
        return json.dumps(EXTRACT), 400

    monkeypatch.setattr(agent_llm, "call", call)
    r = run(db)
    assert db.query(AgentFinding).filter_by(type="market_note").count() == 1
    log = [e["msg"] for e in json.loads(r.log_json)]
    assert any("hata verdi" in m and "Nemotron 3.5 Super ile devam edildi" in m for m in log)


def test_remove_approved_note_from_archive(db, fakes):
    from fastapi import HTTPException

    from agents.inbox import approve, remove_from_archive

    run(db)
    f = db.query(AgentFinding).filter_by(type="market_note").one()
    owner = db.get(User, ORG)
    with pytest.raises(HTTPException):  # onaylanmamış not kaldırılamaz
        remove_from_archive(db, owner, ORG, [f.id])
    approve(db, owner, ORG, f.id)
    assert remove_from_archive(db, owner, ORG, [f.id]) == 1
    db.refresh(f)
    assert f.status == "rejected" and f.decision_note == "Rakipler sekmesinden kaldırıldı"
    # Silinmedi: aynı not bir sonraki çalışmada yeniden önerilmez
    r2 = run_agent(db, ORG, "market_researcher")
    assert r2.findings_skipped_duplicate == 1
    with pytest.raises(HTTPException):  # başka kuruluşun notu
        remove_from_archive(db, owner, 999, [f.id])
