"""Marka e-posta şablonu (saf mantık, SMTP/DB gerekmez)."""

from email_template import (
    looks_like_digest,
    render_action_email,
    render_digest_html,
    render_plain_email,
)

DIGEST = """BehTech Sales Hub — Gün sonu özeti (05.12.2026)
Gönderim saati (Türkiye): 05.12.2026 18:00

Yeni kayıt: 0
Yeni müşteri: 0
Dönüşüm oranı: %12

Bugünkü aktivite:
  • İletişime geçilen müşteri: 3
  • Demo gönderilen: 1
Toplam (şu an bu durumda):
  • İletişime Geçildi: 8 · Demo Gönderildi: 1 · Teklif Verildi: 0 · Olumsuz: 105

Alınan ödemeler (kayıt gününe göre):
  Bugün: 0 ₺ · 0 ödeme
  Bu ay: 1.750 ₺

Cevap bekleyen müşteri: 1

— AI kısa özet —
Bugün <script>alert(1)</script> sakin geçti.

Gönderim: 05.12.2026 18:00 (İstanbul)
Panel: https://saleshub.behtechlabs.com"""


def test_digest_is_detected():
    assert looks_like_digest(DIGEST)
    assert not looks_like_digest("Merhaba\n\nBu bir deneme.")


def test_digest_uses_brand_colors_logo_and_no_old_green():
    out = render_digest_html("konu", DIGEST)
    assert 'alt="Paneli aç"' in out  # marka düğmesi (gradyan görsel)
    assert "behtech-logo-email.png" in out
    assert "#0f766e" not in out  # eski yeşil başlık
    assert "Gün sonu özeti" in out
    assert "05.12.2026" in out


def test_digest_renders_structure():
    out = render_digest_html("konu", DIGEST)
    assert "Paneli aç" in out and "https://saleshub.behtechlabs.com" in out
    assert "%12" in out  # KPI kutusu
    assert 'alt="BUGÜNKÜ AKTİVİTE"' in out  # başlık görsel; alternatif metni Türkçe büyük harf
    assert "Olumsuz" in out and 'alt="105"' in out  # durum çipleri
    assert 'alt="AI KISA ÖZET"' in out
    # Gönderim/Panel satırları gövdeye düz metin olarak sızmamalı
    assert "Panel: https" not in out


def test_heading_without_blank_line_starts_new_section():
    out = render_digest_html("konu", DIGEST)
    # "Toplam (şu an bu durumda):" önceki bölümün maddesi değil, kendi başlığı olmalı
    assert '">&nbsp; Toplam' not in out
    assert 'alt="TOPLAM (ŞU AN BU DURUMDA)"' in out


def test_digest_escapes_html_in_content():
    out = render_digest_html("konu", DIGEST)
    assert "<script>alert(1)</script>" not in out
    assert "&lt;script&gt;" in out


def test_generic_text_falls_back_and_url_becomes_button():
    out = render_plain_email("Merhaba", "Selam,\n\nhttps://example.com/x\n\nGörüşürüz")
    assert "Bağlantıyı aç" in out
    assert "https://example.com/x" in out


def test_action_email_has_button_fallback_link_and_notes():
    out = render_action_email(
        subject="BehTech Sales Hub - E-posta Doğrulama",
        kicker="Hesap doğrulama",
        greeting="Merhaba ali,",
        paragraphs=["Etkinleştirmek için tıklayın."],
        cta_label="E-postamı doğrula",
        cta_url="https://saleshub.behtechlabs.com/verify-email?token=a&b=1",
        footnotes=["48 saat geçerlidir."],
    )
    assert "E-postamı doğrula" in out
    assert "token=a&amp;b=1" in out  # URL kaçışlanmış
    assert "Buton çalışmazsa" in out
    assert "48 saat geçerlidir." in out
    assert "E-posta Doğrulama" in out


def test_emails_declare_dark_mode_with_explicit_colours_and_a_readable_logo():
    from email_template import BRAND_800, DARK_CARD, DARK_PAGE, render_plain_email

    html_out = render_plain_email("BehTech Sales Hub - Gün sonu özeti", "BehTech Sales Hub — Gün sonu özeti (06.12.2026)\n\nYeni kayıt: 3\n")
    assert 'content="light dark"' in html_out and "prefers-color-scheme: dark" in html_out
    assert DARK_PAGE in html_out and DARK_CARD in html_out
    # Gmail koyu modu renkleri kendi çevirir: logo beyaz zeminli (opak) görsel, başlık bandı açık panel olmalı
    assert "behtech-logo-email.png" in html_out
    assert 'class="panel"' in html_out and f"background-color:{BRAND_800}" not in html_out
    assert "[data-ogsb]" in html_out  # Outlook.com koyu mod


def test_action_emails_use_the_same_dark_classes():
    from email_template import render_action_email

    out = render_action_email(subject="BehTech Sales Hub - Doğrulama", kicker="x", greeting="Merhaba", paragraphs=["a"],
                              cta_label="Aç", cta_url="https://x.test/y", footnotes=["n"])
    assert "prefers-color-scheme: dark" in out and 'class="ink"' in out and 'class="muted"' in out


def test_accent_text_uses_the_bluer_tone_and_only_the_button_keeps_the_brand_indigo():
    from email_template import ACCENT, BRAND_500, render_plain_email

    out = render_plain_email("BehTech Sales Hub - Gün sonu özeti", "BehTech Sales Hub — Gün sonu özeti (06.12.2026)\n\nYeni kayıt: 3\nYeni müşteri: 1\n\nPanel: https://x.test\n")
    assert ACCENT != BRAND_500 and f"color:{ACCENT}" in out
    assert f"color:{BRAND_500}" not in out  # vurgu metni artık marka indigosu değil (Gmail koyu modda mora kayıyordu)
    assert f"background:{BRAND_500}" not in out  # düğme zemini artık görsel (CSS zemini Gmail'de lilaya dönüyordu)


def test_accent_text_and_rules_are_inline_png_images_so_gmail_cannot_recolour_them():
    from email_accent import inline_images_for
    from email_template import render_plain_email

    out = render_plain_email(
        "BehTech Sales Hub - Gün sonu özeti",
        "BehTech Sales Hub — Gün sonu özeti (06.12.2026)\n\nYeni kayıt: 3\nYeni müşteri: 1\n\nBugünkü aktivite:\n  • Demo gönderilen: 2\nToplam (şu an bu durumda):\n  • Yeni: 9 · Demo: 1\n",
    )
    # Gmail koyu modu CSS renklerini (gradyan zemin dahil) çeviriyor; vurgu artık CSS rengi değil, gömülü görsel
    assert "background-clip:text" not in out and "linear-gradient" not in out
    assert 'alt="BEHTECH SALES HUB"' in out and 'alt="3"' in out and 'alt="9"' in out
    images = inline_images_for(out)
    cids = {i.cid for i in images}
    assert len(images) == len(cids) >= 8  # şerit, etiket, sayılar, başlıklar, çizgi, madde, çip değerleri (tekrarsız)
    assert all(f"cid:{c}" in out for c in cids)
    assert all(i.png.startswith(b"\x89PNG") for i in images)


def _luminance(rgb):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_accent_text_colours_read_on_both_white_and_gmail_dark():
    from email_accent import TEXT_FROM, TEXT_TO

    gmail_dark = (0x22, 0x25, 0x2B)
    for colour in (TEXT_FROM, TEXT_TO):
        assert _contrast(colour, (255, 255, 255)) >= 3.5
        assert _contrast(colour, gmail_dark) >= 3
        r, g, b = colour
        assert b > r and g > r  # mavi, lila/mor değil


def test_accent_images_use_blue_gradients():
    import io

    from PIL import Image

    from email_accent import BAR_FROM, BAR_TO, render_bar, render_text

    bar = Image.open(io.BytesIO(render_bar(100, 2))).convert("RGBA")
    assert bar.getpixel((0, 1))[:3] == BAR_FROM and bar.getpixel((bar.width - 1, 1))[:3] == BAR_TO
    png, w, h = render_text("0", 26)
    img = Image.open(io.BytesIO(png)).convert("RGBA")
    assert img.size == (w * 3, h * 3)
    opaque = [img.getpixel((x, y)) for y in range(img.height) for x in range(img.width) if img.getpixel((x, y))[3] == 255]
    top, bottom = opaque[0][:3], opaque[-1][:3]
    assert sum(top) > sum(bottom) and bottom[2] > 180  # yukarıda açık mavi, tabanda mavi
    assert img.getpixel((0, 0))[3] == 0  # zemin saydam


def test_lira_sign_falls_back_to_a_font_that_has_it():
    from email_accent import _has_glyph

    assert _has_glyph("İ") and _has_glyph("Ş")
    assert not _has_glyph("₺")  # Sora'da yok → Inter ile çizilir


def test_inline_images_are_attached_as_related_parts():
    from email_service import _html_part
    from email_template import render_plain_email

    out = render_plain_email("BehTech Sales Hub - Gün sonu özeti", "BehTech Sales Hub — Gün sonu özeti (06.12.2026)\n\nYeni kayıt: 3\n")
    part = _html_part(out)
    assert part.get_content_type() == "multipart/related"
    payload = part.get_payload()
    assert payload[0].get_content_type() == "text/html"
    assert all(p.get_content_type() == "image/png" and p["Content-ID"].startswith("<acc-") for p in payload[1:])
    assert len(payload) > 1


def test_button_is_a_gradient_image_with_white_label():
    import io

    from PIL import Image

    from email_accent import BUTTON_TO, render_button
    from email_template import render_action_email

    out = render_action_email(subject="BehTech Sales Hub - Doğrulama", kicker="x", greeting="Merhaba", paragraphs=["a"],
                              cta_label="Paneli aç", cta_url="https://x.test/y")
    assert 'href="https://x.test/y"' in out and 'alt="Paneli aç"' in out
    png, w, h = render_button("Paneli aç")
    img = Image.open(io.BytesIO(png)).convert("RGBA")
    assert img.size == (w * 3, h * 3)
    assert img.getpixel((0, 0))[3] == 0  # yuvarlak köşe saydam
    mid_y = img.height // 2
    assert sum(img.getpixel((6, mid_y))[:3]) < 15 and img.getpixel((img.width - 1, mid_y))[:3] == BUTTON_TO  # siyah → indigo
    assert any(img.getpixel((x, mid_y))[:3] == (255, 255, 255) for x in range(img.width))  # beyaz yazı
