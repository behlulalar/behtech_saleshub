"""Görev panoları ve sütunları — çalışma alanı tasarımı K2 (Trello tarzı).

- personal pano: yalnızca sahibi görür ve düzenler.
- team pano: kuruluştaki herkes görür, kart ekler/taşır; panoyu ve sütunları yalnızca şirket sahibi açar/değiştirir.
- Silme yok: pano arşivlenir, üzerindeki kartlar panosuz görev olarak kalır. Sütun yalnızca boşsa silinir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy.orm import Session

from auth import verify_token
from database import Board, BoardColumn, Task, User, get_db
from roles import ROLE_OWNER, get_org_id
from tasks import TaskOut, _outs, board_columns, visible_board

router = APIRouter()

DEFAULT_COLUMNS = (("Yapılacak", False), ("Yapılıyor", False), ("Bitti", True))
MAX_BOARDS_PER_ORG = 50
MAX_COLUMNS_PER_BOARD = 12
DONE_CARDS_SHOWN = 30


def _clean(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("Ad boş olamaz")
    return v


BoardName = Annotated[str, Field(min_length=1, max_length=120), AfterValidator(_clean)]
ColumnName = Annotated[str, Field(min_length=1, max_length=80), AfterValidator(_clean)]


class BoardIn(BaseModel):
    name: BoardName
    kind: Literal["personal", "team"] = "personal"


class BoardPatch(BaseModel):
    name: Optional[BoardName] = None
    position: Optional[int] = Field(None, ge=0)


class ColumnIn(BaseModel):
    name: ColumnName
    is_done_column: bool = False


class ColumnPatch(BaseModel):
    name: Optional[ColumnName] = None
    position: Optional[int] = Field(None, ge=0)
    is_done_column: Optional[bool] = None


class ColumnOut(BaseModel):
    id: int
    name: str
    position: int
    is_done_column: bool


class BoardOut(BaseModel):
    id: int
    name: str
    kind: str
    owner_user_id: int
    can_manage: bool
    columns: list[ColumnOut]


class MemberOut(BaseModel):
    id: int
    name: str


class BoardDetail(BoardOut):
    tasks: list[TaskOut]
    members: list[MemberOut]


def _can_manage(board: Board, user: User) -> bool:
    if board.kind == "personal":
        return board.owner_user_id == user.id
    return user.role == ROLE_OWNER and get_org_id(user) == board.organization_id


def _require_manage(board: Board, user: User) -> None:
    if not _can_manage(board, user):
        raise HTTPException(status_code=403, detail="Bu panoyu yalnızca sahibi düzenleyebilir")


def _board_out(db: Session, board: Board, user: User) -> BoardOut:
    return BoardOut(
        id=board.id,
        name=board.name,
        kind=board.kind,
        owner_user_id=board.owner_user_id,
        can_manage=_can_manage(board, user),
        columns=[ColumnOut(id=c.id, name=c.name, position=c.position, is_done_column=c.is_done_column) for c in board_columns(db, board.id)],
    )


def _members(db: Session, board: Board, user: User) -> list[MemberOut]:
    if board.kind == "personal":
        return [MemberOut(id=user.id, name=user.display_name or user.username)]
    org_id = board.organization_id
    rows = db.query(User).filter((User.id == org_id) | (User.owner_id == org_id)).order_by(User.id).all()
    return [MemberOut(id=u.id, name=u.display_name or u.username) for u in rows]


def _column_or_404(db: Session, user: User, column_id: int) -> tuple[Board, BoardColumn]:
    col = db.get(BoardColumn, column_id)
    if not col:
        raise HTTPException(status_code=404, detail="Sütun bulunamadı")
    return visible_board(db, user, col.board_id), col


def _renumber(columns: list[BoardColumn]) -> None:
    for pos, col in enumerate(columns):
        col.position = pos


@router.get("", response_model=list[BoardOut])
def list_boards(db: Session = Depends(get_db), user: User = Depends(verify_token)):
    org_id = get_org_id(user)
    rows = (
        db.query(Board)
        .filter(
            Board.organization_id == org_id,
            Board.archived_at.is_(None),
            (Board.kind == "team") | (Board.owner_user_id == user.id),
        )
        .order_by(Board.position, Board.id)
        .all()
    )
    return [_board_out(db, b, user) for b in rows]


@router.post("", response_model=BoardOut, status_code=201)
def create_board(body: BoardIn, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    org_id = get_org_id(user)
    if body.kind == "team":
        if user.role != ROLE_OWNER:
            raise HTTPException(status_code=403, detail="Ekip panosunu şirket sahibi açar")
        if (user.account_type or "company") != "company":
            raise HTTPException(status_code=400, detail="Ekip panosu şirket hesaplarında var")
    count = db.query(Board).filter(Board.organization_id == org_id, Board.archived_at.is_(None)).count()
    if count >= MAX_BOARDS_PER_ORG:
        raise HTTPException(status_code=400, detail="Pano sınırına ulaşıldı")
    board = Board(organization_id=org_id, owner_user_id=user.id, name=body.name, kind=body.kind, position=count)
    db.add(board)
    db.flush()
    for pos, (name, done) in enumerate(DEFAULT_COLUMNS):
        db.add(BoardColumn(board_id=board.id, name=name, position=pos, is_done_column=done))
    db.commit()
    db.refresh(board)
    return _board_out(db, board, user)


@router.get("/{board_id}", response_model=BoardDetail)
def get_board(board_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    board = visible_board(db, user, board_id)
    base = _board_out(db, board, user)
    done_ids = {c.id for c in base.columns if c.is_done_column}
    rows = (
        db.query(Task)
        .filter(Task.board_id == board.id, Task.archived_at.is_(None))
        .order_by(Task.column_id, Task.position, Task.id)
        .all()
    )
    # Bitti sütunlarında yalnızca son kartlar (pano zamanla şişmesin)
    shown, done_seen = [], {}
    for task in sorted(rows, key=lambda t: (t.completed_at or datetime.min), reverse=True):
        if task.column_id in done_ids:
            done_seen[task.column_id] = done_seen.get(task.column_id, 0) + 1
            if done_seen[task.column_id] > DONE_CARDS_SHOWN:
                continue
        shown.append(task)
    shown.sort(key=lambda t: (t.position, t.id))
    return BoardDetail(**base.model_dump(), tasks=_outs(db, shown), members=_members(db, board, user))


@router.patch("/{board_id}", response_model=BoardOut)
def update_board(board_id: int, body: BoardPatch, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    board = visible_board(db, user, board_id)
    _require_manage(board, user)
    if body.name is not None:
        board.name = body.name
    if body.position is not None:
        board.position = body.position
    db.commit()
    db.refresh(board)
    return _board_out(db, board, user)


@router.delete("/{board_id}", status_code=204)
def archive_board(board_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    """Panoyu arşivler; kartları kaybolmaz, panosuz görev olarak listede kalır."""
    board = visible_board(db, user, board_id)
    _require_manage(board, user)
    board.archived_at = datetime.utcnow()
    db.query(Task).filter(Task.board_id == board.id).update(
        {Task.board_id: None, Task.column_id: None, Task.position: 0}, synchronize_session=False
    )
    db.commit()


@router.post("/{board_id}/columns", response_model=ColumnOut, status_code=201)
def add_column(board_id: int, body: ColumnIn, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    board = visible_board(db, user, board_id)
    _require_manage(board, user)
    cols = board_columns(db, board.id)
    if len(cols) >= MAX_COLUMNS_PER_BOARD:
        raise HTTPException(status_code=400, detail="Sütun sınırına ulaşıldı")
    # Yeni açık sütun "bitti" sütunlarının önüne girer
    insert_at = next((i for i, c in enumerate(cols) if c.is_done_column), len(cols)) if not body.is_done_column else len(cols)
    col = BoardColumn(board_id=board.id, name=body.name, is_done_column=body.is_done_column)
    cols.insert(insert_at, col)
    db.add(col)
    _renumber(cols)
    db.commit()
    db.refresh(col)
    return ColumnOut(id=col.id, name=col.name, position=col.position, is_done_column=col.is_done_column)


@router.patch("/columns/{column_id}", response_model=ColumnOut)
def update_column(column_id: int, body: ColumnPatch, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    board, col = _column_or_404(db, user, column_id)
    _require_manage(board, user)
    cols = board_columns(db, board.id)
    if body.is_done_column is False and col.is_done_column and sum(c.is_done_column for c in cols) == 1:
        has_done_cards = db.query(Task.id).filter(Task.column_id == col.id, Task.completed_at.isnot(None)).first()
        if has_done_cards:
            raise HTTPException(status_code=400, detail="Tamamlanmış kartları olan son 'bitti' sütunu değiştirilemez")
    if body.name is not None:
        col.name = body.name
    if body.is_done_column is not None:
        col.is_done_column = body.is_done_column
    if body.position is not None:
        cols = [c for c in cols if c.id != col.id]
        cols.insert(min(body.position, len(cols)), col)
        _renumber(cols)
    db.commit()
    db.refresh(col)
    return ColumnOut(id=col.id, name=col.name, position=col.position, is_done_column=col.is_done_column)


@router.delete("/columns/{column_id}", status_code=204)
def delete_column(column_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)):
    board, col = _column_or_404(db, user, column_id)
    _require_manage(board, user)
    if db.query(Task.id).filter(Task.column_id == col.id, Task.archived_at.is_(None)).first():
        raise HTTPException(status_code=400, detail="Sütunda kart var; önce kartları taşıyın")
    cols = [c for c in board_columns(db, board.id) if c.id != col.id]
    if not cols:
        raise HTTPException(status_code=400, detail="Panoda en az bir sütun kalmalı")
    db.delete(col)
    _renumber(cols)
    db.commit()
