"""Gönderim ayarları: varsayılanlar ve doğrulama. Ayarlar düzenlenebilir; sınırlar güvenlik tavanıdır."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from database import OutreachSettings

MODES = ("off", "dry", "on")  # dry: planlar ama göndermez; on: gönderir

DEFAULTS: dict[str, Any] = {
    "categories": [],  # sahip seçmeden hiçbir kategoriye gönderilmez
    "template_ids": [],
    "window_start": "18:30",
    "window_end": "20:30",
    "daily_cap": 20,
    "warmup_start_cap": 5,
    "warmup_step": 5,
    "warmup_start": None,  # ilk onay gününde kendiliğinden yazılır (ISO tarih)
    "min_delay_min": 4,
    "max_delay_min": 10,
    "paused": False,
    "auto_approve": False,  # açıksa hazırlanan parti sahibi onayı beklemeden onaylanır
}

HARD_MAX_DAILY_CAP = 40
HARD_MIN_DELAY = 2
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def load_config(row: OutreachSettings | None) -> dict[str, Any]:
    cfg = dict(DEFAULTS)
    if row:
        try:
            cfg.update(json.loads(row.config_json or "{}"))
        except ValueError:
            pass
    return cfg


def validate_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Bilinmeyen anahtarı atar, sınırları denetler; ValueError Türkçe mesaj taşır."""
    out = {k: cfg.get(k, DEFAULTS[k]) for k in DEFAULTS}
    for key in ("window_start", "window_end"):
        if not isinstance(out[key], str) or not _HHMM.match(out[key]):
            raise ValueError("Saat SS:DD biçiminde olmalı")
    if minutes(out["window_end"]) - minutes(out["window_start"]) < 30:
        raise ValueError("Gönderim penceresi en az 30 dakika olmalı")
    for key, lo, hi in (
        ("daily_cap", 1, HARD_MAX_DAILY_CAP),
        ("warmup_start_cap", 1, HARD_MAX_DAILY_CAP),
        ("warmup_step", 0, 20),
        ("min_delay_min", HARD_MIN_DELAY, 120),
        ("max_delay_min", HARD_MIN_DELAY, 180),
    ):
        if not isinstance(out[key], int) or isinstance(out[key], bool) or not lo <= out[key] <= hi:
            raise ValueError(f"{key}: {lo}–{hi} arası olmalı")
    if out["max_delay_min"] < out["min_delay_min"]:
        raise ValueError("En uzun bekleme, en kısa beklemeden küçük olamaz")
    for key in ("categories", "template_ids"):
        if not isinstance(out[key], list) or len(out[key]) > 50:
            raise ValueError(f"{key} bir liste olmalı")
    out["categories"] = [str(c) for c in out["categories"]]
    out["template_ids"] = [int(t) for t in out["template_ids"]]
    out["paused"] = bool(out["paused"])
    out["auto_approve"] = bool(out["auto_approve"])
    return out
