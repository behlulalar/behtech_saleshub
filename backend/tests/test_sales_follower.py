"""Kademe 2: satış takipçisi — yalnızca CRM, model sahte (gerçek API çağrılmaz)."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import agents.llm as agent_llm
import agents.sales_follower as sf
from agents.inbox import approve
from agents.orchestrator import RUNNERS, run_agent
from agents.store import set_mode
from config import settings
from database import AgentFinding, Base, CategoryModel, Lead, LeadActivity, Product, Task, User

ORG = 1
TODAY = date(2026, 12, 8)


def ago(days: int) -> str:
    return (TODAY - timedelta(days=days)).isoformat()


@pytest.fixture()
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(User(id=ORG, username="owner", email="o@x.test", password_hash="x", role="owner"))
    s.add(CategoryModel(user_id=ORG, id="berber", label="Berberler", icon="scissors"))
    s.add(CategoryModel(user_id=ORG, id="dovme", label="Dövme", icon="pen", paused=True))
    s.commit()
    monkeypatch.setattr(settings, "agent_lock_path", str(tmp_path / "agents.lock"))
    monkeypatch.setattr(sf, "local_today", lambda: TODAY)
    saved = dict(RUNNERS)
    RUNNERS.clear()
    RUNNERS["sales_follower"] = sf.run
    yield s
    RUNNERS.clear()
    RUNNERS.update(saved)
    s.close()


def lead(db, name, durum, *, category="berber", created_days=60, activity_days=None, activity="mesaj_gonderildi",
         **kw) -> Lead:
    row = Lead(user_id=ORG, isletme_adi=name, category=category, durum=durum,
               created_at=datetime.combine(TODAY - timedelta(days=created_days), datetime.min.time()), **kw)
    db.add(row)
    db.flush()
    if activity_days is not None:
        db.add(LeadActivity(user_id=ORG, lead_id=row.id, activity_type=activity, title="x",
                            activity_date=datetime.combine(TODAY - timedelta(days=activity_days), datetime.min.time())))
    db.commit()
    return row


def names(cands):
    return [c.lead.isletme_adi for c in cands]


# --- Seçim kuralları --------------------------------------------------------------------------------


def test_rules_and_order(db):
    lead(db, "Sessiz", "Cevap Yok", activity_days=20, oncelik="yuksek")
    lead(db, "Teklif", "Teklif Verildi", activity_days=6, activity="teklif_verildi", oncelik="dusuk")
    lead(db, "Demo", "Demo Gönderildi", activity_days=4, activity="demo_gonderildi")
    lead(db, "Takip", "Takip Bekliyor", activity_days=10, takip_1=ago(1))
    cands = sf.select_candidates(db, ORG, TODAY)
    assert names(cands) == ["Teklif", "Demo", "Takip", "Sessiz"]
    rules = {c.lead.isletme_adi: (c.rule, c.reason) for c in cands}
    assert rules["Teklif"] == ("offer", "Teklif verildi, 6 gündür temas yok")
    assert rules["Takip"][0] == "scheduled" and "1 gün önce" in rules["Takip"][1]
    assert rules["Sessiz"][0] == "quiet"


def test_thresholds_and_exclusions(db):
    lead(db, "Taze teklif", "Teklif Verildi", activity_days=4)
    lead(db, "Taze sessiz", "İletişime Geçildi", activity_days=13)
    lead(db, "Yeni kayıt", "Yeni", created_days=90)
    lead(db, "Olumsuz", "Olumsuz", activity_days=90)
    lead(db, "Müşteri", "Müşteri", activity_days=90)
    lead(db, "Duraklatılmış", "Teklif Verildi", category="dovme", activity_days=30)
    lead(db, "Görüşme ileride", "Görüşme Planlandı", activity_days=10, gorusme_tarihi=(TODAY + timedelta(days=2)).isoformat())
    lead(db, "Takip ileride", "Takip Bekliyor", activity_days=10, takip_1=(TODAY + timedelta(days=3)).isoformat())
    assert sf.select_candidates(db, ORG, TODAY) == []


def test_meeting_passed(db):
    lead(db, "Görüşme", "Görüşme Planlandı", activity_days=12, activity="gorusme_planlandi", gorusme_tarihi=ago(5))
    [c] = sf.select_candidates(db, ORG, TODAY)
    assert c.rule == "meeting" and c.idle_days == 5  # görüşme tarihi son temas sayılır


def test_last_contact_ignores_status_changes_and_agent_drafts(db):
    row = lead(db, "Teklif", "Teklif Verildi", activity_days=30, activity="teklif_verildi")
    db.add(LeadActivity(user_id=ORG, lead_id=row.id, activity_type="durum_degisti", title="x",
                        activity_date=datetime.combine(TODAY, datetime.min.time())))
    db.add(LeadActivity(user_id=ORG, lead_id=row.id, activity_type="diger", title=sf.DRAFT_TITLE,
                        activity_date=datetime.combine(TODAY, datetime.min.time())))
    db.commit()
    [c] = sf.select_candidates(db, ORG, TODAY)
    assert c.idle_days == 30 and c.last_contact_label == "teklif verildi"


def test_open_and_overdue_tasks(db):
    planned = lead(db, "Planlı", "Teklif Verildi", activity_days=20)
    late = lead(db, "Gecikmiş", "İletişime Geçildi", activity_days=2)
    db.add(Task(organization_id=ORG, created_by_user_id=ORG, assignee_user_id=ORG, lead_id=planned.id,
                title="Ara", due_date=TODAY + timedelta(days=1)))
    db.add(Task(organization_id=ORG, created_by_user_id=ORG, assignee_user_id=ORG, lead_id=late.id,
                title="Fiyatı sor", due_date=TODAY - timedelta(days=3)))
    db.commit()
    [c] = sf.select_candidates(db, ORG, TODAY)
    assert c.lead.isletme_adi == "Gecikmiş" and c.rule == "overdue_task"
    assert c.reason == "\"Fiyatı sor\" görevi 3 gün gecikti"


def test_limit_and_channel(db):
    for i in range(5):
        lead(db, f"Teklif {i}", "Teklif Verildi", activity_days=10 + i, instagram="@x" if i == 0 else "")
    cands = sf.select_candidates(db, ORG, TODAY, limit=3)
    assert names(cands) == ["Teklif 4", "Teklif 3", "Teklif 2"]  # en uzun sessiz önce
    assert {c.channel for c in cands} == {"Yüz yüze / telefon"}
    assert sf.pick_channel(Lead(whatsapp="0532", instagram="@x")) == "WhatsApp"


# --- Taslak denetimi --------------------------------------------------------------------------------


def _cand(db, **kw):
    lead(db, "Kılıç Berber", "Teklif Verildi", activity_days=10, yetkili="Ahmet", sehir="Sakarya", **kw)
    [c] = sf.select_candidates(db, ORG, TODAY)
    return c


def test_templates_pass_their_own_check(db):
    c = _cand(db)
    for rule in sf.TEMPLATES:
        c.rule = rule
        assert sf.check_draft(sf.template_draft(c), c) is None, rule


def test_apostrophe_names_pass(db):
    lead(db, "Ali’s Men’s Club", "Cevap Yok", activity_days=30)
    [c] = sf.select_candidates(db, ORG, TODAY)
    assert sf.check_draft(sf.template_draft(c), c) is None
    assert sf.check_draft("Merhaba, Men’s Club'a uğramak isteriz. İyi çalışmalar dileriz. BehTech", c) is None


@pytest.mark.parametrize("text,problem", [
    ("Merhaba Ahmet, teklifimiz 15.000 TL idi. İyi çalışmalar dileriz. BehTech", "sayı"),
    ("Merhaba Ahmet, Mehmet ile konuşmuştuk. İyi çalışmalar dileriz. BehTech", "ad: Mehmet"),
    ("Merhaba Ahmet, teklife bakabilirsin. İyi çalışmalar dileriz. BehTech", "sen"),
    ("Merhaba Ahmet, bu ay indirim var. İyi çalışmalar dileriz. BehTech", "yasak"),
    ("Merhaba, **teklif** hatırlatma. BehTech", "yasak"),
    ("Selam Ahmet, nasılsınız? BehTech", "selamlama"),
    ("Merhaba Ahmet, kısa bir tanıtım yapmak isterim. İyi çalışmalar dileriz. BehTech", "ben"),
    ("Merhaba Ahmet, dijital tanıtım çözümlerimizi anlatmak isteriz. İyi çalışmalar dileriz. BehTech", "ürün iddiası"),
    ("Merhaba Ahmet, yeni uygulamamızı tanıtmak isteriz. İyi çalışmalar dileriz. BehTech", "ürün iddiası"),
    ("Merhaba Ahmet, gönderdiğimiz demoyu sormak istedik. İyi çalışmalar dileriz. BehTech", "olay: demo"),
    ("Merhaba Ahmet, Kılıç Berber olarak hizmet sunuyoruz. İyi çalışmalar dileriz. BehTech", "ağzından"),
])
def test_check_draft_rejects(db, text, problem):
    assert problem in (sf.check_draft(text, _cand(db)) or "")


def test_catalog_price_allowed_only_from_catalog(db):
    p = Product(organization_id=ORG, name="Randevu Pro", currency="TRY")
    db.add(p)
    db.commit()
    c = _cand(db, teklif_urun_id=p.id, teklif_sure_ay=12, teklif_fiyat=15000, teklif="18.000 TL serbest")
    assert c.offer == {"urun": "Randevu Pro", "sure": "yıllık", "fiyat": "15.000 TL"}
    ok = "Merhaba Ahmet, Randevu Pro için yıllık 15.000 TL teklifimizi hatırlatmak istedik. İyi çalışmalar dileriz. BehTech"
    assert sf.check_draft(ok, c) is None
    bad = ok.replace("15.000", "18.000")
    assert "sayı" in sf.check_draft(bad, c)
    assert "Teklif: 18.000 TL serbest" in c.evidence  # kartta kanıt olarak görünür


# --- Çalıştırma ------------------------------------------------------------------------------------


def _fake_model(monkeypatch, replies, calls, groq=True):
    monkeypatch.setattr(settings, "groq_api_key", "test" if groq else "")
    monkeypatch.setattr(settings, "nvidia_api_key", "test")
    monkeypatch.setattr(settings, "agent_draft_models", "nvidia:x,groq:qwen/qwen3.8-27b,groq:openai/gpt-oss-120b")

    def fake(choice, *, system, user, max_tokens):
        calls.append((choice.model, user))
        reply = replies[min(len(calls), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply, 120
    monkeypatch.setattr(agent_llm, "call", fake)


def test_run_with_model_and_fallback(db, monkeypatch):
    set_mode(db, ORG, "sales_follower", "shadow")
    lead(db, "Kılıç Berber", "Teklif Verildi", activity_days=10, yetkili="Ahmet", whatsapp="0532 111 22 33")
    lead(db, "Alaz Berber", "Demo Gönderildi", activity_days=5)
    calls: list[str] = []
    good = "Merhaba Ahmet, Kılıç Berber için ilettiğimiz teklifi hatırlatmak istedik. İyi çalışmalar dileriz. BehTech"
    _fake_model(monkeypatch, [good, "Merhaba, 3 gün içinde dönerseniz %20 indirim! BehTech"], calls)

    run = run_agent(db, ORG, "sales_follower")
    assert run.status == "success" and run.findings_created == 2
    assert json.loads(run.spent_json) == {"model_calls": 2, "tokens": 240}
    assert "Kılıç Berber" in calls[0][1] and "Fiyat" not in calls[0][1]
    assert {m for m, _ in calls} == {"qwen/qwen3.8-27b"}  # CRM verisi NVIDIA'ya gitmez
    f1, f2 = db.query(AgentFinding).order_by(AgentFinding.id).all()
    p1, p2 = json.loads(f1.payload_json), json.loads(f2.payload_json)
    assert p1["body"] == good.replace("Ahmet, ", "Ahmet,\n")  # selamlamayı kod yazar
    assert (p1["draft_source"], p1["channel"], p1["priority"]) == ("model", "WhatsApp", "yuksek")
    assert p1["draft_model"] == "Groq · Qwen3.8 27B" and p2["draft_model"] == ""
    assert p2["draft_source"] == "template" and "demoyu" in p2["body"]
    assert f1.confidence == "verified" and f1.title == "Kılıç Berber — teklif takibi"
    assert "model taslağı atıldı" in run.log_json

    # Aynı gün yeniden: 7 gün kuralı
    assert run_agent(db, ORG, "sales_follower", force=True).findings_created == 0


def test_run_without_groq_uses_templates_even_if_nvidia_exists(db, monkeypatch):
    set_mode(db, ORG, "sales_follower", "shadow")
    calls: list = []
    _fake_model(monkeypatch, ["Merhaba, x. BehTech"], calls, groq=False)
    lead(db, "Kılıç Berber", "Teklif Verildi", activity_days=10)
    run = run_agent(db, ORG, "sales_follower")
    assert run.findings_created == 1 and calls == [] and "{}" == run.spent_json.replace(" ", "")
    assert "Groq anahtarı tanımlı değil" in run.log_json


def test_fallback_to_second_groq_model_then_template(db, monkeypatch):
    set_mode(db, ORG, "sales_follower", "shadow")
    calls: list = []
    ok = "Merhaba, A için ilettiğimiz teklifi hatırlatmak istedik. İyi çalışmalar dileriz. BehTech"
    _fake_model(monkeypatch, [RuntimeError("preview kaldırıldı"), ok, RuntimeError("x"), RuntimeError("y")], calls)
    lead(db, "A", "Teklif Verildi", activity_days=11)
    lead(db, "B", "Teklif Verildi", activity_days=10)
    run = run_agent(db, ORG, "sales_follower")
    assert run.findings_created == 2
    assert [m for m, _ in calls] == ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"]
    a, b = (json.loads(f.payload_json) for f in db.query(AgentFinding).order_by(AgentFinding.id))
    assert a["draft_model"] == "Groq · gpt-oss-120b" and b["draft_source"] == "template"
    assert "Qwen3.8 27B hata verdi" in run.log_json and "Modeller cevap vermedi" in run.log_json


def test_think_tags_are_stripped():
    assert agent_llm._THINK.sub("", "<think>uzun düşünce</think>Merhaba,").strip() == "Merhaba,"


def test_approve_creates_task_and_unsent_draft(db, monkeypatch):
    set_mode(db, ORG, "sales_follower", "shadow")
    monkeypatch.setattr(settings, "groq_api_key", "")
    row = lead(db, "Kılıç Berber", "Teklif Verildi", activity_days=10, whatsapp="0532")
    run_agent(db, ORG, "sales_follower")
    f = db.query(AgentFinding).one()
    owner = db.get(User, ORG)
    approve(db, owner, ORG, f.id, edits={"body": "Merhaba, düzeltilmiş taslak. BehTech"})
    task = db.query(Task).one()
    note = db.query(LeadActivity).filter(LeadActivity.title == sf.DRAFT_TITLE).one()
    assert task.lead_id == row.id and task.source == "agent" and task.priority == "yuksek"
    assert note.message_body == "Merhaba, düzeltilmiş taslak. BehTech" and note.channel == "WhatsApp"
    assert f.status == "edited" and f.effect_ref.startswith("task:") and ",activity:" in f.effect_ref
    assert db.get(Lead, row.id).durum == "Teklif Verildi"  # durum değişmez


def test_validate_config():
    assert sf.validate_config({"daily_max": 50}) == {"daily_max": 20}
    assert sf.validate_config({}) == {"daily_max": 10}
    with pytest.raises(ValueError):
        sf.validate_config([])


def test_offer_word_only_when_there_is_an_offer(db):
    lead(db, "Sessiz Berber", "Cevap Yok", activity_days=30, yetkili="Berkan")
    [c] = sf.select_candidates(db, ORG, TODAY)
    text = "Merhaba Berkan,\ndaha önce paylaştığımız teklifin akıbetini sormak istedik. İyi çalışmalar dileriz. BehTech"
    assert "olay: teklif" in sf.check_draft(text, c)


def test_business_name_with_product_word_is_not_a_claim(db):
    lead(db, "Randevu Berber", "Cevap Yok", activity_days=30)
    [c] = sf.select_candidates(db, ORG, TODAY)
    assert sf.check_draft(sf.template_draft(c), c) is None


@pytest.mark.parametrize("raw,yetkili,expected", [
    ("Merhaba Togi Erkek Kuaförü,\n\nUzun süredir görüşemedik.", "", "Merhaba,\nUzun süredir görüşemedik."),
    ("Merhaba Enes Bey, kısa bir hatırlatma.", "Enes Türk", "Merhaba Enes Türk,\nkısa bir hatırlatma."),
    ("Uzun süredir görüşemedik.", "Mesut", "Merhaba Mesut,\nUzun süredir görüşemedik."),
    ("Sayın Yetkili. Kısa not.", "", "Merhaba,\nKısa not."),
])
def test_greeting_is_written_by_code(raw, yetkili, expected):
    assert sf.with_greeting(raw, Lead(isletme_adi="X", yetkili=yetkili)) == expected


def test_model_greeting_replaced_in_run(db, monkeypatch):
    set_mode(db, ORG, "sales_follower", "shadow")
    calls: list = []
    _fake_model(monkeypatch, ["Merhaba Kılıç Berber,\nkısa bir tanıtım yapmak isteriz. İyi çalışmalar dileriz. BehTech"], calls)
    lead(db, "Kılıç Berber", "Cevap Yok", activity_days=30)
    run_agent(db, ORG, "sales_follower")
    body = json.loads(db.query(AgentFinding).one().payload_json)["body"]
    assert body.startswith("Merhaba,\nkısa bir tanıtım")


def test_event_allowed_when_crm_has_it(db):
    lead(db, "Sessiz Berber", "Cevap Yok", activity_days=None, created_days=90, teklif_tarihi=ago(30))
    [c] = sf.select_candidates(db, ORG, TODAY)
    assert c.last_contact_label == "teklif tarihi"
    text = "Merhaba,\nilettiğimiz teklifin ardından haber alamadık. İyi çalışmalar dileriz. BehTech"
    assert sf.check_draft(text, c) is None


def test_gender_guess_rejected(db):
    c = _cand(db)
    text = "Merhaba Ahmet,\nAhmet Bey, kısa bir tanıtım yapmak isteriz. İyi çalışmalar dileriz. BehTech"
    assert "cinsiyet" in sf.check_draft(text, c)


# --- Demodan sonra susanlar --------------------------------------------------------------------------


def _reminded(db, row, days_ago):
    db.add(AgentFinding(organization_id=ORG, agent_key="sales_follower", type="followup_task", status="approved", title="t",
                        payload_json=json.dumps({"rule": "demo"}), dedupe_key=f"d{row.id}", lead_id=row.id,
                        decided_at=datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time()),
                        created_at=datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time())))
    db.commit()


def test_silent_after_demo_reminder_suggests_closing_and_approval_closes(db):
    row = lead(db, "Suskun", "Demo Gönderildi", activity_days=8, activity="demo_gonderildi")
    fresh = lead(db, "Yeni hatırlatılan", "Demo Gönderildi", activity_days=8, activity="demo_gonderildi")
    _reminded(db, row, 4)
    _reminded(db, fresh, 3)
    cands = sf.select_candidates(db, ORG, TODAY, now=datetime.combine(TODAY, datetime.min.time()))
    assert [(c.lead.isletme_adi, c.rule) for c in cands] == [("Suskun", "close_demo")]

    set_mode(db, ORG, "sales_follower", "shadow")
    run_agent(db, ORG, "sales_follower")
    f = db.query(AgentFinding).filter_by(type="close_lead").one()
    assert f.lead_id == row.id
    approve(db, db.get(User, ORG), ORG, f.id)
    assert (row.durum, row.olumsuz_sebep) == ("Olumsuz", "demo_sessiz")


def test_no_closing_when_customer_answered_or_reminder_task_is_open(db):
    answered = lead(db, "Cevaplayan", "Demo Gönderildi", activity_days=1, activity="cevap_geldi")
    undone = lead(db, "Hatırlatılmayan", "Demo Gönderildi", activity_days=9, activity="demo_gonderildi")
    _reminded(db, answered, 6)
    _reminded(db, undone, 6)
    db.add(Task(organization_id=ORG, created_by_user_id=ORG, assignee_user_id=ORG, lead_id=undone.id, title="hatırlat",
                due_date=TODAY - timedelta(days=6)))
    db.commit()
    assert all(c.rule != "close_demo" for c in sf.select_candidates(db, ORG, TODAY))
