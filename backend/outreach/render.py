"""Şablon doldurma ve numara biçimi (arayüzdeki messageTemplates.ts / utils.ts ile aynı kurallar)."""

from __future__ import annotations

import re
from typing import Optional


def _tr_upper(s: str) -> str:
    return s.replace("i", "İ").replace("ı", "I").upper()


def _tr_lower(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def to_msisdn(value: Optional[str]) -> Optional[str]:
    """905XXXXXXXXX; yalnızca cep numaraları (5 ile başlayan) döner, sabit hat ve çöp None."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("90") and len(digits) == 12:
        national = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        national = digits[1:]
    elif len(digits) == 10:
        national = digits
    else:
        return None
    return f"90{national}" if national.startswith("5") else None


def format_hitap(yetkili: str, isletme_adi: str) -> str:
    raw = (yetkili or "").strip()
    if not raw:
        return (isletme_adi or "").strip() or "Merhaba"
    title = "hanım" if re.search(r"\s+han[ıiIİ]m$", raw, flags=re.I) else "bey"
    without = re.sub(r"\s+(bey|han[ıiIİ]m)$", "", raw, flags=re.I).strip()
    first = (without.split() or [without])[0].strip()
    if not first:
        return "Merhaba"
    return f"{_tr_upper(first[0])}{_tr_lower(first[1:])} {title}"


def format_salamlama(yetkili: str, isletme_adi: str) -> str:
    hitap = format_hitap(yetkili, isletme_adi)
    if hitap == "Merhaba":
        return "Merhaba"
    return "Merhaba " + re.sub(r"\s(bey|hanım)$", lambda m: f" {m.group(1).capitalize()}", hitap)


def fill_template(body: str, *, yetkili: str, isletme_adi: str, sehir: str, personel_adi: str) -> str:
    values = {
        "yetkili": yetkili or isletme_adi,
        "isletme_adi": isletme_adi,
        "sehir": sehir,
        "hitap": format_hitap(yetkili, isletme_adi),
        "salamlama": format_salamlama(yetkili, isletme_adi),
        "personel_adi": personel_adi,
    }
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), body)


def unresolved_variables(text: str) -> list[str]:
    return re.findall(r"\{(\w+)\}", text)
