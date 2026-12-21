"""Görevler (yapılacaklar) ve "Bugün" görünümü — çalışma alanı tasarımı K1.

Kurallar (bkz. docs/tasarim/CALISMA-ALANI-VE-KISISELLESTIRME.md):
- Görev kuruluşa aittir; oluşturan ve atanan kişi görür. Ekip panosundaki görevi kuruluştaki herkes görür (K2).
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
from database import Board, BoardColumn, Lead, Task, User, get_db
from roles import get_org_id, is_employee, scope_leads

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
    board_id: Optional[int] = None
    column_id: Optional[int] = None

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
    clear_board: bool = False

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
    board_id: Optional[int] = None
    column_id: Optional[int] = None
    position: int = 0
    completed: bool
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class MoveIn(BaseModel):
    column_id: int
    position: int = Field(0, ge=0)


class CompleteOut(BaseModel):
    task: TaskOut
    next_task: Optional[TaskOut] = None


# --- Yardımcılar ----------------------------------------------------------------------------------


def team_board_ids(db_or_query_session, org_id: int):
    """Kuruluşun (arşivlenmemiş) ekip panolarının id'leri — alt sorgu."""
    return (
        db_or_query_session.query(Board.id)
        .filter(Board.organization_id == org_id, Board.kind == "team", Board.archived_at.is_(None))
        .scalar_subquery()
    )


def _visible(query, user: User):
    org_id = get_org_id(user)
    return query.filter(
        Task.organization_id == org_id,
        Task.archived_at.is_(None),
        or_(
            Task.assignee_user_id == user.id,
            Task.created_by_user_id == user.id,
            Task.board_id.in_(team_board_ids(query.session, org_id)),
        ),
    )


def visible_board(db: Session, user: User, board_id: int) -> Board:
    org_id = get_org_id(user)
    board = (
        db.query(Board)
        .filter(Board.id == board_id, Board.organization_id == org_id, Board.archived_at.is_(None))
        .first()
    )
    if not board or (board.kind != "team" and board.owner_user_id != user.id):
        raise HTTPException(status_code=404, detail="Pano bulunamadı")
    return board


def board_columns(db: Session, board_id: int) -> list[BoardColumn]:
    return db.query(BoardColumn).filter(BoardColumn.board_id == board_id).order_by(BoardColumn.position, BoardColumn.id).all()


def _resolve_place(db: Session, user: User, board_id: int | None, column_id: int | None) -> tuple[int | None, int | None]:
    """Görevin panodaki yeri: pano görünür olmalı, sütun o panonun olmalı; sütun verilmezse ilk sütun."""
    if column_id is not None and board_id is None:
        col = db.query(BoardColumn).filter(BoardColumn.id == column_id).first()
        if not col:
            raise HTTPException(status_code=400, detail="Sütun bulunamadı")
        board_id = col.board_id
    if board_id is None:
        return None, None
    visible_board(db, user, board_id)
    cols = board_columns(db, board_id)
    if not cols:
        raise HTTPException(status_code=400, detail="Panoda sütun yok")
    if column_id is None:
        return board_id, cols[0].id
    if column_id not in {c.id for c in cols}:
        raise HTTPException(status_code=400, detail="Sütun bu panoya ait değil")
    return board_id, column_id


def _end_position(db: Session, column_id: int | None) -> int:
    if column_id is None:
        return 0
    last = db.query(Task.position).filter(Task.column_id == column_id, Task.archived_at.is_(None)).order_by(Task.position.desc()).first()
    return (last[0] + 1) if last else 0


def _sync_column_with_state(db: Session, task: Task) -> None:
    """Panodaki görev tamamlanınca "bitti" sütununa, yeniden açılınca ilk açık sütuna geçer."""
    if task.board_id is None:
        return
    cols = board_columns(db, task.board_id)
    current = next((c for c in cols if c.id == task.column_id), None)
    if task.completed_at is not None and not (current and current.is_done_column):
        target = next((c for c in cols if c.is_done_column), None)
    elif task.completed_at is None and (current is None or current.is_done_column):
        target = next((c for c in cols if not c.is_done_column), None)
    else:
        return
    if target is not None:
        task.column_id = target.id
        task.position = _end_position(db, target.id)


def _get_or_404(db: Session, user: User, task_id: int) -> Task:
    row = _visible(db.query(Task), user).filter(Task.id == task_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Görev bulunamadı")
    return row


def _check_assignee(db: Session, org_id: int, assignee_id: int) -> None:
    member = db.query(User).filter(User.id == assignee_id).first()
    if not member or (member.id != org_id and member.owner_id != org_id):
        raise HTTPException(status_code=400, detail="Görev yalnızca ekibinizden birine atanabilir")


def _check_lead(db: Session, user: User, lead_id: int) -> None:
    if not scope_leads(db.query(Lead.id), user).filter(Lead.id == lead_id).first():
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
        board_id=task.board_id,
        column_id=task.column_id,
        position=task.position or 0,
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

    dashboard = build_dashboard(db, get_org_id(user), assigned_to=user.id if is_employee(user) else None)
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
        _check_lead(db, user, body.lead_id)
    board_id, column_id = _resolve_place(db, user, body.board_id, body.column_id)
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
        board_id=board_id,
        column_id=column_id,
        position=_end_position(db, column_id),
    )
    if column_id is not None and db.get(BoardColumn, column_id).is_done_column:
        task.completed_at = datetime.utcnow()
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
        _check_lead(db, user, body.lead_id)
        task.lead_id = body.lead_id
    if body.clear_board:
        task.board_id, task.column_id, task.position = None, None, 0
    elif body.board_id is not None or body.column_id is not None:
        task.board_id, task.column_id = _resolve_place(db, user, body.board_id, body.column_id)
        task.position = _end_position(db, task.column_id)
        _apply_column_state(db, task)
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


def _complete(db: Session, task: Task) -> Task | None:
    """Görevi tamamlar; tekrarlıysa sonraki kopyayı (aynı panoda, ilk açık sütunda) ekler ve döner."""
    if task.completed_at is not None:
        return None
    task.completed_at = datetime.utcnow()
    _sync_column_with_state(db, task)
    if task.recurrence == "none":
        return None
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
        board_id=task.board_id,
    )
    if task.board_id is not None:
        first_open = next((c for c in board_columns(db, task.board_id) if not c.is_done_column), None)
        nxt.column_id = first_open.id if first_open else None
        nxt.position = _end_position(db, nxt.column_id)
    db.add(nxt)
    return nxt


def _apply_column_state(db: Session, task: Task) -> Task | None:
    """Sütun değişince tamamlanma durumu sütuna uyar ("bitti" sütunu = tamamlandı)."""
    col = db.get(BoardColumn, task.column_id) if task.column_id else None
    if col is None:
        return None
    if col.is_done_column and task.completed_at is None:
        return _complete(db, task)
    if not col.is_done_column and task.completed_at is not None:
        task.completed_at = None
    return None


def _respond_complete(db: Session, task: Task, nxt: Task | None) -> CompleteOut:
    db.commit()
    db.refresh(task)
    if nxt is not None:
        db.refresh(nxt)
    outs = _outs(db, [task] + ([nxt] if nxt else []))
    return CompleteOut(task=outs[0], next_task=outs[1] if nxt else None)


@router.post("/{task_id}/complete", response_model=CompleteOut)
def complete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    return _respond_complete(db, task, _complete(db, task))


@router.post("/{task_id}/reopen", response_model=TaskOut)
def reopen_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    task.completed_at = None
    _sync_column_with_state(db, task)
    db.commit()
    db.refresh(task)
    return _outs(db, [task])[0]


@router.post("/{task_id}/move", response_model=CompleteOut)
def move_task(task_id: int, body: MoveIn, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    """Kartı bir sütuna (aynı ya da başka panoya) ve sıraya taşır; "bitti" sütunu tamamlar."""
    task = _get_or_404(db, user, task_id)
    board_id, column_id = _resolve_place(db, user, None, body.column_id)
    siblings = (
        db.query(Task)
        .filter(Task.column_id == column_id, Task.archived_at.is_(None), Task.id != task.id)
        .order_by(Task.position, Task.id)
        .all()
    )
    index = min(body.position, len(siblings))
    siblings.insert(index, task)
    for pos, row in enumerate(siblings):
        row.position = pos
    task.board_id, task.column_id = board_id, column_id
    nxt = _apply_column_state(db, task)
    return _respond_complete(db, task, nxt)


@router.delete("/{task_id}", status_code=204)
def archive_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    task = _get_or_404(db, user, task_id)
    task.archived_at = datetime.utcnow()
    db.commit()
