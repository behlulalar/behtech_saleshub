"""Sinyal ayıklama, işletme eşleştirme ve kanıt (alıntı) doğrulama (saf mantık)."""

from __future__ import annotations

import pytest

from agent import signals as sg
from agent.web_fetch import parse_html

SAMPLE = """<html><head><title>Sultan Berber | Eskişehir</title>
<script src="https://widget.booksy.com/w.js"></script></head><body>
<h1>Sultan Berber</h1><p>Tel: <a href="tel:+905321112233">0532 111 22 33</a></p>
<a href="https://wa.me/905321112233">WhatsApp</a>
<a href="https://www.instagram.com/SultanBerber/">Instagram</a>
<a href="https://www.instagram.com/p/AbC123/">gönderi</a>
<a href="https://www.facebook.com/sharer/sharer.php?u=x">paylaş</a>
<a href="/randevu">Online Randevu Al</a>
<iframe src="https://booksy.com/embed/1"></iframe></body></html>"""


def page(html: str = SAMPLE, url: str = "https://sultanberber.com/"):
    return parse_html(html, url)


def by_type(drafts):
    out: dict[str, list[sg.SignalDraft]] = {}
    for d in drafts:
        out.setdefault(d.signal_type, []).append(d)
    return out


# --- katlama ve yardımcılar ---


def test_fold_handles_turkish_letters():
    assert sg.fold("İSTANBUL Ğüşöç ı") == "istanbul gusoc i"
    assert sg.fold("KUAFÖR") == "kuafor"


def test_distinctive_tokens_drop_generic_words():
    assert sg.distinctive_tokens("Sultan Berber Eskişehir") == ["sultan"]
    assert sg.distinctive_tokens("Erkek Kuaförü") == []
    assert "enes" in sg.distinctive_tokens("Erkek Kuaförü Enes Türk")


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://www.instagram.com/SultanBerber/", "sultanberber"),
        ("https://instagram.com/@ali.berber?hl=tr", "ali.berber"),
        ("https://www.instagram.com/p/AbC123/", None),
        ("https://www.instagram.com/reel/xyz/", None),
        ("https://www.instagram.com/explore/", None),
        ("https://www.instagram.com/", None),
        ("https://example.com/instagram.com/x", None),
    ],
)
def test_instagram_handle(url, expected):
    assert sg.instagram_handle(url) == expected


# --- ayıklama ---


def test_extract_signals_from_sample_page():
    got = by_type(sg.extract_signals(page()))
    assert got[sg.INSTAGRAM][0].value == "@sultanberber" and got[sg.INSTAGRAM][0].confidence == sg.VERIFIED
    assert len(got[sg.INSTAGRAM]) == 1  # /p/ gönderi bağlantısı sayılmaz
    assert got[sg.WHATSAPP][0].value == "905321112233"
    assert got[sg.PHONE][0].value == "905321112233"
    assert got[sg.BOOKING_SYSTEM][0].value == "Booksy" and got[sg.BOOKING_SYSTEM][0].confidence == sg.VERIFIED
    assert got[sg.BOOKING_LINK][0].confidence == sg.INFERRED  # sistem bilinmiyor
    assert sg.FACEBOOK not in got  # paylaş düğmesi Facebook sayfası değildir


def test_every_signal_has_source_and_quote_and_it_verifies():
    p = page()
    drafts = sg.extract_signals(p)
    assert drafts
    for d in drafts:
        assert d.source_url == p.url and d.quote
        assert sg.quote_supported(d, p), d


def test_booking_platform_detected_only_from_resources_too():
    html = "<html><body><script src='https://widget.fresha.com/x.js'></script>Merhaba</body></html>"
    got = by_type(sg.extract_signals(page(html, "https://a.example/")))
    assert got[sg.BOOKING_SYSTEM][0].value == "Fresha"


def test_no_signals_on_plain_page():
    assert sg.extract_signals(page("<html><body><p>Hakkımızda</p></body></html>")) == []


def test_phone_or_message_booking_statement_is_inferred():
    html = "<html><body><p>Randevu için bizi arayın: 0532 000 00 00</p></body></html>"
    got = by_type(sg.extract_signals(page(html, "https://a.example/")))
    assert got["booking_method"][0].confidence == sg.INFERRED
    assert sg.quote_supported(got["booking_method"][0], page(html, "https://a.example/"))


# --- kanıt doğrulama ---


def test_fabricated_quote_is_rejected():
    p = page()
    fake_text = sg.SignalDraft(sg.BOOKING_LINK, "x", sg.INFERRED, "web_page", p.url, "Bu cümle sayfada hiç geçmiyor")
    fake_link = sg.SignalDraft(sg.INSTAGRAM, "@uydurma", sg.VERIFIED, "web_page", p.url, "https://www.instagram.com/uydurma/")
    empty = sg.SignalDraft(sg.PHONE, "123", sg.VERIFIED, "web_page", p.url, "")
    assert not sg.quote_supported(fake_text, p)
    assert not sg.quote_supported(fake_link, p)
    assert not sg.quote_supported(empty, p)


def test_text_quote_matches_regardless_of_case_and_accents():
    p = page("<html><body><p>Randevu için BİZİ ARAYIN</p></body></html>", "https://a.example/")
    d = sg.SignalDraft("booking_method", "x", sg.INFERRED, "web_page", p.url, "randevu için bizi arayın")
    assert sg.quote_supported(d, p)


def test_crm_and_places_signals_are_not_checked_against_the_page():
    p = page()
    assert sg.quote_supported(sg.SignalDraft(sg.WEBSITE, "https://x.example", sg.VERIFIED, "places", "https://maps.google.com/?cid=1", None), p)


# --- işletme eşleştirme (yanlış işletmeye bilgi yazmamak için) ---


def test_page_matches_business_by_phone():
    p = page()
    ok, reason, quote = sg.page_matches_business(p, "Tamamen Farklı Ad", "0532 111 22 33")
    assert ok and reason == "phone"
    # alıntı sayfadaki gerçek yazımdır, bu yüzden kod doğrulamasından geçer
    assert quote == "532 111 22 33"  # son 10 hane, sayfadaki gerçek yazımıyla
    assert sg.quote_supported(sg.SignalDraft(sg.WEBSITE, p.url, sg.VERIFIED, "web_page", p.url, quote), p)


def test_phone_digits_scattered_across_text_do_not_match():
    # 10 hane, birbirinden bağımsız sayılardan toplanıp "telefon" sayılmamalı
    p = page("<html><body><p>Tarih 05 32 ve fiyat 11 12 233 TL</p></body></html>", "https://a.example/")
    assert sg.page_matches_business(p, "Bambaşka", "0532 111 22 33")[0] is False


def test_page_matches_business_by_distinctive_name_token():
    ok, reason, quote = sg.page_matches_business(page(), "Sultan Berber Eskişehir", "")
    assert ok and reason == "name" and "Sultan" in (quote or "")


def test_page_of_another_business_is_rejected():
    ok, reason, quote = sg.page_matches_business(page(), "Kral Kuaför Eskişehir", "0555 000 00 00")
    assert not ok and reason == "no_match" and quote is None


def test_generic_only_name_requires_full_name_and_does_not_match_on_generic_words():
    # "Erkek Kuaförü" yalnızca genel sözcüklerden oluşur: sayfada "kuaför" geçmesi eşleşme sayılmaz
    generic_page = page("<html><title>Başka Kuaför</title><body>Erkek kuaförü hizmeti sunar</body></html>", "https://a.example/")
    ok, reason, _ = sg.page_matches_business(generic_page, "Erkek Kuaförü", "")
    assert ok and reason == "full_name"  # tam ad geçiyor
    other = page("<html><title>Başka</title><body>Saç kesimi</body></html>", "https://a.example/")
    assert sg.page_matches_business(other, "Erkek Kuaförü", "")[0] is False


def test_name_match_requires_every_distinctive_token():
    # "Zzqx" sayfada yok: yalnızca "test" gibi ortak bir sözcük başka işletmeyi eşleştirmemeli
    p = page("<html><title>Eskişehir Berber</title><body>Sakal bakımı test edildi</body></html>")
    assert sg.page_matches_business(p, "Sakal Berber Zzqx Test", "")[0] is False


def test_directory_page_is_not_the_businesss_own_site():
    assert sg.site_looks_own("https://kahvedunyasi.com/", "Ana sayfa", "Kahve Dünyası") is True
    assert sg.site_looks_own("https://www.tikla.com.tr/sektorler/kafe", "Kafeler | Tıkla", "Kahve Dünyası") is False
    # Başlıkta ad geçmesi tek başına yetmez (ör. yemek siparişi sitesi)
    assert sg.site_looks_own("https://www.yemeksepeti.com/restoran/x", "Kahve Dünyası", "Kahve Dünyası") is False
    assert sg.site_looks_own("https://x.com/", "Erkek Kuaförü", "Erkek Kuaförü") is False


def test_short_name_token_must_match_so_similar_names_do_not_collide():
    # "Saloon Sy" ile "Saloon Hy" farklı işletmeler
    assert sg.site_looks_own("https://www.saloonhy.com/", "Saloon HY", "Saloon Sy") is False
    assert sg.site_looks_own("https://www.saloonhy.com/", "Saloon HY", "Saloon Hy") is True


def test_phone_conflict_flags_pages_with_other_mobile_numbers_only():
    p = page("<html><body>Bize ulaşın: 0534 568 38 28 veya 0507 116 74 75</body></html>")
    assert sg.phone_conflict(p, "0555 083 22 26") is True
    assert sg.phone_conflict(p, "0534 568 38 28") is False
    assert sg.phone_conflict(page("<html><body>telefon yok</body></html>"), "0555 083 22 26") is False
    assert sg.phone_conflict(p, "") is False


def test_short_tokens_match_whole_words_only():
    assert sg.has_token("saloon n&n eskisehir easy system", "sy") is False
    assert sg.has_token("saloon sy eskisehir", "sy") is True
    assert sg.has_token("sultanberber", "sultan") is True
