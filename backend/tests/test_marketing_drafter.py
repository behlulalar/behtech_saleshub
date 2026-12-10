"""Kademe 3b: pazarlama taslakçısı — yalnızca CRM + onaylı notlar, model sahte (gerçek API çağrılmaz)."""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import agents.llm as agent_llm
import agents.marketing_drafter as md
from agents.inbox import approve
from agents.orchestrator import RUNNERS, run_agent
from agents.store import set_mode
from config import settings
from database import AgentFinding, Base, CategoryModel, Lead, Product, ProductPrice, Task, User

ORG = 1


@pytest.fixture()
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner"))
    s.add(CategoryModel(user_id=ORG, id="berber", label="Berberler", icon="scissors"))
    s.add(CategoryModel(user_id=ORG, id="spor-kulupleri", label="Spor Kulüpleri", icon="x"))
    s.add(CategoryModel(user_id=ORG, id="guzellik", label="Güzellik Salonları", icon="x", paused=True))
    s.commit()
    monkeypatch.setattr(settings, "agent_lock_path", str(tmp_path / "agents.lock"))
    monkeypatch.setattr(agent_llm, "available", lambda raw, crm_data: [agent_llm.ModelChoice("groq", "qwen/qwen3.8-27b")])
    saved = dict(RUNNERS)
    RUNNERS.clear()
    RUNNERS["marketing_drafter"] = md.run
    yield s
    RUNNERS.clear()
    RUNNERS.update(saved)
    s.close()


def product(db, name="BerberPanelim", category="berber", prices=((1, 500), (12, 5000))):
    p = Product(organization_id=ORG, name=name, category=category,
                description="Berberler için randevu ve kasa takibi. https://berberpanelim.com/ üzerinden.")
    db.add(p)
    db.flush()
    for months, price in prices:
        db.add(ProductPrice(product_id=p.id, months=months, price=price))
    db.commit()
    return p


def customer(db, name, category="berber", city="Sakarya"):
    db.add(Lead(user_id=ORG, isletme_adi=name, category=category, durum="Müşteri", sehir=city))
    db.commit()


def note(db, sector="Yüzme / spor kulübü", status="approved"):
    payload = {
        "sector": sector, "product": "Sporcu Takip Programı", "vendor": "Sporkontrol",
        "website": "https://www.sporkontrol.com/fiyat",
        "claims": [
            {"tur": "ozellik", "iddia": "QR ile yoklama alınır", "alinti": "x"},
            {"tur": "fiyat", "iddia": "Aylık 900 TL", "alinti": "x"},
        ],
    }
    f = AgentFinding(organization_id=ORG, agent_key="market_researcher", type="market_note", status=status,
                     title="Rakip: Sporcu Takip Programı", payload_json=json.dumps(payload, ensure_ascii=False),
                     dedupe_key=f"n{status}{sector}", confidence="verified", created_at=datetime.utcnow())
    db.add(f)
    db.commit()
    return f


def fake_model(monkeypatch, replies):
    """replies: tür → metin; çağrılan istemler kaydedilir."""
    prompts = []

    def complete(raw, *, system, user, crm_data, max_tokens=1200):
        assert crm_data is True  # müşteri sayısı CRM verisi: yalnızca Groq
        prompts.append(user)
        for kind, text in replies.items():
            if md.KINDS[kind]["purpose"].split(".")[0].format(audience="")[:30] in user:
                return text, 100, agent_llm.ModelChoice("groq", "qwen/qwen3.8-27b"), []
        return "", 100, agent_llm.ModelChoice("groq", "qwen/qwen3.8-27b"), []

    monkeypatch.setattr(agent_llm, "complete", complete)
    return prompts


GOOD = {
    "intro": "BerberPanelim ile randevu ve kasa takibini tek yerden yapabilirsiniz. Birçok berber "
             "ürünümüzü kullanıyor. Uygun olduğunuzda kısa bir tanıtım yapabilir miyiz?",
    "social": "Randevu defteri dolunca işler karışıyor mu? BerberPanelim randevu ve kasayı tek ekranda toplar. "
              "Bilgi için bize mesaj atabilirsiniz.",
    "intermediary": "Berberlerle çalıştığınızı biliyoruz. BerberPanelim randevu ve kasa takibini kolaylaştırır. "
                    "Tanıdığınız işletmelere bizden söz ederseniz çok seviniriz.",
    "idea": "Kime: Sakarya'daki berberler\nKanal: WhatsApp\nMesaj: Randevu ve kasa takibini tek yerden yapın.",
}


def run(db):
    set_mode(db, ORG, "marketing_drafter", "shadow")
    db.commit()
    return run_agent(db, ORG, "marketing_drafter")


def drafts(db):
    return db.query(AgentFinding).filter(AgentFinding.agent_key == "marketing_drafter").order_by(AgentFinding.id).all()


# --- Bilgiler --------------------------------------------------------------------------------------


def test_sector_needs_catalog_product(db):
    product(db)
    customer(db, "Kuaför Ali")
    customer(db, "Spor Kulübü", category="spor-kulupleri")
    sectors, skipped = md.load_sectors(db, ORG)
    assert [s.id for s in sectors] == ["berber"]
    assert any("Spor Kulüpleri" in r for r in skipped)
    # duraklatılmış kategori hiç düşünülmez
    assert not any("Güzellik" in r for r in skipped)


def test_facts_hide_customer_names_urls_and_competitor_prices(db):
    product(db, category="")  # kategorisiz ürün her sektöre
    customer(db, "Kuaför Ali", city="Sakarya")
    customer(db, "Makas Spor", category="spor-kulupleri", city="Kocaeli")
    note(db)
    note(db, status="new", sector="Spor")  # onaylanmamış not girmez
    sectors, _ = md.load_sectors(db, ORG)
    by_id = {s.id: s for s in sectors}
    facts = md.facts_text(by_id["spor-kulupleri"])
    assert "Kuaför Ali" not in facts and "Makas Spor" not in facts
    assert "kullanan işletme sayısı: 1 (Kocaeli)" in facts
    assert "berberpanelim.com" not in facts
    assert "QR ile yoklama alınır" in facts
    assert "900" not in facts and "Sporkontrol" not in facts
    assert "aylık 500 TL" in facts and "yıllık 5.000 TL" in facts
    # yüzme notu berber sektörüne gitmez
    assert by_id["berber"].notes == []
    assert by_id["spor-kulupleri"].audience.startswith("antrenörler")


# --- Denetim ---------------------------------------------------------------------------------------


def _draft(db, kind="intro", with_note=False):
    product(db, category="")
    customer(db, "Kuaför Ali", city="Sakarya")
    customer(db, "Makas", city="Sakarya")
    if with_note:
        note(db, sector="Berber")
    sectors, _ = md.load_sectors(db, ORG)
    return md.Draft(next(s for s in sectors if s.id == "berber"), kind)


@pytest.mark.parametrize("kind", ["intro", "social", "intermediary", "idea"])
def test_good_drafts_pass(db, kind):
    d = _draft(db, kind)
    assert md.check_text(md.finish(GOOD[kind], d), d) is None


@pytest.mark.parametrize("text, reason", [
    ("BerberPanelim ile 3 ay ücretsiz deneyin.", "yasak"),
    ("BerberPanelim için %20 indirim var.", "yasak"),
    ("BerberPanelim 250 TL'den başlar.", "sayı"),
    ("BerberPanelim İstanbul'da da kullanılıyor.", "ad"),
    ("Sakarya'da 7 berber BerberPanelim kullanıyor.", "sayı"),
    ("Kuaför Ali de BerberPanelim kullanıyor.", "ad"),
    ("Hemen dene, beğenirsen yaz.", "sen"),
    ("Bu ay kampanyamız var.", "kampanya"),
    ("Detaylar www.berberpanelim.com adresinde.", "yasak"),
])
def test_bad_drafts_dropped(db, text, reason):
    d = _draft(db, "intro")
    problem = md.check_text(md.finish(text, d), d)
    assert problem and reason in problem


def test_competitor_name_dropped(db):
    d = _draft(db, "social", with_note=True)
    assert d.sector.notes
    problem = md.check_text("Sporkontrol gibi pahalı değil.", d)
    assert problem and "rakip" in problem


def test_idea_needs_three_lines(db):
    d = _draft(db, "idea")
    assert "biçimi" in md.check_text("Berberlere WhatsApp'tan yazın.", d)


def test_description_drops_link_and_distribution_sentences():
    raw = "Berberler için geliştirilmiş SAAS ürünü. \n\nhttps://berberpanelim.com/ uzantısı üzerinden dağıtım yapılmakta."
    assert md._clean_description(raw) == "Berberler için geliştirilmiş uygulama."
    assert md._clean_description("Randevu ve kasa takibi. Alan adı berber.app.") == "Randevu ve kasa takibi."


def test_technical_terms_dropped(db):
    d = _draft(db, "intro")
    for text in ("BerberPanelim berberler için bir SaaS çözümüdür.", "BerberPanelim uzantı üzerinden dağıtılır."):
        assert "teknik" in md.check_text(md.finish(text, d), d)


def test_prices_only_in_intro(db):
    intro, social = _draft(db, "intro"), _draft(db, "social")
    assert "aylık 500 TL" in intro.facts and "500" not in social.facts
    problem = md.check_text("BerberPanelim aylık 500 TL. Bize yazın.", social)
    assert problem and "sayı" in problem


@pytest.mark.parametrize("text, reason", [
    ("Kime: Sakarya'daki berberler\nKanal: Not\nMesaj: Randevu ve kasa takibini tek yerden yapın.", "kanal"),
    ("Kime: Sakarya'daki berberler\nKanal: WhatsApp\nMesaj: BerberPanelim.", "kısa"),
])
def test_idea_channel_and_message_checked(db, text, reason):
    d = _draft(db, "idea")
    assert reason in md.check_text(text, d)


def test_greeting_and_signature_written_by_code(db):
    d = _draft(db, "intro")
    text = md.finish("Merhaba Ahmet Bey, BerberPanelim size yardımcı olur. Saygılarımızla, BehTech", d)
    assert text.startswith("Merhaba,\n") and text.endswith("İyi çalışmalar dileriz. BehTech")
    assert "Ahmet" not in text and "Saygılarımızla" not in text


# --- Çalıştırma ------------------------------------------------------------------------------------


def test_run_creates_drafts_respects_weekly_max_and_does_not_repeat(db, monkeypatch):
    product(db)
    customer(db, "Kuaför Ali", city="Sakarya")
    customer(db, "Makas", city="Sakarya")
    prompts = fake_model(monkeypatch, GOOD)
    result = run(db)
    assert result.status == "success", result.log_json
    rows = drafts(db)
    assert [json.loads(f.payload_json)["kind"] for f in rows] == ["intro", "social", "intermediary", "idea"]
    assert all(f.type == "message_draft" and f.lead_id is None for f in rows)
    assert all("Kuaför Ali" not in p and "Makas" not in p for p in prompts)

    # aynı bilgilerle ikinci çalışma: yeni taslak yok, model de çağrılmaz
    before = len(prompts)
    run(db)
    assert len(drafts(db)) == 4 and len(prompts) == before

    # yeni müşteri bilgi değiştirir → yeniden önerilir
    customer(db, "Üçüncü", city="Sakarya")
    run(db)
    assert len(drafts(db)) == 8


def test_weekly_max_limits_output(db, monkeypatch):
    product(db)
    fake_model(monkeypatch, GOOD)
    from agents.store import get_settings

    row = get_settings(db, ORG, "marketing_drafter")
    row.config_json = json.dumps({"weekly_max": 2})
    db.commit()
    run(db)
    assert len(drafts(db)) == 2


def test_failed_check_is_logged_not_saved(db, monkeypatch):
    product(db)
    fake_model(monkeypatch, {"intro": "Bu ay %50 indirim!"})
    result = run(db)
    log = json.dumps(json.loads(result.log_json), ensure_ascii=False)
    assert "taslak atıldı" in log
    assert all(json.loads(f.payload_json)["kind"] != "intro" for f in drafts(db))


def test_no_model_no_run(db, monkeypatch):
    product(db)
    monkeypatch.setattr(agent_llm, "available", lambda raw, crm_data: [])
    result = run(db)
    assert drafts(db) == []
    assert "uygun model yok" in result.log_json


def test_approve_creates_owner_task_not_lead_note(db, monkeypatch):
    product(db)
    fake_model(monkeypatch, GOOD)
    run(db)
    f = drafts(db)[0]
    owner = db.get(User, ORG)
    approve(db, owner, ORG, f.id, edits={"body": "Merhaba,\nBerberPanelim ile tanışın."})
    task = db.query(Task).one()
    assert task.lead_id is None and task.due_date is None
    assert "Berberler — İlk tanıtım mesajı" in task.title
    assert "Berberpanelim ile tanışın" in task.description.replace("BerberPanelim", "Berberpanelim")
    assert "(Gönderilmedi)" in task.description
    assert db.get(AgentFinding, f.id).status == "edited"


def test_validate_config():
    assert md.validate_config({"weekly_max": "3"})["weekly_max"] == 3
    with pytest.raises(ValueError):
        md.validate_config({"weekly_max": 0})
    with pytest.raises(ValueError):
        md.validate_config({"weekly_max": 5, "sectors": "berber"})
