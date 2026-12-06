"""Lead zenginleştirme boru hattı: web sitesi / Instagram / randevu sistemi sinyallerini KAYNAKLI bulur.

Akış (tek lead): CRM'deki bilinenler → Tavily araması → Nemotron ile aday seçimi (yalnızca numara)
→ sayfayı güvenli getir → işletme eşleşmesini KODLA doğrula → deterministik sinyal ayıkla → alıntıları
KODLA doğrula → kaydet. Hiçbir şey kendiliğinden gönderilmez; bulunamayan şey "tespit edilmedi" olarak
yazılır (yokluk iddiası değildir).
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from agent import resolver as resolver_mod
from agent import signals as sg
from agent import tavily_client as tv
from agent.nvidia_client import chat as nvidia_chat
from agent.web_fetch import FetchError, FetchedPage, fetch_page
from category_pause import paused_category_ids
from config import settings
from database import CategoryModel, Lead, LeadEnrichment, LeadSignal

logger = logging.getLogger("behtech.agent")

STALE_AFTER = timedelta(minutes=30)
ABORT_CODES = {"tavily_auth_failed", "tavily_quota_exceeded", "tavily_not_configured"}


class EnrichmentAbort(Exception):
    """Toplu işi bütünüyle durduran hata (anahtar/kota): her lead için aynı hatayı tekrarlamamak için."""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


@dataclass
class Tools:
    search: Callable[..., Any] = tv.search
    fetch: Callable[..., FetchedPage] = fetch_page
    chat: Callable[..., Any] = nvidia_chat
    choose: Callable[..., resolver_mod.Choice] = resolver_mod.choose


@dataclass
class LeadResult:
    lead_id: int
    status: str
    signals: int = 0
    searches: int = 0
    pages: int = 0
    error: str | None = None


def _norm_handle(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return None
    handle = sg.instagram_handle(value if "instagram.com" in value else f"https://instagram.com/{value.lstrip('@')}")
    return handle


def _hit_quote(hit: tv.SearchHit, token_source: str) -> str | None:
    """Arama sonucunun başlık/özetinden, işletme adı geçen bir alıntı (kaynakta GERÇEKTEN geçen)."""
    blob = " ".join(f"{hit.title}. {hit.content}".split())
    tokens = sg.distinctive_tokens(token_source) or [token_source]
    for token in tokens:
        quote = sg.snippet(blob, token, 120)
        if quote and sg.fold(quote) in sg.fold(blob):
            return quote
    return None


def _platform_name(url: str) -> str | None:
    host_path = sg.fold(urlparse(url).netloc + urlparse(url).path)
    for needle, name in sg.BOOKING_PLATFORMS.items():
        if needle in host_path:
            return name
    return None


def _same_host(a: str, b: str) -> bool:
    return urlparse(a).netloc.lower().removeprefix("www.") == urlparse(b).netloc.lower().removeprefix("www.")


def _get_or_create(db: Session, org_id: int, lead_id: int) -> LeadEnrichment:
    row = db.query(LeadEnrichment).filter(LeadEnrichment.user_id == org_id, LeadEnrichment.lead_id == lead_id).first()
    if not row:
        row = LeadEnrichment(user_id=org_id, lead_id=lead_id, status="pending")
        db.add(row)
        db.flush()
    return row


def _persist(db: Session, org_id: int, lead_id: int, drafts: list[sg.SignalDraft], run_id: int | None) -> int:
    now = datetime.utcnow()
    db.query(LeadSignal).filter(
        LeadSignal.user_id == org_id, LeadSignal.lead_id == lead_id, LeadSignal.superseded_at.is_(None)
    ).update({"superseded_at": now}, synchronize_session=False)
    for d in drafts:
        db.add(
            LeadSignal(
                user_id=org_id,
                lead_id=lead_id,
                signal_type=d.signal_type,
                value=d.value,
                confidence=d.confidence,
                source_kind=d.source_kind,
                source_url=d.source_url,
                quote=(d.quote or None) and d.quote[:400],
                ai_run_id=run_id,
                created_at=now,
            )
        )
    return len(drafts)


def enrich_lead(
    db: Session,
    *,
    org_id: int,
    requested_by: int | None,
    lead: Lead,
    tools: Tools | None = None,
) -> LeadResult:
    tools = tools or Tools()
    enr = _get_or_create(db, org_id, lead.id)
    enr.status = "running"
    enr.attempts = (enr.attempts or 0) + 1
    enr.started_at = datetime.utcnow()
    enr.last_error = None
    db.commit()

    name = (lead.isletme_adi or "").strip()
    city = (lead.sehir or "").strip()
    phone = lead.whatsapp or ""
    drafts: list[sg.SignalDraft] = []
    searches = pages = 0
    last_error: str | None = None
    run_id: int | None = None

    try:
        # 1) CRM'de zaten bilinenler
        crm_handle = _norm_handle(lead.instagram or "")
        if crm_handle:
            drafts.append(sg.SignalDraft(sg.INSTAGRAM, f"@{crm_handle}", sg.VERIFIED, "crm", None, "CRM kaydındaki Instagram alanı"))
        if sg.digits(phone):
            drafts.append(sg.SignalDraft(sg.PHONE, sg.digits(phone), sg.VERIFIED, "crm", None, "CRM kaydındaki telefon alanı"))

        # 2) Web araması
        hits: list[tv.SearchHit] = []
        queries = [f"{name} {city} randevu"]
        for index, query in enumerate(queries):
            try:
                response = tools.search(db, org_id=org_id, requested_by=requested_by, query=query, max_results=6, purpose="agent_search")
            except tv.TavilyNotConfiguredError:
                raise EnrichmentAbort("tavily_not_configured") from None
            except tv.TavilyError as exc:
                if exc.code in ABORT_CODES:
                    raise EnrichmentAbort(exc.code, str(exc)) from None
                last_error = exc.code
                continue
            searches += response.credits
            hits.extend(h for h in response.hits if h.url not in {x.url for x in hits})
            # Instagram bilinmiyorsa ve sonuçlarda yoksa ikinci (Instagram odaklı) arama
            if index == 0 and not crm_handle and not any(sg.instagram_handle(h.url) for h in hits):
                queries.append(f"{name} {city} instagram")

        # 3) Aday seçimi (yalnızca numara; kodla doğrulanacak)
        choice = tools.choose(db, org_id=org_id, requested_by=requested_by, business_name=name, city=city, hits=hits, chat_fn=tools.chat)
        run_id = choice.run_id

        # 4) Arama sonuçlarındaki randevu platformu kayıtları (ör. Booksy işletme sayfası)
        for hit in hits:
            platform = _platform_name(hit.url)
            if platform and resolver_mod.hit_mentions_business(hit, name) and not sg.city_conflict(f"{hit.title} {hit.url} {hit.content}", city):
                quote = _hit_quote(hit, name)
                if quote:
                    drafts.append(sg.SignalDraft(sg.BOOKING_SYSTEM, platform, sg.INFERRED, "search_result", hit.url, quote))
                    break

        # 5) Web sitesini getir, işletme eşleşmesini ve alıntıları KODLA doğrula
        fetched: list[FetchedPage] = []
        website_verified = False
        if choice.website_url:
            to_fetch = [choice.website_url]
            while to_fetch and len(fetched) < settings.enrichment_max_pages_per_lead:
                url = to_fetch.pop(0)
                try:
                    page = tools.fetch(url)
                except FetchError as exc:
                    last_error = f"fetch_{exc.code}"
                    continue
                pages += 1
                ok, reason, match_quote = sg.page_matches_business(page, name, phone)
                if ok and not website_verified and reason != "phone" and not sg.site_looks_own(page.url, page.title, name):
                    ok = False  # işletme adı geçiyor ama kendi sitesi değil (dizin/rehber)
                if ok and not website_verified and reason != "phone" and sg.phone_conflict(page, phone):
                    ok = False  # sayfadaki telefonlar lead'in telefonuyla uyuşmuyor
                if not ok:
                    last_error = "page_mismatch"
                    break  # başka bir işletmenin sayfası: hiçbir sinyal alınmaz
                fetched.append(page)
                if not website_verified:
                    website_verified = True
                    drafts.append(sg.SignalDraft(sg.WEBSITE, page.url, sg.VERIFIED, "web_page", page.url, match_quote))
                page_drafts = [d for d in sg.extract_signals(page) if sg.quote_supported(d, page)]
                drafts.extend(page_drafts)
                # Aynı sitedeki bir randevu sayfasını da oku (sınır dahilinde)
                booking_link = next((d for d in page_drafts if d.signal_type == sg.BOOKING_LINK and d.quote), None)
                if booking_link and _same_host(booking_link.quote, page.url) and booking_link.quote != page.url:
                    to_fetch.append(booking_link.quote)

        # 6) Instagram: sitede doğrulanmadıysa arama sonucundan (çıkarım) — alıntı sonuçta GERÇEKTEN geçmeli
        has_ig = any(d.signal_type == sg.INSTAGRAM for d in drafts)
        if not has_ig and choice.instagram_url:
            handle = sg.instagram_handle(choice.instagram_url)
            hit = next((h for h in hits if h.url == choice.instagram_url), None)
            quote = _hit_quote(hit, name) if hit else None
            if hit and sg.city_conflict(f"{hit.title} {hit.content}", city):
                quote = None  # başka şehirdeki aynı adlı işletme
            if handle and quote:
                drafts.append(sg.SignalDraft(sg.INSTAGRAM, f"@{handle}", sg.INFERRED, "search_result", hit.url, quote))

        # 7) Bulunamayanlar: "tespit edilmedi" (yokluk iddiası değil, ne kadar arandığı alıntıda yazar)
        scope = f"{pages} sayfa okundu, {searches} web araması yapıldı"
        booking_types = {sg.BOOKING_SYSTEM, sg.BOOKING_LINK, "booking_method"}
        if not any(d.signal_type in booking_types for d in drafts):
            drafts.append(sg.SignalDraft(sg.BOOKING_SYSTEM, "tespit edilmedi", sg.NOT_FOUND, "agent", choice.website_url, scope))
        if not website_verified:
            drafts.append(sg.SignalDraft(sg.WEBSITE, "tespit edilmedi", sg.NOT_FOUND, "agent", None, f"{searches} web araması yapıldı"))
        if not any(d.signal_type == sg.INSTAGRAM for d in drafts):
            drafts.append(sg.SignalDraft(sg.INSTAGRAM, "tespit edilmedi", sg.NOT_FOUND, "agent", None, f"{searches} web araması yapıldı"))

        count = _persist(db, org_id, lead.id, drafts, run_id)
        enr.status = "done"
        enr.searches_used = (enr.searches_used or 0) + searches
        enr.pages_fetched = (enr.pages_fetched or 0) + pages
        enr.signals_found = sum(1 for d in drafts if d.confidence != sg.NOT_FOUND)
        enr.last_error = last_error
        enr.finished_at = datetime.utcnow()
        db.commit()
        return LeadResult(lead.id, "done", signals=enr.signals_found, searches=searches, pages=pages, error=last_error)
    except EnrichmentAbort:
        db.rollback()
        enr = _get_or_create(db, org_id, lead.id)
        enr.status = "failed"
        enr.last_error = "aborted"
        enr.finished_at = datetime.utcnow()
        db.commit()
        raise
    except Exception as exc:  # noqa: BLE001 — tek lead hatası tüm işi durdurmasın
        db.rollback()
        logger.warning("enrich_lead failed lead=%s error=%s", lead.id, type(exc).__name__)
        enr = _get_or_create(db, org_id, lead.id)
        enr.status = "failed"
        enr.last_error = f"error_{type(exc).__name__}"[:80]
        enr.finished_at = datetime.utcnow()
        db.commit()
        return LeadResult(lead.id, "failed", searches=searches, pages=pages, error=enr.last_error)


# --- toplu çalıştırma ---


def eligible_query(
    db: Session,
    org_id: int,
    *,
    category: str | None = None,
    city: str | None = None,
    include_done: bool = False,
):
    """Taranabilir lead'ler: "Yeni" durumda, beklemede olmayan kategori, (isteğe bağlı) daha önce tamamlanmamış."""
    query = db.query(Lead).filter(Lead.user_id == org_id, Lead.durum == "Yeni")
    paused = paused_category_ids(db, org_id)
    if paused:
        query = query.filter(~Lead.category.in_(paused))
    if category:
        query = query.filter(Lead.category == category)
    if city:
        query = query.filter(Lead.sehir == city)
    if not include_done:
        done = db.query(LeadEnrichment.lead_id).filter(LeadEnrichment.user_id == org_id, LeadEnrichment.status == "done")
        query = query.filter(~Lead.id.in_(done))
    return query


def select_leads(
    db: Session,
    org_id: int,
    *,
    category: str | None = None,
    city: str | None = None,
    limit: int = 50,
    lead_ids: list[int] | None = None,
    include_done: bool = False,
) -> list[Lead]:
    """Zenginleştirilecek lead'ler. Açık `lead_ids` verilirse durum/kategori şartı aranmaz (tek lead taraması)."""
    if lead_ids:
        query = db.query(Lead).filter(Lead.user_id == org_id, Lead.id.in_(lead_ids))
        if not include_done:
            done = db.query(LeadEnrichment.lead_id).filter(LeadEnrichment.user_id == org_id, LeadEnrichment.status == "done")
            query = query.filter(~Lead.id.in_(done))
    else:
        query = eligible_query(db, org_id, category=category, city=city, include_done=include_done)
    return query.order_by(Lead.id.asc()).limit(max(1, min(limit, 200))).all()


def eligibility_preview(db: Session, org_id: int, *, category: str | None = None, city: str | None = None) -> dict:
    """Seçili filtrelerle kaç lead taranacağı + kategori/şehir seçenekleri (her biri kendi sayısıyla)."""
    from sqlalchemy import func

    total = eligible_query(db, org_id, category=category, city=city).count()

    by_category = (
        eligible_query(db, org_id, city=city)
        .with_entities(Lead.category, func.count(Lead.id))
        .group_by(Lead.category)
        .all()
    )
    by_city = (
        eligible_query(db, org_id, category=category)
        .with_entities(Lead.sehir, func.count(Lead.id))
        .group_by(Lead.sehir)
        .order_by(func.count(Lead.id).desc())
        .limit(60)
        .all()
    )
    labels = {c.id: (c.label, bool(getattr(c, "paused", False))) for c in db.query(CategoryModel).filter(CategoryModel.user_id == org_id)}
    paused_ids = [cid for cid, (_, is_paused) in labels.items() if is_paused]
    paused_skipped = 0
    if paused_ids:
        done = db.query(LeadEnrichment.lead_id).filter(LeadEnrichment.user_id == org_id, LeadEnrichment.status == "done")
        paused_skipped = (
            db.query(Lead)
            .filter(Lead.user_id == org_id, Lead.durum == "Yeni", Lead.category.in_(paused_ids), ~Lead.id.in_(done))
            .count()
        )
    counts = {cid: n for cid, n in by_category}
    categories = [
        {"id": cid, "label": label, "paused": is_paused, "eligible": int(counts.get(cid, 0))}
        for cid, (label, is_paused) in labels.items()
    ]
    categories.sort(key=lambda c: (c["paused"], -c["eligible"], c["label"]))
    return {
        "eligible": int(total),
        "paused_skipped": int(paused_skipped),
        "categories": categories,
        "cities": [{"value": name, "count": int(n)} for name, n in by_city if (name or "").strip()],
    }


def expire_stale(db: Session, org_id: int) -> None:
    cutoff = datetime.utcnow() - STALE_AFTER
    db.query(LeadEnrichment).filter(
        LeadEnrichment.user_id == org_id,
        LeadEnrichment.status.in_(("pending", "running")),
        LeadEnrichment.updated_at < cutoff,
    ).update({"status": "failed", "last_error": "stale"}, synchronize_session=False)
    db.commit()


def batch_in_progress(db: Session, org_id: int) -> bool:
    expire_stale(db, org_id)
    return (
        db.query(LeadEnrichment.id)
        .filter(LeadEnrichment.user_id == org_id, LeadEnrichment.status.in_(("pending", "running")))
        .first()
        is not None
    )


def queue_batch(db: Session, org_id: int, leads: list[Lead]) -> str:
    batch_id = uuid.uuid4().hex[:12]
    for lead in leads:
        row = _get_or_create(db, org_id, lead.id)
        row.status = "pending"
        row.batch_id = batch_id
        row.last_error = None
    db.commit()
    return batch_id


def run_batch(
    db: Session,
    *,
    org_id: int,
    requested_by: int | None,
    batch_id: str,
    tools: Tools | None = None,
) -> dict[str, int | str | None]:
    """Sıradaki (pending) lead'leri sırayla işler. Anahtar/kota hatasında kalanları durdurur."""
    results = {"done": 0, "failed": 0, "aborted": None}
    rows = (
        db.query(LeadEnrichment)
        .filter(LeadEnrichment.user_id == org_id, LeadEnrichment.batch_id == batch_id, LeadEnrichment.status == "pending")
        .order_by(LeadEnrichment.lead_id.asc())
        .all()
    )
    lead_ids = [r.lead_id for r in rows]
    for position, lead_id in enumerate(lead_ids):
        lead = db.query(Lead).filter(Lead.id == lead_id, Lead.user_id == org_id).first()
        if not lead:
            continue
        try:
            outcome = enrich_lead(db, org_id=org_id, requested_by=requested_by, lead=lead, tools=tools)
        except EnrichmentAbort as exc:
            results["aborted"] = exc.code
            remaining = lead_ids[position + 1 :]
            if remaining:
                db.query(LeadEnrichment).filter(
                    LeadEnrichment.user_id == org_id, LeadEnrichment.lead_id.in_(remaining), LeadEnrichment.batch_id == batch_id
                ).update({"status": "failed", "last_error": exc.code}, synchronize_session=False)
                db.commit()
            results["failed"] += 1 + len(remaining)
            return results
        results["done" if outcome.status == "done" else "failed"] += 1
    return results
