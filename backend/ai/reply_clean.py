"""Asistan cevabını kullanıcıya gitmeden temizler: Markdown işaretleri ve teknik alan adları.

Model talimata uymasa bile (Nemotron sık sık **kalın**, # başlık, `kod` ve "idle", "diagnosis",
"rejection_reason" gibi kelimeler yazıyor) kullanıcı düz, Türkçe metin görür.
"""

from __future__ import annotations

import re

_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__", re.S)
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])")
_HEADING = re.compile(r"^[ \t]*#{1,6}[ \t]+", re.M)
_RULE = re.compile(r"^[ \t]*([-*_])(?:[ \t]*\1){2,}[ \t]*$\n?", re.M)
_STAR_BULLET = re.compile(r"^([ \t]*)[*•][ \t]+", re.M)
_FENCE = re.compile(r"```[a-zA-Z]*\n?")
_TABLE_SEP = re.compile(r"^[ \t]*\|?[ \t]*:?-{2,}:?[ \t]*(\|[ \t]*:?-{2,}:?[ \t]*)+\|?[ \t]*$\n?", re.M)
_TABLE_ROW = re.compile(r"^[ \t]*\|(.+)\|[ \t]*$", re.M)
_BLANKS = re.compile(r"\n{3,}")

# Önce uzun/özel kalıplar, sonra tek kelimeler. (desen, karşılık)
_TERMS_TR: list[tuple[str, str]] = [
    (r"follow_up_idle", "uzun süredir sessiz"),
    (r"high_severity_diagnosis", "yüksek önemli teşhis"),
    (r"diagnosis_priority", "teşhiste öne çıkıyor"),
    (r"(\d+)\s*gün(?:dür|dir)?\s+idle", r"\1 gündür sessiz"),
    (r"idle[_ ]days\s*[:=]?\s*(\d+)", r"\1 gündür sessiz"),
    (r"idle\s*(\d+)\s*gün", r"\1 gündür sessiz"),
    (r"idle[_ ]days", "sessiz gün sayısı"),
    (r"idle", "sessiz"),
    (r"rejection[_ ]reasons?", "olumsuz sebebi"),
    (r"reason[_ ]codes?\s*[:=]?\s*", ""),
    (r"high[_ ]severity", "yüksek önemli"),
    (r"severity", "önem"),
    (r"diagnos[ie]s", "teşhis"),
    (r"follow[- _]?ups?", "takip"),
    (r"pending[_ ]offers?", "bekleyen teklif"),
    (r"offer[_ ]age[_ ]days", "teklif yaşı (gün)"),
    (r"offer[_ ]amount", "teklif tutarı"),
    (r"offer[_ ]text", "teklif"),
    (r"sales[_ ]amount", "satış tutarı"),
    (r"total[_ ]revenue", "toplam gelir"),
    (r"intelligence[_ ]score", "skor"),
    (r"lead[_ ]id\s*[:=]?\s*\d*", ""),
    (r"category[_ ]id", "kategori"),
]
_TERMS_TR_RE = [(re.compile(rf"\b{p}\b", re.I), r) for p, r in _TERMS_TR]


def _table_row(m: re.Match) -> str:
    cells = [c.strip() for c in m.group(1).split("|")]
    return "- " + " · ".join(c for c in cells if c)


def strip_markdown(text: str) -> str:
    s = _FENCE.sub("", text)
    s = s.replace("`", "")
    s = _TABLE_SEP.sub("", s)
    s = _TABLE_ROW.sub(_table_row, s)
    s = _RULE.sub("", s)
    s = _HEADING.sub("", s)
    s = _BOLD.sub(lambda m: m.group(1) or m.group(2), s)
    s = _ITALIC.sub(r"\1", s)
    s = _STAR_BULLET.sub(r"\1- ", s)
    return s


def humanize_terms(text: str) -> str:
    s = text
    for rx, rep in _TERMS_TR_RE:
        s = rx.sub(rep, s)
    return s


def clean_reply(text: str | None, locale: str = "tr") -> str:
    if not text:
        return text or ""
    s = strip_markdown(text)
    if not str(locale or "tr").lower().startswith("en"):
        s = humanize_terms(s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\(\s*\)", "", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = _BLANKS.sub("\n\n", s)
    return s.strip()
