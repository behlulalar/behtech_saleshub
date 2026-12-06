"""Zenginleştirme boru hattı: bellek içi SQLite + sahte araçlar (Tavily, Nemotron, sayfa getirme yok)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from agent import enrich as en
from agent import signals as sg
from agent import tavily_client as tv
from agent.resolver import Choice
from agent.web_fetch import FetchError, parse_html
from database import Base, CategoryModel, Lead, LeadEnrichment, LeadSignal, SignalFeedback

ORG = 1
SITE = "https://sultanberber.com/"
SITE_HTML = """<html><head><title>Sultan Berber | Eskişehir</title>
<script src="https://widget.booksy.com/w.js"></script></head><body>
<h1>Sultan Berber</h1><p>Tel: <a href="tel:+905321112233">0532 111 22 33</a></p>
<a href="https://wa.me/905321112233">WhatsApp</a>
<a href="https://www.instagram.com/sultanberber/">Instagram</a>
<a href="/randevu">Online Randevu Al</a></body></html>"""
OTHER_HTML = "<html><head><title>Kral Kuaför</title></head><body>Kral Kuaför Ankara 0555 000 00 00</body></html>"


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Lead.__table__, LeadEnrichment.__table__, LeadSignal.__table__, SignalFeedback.__table__, CategoryModel.__table__])
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


def add_lead(db, name="Sultan Berber", city="Eskişehir", phone="0532 111 22 33", category="berber", durum="Yeni", instagram=""):
    lead = Lead(user_id=ORG, category=category, isletme_adi=name, sehir=city, whatsapp=phone, durum=durum, instagram=instagram)
    db.add(lead)
    db.commit()
    return lead


def hit(url, title="", content=""):
    return tv.SearchHit(title=title, url=url, content=content, score=0.5)


def make_tools(hits=None, choice=None, pages=None, fetch_error=None, search_error=None):
    calls = {"search": [], "fetch": []}

    def search(db, **kw):
        calls["search"].append(kw["query"])
        if search_error:
            raise search_error
        return tv.SearchResponse(hits=list(hits or []), credits=1, duration_ms=5, run_id=1)

    def fetch(url):
        calls["fetch"].append(url)
        if fetch_error:
            raise fetch_error
        if url not in (pages or {}):
            raise FetchError("http_error", "404")  # gerçek getirici de bilinmeyen sayfada FetchError verir
        return pages[url]

    def choose(db, **kw):
        return choice or Choice(None, None, "aday yok", used_llm=False, run_id=9)

    return en.Tools(search=search, fetch=fetch, chat=None, choose=choose), calls


def active(db, lead_id):
    rows = db.query(LeadSignal).filter(LeadSignal.lead_id == lead_id, LeadSignal.superseded_at.is_(None)).all()
    out: dict[str, list[LeadSignal]] = {}
    for r in rows:
        out.setdefault(r.signal_type, []).append(r)
    return out


def test_happy_path_writes_verified_signals_with_sources_and_quotes(db):
    lead = add_lead(db)
    tools, calls = make_tools(
        hits=[hit(SITE, "Sultan Berber Eskişehir", "Erkek kuaförü")],
        choice=Choice(SITE, None, "ad ve şehir", used_llm=True, run_id=9),
        pages={SITE: parse_html(SITE_HTML, SITE)},
    )
    result = en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)

    assert result.status == "done" and result.searches >= 1 and result.pages >= 1
    got = active(db, lead.id)
    assert got[sg.WEBSITE][0].confidence == sg.VERIFIED and got[sg.WEBSITE][0].source_url == SITE
    assert got[sg.INSTAGRAM][0].value == "@sultanberber" and got[sg.INSTAGRAM][0].source_kind == "web_page"
    assert got[sg.BOOKING_SYSTEM][0].value == "Booksy" and got[sg.BOOKING_SYSTEM][0].confidence == sg.VERIFIED
    # kural: kaynağı olmayan bilgi yok. Her satırda ya kaynak adresi ya CRM/agent kaynağı vardır; web_page'de alıntı da zorunlu
    for rows in got.values():
        for r in rows:
            if r.source_kind == "web_page":
                assert r.source_url and r.quote
    enr = db.query(LeadEnrichment).filter_by(lead_id=lead.id).one()
    assert enr.status == "done" and enr.attempts == 1 and enr.searches_used >= 1 and enr.signals_found >= 4


def test_page_of_another_business_yields_no_page_signals(db):
    lead = add_lead(db)
    tools, _ = make_tools(
        hits=[hit("https://kral.example/", "Kral", "Kral")],
        choice=Choice("https://kral.example/", None, "x", used_llm=True),
        pages={"https://kral.example/": parse_html(OTHER_HTML, "https://kral.example/")},
    )
    result = en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)

    got = active(db, lead.id)
    assert result.status == "done" and result.error == "page_mismatch"
    assert got[sg.WEBSITE][0].confidence == sg.NOT_FOUND  # yanlış işletmenin sitesi web sitesi olarak yazılmaz
    assert all(r.source_kind != "web_page" for rows in got.values() for r in rows)


def test_fetch_error_is_recorded_not_fatal(db):
    lead = add_lead(db)
    tools, _ = make_tools(
        choice=Choice(SITE, None, "x", used_llm=True),
        fetch_error=FetchError("robots_disallowed"),
    )
    result = en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    assert result.status == "done" and result.error == "fetch_robots_disallowed"
    assert active(db, lead.id)[sg.WEBSITE][0].confidence == sg.NOT_FOUND


def test_nothing_found_writes_not_found_markers_with_scope_in_quote(db):
    lead = add_lead(db, instagram="")
    tools, _ = make_tools()
    result = en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    got = active(db, lead.id)
    for kind in (sg.BOOKING_SYSTEM, sg.WEBSITE, sg.INSTAGRAM):
        row = got[kind][0]
        assert row.confidence == sg.NOT_FOUND and row.value == "tespit edilmedi" and "arama" in (row.quote or "")
    assert result.signals == 1  # yalnızca CRM'deki telefon gerçek bir sinyaldir; not_found sayılmaz


def test_crm_instagram_is_recorded_as_crm_sourced(db):
    lead = add_lead(db, instagram="@Sultan.Berber")
    tools, _ = make_tools()
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    ig = active(db, lead.id)[sg.INSTAGRAM]
    assert [r.value for r in ig] == ["@sultan.berber"] and ig[0].source_kind == "crm"


def test_instagram_from_search_hit_requires_name_in_the_snippet(db):
    lead = add_lead(db)
    ig_url = "https://www.instagram.com/sultanberber/"
    good = hit(ig_url, "Sultan Berber (@sultanberber)", "Sultan Berber Eskişehir resmi hesap")
    tools, _ = make_tools(hits=[good], choice=Choice(None, ig_url, "x", used_llm=True))
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    row = active(db, lead.id)[sg.INSTAGRAM][0]
    assert row.confidence == sg.INFERRED and row.source_kind == "search_result" and row.source_url == ig_url
    assert "Sultan" in row.quote

    lead2 = add_lead(db, name="Sultan Berber 2")
    bad = hit(ig_url, "Bir profil", "Hiç ilgisiz içerik")  # işletme adı özette geçmiyor
    tools2, _ = make_tools(hits=[bad], choice=Choice(None, ig_url, "x", used_llm=True))
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead2, tools=tools2)
    assert active(db, lead2.id)[sg.INSTAGRAM][0].confidence == sg.NOT_FOUND


def test_booking_platform_listing_in_search_results_is_inferred_with_real_quote(db):
    lead = add_lead(db)
    listing = hit("https://booksy.com/tr-tr/123_sultan-berber", "Sultan Berber - Booksy", "Sultan Berber Eskişehir randevu al")
    tools, _ = make_tools(hits=[listing])
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    row = active(db, lead.id)[sg.BOOKING_SYSTEM][0]
    assert row.value == "Booksy" and row.confidence == sg.INFERRED and row.source_kind == "search_result"
    assert sg.fold(row.quote) in sg.fold(f"{listing.title}. {listing.content}")


def test_rerun_supersedes_old_signals(db):
    lead = add_lead(db)
    tools, _ = make_tools()
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    first_ids = {r.id for rows in active(db, lead.id).values() for r in rows}
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    second_ids = {r.id for rows in active(db, lead.id).values() for r in rows}
    assert first_ids and second_ids and not (first_ids & second_ids)
    old = db.query(LeadSignal).filter(LeadSignal.id.in_(first_ids)).all()
    assert all(r.superseded_at is not None for r in old)
    assert db.query(LeadEnrichment).filter_by(lead_id=lead.id).one().attempts == 2


@pytest.mark.parametrize("code", ["tavily_auth_failed", "tavily_quota_exceeded"])
def test_auth_and_quota_errors_abort_the_whole_batch(db, code):
    lead = add_lead(db)
    tools, _ = make_tools(search_error=tv.TavilyError(code, "x", status_code=401))
    with pytest.raises(en.EnrichmentAbort) as info:
        en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    assert info.value.code == code
    enr = db.query(LeadEnrichment).filter_by(lead_id=lead.id).one()
    assert enr.status == "failed" and not db.query(LeadSignal).filter_by(lead_id=lead.id).count()


def test_missing_tavily_key_aborts(db):
    lead = add_lead(db)
    tools, _ = make_tools(search_error=tv.TavilyNotConfiguredError("yok"))
    with pytest.raises(en.EnrichmentAbort) as info:
        en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    assert info.value.code == "tavily_not_configured"


def test_transient_search_error_does_not_stop_the_lead(db):
    lead = add_lead(db)
    tools, _ = make_tools(search_error=tv.TavilyError("tavily_rate_limited", "x", status_code=429))
    result = en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    assert result.status == "done" and result.error == "tavily_rate_limited"


def test_unexpected_exception_marks_only_that_lead_failed(db):
    lead = add_lead(db)
    tools, _ = make_tools()

    def boom(db, **kw):
        raise ValueError("beklenmeyen")

    tools.choose = boom
    result = en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    assert result.status == "failed" and result.error.startswith("error_ValueError")
    assert db.query(LeadEnrichment).filter_by(lead_id=lead.id).one().status == "failed"


def test_second_booking_page_on_same_host_is_read_within_limit(db):
    lead = add_lead(db)
    book_html = '<html><head><title>Sultan Berber Randevu</title></head><body>Sultan Berber <a href="https://app.setmore.com/x">Randevu</a></body></html>'
    tools, calls = make_tools(
        choice=Choice(SITE, None, "x", used_llm=True),
        pages={SITE: parse_html(SITE_HTML.replace('<script src="https://widget.booksy.com/w.js"></script>', ""), SITE), "https://sultanberber.com/randevu": parse_html(book_html, "https://sultanberber.com/randevu")},
    )
    en.enrich_lead(db, org_id=ORG, requested_by=ORG, lead=lead, tools=tools)
    assert calls["fetch"] == [SITE, "https://sultanberber.com/randevu"]
    assert any(r.value == "Setmore" for r in active(db, lead.id)[sg.BOOKING_SYSTEM])


# --- seçim ve toplu çalıştırma ---


def test_select_leads_skips_paused_categories_done_and_contacted(db):
    db.add(CategoryModel(user_id=ORG, id="guzellik", label="Güzellik", paused=True))
    db.add(CategoryModel(user_id=ORG, id="berber", label="Berber", paused=False))
    db.commit()
    a = add_lead(db, name="A Berber", category="berber")
    add_lead(db, name="B Salon", category="guzellik")  # beklemede
    add_lead(db, name="C Berber", category="berber", durum="Müşteri")  # aranmış
    d = add_lead(db, name="D Berber", category="berber")
    db.add(LeadEnrichment(user_id=ORG, lead_id=d.id, status="done"))  # zaten tamam
    db.commit()
    assert [lead.id for lead in en.select_leads(db, ORG)] == [a.id]
    assert {lead.id for lead in en.select_leads(db, ORG, include_done=True)} == {a.id, d.id}
    explicit = en.select_leads(db, ORG, lead_ids=[d.id], include_done=True)
    assert [lead.id for lead in explicit] == [d.id]


def test_select_leads_respects_limit_and_category(db):
    db.add(CategoryModel(user_id=ORG, id="berber", label="Berber", paused=False))
    db.commit()
    for i in range(5):
        add_lead(db, name=f"Berber {i}", category="berber")
    assert len(en.select_leads(db, ORG, limit=3)) == 3
    assert len(en.select_leads(db, ORG, category="yok")) == 0


def test_batch_runs_pending_leads_and_aborts_remaining_on_quota(db):
    leads = [add_lead(db, name=f"Berber {i}") for i in range(3)]
    batch = en.queue_batch(db, ORG, leads)
    state = {"n": 0}

    def search(db_, **kw):
        state["n"] += 1
        # Her lead randevu + Instagram için 2 arama yapar: 1. lead = çağrı 1-2, 2. lead'in ilk araması = çağrı 3
        if state["n"] == 3:
            raise tv.TavilyError("tavily_quota_exceeded", "x", status_code=432)
        return tv.SearchResponse(hits=[], credits=1, duration_ms=1, run_id=1)

    tools = en.Tools(search=search, fetch=lambda u: None, chat=None, choose=lambda db_, **kw: Choice(None, None, "aday yok", False))
    out = en.run_batch(db, org_id=ORG, requested_by=ORG, batch_id=batch, tools=tools)

    assert out["aborted"] == "tavily_quota_exceeded" and out["done"] == 1 and out["failed"] == 2
    rows = {r.lead_id: r for r in db.query(LeadEnrichment).all()}
    assert rows[leads[0].id].status == "done"
    assert rows[leads[1].id].status == "failed" and rows[leads[2].id].status == "failed"
    assert rows[leads[2].id].last_error == "tavily_quota_exceeded"


def test_batch_in_progress_and_stale_expiry(db):
    lead = add_lead(db)
    en.queue_batch(db, ORG, [lead])
    assert en.batch_in_progress(db, ORG) is True
    row = db.query(LeadEnrichment).one()
    row.updated_at = datetime.utcnow() - timedelta(minutes=45)
    db.commit()
    assert en.batch_in_progress(db, ORG) is False
    assert db.query(LeadEnrichment).one().last_error == "stale"
