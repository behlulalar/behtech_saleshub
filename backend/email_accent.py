"""E-postadaki mavi vurgu yazıları ve çizgileri PNG olarak çizer.

Gmail uygulaması koyu modda CSS ile verilen her rengi (metin, kenarlık, gradyan zemin) kendisi yeniden
hesaplar; yalnızca gerçek görsellere dokunmaz. Uygulamanın açık temadaki gradyanlarının (siyah → #3432c7)
her istemcide aynı görünmesi için vurgu yazıları ve çizgiler, e-postaya gömülen (cid:) görsellerdir.

Şablon `text_img` / `bar_img` ile <img src="cid:..."> üretir; çizilen PNG içerik özetiyle kayıt defterinde
tutulur ve gönderimde `inline_images_for(html)` ile e-postaya eklenir.
"""

from __future__ import annotations

import hashlib
import html
import io
import math
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
MAIN_FONT = FONT_DIR / "Sora-Bold.ttf"
FALLBACK_FONT = FONT_DIR / "Inter-Bold.ttf"  # Sora'da ₺ yok

SCALE = 3  # retina ekranlar için 3x çizilir, CSS boyutu 1x verilir

# Aynı görsel hem beyaz hem koyu zeminde görünür (Gmail'de tema ayırt edilemez), bu yüzden renkler iki zeminde de okunur
# parlaklıkta seçildi (beyazda ≥3.8:1, Gmail koyusunda ≥3:1). Siyahla başlayan uygulama gradyanı koyu zeminde kayboluyordu.
# Metin: yukarıdan aşağı açık mavi → mavi (uygulamanın koyu tema çizgisi #5c7ce0'dan).
TEXT_FROM = (0x5C, 0x7C, 0xE0)
TEXT_TO = (0x3A, 0x6A, 0xE0)
# Çizgi: soldan sağa marka indigosu → açık mavi (uygulamanın üst çizgisi gibi).
BAR_FROM = (0x34, 0x32, 0xC7)
BAR_TO = (0x5C, 0x7C, 0xE0)

_CID = re.compile(r"cid:(acc-[0-9a-f]{20})")
_REGISTRY_LIMIT = 2048


@dataclass(frozen=True)
class InlineImage:
    cid: str
    png: bytes
    filename: str


_registry: "OrderedDict[str, bytes]" = OrderedDict()
_lock = threading.Lock()


def _register(png: bytes) -> str:
    cid = "acc-" + hashlib.sha256(png).hexdigest()[:20]
    with _lock:
        _registry[cid] = png
        _registry.move_to_end(cid)
        while len(_registry) > _REGISTRY_LIMIT:
            _registry.popitem(last=False)
    return cid


def inline_images_for(html_body: str) -> list[InlineImage]:
    """HTML'deki cid:acc-… başvurularının PNG'lerini (tekrarsız, sırayla) döndürür."""
    seen: list[str] = []
    for cid in _CID.findall(html_body):
        if cid not in seen:
            seen.append(cid)
    out: list[InlineImage] = []
    with _lock:
        for cid in seen:
            png = _registry.get(cid)
            if png is not None:
                out.append(InlineImage(cid=cid, png=png, filename=f"{cid}.png"))
    return out


@lru_cache(maxsize=32)
def _font(path: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, px)


@lru_cache(maxsize=1)
def _missing_glyph() -> bytes:
    return bytes(_font(str(MAIN_FONT), 40).getmask("一"))


@lru_cache(maxsize=256)
def _has_glyph(ch: str) -> bool:
    if ch.isspace():
        return True
    return bytes(_font(str(MAIN_FONT), 40).getmask(ch)) != _missing_glyph()


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = min(1.0, max(0.0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


@lru_cache(maxsize=1024)
def render_text(text: str, size_px: int, letter_spacing_em: float = 0.0) -> tuple[bytes, int, int]:
    """Metni açık mavi → mavi dikey gradyanla, saydam zeminde çizer. (png, css_genişlik, css_yükseklik)."""
    px = size_px * SCALE
    main = _font(str(MAIN_FONT), px)
    fallback = _font(str(FALLBACK_FONT), px)
    ascent, descent = main.getmetrics()
    height = math.ceil((ascent + descent) / SCALE) * SCALE
    spacing = letter_spacing_em * px

    advances: list[tuple[str, ImageFont.FreeTypeFont, float]] = []
    x = 0.0
    for ch in text:
        font = main if _has_glyph(ch) else fallback
        advances.append((ch, font, x))
        x += font.getlength(ch) + spacing
    width = max(SCALE, math.ceil(max(0.0, x - spacing) / SCALE) * SCALE)

    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    for ch, font, pos in advances:
        draw.text((pos, ascent), ch, font=font, fill=255, anchor="ls")

    # Gradyan büyük harf yüksekliği boyunca: üst siyah, taban çizgisi tam mavi
    cap_top = ascent - (main.getbbox("H", anchor="ls")[3] - main.getbbox("H", anchor="ls")[1])
    fill = Image.new("RGB", (width, height))
    fd = ImageDraw.Draw(fill)
    span = max(1, ascent - cap_top)
    for y in range(height):
        fd.line([(0, y), (width, y)], fill=_lerp(TEXT_FROM, TEXT_TO, (y - cap_top) / span))
    out = fill.convert("RGBA")
    out.putalpha(mask)
    return _png(out), width // SCALE, height // SCALE


@lru_cache(maxsize=16)
def render_bar(width_px: int, height_px: int, fade_out: bool = False, vertical: bool = False) -> bytes:
    """Soldan sağa (vertical: yukarıdan aşağı) indigo → açık mavi çizgi; fade_out ile sonda saydamlaşır (app-topbar çizgisi gibi)."""
    w, h = width_px * SCALE, height_px * SCALE
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    steps = h if vertical else w
    for x in range(steps):
        t = x / max(1, steps - 1)
        if fade_out:
            colour = _lerp(BAR_FROM, BAR_TO, t / 0.55) if t <= 0.55 else BAR_TO
            alpha = 255 if t <= 0.55 else round(255 * (1 - (t - 0.55) / 0.45))
        else:
            colour, alpha = _lerp(BAR_FROM, BAR_TO, t), 255
        d.line([(0, x), (w, x)] if vertical else [(x, 0), (x, h)], fill=(*colour, alpha))
    return _png(img)


# Düğme: uygulamanın .btn-primary gradyanı (soldan sağa siyah → marka indigosu), beyaz yazı; iki zeminde de okunur.
BUTTON_FROM = (0x00, 0x00, 0x00)
BUTTON_TO = (0x34, 0x32, 0xC7)


@lru_cache(maxsize=64)
def render_button(label: str, size_px: int = 15, pad_x: int = 26, pad_y: int = 13, radius: int = 10) -> tuple[bytes, int, int]:
    """Yuvarlak köşeli gradyan düğme, beyaz yazı. (png, css_genişlik, css_yükseklik)."""
    px = size_px * SCALE
    main = _font(str(MAIN_FONT), px)
    fallback = _font(str(FALLBACK_FONT), px)
    ascent, descent = main.getmetrics()
    pieces = [(ch, main if _has_glyph(ch) else fallback) for ch in label]
    text_w = sum(f.getlength(ch) for ch, f in pieces)
    cap = main.getbbox("H", anchor="ls")
    cap_h = cap[3] - cap[1]
    w = math.ceil((text_w + 2 * pad_x * SCALE) / SCALE) * SCALE
    h = (size_px + 2 * pad_y) * SCALE + SCALE * 3  # ~ CSS: 15px yazı + 13px üst/alt dolgu
    fill = Image.new("RGB", (w, h))
    fd = ImageDraw.Draw(fill)
    for x in range(w):
        fd.line([(x, 0), (x, h)], fill=_lerp(BUTTON_FROM, BUTTON_TO, x / max(1, w - 1)))
    shape = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shape).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius * SCALE, fill=255)
    out = fill.convert("RGBA")
    out.putalpha(shape)
    d = ImageDraw.Draw(out)
    x = (w - text_w) / 2
    baseline = (h + cap_h) / 2
    for ch, f in pieces:
        d.text((x, baseline), ch, font=f, fill=(255, 255, 255, 255), anchor="ls")
        x += f.getlength(ch)
    return _png(out), w // SCALE, h // SCALE


def button_img(label: str) -> str:
    png, w, h = render_button(label)
    cid = _register(png)
    alt = html.escape(label, quote=True)
    return (
        f'<img src="cid:{cid}" alt="{alt}" width="{w}" height="{h}" '
        f'style="display:block;width:{w}px;height:{h}px;border:0;outline:none;border-radius:10px;'
        f'color:#1d4ed8;font-weight:700;font-size:15px;">'
    )


def text_img(text: str, size_px: int, *, letter_spacing_em: float = 0.0, uppercase: bool = False,
             fallback_colour: str = "#1d4ed8", valign: str = "baseline") -> str:
    shown = text.replace("i", "İ").replace("ı", "I").upper() if uppercase else text  # Türkçe büyük harf
    png, w, h = render_text(shown, size_px, letter_spacing_em)
    cid = _register(png)
    alt = html.escape(shown, quote=True)
    return (
        f'<img src="cid:{cid}" alt="{alt}" width="{w}" height="{h}" '
        f'style="display:inline-block;vertical-align:{valign};width:{w}px;height:{h}px;border:0;outline:none;'
        f'color:{fallback_colour};font-weight:700;font-size:{size_px}px;">'
    )


def vbar_img(width_px: int, height_px: int) -> str:
    cid = _register(render_bar(width_px, height_px, vertical=True))
    return (
        f'<img src="cid:{cid}" alt="" width="{width_px}" height="{height_px}" '
        f'style="display:block;width:{width_px}px;height:{height_px}px;border:0;outline:none;">'
    )


def bar_img(height_px: int, *, fade_out: bool = False, width_px: int = 544) -> str:
    cid = _register(render_bar(width_px, height_px, fade_out))
    return (
        f'<img src="cid:{cid}" alt="" width="{width_px}" height="{height_px}" '
        f'style="display:block;width:100%;max-width:{width_px}px;height:{height_px}px;border:0;outline:none;">'
    )
