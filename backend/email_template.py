"""BehTech markalı e-posta şablonları.

Tablo tabanlı ve satır içi stilli (Gmail / Outlook / Apple Mail uyumlu). Renkler uygulamanın
paletiyle aynıdır (frontend/src/index.css: brand-* ve surface-*). Düz metin gövdesi (text/plain
alternatifi) değişmeden kalır; bu modül yalnızca HTML karşılığını üretir.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

from config import settings

# --- Marka paleti (frontend/src/index.css ile aynı) ---
BRAND_50 = "#eff4ff"
BRAND_100 = "#dee9fc"
BRAND_200 = "#bfd2f7"
BRAND_500 = "#3432c7"
BRAND_700 = "#222089"
# Vurgu metni/çizgi rengi: marka indigosu (ton 241) Gmail'in koyu modunda açıldıkça mora (ton ~250) kayıyor; ton 224 mavide kalır.
ACCENT = "#1d4ed8"
# Gmail koyu modu `color` ve kenarlık renklerini yeniden hesaplar (maviyi açıp lilaya kaydırır) ama arka plan GÖRSELİNE dokunmaz.
# Bu yüzden vurgu metni gradyan görselinden kırpılır (background-clip:text); `color` yalnızca desteklemeyen istemciler için yedektir.
ACCENT_TEXT = (
    f"color:{ACCENT};background-image:linear-gradient({ACCENT},{ACCENT});"
    "-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;"
)
BRAND_800 = "#14135c"
INK = "#111827"  # surface-900
INK_SOFT = "#1f2937"  # surface-800
MUTED = "#6b7280"  # surface-500
SURFACE = "#f9fafb"  # surface-50
PAGE_BG = "#f1f4fb"

# Koyu tema (Apple Mail, iOS/Android istemcileri, Outlook.com): açıkça tanımlı, yüksek kontrastlı renkler.
# Gmail uygulaması kendi renk çevirisini yapar; orada da kontrast için kenarlık ve koyu/açık metin çiftleri kullanılır.
DARK_PAGE = "#0b0d12"
DARK_CARD = "#151821"
DARK_PANEL = "#1d2130"
DARK_LINE = "#2f3547"
DARK_INK = "#f3f4f6"
DARK_INK_SOFT = "#d1d5db"
DARK_MUTED = "#9ca3af"
DARK_ACCENT = "#8caaec"
DARK_CHIP = "#232b4a"
DARK_CHIP_TEXT = "#c7d6ff"

_DARK_CSS = f"""
  :root {{ color-scheme: light dark; supported-color-schemes: light dark; }}
  @media (prefers-color-scheme: dark) {{
    .bg-page {{ background:{DARK_PAGE} !important; }}
    .card {{ background:{DARK_CARD} !important; border-color:{DARK_LINE} !important; }}
    .panel {{ background:{DARK_PANEL} !important; border-color:{DARK_LINE} !important; }}
    .callout {{ background:{DARK_PANEL} !important; border-left-color:{DARK_ACCENT} !important; }}
    .footer {{ background:#11131a !important; border-color:{DARK_LINE} !important; }}
    .ink {{ color:{DARK_INK} !important; }}
    .ink-soft {{ color:{DARK_INK_SOFT} !important; }}
    .muted {{ color:{DARK_MUTED} !important; }}
    .accent {{ color:{DARK_ACCENT} !important; background-image:linear-gradient({DARK_ACCENT},{DARK_ACCENT}) !important; }}
    .rule-bar {{ background-color:{DARK_LINE} !important; background-image:linear-gradient({DARK_LINE},{DARK_LINE}) !important; }}
    .rule td, .rule {{ border-color:{DARK_LINE} !important; }}
    .chip {{ background:{DARK_CHIP} !important; color:{DARK_CHIP_TEXT} !important; }}
    .chip b, .chip-v {{ color:#ffffff !important; background-image:linear-gradient(#ffffff,#ffffff) !important; }}
    a.link {{ color:{DARK_ACCENT} !important; }}
  }}
  [data-ogsb] .bg-page {{ background:{DARK_PAGE} !important; }}
  [data-ogsb] .card {{ background:{DARK_CARD} !important; }}
  [data-ogsb] .panel, [data-ogsb] .callout {{ background:{DARK_PANEL} !important; }}
  [data-ogsb] .footer {{ background:#11131a !important; }}
  [data-ogsc] .ink {{ color:{DARK_INK} !important; }}
  [data-ogsc] .ink-soft {{ color:{DARK_INK_SOFT} !important; }}
  [data-ogsc] .muted {{ color:{DARK_MUTED} !important; }}
  [data-ogsc] .accent {{ color:{DARK_ACCENT} !important; background-image:linear-gradient({DARK_ACCENT},{DARK_ACCENT}) !important; }}
"""

FONT = "'Sora','Segoe UI',Helvetica,Arial,sans-serif"

_KV = re.compile(r"^(?P<k>[^:•\n]{2,45}):\s+(?P<v>\S.*)$")
_BULLET = re.compile(r"^\s*[•\-]\s+")


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def logo_url() -> str:
    explicit = (getattr(settings, "email_logo_url", "") or "").strip()
    return explicit or f"{settings.app_url.rstrip('/')}/behtech-logo-email.png"  # beyaz zeminli (opak) logo: koyu moda çevrilince de okunur


@dataclass
class Cta:
    label: str
    url: str


def _button(cta: Cta) -> str:
    return (
        '<table role="presentation" cellspacing="0" cellpadding="0" style="margin:8px 0 4px;"><tr>'
        f'<td style="border-radius:10px;background:{BRAND_500};">'
        f'<a href="{_e(cta.url)}" style="display:inline-block;padding:13px 26px;font-family:{FONT};'
        f'font-size:15px;font-weight:700;color:#ffffff;text-decoration:none;border-radius:10px;">{_e(cta.label)}</a>'
        "</td></tr></table>"
    )


def brand_shell(
    *,
    title: str,
    content_html: str,
    kicker: str = "",
    hero_title: str = "",
    hero_subtitle: str = "",
    cta: Cta | None = None,
    preheader: str = "",
    sent_note: str = "",
) -> str:
    hero = ""
    if hero_title:
        hero = f"""
          <tr>
            <td class="panel" style="padding:22px 28px;background-color:{BRAND_50};border-top:1px solid {BRAND_100};border-bottom:1px solid {BRAND_100};">
              <div class="accent" style="font-family:{FONT};font-size:11px;letter-spacing:.12em;text-transform:uppercase;font-weight:700;{ACCENT_TEXT}">BehTech Sales Hub</div>
              <div class="ink" style="font-family:{FONT};font-size:25px;line-height:1.25;font-weight:700;color:{INK};margin-top:6px;">{_e(hero_title)}</div>
              {f'<div class="muted" style="font-family:{FONT};font-size:13px;color:{MUTED};margin-top:8px;">{_e(hero_subtitle)}</div>' if hero_subtitle else ''}
            </td>
          </tr>"""
    cta_html = _button(cta) if cta else ""
    note = f'<div style="margin-top:4px;">{_e(sent_note)}</div>' if sent_note else ""
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <meta name="supported-color-schemes" content="light dark">
  <title>{_e(title)}</title>
  <style>{_DARK_CSS}</style>
</head>
<body class="bg-page" style="margin:0;padding:0;background:{PAGE_BG};font-family:{FONT};color:{INK};">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent;">{_e(preheader or title)}</div>
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" class="bg-page" style="background:{PAGE_BG};padding:28px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="600" cellspacing="0" cellpadding="0" class="card" style="width:100%;max-width:600px;background:#ffffff;border:1px solid {BRAND_100};border-radius:16px;overflow:hidden;">
          <tr>
            <td style="height:4px;line-height:4px;font-size:0;background-color:{ACCENT};background-image:linear-gradient({ACCENT},{ACCENT});">&nbsp;</td>
          </tr>
          <tr>
            <td style="padding:22px 28px 18px;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                <tr>
                  <td align="left"><img src="{_e(logo_url())}" alt="BehTech" width="150" style="display:block;border:0;outline:none;height:auto;max-width:150px;border-radius:10px;font-family:{FONT};font-size:18px;font-weight:700;color:{BRAND_700};"></td>
                  <td align="right" class="muted" style="font-family:{FONT};font-size:12px;color:{MUTED};">{_e(kicker)}</td>
                </tr>
              </table>
            </td>
          </tr>{hero}
          <tr>
            <td class="ink-soft" style="padding:26px 28px;font-family:{FONT};font-size:15px;line-height:1.6;color:{INK_SOFT};">
              {content_html}
              {cta_html}
            </td>
          </tr>
          <tr>
            <td class="footer muted" style="padding:18px 28px;background:{SURFACE};border-top:1px solid {BRAND_100};font-family:{FONT};font-size:12px;line-height:1.5;color:{MUTED};">
              <div class="ink-soft" style="font-weight:700;color:{INK_SOFT};">BehTech · Beyond The Code</div>
              <div>Bu mesaj <a class="link" href="{_e(settings.app_url)}" style="color:{ACCENT};text-decoration:none;">{_e(settings.app_url)}</a> üzerinden otomatik gönderilmiştir.</div>{note}
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


# --- Parçalar ---


def _tiles(pairs: list[tuple[str, str]]) -> str:
    cells = []
    for label, value in pairs[:3]:
        cells.append(
            f'<td width="33%" valign="top" style="padding:4px;">'
            f'<div class="panel" style="background:{SURFACE};border:1px solid {BRAND_100};border-radius:12px;padding:14px 8px;text-align:center;">'
            f'<div class="accent" style="font-family:{FONT};font-size:26px;line-height:1.1;font-weight:700;{ACCENT_TEXT}">{_e(value)}</div>'
            f'<div class="muted" style="font-family:{FONT};font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};margin-top:4px;">{_e(label)}</div>'
            "</div></td>"
        )
    return (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 -4px 20px;">'
        f"<tr>{''.join(cells)}</tr></table>"
    )


def _callout(label: str, value: str) -> str:
    return (
        f'<div class="callout" style="background:{BRAND_50};border-left:4px solid {ACCENT};border-radius:8px;padding:12px 14px;margin:0 0 22px;">'
        f'<span class="ink-soft" style="color:{INK_SOFT};">{_e(label)}:</span> '
        f'<b class="accent" style="{ACCENT_TEXT}font-size:18px;">{_e(value)}</b></div>'
    )


def _note(text: str, label: str = "") -> str:
    head = (
        f'<div class="accent" style="font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;{ACCENT_TEXT}margin-bottom:6px;">{_e(label)}</div>'
        if label
        else ""
    )
    body = "<br>".join(_e(line) for line in text.split("\n"))
    return (
        f'<div class="panel ink-soft" style="background:{SURFACE};border:1px solid {BRAND_100};border-radius:12px;padding:14px 16px;margin:0 0 22px;'
        f'font-size:14px;color:{INK_SOFT};">{head}{body}</div>'
    )


def _chips(line: str) -> str | None:
    parts = [p.strip() for p in line.split(" · ") if p.strip()]
    pairs = [_KV.match(p) for p in parts]
    if len(parts) < 2 or not all(pairs):
        return None
    chips = "".join(
        f'<span class="chip" style="display:inline-block;margin:0 6px 6px 0;padding:6px 11px;border-radius:999px;background:{BRAND_100};'
        f'color:{BRAND_800};font-size:13px;font-weight:600;">{_e(m["k"])} <b class="chip-v" style="{ACCENT_TEXT}">{_e(m["v"])}</b></span>'
        for m in pairs
        if m
    )
    return f"<div>{chips}</div>"


def _section(heading: str, items: list[str]) -> str:
    rows: list[str] = []
    for raw in items:
        was_bullet = bool(_BULLET.match(raw))
        line = _BULLET.sub("", raw).strip()
        if not line:
            continue
        chips = _chips(line)
        if chips:
            rows.append(f'<tr><td colspan="2" style="padding:8px 0 2px;">{chips}</td></tr>')
            continue
        m = _KV.match(line)
        # İki sütunlu satır yalnızca kısa değerler (sayı/tutar) için; metinli değerler madde olarak gösterilir
        if m and len(m["v"]) <= 18 and "—" not in m["v"]:
            rows.append(
                f'<tr class="rule"><td class="ink-soft" style="padding:7px 0;border-bottom:1px solid {BRAND_100};font-size:14px;color:{INK_SOFT};">{_e(m["k"])}</td>'
                f'<td align="right" class="ink" style="padding:7px 0;border-bottom:1px solid {BRAND_100};font-size:14px;font-weight:700;color:{INK};">{_e(m["v"])}</td></tr>'
            )
        elif was_bullet or len(line) <= 80:
            text = (
                f'<b class="ink" style="color:{INK};">{_e(m["k"])}:</b> {_e(m["v"])}' if m else _e(line)
            )
            rows.append(
                f'<tr class="rule"><td colspan="2" class="ink-soft" style="padding:6px 0;border-bottom:1px solid {BRAND_100};font-size:14px;color:{INK_SOFT};">'
                f'<span class="accent" style="{ACCENT_TEXT}font-weight:700;">•</span>&nbsp; {text}</td></tr>'
            )
        else:
            rows.append(
                f'<tr><td colspan="2" class="ink-soft" style="padding:6px 0;font-size:14px;color:{INK_SOFT};">{_e(line)}</td></tr>'
            )
    if not rows:
        return ""
    return (
        '<div style="margin:0 0 22px;">'
        f'<div class="accent rule" style="font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;{ACCENT_TEXT}'
        f'padding-bottom:8px;">{_e(heading)}</div>'
        f'<div class="rule-bar" style="height:2px;line-height:2px;font-size:0;margin:0 0 4px;background-color:{BRAND_200};background-image:linear-gradient({BRAND_200},{BRAND_200});">&nbsp;</div>'
        f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{"".join(rows)}</table></div>'
    )


# --- Özet (digest) ---


def looks_like_digest(text: str) -> bool:
    first = text.strip().split("\n", 1)[0]
    return first.startswith("BehTech Sales Hub —") and "özeti" in first


def render_digest_html(subject: str, text: str) -> str:
    lines = text.strip().split("\n")

    panel_url = ""
    sent_note = ""
    kept: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("Panel:"):
            panel_url = stripped.split(":", 1)[1].strip()
            continue
        if stripped.startswith("Gönderim:"):
            sent_note = stripped
            continue
        kept.append(line)

    # Başlık: "BehTech Sales Hub — Gün sonu özeti (05.12.2026)"
    title_line = kept[0].strip() if kept else subject
    heading = title_line.split("—", 1)[1].strip() if "—" in title_line else title_line
    date_match = re.search(r"\((\d{2}\.\d{2}\.\d{4})\)", heading)
    hero_title = re.sub(r"\s*\(.*?\)\s*$", "", heading) or heading
    hero_date = date_match.group(1) if date_match else ""

    body_lines = kept[1:]
    subtitle_parts = [hero_date] if hero_date else []
    while body_lines and body_lines[0].strip() and not body_lines[0].strip().endswith(":"):
        candidate = body_lines[0].strip()
        if candidate.startswith("Gönderim saati"):
            subtitle_parts.append(candidate)
            body_lines = body_lines[1:]
        else:
            break
    subtitle = " · ".join(subtitle_parts)

    blocks: list[list[str]] = []
    current: list[str] = []
    for line in body_lines:
        if line.strip():
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)

    # Boş satırla ayrılmamış olsa bile, girintisiz ve ":" ile biten satır yeni bir bölüm başlığıdır
    expanded: list[list[str]] = []
    for block in blocks:
        sub: list[str] = []
        for line in block:
            is_heading = not line.startswith((" ", "\t")) and line.strip().endswith(":")
            if sub and is_heading:
                expanded.append(sub)
                sub = []
            sub.append(line)
        if sub:
            expanded.append(sub)

    parts: list[str] = []
    for block in expanded:
        stripped = [b.strip() for b in block]
        first = stripped[0]
        if first.startswith("—") and first.endswith("—"):
            parts.append(_note("\n".join(stripped[1:]), label=first.strip("— ").strip()))
        elif first.endswith(":") and len(stripped) > 1:
            parts.append(_section(first[:-1], block[1:]))
        elif all(_KV.match(s) and not _BULLET.match(s) for s in stripped):
            pairs = [(m["k"], m["v"]) for s in stripped if (m := _KV.match(s))]
            if len(pairs) == 1:
                parts.append(_callout(*pairs[0]))
            else:
                parts.append(_tiles(pairs))
        else:
            parts.append(_note("\n".join(stripped)))

    cta = Cta("Paneli aç", panel_url) if panel_url else None
    return brand_shell(
        title=subject,
        kicker="Otomatik özet",
        hero_title=hero_title,
        hero_subtitle=subtitle,
        content_html="".join(p for p in parts if p),
        cta=cta,
        preheader=f"{hero_title} — {hero_date}".strip(" —"),
        sent_note=sent_note,
    )


# --- Genel metin ---


def render_generic_html(subject: str, text: str) -> str:
    parts: list[str] = []
    for block in text.strip().split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith(("http://", "https://")):
            parts.append(_button(Cta("Bağlantıyı aç", block)))
            continue
        lines = block.split("\n")
        if all(_BULLET.match(line) for line in lines if line.strip()):
            items = "".join(
                f'<li style="margin:0 0 6px;">{_e(_BULLET.sub("", line).strip())}</li>' for line in lines if line.strip()
            )
            parts.append(f'<ul style="margin:0 0 16px;padding-left:20px;">{items}</ul>')
        else:
            parts.append(f'<p style="margin:0 0 16px;">{"<br>".join(_e(line) for line in lines)}</p>')
    return brand_shell(title=subject, content_html="".join(parts), hero_title=subject)


def render_plain_email(subject: str, text: str) -> str:
    """Düz metin gövdesinden markalı HTML üretir (özetler için özel yerleşim)."""
    if looks_like_digest(text):
        return render_digest_html(subject, text)
    return render_generic_html(subject, text)


# --- Eylem e-postaları (doğrulama, şifre sıfırlama) ---


def render_action_email(
    *,
    subject: str,
    kicker: str,
    greeting: str,
    paragraphs: list[str],
    cta_label: str,
    cta_url: str,
    footnotes: list[str] | None = None,
) -> str:
    body = [f'<p class="ink" style="margin:0 0 16px;font-size:16px;font-weight:700;color:{INK};">{_e(greeting)}</p>']
    body += [f'<p style="margin:0 0 16px;">{_e(p)}</p>' for p in paragraphs]
    body.append(_button(Cta(cta_label, cta_url)))
    body.append(
        f'<p class="muted" style="margin:18px 0 0;font-size:12px;color:{MUTED};word-break:break-all;">'
        f"Buton çalışmazsa bu adresi tarayıcınıza yapıştırın:<br>"
        f'<a class="link" href="{_e(cta_url)}" style="color:{ACCENT};">{_e(cta_url)}</a></p>'
    )
    if footnotes:
        notes = "".join(f"<div>{_e(n)}</div>" for n in footnotes)
        body.append(
            f'<div class="muted rule" style="margin-top:18px;padding-top:14px;border-top:1px solid {BRAND_100};font-size:13px;color:{MUTED};">{notes}</div>'
        )
    return brand_shell(
        title=subject,
        kicker=kicker,
        hero_title=subject.replace("BehTech Sales Hub - ", ""),
        content_html="".join(body),
        preheader=subject,
    )
