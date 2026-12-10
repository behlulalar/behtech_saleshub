"""Lead zenginleştirme uç noktaları (yalnızca şirket sahibi): başlatma, durum, sonuçlar, lead sinyalleri."""

from __future__ import annotations

import logging
import threading

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from agent import enrich as en
from agent import tavily_client as tv
from agent.signals import instagram_handle
from database import Lead, LeadEnrichment, LeadSignal, SessionLocal, SignalFeedback, User, get_db
from lead_discovery import normalize_phone
from roles import require_owner

logger = logging.getLogger("behtech.agent")
router = APIRouter()

_CONFIDENCE_ORDER = {"verified": 0, "inferred": 1, "not_found": 2}


class EnrichRunRequest(BaseModel):
    category: str | None = Field(default=None, max_length=50)
    city: str | None = Field(default=None, max_length=100)
    limit: int = Field(default=20, ge=1, le=200)
    lead_ids: list[int] | None = Field(default=None, max_length=200)
    include_done: bool = False


def _iso(value) -> str | None:
    return value.replace(tzinfo=None).isoformat(timespec="seconds") + "Z" if value else None


# "Doğru" işaretlenen bulgunun yazılabileceği lead alanı (web sitesi ve randevu sistemi için alan yok)
LEAD_FIELD = {"instagram": "instagram", "phone": "whatsapp", "whatsapp": "whatsapp", "email": "eposta"}


def _norm(kind: str, value: str | None) -> str:
    """Karşılaştırma için sade biçim; kullanılamayan değer (ör. "bağlantı") boş döner."""
    value = (value or "").strip()
    if not value:
        return ""
    if kind == "instagram":
        if "instagram.com" in value.lower() or "instagr.am" in value.lower():
            url = value if value.lower().startswith("http") else f"https://{value}"
            return instagram_handle(url) or ""
        return value.lstrip("@").strip().lower()
    if kind in ("phone", "whatsapp"):
        digits = normalize_phone(value)
        return digits if len(digits) == 10 else ""
    if kind == "email":
        return value.lower() if "@" in value else ""
    return ""


def _lead_value(kind: str, value: str) -> str:
    """Lead alanına yazılacak biçim: Instagram için kullanıcı adı, telefon için 0'lı 11 hane."""
    n = _norm(kind, value)
    if kind in ("phone", "whatsapp"):
        return f"0{n}"
    return n


def lead_status(lead: Lead | None, row: LeadSignal) -> str | None:
    """Bulgu lead'in kaydıyla nasıl ilişkili: same (kayıtta aynısı var) | empty (alan boş) | different | None."""
    field = LEAD_FIELD.get(row.signal_type)
    found = _norm(row.signal_type, row.value) if field and row.confidence != "not_found" else ""
    if lead is None or not found:
        return None
    current = _norm(row.signal_type, getattr(lead, field) or "")
    if not (getattr(lead, field) or "").strip():
        return "empty"
    return "same" if current == found else "different"


def _signal_dict(row: LeadSignal, feedback: str | None = None, lead: Lead | None = None) -> dict:
    return {
        "lead_field": LEAD_FIELD.get(row.signal_type),
        "lead_status": lead_status(lead, row),
        "feedback": feedback,
        "id": row.id,
        "type": row.signal_type,
        "value": row.value,
        "confidence": row.confidence,
        "source_kind": row.source_kind,
        "source_url": row.source_url,
        "quote": row.quote,
        "created_at": _iso(row.created_at),
    }


def _worker(org_id: int, requested_by: int, batch_id: str) -> None:
    """Arka plan iş parçacığı: kendi veritabanı oturumuyla toplu işi çalıştırır."""
    db = SessionLocal()
    try:
        result = en.run_batch(db, org_id=org_id, requested_by=requested_by, batch_id=batch_id)
        logger.info("enrichment batch finished batch=%s result=%s", batch_id, result)
    except Exception:  # noqa: BLE001
        logger.exception("enrichment batch crashed batch=%s", batch_id)
    finally:
        db.close()


@router.post("/enrich/run")
def post_enrich_run(data: EnrichRunRequest, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    if not tv.is_configured():
        raise HTTPException(status_code=503, detail="TAVILY_API_KEY tanımlı değil")
    if en.batch_in_progress(db, user.id):
        raise HTTPException(status_code=409, detail="Devam eden bir zenginleştirme işi var; bitmesini bekleyin")

    leads = en.select_leads(
        db, user.id, category=data.category, city=data.city, limit=data.limit, lead_ids=data.lead_ids, include_done=data.include_done
    )
    if not leads:
        return {"queued": 0, "batch_id": None, "message": "Zenginleştirilecek uygun lead yok (aranmamış, beklemede olmayan, daha önce tamamlanmamış)"}

    batch_id = en.queue_batch(db, user.id, leads)
    threading.Thread(target=_worker, args=(user.id, user.id, batch_id), daemon=True, name=f"enrich-{batch_id}").start()
    return {"queued": len(leads), "batch_id": batch_id, "message": f"{len(leads)} lead sıraya alındı"}


@router.get("/enrich/status")
def get_enrich_status(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    en.expire_stale(db, user.id)
    latest = (
        db.query(LeadEnrichment.batch_id, func.max(LeadEnrichment.updated_at))
        .filter(LeadEnrichment.user_id == user.id, LeadEnrichment.batch_id.isnot(None))
        .group_by(LeadEnrichment.batch_id)
        .order_by(func.max(LeadEnrichment.updated_at).desc())
        .first()
    )
    batch = None
    failures: list[dict] = []
    if latest:
        batch_id = latest[0]
        rows = db.query(LeadEnrichment).filter(LeadEnrichment.user_id == user.id, LeadEnrichment.batch_id == batch_id).all()
        counts = {"pending": 0, "running": 0, "done": 0, "failed": 0}
        for r in rows:
            counts[r.status] = counts.get(r.status, 0) + 1
        starts = [r.started_at for r in rows if r.started_at]
        ends = [r.finished_at for r in rows if r.finished_at]
        batch = {
            "batch_id": batch_id,
            "total": len(rows),
            **counts,
            "active": counts["pending"] + counts["running"] > 0,
            "started_at": _iso(min(starts)) if starts else None,
            "finished_at": _iso(max(ends)) if ends and counts["pending"] + counts["running"] == 0 else None,
            "searches_used": sum(r.searches_used or 0 for r in rows),
            "pages_fetched": sum(r.pages_fetched or 0 for r in rows),
        }
        failed = [r for r in rows if r.status == "failed"][:10]
        names = {l.id: l.isletme_adi for l in db.query(Lead).filter(Lead.id.in_([r.lead_id for r in failed])).all()} if failed else {}
        failures = [{"lead_id": r.lead_id, "name": names.get(r.lead_id, ""), "error": r.last_error} for r in failed]

    totals = (
        db.query(func.count(LeadEnrichment.id), func.coalesce(func.sum(LeadEnrichment.searches_used), 0))
        .filter(LeadEnrichment.user_id == user.id, LeadEnrichment.status == "done")
        .one()
    )
    return {
        "tavily_configured": tv.is_configured(),
        "batch": batch,
        "failures": failures,
        "totals": {"leads_done": int(totals[0] or 0), "searches_used": int(totals[1] or 0)},
    }


@router.get("/enrich/preview")
def get_enrich_preview(
    category: str | None = None, city: str | None = None, db: Session = Depends(get_db), user: User = Depends(require_owner)
):
    """Seçili filtrelerle kaç lead taranacağı ve kategori/şehir seçenekleri (her biri taranabilir lead sayısıyla)."""
    return en.eligibility_preview(db, user.id, category=category or None, city=city or None)


@router.get("/enrich/results")
def get_enrich_results(limit: int = 100, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    """Tamamlanan lead'ler ve özet sinyalleri (web sitesi, Instagram, randevu sistemi) — her biri güven etiketiyle."""
    limit = max(1, min(limit, 300))
    rows = (
        db.query(LeadEnrichment, Lead)
        .join(Lead, Lead.id == LeadEnrichment.lead_id)
        .filter(LeadEnrichment.user_id == user.id, LeadEnrichment.status == "done")
        .order_by(LeadEnrichment.finished_at.desc())
        .limit(limit)
        .all()
    )
    lead_ids = [lead.id for _, lead in rows]
    signals: dict[int, list[LeadSignal]] = {}
    if lead_ids:
        for s in db.query(LeadSignal).filter(LeadSignal.lead_id.in_(lead_ids), LeadSignal.superseded_at.is_(None)).all():
            signals.setdefault(s.lead_id, []).append(s)

    def best(lead_id: int, kind: str) -> dict | None:
        found = sorted(
            (s for s in signals.get(lead_id, []) if s.signal_type == kind),
            key=lambda s: _CONFIDENCE_ORDER.get(s.confidence, 9),
        )
        return {"value": found[0].value, "confidence": found[0].confidence, "source_url": found[0].source_url} if found else None

    items = []
    for enr, lead in rows:
        booking = best(lead.id, "booking_system") or best(lead.id, "booking_link") or best(lead.id, "booking_method")
        items.append(
            {
                "lead_id": lead.id,
                "name": lead.isletme_adi,
                "city": lead.sehir,
                "category": lead.category,
                "finished_at": _iso(enr.finished_at),
                "last_error": enr.last_error,
                "website": best(lead.id, "website"),
                "instagram": best(lead.id, "instagram"),
                "booking": booking,
                "whatsapp": best(lead.id, "whatsapp"),
                "signals_found": enr.signals_found,
            }
        )
    return {"items": items}


@router.get("/leads/{lead_id}/signals")
def get_lead_signals(lead_id: int, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.user_id == user.id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Kayıt bulunamadı")
    rows = (
        db.query(LeadSignal)
        .filter(LeadSignal.user_id == user.id, LeadSignal.lead_id == lead_id, LeadSignal.superseded_at.is_(None))
        .all()
    )
    rows.sort(key=lambda s: (_CONFIDENCE_ORDER.get(s.confidence, 9), s.signal_type))
    enr = db.query(LeadEnrichment).filter(LeadEnrichment.user_id == user.id, LeadEnrichment.lead_id == lead_id).first()
    verdicts = {
        f.signal_id: f.verdict
        for f in db.query(SignalFeedback).filter(
            SignalFeedback.user_id == user.id, SignalFeedback.signal_id.in_([r.id for r in rows] or [-1])
        )
    }
    return {
        "lead_id": lead_id,
        "status": enr.status if enr else None,
        "enriched_at": _iso(enr.finished_at) if enr else None,
        "last_error": enr.last_error if enr else None,
        "signals": [_signal_dict(r, verdicts.get(r.id), lead) for r in rows],
    }


class FeedbackRequest(BaseModel):
    verdict: str = Field(pattern="^(correct|wrong)$")
    reason: str = Field(default="", max_length=300)
    # Doğru dendiğinde kayıtta farklı bir değer varsa, sahip isterse bulguyla değiştirilir
    replace: bool = False


@router.post("/signals/{signal_id}/feedback")
def post_signal_feedback(
    signal_id: int, data: FeedbackRequest, db: Session = Depends(get_db), user: User = Depends(require_owner)
):
    """Bulguyu "doğru" veya "yanlış" işaretler. Yanlış bulgu silinir; özeti öğrenme hafızasına yazılır.

    Doğru bulgu lead'in boş alanına (Instagram, telefon, e-posta) yazılır; dolu alan yalnız `replace` ile değişir.
    """
    signal = db.query(LeadSignal).filter(LeadSignal.id == signal_id, LeadSignal.user_id == user.id).first()
    if not signal:
        raise HTTPException(status_code=404, detail="Bulgu bulunamadı")
    if signal.confidence == "not_found":
        raise HTTPException(status_code=400, detail="'Tespit edilmedi' kayıtları işaretlenemez")
    lead = db.query(Lead).filter(Lead.id == signal.lead_id, Lead.user_id == user.id).first()
    existing = (
        db.query(SignalFeedback).filter(SignalFeedback.user_id == user.id, SignalFeedback.signal_id == signal.id).first()
    )
    row = existing or SignalFeedback(user_id=user.id, signal_id=signal.id)
    row.lead_id = signal.lead_id
    row.verdict = data.verdict
    row.reason = data.reason.strip()
    row.business_name = (lead.isletme_adi if lead else "")[:255]
    row.city = (lead.sehir if lead else "")[:100]
    row.signal_type = signal.signal_type
    row.value = signal.value
    row.source_url = signal.source_url
    row.quote = signal.quote
    if not existing:
        db.add(row)
    applied = None
    if data.verdict == "wrong":
        db.delete(signal)
    elif lead is not None:
        status = lead_status(lead, signal)
        if status == "empty" or (status == "different" and data.replace):
            setattr(lead, LEAD_FIELD[signal.signal_type], _lead_value(signal.signal_type, signal.value))
            applied = LEAD_FIELD[signal.signal_type]
    db.commit()
    return {"ok": True, "verdict": data.verdict, "removed": data.verdict == "wrong", "applied_field": applied}


@router.get("/feedback/summary")
def get_feedback_summary(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    """Ajanın gerçek isabet oranı: sahibin işaretlediği doğru/yanlış sayıları (bulgu türüne göre)."""
    rows = (
        db.query(SignalFeedback.signal_type, SignalFeedback.verdict, func.count(SignalFeedback.id))
        .filter(SignalFeedback.user_id == user.id)
        .group_by(SignalFeedback.signal_type, SignalFeedback.verdict)
        .all()
    )
    by_type: dict[str, dict[str, int]] = {}
    for kind, verdict, count in rows:
        by_type.setdefault(kind, {"correct": 0, "wrong": 0})[verdict] = int(count)
    correct = sum(v["correct"] for v in by_type.values())
    wrong = sum(v["wrong"] for v in by_type.values())
    return {"correct": correct, "wrong": wrong, "precision": round(correct / (correct + wrong), 3) if correct + wrong else None, "by_type": by_type}
