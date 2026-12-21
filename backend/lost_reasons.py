"""Durum "Olumsuz" olan lead'ler için sabit sebep listesi.

Anahtarlar veritabanında saklanır; Türkçe/İngilizce etiketler arayüzde (frontend i18n) tutulur.
Boş string = sebep belirtilmedi.
"""

VALID_OLUMSUZ_SEBEPLER: frozenset[str] = frozenset(
    {
        "",
        "fiyat",  # fiyat yüksek / bütçe yok
        "ilgisiz",  # ilgilenmiyor / ihtiyaç duymuyor
        "mevcut_sistem",  # zaten bir sistem kullanıyor
        "yanlis_kisi",  # yanlış kişi veya numara / karar verici değil
        "zamani_degil",  # şimdilik zamanı değil
        "cevap_yok",  # cevap vermedi, kapatıldı
        "demo_sessiz",  # demo istedi/aldı, sonra dönmedi
        "diger",
    }
)


OLUMSUZ_SEBEP_TR: dict[str, str] = {
    "fiyat": "Fiyat yüksek / bütçe yok",
    "ilgisiz": "İlgilenmiyor / ihtiyacı yok",
    "mevcut_sistem": "Zaten bir sistem kullanıyor",
    "yanlis_kisi": "Yanlış kişi / numara",
    "zamani_degil": "Şimdilik zamanı değil",
    "cevap_yok": "Cevap vermedi, kapatıldı",
    "demo_sessiz": "Demodan sonra dönmedi",
    "diger": "Diğer",
}


def olumsuz_sebep_label(sebep: str | None) -> str:
    """Aktivite geçmişinde göstermek için Türkçe etiket (bilinmeyen anahtar olduğu gibi döner)."""
    key = (sebep or "").strip()
    return OLUMSUZ_SEBEP_TR.get(key, key)


def normalize_olumsuz_sebep(durum: str | None, sebep: str | None) -> str:
    """Sebep yalnızca durum 'Olumsuz' iken tutulur; geçersiz değer boşa çekilir."""
    if durum != "Olumsuz":
        return ""
    value = (sebep or "").strip()
    return value if value in VALID_OLUMSUZ_SEBEPLER else ""
