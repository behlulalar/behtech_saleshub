"""Asistan testinin bulduğu hataların düzeltmeleri: ad eşleştirme, listeleme, durum/kategori karışması,
tek işletme geliri, aktivite sayımı, günlük özette beklemedeki kategoriler, cevap temizleme, kısa bağlam."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai import aggregate_tools as agg
from ai import crm_tools
from ai.capabilities.chat import _build_context_block
from ai.capabilities.chat_tools import SYSTEM_TOOLS, build_chat_messages
from ai.crm_tools import CrmToolError, search_leads
from ai.lead_match import match_leads_by_name
from ai.reply_clean import clean_reply
from database import Base, CategoryModel, Lead, LeadActivity


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Lead.__table__, CategoryModel.__table__, LeadActivity.__table__])
    s = sessionmaker(bind=engine)()
    s.add_all([
        CategoryModel(user_id=1, id="dovme", label="Dövme Stüdyoları"),
        CategoryModel(user_id=1, id="spor", label="Spor Kulüpleri"),
        CategoryModel(user_id=1, id="guzellik", label="Güzellik", paused=True),
        CategoryModel(user_id=1, id="berber", label="Berberler"),
    ])
    leads = [
        Lead(id=1, user_id=1, category="dovme", isletme_adi="Roof Tattoo Sakarya", sehir="Sakarya", durum="Müşteri",
             satis_tutari=12000, satis_tarihi="2026-10-01"),
        Lead(id=2, user_id=1, category="dovme", isletme_adi="Mavi Ink Tattoo", sehir="Sakarya", durum="Müşteri",
             satis_tutari=22500, satis_tarihi="2026-11-01"),
        Lead(id=3, user_id=1, category="spor", isletme_adi="Alaz Spor Kulübü", sehir="Eskişehir", durum="Demo Gönderildi"),
        Lead(id=4, user_id=1, category="spor", isletme_adi="Rota Performans Akademi", sehir="Eskişehir", durum="Yeni"),
        Lead(id=5, user_id=1, category="guzellik", isletme_adi="Işıl Güzellik Salonu", sehir="Eskişehir", durum="Yeni"),
        Lead(id=6, user_id=1, category="guzellik", isletme_adi="Nil Güzellik", sehir="Eskişehir", durum="Cevap Yok",
             ilk_mesaj_tarihi="2026-11-02"),
        Lead(id=7, user_id=1, category="berber", isletme_adi="Kral Berber", sehir="Bolu", durum="Müşteri",
             satis_tutari=3000, satis_tarihi="2026-11-15"),
        Lead(id=8, user_id=1, category="berber", isletme_adi="Kral Berber Salonu", sehir="Düzce", durum="Olumsuz"),
        Lead(id=9, user_id=2, category="spor", isletme_adi="Alaz Spor Kulübü", sehir="Ankara", durum="Yeni"),
    ]
    s.add_all(leads)
    s.add_all([
        LeadActivity(user_id=1, lead_id=3, activity_type="demo_gonderildi", title="Demo", activity_date=datetime(2026, 11, 12)),
        LeadActivity(user_id=1, lead_id=4, activity_type="mesaj_gonderildi", title="Mesaj", activity_date=datetime(2026, 11, 20)),
        LeadActivity(user_id=1, lead_id=3, activity_type="demo_gonderildi", title="Demo", activity_date=datetime(2026, 12, 2)),
        LeadActivity(user_id=2, lead_id=9, activity_type="demo_gonderildi", title="Demo", activity_date=datetime(2026, 11, 5)),
    ])
    s.commit()
    yield s
    s.close()


# --- ad eşleştirme -----------------------------------------------------------------------------------------

def test_typo_and_extra_words_still_find_the_business(db):
    assert [l.id for l in match_leads_by_name(db, 1, "roof tatto gallery")] == [1]
    assert [l.id for l in match_leads_by_name(db, 1, "alaz yüzme kulübü")] == [3]  # başka kuruluşun Alaz'ı değil


def test_sector_words_alone_never_match(db):
    assert match_leads_by_name(db, 1, "tattoo stüdyo") == []
    assert match_leads_by_name(db, 1, "Mavi Kedi Berber") == []


def test_equal_scores_return_every_candidate(db):
    assert {l.id for l in match_leads_by_name(db, 1, "kral berber")} == {7, 8}


# --- search_leads: listeleme ve yaklaşık eşleşme --------------------------------------------------------------

def test_empty_query_with_category_lists_members_and_total(db):
    out = search_leads(db, 1, query="", category="spor kulüplerinde")
    assert {l["business_name"] for l in out["leads"]} == {"Alaz Spor Kulübü", "Rota Performans Akademi"}
    assert out["total"] == 2


def test_unknown_category_returns_valid_labels(db):
    out = search_leads(db, 1, category="restoran")
    assert out["total"] == 0 and "Spor Kulüpleri" in out["no_match_hint"]["valid_categories"]


def test_typo_name_falls_back_to_approximate_match(db):
    out = search_leads(db, 1, query="roof tatto gallery")
    assert out["approximate_match"] is True and [l["business_name"] for l in out["leads"]] == ["Roof Tattoo Sakarya"]


def test_no_query_no_filter_returns_nothing(db):
    assert search_leads(db, 1)["count"] == 0


# --- count_leads: "müşteri" bir durumdur -------------------------------------------------------------------

def test_status_name_given_as_category_is_counted_as_status(db):
    out = agg.count_leads(db, 1, category="müşteri")
    assert out["total"] == 3 and "durum" in out["interpretation"][0]


# --- sales_summary: tek işletme --------------------------------------------------------------------------

def test_revenue_for_one_business_by_typed_name(db):
    out = agg.sales_summary(db, 1, business_name="roof tatto gallery")
    assert out["total_revenue"] == 12000 and out["scope"] == "tek işletme: Roof Tattoo Sakarya"
    assert "all_time_revenue_in_crm" not in out  # genel toplam tek işletme cevabına karışmaz
    assert agg.sales_summary(db, 1)["all_time_revenue_in_crm"] == 37500


def test_revenue_unknown_business_is_not_the_grand_total(db):
    out = agg.sales_summary(db, 1, business_name="Mavi Kedi Berber")
    assert out["no_match"] is True and out["total_revenue"] is None


def test_revenue_ambiguous_business_lists_candidates(db):
    out = agg.sales_summary(db, 1, business_name="kral berber")
    assert out["ambiguous"] is True
    assert {c["business_name"]: c["revenue"] for c in out["candidates"]} == {"Kral Berber": 3000, "Kral Berber Salonu": 0}


# --- count_activities -----------------------------------------------------------------------------------

def test_count_activities_in_a_month(db):
    out = agg.count_activities(db, 1, activity_type="demo", date_from="2026-11-01", date_to="2026-11-30")
    assert out["total"] == 1  # Aralık demosu ve başka kuruluşun demosu sayılmaz
    all_nov = agg.count_activities(db, 1, date_from="2026-11-01", date_to="2026-11-30")
    assert {g["value"]: g["count"] for g in all_nov["groups"]} == {"Demo gönderildi": 1, "Mesaj gönderildi": 1}


def test_count_activities_rejects_unknown_type(db):
    with pytest.raises(CrmToolError):
        agg.count_activities(db, 1, activity_type="uzay yolculuğu")


# --- günlük özet: beklemedeki kategoriler ve Türkçe sebepler --------------------------------------------------

def test_daily_brief_skips_untouched_leads_in_paused_categories(db, monkeypatch):
    candidates = [
        {"lead_id": 5, "business_name": "Işıl Güzellik Salonu", "status": "Yeni", "idle_days": 40, "score": 9},
        {"lead_id": 6, "business_name": "Nil Güzellik", "status": "Cevap Yok", "idle_days": 30, "score": 5},
        {"lead_id": 4, "business_name": "Rota Performans Akademi", "status": "Yeni", "idle_days": 20, "score": 5},
    ]
    monkeypatch.setattr(crm_tools, "get_followup_candidates", lambda *a, **k: {"candidates": candidates, "count": 3})
    monkeypatch.setattr(crm_tools, "get_pending_offers", lambda *a, **k: {"offers": [], "count": 0})
    monkeypatch.setattr(crm_tools, "get_diagnoses", lambda *a, **k: {"diagnoses": [], "count": 0})
    monkeypatch.setattr(crm_tools, "get_sales_metrics", lambda *a, **k: {})
    brief = crm_tools.get_daily_sales_brief(db, 1)
    names = [p["business_name"] for p in brief["priorities"]]
    assert names == ["Nil Güzellik", "Rota Performans Akademi"]  # Işıl: beklemede + hiç ulaşılmamış
    assert brief["summary"]["on_hold_in_paused_categories"] == 1
    assert brief["priorities"][0]["reason"] == "30 gündür sessiz"
    assert "reason_code" not in brief["priorities"][0]


def test_closed_leads_are_not_pending_offers():
    assert crm_tools.lead_has_pending_offer_signal(Lead(durum="Teklif Verildi", teklif="", satis_tutari=0))
    assert not crm_tools.lead_has_pending_offer_signal(Lead(durum="Olumsuz", teklif="1.500 TL/ay", satis_tutari=0))
    assert not crm_tools.lead_has_pending_offer_signal(Lead(durum="Müşteri", teklif="1.500 TL/ay", satis_tutari=0))


def test_daily_brief_never_suggests_closed_leads(db, monkeypatch):
    candidates = [
        {"lead_id": 7, "business_name": "Ret Eden Berber", "status": "Olumsuz", "idle_days": 50, "score": 9},
        {"lead_id": 8, "business_name": "Açık Berber", "status": "Cevap Yok", "idle_days": 12, "score": 5},
    ]
    offers = [{"lead_id": 9, "business_name": "Eski Müşteri", "status": "Müşteri", "offer_age_days": 30}]
    monkeypatch.setattr(crm_tools, "get_followup_candidates", lambda *a, **k: {"candidates": candidates, "count": 2})
    monkeypatch.setattr(crm_tools, "get_pending_offers", lambda *a, **k: {"offers": offers, "count": 1})
    monkeypatch.setattr(crm_tools, "get_diagnoses", lambda *a, **k: {"diagnoses": [], "count": 0})
    monkeypatch.setattr(crm_tools, "get_sales_metrics", lambda *a, **k: {})
    names = [p["business_name"] for p in crm_tools.get_daily_sales_brief(db, 1)["priorities"]]
    assert names == ["Açık Berber"]


# --- cevap temizleme -------------------------------------------------------------------------------------

def test_markdown_is_stripped_to_plain_text():
    raw = "## Bugünkü önceliklerin\n\n**Roof Tattoo** — *önemli*\n* bir\n* iki\n---\n`kod` bitti"
    assert clean_reply(raw) == "Bugünkü önceliklerin\n\nRoof Tattoo — önemli\n- bir\n- iki\nkod bitti"


def test_tables_become_simple_lines():
    raw = "| İşletme | Gelir |\n|---|---|\n| Roof | ₺12.000 |"
    assert clean_reply(raw) == "- İşletme · Gelir\n- Roof · ₺12.000"


def test_technical_terms_become_turkish():
    out = clean_reply("Alaz 45 gün idle, diagnosis: yüksek. rejection_reason boş, reason_code: follow_up_idle")
    assert "45 gündür sessiz" in out and "teşhis" in out and "olumsuz sebebi" in out
    assert "idle" not in out and "reason_code" not in out and "_" not in out


def test_english_replies_keep_their_terms_but_lose_markdown():
    assert clean_reply("**Follow-up** list", locale="en") == "Follow-up list"


def test_list_dashes_and_amounts_survive():
    text = "- Roof Tattoo: ₺12.000\n- 3*4 = 12"
    assert clean_reply(text) == text


# --- talimat ve bağlam ----------------------------------------------------------------------------------

def test_prompt_has_no_markdown_template_and_is_short():
    assert "##" not in SYSTEM_TOOLS and "reason_code" not in SYSTEM_TOOLS
    assert len(SYSTEM_TOOLS) < 4000
    assert "count_activities" in SYSTEM_TOOLS and "Müşteri\" bir DURUMDUR" in SYSTEM_TOOLS


def test_system_message_carries_today():
    msgs = build_chat_messages(locale="tr", history=[], user_message="selam")
    assert "Bugün: 20" in msgs[0]["content"]


def test_context_block_is_a_compact_glossary(db):
    text = _build_context_block(db, 1, include_revenue=True)
    assert "Güzellik (beklemede)" in text and "Müşteri" in text and "Eskişehir" in text
    assert "Ankara" not in text  # başka kuruluşun verisi yok
    assert len(text) < 600
