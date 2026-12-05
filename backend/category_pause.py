"""Kategori "beklemede" anahtarı.

Beklemedeki bir kategoride:
- YENİ temas durur: durumu "Yeni" olan (hiç aranmamış) lead'ler öncelik listesine ve
  "nitelikli aranmamış lead" sayacına girmez, lead keşfi/içe aktarma o kategori için çalışmaz.
- Ulaşılmış lead'lerin (durumu "Yeni" dışında) takibi, hatırlatmaları ve raporlar AYNEN sürer.
- Lead satırları değiştirilmez; anahtar tek kategori alanıdır ve tek tıkla kapanır.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from database import CategoryModel, Lead

UNCONTACTED_STATUS = "Yeni"


def paused_category_ids(db: Session, org_id: int) -> set[str]:
    rows = (
        db.query(CategoryModel.id)
        .filter(CategoryModel.user_id == org_id, CategoryModel.paused.is_(True))
        .all()
    )
    return {row[0] for row in rows}


def is_category_paused(db: Session, org_id: int, category_id: str | None) -> bool:
    if not category_id:
        return False
    return category_id.strip() in paused_category_ids(db, org_id)


def is_uncontacted(durum: str | None) -> bool:
    return (durum or UNCONTACTED_STATUS) == UNCONTACTED_STATUS


def uncontacted_summary(db: Session, org_id: int) -> dict:
    """Aranmamış lead sayıları; beklemedeki kategoriler ayrı gösterilir.

    "Nitelikli" = aktif (beklemede olmayan) kategoride, telefonu veya Instagram'ı olan lead.
    """
    paused = paused_category_ids(db, org_id)
    rows = (
        db.query(Lead.category, Lead.whatsapp, Lead.instagram)
        .filter(Lead.user_id == org_id, Lead.durum == UNCONTACTED_STATUS)
        .all()
    )
    active = 0
    paused_excluded = 0
    qualified = 0
    for category, whatsapp, instagram in rows:
        if category in paused:
            paused_excluded += 1
            continue
        active += 1
        if (whatsapp or "").strip() or (instagram or "").strip():
            qualified += 1
    return {
        "uncontacted_total": len(rows),
        "uncontacted_active": active,
        "paused_excluded": paused_excluded,
        "qualified_active": qualified,
        "paused_categories": sorted(paused),
    }
