"""Marka e-posta şablonu (saf mantık, SMTP/DB gerekmez)."""

from email_template import (
    BRAND_500,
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
    assert BRAND_500 in out
    assert "behtech-logo-email.png" in out
    assert "#0f766e" not in out  # eski yeşil başlık
    assert "Gün sonu özeti" in out
    assert "05.12.2026" in out


def test_digest_renders_structure():
    out = render_digest_html("konu", DIGEST)
    assert "Paneli aç" in out and "https://saleshub.behtechlabs.com" in out
    assert "%12" in out  # KPI kutusu
    assert "Bugünkü aktivite" in out
    assert "Olumsuz" in out and "105" in out  # durum çipleri
    assert "AI kısa özet" in out
    # Gönderim/Panel satırları gövdeye düz metin olarak sızmamalı
    assert "Panel: https" not in out


def test_heading_without_blank_line_starts_new_section():
    out = render_digest_html("konu", DIGEST)
    # "Toplam (şu an bu durumda):" önceki bölümün maddesi değil, kendi başlığı olmalı
    assert "•</span>&nbsp; Toplam" not in out
    assert ">Toplam (şu an bu durumda)</div>" in out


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
    assert f"background:{BRAND_500}" in out  # düğme marka rengi


def test_accent_text_and_rules_come_from_background_images_so_gmail_cannot_recolour_them():
    from email_template import ACCENT, BRAND_200, render_plain_email

    out = render_plain_email(
        "BehTech Sales Hub - Gün sonu özeti",
        "BehTech Sales Hub — Gün sonu özeti (06.12.2026)\n\nYeni kayıt: 3\nYeni müşteri: 1\n\nBugünkü aktivite:\n  • Demo gönderilen: 2\nToplam (şu an bu durumda):\n  • A: 9 · B: 1\n",
    )
    assert f"background-image:linear-gradient({ACCENT},{ACCENT})" in out and "-webkit-text-fill-color:transparent" in out
    assert "background-clip:text" in out and f"color:{ACCENT}" in out  # color: gradyanı desteklemeyen istemciler için yedek
    assert 'class="rule-bar"' in out and f"background-image:linear-gradient({BRAND_200},{BRAND_200})" in out
    assert "border-bottom:2px solid" not in out  # kalın başlık çizgisi artık kenarlık değil, görselli şerit
    assert "prefers-color-scheme: dark" in out and ".chip-v" in out  # koyu CSS gradyan görselini de geçersiz kılar
