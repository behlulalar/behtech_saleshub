"""Ürün kataloğu ve lead'e yapılandırılmış teklif — ajan tasarımı §14, adım 0.

- Ürün: ad, açıklama, hedef sektör (lead kategorisi), para birimi; abonelik süresine göre liste fiyatları
  (aylık, 3 ay, 6 ay, yıllık — her fiyat o sürenin toplam tutarıdır).
- Silme yok: ürün arşivlenir; eski tekliflerde adı görünmeye devam eder.
- Teklif: lead'e ürün + süre + fiyat + tarih bağlanır. Fiyat verilmezse katalog fiyatı yazılır; indirimli fiyat
  elle girilebilir. Teklif anındaki fiyat saklanır, katalog sonradan değişse de teklif değişmez.
- Fiyatlar hassas bilgi: katalog ve teklif uçları yalnızca şirket sahibine açık (lead yanıtında çalışana gizlenir).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AfterValidator, BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from activities import log_activity
from app_timezone import local_today
from database import Lead, Product, ProductPrice, User, get_db
from intelligence.business_events import OFFER_SENT, emit_business_event
from roles import get_org_id, require_owner

router = APIRouter()
lead_offer_router = APIRouter()

VALID_MONTHS = (1, 3, 6, 12)
MONTHS_LABEL = {1: "Aylık", 3: "3 ay", 6: "6 ay", 12: "Yıllık"}
MAX_PRODUCTS_PER_ORG = 100
MAX_PRICE = Decimal("10000000")


def _clean(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("Ad boş olamaz")
    return v


ProductName = Annotated[str, Field(min_length=1, max_length=120), AfterValidator(_clean)]
Months = Literal[1, 3, 6, 12]
Price = Annotated[Decimal, Field(ge=0, le=MAX_PRICE, max_digits=12, decimal_places=2)]


class PriceIn(BaseModel):
    months: Months
    price: Price


class ProductIn(BaseModel):
    name: ProductName
    description: str = Field("", max_length=2000)
    category: str = Field("", max_length=50)
    currency: Literal["TRY", "USD", "EUR"] = "TRY"
    prices: list[PriceIn] = Field(default_factory=list, max_length=4)

    @field_validator("prices")
    @classmethod
    def _unique_months(cls, v: list[PriceIn]) -> list[PriceIn]:
        months = [p.months for p in v]
        if len(months) != len(set(months)):
            raise ValueError("Aynı süre için birden fazla fiyat girilemez")
        return sorted(v, key=lambda p: p.months)


class PriceOut(BaseModel):
    months: int
    label: str
    price: float
    monthly: float  # aylık karşılığı, karşılaştırma için


class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    category: str
    currency: str
    archived: bool
    prices: list[PriceOut]


class OfferIn(BaseModel):
    product_id: int
    months: Months
    price: Optional[Price] = None  # boşsa katalog fiyatı
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class OfferOut(BaseModel):
    product_id: Optional[int]
    product_name: str
    months: Optional[int]
    price: Optional[float]
    currency: str
    date: str
    text: str


def format_money(amount: Decimal | float, currency: str) -> str:
    """1234.5 → "1.234,50 TRY" (Türkçe gösterim)."""
    whole, frac = f"{Decimal(str(amount)):.2f}".split(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    return f"{'.'.join(groups)},{frac} {currency}"


def offer_text(product_name: str, months: int, price: Decimal | float, currency: str) -> str:
    return f"{product_name} · {MONTHS_LABEL.get(months, f'{months} ay')} · {format_money(price, currency)}"


def _prices(db: Session, product_id: int) -> list[ProductPrice]:
    return (
        db.query(ProductPrice)
        .filter(ProductPrice.product_id == product_id)
        .order_by(ProductPrice.months)
        .all()
    )


def _out(db: Session, product: Product) -> ProductOut:
    return ProductOut(
        id=product.id,
        name=product.name,
        description=product.description or "",
        category=product.category or "",
        currency=product.currency or "TRY",
        archived=product.archived_at is not None,
        prices=[
            PriceOut(
                months=p.months,
                label=MONTHS_LABEL.get(p.months, f"{p.months} ay"),
                price=float(p.price),
                monthly=round(float(p.price) / p.months, 2),
            )
            for p in _prices(db, product.id)
        ],
    )


def _product_or_404(db: Session, org_id: int, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if not product or product.organization_id != org_id:
        raise HTTPException(status_code=404, detail="Ürün bulunamadı")
    return product


def _set_prices(db: Session, product: Product, prices: list[PriceIn]) -> None:
    db.query(ProductPrice).filter(ProductPrice.product_id == product.id).delete()
    for p in prices:
        db.add(ProductPrice(product_id=product.id, months=p.months, price=p.price))


@router.get("", response_model=list[ProductOut])
def list_products(
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
    user: User = Depends(require_owner),
):
    q = db.query(Product).filter(Product.organization_id == get_org_id(user))
    if not include_archived:
        q = q.filter(Product.archived_at.is_(None))
    return [_out(db, p) for p in q.order_by(Product.position, Product.id).all()]


@router.post("", response_model=ProductOut, status_code=201)
def create_product(data: ProductIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org_id = get_org_id(user)
    count = db.query(Product).filter(Product.organization_id == org_id).count()
    if count >= MAX_PRODUCTS_PER_ORG:
        raise HTTPException(status_code=400, detail=f"En fazla {MAX_PRODUCTS_PER_ORG} ürün eklenebilir")
    product = Product(
        organization_id=org_id,
        name=data.name,
        description=data.description.strip(),
        category=data.category.strip(),
        currency=data.currency,
        position=count,
    )
    db.add(product)
    db.flush()
    _set_prices(db, product, data.prices)
    db.commit()
    db.refresh(product)
    return _out(db, product)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, data: ProductIn, db: Session = Depends(get_db), user: User = Depends(require_owner)
):
    product = _product_or_404(db, get_org_id(user), product_id)
    product.name = data.name
    product.description = data.description.strip()
    product.category = data.category.strip()
    product.currency = data.currency
    _set_prices(db, product, data.prices)
    db.commit()
    db.refresh(product)
    return _out(db, product)


@router.post("/{product_id}/archive", response_model=ProductOut)
def archive_product(product_id: int, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    product = _product_or_404(db, get_org_id(user), product_id)
    if product.archived_at is None:
        product.archived_at = datetime.utcnow()
        db.commit()
    return _out(db, product)


@router.post("/{product_id}/unarchive", response_model=ProductOut)
def unarchive_product(product_id: int, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    product = _product_or_404(db, get_org_id(user), product_id)
    if product.archived_at is not None:
        product.archived_at = None
        db.commit()
    return _out(db, product)


def lead_offer(db: Session, lead: Lead) -> OfferOut | None:
    """Lead'in yapılandırılmış teklifi; yoksa None."""
    if lead.teklif_urun_id is None and lead.teklif_fiyat is None:
        return None
    product = db.get(Product, lead.teklif_urun_id) if lead.teklif_urun_id else None
    currency = product.currency if product else "TRY"
    return OfferOut(
        product_id=lead.teklif_urun_id,
        product_name=product.name if product else "",
        months=lead.teklif_sure_ay,
        price=float(lead.teklif_fiyat) if lead.teklif_fiyat is not None else None,
        currency=currency,
        date=lead.teklif_tarihi or "",
        text=lead.teklif or "",
    )


def _lead_or_404(db: Session, org_id: int, lead_id: int) -> Lead:
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.user_id == org_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Kayıt bulunamadı")
    return lead


@lead_offer_router.put("/{lead_id}/offer", response_model=OfferOut)
def set_lead_offer(lead_id: int, data: OfferIn, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    org_id = get_org_id(user)
    lead = _lead_or_404(db, org_id, lead_id)
    product = _product_or_404(db, org_id, data.product_id)
    if product.archived_at is not None:
        raise HTTPException(status_code=400, detail="Arşivlenmiş ürün teklif edilemez")
    price = data.price
    if price is None:
        row = next((p for p in _prices(db, product.id) if p.months == data.months), None)
        if row is None:
            raise HTTPException(status_code=400, detail="Bu süre için katalogda fiyat yok; fiyatı elle girin")
        price = row.price
    text = offer_text(product.name, data.months, price, product.currency)
    lead.teklif_urun_id = product.id
    lead.teklif_sure_ay = data.months
    lead.teklif_fiyat = price
    lead.teklif_tarihi = data.date or local_today().isoformat()
    lead.teklif = text[:255]
    log_activity(
        db,
        user_id=org_id,
        lead_id=lead.id,
        activity_type="teklif_verildi",
        title="Teklif verildi",
        description=text,
    )
    emit_business_event(
        db,
        org_id,
        OFFER_SENT,
        lead_id=lead.id,
        payload={"activity_type": "teklif_verildi", "product_id": product.id, "months": data.months},
    )
    db.commit()
    db.refresh(lead)
    return lead_offer(db, lead)


@lead_offer_router.delete("/{lead_id}/offer", status_code=204)
def clear_lead_offer(lead_id: int, db: Session = Depends(get_db), user: User = Depends(require_owner)):
    lead = _lead_or_404(db, get_org_id(user), lead_id)
    lead.teklif_urun_id = None
    lead.teklif_sure_ay = None
    lead.teklif_fiyat = None
    lead.teklif_tarihi = ""
    db.commit()
