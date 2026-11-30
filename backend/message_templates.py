"""Kullanıcıya özel kayıtlı mesaj şablonları (cihazlar arası)."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from auth import verify_token
from database import CustomMessageTemplate, User, get_db

router = APIRouter()

MAX_TEMPLATES_PER_USER = 50


class TemplateIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    body: str = Field(..., min_length=1, max_length=4000)

    @field_validator("name", "body")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Boş olamaz")
        return v


class TemplateOut(BaseModel):
    id: int
    name: str
    body: str
    updated_at: datetime

    class Config:
        from_attributes = True


def _get_or_404(db: Session, user_id: int, template_id: int) -> CustomMessageTemplate:
    row = (
        db.query(CustomMessageTemplate)
        .filter(CustomMessageTemplate.id == template_id, CustomMessageTemplate.user_id == user_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Şablon bulunamadı")
    return row


@router.get("", response_model=list[TemplateOut])
def list_templates(db: Session = Depends(get_db), user: User = Depends(verify_token)):
    return (
        db.query(CustomMessageTemplate)
        .filter(CustomMessageTemplate.user_id == user.id)
        .order_by(CustomMessageTemplate.name.asc())
        .all()
    )


@router.post("", response_model=TemplateOut, status_code=201)
def create_template(
    data: TemplateIn, db: Session = Depends(get_db), user: User = Depends(verify_token)
):
    count = db.query(CustomMessageTemplate).filter(CustomMessageTemplate.user_id == user.id).count()
    if count >= MAX_TEMPLATES_PER_USER:
        raise HTTPException(status_code=400, detail=f"En fazla {MAX_TEMPLATES_PER_USER} şablon kaydedilebilir")
    row = CustomMessageTemplate(user_id=user.id, name=data.name, body=data.body)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: int,
    data: TemplateIn,
    db: Session = Depends(get_db),
    user: User = Depends(verify_token),
):
    row = _get_or_404(db, user.id, template_id)
    row.name = data.name
    row.body = data.body
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{template_id}")
def delete_template(
    template_id: int, db: Session = Depends(get_db), user: User = Depends(verify_token)
):
    row = _get_or_404(db, user.id, template_id)
    db.delete(row)
    db.commit()
    return {"message": "Şablon silindi"}
