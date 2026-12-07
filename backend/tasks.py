"""Görevler (yapılacaklar) ve "Bugün" görünümü — çalışma alanı tasarımı K1.

Kurallar (bkz. docs/tasarim/CALISMA-ALANI-VE-KISISELLESTIRME.md):
- Görev kuruluşa aittir; yalnızca oluşturan ve atanan kişi görür (kişisel).
- Atanan kişi aynı kuruluştan olmalı; bağlanan lead aynı kuruluşun olmalı.
- Silme yok, arşiv var. Tekrarlayan görev tamamlanınca bir sonraki kopya açılır.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app_timezone import local_today
from auth import verify_token
from database import Lead, Task, User, get_db
from roles import get_org_id

router = APIRouter()

PRIORITIES = ("dusuk", "orta", "yuksek")
RECURRENCES = ("none", "daily", "weekdays", "weekly", "monthly")
MAX_OPEN_TASKS_PER_USER = 2000
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

Priority = Literal["dusuk", "orta", "yuksek"]
Recurrence = Literal["none", "daily", "weekdays", "weekly", "monthly"]


# --- Tekrarlama -----------------------------------------------------------------------------------


def _step(day: date, rule: str) -> date:
    if rule == "daily":
        return day + timedelta(days=1)
    if rule == "weekdays":
        nxt = day + timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += timedelta(days=1)
        return nxt
    if rule == "weekly":
        return day + timedelta(days=7)
    if rule == "monthly":
        year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
        return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
    raise ValueError(rule)


def next_due_date(due: date | None, rule: str, today: date) -> date:
    """Tamamlanan tekrarlayan görevin bir sonraki tarihi.

    Planlanan tarihten bir adım ilerler; geride kalmışsa bugüne kadar sarar (gecikmiş günlük görev
    tamamlanınca bir sonraki bugün olur, geçmiş günler için yığın oluşmaz).
    """
    base = due or today
    nxt = _step(base, rule)
    while nxt < today:
        nxt = _step(nxt, rule)
    return nxt


# --- Şemalar --------------------------------------------------------------------------------------


class _TaskFields(BaseModel):
    description: Optional[str] = Field(None, max_length=5000)
    due_date: Optional[date] = None
    due_time: Optional[str] = None
    priority: Optional[Priority] = None
    recurrence: Optional[Recurrence] = None
    assignee_user_id: Optional[int] = None
    lead_id: Optional[int] = None

    @field_validator("due_time")
    @classmethod
    def _time(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if v and not _TIME_RE.match(v):
            raise ValueError("Saat SS:DD biçiminde olmalı")
        return v


class TaskCreate(_TaskFields):
    title: str = Field(..., min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Başlık boş olamaz")
        return v


class TaskUpdate(_TaskFields):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    clear_due_date: bool = False
    clear_lead: bool = False

    @field_validator("title")
    @classmethod
    def _title(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Başlık boş olamaz")
        return v


class TaskOut(BaseModel):
    id: int
    title: str
    description: str
    due_date: Optional[date]
    due_time: str
    priority: str
    recurrence: str
    source: str
    assignee_user_id: int
    created_by_user_id: int
    lead_id: Optional[int]
    lead_name: Optional[str] = None
    completed: bool
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class CompleteOut(BaseModel):
    task: TaskOut
    next_task: Optional[TaskOut] = None


# --- Yardımcılar ----------------------------------------------------------------------------------


def _visible(query, user: User):
    return query.filter(
        Task.organization_id == get_org_id(user),
        Task.archived_at.is_(None),
        or_(Task.assignee_user_id == user.id, Task.created_by_user_id == user.id),
    )


def _get_or_404(db: Session, user: User, task_id: int) -> Task:
    row = _visible(db.query(Task), user).filter(Task.id == task_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Görev bulunamadı")
    return row


def _check_assignee(db: Session, org_id: int, assignee_id: int) -> None:
    member = db.query(User).filter(User.id == assignee_id).first()
    if not member or (member.id != org_id and member.owner_id != org_id):
        raise HTTPException(status_code=400, detail="Görev yalnızca ekibinizden birine atanabilir")


def _check_lead(db: Session, org_id: int, lead_id: int) -> None:
    if not db.query(Lead.id).filter(Lead.id == lead_id, Lead.user_id == org_id).first():
        raise HTTPException(status_code=400, detail="Müşteri bulunamadı")


def _lead_names(db: Session, tasks: list[Task]) -> dict[int, str]:
    ids = {t.lead_id for t in tasks if t.lead_id}
    if not ids:
        return {}
    return dict(db.query(Lead.id, Lead.isletme_adi).filter(Lead.id.in_(ids)).all())


def task_to_out(task: Task, lead_names: dict[int, str] | None = None) -> TaskOut:
    return TaskOut(
        id=task.id,
        title=task.title,
        description=task.description or "",
        due_date=task.due_date,
        due_time=task.due_time or "",
        priority=task.priority,
        recurrence=task.recurrence,
        source=task.source,
        assignee_user_id=task.assignee_user_id,
        created_by_user_id=task.created_by_user_id,
        lead_id=task.lead_id,
        lead_name=(lead_names or {}).get(task.lead_id) if task.lead_id else None,
        completed=task.completed_at is not None,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _outs(db: Session, tasks: list[Task]) -> list[TaskOut]:
    names = _lead_names(db, tasks)
    return [task_to_out(t, names) for t in tasks]


def _ordered(query):
    # Tarihsizler en sona; aynı gün içinde saate, sonra oluşturulma sırasına göre.
    return query.order_by(Task.due_date.is_(None), Task.due_date.asc(), Task.due_time.asc(), Task.id.asc())


def open_tasks_for(db: Session, org_id: int, user_id: int, until: date) -> list[Task]:
    """Kişiye atanmış, açık ve `until` gününe kadar (dahil) tarihli görevler (sabah e-postası için)."""
    return _ordered(
        db.query(Task).filter(
            Task.organization_id == org_id,
            Task.assignee_user_id == user_id,
            Task.archived_at.is_(None),
            Task.completed_at.is_(None),
            Task.due_date.isnot(None),
            Task.due_date <= until,
        )
    ).all()


# --- Uç noktalar ----------------------------------------------------------------------------------


@router.get("", response_model=list[TaskOut])
def list_tasks(
    view: Literal["open", "done", "all"] = "open",
    lead_id: Optional[int] = None,
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(verify_token),
):
    query = _visible(db.query(Task), user)
    if view == "open":
        query = query.filter(Task.completed_at.is_(None))
    elif view == "done":
        query = query.filter(Task.completed_at.isnot(None))
    if lead_id is not None:
        query = query.filter(Task.lead_id == lead_id)
    if view == "done":
        rows = query.order_by(Task.completed_at.desc()).limit(limit).all()
    else:
        rows = _ordered(query).limit(limit).all()
    return _outs(db, rows)


@router.get("/today")
def today_view(db: Session = Depends(get_db), user: User = Depends(verify_token)):
    """Bugün ekranı: gecikmiş / bugün / yarın görevleri + CRM'deki lead takipleri (bugün ve yarın)."""
    from dashboard import build_dashboard

    today = local_today()
    tomorrow = today + timedelta(days=1)
    rows = _ordered(
        _visible(db.query(Task), user).filter(
            Task.assignee_user_id == user.id,
            Task.completed_at.is_(None),
            Task.due_date.isnot(None),
            Task.due_date <= tomorrow,
        )
    ).all()
    outs = _outs(db, rows)
    by_id = {o.id: o for o in outs}

    dashboard = build_dashboard(db, get_org_id(user))
    tomorrow_followups = [i for i in (dashboard.get("yaklasan_takipler") or []) if i.get("days_until") == 1]
    return {
        "date": today.isoformat(),
        "overdue": [by_id[t.id] for t in rows if t.due_date < today],
        "today": [by_id[t.id] for t in rows if t.due_date == today],
        "tomorrow": [by_id[t.id] for t in rows if t.due_date == tomorrow],
        "lead_followups_today": dashboard.get("bugunku_gorevler_liste") or [],
        "lead_followups_tomorrow": tomorrow_followups,
    }


@router.post("", response_model=TaskOut, status_code=201)
def create_task(body: TaskCreate, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    org_id = get_org_id(user)
    assignee = body.assignee_user_id or user.id
    if assignee != user.id:
        _check_assignee(db, org_id, assignee)
    if body.lead_id is not None:
        _check_lead(db, org_id, body.lead_id)
    open_count = (
        db.query(Task)
        .filter(Task.assignee_user_id == assignee, Task.completed_at.is_(None), Task.archived_at.is_(None))
        .count()
    )
    if open_count >= MAX_OPEN_TASKS_PER_USER:
        raise HTTPException(status_code=400, detail="Açık görev sınırına ulaşıldı")
    task = Task(
        organization_id=org_id,
        created_by_user_id=user.id,
        assignee_user_id=assignee,
        lead_id=body.lead_id,
        title=body.title,
        description=body.description or "",
        due_date=body.due_date,
        due_time=body.due_time or "",
        priority=body.priority or "orta",
        recurrence=body.recurrence or "none",
        source="manual",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return _outs(db, [task])[0]


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    return _outs(db, [_get_or_404(db, user, task_id)])[0]


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskUpdate, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    org_id = get_org_id(user)
    if body.assignee_user_id is not None and body.assignee_user_id != task.assignee_user_id:
        _check_assignee(db, org_id, body.assignee_user_id)
        task.assignee_user_id = body.assignee_user_id
    if body.clear_lead:
        task.lead_id = None
    elif body.lead_id is not None:
        _check_lead(db, org_id, body.lead_id)
        task.lead_id = body.lead_id
    if body.clear_due_date:
        task.due_date = None
        task.due_time = ""
    elif body.due_date is not None:
        task.due_date = body.due_date
    for field in ("title", "description", "due_time", "priority", "recurrence"):
        value = getattr(body, field)
        if value is not None:
            setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return _outs(db, [task])[0]


@router.post("/{task_id}/complete", response_model=CompleteOut)
def complete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    if task.completed_at is not None:  # iki kez tıklama: ikinci kopya açılmaz
        return CompleteOut(task=_outs(db, [task])[0])
    task.completed_at = datetime.utcnow()
    nxt = None
    if task.recurrence != "none":
        nxt = Task(
            organization_id=task.organization_id,
            created_by_user_id=task.created_by_user_id,
            assignee_user_id=task.assignee_user_id,
            lead_id=task.lead_id,
            title=task.title,
            description=task.description,
            due_date=next_due_date(task.due_date, task.recurrence, local_today()),
            due_time=task.due_time,
            priority=task.priority,
            recurrence=task.recurrence,
            source=task.source,
            recurred_from_id=task.id,
        )
        db.add(nxt)
    db.commit()
    db.refresh(task)
    if nxt is not None:
        db.refresh(nxt)
    outs = _outs(db, [task] + ([nxt] if nxt else []))
    return CompleteOut(task=outs[0], next_task=outs[1] if nxt else None)


@router.post("/{task_id}/reopen", response_model=TaskOut)
def reopen_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    task.completed_at = None
    db.commit()
    db.refresh(task)
    return _outs(db, [task])[0]


@router.delete("/{task_id}", status_code=204)
def archive_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    task.archived_at = datetime.utcnow()
    db.commit()
