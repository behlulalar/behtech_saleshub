"""Kategori "beklemede" anahtarının saf mantığı (veritabanı gerekmez)."""

from category_pause import is_uncontacted


def test_new_and_empty_status_count_as_uncontacted():
    assert is_uncontacted("Yeni")
    assert is_uncontacted(None)
    assert is_uncontacted("")


def test_contacted_statuses_are_not_uncontacted():
    for status in (
        "İletişime Geçildi",
        "Demo Gönderildi",
        "Teklif Verildi",
        "Müşteri",
        "Olumsuz",
        "Cevap Yok",
        "Takip Bekliyor",
    ):
        assert not is_uncontacted(status)
