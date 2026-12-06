"""Sayfalardan deterministik sinyal ayıklama ve kanıt doğrulama (LLM gerektirmez).

Kural: bir sinyal ancak kaynak adresi ve kaynaktan bir ALINTI ile birlikte üretilir; alıntının kaynakta
gerçekten bulunduğu `quote_supported` ile KODLA doğrulanır. İşletmenin o sayfadaki işletme olduğu da
`page_matches_business` ile doğrulanır (yanlış işletmeye bilgi yazmamak için).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlparse

from agent.web_fetch import FetchedPage

# Güven etiketleri
VERIFIED = "verified"
INFERRED = "inferred"
NOT_FOUND = "not_found"

# Sinyal türleri
WEBSITE = "website"
INSTAGRAM = "instagram"
FACEBOOK = "facebook"
BOOKING_SYSTEM = "booking_system"
BOOKING_LINK = "booking_link"
WHATSAPP = "whatsapp"
PHONE = "phone"
EMAIL = "email"

# Bilinen randevu platformları: alan adı parçası -> görünen ad
BOOKING_PLATFORMS: dict[str, str] = {
    "booksy.com": "Booksy",
    "fresha.com": "Fresha",
    "kolayrandevu": "KolayRandevu",
    "setmore.com": "Setmore",
    "calendly.com": "Calendly",
    "appointfix": "Appointfix",
    "simplybook": "SimplyBook.me",
    "treatwell": "Treatwell",
    "acuityscheduling.com": "Acuity",
    "square.site": "Square",
    "squareup.com": "Square",
    "timify": "Timify",
    "planfy": "Planfy",
    "randevuo": "Randevuo",
    "randevubu": "Randevubu",
    "mindbodyonline.com": "Mindbody",
    "vagaro.com": "Vagaro",
    "salonist": "Salonist",
    "genbook.com": "Genbook",
    "youcanbook.me": "YouCanBookMe",
    "tidycal.com": "TidyCal",
    "reservio.com": "Reservio",
    "bookinglayer": "BookingLayer",
}

_INSTAGRAM_RESERVED = {
    "p", "reel", "reels", "explore", "accounts", "stories", "tv", "direct", "about", "legal", "developer",
    "web", "popular", "privacy", "terms", "directory", "challenge", "emails", "nametag", "oauth", "static", "share",
}
_GENERIC_NAME_WORDS = {
    "berber", "berberi", "kuafor", "kuaforu", "erkek", "bay", "bayan", "salon", "salonu", "guzellik", "merkezi",
    "studio", "stüdyo", "hair", "barber", "shop", "coiffeur", "men", "mens", "kuaför", "ve", "ile", "the", "and",
    "dovme", "tattoo", "klinik", "clinic", "kafe", "cafe", "spor", "club", "kulubu", "kulüp", "eskisehir",
    "istanbul", "ankara", "izmir", "sakarya", "bursa", "kocaeli", "duzce", "bolu",
}
_BOOKING_TEXT = re.compile(r"(online\s+randevu|randevu\s+al|randevu\s+olu[sş]tur|randevunuzu\s+al|randevu\s+sistemi|rezervasyon)", re.I)
_PHONE_ONLY = re.compile(r"randevu[^.\n]{0,60}(aray[ıi]n|arayarak|telefon|whatsapp|dm|mesaj)", re.I)


@dataclass
class SignalDraft:
    signal_type: str
    value: str
    confidence: str
    source_kind: str  # crm | places | web_page | search_result
    source_url: str | None = None
    quote: str | None = None


def fold(text: str) -> str:
    """Küçük harf + Türkçe/aksan katlama (ı→i, ğ→g, ş→s ...), karşılaştırma için."""
    text = (text or "").replace("İ", "i").replace("I", "ı")
    text = text.casefold()
    table = str.maketrans({"ı": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c"})
    text = text.translate(table)
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def digits(text: str) -> str:
    return re.sub(r"\D", "", text or "")


def snippet(text: str, needle: str, width: int = 90) -> str | None:
    """`needle`'ı (büyük/küçük harf ve aksandan bağımsız) metinde bulup çevresiyle birlikte alıntılar."""
    if not needle:
        return None
    folded, target = fold(text), fold(needle)
    idx = folded.find(target)
    if idx < 0:
        return None
    # fold uzunluğu değiştirebildiği için indeks eşleşmesi yaklaşıktır; bire bir olduğunda tam alıntı verir
    if len(folded) != len(text):
        return " ".join(text.split())[:width * 2]
    start = max(0, idx - width // 2)
    return " ".join(text[start : idx + len(needle) + width // 2].split())


def distinctive_tokens(business_name: str) -> list[str]:
    tokens = [t for t in re.split(r"[^a-z0-9]+", fold(business_name)) if len(t) >= 2]
    return [t for t in tokens if t not in {fold(w) for w in _GENERIC_NAME_WORDS}]


_PROVINCES = (
    "adana adiyaman afyonkarahisar agri aksaray amasya ankara antalya ardahan artvin aydin balikesir bartin batman bayburt "
    "bilecik bingol bitlis bolu burdur bursa canakkale cankiri corum denizli diyarbakir duzce edirne elazig erzincan "
    "erzurum eskisehir gaziantep giresun gumushane hakkari hatay igdir isparta istanbul izmir kahramanmaras karabuk "
    "karaman kars kastamonu kayseri kilis kirikkale kirklareli kirsehir kocaeli konya kutahya malatya manisa mardin "
    "mersin mugla mus nevsehir nigde ordu osmaniye rize sakarya samsun sanliurfa siirt sinop sivas sirnak tekirdag "
    "tokat trabzon tunceli usak van yalova yozgat zonguldak"
).split()
# Büyük şehirlerin sık geçen ilçeleri (il adı yazılmadan geçebilir)
_DISTRICT_TO_CITY = {
    "kadikoy": "istanbul", "besiktas": "istanbul", "sisli": "istanbul", "uskudar": "istanbul", "bakirkoy": "istanbul",
    "umraniye": "istanbul", "atasehir": "istanbul", "maltepe": "istanbul", "kartal": "istanbul", "pendik": "istanbul",
    "beylikduzu": "istanbul", "esenyurt": "istanbul", "fatih": "istanbul", "beyoglu": "istanbul", "alacati": "izmir",
    "cesme": "izmir", "bornova": "izmir", "karsiyaka": "izmir", "konak": "izmir", "cankaya": "ankara",
    "kecioren": "ankara", "mamak": "ankara", "yenimahalle": "ankara", "etimesgut": "ankara",
}


def city_conflict(text: str, lead_city: str) -> bool:
    """Metinde lead'in şehri geçmiyor ama başka bir il/ilçe geçiyorsa True (başka şehirdeki aynı adlı işletme)."""
    city = fold(lead_city).strip()
    if not city:
        return False
    folded = fold(text)
    if re.search(r"(?<![a-z0-9])" + re.escape(city), folded):
        return False
    for name in _PROVINCES:
        if name != city and re.search(r"(?<![a-z0-9])" + name + r"(?![a-z0-9])", folded):
            return True
    for district, parent in _DISTRICT_TO_CITY.items():
        if parent != city and re.search(r"(?<![a-z0-9])" + district + r"(?![a-z0-9])", folded):
            return True
    return False


def has_token(folded_text: str, token: str) -> bool:
    """Ad parçası metinde geçiyor mu? Kısa parçalar (<4) kelime başında olmalı ("sy", "system" içinde sayılmaz)."""
    if len(token) >= 4:
        return token in folded_text
    return re.search(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", folded_text) is not None


def page_matches_business(page: FetchedPage, business_name: str, phone: str = "") -> tuple[bool, str, str | None]:
    """Sayfa gerçekten bu işletmeye mi ait? (eşleşti, sebep, alıntı). Telefon eşleşmesi en güçlü kanıttır."""
    ten = digits(phone)[-10:]
    if len(ten) == 10:
        # Telefon sayfada biçimlendirilmiş hâliyle (boşluk/tire/parantez) aranır; alıntı sayfadaki gerçek yazımdır
        pattern = r"[\s\-\.\(\)]*".join(ten)
        found = re.search(pattern, page.text)
        if found:
            return True, "phone", " ".join(found.group(0).split())
    haystack = f"{page.title}\n{page.text}"
    tokens = distinctive_tokens(business_name)
    folded = fold(haystack)
    # Ayırt edici sözcüklerin HEPSİ geçmeli: tek bir ortak sözcük (ör. "test") başka işletmeyi eşleştirmesin
    if tokens and all(has_token(folded, t) for t in tokens):
        return True, "name", snippet(haystack, tokens[0])
    if not tokens:
        # Ayırt edici sözcük yok (ör. "Erkek Kuaförü"): tam ad geçiyorsa kabul et
        quote = snippet(haystack, business_name)
        if quote:
            return True, "full_name", quote
    return False, "no_match", None


def site_looks_own(page_url: str, title: str, business_name: str) -> bool:
    """Sayfa işletmenin KENDİ sitesi mi? Alan adı ayırt edici sözcük içermeli
    (dizin/pazar yeri sayfaları işletme adını anar ama işletmenin sitesi değildir)."""
    tokens = distinctive_tokens(business_name)
    if not tokens:
        return False
    host = re.sub(r"[^a-z0-9]", "", fold(urlparse(page_url).netloc))
    return all(t in host for t in tokens)


_PHONE_ON_PAGE = re.compile(r"(?<!\d)(?:\+?90|0)?[\s\-\.\(]*5\d{2}[\s\-\.\)]*\d{3}[\s\-\.]*\d{2}[\s\-\.]*\d{2}(?!\d)")


def phone_conflict(page: FetchedPage, phone: str) -> bool:
    """Lead'in telefonu biliniyor, sayfada başka cep telefonları var ama bizimki yok: başka işletme olabilir."""
    ten = digits(phone)[-10:]
    if len(ten) != 10:
        return False
    found = {digits(m.group(0))[-10:] for m in _PHONE_ON_PAGE.finditer(page.text)}
    return bool(found) and ten not in found


def instagram_handle(url: str) -> str | None:
    parsed = urlparse(url)
    if fold(parsed.netloc).replace("www.", "") not in ("instagram.com", "instagr.am"):
        return None
    parts = [p for p in parsed.path.split("/") if p]
    if not parts:
        return None
    handle = parts[0].strip().lstrip("@")
    if handle.lower() in _INSTAGRAM_RESERVED or not re.fullmatch(r"[A-Za-z0-9._]{2,30}", handle):
        return None
    return handle.lower()


def extract_signals(page: FetchedPage) -> list[SignalDraft]:
    """Sayfadan sinyal adayları üretir; her biri kaynak adresi ve alıntı taşır."""
    out: list[SignalDraft] = []
    seen: set[tuple[str, str]] = set()

    def add(draft: SignalDraft) -> None:
        key = (draft.signal_type, draft.value.lower())
        if key not in seen:
            seen.add(key)
            out.append(draft)

    for href, label in page.links:
        host = urlparse(href).netloc.lower()
        handle = instagram_handle(href)
        if handle:
            add(SignalDraft(INSTAGRAM, f"@{handle}", VERIFIED, "web_page", page.url, href))
        elif "facebook.com" in host and not any(x in href for x in ("sharer", "/share", "/tr.php")):
            add(SignalDraft(FACEBOOK, href, VERIFIED, "web_page", page.url, href))
        if host in ("wa.me", "api.whatsapp.com", "web.whatsapp.com") or href.lower().startswith("whatsapp://"):
            number = digits(href.split("?")[0]) or digits(href)
            add(SignalDraft(WHATSAPP, number or "bağlantı", VERIFIED, "web_page", page.url, href))
        if href.lower().startswith("tel:"):
            add(SignalDraft(PHONE, digits(href), VERIFIED, "web_page", page.url, href))
        if href.lower().startswith("mailto:"):
            add(SignalDraft(EMAIL, href[7:].split("?")[0], VERIFIED, "web_page", page.url, href))

    # Randevu platformları: bağlantı, iframe ve betik kaynaklarında alan adı eşleşmesi
    candidates = [href for href, _ in page.links] + page.resources
    for ref in candidates:
        host_path = fold(urlparse(ref).netloc + urlparse(ref).path)
        for needle, name in BOOKING_PLATFORMS.items():
            if needle in host_path:
                add(SignalDraft(BOOKING_SYSTEM, name, VERIFIED, "web_page", page.url, ref))
                break

    # Randevu bağlantısı/metni (sistem bilinmiyor): yalnızca bağlantı metninde geçiyorsa
    for href, label in page.links:
        if label and _BOOKING_TEXT.search(label):
            add(SignalDraft(BOOKING_LINK, label.strip()[:80], INFERRED, "web_page", page.url, href))
            break

    # "Randevu için arayın / WhatsApp'tan yazın" gibi ifadeler
    match = _PHONE_ONLY.search(page.text)
    if match:
        quote = " ".join(page.text[max(0, match.start() - 10) : match.end() + 30].split())
        add(SignalDraft("booking_method", "telefon/mesaj ile randevu", INFERRED, "web_page", page.url, quote))
    return out


def quote_supported(draft: SignalDraft, page: FetchedPage) -> bool:
    """Alıntı kaynakta GERÇEKTEN var mı? (kod doğrulaması). Adres alıntısı bağlantı/kaynak listesinde, metin alıntısı sayfa metninde aranır."""
    if draft.source_kind != "web_page":
        return True  # crm/places kaynaklı sinyallerin doğrulaması çağıran tarafta
    quote = (draft.quote or "").strip()
    if not quote:
        return False
    if quote.lower().startswith(("http://", "https://", "tel:", "mailto:", "whatsapp:")):
        refs = {href for href, _ in page.links} | set(page.resources)
        return quote in refs or any(quote == r.rstrip("/") or quote.rstrip("/") == r.rstrip("/") for r in refs)
    return fold(" ".join(quote.split())) in fold(" ".join(page.text.split()))
