"""Olumsuz sebebi normalizasyonu (saf mantık, veritabanı gerekmez)."""

from lost_reasons import (
    OLUMSUZ_SEBEP_TR,
    VALID_OLUMSUZ_SEBEPLER,
    normalize_olumsuz_sebep,
    olumsuz_sebep_label,
)


def test_keeps_valid_reason_only_when_status_is_olumsuz():
    assert normalize_olumsuz_sebep("Olumsuz", "fiyat") == "fiyat"
    assert normalize_olumsuz_sebep("Müşteri", "fiyat") == ""
    assert normalize_olumsuz_sebep("Yeni", "ilgisiz") == ""


def test_invalid_or_empty_reason_becomes_empty():
    assert normalize_olumsuz_sebep("Olumsuz", "uydurma") == ""
    assert normalize_olumsuz_sebep("Olumsuz", None) == ""
    assert normalize_olumsuz_sebep("Olumsuz", "  ") == ""


def test_reason_is_trimmed():
    assert normalize_olumsuz_sebep("Olumsuz", " diger ") == "diger"


def test_every_valid_reason_has_turkish_label():
    for key in VALID_OLUMSUZ_SEBEPLER - {""}:
        assert key in OLUMSUZ_SEBEP_TR


def test_label_falls_back_to_raw_key():
    assert olumsuz_sebep_label("fiyat") == "Fiyat yüksek / bütçe yok"
    assert olumsuz_sebep_label("bilinmeyen") == "bilinmeyen"
    assert olumsuz_sebep_label(None) == ""
