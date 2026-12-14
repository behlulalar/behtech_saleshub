"""Ajan 1 — Müşteri avcısı (ajan tasarımı §10), v1: yalnızca Google Places + kurallar.

Akış: hedef seç → Places metin araması (ızgara) → tekrar ayıkla → uygunluk süz → puanla → en iyi N'i
gelen kutusuna yaz. Model ve Tavily kullanılmaz (v2'de sitesi görünmeyenler için kısa arama eklenebilir).

Ajan CRM'e yazmaz; tek çıktısı `ctx.add_finding(...)`. Places sorguları hem ajanın günlük bütçesinden
(`ctx.spend("places")`) hem kuruluşun genel Places sayacından düşülür.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy.orm import Session

from agent.signals import instagram_handle
from agents.orchestrator import AgentContext, ServiceAbort, register
from agents.store import EvidenceIn, finding_exists
from category_pause import paused_category_ids
from config import settings
from database import CategoryModel, Lead, LeadDiscoveryScan
from lead_discovery import (
    AGENT_FIELD_MASK,
    DiscoveryError,
    build_text_query,
    generate_grid_centers,
    increment_usage,
    normalize_key,
    normalize_phone,
    pending_request_place_ids,
    record_scan,
    region_key,
    resolve_city_coords,
    search_text,
)

PRIORITIES = {"yuksek": 1, "orta": 2, "dusuk": 4}  # değer: kaç günde bir sırası gelir
PRIORITY_LABELS = {"yuksek": "yüksek", "orta": "orta", "dusuk": "düşük"}
MAX_SEGMENTS = 30
SEGMENTS_PER_RUN = 2
QUERIES_PER_SEGMENT = 5
SEARCH_RADIUS_M = 8000
DEFAULT_DAILY_CANDIDATES = 15

# Anahtar kelime yığını adlar için sektör sözcükleri (ör. "Sakarya Berber Kuaför Saç Sakal Ucuz")
_STUFFING_WORDS = {
    "berber", "kuafor", "sac", "sakal", "ucuz", "erkek", "bayan", "kadin", "guzellik", "salonu", "salon",
    "dovme", "tattoo", "piercing", "yuzme", "kulubu", "okulu", "havuz", "kurs", "en", "iyi", "merkezi",
}


# ---------------------------------------------------------------------------
# Hedef listesi (sahip yönetir; onaylanan "hedef önerisi" de buraya eklenir)
# ---------------------------------------------------------------------------

def clean_segment(raw: Any) -> dict:
    """Tek hedefi doğrular ve sadeleştirir. Geçersizse ValueError (Türkçe)."""
    if not isinstance(raw, dict):
        raise ValueError("Hedef bir nesne olmalı")
    sector = str(raw.get("sector") or "").strip()
    city = str(raw.get("city") or "").strip()
    district = str(raw.get("district") or "").strip()
    category = str(raw.get("category") or "").strip()
    priority = str(raw.get("priority") or "orta").strip()
    if not sector or not city:
        raise ValueError("Hedefte sektör ve şehir zorunlu")
    if not category:
        raise ValueError("Hedefte kategori zorunlu")
    if priority not in PRIORITIES:
        raise ValueError("Öncelik yuksek, orta ya da dusuk olmalı")
    if len(sector) > 80 or len(city) > 60 or len(district) > 60:
        raise ValueError("Hedef alanları çok uzun")
    active = raw.get("active") is not False  # pasife alınan hedef taranmaz, listede kalır
    return {"sector": sector, "city": city, "district": district, "category": category, "priority": priority, "active": active}


def validate_config(db: Session, org_id: int, config: dict) -> dict:
    """PATCH ile gelen ayarı doğrular; bilinmeyen kategoriye hedef yazılamaz."""
    out = dict(config)
    segments = config.get("segments") or []
    if not isinstance(segments, list) or len(segments) > MAX_SEGMENTS:
        raise ValueError(f"En fazla {MAX_SEGMENTS} hedef girilebilir")
    cleaned = [clean_segment(s) for s in segments]
    known = {cid for (cid,) in db.query(CategoryModel.id).filter(CategoryModel.user_id == org_id)}
    missing = sorted({s["category"] for s in cleaned} - known)
    if missing:
        raise ValueError(f"Kategori bulunamadı: {', '.join(missing)}")
    keys = [segment_key(s) for s in cleaned]
    if len(set(keys)) != len(keys):
        raise ValueError("Aynı hedef iki kez girilmiş")
    out["segments"] = cleaned
    n = config.get("daily_candidates", DEFAULT_DAILY_CANDIDATES)
    if not isinstance(n, int) or not 1 <= n <= 50:
        raise ValueError("Günlük aday sayısı 1–50 arası olmalı")
    out["daily_candidates"] = n
    return out


def segment_key(seg: dict) -> str:
    return region_key(seg["city"], seg.get("district", ""), seg["sector"])


def segment_label(seg: dict) -> str:
    place = f"{seg['district']}, {seg['city']}" if seg.get("district") else seg["city"]
    return f"{seg['sector']} / {place}"


def _last_scans(db: Session, org_id: int, segments: list[dict]) -> dict[str, datetime]:
    keys = {segment_key(s) for s in segments}
    out: dict[str, datetime] = {}
    if not keys:
        return out
    rows = (
        db.query(LeadDiscoveryScan.region_key, LeadDiscoveryScan.scanned_at)
        .filter(LeadDiscoveryScan.user_id == org_id, LeadDiscoveryScan.region_key.in_(keys))
        .all()
    )
    for key, at in rows:
        if key not in out or at > out[key]:
            out[key] = at
    return out


def scan_block_reason(db: Session, org_id: int, seg: dict, now: Optional[datetime] = None) -> Optional[str]:
    """Elle taramadan önce: 24 saat içinde taranmış hedef yeniden taranmaz (aynı işletmeler gelir, hak boşa gider)."""
    last = _last_scans(db, org_id, [seg]).get(segment_key(seg))
    if last is None:
        return None
    wait = timedelta(hours=settings.places_rescan_hours) - ((now or datetime.utcnow()) - last)
    if wait <= timedelta(0):
        return None
    hours = max(1, math.ceil(wait.total_seconds() / 3600))
    return f"Bu hedef son {settings.places_rescan_hours} saat içinde tarandı; yaklaşık {hours} saat sonra yeniden taranabilir"


SCHEDULE_SLACK = timedelta(hours=1)


def _not_due_note(seg: dict, since: timedelta, days: int) -> str:
    """Hedefin bugün neden taranmadığı (çalışma günlüğü ve bildirim kutusu için)."""
    hours = max(1, round(since.total_seconds() / 3600))
    ago = f"{hours} saat önce" if hours < 48 else f"{hours // 24} gün önce"
    every = "her gün" if days == 1 else f"{days} günde bir"
    return (f"{segment_label(seg)}: son tarama {ago}; {PRIORITY_LABELS.get(seg.get('priority', 'orta'), 'orta')} "
            f"öncelik {every} taranır, sırası gelmedi")


def pick_segments(
    segments: list[dict], last_scans: dict[str, datetime], paused: set[str], now: datetime, limit: int = SEGMENTS_PER_RUN
) -> tuple[list[dict], list[str]]:
    """Sırası gelen hedefler: yüksek öncelik her gün, orta 2, düşük 4 günde bir; önce öncelik, sonra en eski tarama.

    24 saat içinde (elle de olsa) taranmış hedef seçilmez. İkinci değer: atlanan hedeflerin gerekçeleri.
    """
    due: list[tuple[int, datetime, dict]] = []
    notes: list[str] = []
    # Takvim her gün aynı dakikada tetiklenir ama çalışma birkaç saniye oynar; dünkü tarama 24 saati
    # birkaç saniyeyle doldurmadığı için hedef atlanmasın diye seçimde bir saat pay bırakılır.
    rescan = timedelta(hours=settings.places_rescan_hours) - SCHEDULE_SLACK
    for seg in segments:
        if seg.get("active") is False:
            continue
        if seg["category"] in paused:
            notes.append(f"{segment_label(seg)}: kategori beklemede, atlandı")
            continue
        last = last_scans.get(segment_key(seg))
        days = PRIORITIES.get(seg.get("priority", "orta"), 2)
        interval = timedelta(days=days) - SCHEDULE_SLACK
        if last and (now - last < rescan or now - last < interval):
            notes.append(_not_due_note(seg, now - last, days))
            continue
        due.append((PRIORITIES.get(seg.get("priority", "orta"), 2), last or datetime.min, seg))
    due.sort(key=lambda t: (t[0], t[1]))
    return [seg for _, _, seg in due[:limit]], notes


# ---------------------------------------------------------------------------
# Web varlığı: Places'ın "web sitesi" alanı çoğu zaman Instagram adresidir
# ---------------------------------------------------------------------------

_TRACKING_PARAMS = ("utm_", "igshid", "igsh", "fbclid", "gclid", "si")


def clean_url(url: str) -> str:
    """İzleme eklerini (utm_*, igshid, fbclid…) atar; geçersizse olduğu gibi döner."""
    url = (url or "").strip()
    if not url:
        return ""
    try:
        parts = urlparse(url)
    except ValueError:
        return url
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not any(k.lower() == t or k.lower().startswith(t) for t in _TRACKING_PARAMS)]
    return urlunparse(parts._replace(query=urlencode(query), fragment=""))


def split_web_presence(url: str) -> tuple[str, str]:
    """(web sitesi, "@instagram") — Instagram adresi web sitesi sayılmaz."""
    url = clean_url(url)
    if not url:
        return "", ""
    handle = instagram_handle(url)
    if handle:
        return "", f"@{handle}"
    if "instagram.com" in url.lower():  # profil olmayan Instagram bağlantısı (gönderi vb.)
        return "", ""
    return url, ""


def web_presence(place: dict) -> tuple[str, str]:
    return split_web_presence(place.get("website") or "")


# ---------------------------------------------------------------------------
# Süzme ve puanlama
# ---------------------------------------------------------------------------

def _name_key(name: str, city: str) -> str:
    return f"{normalize_key(name)}|{normalize_key(city)}"


def looks_keyword_stuffed(name: str) -> bool:
    words = re.findall(r"[a-z0-9]+", normalize_key(name))
    if len(words) < 4:
        return False
    hits = sum(1 for w in words if w in _STUFFING_WORDS)
    return hits >= 3 and hits / len(words) >= 0.6


def inactive_reason(place: dict, phone_counts: dict[str, int]) -> Optional[str]:
    """Aktif görünmeyen ("bot gibi") kayıt mı? (tasarım §10 "Aktif olmayanı eleme"). Gerekçe ya da None."""
    status = place.get("business_status") or ""
    if status and status != "OPERATIONAL":
        return "kapalı görünüyor"
    if not place.get("phone_number") and not any(web_presence(place)):
        return "telefon, web sitesi ve Instagram yok"
    if not place.get("rating_count"):
        return "hiç değerlendirmesi yok"
    phone = normalize_phone(place.get("phone_number"))
    if looks_keyword_stuffed(place.get("business_name") or "") and phone and phone_counts.get(phone, 0) > 1:
        return "anahtar kelime yığını ad ve çoğaltılmış telefon"
    return None


def score_place(place: dict) -> tuple[int, list[str]]:
    """Açıklanabilir kural puanı ve gerekçeler (Türkçe)."""
    score = 0
    reasons: list[str] = []
    count = place.get("rating_count") or 0
    if 10 <= count <= 300:
        score += 3
        reasons.append("orta büyüklükte (değerlendirme sayısına göre)")
    elif 5 <= count < 10 or 300 < count <= 1000:
        score += 1
    if place.get("phone_number"):
        score += 2
        reasons.append("telefonu var")
    website, instagram = web_presence(place)
    if website:
        score += 1
        reasons.append("web sitesi var")
    elif instagram:
        score += 1
        reasons.append("Instagram'ı var")
    rating = place.get("rating")
    if rating is not None and rating >= 4.3:
        score += 1
        reasons.append(f"puanı yüksek ({rating:.1f})")
    return score, reasons


def _summary(place: dict, seg: dict, reasons: list[str]) -> str:
    bits = []
    if place.get("rating") is not None:
        bits.append(f"Puan {place['rating']:.1f} ({place.get('rating_count') or 0} değerlendirme)")
    bits.append("Telefon var" if place.get("phone_number") else "Telefon tespit edilmedi")
    website, instagram = web_presence(place)
    bits.append("Web sitesi var" if website else "Web sitesi tespit edilmedi")
    if instagram:
        bits.append(f"Instagram: {instagram}")
    why = f"hedef: {segment_label(seg)}"
    if reasons:
        why += "; " + ", ".join(reasons)
    return " · ".join(bits) + f". Neden önerildi: {why}."


def _evidence(place: dict) -> list[EvidenceIn]:
    """Places kaydı kaynak metindir; alıntılar bu metinde kodla aranır."""
    source_text = "\n".join(
        v for v in (place.get("business_name"), place.get("address"), place.get("phone_number"), clean_url(place.get("website") or "")) if v
    )
    url = place.get("maps_url") or f"https://www.google.com/maps/place/?q=place_id:{place['google_place_id']}"
    ev = [EvidenceIn(source_kind="places", quote=place["business_name"], field="isletme_adi",
                     source_text=source_text, source_url=url)]
    if place.get("address"):
        ev.append(EvidenceIn(source_kind="places", quote=place["address"], field="adres",
                             source_text=source_text, source_url=url))
    if place.get("phone_number"):
        ev.append(EvidenceIn(source_kind="places", quote=place["phone_number"], field="whatsapp",
                             source_text=source_text, source_url=url))
    return ev


def _payload(place: dict, seg: dict, score: int, reasons: list[str]) -> dict:
    website, instagram = web_presence(place)
    notes = ["Kaynak: Google Places (müşteri avcısı)"]
    if place.get("address"):
        notes.append(f"Adres: {place['address']}")
    if website:
        notes.append(f"Web: {website}")
    return {
        "isletme_adi": place["business_name"],
        "category": seg["category"],
        "sehir": seg["city"],
        "ilce": seg.get("district", ""),
        "whatsapp": place.get("phone_number") or "",
        "website": website,
        "instagram": instagram,
        "adres": place.get("address") or "",
        "notlar": "\n".join(notes),
        "google_place_id": place["google_place_id"],
        "latitude": place.get("latitude"),
        "longitude": place.get("longitude"),
        "google_rating": place.get("rating"),
        "google_rating_count": place.get("rating_count"),
        "segment": segment_label(seg),
        "score": score,
        "reasons": reasons,
    }


class _Seen:
    """CRM'deki lead'ler, bekleyen talepler ve bu çalışmada görülenler — tekrar önerilmez."""

    def __init__(self, db: Session, org_id: int):
        self.place_ids: set[str] = set(pending_request_place_ids(db, org_id))
        self.phones: set[str] = set()
        self.names: set[str] = set()
        for place_id, phone, name, city in db.query(Lead.google_place_id, Lead.whatsapp, Lead.isletme_adi, Lead.sehir).filter(
            Lead.user_id == org_id
        ):
            if place_id:
                self.place_ids.add(place_id)
            p = normalize_phone(phone)
            if p:
                self.phones.add(p)
            if name:
                self.names.add(_name_key(name, city or ""))

    def known(self, place: dict, city: str) -> bool:
        if place["google_place_id"] in self.place_ids:
            return True
        p = normalize_phone(place.get("phone_number"))
        if p and p in self.phones:
            return True
        return _name_key(place["business_name"], city) in self.names

    def add(self, place: dict, city: str) -> None:
        self.place_ids.add(place["google_place_id"])
        p = normalize_phone(place.get("phone_number"))
        if p:
            self.phones.add(p)
        self.names.add(_name_key(place["business_name"], city))


# ---------------------------------------------------------------------------
# Çalışma
# ---------------------------------------------------------------------------

def _search_segment(ctx: AgentContext, seg: dict) -> list[dict]:
    coords = resolve_city_coords(seg["city"], seg.get("district", ""), api_key=settings.google_places_api_key)
    if not coords:
        ctx.log(f"{segment_label(seg)}: şehir koordinatı bulunamadı, atlandı")
        return []
    cells = generate_grid_centers(coords[0], coords[1], SEARCH_RADIUS_M, settings.places_grid_cell_meters,
                                  QUERIES_PER_SEGMENT)
    query = build_text_query(seg["sector"], seg["city"], seg.get("district", ""))
    merged: dict[str, dict] = {}
    used = 0
    try:
        for center in cells:
            if not ctx.can_spend("places"):
                ctx.partial = True
                ctx.log("Bugünkü Places hakkı bitti")
                break
            places, _ = search_text(settings.google_places_api_key, text_query=query, center=center,
                                    radius_m=settings.places_grid_cell_meters, field_mask=AGENT_FIELD_MASK)
            ctx.spend("places")
            used += 1
            for p in places:
                if p.get("google_place_id") and p.get("business_name"):
                    merged[p["google_place_id"]] = p
    except DiscoveryError as exc:
        if used:
            increment_usage(ctx.db, ctx.org_id, used)
        if exc.status_code in (403, 429):
            raise ServiceAbort("places", str(exc)) from exc
        ctx.log(f"{segment_label(seg)}: Places hatası ({exc})")
        return list(merged.values())
    if used:
        increment_usage(ctx.db, ctx.org_id, used)
        record_scan(ctx.db, ctx.org_id, seg["city"], seg.get("district", ""), seg["sector"])
    ctx.log(f"{segment_label(seg)}: {used} sorgu, {len(merged)} işletme bulundu")
    return list(merged.values())


@register("lead_hunter")
def run(ctx: AgentContext) -> None:
    if not settings.google_places_api_key:
        raise ServiceAbort("places", "GOOGLE_PLACES_API_KEY yapılandırılmamış")
    segments = []
    for raw in ctx.config.get("segments") or []:
        try:
            segments.append(clean_segment(raw))
        except ValueError as exc:
            ctx.log(f"Geçersiz hedef atlandı: {exc}")
    if not segments:
        ctx.log("Hedef listesi boş; Ajanlar sekmesinden hedef ekleyin")
        return
    limit = ctx.config.get("daily_candidates") or DEFAULT_DAILY_CANDIDATES

    only = ctx.config.get("only_segment")
    if only:
        # Sahip "Şimdi tara" dedi: sıraya bakılmaz, yalnız bu hedef taranır (24 saat kuralını uç kontrol eder).
        chosen = [s for s in segments if segment_key(s) == only]
        notes = [] if chosen else ["Seçilen hedef listede yok"]
        ctx.log(f"Elle başlatıldı: {segment_label(chosen[0])}" if chosen else "Elle başlatıldı")
    else:
        chosen, notes = pick_segments(segments, _last_scans(ctx.db, ctx.org_id, segments),
                                      paused_category_ids(ctx.db, ctx.org_id), datetime.utcnow())
    for n in notes:
        ctx.log(n)
    if not chosen:
        ctx.log("Bugün sırası gelen hedef yok")
        return

    seen = _Seen(ctx.db, ctx.org_id)
    scored: list[tuple[int, int, dict, dict, list[str]]] = []
    dropped: dict[str, int] = {}
    for seg in chosen:
        places = _search_segment(ctx, seg)
        phone_counts: dict[str, int] = {}
        for p in places:
            ph = normalize_phone(p.get("phone_number"))
            if ph:
                phone_counts[ph] = phone_counts.get(ph, 0) + 1
        for p in places:
            if seen.known(p, seg["city"]):
                dropped["zaten listede"] = dropped.get("zaten listede", 0) + 1
                continue
            why_not = inactive_reason(p, phone_counts)
            if why_not:
                dropped[why_not] = dropped.get(why_not, 0) + 1
                continue
            seen.add(p, seg["city"])
            score, reasons = score_place(p)
            scored.append((score, p.get("rating_count") or 0, p, seg, reasons))
        if ctx.partial:
            break

    for reason, n in sorted(dropped.items()):
        ctx.log(f"Elenen: {n} işletme ({reason})")

    scored.sort(key=lambda t: (-t[0], -t[1], t[2]["business_name"]))
    # Daha önce önerilmiş olanlar sayılmadan en iyi `limit` aday; gelen kutusu en yeniyi üstte gösterdiği için
    # en iyisi en son yazılır.
    fresh = [t for t in scored if not finding_exists(ctx.db, ctx.org_id, "lead_hunter", f"place:{t[2]['google_place_id']}")]
    if ctx.run is not None:
        ctx.run.findings_skipped_duplicate = (ctx.run.findings_skipped_duplicate or 0) + len(scored) - len(fresh)
    created = 0
    for score, _, place, seg, reasons in reversed(fresh[:limit]):
        f = ctx.add_finding(
            finding_type="lead_candidate",
            title=place["business_name"],
            dedupe_key=f"place:{place['google_place_id']}",
            summary=_summary(place, seg, reasons),
            payload=_payload(place, seg, score, reasons),
            evidence=_evidence(place),
        )
        if f is not None:
            created += 1
    ctx.db.commit()
    ctx.log(f"{created} aday gelen kutusuna yazıldı")
