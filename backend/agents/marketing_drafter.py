"""Kademe 3b — Pazarlama taslakçısı (ajan tasarımı §11.4).

Haftada bir çalışır. Her sektör için dört tür taslak hazırlar; hiçbiri gönderilmez, gelen kutusuna düşer:

- intro         İlk tanıtım mesajı: sektördeki yeni bir işletmeye ilk WhatsApp mesajı.
- intermediary  Aracıya rica mesajı: antrenör, esnaf odası gibi aracılara tanıtım ve rica (komisyon/indirim yok).
- social        Sosyal medya gönderisi: Instagram metni.
- idea          Kampanya fikri: kime, hangi kanaldan, hangi mesajla (gönderilecek metin değil, not).

Girdi yalnızca CRM ve onaylı pazar notlarıdır (sahip kararları, 2026-12-10):
- Ürün kataloğu: sektörde katalogda ürün yoksa o sektöre taslak yazılmaz (ne sattığımızı uyduramayız).
- Müşteriler yalnızca **sayı ve şehirle** geçer; işletme adı modele hiç gitmez.
- Onaylı rakip notları yalnızca "sektörün ihtiyaçları" olarak verilir; rakip adı ve fiyatı metinde yer alamaz.

Taslak kodla denetlenir (sayı, ad, rakip adı, "sen" dili, yasak ifadeler); geçmeyen taslak atılır. Satış takipçisi
gibi sabit şablon yoktur: şablon bir pazarlama metninin yerini tutmaz.

Müşteri sayıları CRM'den geldiği için model yalnızca CRM verisine uygun sağlayıcılardan seçilir (Groq).
Aynı sektör + tür + bilgiler bir kez önerilir; bilgi değişince (yeni müşteri, yeni not, fiyat) yeniden önerilir.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Optional

import agents.llm as agent_llm
from agents.orchestrator import AgentContext, BudgetExhausted, register
from agents.sales_follower import (
    ALLOWED_CAPITALIZED,
    FIRST_PERSON,
    GENDERED,
    GREETING,
    INFORMAL,
    MONTH_LABELS,
    WORD,
    _numbers,
    _tr_lower,
    clean_model_text,
)
from agents.store import EvidenceIn, finding_exists, load_json, normalize_text
from category_pause import paused_category_ids
from config import settings
from database import AgentFinding, CategoryModel, Lead, Product, ProductPrice

AGENT_KEY = "marketing_drafter"
DEFAULT_WEEKLY_MAX = 5
MAX_WEEKLY_MAX = 10
CUSTOMER_STATUS = "Müşteri"
SIGNATURE = "BehTech"
MAX_NOTE_LINES = 6

KINDS: dict[str, dict[str, Any]] = {
    "intro": {
        "label": "İlk tanıtım mesajı",
        "channel": "WhatsApp",
        "max_chars": 600,
        "greeting": True,
        "prices": True,
        "purpose": "Sektördeki, bizi tanımayan bir işletmeye ilk kısa tanıtım mesajı. 3-5 cümle. Ürünün ne işe "
                   "yaradığını yalnızca verilen açıklama kadarıyla söyle ve kısa bir tanıtım görüşmesi rica et. "
                   "Fiyatı en fazla bir cümlede an.",
    },
    "intermediary": {
        "label": "Aracıya rica mesajı",
        "channel": "WhatsApp",
        "max_chars": 700,
        "greeting": True,
        "prices": False,
        "purpose": "Sektördeki işletmelerle çalışan bir aracıya ({audience}) kısa tanıtım ve rica mesajı: "
                   "tanıdığı işletmelere bizden söz etmesini rica et. 3-5 cümle. Karşılığında hiçbir şey vaat etme. "
                   "Fiyat yazma.",
    },
    "social": {
        "label": "Sosyal medya gönderisi",
        "channel": "Instagram",
        "max_chars": 900,
        "greeting": False,
        "prices": False,
        "purpose": "Bu sektördeki işletme sahiplerine yönelik bir Instagram gönderisi metni. 4-6 kısa cümle; "
                   "sektörün günlük işleriyle ilgili bir soruyla başla, ürünü yalnızca verilen açıklama kadarıyla "
                   "tanıt, sonda bize mesaj atmaya davet et. Fiyat ve etiket (#) yazma.",
    },
    "idea": {
        "label": "Kampanya fikri",
        "channel": "Not",
        "max_chars": 700,
        "greeting": False,
        "prices": False,
        "purpose": "Bu sektör için bu hafta uygulanabilecek tek, somut bir tanıtım fikri. Tam olarak üç satır yaz:\n"
                   "Kime: hangi işletmelere ya da kişilere\n"
                   "Kanal: şunlardan biri: WhatsApp, Instagram, Telefon, Yüz yüze, E-posta\n"
                   "Mesaj: o kanaldan söylenecek ya da gönderilecek 1-2 cümlelik metin\n"
                   "Fiyat yazma. Fikir; indirim, ücretsiz deneme ya da hediye içermesin.",
    },
}
KIND_ORDER = ("intro", "social", "intermediary", "idea")
IDEA_CHANNELS = ("whatsapp", "instagram", "telefon", "yüz yüze", "e-posta", "eposta")

# Aracı türü sektörden çıkarılır (kategori adında geçen sözcükle); yoksa genel ifade.
AUDIENCES = (
    (("spor", "yüzme", "yuzme", "havuz", "fitness"), "antrenörler ve beden eğitimi öğretmenleri"),
    (("berber", "kuaför", "kuafor", "güzellik", "guzellik"), "esnaf odaları ve sektör tedarikçileri"),
    (("dövme", "dovme"), "sektör tedarikçileri ve dövme sanatçıları"),
)
DEFAULT_AUDIENCE = "sektörde tanınan kişiler"

SYSTEM_PROMPT = (
    "BehTech adına Türkçe bir pazarlama taslağı yazıyorsun. Kurallar:\n"
    "- \"Siz\" dili, nazik, sade ve kısa. Abartı ve baskı yok.\n"
    "- Yalnızca verilen bilgileri kullan. Verilmeyen hiçbir ad, sayı, fiyat, tarih, özellik veya vaat yazma.\n"
    "- \"Sektörün ihtiyaçları\" başka firmaların öne çıkardığı konulardır: bunları ürünümüzde varmış gibi yazma; "
    "yalnızca sektörün ihtiyacı ya da soru olarak değinebilirsin. Hiçbir firma adı yazma.\n"
    "- Müşteri sayısı verildiyse yalnızca sayı ve şehirle anabilirsin; işletme adı yazma.\n"
    "- Fiyat yalnızca verildiyse ve aynen yazılabilir. İndirim, ücretsiz deneme, hediye, komisyon, referans "
    "programı önerme.\n"
    "- Bağlantı, e-posta adresi, telefon, markdown, yıldız, etiket (#) ve emoji kullanma.\n"
    "- Teknik terim yazma (SaaS, uzantı, dağıtım, alan adı, yazılım lisansı); ürüne \"uygulama\" de.\n"
    "- Selamlama yazma; gerekiyorsa onu sistem ekler. Sadece metni yaz, açıklama ekleme."
)


@dataclass
class Sector:
    id: str
    label: str
    products: list[dict] = field(default_factory=list)   # {"name", "description", "prices": [str]}
    customers: int = 0
    cities: list[str] = field(default_factory=list)
    notes: list[dict] = field(default_factory=list)      # {"id", "lines": [str], "names": [str]}

    @property
    def audience(self) -> str:
        low = _tr_lower(self.label + " " + self.id)
        for words, audience in AUDIENCES:
            if any(w in low for w in words):
                return audience
        return DEFAULT_AUDIENCE

    @property
    def competitor_names(self) -> list[str]:
        return [n for note in self.notes for n in note["names"]]


@dataclass
class Draft:
    sector: Sector
    kind: str

    @property
    def spec(self) -> dict:
        return KINDS[self.kind]

    @property
    def facts(self) -> str:
        return facts_text(self.sector, prices=self.spec.get("prices", False))

    @property
    def dedupe_key(self) -> str:
        digest = hashlib.sha1(self.facts.encode()).hexdigest()[:12]
        return f"{self.kind}:{self.sector.id}:{digest}"

    @property
    def title(self) -> str:
        return f"{self.sector.label} — {self.spec['label']}"[:255]


# --- Ayar ------------------------------------------------------------------------------------------


def clamp_weekly_max(raw: Any) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_WEEKLY_MAX
    return max(1, min(MAX_WEEKLY_MAX, value))


def validate_config(config: dict) -> dict:
    if not isinstance(config, dict):
        raise ValueError("Ayar geçersiz")
    raw = config.get("weekly_max", DEFAULT_WEEKLY_MAX)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError("Haftalık taslak sayısı bir sayı olmalı") from None
    if not 1 <= value <= MAX_WEEKLY_MAX:
        raise ValueError(f"Haftalık taslak sayısı 1 ile {MAX_WEEKLY_MAX} arasında olmalı")
    sectors = config.get("sectors") or []
    if not isinstance(sectors, list) or not all(isinstance(s, str) for s in sectors):
        raise ValueError("Sektör listesi geçersiz")
    return {**config, "weekly_max": value, "sectors": [s.strip()[:50] for s in sectors if s.strip()][:20]}


# --- Bilgiler (CRM + onaylı notlar) ---------------------------------------------------------------

_URL = re.compile(r"(https?://\S+|www\.\S+|\S+\.(com|net|org|tr|io)\S*)", re.IGNORECASE)


# Müşteriye anlamsız gelen teknik dağıtım bilgisi ("... uzantısı üzerinden dağıtım yapılmakta")
TECH_TERMS = re.compile(r"(\bsaas\b|uzant[ıi]|da[ğg][ıi]t[ıi]m|alan ad[ıi]|domain|lisans)", re.IGNORECASE)


def _clean_description(text: str) -> str:
    """Bağlantı ya da teknik dağıtım bilgisi içeren cümleler bütünüyle atılır (yalnız bağlantıyı silmek
    "uzantısı üzerinden dağıtım yapılmakta" gibi yarım cümle bırakıyordu); "SaaS ürünü" "uygulama" olur."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    kept = []
    for sent in sentences:
        sent = sent.strip()
        if not sent or _URL.search(sent) or re.search(r"uzant[ıi]|da[ğg][ıi]t[ıi]m|alan ad[ıi]|domain", sent, re.I):
            continue
        sent = re.sub(r"\bsaas\s+(ürünü|ürün|çözümü|çözüm|uygulaması|yazılımı)", "uygulama", sent, flags=re.IGNORECASE)
        sent = re.sub(r"\s*\bsaas\b\s*", " ", sent, flags=re.IGNORECASE)
        kept.append(re.sub(r"\s+", " ", sent).strip())
    return " ".join(kept)[:300]


def _price_label(months: int, price: Any, currency: str) -> str:
    amount = f"{int(round(float(price))):,}".replace(",", ".")
    unit = "TL" if (currency or "TRY").upper() == "TRY" else currency.upper()
    return f"{MONTH_LABELS.get(int(months), f'{months} aylık')} {amount} {unit}"


def _tokens(text: str) -> set[str]:
    return {w for w in re.split(r"[^a-zçğıöşü]+", _tr_lower(text)) if len(w) >= 4}


def _note_matches(note_sector: str, sector: Sector) -> bool:
    """Pazar notunun sektörü ("Yüzme / spor kulübü") kategoriyle ("Spor Kulüpleri") ortak kök taşıyor mu?"""
    a = {w[:4] for w in _tokens(note_sector)}
    b = {w[:4] for w in _tokens(sector.label + " " + sector.id)}
    return bool(a & b)


def _note_from_finding(f: AgentFinding) -> Optional[dict]:
    payload = load_json(f.payload_json, {})
    lines = []
    for claim in payload.get("claims") or []:
        if not isinstance(claim, dict):
            continue
        # Yalnızca özellik ve hedef kitle: rakip fiyatı ve paket adı taslağa girmez
        if str(claim.get("tur") or "") in ("ozellik", "hedef") and claim.get("iddia"):
            lines.append(str(claim["iddia"]).strip()[:200])
    if not lines:
        return None
    names = [str(payload.get(k) or "").strip() for k in ("product", "vendor")]
    website = str(payload.get("website") or "")
    host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", website).split("/")[0])
    if host:
        names += [host, host.split(".")[0]]
    return {
        "id": f.id,
        "sector": str(payload.get("sector") or ""),
        "lines": lines[:MAX_NOTE_LINES],
        "names": [n for n in names if len(n) >= 3],
    }


def load_sectors(db, org_id: int, only: Optional[list[str]] = None) -> tuple[list[Sector], list[str]]:
    """Taslak yazılabilecek sektörler ve atlananların nedenleri.

    Sektör = duraklatılmamış CRM kategorisi. Katalogda o kategoriye (ya da hepsine) ait ürün yoksa atlanır.
    """
    paused = paused_category_ids(db, org_id)
    cats = (
        db.query(CategoryModel)
        .filter(CategoryModel.user_id == org_id)
        .order_by(CategoryModel.created_at)
        .all()
    )
    products = (
        db.query(Product)
        .filter(Product.organization_id == org_id, Product.archived_at.is_(None))
        .order_by(Product.position, Product.id)
        .all()
    )
    prices: dict[int, list[ProductPrice]] = {}
    if products:
        for p in db.query(ProductPrice).filter(ProductPrice.product_id.in_([x.id for x in products])).all():
            prices.setdefault(p.product_id, []).append(p)
    customers = (
        db.query(Lead.category, Lead.sehir)
        .filter(Lead.user_id == org_id, Lead.durum == CUSTOMER_STATUS)
        .all()
    )
    notes = [
        n for n in (
            _note_from_finding(f)
            for f in db.query(AgentFinding)
            .filter(AgentFinding.organization_id == org_id, AgentFinding.type == "market_note",
                    AgentFinding.status.in_(("approved", "edited")))
            .order_by(AgentFinding.id)
            .all()
        ) if n
    ]

    out: list[Sector] = []
    skipped: list[str] = []
    for cat in cats:
        if only and cat.id not in only:
            continue
        if cat.id in paused:
            continue
        sector = Sector(id=cat.id, label=cat.label.strip())
        for p in products:
            if p.category and p.category != cat.id:
                continue
            sector.products.append({
                "name": p.name.strip(),
                "description": _clean_description(p.description),
                "prices": [_price_label(pp.months, pp.price, p.currency)
                           for pp in sorted(prices.get(p.id, []), key=lambda x: x.months)],
            })
        if not sector.products:
            skipped.append(f"{sector.label}: katalogda bu sektöre ürün yok")
            continue
        cities: dict[str, int] = {}
        for category, city in customers:
            if category == cat.id:
                sector.customers += 1
                if (city or "").strip():
                    cities[city.strip()] = cities.get(city.strip(), 0) + 1
        sector.cities = sorted(cities, key=lambda c: (-cities[c], c))[:5]
        sector.notes = [n for n in notes if _note_matches(n["sector"], sector)]
        out.append(sector)
    out.sort(key=lambda s: -s.customers)
    return out, skipped


def facts_text(sector: Sector, prices: bool = True) -> str:
    lines = [f"Sektör: {sector.label}"]
    for p in sector.products:
        line = f"Ürünümüz: {p['name']}"
        if p["description"]:
            line += f" — {p['description']}"
        lines.append(line)
        if prices and p["prices"]:
            lines.append(f"Liste fiyatları ({p['name']}): " + ", ".join(p["prices"]))
    if sector.customers:
        where = f" ({', '.join(sector.cities)})" if sector.cities else ""
        lines.append(f"Bu sektörde ürünümüzü kullanan işletme sayısı: {sector.customers}{where}")
    need_lines = [line for n in sector.notes for line in n["lines"]][:MAX_NOTE_LINES]
    if need_lines:
        lines.append("Sektörün ihtiyaçları (başka firmaların öne çıkardığı konular; ürünümüzde var diye yazma):")
        lines += [f"- {x}" for x in need_lines]
    return "\n".join(lines)


def user_prompt(d: Draft) -> str:
    purpose = d.spec["purpose"].format(audience=d.sector.audience)
    return f"Bilgiler:\n{d.facts}\n\nKanal: {d.spec['channel']}\nGörev: {purpose}"


# --- Denetim ---------------------------------------------------------------------------------------

BANNED = re.compile(
    r"(indirim|komisyon|referans|ücretsiz|ucretsiz|bedava|hediye|https?://|www\.|@|\*|#|%)", re.IGNORECASE
)
# "beğenirsen", "yazarsan": ikinci tekil şart kipi ("siz" dilinde -seniz/-sanız olur)
INFORMAL_COND = re.compile(r"\b[a-zçğıöşü]+(ırsan|irsen|ursan|ürsen|arsan|ersen)\b", re.IGNORECASE)
ALLOWED_WORDS = ALLOWED_CAPITALIZED | {"kime", "kanal", "mesaj", "türkiye"}
# Rakip notlarındaki sözcükler sayı/ad denetiminde izinli sayılmaz: metne yalnızca bizim bilgilerimiz girebilir.
_OUR_FACT_PREFIX = "Sektörün ihtiyaçları"


def _own_facts(facts: str) -> str:
    return facts.split(_OUR_FACT_PREFIX)[0]


def check_text(text: str, d: Draft) -> Optional[str]:
    """Taslak kurallara uyuyorsa None, uymuyorsa Türkçe neden."""
    text = (text or "").strip()
    if not text:
        return "boş taslak"
    if len(text) > d.spec["max_chars"]:
        return "taslak çok uzun"
    if BANNED.search(text):
        return "yasak ifade (indirim/ücretsiz/bağlantı/işaret)"
    if TECH_TERMS.search(text):
        return "teknik terim (SaaS/uzantı/dağıtım)"
    if d.kind != "idea" and re.search(r"kampanya", text, re.IGNORECASE):
        return "kampanya vaadi"
    if INFORMAL.search(text) or INFORMAL_COND.search(text):
        return "\"sen\" dili"
    if FIRST_PERSON.search(text):
        return "\"ben\" ağzı"
    if GENDERED.search(text):
        return "cinsiyet tahmini (Bey/Hanım)"
    norm = normalize_text(text)
    for name in d.sector.competitor_names:
        n = normalize_text(name)
        if len(n) >= 3 and n in norm:
            return f"rakip adı: {name}"
    if d.kind == "idea":
        heads = [line.split(":")[0].strip().lower() for line in text.splitlines() if line.strip()]
        if heads[:3] != ["kime", "kanal", "mesaj"]:
            return "fikir biçimi (Kime / Kanal / Mesaj) yok"
        lines = [line for line in text.splitlines() if line.strip()]
        channel = _tr_lower(lines[1].split(":", 1)[1].strip().rstrip("."))
        if channel not in IDEA_CHANNELS:
            return f"fikirde geçersiz kanal: {channel or 'boş'}"
        if len(lines[2].split(":", 1)[1].split()) < 5:
            return "fikirde mesaj çok kısa"
    own = _own_facts(d.facts)
    extra = _numbers(text) - _numbers(own)
    if extra:
        return f"bilgide olmayan sayı: {', '.join(sorted(extra))}"
    allowed = {_tr_lower(part) for w in WORD.findall(own) for part in re.split(r"['’]", w) if part}
    allowed |= ALLOWED_WORDS
    for sentence in re.split(r"(?<=[.!?…:])\s+|\n+", text):
        for w in WORD.findall(sentence)[1:]:  # cümle ve satır başı serbest
            if w[0].isupper() and _tr_lower(re.split(r"['’]", w)[0]) not in allowed:
                return f"bilgide olmayan ad: {w}"
    return None


def finish(text: str, d: Draft) -> str:
    """Selamlamayı ve imzayı kod yazar (mesaj türlerinde)."""
    body = clean_model_text(text)
    if not d.spec["greeting"]:
        return body.strip()
    body = GREETING.sub("", body, count=1).strip()
    body = re.sub(r"\s*(saygılarımızla|iyi çalışmalar( dileriz)?)[,.!]?\s*(behtech)?\s*$", "", body,
                  flags=re.IGNORECASE).strip()
    body = re.sub(r"\s*behtech\.?\s*$", "", body, flags=re.IGNORECASE).strip()
    return f"Merhaba,\n{body}\n\nİyi çalışmalar dileriz. {SIGNATURE}"


def model_draft(ctx: AgentContext, d: Draft) -> tuple[Optional[str], str, str]:
    """(taslak, elenme nedeni, model adı)."""
    text, tokens, choice, notes = agent_llm.complete(settings.agent_draft_models, system=SYSTEM_PROMPT,
                                                     user=user_prompt(d), crm_data=True, max_tokens=900)
    ctx.spend("model_calls", 1 + len(notes))
    ctx.spend("tokens", tokens)
    for n in notes:
        ctx.log(n)
    draft = finish(text, d)
    problem = check_text(draft, d)
    if problem:
        return None, problem, choice.label
    return draft, "", choice.label


def plan(sectors: list[Sector]) -> list[Draft]:
    """Tür önce, sektör sonra: ilk haftalarda her sektöre tanıtım mesajı düşer, sonra diğer türler."""
    return [Draft(s, kind) for kind in KIND_ORDER for s in sectors]


def evidence_for(d: Draft) -> list[EvidenceIn]:
    out = []
    for p in d.sector.products:
        quote = f"Katalog: {p['name']}" + (f" · {', '.join(p['prices'])}" if p["prices"] else "")
        out.append(EvidenceIn(source_kind="crm", quote=quote, field="katalog", trusted=True))
    if d.sector.customers:
        out.append(EvidenceIn(source_kind="crm", field="musteri", trusted=True,
                              quote=f"{d.sector.label}: {d.sector.customers} müşteri"))
    for n in d.sector.notes:
        out.append(EvidenceIn(source_kind="crm", field="pazar_notu", trusted=True,
                              quote=f"Onaylı pazar notu #{n['id']}: {n['lines'][0]}"))
    return out


# --- Çalıştırma ------------------------------------------------------------------------------------


@register(AGENT_KEY)
def run(ctx: AgentContext) -> None:
    limit = clamp_weekly_max(ctx.config.get("weekly_max", DEFAULT_WEEKLY_MAX))
    if not agent_llm.available(settings.agent_draft_models, crm_data=True):
        ctx.log("Taslak için uygun model yok (Groq anahtarı tanımlı değil)")
        ctx.partial = True
        return
    only = [s for s in (ctx.config.get("sectors") or []) if isinstance(s, str)] or None
    sectors, skipped = load_sectors(ctx.db, ctx.org_id, only)
    for reason in skipped:
        ctx.log(reason)
    if not sectors:
        ctx.log("Taslak yazılacak sektör yok: katalogda ürün ekleyin")
        return

    made = dropped = 0
    for d in plan(sectors):
        if made >= limit:
            break
        if finding_exists(ctx.db, ctx.org_id, AGENT_KEY, d.dedupe_key):
            continue  # aynı bilgilerle daha önce önerildi (onaylı ya da reddedilmiş)
        try:
            ctx.require("model_calls")
            ctx.require("tokens", 1500)
            draft, problem, model_label = model_draft(ctx, d)
        except BudgetExhausted as exc:
            ctx.partial = True
            ctx.log(f"Model hakkı bitti ({exc})")
            break
        except Exception as exc:  # noqa: BLE001 — model hatası çalışmayı düşürmez
            ctx.partial = True
            ctx.log(f"Modeller cevap vermedi: {type(exc).__name__}")
            break
        if draft is None:
            dropped += 1
            ctx.log(f"{d.title}: taslak atıldı ({problem})")
            continue
        basis = ["katalog"]
        if d.sector.customers:
            basis.append(f"{d.sector.customers} müşteri")
        if d.sector.notes:
            basis.append(f"{len(d.sector.notes)} pazar notu")
        finding = ctx.add_finding(
            finding_type="message_draft",
            title=d.title,
            summary=f"{d.spec['channel']} · dayanak: {', '.join(basis)}",
            dedupe_key=d.dedupe_key,
            evidence=evidence_for(d),
            payload={
                "kind": d.kind,
                "kind_label": d.spec["label"],
                "sector": d.sector.id,
                "sector_label": d.sector.label,
                "audience": d.sector.audience if d.kind == "intermediary" else "",
                "channel": d.spec["channel"],
                "body": draft,
                "note_ids": [n["id"] for n in d.sector.notes],
                "draft_model": model_label,
            },
        )
        if finding is not None:
            made += 1
    ctx.log(f"{made} taslak önerildi" + (f", {dropped} taslak denetimden geçmedi" if dropped else ""))
