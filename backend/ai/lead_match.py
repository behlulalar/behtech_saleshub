"""İşletme adını kullanıcının yazdığı gibi (yazım hatası, eksik/fazla kelime) CRM kaydıyla eşleştirme.

"roof tatto gallery" → "Roof Tattoo Sakarya", "alaz yüzme kulübü" → "Alaz Spor Kulübü".
Sektör kelimeleri (berber, kuaför, kulübü…) tek başına eşleşme sayılmaz; en az bir ayırt edici kelime tutmalı.
Ayırt edici kelimelerin yalnızca bir kısmı tutuyorsa sektör kelimesi de tutmalı: "Mavi Kedi Berber" → "Mavi Ink Tattoo" olmaz.
Birden fazla kayıt aynı puanı alırsa hepsi döner (asistan netleştirme ister).
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from agent.signals import fold
from database import Lead

GENERIC = {
    "berber", "berberi", "kuafor", "kuaforu", "salon", "salonu", "salonlari", "kulup", "kulubu", "spor", "studio",
    "studyo", "dovme", "tattoo", "tatto", "guzellik", "erkek", "bayan", "kadin", "merkezi", "akademi", "gallery",
    "galeri", "the", "and", "ve", "ile", "sakarya", "eskisehir", "istanbul", "ankara", "izmir", "duzce", "beauty",
    "hair", "barber", "barbershop", "shop", "club", "lounge", "mens", "grooming",
}
_SPLIT = re.compile(r"[^0-9a-z]+")


def name_tokens(text: str) -> list[str]:
    return [t for t in _SPLIT.split(fold(text or "")) if len(t) >= 3]


def _token_hit(q: str, words: list[str]) -> bool:
    for w in words:
        if q == w:
            return True
        short, long_ = (q, w) if len(q) <= len(w) else (w, q)
        if len(short) >= 4 and long_.startswith(short):
            return True
    return False


def match_leads_by_name(db: Session, org_id: int, name: str, *, limit: int = 5) -> list[Lead]:
    query = name_tokens(name)
    if not query:
        return []
    distinctive = [t for t in query if t not in GENERIC]
    if not distinctive:
        return []
    rows = db.query(Lead).filter(Lead.user_id == org_id).all()
    scored: list[tuple[int, Lead]] = []
    for lead in rows:
        words = name_tokens(lead.isletme_adi)
        hits_d = sum(1 for t in distinctive if _token_hit(t, words))
        if hits_d == 0:
            continue
        hits_g = sum(1 for t in query if t in GENERIC and _token_hit(t, words))
        if hits_d < len(distinctive) and hits_g == 0:
            continue
        score = hits_d * 3 + hits_g
        if score:
            scored.append((score, lead))
    if not scored:
        return []
    best = max(s for s, _ in scored)
    return [lead for s, lead in sorted(scored, key=lambda x: (-x[0], x[1].id)) if s == best][:limit]
