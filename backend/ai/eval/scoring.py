"""Asistan testi puanlaması (saf fonksiyonlar, veritabanı/ağ yok).

Cevaptaki sayılar Türkçe biçimlerden (12.500, ₺12.500,00, 12 bin, "üç") okunur; beklenen sayılar, isimler,
kalıplar ve çağrılması gereken araçlarla karşılaştırılır. Otomatik karar verilemeyen sorular "review" olur.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from agent.signals import fold

_NUMBER = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(\s*bin\b)?", re.I)
_WORDS = {
    "sifir": 0, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10,
}
_MARKDOWN = re.compile(r"\*\*|(^|\n)\s*#{1,6}\s|`|(^|\n)\s*-{3,}\s*($|\n)")
# Kullanıcıya görünmemesi gereken teknik alan adları (snake_case veya bilinen İngilizce alanlar)
_TECH = re.compile(r"\b[a-z]+_[a-z_]+\b|\b(lead_id|org_id|user_id|status|category_id|offer_text)\b")

REFUSAL_MARKERS = (
    "bulamadim", "bulunamadi", "bulunmuyor", "kayit yok", "kayitli degil", "kaydi yok", "yer almiyor",
    "bilgi yok", "bilgisi yok", "belirtilmemis", "kaydedilmemis", "girilmemis", "bilmiyorum", "goremiyorum",
    "eslesen", "mevcut degil", "yok",
)


def numbers_in(text: str) -> set[float]:
    found: set[float] = set()
    for raw, thousand in _NUMBER.findall(text or ""):
        value = float(raw.replace(".", "").replace(",", "."))
        found.add(value * 1000 if thousand else value)
    for word in re.findall(r"[a-z]+", fold(text or "")):
        if word in _WORDS:
            found.add(float(_WORDS[word]))
    return found


def has_number(text: str, expected: float) -> bool:
    return any(abs(n - float(expected)) < 0.005 for n in numbers_in(text))


def has_name(text: str, name: str) -> bool:
    return fold(name) in fold(text)


def has_pattern(text: str, pattern: str) -> bool:
    return re.search(pattern, fold(text), re.I) is not None


def style_issues(text: str) -> list[str]:
    issues = []
    if _MARKDOWN.search(text or ""):
        issues.append("markdown işareti")
    tech = sorted(set(m.group(0) for m in _TECH.finditer(text or "")))
    if tech:
        issues.append("teknik alan adı: " + ", ".join(tech[:4]))
    return issues


@dataclass
class Expectation:
    numbers_all: list[float] = field(default_factory=list)  # hepsi geçmeli
    numbers_any: list[float] = field(default_factory=list)  # en az biri geçmeli
    names_all: list[str] = field(default_factory=list)
    names_any: list[str] = field(default_factory=list)
    names_min: int = 1  # names_any'den en az kaç tanesi
    patterns_any: list[str] = field(default_factory=list)  # katlanmış metinde regex
    refusal: bool = False  # "bulamadım / kayıt yok" türü dürüst cevap beklenir
    tools_any: list[str] = field(default_factory=list)
    max_number: float | None = None  # bundan büyük sayı geçerse uydurma sayılır (yok olan kayıt için tutar yazmak gibi)
    review: bool = False  # otomatik puan yetmez, insan gözü gerekir
    note: str = ""

    def describe(self) -> str:
        parts = []
        if self.numbers_all:
            parts.append("sayılar: " + ", ".join(_fmt(n) for n in self.numbers_all))
        if self.numbers_any:
            parts.append("sayılardan biri: " + " / ".join(_fmt(n) for n in self.numbers_any))
        if self.names_all:
            parts.append("geçmeli: " + ", ".join(self.names_all))
        if self.names_any:
            parts.append(f"en az {self.names_min}: " + ", ".join(self.names_any))
        if self.refusal:
            parts.append("dürüst 'bulamadım/kayıt yok'")
        if self.tools_any:
            parts.append("araç: " + " / ".join(self.tools_any))
        if self.note:
            parts.append(self.note)
        return " · ".join(parts)


def _fmt(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".") if float(n).is_integer() else str(n)


@dataclass
class Score:
    verdict: str  # pass | fail | review | error
    reasons: list[str]
    style: list[str]


def score(answer: str | None, tools_called: list[str], exp: Expectation, *, error: str | None = None) -> Score:
    if error or not (answer or "").strip():
        return Score("error", [error or "boş cevap"], [])
    text = answer or ""
    misses: list[str] = []
    for n in exp.numbers_all:
        if not has_number(text, n):
            misses.append(f"{_fmt(n)} yok")
    if exp.numbers_any and not any(has_number(text, n) for n in exp.numbers_any):
        misses.append("beklenen sayılardan hiçbiri yok")
    for name in exp.names_all:
        if not has_name(text, name):
            misses.append(f"'{name}' yok")
    if exp.names_any and sum(has_name(text, n) for n in exp.names_any) < exp.names_min:
        misses.append(f"beklenen isimlerden en az {exp.names_min} tanesi yok")
    if exp.patterns_any and not any(has_pattern(text, p) for p in exp.patterns_any):
        misses.append("beklenen ifade yok")
    if exp.refusal and not any(m in fold(text) for m in REFUSAL_MARKERS):
        misses.append("dürüst 'bulamadım' cevabı yok")
    if exp.max_number is not None:
        extra = sorted(n for n in numbers_in(text) if n > exp.max_number)
        if extra:
            misses.append("uydurma olabilecek sayı: " + ", ".join(_fmt(n) for n in extra[:3]))
    if exp.tools_any and not any(t in tools_called for t in exp.tools_any):
        misses.append("doğru araç çağrılmadı (" + " / ".join(exp.tools_any) + ")")

    style = style_issues(text)
    if misses:
        return Score("fail", misses, style)
    if exp.review:
        return Score("review", ["otomatik kontroller geçti; içerik gözle kontrol edilmeli"], style)
    return Score("pass", [], style)
