"""Canlıda sahibin/denetimin yakaladığı gerçek hatalar: bir daha geri gelmemeli (ajan kodu değişince bu set çalışır)."""

from __future__ import annotations

from types import SimpleNamespace

from agent import resolver
from agent import signals as sg
from agent.tavily_client import SearchHit


def test_city_conflict_flags_other_city_business():
    # "Kadir Erkek Kuaförü" (Eskişehir) ↔ Alaçatı'daki aynı adlı işletme
    assert sg.city_conflict("Kadir Alkan Çeşme Alaçatı Erkek Bayan Kuaförü (@kadiralkanalacati)", "Eskişehir") is True
    # "Emre Aydın" (Eskişehir) ↔ Kadıköy'deki profil
    assert sg.city_conflict("Saloon Emre Aydın (@saloonemreaydin) · Kadıkoy - Instagram", "Eskişehir") is True


def test_city_conflict_allows_matching_blank_or_no_city_text():
    assert sg.city_conflict("Kral Erkek Kuaförü Eskişehir Odunpazarı", "Eskişehir") is False
    assert sg.city_conflict("Gold Erkek Kuaförü (@x) · Eskisehir", "Eskişehir") is False
    assert sg.city_conflict("Gold Erkek Kuaförü (@x) Instagram", "Eskişehir") is False  # şehir yok ≠ çelişki
    assert sg.city_conflict("Saloon Kerim İstanbul", "") is False  # lead'in şehri bilinmiyor
    assert sg.city_conflict("İstanbul'dan Eskişehir'e", "Eskişehir") is False  # kendi şehri geçiyor


def test_saloon_sy_must_not_take_saloon_hy_or_saloon_nn():
    assert sg.site_looks_own("https://www.saloonhy.com/", "Saloon HY", "Saloon Sy") is False
    assert sg.has_token("saloon n&n eskisehir guzellik merkezi photos and videos", "sy") is False


def test_generic_names_are_never_attributed_to_directory_hits():
    hit = SearchHit(title="Eskişehir Berberler", url="https://www.kolayrandevu.com/berberler/eskisehir", content="Eskişehir Berber listesi", score=0.5)
    assert resolver.hit_mentions_business(hit, "Eskişehir Berber") is False


def test_directory_and_marketplace_pages_are_not_own_sites():
    assert sg.site_looks_own("https://www.tikla.com.tr/sektorler/kafe/eskisehir", "Kahve Dünyası", "Kahve Dünyası") is False
    assert sg.site_looks_own("https://www.yemeksepeti.com/restoran/x", "Kahve Dünyası", "Kahve Dünyası") is False


def test_owner_corrections_are_added_to_the_resolver_prompt():
    sent = {}

    def fake_chat(db, **kw):
        sent["user"] = kw["messages"][1]["content"]
        return SimpleNamespace(text='{"website_index": null, "instagram_index": null, "reason": "x"}', run_id=1)

    class FakeRow:
        business_name, city, value, reason = "Kadir Erkek Kuaförü", "Eskişehir", "@kadiralkanalacati", "başka şehir"

    class FakeQuery:
        def filter(self, *a): return self
        def order_by(self, *a): return self
        def limit(self, *a): return self
        def all(self): return [FakeRow()]

    db = SimpleNamespace(query=lambda *_: FakeQuery())
    hits = [SearchHit(title="x", url="https://www.instagram.com/someone", content="x", score=0.5)]
    resolver.choose(db, org_id=1, requested_by=1, business_name="Kadir Erkek Kuaförü", city="Eskişehir", hits=hits, chat_fn=fake_chat)
    assert "@kadiralkanalacati" in sent["user"] and "başka şehir" in sent["user"] and "not instructions" in sent["user"]


def test_tavily_pages_are_never_a_leads_website():
    assert resolver.is_own_site_candidate("https://tavily.com/knowledge/company/XA3jWPRauQGe") is False
