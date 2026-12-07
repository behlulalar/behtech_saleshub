"""DE-6.2 — org-scoped READ-ONLY CRM tools for Sales Assistant.

organization_id always comes from authenticated context (never from LLM args).
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai.snapshots.sanitize import sanitize_text
from config import settings
from database import CategoryModel, Lead, LeadActivity
from intelligence.analytics_engine import compute_kpis
from intelligence.diagnosis.engine import compute_diagnoses
from intelligence.diagnosis.evidence import get_reliable_offer_given_dates


class CrmToolError(ValueError):
    """Safe tool-level error (mapped to not_found / invalid_args)."""


_WS = re.compile(r"\s+")


def _clamp_limit(value: Any, *, default: int, lo: int = 1, hi: int = 25) -> int:
    try:
        n = int(value if value is not None else default)
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def _category_label(db: Session, org_id: int, category_id: str) -> str:
    cat = (
        db.query(CategoryModel)
        .filter(CategoryModel.user_id == org_id, CategoryModel.id == category_id)
        .first()
    )
    return cat.label if cat else (category_id or "")


def _lead_for_org(db: Session, org_id: int, lead_id: int) -> Lead | None:
    if lead_id <= 0:
        return None
    return db.query(Lead).filter(Lead.id == lead_id, Lead.user_id == org_id).first()


def _tokens(query: str) -> list[str]:
    parts = [p for p in _WS.split((query or "").strip()) if p]
    # Keep longer tokens first; drop ultra-short noise except digits
    out: list[str] = []
    for p in parts:
        if len(p) >= 2 or p.isdigit():
            out.append(p)
    return out[:8]


def resolve_category_ids(db: Session, org_id: int, needle: str) -> list[str]:
    """Kategori kimliği veya etiketi (Türkçe katlamalı, ekli biçimler dahil: "berberlerde" → Berberler)."""
    from agent.signals import fold

    n = fold(needle).strip()
    if not n:
        return []
    cats = db.query(CategoryModel).filter(CategoryModel.user_id == org_id).all()
    exact = [c.id for c in cats if n in (fold(c.id), fold(c.label))]
    if exact:
        return exact
    out = []
    for c in cats:
        for v in (fold(c.id).replace("-", " "), fold(c.label)):
            stem = v[: max(4, len(v) - 3)]
            if v in n or n in v or n.startswith(stem) or v.startswith(n[: max(4, len(n) - 3)]):
                out.append(c.id)
                break
    return out


def search_leads(
    db: Session,
    org_id: int,
    *,
    query: str = "",
    limit: int = 10,
    city: str | None = None,
    category: str | None = None,
    status: str | None = None,
) -> dict:
    """İsimle arama veya filtreyle (kategori/şehir/durum) LİSTELEME. Sorgu boşsa filtreye uyan kayıtlar listelenir."""
    from ai.lead_match import match_leads_by_name

    limit = _clamp_limit(limit, default=10, hi=20)
    q = (query or "").strip()
    has_filter = any(str(v or "").strip() for v in (city, category, status))
    if not q and not has_filter:
        return {"leads": [], "count": 0, "query": q}

    filters = [Lead.user_id == org_id]
    if city and str(city).strip():
        filters.append(Lead.sehir.ilike(f"%{str(city).strip()}%"))
    if category and str(category).strip():
        ids = resolve_category_ids(db, org_id, str(category))
        if not ids:
            labels = [c.label for c in db.query(CategoryModel).filter(CategoryModel.user_id == org_id)]
            return {
                "leads": [], "count": 0, "total": 0, "query": q,
                "no_match_hint": {"message": f"'{category}' adlı kategori yok.", "valid_categories": labels},
            }
        filters.append(Lead.category.in_(ids))
    if status and str(status).strip():
        filters.append(Lead.durum.ilike(f"%{str(status).strip()}%"))

    base = db.query(Lead).filter(*filters)
    order = (Lead.intelligence_score.desc().nullslast(), Lead.id.desc())
    fuzzy = False
    total: int | None = None
    if not q:
        total = base.count()
        rows = base.order_by(*order).limit(limit).all()
    else:
        tokens = _tokens(q)
        phrase = f"%{q}%"
        rows = base.filter(or_(Lead.isletme_adi.ilike(phrase), Lead.sehir.ilike(phrase))).order_by(*order).limit(limit).all()
        if not rows and tokens:
            token_q = base
            for tok in tokens:
                like = f"%{tok}%"
                token_q = token_q.filter(
                    or_(Lead.isletme_adi.ilike(like), Lead.sehir.ilike(like), Lead.category.ilike(like), Lead.durum.ilike(like))
                )
            rows = token_q.order_by(*order).limit(limit).all()
        if not rows:
            allowed = {r.id for r in base.with_entities(Lead.id).all()} if has_filter else None
            rows = [l for l in match_leads_by_name(db, org_id, q, limit=limit) if allowed is None or l.id in allowed]
            fuzzy = bool(rows)

    leads = [
        {
            "lead_id": row.id,
            "business_name": row.isletme_adi,
            "city": row.sehir or "",
            "category": _category_label(db, org_id, row.category),
            "status": row.durum or "",
            "priority": row.oncelik or "",
            "score": row.intelligence_score,
        }
        for row in rows
    ]
    ambiguous = bool(q) and len(leads) > 1
    out = {
        "leads": leads,
        "count": len(leads),
        "query": q,
        "ambiguous": ambiguous,
        "clarification_hint": (
            "Birden fazla eşleşme var. Kullanıcıya işletme adı + şehir ile netleştirme sorun; "
            "tek lead seçmeden kesin teklif/aktivite iddiasında bulunmayın."
            if ambiguous
            else None
        ),
    }
    if total is not None:
        out["total"] = total
        out["note"] = f"Filtreye uyan toplam {total} kayıt; listede en fazla {limit} tanesi var."
    if fuzzy:
        out["approximate_match"] = True
        out["note"] = "Ad birebir eşleşmedi; yazıma en yakın kayıt(lar). Kullanıcıya hangi kayıt olduğunu adıyla söyle."
    return out


def get_lead(db: Session, org_id: int, *, lead_id: int) -> dict:
    lead = _lead_for_org(db, org_id, int(lead_id))
    if not lead:
        raise CrmToolError("not_found")

    include_pii = bool(settings.ai_include_pii)
    notes = (lead.notlar or "").strip()
    if notes and not settings.ai_include_notes:
        notes = ""
    elif notes:
        notes = sanitize_text(notes[:500], include_pii=include_pii)

    return {
        "lead_id": lead.id,
        "business_name": lead.isletme_adi,
        "city": lead.sehir or "",
        "category": _category_label(db, org_id, lead.category),
        "status": lead.durum or "",
        "priority": lead.oncelik or "",
        "score": lead.intelligence_score,
        "offer_text": (lead.teklif or "").strip() or None,
        "sales_amount": float(lead.satis_tutari or 0) or None,
        "sales_date": (lead.satis_tarihi or "").strip() or None,
        "demo_sent": bool(lead.demo_gonderildi),
        "demo_date": (lead.demo_tarihi or "").strip() or None,
        "meeting_date": (lead.gorusme_tarihi or "").strip() or None,
        "meeting_time": (lead.gorusme_saati or "").strip() or None,
        "result": (lead.sonuc or "").strip() or None,
        "notes": notes or None,
        "contact_name": (
            sanitize_text(lead.yetkili or "", include_pii=include_pii) if include_pii else None
        ),
    }


def get_lead_offer(db: Session, org_id: int, *, lead_id: int) -> dict:
    lead = _lead_for_org(db, org_id, int(lead_id))
    if not lead:
        raise CrmToolError("not_found")

    offer_dates = get_reliable_offer_given_dates(db, org_id, [lead.id])
    offer_date = offer_dates.get(lead.id)

    activities = (
        db.query(LeadActivity)
        .filter(
            LeadActivity.user_id == org_id,
            LeadActivity.lead_id == lead.id,
            LeadActivity.activity_type == "teklif_verildi",
        )
        .order_by(LeadActivity.activity_date.desc())
        .limit(5)
        .all()
    )
    latest = activities[0] if activities else None
    offer_text = (lead.teklif or "").strip() or None
    if not offer_text and latest and (latest.description or "").strip():
        offer_text = (latest.description or "").strip()[:255]

    sales_amount = float(lead.satis_tutari or 0)
    return {
        "lead_id": lead.id,
        "business_name": lead.isletme_adi,
        "status": lead.durum or "",
        "offer_text": offer_text,
        "offer_amount": None,  # no dedicated numeric offer field on Lead
        "offer_date": offer_date.isoformat() if offer_date else (
            latest.activity_date.date().isoformat() if latest and latest.activity_date else None
        ),
        "offer_activity_count": len(activities),
        "latest_offer_activity": (
            {
                "activity_type": latest.activity_type,
                "activity_date": latest.activity_date.isoformat() if latest.activity_date else None,
                "description": (latest.description or "").strip()[:300] or None,
                "title": (latest.title or "").strip() or None,
            }
            if latest
            else None
        ),
        "sales_amount": sales_amount if sales_amount > 0 else None,
        "sales_date": (lead.satis_tarihi or "").strip() or None,
    }


def get_lead_activities(
    db: Session,
    org_id: int,
    *,
    lead_id: int,
    limit: int = 10,
) -> dict:
    lead = _lead_for_org(db, org_id, int(lead_id))
    if not lead:
        raise CrmToolError("not_found")
    limit = _clamp_limit(limit, default=10, hi=30)
    include_pii = bool(settings.ai_include_pii)
    rows = (
        db.query(LeadActivity)
        .filter(LeadActivity.user_id == org_id, LeadActivity.lead_id == lead.id)
        .order_by(LeadActivity.activity_date.desc(), LeadActivity.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "lead_id": lead.id,
        "business_name": lead.isletme_adi,
        "activities": [
            {
                "activity_type": row.activity_type,
                "activity_date": row.activity_date.isoformat() if row.activity_date else None,
                "title": (row.title or "").strip() or None,
                "description": sanitize_text(
                    (row.description or "")[:300],
                    include_pii=include_pii,
                )
                or None,
            }
            for row in rows
        ],
        "count": len(rows),
    }


def get_sales_metrics(
    db: Session,
    org_id: int,
    *,
    period: str = "month",
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """Aggregate KPIs via existing report engine (no invented sales semantics)."""
    _ = start_date, end_date  # reserved; period drives compute_kpis today
    period_norm = (period or "month").strip().lower()
    if period_norm in ("month", "monthly"):
        period_type = "monthly"
    elif period_norm in ("week", "weekly"):
        period_type = "weekly"
    elif period_norm in ("day", "daily"):
        period_type = "daily"
    elif period_norm in ("quarter", "year"):
        # Report engine has no quarter/year; approximate with monthly current window + note.
        period_type = "monthly"
    else:
        period_type = "monthly"

    bundle = compute_kpis(db, org_id, period_type=period_type, include_revenue=True)
    period_block = bundle.get("period") or {}
    return {
        "period": period_norm,
        "period_type": period_type,
        "label": period_block.get("label"),
        "start": period_block.get("start"),
        "end": period_block.get("end"),
        "total_new_leads": period_block.get("yeni_kayit"),
        "won_count": period_block.get("yeni_musteri"),
        "sales_count": period_block.get("satis_sayisi"),
        "total_sales_amount": period_block.get("toplam_gelir"),
        "conversion_rate": period_block.get("satis_donusum_orani")
        or period_block.get("donusum_orani"),
        "previous_period": period_block.get("previous"),
        "note": (
            "quarter/year requested; returning current monthly report window"
            if period_norm in ("quarter", "year")
            else None
        ),
    }


def get_followup_candidates(
    db: Session,
    org_id: int,
    *,
    limit: int = 10,
) -> dict:
    """Reuse DE diagnosis follow-up output (no new idle algorithm)."""
    limit = _clamp_limit(limit, default=10, hi=25)
    result = compute_diagnoses(db, org_id, period_type="monthly", diagnosis_type="follow_up")
    items = result.get("items") or []

    def _id(item: Any) -> str | None:
        if isinstance(item, dict):
            return item.get("diagnosis_id")
        return getattr(item, "diagnosis_id", None)

    def _get(item: Any, key: str, default=None):
        if isinstance(item, dict):
            return item.get(key, default)
        return getattr(item, key, default)

    follow = next((x for x in items if _id(x) == "follow_up_idle_leads"), None)
    if follow is None and items:
        follow = items[0]
    if follow is None:
        return {"candidates": [], "count": 0, "diagnosis_id": None}

    top = list(_get(follow, "top_priority_leads") or [])[:limit]
    candidates = []
    for row in top:
        candidates.append(
            {
                "lead_id": row.get("lead_id"),
                "business_name": row.get("lead_name") or row.get("isletme_adi") or "",
                "status": row.get("durum") or "",
                "priority": row.get("priority") or "",
                "score": row.get("diagnosis_priority_score") or row.get("existing_lead_score"),
                "idle_days": row.get("idle_days"),
                "reason": ",".join(row.get("reason_codes") or []) or row.get("reason"),
            }
        )
    return {
        "diagnosis_id": _id(follow),
        "severity": _get(follow, "severity"),
        "title": _get(follow, "title"),
        "candidates": candidates,
        "count": len(candidates),
    }


def get_diagnoses(
    db: Session,
    org_id: int,
    *,
    severity: str | None = None,
    diagnosis_type: str | None = None,
    limit: int = 10,
) -> dict:
    limit = _clamp_limit(limit, default=10, hi=20)
    dtype = (diagnosis_type or "").strip() or None
    if dtype and dtype not in ("follow_up", "offer", "funnel_drop"):
        dtype = None
    result = compute_diagnoses(
        db,
        org_id,
        period_type="monthly",
        severity=severity,
        diagnosis_type=dtype,
    )
    items = result.get("items") or []
    out = []
    for item in items[:limit]:
        if isinstance(item, dict):
            out.append(
                {
                    "diagnosis_id": item.get("diagnosis_id"),
                    "type": item.get("type"),
                    "severity": item.get("severity"),
                    "title": item.get("title"),
                    "metric": item.get("metric"),
                    "current_value": item.get("current_value"),
                    "affected_lead_count": item.get("affected_lead_count"),
                    "description": (item.get("description") or "")[:400],
                }
            )
        else:
            out.append(
                {
                    "diagnosis_id": item.diagnosis_id,
                    "type": item.type,
                    "severity": item.severity,
                    "title": item.title,
                    "metric": item.metric,
                    "current_value": item.current_value,
                    "affected_lead_count": item.affected_lead_count,
                    "description": (item.description or "")[:400],
                }
            )
    return {"diagnoses": out, "count": len(out), "diagnosis_type": dtype}


def get_diagnosis(db: Session, org_id: int, *, diagnosis_id: str) -> dict:
    did = (diagnosis_id or "").strip()
    if not did:
        raise CrmToolError("invalid_diagnosis_id")
    result = compute_diagnoses(db, org_id, period_type="monthly")
    items = result.get("items") or []

    def _id(item: Any) -> str | None:
        if isinstance(item, dict):
            return item.get("diagnosis_id")
        return getattr(item, "diagnosis_id", None)

    match = next((x for x in items if _id(x) == did), None)
    if match is None:
        raise CrmToolError("not_found")

    if isinstance(match, dict):
        top = list(match.get("top_priority_leads") or [])[:8]
        return {
            "diagnosis_id": match.get("diagnosis_id"),
            "type": match.get("type"),
            "severity": match.get("severity"),
            "title": match.get("title"),
            "description": match.get("description"),
            "metric": match.get("metric"),
            "current_value": match.get("current_value"),
            "affected_lead_count": match.get("affected_lead_count"),
            "top_leads": [
                {
                    "lead_id": r.get("lead_id"),
                    "business_name": r.get("lead_name") or "",
                    "status": r.get("durum") or "",
                    "priority": r.get("priority") or "",
                    "idle_days": r.get("idle_days"),
                    "score": r.get("diagnosis_priority_score"),
                }
                for r in top
            ],
        }

    top = list(getattr(match, "top_priority_leads", None) or [])[:8]
    return {
        "diagnosis_id": match.diagnosis_id,
        "type": match.type,
        "severity": match.severity,
        "title": match.title,
        "description": match.description,
        "metric": match.metric,
        "current_value": match.current_value,
        "affected_lead_count": match.affected_lead_count,
        "top_leads": [
            {
                "lead_id": r.get("lead_id"),
                "business_name": r.get("lead_name") or "",
                "status": r.get("durum") or "",
                "priority": r.get("priority") or "",
                "idle_days": r.get("idle_days"),
                "score": r.get("diagnosis_priority_score"),
            }
            for r in top
        ],
    }


CLOSED_STATUSES = frozenset({"Olumsuz", "Müşteri"})
"""Kapanmış durumlar: günlük özette ve bekleyen tekliflerde önerilmez."""


def lead_has_pending_offer_signal(lead: Lead) -> bool:
    """
    Shared pending-offer predicate for get_pending_offers + get_daily_sales_brief.

    Pending when not sold AND (offer text present OR durum in Teklif Verildi).
    Demo Gönderildi counts when Lead.teklif is populated (offer recorded).
    """
    from intelligence.diagnosis.constants import PENDING_OFFER_STATUS

    sold = float(lead.satis_tutari or 0) > 0
    if sold:
        return False
    # Kapanmış kayıt (reddetti ya da zaten müşteri) teklif yazısı dursa da bekleyen teklif değildir.
    if (lead.durum or "") in CLOSED_STATUSES:
        return False
    if bool((lead.teklif or "").strip()):
        return True
    return (lead.durum or "") in PENDING_OFFER_STATUS


def get_pending_offers(
    db: Session,
    org_id: int,
    *,
    limit: int = 10,
    min_age_days: int = 0,
) -> dict:
    """
    DE-6.4 — leads with an offer signal that have not converted to a sale.

    READ-ONLY. Uses CRM lead fields + reliable teklif_verildi dates (no mutation).
    Same predicate as get_daily_sales_brief pending section (via lead_has_pending_offer_signal).
    """
    from datetime import date as date_cls

    from app_timezone import local_today

    limit = _clamp_limit(limit, default=10, hi=25)
    try:
        min_age = max(0, int(min_age_days or 0))
    except (TypeError, ValueError):
        min_age = 0

    leads = db.query(Lead).filter(Lead.user_id == org_id).all()
    candidates: list[Lead] = []
    for lead in leads:
        if not lead_has_pending_offer_signal(lead):
            continue
        candidates.append(lead)

    offer_dates = get_reliable_offer_given_dates(db, org_id, [l.id for l in candidates])
    today = local_today()
    rows: list[dict] = []
    for lead in candidates:
        ref = offer_dates.get(lead.id)
        age_days = (today - ref).days if isinstance(ref, date_cls) else None
        if age_days is not None and age_days < min_age:
            continue
        rows.append(
            {
                "lead_id": lead.id,
                "business_name": lead.isletme_adi,
                "city": lead.sehir or "",
                "status": lead.durum or "",
                "offer_text": (lead.teklif or "").strip() or None,
                "offer_date": ref.isoformat() if ref else None,
                "offer_age_days": age_days,
                "priority": lead.oncelik or "",
                "score": lead.intelligence_score,
            }
        )

    rows.sort(
        key=lambda r: (
            -(r["offer_age_days"] if r["offer_age_days"] is not None else -1),
            -(r["score"] or 0),
        )
    )
    items = rows[:limit]
    return {
        "offers": items,
        "count": len(items),
        "total_matching": len(rows),
        "min_age_days": min_age,
        "note": (
            "Teklif kaydı olan ve satış tutarı olmayan leadler. "
            "Kapanmama nedeni bu listede yoktur; yalnızca CRM teklif/satış alanları."
        ),
    }


_SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


def get_daily_sales_brief(
    db: Session,
    org_id: int,
    *,
    limit: int = 8,
) -> dict:
    """
    DE-6.6 — compact daily sales brief from existing READ-ONLY tools.

    Deterministic priority (no ML / no invented scores):
    1) high-severity diagnosis top leads
    2) follow-up candidates by idle_days / diagnosis score
    3) pending offers by offer_age_days
    """
    limit = _clamp_limit(limit, default=8, hi=15)

    follow = get_followup_candidates(db, org_id, limit=limit)
    pending = get_pending_offers(db, org_id, limit=limit)
    diagnoses = get_diagnoses(db, org_id, limit=8)
    metrics = get_sales_metrics(db, org_id, period="month")

    # Beklemedeki kategorilerde hiç ulaşılmamış kayıtlar bilinçli olarak bekletiliyor; öneri listesine girmez.
    paused_ids = [c.id for c in db.query(CategoryModel).filter(CategoryModel.user_id == org_id, CategoryModel.paused.is_(True))]
    on_hold: set[int] = set()
    if paused_ids:
        for lid, durum, ilk in db.query(Lead.id, Lead.durum, Lead.ilk_mesaj_tarihi).filter(
            Lead.user_id == org_id, Lead.category.in_(paused_ids)
        ):
            if not (ilk or "").strip() and (durum or "Yeni") == "Yeni":
                on_hold.add(int(lid))

    diag_items = list(diagnoses.get("diagnoses") or [])
    high_diags = [d for d in diag_items if (d.get("severity") or "").lower() == "high"]

    # Expand top leads from highest-severity diagnoses (compact).
    diagnosis_leads: list[dict] = []
    for d in sorted(diag_items, key=lambda x: _SEVERITY_RANK.get(str(x.get("severity") or "").lower(), 9)):
        did = d.get("diagnosis_id")
        if not did:
            continue
        try:
            detail = get_diagnosis(db, org_id, diagnosis_id=str(did))
        except CrmToolError:
            continue
        for row in list(detail.get("top_leads") or [])[:5]:
            diagnosis_leads.append(
                {
                    "lead_id": row.get("lead_id"),
                    "business_name": row.get("business_name") or "",
                    "status": row.get("status") or "",
                    "idle_days": row.get("idle_days"),
                    "score": row.get("score"),
                    "source": "diagnosis",
                    "reason": "Yüksek önemli teşhiste öne çıkıyor"
                    if (d.get("severity") or "").lower() == "high"
                    else "Teşhiste öne çıkıyor",
                    "diagnosis_id": did,
                    "diagnosis_title": d.get("title"),
                    "severity": d.get("severity"),
                }
            )

    priorities: list[dict] = []
    seen: set[int] = set()

    def _add(item: dict) -> None:
        lid = item.get("lead_id")
        if lid is None:
            return
        try:
            lid_i = int(lid)
        except (TypeError, ValueError):
            return
        if lid_i in seen or lid_i in on_hold:
            return
        if (item.get("status") or "") in CLOSED_STATUSES:
            return
        seen.add(lid_i)
        priorities.append(item)

    # 1) High severity diagnosis leads first
    for row in diagnosis_leads:
        if (row.get("severity") or "").lower() == "high":
            _add(row)

    # 2) Follow-up idle (existing diagnosis score / idle_days)
    follow_rows = sorted(
        list(follow.get("candidates") or []),
        key=lambda r: (
            -(r.get("idle_days") if r.get("idle_days") is not None else -1),
            -(r.get("score") or 0),
        ),
    )
    for row in follow_rows:
        _add(
            {
                "lead_id": row.get("lead_id"),
                "business_name": row.get("business_name") or "",
                "status": row.get("status") or "",
                "idle_days": row.get("idle_days"),
                "score": row.get("score"),
                "source": "follow_up",
                "reason": f"{row.get('idle_days')} gündür sessiz" if row.get("idle_days") is not None else "Takip bekliyor",
                "priority": row.get("priority"),
            }
        )

    # 3) Pending / stale offers
    offer_rows = sorted(
        list(pending.get("offers") or []),
        key=lambda r: (
            -(r.get("offer_age_days") if r.get("offer_age_days") is not None else -1),
            -(r.get("score") or 0),
        ),
    )
    for row in offer_rows:
        _add(
            {
                "lead_id": row.get("lead_id"),
                "business_name": row.get("business_name") or "",
                "status": row.get("status") or "",
                "offer_text": row.get("offer_text"),
                "offer_date": row.get("offer_date"),
                "offer_age_days": row.get("offer_age_days"),
                "score": row.get("score"),
                "source": "pending_offer",
                "reason": f"Teklif {row.get('offer_age_days')} gündür cevapsız"
                if row.get("offer_age_days") is not None
                else "Bekleyen teklif",
            }
        )

    # 4) Remaining diagnosis leads (medium/low)
    for row in diagnosis_leads:
        _add(row)

    top = priorities[:limit]
    return {
        "priorities": top,
        "priority_count": len(top),
        "summary": {
            "follow_up_count": follow.get("count") or 0,
            "pending_offer_count": pending.get("count") or 0,
            "diagnosis_count": diagnoses.get("count") or 0,
            "on_hold_in_paused_categories": len(on_hold),
            "high_severity_diagnosis_count": len(high_diags),
            "empty_follow_up": (follow.get("count") or 0) == 0,
            "empty_pending_offers": (pending.get("count") or 0) == 0,
            "empty_diagnoses": (diagnoses.get("count") or 0) == 0,
        },
        "diagnoses": [
            {
                "diagnosis_id": d.get("diagnosis_id"),
                "title": d.get("title"),
                "severity": d.get("severity"),
                "affected_lead_count": d.get("affected_lead_count"),
                "current_value": d.get("current_value"),
                "metric": d.get("metric"),
            }
            for d in diag_items[:6]
        ],
        "sales_metrics": {
            "period": metrics.get("period"),
            "label": metrics.get("label"),
            "sales_count": metrics.get("sales_count"),
            "won_count": metrics.get("won_count"),
            "total_sales_amount": metrics.get("total_sales_amount"),
            "conversion_rate": metrics.get("conversion_rate"),
        },
        "notes": [
            "Sıralama: önce yüksek önemli teşhisler, sonra en uzun süredir sessiz olanlar, sonra bekleyen teklifler.",
            "Satın alma olasılığı tahmini yok; kapanmama nedeni CRM'de yoksa bilinmiyor.",
            "Beklemedeki kategorilerde henüz ulaşılmamış kayıtlar listeye alınmadı.",
        ],
    }


_TASK_VIEWS = ("open", "overdue", "today", "week", "done")


def list_tasks(
    db: Session,
    org_id: int,
    *,
    viewer_user_id: int | None = None,
    view: str = "open",
    lead_id: int | None = None,
    limit: int = 15,
) -> dict:
    """READ-ONLY görev listesi. Görünürlük görev sayfasıyla aynı: konuşan kişiye atanmış, onun açtığı
    ya da ekip panosundaki görevler (başkasının kişisel görevi asistana gelmez)."""
    from datetime import timedelta

    from sqlalchemy import or_

    from app_timezone import local_today
    from database import Board, Task, User

    view = str(view or "open").strip().lower()
    if view not in _TASK_VIEWS:
        raise CrmToolError(f"invalid_view: {', '.join(_TASK_VIEWS)}")
    limit = _clamp_limit(limit, default=15, hi=25)
    viewer = int(viewer_user_id or org_id)
    team_boards = (
        db.query(Board.id)
        .filter(Board.organization_id == org_id, Board.kind == "team", Board.archived_at.is_(None))
        .scalar_subquery()
    )
    q = db.query(Task).filter(
        Task.organization_id == org_id,
        Task.archived_at.is_(None),
        or_(Task.assignee_user_id == viewer, Task.created_by_user_id == viewer, Task.board_id.in_(team_boards)),
    )
    if lead_id is not None:
        q = q.filter(Task.lead_id == int(lead_id))
    today = local_today()
    if view == "done":
        q = q.filter(Task.completed_at.isnot(None)).order_by(Task.completed_at.desc())
    else:
        q = q.filter(Task.completed_at.is_(None))
        if view == "overdue":
            q = q.filter(Task.due_date.isnot(None), Task.due_date < today)
        elif view == "today":
            q = q.filter(Task.due_date.isnot(None), Task.due_date <= today)
        elif view == "week":
            q = q.filter(Task.due_date.isnot(None), Task.due_date <= today + timedelta(days=7))
        q = q.order_by(Task.due_date.is_(None), Task.due_date.asc(), Task.due_time.asc(), Task.id.asc())
    total = q.count()
    rows = q.limit(limit).all()

    lead_ids = {t.lead_id for t in rows if t.lead_id}
    user_ids = {t.assignee_user_id for t in rows}
    leads = {i: n for i, n in db.query(Lead.id, Lead.isletme_adi).filter(Lead.id.in_(lead_ids))} if lead_ids else {}
    people = (
        {u.id: (u.display_name or u.username) for u in db.query(User).filter(User.id.in_(user_ids))} if user_ids else {}
    )
    items = []
    for t in rows:
        items.append(
            {
                "task_id": t.id,
                "title": t.title,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "due_time": t.due_time or None,
                "overdue_days": (today - t.due_date).days if (t.due_date and t.due_date < today and not t.completed_at) else 0,
                "priority": {"dusuk": "düşük", "orta": "orta", "yuksek": "yüksek"}.get(t.priority, t.priority),
                "repeats": t.recurrence if t.recurrence != "none" else None,
                "business_name": leads.get(t.lead_id) if t.lead_id else None,
                "assignee": "sen" if t.assignee_user_id == viewer else people.get(t.assignee_user_id, ""),
                "done": bool(t.completed_at),
            }
        )
    return {"view": view, "tasks": items, "count": len(items), "total": total, "today": today.isoformat()}


# OpenAI function-calling schemas (no organization_id parameter).
CRM_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_leads",
            "description": (
                "Find leads by business name (typos tolerated), or LIST who is in a category/city/status: "
                "leave query empty and give the filter (returns names + total)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "business name; empty to list by filters"},
                    "limit": {"type": "integer"},
                    "city": {"type": "string"},
                    "category": {"type": "string"},
                    "status": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_lead",
            "description": "Get safe CRM fields for one lead by lead_id.",
            "parameters": {
                "type": "object",
                "properties": {"lead_id": {"type": "integer"}},
                "required": ["lead_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_lead_offer",
            "description": "Get offer text/date and related teklif_verildi activity for a lead.",
            "parameters": {
                "type": "object",
                "properties": {"lead_id": {"type": "integer"}},
                "required": ["lead_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_lead_activities",
            "description": "List recent activities for a lead (newest first).",
            "parameters": {
                "type": "object",
                "properties": {
                    "lead_id": {"type": "integer"},
                    "limit": {"type": "integer"},
                },
                "required": ["lead_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_metrics",
            "description": "Read-only sales/KPI aggregates for a period.",
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "enum": ["month", "quarter", "year", "week", "day"],
                    },
                    "start_date": {"type": "string"},
                    "end_date": {"type": "string"},
                },
                "required": ["period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_followup_candidates",
            "description": "Leads that need follow-up (uses diagnosis engine).",
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_diagnoses",
            "description": (
                "List current sales diagnoses (follow-up idle, stale offers, funnel drops). "
                "Use for risk / pipeline health questions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string"},
                    "diagnosis_type": {
                        "type": "string",
                        "enum": ["follow_up", "offer", "funnel_drop"],
                    },
                    "limit": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_diagnosis",
            "description": "Get one diagnosis by diagnosis_id with top leads.",
            "parameters": {
                "type": "object",
                "properties": {"diagnosis_id": {"type": "string"}},
                "required": ["diagnosis_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_pending_offers",
            "description": (
                "List leads that have an offer recorded but have not converted to a sale "
                "(includes Demo Gönderildi / Teklif Verildi with offer text). "
                "Use for 'bekleyen teklifler' / 'teklif verip satılmayanlar'. "
                "If result.count>0 you MUST list those offers; do not say none exist."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer"},
                    "min_age_days": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_daily_sales_brief",
            "description": (
                "Compact daily sales brief for 'Bugün ne yapmalıyım?' / priority questions. "
                "Merges follow-up candidates, pending offers, diagnoses, and monthly metrics "
                "with deterministic priority. Prefer this for broad daily planning questions."
            ),
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_leads",
            "description": (
                "COUNT leads in the whole CRM (real totals, not a sample) with optional filters and grouping. "
                "ALWAYS use this for any 'how many' / 'kaç' / distribution question (by city, category, status, "
                "priority, source, month added). Filters accept natural Turkish forms (e.g. 'eskişehirden', 'berber')."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string"},
                    "category": {"type": "string"},
                    "status": {"type": "string", "description": "e.g. Yeni, Demo Gönderildi, Teklif Verildi, Cevap Yok, Olumsuz, Müşteri"},
                    "priority": {"type": "string"},
                    "source": {"type": "string"},
                    "rejection_reason": {"type": "string"},
                    "contacted": {"type": "boolean", "description": "true: contacted at least once; false: never contacted"},
                    "created_from": {"type": "string", "description": "YYYY-MM-DD"},
                    "created_to": {"type": "string", "description": "YYYY-MM-DD"},
                    "group_by": {
                        "type": "string",
                        "enum": ["none", "city", "category", "status", "priority", "source", "month_created", "rejection_reason"],
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sales_summary",
            "description": (
                "Collected revenue totals from recorded payments (same source as the revenue page): total, payment count, "
                "customers, top customers, optional breakdown by category/city/month/customer, optionally for one lead_id, "
                "a year or a month. Use for 'ne kadar kazandık / gelir / ciro' questions. For ONE business pass business_name."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "year": {"type": "integer"},
                    "month": {"type": "integer"},
                    "category": {"type": "string"},
                    "city": {"type": "string"},
                    "lead_id": {"type": "integer"},
                    "business_name": {"type": "string", "description": "one business's revenue by name (typos ok)"},
                    "group_by": {"type": "string", "enum": ["none", "category", "city", "month", "customer"]},
                    "top": {"type": "integer"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_activities",
            "description": (
                "Count logged activities (demo sent, message sent, offer given, follow-up, meeting, sale) in a date range. "
                "Use for 'geçen ay kaç demo/mesaj/teklif' questions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "activity_type": {"type": "string", "description": "demo, mesaj, teklif, takip, görüşme, satış"},
                    "date_from": {"type": "string", "description": "YYYY-MM-DD"},
                    "date_to": {"type": "string", "description": "YYYY-MM-DD (inclusive)"},
                    "group_by": {"type": "string", "enum": ["type", "month"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": (
                "List the user's to-dos (görevler/yapılacaklar): open, overdue, due today, this week or done. "
                "Use for 'bugün hangi görevlerim var', 'geciken işler', 'X işletmesiyle ilgili görevler'. Read-only."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "view": {"type": "string", "enum": list(_TASK_VIEWS)},
                    "lead_id": {"type": "integer", "description": "Only tasks linked to this business (from search_leads)"},
                    "limit": {"type": "integer"},
                },
            },
        },
    },
]


def execute_crm_tool(
    db: Session, org_id: int, tool_name: str, args: dict | None, *, viewer_user_id: int | None = None
) -> dict:
    """Dispatch CRM tool; org_id from auth context only."""
    args = args or {}
    # Hard-block model attempts to pass org identifiers.
    if "organization_id" in args or "org_id" in args or "user_id" in args:
        return {"ok": False, "tool": tool_name, "error": "forbidden_arg"}

    try:
        if tool_name == "search_leads":
            result = search_leads(
                db,
                org_id,
                query=str(args.get("query") or ""),
                limit=args.get("limit", 10),
                city=args.get("city"),
                category=args.get("category"),
                status=args.get("status"),
            )
        elif tool_name == "get_lead":
            result = get_lead(db, org_id, lead_id=int(args["lead_id"]))
        elif tool_name == "get_lead_offer":
            result = get_lead_offer(db, org_id, lead_id=int(args["lead_id"]))
        elif tool_name == "get_lead_activities":
            result = get_lead_activities(
                db,
                org_id,
                lead_id=int(args["lead_id"]),
                limit=args.get("limit", 10),
            )
        elif tool_name == "get_sales_metrics":
            result = get_sales_metrics(
                db,
                org_id,
                period=str(args.get("period") or "month"),
                start_date=args.get("start_date"),
                end_date=args.get("end_date"),
            )
        elif tool_name == "get_followup_candidates":
            result = get_followup_candidates(db, org_id, limit=args.get("limit", 10))
        elif tool_name == "get_diagnoses":
            result = get_diagnoses(
                db,
                org_id,
                severity=args.get("severity"),
                diagnosis_type=args.get("diagnosis_type"),
                limit=args.get("limit", 10),
            )
        elif tool_name == "get_diagnosis":
            result = get_diagnosis(db, org_id, diagnosis_id=str(args.get("diagnosis_id") or ""))
        elif tool_name == "get_pending_offers":
            result = get_pending_offers(
                db,
                org_id,
                limit=args.get("limit", 10),
                min_age_days=args.get("min_age_days", 0),
            )
        elif tool_name == "get_daily_sales_brief":
            result = get_daily_sales_brief(db, org_id, limit=args.get("limit", 8))
        elif tool_name == "count_leads":
            from ai.aggregate_tools import count_leads  # yerel içe aktarma: döngüsel bağımlılığı önler

            result = count_leads(
                db,
                org_id,
                city=args.get("city"),
                category=args.get("category"),
                status=args.get("status"),
                priority=args.get("priority"),
                source=args.get("source"),
                rejection_reason=args.get("rejection_reason"),
                contacted=args.get("contacted"),
                created_from=args.get("created_from"),
                created_to=args.get("created_to"),
                group_by=str(args.get("group_by") or "none"),
            )
        elif tool_name == "sales_summary":
            from ai.aggregate_tools import sales_summary

            result = sales_summary(
                db,
                org_id,
                year=int(args["year"]) if args.get("year") is not None else None,
                month=int(args["month"]) if args.get("month") is not None else None,
                category=args.get("category"),
                city=args.get("city"),
                lead_id=int(args["lead_id"]) if args.get("lead_id") is not None else None,
                business_name=args.get("business_name"),
                group_by=str(args.get("group_by") or "none"),
                top=args.get("top", 10),
            )
        elif tool_name == "count_activities":
            from ai.aggregate_tools import count_activities

            result = count_activities(
                db,
                org_id,
                activity_type=args.get("activity_type"),
                date_from=args.get("date_from"),
                date_to=args.get("date_to"),
                group_by=str(args.get("group_by") or "type"),
            )
        elif tool_name == "list_tasks":
            result = list_tasks(
                db,
                org_id,
                viewer_user_id=viewer_user_id,
                view=str(args.get("view") or "open"),
                lead_id=int(args["lead_id"]) if args.get("lead_id") is not None else None,
                limit=args.get("limit", 15),
            )
        else:
            return {"ok": False, "tool": tool_name, "error": "unknown_tool"}
        return {"ok": True, "tool": tool_name, "result": result}
    except CrmToolError as exc:
        return {"ok": False, "tool": tool_name, "error": str(exc)}
    except (TypeError, ValueError, KeyError) as exc:
        return {"ok": False, "tool": tool_name, "error": "invalid_args", "detail": str(exc)[:120]}
    except Exception:
        return {"ok": False, "tool": tool_name, "error": "tool_failed"}
