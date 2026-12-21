"""Ekip: müşteriyi çalışana verme, hızlı temas kaydı, çalışanın Bugün ekranı ve sahibin ekip özeti.

- Müşterinin tek sorumlusu olur (`leads.assigned_user_id`); boşsa müşteri sahibindedir.
- Çalışan yalnızca kendine verilen müşterileri görür (`roles.scope_leads`).
- Kaydı kimin girdiği `lead_activities.actor_user_id` alanındadır; otomatik kayıtlarda boştur.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from activities import log_activity, record_activities
from app_timezone import APP_TZ, local_today
from auth import verify_token
from dashboard import build_dashboard
from database import Lead, LeadActivity, Task, User, get_db, member_name
from intelligence.business_events import TASK_COMPLETED, emit_business_event, emit_stage_change_if_needed
from lead_automation import VALID_STATUSES, apply_lead_automation
from lost_reasons import normalize_olumsuz_sebep, olumsuz_sebep_label
from roles import (
    ROLE_EMPLOYEE,
    find_lead_or_404,
    get_employee_or_404,
    get_org_id,
    is_employee,
    require_company_account,
    scope_leads,
)

router = APIRouter()

FOLLOWUP_SOURCE = "temas"
NEW_LEADS_LIMIT = 50
FEED_LIMIT = 30

# (kanal, sonuç) → (aktivite türü, başlık)
CONTACTS: dict[tuple[str, str], tuple[str, str]] = {
    ("call", "reached"): ("telefon_gorusmesi", "Telefon görüşmesi yapıldı"),
    ("call", "missed"): ("arama_cevapsiz", "Arandı, ulaşılamadı"),
    ("visit", "reached"): ("ziyaret", "Ziyaret edildi"),
    ("visit", "missed"): ("ziyaret", "Ziyaret edildi, yetkili yoktu"),
}
# Ekip sayılarında gösterilen sütunlar: aktivite türü → sayaç adı
METRICS = {
    "telefon_gorusmesi": "calls",
    "arama_cevapsiz": "calls",
    "mesaj_gonderildi": "messages",
    "ziyaret": "visits",
    "demo_gonderildi": "demos",
    "teklif_verildi": "offers",
    "satis_kaydedildi": "payments",
}
COUNT_KEYS = ("calls", "messages", "visits", "demos", "offers", "payments")
CONTACT_TYPES = ("telefon_gorusmesi", "arama_cevapsiz", "mesaj_gonderildi", "ziyaret", "demo_gonderildi")


class AssignIn(BaseModel):
    lead_ids: list[int] = Field(..., min_length=1, max_length=500)
    assignee_user_id: Optional[int] = None  # boş: sahibine geri al


class ContactIn(BaseModel):
    channel: Literal["call", "visit"]
    outcome: Literal["reached", "missed"]
    note: str = Field("", max_length=1000)
    next_date: Optional[date] = None
    durum: Optional[str] = None
    olumsuz_sebep: Optional[str] = None


def _day_start_utc(day: date) -> datetime:
    """İstanbul gününün başlangıcı, veritabanındaki gibi naive UTC."""
    return datetime.combine(day, time.min, tzinfo=APP_TZ).astimezone(timezone.utc).replace(tzinfo=None)


def _counts_by_actor(db: Session, org_id: int, since: date) -> dict[int, dict[str, int]]:
    rows = (
        db.query(LeadActivity.actor_user_id, LeadActivity.activity_type, func.count(LeadActivity.id))
        .filter(
            LeadActivity.user_id == org_id,
            LeadActivity.actor_user_id.isnot(None),
            LeadActivity.activity_type.in_(METRICS),
            LeadActivity.created_at >= _day_start_utc(since),
        )
        .group_by(LeadActivity.actor_user_id, LeadActivity.activity_type)
        .all()
    )
    out: dict[int, dict[str, int]] = defaultdict(lambda: dict.fromkeys(COUNT_KEYS, 0))
    for actor_id, kind, n in rows:
        out[actor_id][METRICS[kind]] += n
    return out


@router.post("/assign")
def assign_leads(data: AssignIn, db: Session = Depends(get_db), user: User = Depends(require_company_account)):
    if data.assignee_user_id is not None:
        get_employee_or_404(db, user.id, data.assignee_user_id)
    ids = set(data.lead_ids)
    leads = db.query(Lead).filter(Lead.user_id == user.id, Lead.id.in_(ids)).all()
    if len(leads) != len(ids):
        raise HTTPException(status_code=404, detail="Kayıt bulunamadı")
    changed = [lead for lead in leads if lead.assigned_user_id != data.assignee_user_id]
    for lead in changed:
        # Önceki sorumlunun açık takip hatırlatması yeni sorumluya geçer.
        db.query(Task).filter(
            Task.organization_id == user.id,
            Task.lead_id == lead.id,
            Task.source == FOLLOWUP_SOURCE,
            Task.completed_at.is_(None),
            Task.archived_at.is_(None),
        ).update({"assignee_user_id": data.assignee_user_id or user.id})
        lead.assigned_user_id = data.assignee_user_id
        lead.assigned_at = datetime.utcnow() if data.assignee_user_id else None
    db.commit()
    return {"updated": len(changed)}


@router.post("/leads/{lead_id}/contact", status_code=201)
def log_contact(lead_id: int, data: ContactIn, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    """Arama ya da ziyaret sonucu: aktivite, gerekirse durum değişikliği ve sonraki takip görevi tek adımda."""
    org_id = get_org_id(user)
    lead = find_lead_or_404(db, user, lead_id)
    if data.durum is not None and data.durum not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Geçersiz durum")
    if data.next_date is not None and data.next_date < local_today():
        raise HTTPException(status_code=400, detail="Takip tarihi geçmişte olamaz")

    kind, title = CONTACTS[(data.channel, data.outcome)]
    log_activity(db, user_id=org_id, lead_id=lead.id, activity_type=kind, title=title, description=data.note.strip())

    old_durum = lead.durum
    new_durum = data.durum or ("İletişime Geçildi" if data.outcome == "reached" and old_durum == "Yeni" else old_durum)
    if new_durum != old_durum:
        new_durum = apply_lead_automation({"durum": new_durum}, lead)["durum"]
    if new_durum != old_durum:
        sebep = normalize_olumsuz_sebep(new_durum, data.olumsuz_sebep)
        suffix = f" (sebep: {olumsuz_sebep_label(sebep)})" if sebep else ""
        record_activities(db, org_id, lead.id, [{
            "activity_type": "durum_degisti",
            "title": "Durum değişti",
            "description": f"{old_durum} → {new_durum}{suffix}",
        }])
        lead.durum = new_durum
        lead.olumsuz_sebep = sebep
        emit_stage_change_if_needed(db, org_id, lead.id, old_durum, new_durum)
    if data.outcome == "reached":
        emit_business_event(db, org_id, TASK_COMPLETED, lead_id=lead.id, payload={"activity_type": kind})

    # Temas kuruldu: bu müşterinin bekleyen takip hatırlatması biter, istenirse yenisi açılır.
    db.query(Task).filter(
        Task.organization_id == org_id,
        Task.lead_id == lead.id,
        Task.source == FOLLOWUP_SOURCE,
        Task.completed_at.is_(None),
        Task.archived_at.is_(None),
    ).update({"completed_at": datetime.utcnow()})
    if data.next_date is not None:
        action = "tekrar ara" if data.channel == "call" else "tekrar uğra"
        db.add(Task(
            organization_id=org_id,
            created_by_user_id=user.id,
            assignee_user_id=lead.assigned_user_id or user.id,
            lead_id=lead.id,
            title=f"{lead.isletme_adi.strip()[:230]} — {action}",
            description=data.note.strip(),
            due_date=data.next_date,
            source=FOLLOWUP_SOURCE,
        ))
    lead.updated_at = datetime.utcnow()
    db.commit()
    return {"durum": lead.durum}


def maps_url(lead: Lead) -> str:
    """Sahadaki çalışan için harita bağlantısı; konumu bilinmeyen kayıtta ad ve şehirle arar."""
    params = {"api": "1"}
    if lead.latitude is not None and lead.longitude is not None:
        params["query"] = f"{float(lead.latitude)},{float(lead.longitude)}"
        if lead.google_place_id:
            params["query_place_id"] = lead.google_place_id
    elif (lead.sehir or "").strip():
        params["query"] = f"{lead.isletme_adi} {lead.sehir}".strip()
    else:
        return ""
    return f"https://www.google.com/maps/search/?{urlencode(params)}"


def _lead_card(lead: Lead) -> dict:
    return {
        "id": lead.id,
        "isletme_adi": lead.isletme_adi,
        "sehir": lead.sehir or "",
        "whatsapp": lead.whatsapp or "",
        "durum": lead.durum,
        "maps_url": maps_url(lead),
        "note": "",
    }


@router.get("/today")
def my_day(db: Session = Depends(get_db), user: User = Depends(verify_token)):
    """Çalışanın Bugün ekranı. Görevler /api/tasks/today'den gelir."""
    if not is_employee(user):
        raise HTTPException(status_code=403, detail="Bu ekran çalışan hesapları içindir")
    org_id = get_org_id(user)
    today = local_today()
    mine = scope_leads(db.query(Lead), user)

    # Bugün temas edilen ya da açık görevi olan müşteri takip listesinde ikinci kez görünmez.
    handled = {
        lead_id
        for (lead_id,) in db.query(LeadActivity.lead_id).filter(
            LeadActivity.user_id == org_id,
            LeadActivity.actor_user_id == user.id,
            LeadActivity.activity_type.in_(CONTACT_TYPES),
            LeadActivity.created_at >= _day_start_utc(today),
        )
    } | {
        lead_id
        for (lead_id,) in db.query(Task.lead_id).filter(
            Task.organization_id == org_id,
            Task.assignee_user_id == user.id,
            Task.lead_id.isnot(None),
            Task.due_date.isnot(None),
            Task.completed_at.is_(None),
            Task.archived_at.is_(None),
        )
    }

    reasons: dict[int, str] = {}
    for item in build_dashboard(db, org_id, assigned_to=user.id)["bugunku_gorevler_liste"]:
        if item["id"] not in handled:
            reasons.setdefault(item["id"], item["type_label"])
    followups = {lead.id: lead for lead in mine.filter(Lead.id.in_(reasons)).all()} if reasons else {}

    fresh = mine.filter(Lead.durum == "Yeni", Lead.id.notin_(handled | set(reasons)))
    return {
        "counts": _counts_by_actor(db, org_id, today).get(user.id) or dict.fromkeys(COUNT_KEYS, 0),
        "followups": [{**_lead_card(followups[i]), "note": reasons[i]} for i in reasons if i in followups],
        "new_total": fresh.count(),
        "new_leads": [_lead_card(x) for x in fresh.order_by(Lead.assigned_at.desc(), Lead.id.desc()).limit(NEW_LEADS_LIMIT)],
        "lead_total": mine.count(),
    }


@router.get("")
def team_overview(
    days: int = Query(7, ge=1, le=90),
    db: Session = Depends(get_db),
    user: User = Depends(require_company_account),
):
    """Sahibin Ekip sayfası: kişi başına müşteri, temas, sonuç ve görev sayıları; son yapılanlar."""
    today = local_today()
    employees = (
        db.query(User).filter(User.role == ROLE_EMPLOYEE, User.owner_id == user.id).order_by(User.created_at).all()
    )
    counts = _counts_by_actor(db, user.id, today - timedelta(days=days - 1))

    leads: dict[Optional[int], dict[str, int]] = defaultdict(lambda: {"total": 0, "new": 0, "customers": 0})
    for assignee, durum, n in (
        db.query(Lead.assigned_user_id, Lead.durum, func.count(Lead.id))
        .filter(Lead.user_id == user.id)
        .group_by(Lead.assigned_user_id, Lead.durum)
    ):
        leads[assignee]["total"] += n
        if durum == "Yeni":
            leads[assignee]["new"] += n
        elif durum == "Müşteri":
            leads[assignee]["customers"] += n

    open_tasks: dict[int, int] = defaultdict(int)
    overdue: dict[int, int] = defaultdict(int)
    for assignee, due in db.query(Task.assignee_user_id, Task.due_date).filter(
        Task.organization_id == user.id, Task.completed_at.is_(None), Task.archived_at.is_(None)
    ):
        open_tasks[assignee] += 1
        if due is not None and due < today:
            overdue[assignee] += 1

    last_seen = dict(
        db.query(LeadActivity.actor_user_id, func.max(LeadActivity.created_at))
        .filter(LeadActivity.user_id == user.id, LeadActivity.actor_user_id.isnot(None))
        .group_by(LeadActivity.actor_user_id)
        .all()
    )

    def row(member: User) -> dict:
        own = leads[member.id if is_employee(member) else None]
        return {
            "id": member.id,
            "name": member_name(member),
            "is_owner": not is_employee(member),
            "email_verified": bool(member.email_verified),
            "leads": own["total"],
            "new_leads": own["new"],
            "customers": own["customers"],
            "open_tasks": open_tasks[member.id],
            "overdue_tasks": overdue[member.id],
            "last_activity_at": last_seen.get(member.id),
            **(counts.get(member.id) or dict.fromkeys(COUNT_KEYS, 0)),
        }

    names = {e.id: member_name(e) for e in employees}
    feed = []
    if names:
        feed = (
            db.query(LeadActivity, Lead.isletme_adi)
            .join(Lead, Lead.id == LeadActivity.lead_id)
            .filter(LeadActivity.user_id == user.id, LeadActivity.actor_user_id.in_(names))
            .order_by(LeadActivity.id.desc())
            .limit(FEED_LIMIT)
            .all()
        )
    return {
        "days": days,
        "members": [row(user), *(row(e) for e in employees)],
        "feed": [
            {
                "id": a.id,
                "lead_id": a.lead_id,
                "lead_name": lead_name,
                "actor_name": names[a.actor_user_id],
                "title": a.title,
                "description": a.description or "",
                "created_at": a.created_at,
            }
            for a, lead_name in feed
        ],
    }
