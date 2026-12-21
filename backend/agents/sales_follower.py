"""Satış takipçisi (ajan tasarımı §11.2).

Yalnızca CRM okur. Takip zamanı gelmiş lead'leri kodla seçer, gerekçeyi kodla yazar, mesaj taslağını modele
yazdırır ve taslağı kodla denetler; denetimden geçmeyen ya da model yoksa sabit şablon kullanılır.
Lead başına tek kart (`followup_task`): onaylanınca görev açılır ve taslak "gönderilmedi" notuyla geçmişe yazılır.
Demo hatırlatmasından sonra da susan müşteri için `close_lead` önerir; onaylanınca lead "Olumsuz" olur.
Hiçbir şey göndermez, onaysız lead durumunu değiştirmez.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from agents import llm as agent_llm
from agents.orchestrator import AgentContext, BudgetExhausted, register
from agents.store import EvidenceIn, load_json
from app_timezone import local_today
from category_pause import paused_category_ids
from config import settings
from database import AgentFinding, CategoryModel, Lead, LeadActivity, Product, Task

AGENT_KEY = "sales_follower"
DEFAULT_DAILY_MAX = 10
MAX_DAILY_MAX = 20
REPEAT_DAYS = 7
DRAFT_TITLE = "Mesaj taslağı (gönderilmedi)"  # inbox._apply_message_draft ile aynı başlık
CLOSE_AFTER_DAYS = 4  # demo hatırlatmasından sonra bu kadar gün ses yoksa kapatma önerilir
NON_CONTACT_TYPES = ("kayit_olusturuldu", "durum_degisti", "otomatik_yanit")
CUSTOMER_TYPES = ("cevap_geldi", "telefon_gorusmesi", "gorusme_yapildi")  # müşterinin karşılık verdiği temaslar
MAX_DRAFT_CHARS = 600

S_OFFER = "Teklif Verildi"
S_DEMO = "Demo Gönderildi"
S_MEETING = "Görüşme Planlandı"
S_WAITING = "Takip Bekliyor"
S_CONTACTED = "İletişime Geçildi"
S_NO_REPLY = "Cevap Yok"
EXCLUDED_STATUSES = ("Yeni", "Olumsuz", "Müşteri")

# kural → (sıra, görev önceliği, görev başlığı eki)
RULES: dict[str, tuple[int, str, str]] = {
    "offer": (1, "yuksek", "teklif takibi"),
    "demo": (2, "yuksek", "demo sonrası takip"),
    "meeting": (2, "yuksek", "görüşme sonrası takip"),
    "scheduled": (3, "orta", "planlı takip"),
    "overdue_task": (4, "orta", "gecikmiş görev takibi"),
    "quiet": (5, "dusuk", "uzun sessizlik takibi"),
    "close_demo": (6, "dusuk", "demodan sonra dönmedi, kapatılsın mı?"),
}
PRIORITY_RANK = {"yuksek": 0, "orta": 1, "dusuk": 2}

ACTIVITY_LABELS = {
    "mesaj_gonderildi": "mesaj gönderildi",
    "demo_gonderildi": "demo gönderildi",
    "takip_yapildi": "takip yapıldı",
    "satis_kaydedildi": "satış kaydedildi",
    "teklif_verildi": "teklif verildi",
    "gorusme_yapildi": "görüşme yapıldı",
    "telefon_gorusmesi": "telefon görüşmesi",
    "arama_cevapsiz": "arandı, ulaşılamadı",
    "ziyaret": "ziyaret",
    "gorusme_planlandi": "görüşme planlandı",
    "cevap_geldi": "müşteri yazdı",
    "diger": "not",
}
DATE_FIELD_LABELS = {
    "ilk_mesaj_tarihi": "ilk mesaj",
    "demo_tarihi": "demo tarihi",
    "gorusme_tarihi": "görüşme tarihi",
    "teklif_tarihi": "teklif tarihi",
    "takip_1": "takip tarihi",
    "takip_2": "takip tarihi",
}
MONTH_LABELS = {1: "aylık", 3: "3 aylık", 6: "6 aylık", 12: "yıllık"}


def parse_day(value: Any) -> Optional[date]:
    if not value or not str(value).strip():
        return None
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def clamp_daily_max(raw: Any) -> int:
    try:
        n = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_DAILY_MAX
    return max(1, min(MAX_DAILY_MAX, n))


def validate_config(config: dict) -> dict:
    if not isinstance(config, dict):
        raise ValueError("Ayar bir sözlük olmalı")
    return {"daily_max": clamp_daily_max(config.get("daily_max", DEFAULT_DAILY_MAX))}


# --- Seçim -----------------------------------------------------------------------------------------


@dataclass
class Candidate:
    lead: Lead
    rule: str
    last_contact: date
    last_contact_label: str
    idle_days: int
    reason: str
    evidence: list[str] = field(default_factory=list)
    channel: str = ""
    offer: Optional[dict] = None  # katalogdan teklif: ürün, süre, fiyat
    sector: str = ""

    @property
    def rank(self) -> tuple:
        return (RULES[self.rule][0], PRIORITY_RANK.get(self.lead.oncelik or "orta", 1), -self.idle_days, self.lead.id)

    @property
    def dedupe_key(self) -> str:
        return f"lead:{self.lead.id}:{self.rule}:{self.last_contact.isoformat()}"


def _last_activities(db: Session, org_id: int) -> dict[int, tuple[date, str]]:
    rows = (
        db.query(LeadActivity.lead_id, LeadActivity.activity_type,
                 func.coalesce(LeadActivity.activity_date, LeadActivity.created_at))
        .join(Lead, Lead.id == LeadActivity.lead_id)
        .filter(Lead.user_id == org_id, LeadActivity.activity_type.notin_(NON_CONTACT_TYPES),
                LeadActivity.title != DRAFT_TITLE)
        .all()
    )
    out: dict[int, tuple[date, str]] = {}
    for lead_id, kind, when in rows:
        if when is None:
            continue
        day = when.date() if isinstance(when, datetime) else when
        if lead_id not in out or day > out[lead_id][0]:
            out[lead_id] = (day, ACTIVITY_LABELS.get(kind, kind.replace("_", " ")))
    return out


def last_contact(lead: Lead, activity: Optional[tuple[date, str]], today: date) -> tuple[date, str]:
    """Son temas günü ve ne olduğu. updated_at kullanılmaz (toplu güncellemeler yanıltır)."""
    best: Optional[tuple[date, str]] = activity
    for attr, label in DATE_FIELD_LABELS.items():
        d = parse_day(getattr(lead, attr, ""))
        if d and d <= today and (best is None or d > best[0]):
            best = (d, label)
    if best is None:
        created = lead.created_at.date() if lead.created_at else today
        best = (created, "kayıt")
    return best


def pick_channel(lead: Lead) -> str:
    if (lead.whatsapp or "").strip():
        return "WhatsApp"
    if (lead.instagram or "").strip():
        return "Instagram"
    if (lead.eposta or "").strip():
        return "E-posta"
    return "Yüz yüze / telefon"


def _catalog_offer(db: Session, lead: Lead) -> Optional[dict]:
    if not lead.teklif_urun_id:
        return None
    product = db.get(Product, lead.teklif_urun_id)
    if product is None:
        return None
    offer = {"urun": product.name}
    if lead.teklif_sure_ay:
        offer["sure"] = MONTH_LABELS.get(int(lead.teklif_sure_ay), f"{lead.teklif_sure_ay} aylık")
    if lead.teklif_fiyat is not None:
        amount = f"{int(round(float(lead.teklif_fiyat))):,}".replace(",", ".")
        offer["fiyat"] = f"{amount} {product.currency or 'TRY'}".replace("TRY", "TL")
    return offer


def _demo_reminders(db: Session, org_id: int) -> dict[int, date]:
    """lead → onaylanmış son demo hatırlatmasının günü."""
    out: dict[int, date] = {}
    rows = db.query(AgentFinding).filter(
        AgentFinding.organization_id == org_id, AgentFinding.agent_key == AGENT_KEY,
        AgentFinding.type == "followup_task", AgentFinding.status.in_(("approved", "edited")),
        AgentFinding.lead_id.isnot(None), AgentFinding.decided_at.isnot(None),
    )
    for f in rows:
        if load_json(f.payload_json, {}).get("rule") == "demo":
            out[f.lead_id] = max(out.get(f.lead_id, date.min), f.decided_at.date())
    return out


def _last_customer_contacts(db: Session, org_id: int) -> dict[int, date]:
    rows = (
        db.query(LeadActivity.lead_id, func.max(func.coalesce(LeadActivity.activity_date, LeadActivity.created_at)))
        .join(Lead, Lead.id == LeadActivity.lead_id)
        .filter(Lead.user_id == org_id, LeadActivity.activity_type.in_(CUSTOMER_TYPES))
        .group_by(LeadActivity.lead_id)
        .all()
    )
    return {lead_id: when.date() for lead_id, when in rows if when is not None}


def _rule_for(lead: Lead, last: date, idle: int, today: date, overdue: Optional[Task],
              reminded: Optional[date] = None) -> Optional[tuple[str, str]]:
    """`reminded`: demo hatırlatması onaylandı ve müşteri o günden beri karşılık vermedi."""
    durum = lead.durum or ""
    if durum == S_DEMO and reminded is not None and overdue is None:
        quiet = (today - max(last, reminded)).days
        if quiet >= CLOSE_AFTER_DAYS:
            return "close_demo", f"Demo gönderildi, hatırlatma yapıldı, {quiet} gündür cevap yok"
        return None
    if durum == S_OFFER and idle >= 5:
        return "offer", f"Teklif verildi, {idle} gündür temas yok"
    if durum == S_DEMO and reminded is None and idle >= 3:
        return "demo", f"Demo gönderildi, {idle} gündür temas yok"
    if durum == S_MEETING:
        meeting = parse_day(lead.gorusme_tarihi)
        if meeting and meeting <= today and idle >= 3:
            return "meeting", f"Görüşme tarihi ({meeting.isoformat()}) geçti, {idle} gündür temas yok"
    if durum == S_WAITING:
        due = [d for d in (parse_day(lead.takip_1), parse_day(lead.takip_2)) if d and d <= today]
        if due and last <= max(due):
            when = max(due)
            return "scheduled", ("Takip tarihi bugün" if when == today
                                 else f"Takip tarihi {(today - when).days} gün önce geçti ({when.isoformat()})")
    if overdue is not None:
        late = (today - overdue.due_date).days
        return "overdue_task", f"\"{overdue.title}\" görevi {late} gün gecikti"
    if durum in (S_CONTACTED, S_NO_REPLY) and idle >= 14:
        return "quiet", f"{durum}, {idle} gündür temas yok"
    return None


def select_candidates(db: Session, org_id: int, today: Optional[date] = None,
                      limit: int = DEFAULT_DAILY_MAX, now: Optional[datetime] = None) -> list[Candidate]:
    today = today or local_today()
    now = now or datetime.utcnow()
    paused = paused_category_ids(db, org_id)
    leads = (
        db.query(Lead)
        # Çalışana verilen müşteriyi çalışan takip eder; sahibine ayrıca öneri düşmez.
        .filter(Lead.user_id == org_id, Lead.assigned_user_id.is_(None), Lead.durum.notin_(EXCLUDED_STATUSES))
        .all()
    )
    if not leads:
        return []

    open_tasks = (
        db.query(Task)
        .filter(Task.organization_id == org_id, Task.lead_id.isnot(None),
                Task.completed_at.is_(None), Task.archived_at.is_(None))
        .all()
    )
    planned: set[int] = set()
    overdue: dict[int, Task] = {}
    for t in open_tasks:
        if t.due_date is None or t.due_date >= today:
            planned.add(t.lead_id)
        elif t.lead_id not in overdue or t.due_date < overdue[t.lead_id].due_date:
            overdue[t.lead_id] = t

    recent = {
        lead_id
        for (lead_id,) in db.query(AgentFinding.lead_id)
        .filter(AgentFinding.organization_id == org_id, AgentFinding.agent_key == AGENT_KEY,
                AgentFinding.lead_id.isnot(None), AgentFinding.created_at >= now - timedelta(days=REPEAT_DAYS))
        .all()
    }
    activities = _last_activities(db, org_id)
    reminders = _demo_reminders(db, org_id)
    answered = _last_customer_contacts(db, org_id)
    cats = {c.id: c.label for c in db.query(CategoryModel).filter(CategoryModel.user_id == org_id).all()}

    out: list[Candidate] = []
    for lead in leads:
        if lead.category in paused or lead.id in planned:
            continue
        last, last_label = last_contact(lead, activities.get(lead.id), today)
        idle = (today - last).days
        reminded = reminders.get(lead.id)
        if reminded is not None and answered.get(lead.id, date.min) >= reminded:
            reminded = None
        hit = _rule_for(lead, last, idle, today, overdue.get(lead.id), reminded)
        if hit is None:
            continue
        rule, reason = hit
        if lead.id in recent and rule != "close_demo":  # kapatma önerisi hatırlatmanın devamıdır
            continue
        evidence = [f"Durum: {lead.durum}", f"Son temas: {last.isoformat()} ({last_label})"]
        if (lead.teklif or "").strip():
            evidence.append(f"Teklif: {lead.teklif.strip()}")
        if rule == "overdue_task":
            t = overdue[lead.id]
            evidence.append(f"Gecikmiş görev: {t.title} ({t.due_date.isoformat()})")
        cand = Candidate(lead=lead, rule=rule, last_contact=last, last_contact_label=last_label,
                         idle_days=idle, reason=reason, evidence=evidence, channel=pick_channel(lead),
                         offer=_catalog_offer(db, lead), sector=cats.get(lead.category, lead.category or ""))
        out.append(cand)
    out.sort(key=lambda c: c.rank)
    return out[:limit]


# --- Taslak ----------------------------------------------------------------------------------------


def _greeting(lead: Lead) -> str:
    name = (lead.yetkili or "").strip()
    return f"Merhaba {name}," if name else "Merhaba,"


TEMPLATES = {
    "offer": "{g} {biz} için ilettiğimiz teklifi değerlendirme fırsatınız oldu mu? Aklınıza takılan bir nokta "
             "varsa memnuniyetle yardımcı oluruz.",
    "demo": "{g} gönderdiğimiz demoyu inceleme fırsatınız oldu mu? Sorularınız varsa size uygun bir zamanda kısa "
            "bir görüşme ayarlayabiliriz.",
    "meeting": "{g} görüşmemiz için tekrar teşekkür ederiz. Bir sonraki adımı konuşmak için size uygun bir zaman "
               "var mı?",
    "scheduled": "{g} daha önce konuştuğumuz konuyu hatırlatmak istedik. Uygun olduğunuzda kısa bir görüşme "
                 "yapabilir miyiz?",
    "overdue_task": "{g} daha önce konuştuğumuz konuyu hatırlatmak istedik. Uygun olduğunuzda kısa bir görüşme "
                    "yapabilir miyiz?",
    "quiet": "{g} bir süre önce sizinle iletişime geçmiştik. {biz} için size uygun bir zamanda kısa bir tanıtım "
             "yapmak isteriz.",
}
SIGNATURE = "İyi çalışmalar dileriz. BehTech"


def template_draft(c: Candidate) -> str:
    text = TEMPLATES[c.rule].format(g=_greeting(c.lead), biz=c.lead.isletme_adi.strip())
    return f"{text} {SIGNATURE}"


SYSTEM_PROMPT = (
    "BehTech adına kısa bir satış takip mesajı taslağı yazıyorsun. Kurallar:\n"
    "- Türkçe, \"siz\" diliyle, nazik ve kısa: 2-4 cümle. Baskı yok.\n"
    "- Yalnızca verilen bilgileri kullan. Verilmeyen hiçbir ad, sayı, fiyat, tarih, özellik veya vaat yazma.\n"
    "- Fiyat yalnızca \"Katalog teklifi\" verilmişse ve aynen yazılabilir. İndirim, kampanya, referans önerme.\n"
    "- Hep \"biz\" ağzından yaz (isteriz, dileriz); \"ben\" (isterim, istedim) kullanma.\n"
    "- Selamlama yazma (\"Merhaba\" satırını sistem ekler); doğrudan mesajın kendisiyle başla.\n"
    "- Ne sattığımızı anlatma: ürün, yazılım, uygulama, sistem, çözüm gibi bir şey adlandırma; yalnızca kısa bir\n"
    "  tanıtım ya da görüşme öner.\n"
    "- Verilen bilgide geçmeyen bir olaydan (teklif, demo, görüşme) söz etme.\n"
    "- Bağlantı, emoji, markdown, yıldız, tırnak kullanma.\n"
    "- Son satır tam olarak: İyi çalışmalar dileriz. BehTech\n"
    "- Yalnızca mesaj metnini yaz; açıklama ekleme."
)

PURPOSE = {
    "offer": "Verilen teklifi nazikçe hatırlat, soruları varsa yardım teklif et.",
    "demo": "Gönderilen demoyu inceleyip incelemediğini sor, kısa görüşme öner.",
    "meeting": "Yapılan görüşme için teşekkür et, sonraki adım için zaman sor.",
    "scheduled": "Daha önce konuşulan konuyu hatırlat, kısa görüşme öner.",
    "overdue_task": "Daha önce konuşulan konuyu hatırlat, kısa görüşme öner.",
    "quiet": "Uzun süredir konuşulmadı; kendini kısaca hatırlat, uygun bir zamanda tanıtım öner.",
}


def facts_for(c: Candidate) -> dict[str, str]:
    lead = c.lead
    facts = {
        "İşletme": lead.isletme_adi.strip(),
        "Sektör": c.sector,
        "Şehir": (lead.sehir or "").strip(),
        "Yetkili": (lead.yetkili or "").strip(),
        "Durum": lead.durum or "",
        "Son temas": c.last_contact_label,
        "Kanal": c.channel,
    }
    if c.offer:
        facts["Katalog teklifi"] = " · ".join(v for v in (c.offer.get("urun"), c.offer.get("sure"),
                                                         c.offer.get("fiyat")) if v)
    return {k: v for k, v in facts.items() if v}


def user_prompt(c: Candidate) -> str:
    lines = [f"{k}: {v}" for k, v in facts_for(c).items()]
    return "Bilgiler:\n" + "\n".join(lines) + f"\n\nAmaç: {PURPOSE[c.rule]}"


# Cümle ortasında büyük harfle yazılabilecek ve bilgi taşımayan sözcükler.
ALLOWED_CAPITALIZED = {
    "behtech", "merhaba", "sayın", "iyi", "whatsapp", "instagram", "saygılarımızla", "tl", "try",
}
INFORMAL = re.compile(
    r"\b(sen|seni|sana|senin|sende|senden|senle|istersen|olursan|musun|müsün|mısın|misin|yapabilirsin|"
    r"edebilirsin|bakabilirsin|düşünürsen)\b",
    re.IGNORECASE,
)
FIRST_PERSON = re.compile(r"\b(isterim|istedim|istiyorum|ederim|ettim|yaparım|ulaşırım|ararım)\b", re.IGNORECASE)
PRODUCT_WORDS = re.compile(
    r"\b(çözüm|yazılım|uygulama|dijital|sistem|platform|program|otomasyon|randevu|yapay zek|hizmetlerimiz|ürün)",
    re.IGNORECASE,
)
GENDERED = re.compile(r"\b(bey|hanım|hanim|beyefendi|hanımefendi)\b", re.IGNORECASE)
EVENT_WORDS = {"teklif": ("offer",), "demo": ("demo",)}
BANNED = re.compile(r"(indirim|kampanya|referans|komisyon|https?://|www\.|\*|#|%)", re.IGNORECASE)
WORD = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü][A-Za-zÇĞİÖŞÜçğıöşü'’]*")


def _tr_lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _numbers(text: str) -> set[str]:
    return {re.sub(r"[.,\s]", "", m) for m in re.findall(r"\d[\d.,]*\d|\d", text)}


def check_draft(text: str, c: Candidate) -> Optional[str]:
    """Taslak kurallara uyuyorsa None, uymuyorsa Türkçe neden."""
    text = (text or "").strip()
    if not text:
        return "boş taslak"
    if len(text) > MAX_DRAFT_CHARS:
        return "taslak çok uzun"
    if not text.startswith("Merhaba"):
        return "selamlama yok"
    if BANNED.search(text):
        return "yasak ifade (indirim/kampanya/bağlantı/işaret)"
    if INFORMAL.search(text):
        return "\"sen\" dili"
    if FIRST_PERSON.search(text):
        return "\"ben\" ağzı"
    scrubbed = text.replace(c.lead.isletme_adi.strip(), "")  # işletme adındaki ve katalog teklifindeki sözcük sayılmaz
    if c.offer and c.offer.get("urun"):
        scrubbed = scrubbed.replace(c.offer["urun"], "")
    claim = PRODUCT_WORDS.search(scrubbed)
    if claim:
        return f"ürün iddiası: {claim.group(0)}"
    if GENDERED.search(text):
        return "cinsiyet tahmini (Bey/Hanım)"
    low = _tr_lower(text)
    known = _tr_lower(" ".join(facts_for(c).values()))  # durum, son temas türü, katalog teklifi
    for word, rules in EVENT_WORDS.items():
        if word in low and c.rule not in rules and word not in known:
            return f"bilgide olmayan olay: {word}"
    if _tr_lower(c.lead.isletme_adi.strip()) + " olarak" in low:
        return "işletmenin ağzından yazılmış"
    facts = facts_for(c)
    allowed_text = " ".join(facts.values())
    extra_numbers = _numbers(text) - _numbers(allowed_text)
    if extra_numbers:
        return f"bilgide olmayan sayı: {', '.join(sorted(extra_numbers))}"
    allowed_words = {_tr_lower(part) for w in WORD.findall(allowed_text) for part in re.split(r"['’]", w) if part}
    allowed_words |= ALLOWED_CAPITALIZED
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", text):
        words = WORD.findall(sentence)
        for w in words[1:]:  # cümle başı serbest
            if w[0].isupper():
                base = _tr_lower(re.split(r"['’]", w)[0])
                if base not in allowed_words:
                    return f"bilgide olmayan ad: {w}"
    return None


GREETING = re.compile(r"^\s*(merhaba|selam|sayın|iyi günler)\b[^,\n.!]*[,.!]?[ \t]*\n*", re.IGNORECASE)


def clean_model_text(text: str) -> str:
    text = (text or "").strip().strip('"“”').strip()
    return re.sub(r"[ \t]+", " ", text)


def with_greeting(text: str, lead: Lead) -> str:
    """Selamlamayı kod yazar: modelin yazdığı selamlama atılır, yerine yetkili adıyla (yoksa yalın) selam konur."""
    body = GREETING.sub("", text, count=1).strip()
    return f"{_greeting(lead)}\n{body}" if body else _greeting(lead)


def model_draft(ctx: AgentContext, c: Candidate) -> tuple[Optional[str], str, str]:
    """(taslak, not, model adı). Taslak None ise şablona düşülür; not günlüğe yazılır.

    Taslak CRM verisi içerdiği için yalnızca veriyi eğitime kullanmayan sağlayıcılara gider (agents/llm.py).
    """
    text, tokens, choice, notes = agent_llm.complete(settings.agent_draft_models, system=SYSTEM_PROMPT,
                                                     user=user_prompt(c), crm_data=True)
    ctx.spend("model_calls", 1 + len(notes))
    ctx.spend("tokens", tokens)
    for n in notes:
        ctx.log(n)
    draft = with_greeting(clean_model_text(text), c.lead)
    problem = check_draft(draft, c)
    if problem:
        return None, problem, choice.label
    return draft, "", choice.label


# --- Çalıştırma ------------------------------------------------------------------------------------


def _ai_ready() -> bool:
    return bool(agent_llm.available(settings.agent_draft_models, crm_data=True))


def _title(c: Candidate) -> str:
    return f"{c.lead.isletme_adi.strip()} — {RULES[c.rule][2]}"[:255]


@register(AGENT_KEY)
def run(ctx: AgentContext) -> None:
    limit = clamp_daily_max(ctx.config.get("daily_max", DEFAULT_DAILY_MAX))
    today = local_today()
    candidates = select_candidates(ctx.db, ctx.org_id, today, limit)
    if not candidates:
        ctx.log("Takip zamanı gelmiş müşteri yok")
        return

    use_model = _ai_ready()
    if not use_model:
        ctx.log("Müşteri verisine uygun model yok (Groq anahtarı tanımlı değil); taslaklar sabit şablondan")
    counts = {"model": 0, "template": 0, "close": 0}
    for c in candidates:
        if c.rule == "close_demo":
            ctx.add_finding(
                finding_type="close_lead",
                title=_title(c),
                summary=c.reason,
                dedupe_key=c.dedupe_key,
                evidence=[EvidenceIn(source_kind="crm", quote=q, trusted=True) for q in c.evidence],
                payload={"lead_id": c.lead.id, "from_status": S_DEMO, "reason": "demo_sessiz", "rule": c.rule},
                lead_id=c.lead.id,
            )
            counts["close"] += 1
            continue
        draft, note, model_label = None, "", ""
        if use_model:
            try:
                ctx.require("model_calls")
                ctx.require("tokens", 500)
                draft, note, model_label = model_draft(ctx, c)
            except BudgetExhausted as exc:
                use_model = False
                ctx.partial = True
                ctx.log(f"Model hakkı bitti ({exc}); kalanlar sabit şablondan")
            except Exception as exc:  # noqa: BLE001 — model hatası çalışmayı düşürmez
                use_model = False
                ctx.log(f"Modeller cevap vermedi, kalanlar sabit şablondan: {type(exc).__name__}")
        if draft is None:
            if note:
                ctx.log(f"{c.lead.isletme_adi}: model taslağı atıldı ({note}), şablon kullanıldı")
            draft = template_draft(c)
            counts["template"] += 1
            source = "template"
            model_label = ""
        else:
            counts["model"] += 1
            source = "model"

        payload = {
            "lead_id": c.lead.id,
            "title": _title(c),
            "description": c.reason,
            "due_date": today.isoformat(),
            "priority": RULES[c.rule][1],
            "channel": c.channel,
            "body": draft,
            "rule": c.rule,
            "idle_days": c.idle_days,
            "draft_source": source,
            "draft_model": model_label,
        }
        ctx.add_finding(
            finding_type="followup_task",
            title=_title(c),
            summary=c.reason,
            dedupe_key=c.dedupe_key,
            evidence=[EvidenceIn(source_kind="crm", quote=q, trusted=True) for q in c.evidence],
            payload=payload,
            lead_id=c.lead.id,
        )
    ctx.log(f"{len(candidates)} takip önerisi: {counts['model']} model taslağı, {counts['template']} şablon, "
            f"{counts['close']} kapatma önerisi")
