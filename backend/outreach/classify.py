"""Gelen WhatsApp mesajının türü: otomatik yanıt mı, gerçek kişi mi, ne istiyor? Model kullanmaz, kurallıdır.

- auto     : WhatsApp Business karşılama/uzakta mesajı ya da işletmenin yapay zekâ yanıtı (Meta AI). Cevap sayılmaz.
- negative : açık ret
- demo     : demo/video istiyor
- other    : gerçek kişiden başka bir cevap

Canlı ölçüm (14–21 Aralık 2026, 12 cevap): otomatik yanıtlar 6–25 saniyede, gerçek kişiler en erken 153 saniyede yazdı.
"""

from __future__ import annotations

import re
from typing import Optional

AUTO, NEGATIVE, DEMO, OTHER = "auto", "negative", "demo", "other"

AUTO_SECONDS = 30
SHORT_CHARS = 80  # bu kadar hızlı ama kısa ve açık bir istek/ret gerçek kişiden sayılır

_FOLD = str.maketrans("ıİğĞşŞçÇöÖüÜâÂîÎ", "iIgGsScCoOuUaAiI")


def fold(text: str) -> str:
    """Küçük harf + Türkçe karaktersiz; kalıplar bu biçimde yazılır."""
    return (text or "").translate(_FOLD).lower().replace("\u0307", "")


_AUTO_RE = re.compile(
    r"hos ?geldiniz|iletisime gectig?i(n|niz) icin|(mesajiniz|ilginiz) icin tesekkur|"
    r"size nasil yardimci ol|en kisa surede (size )?(donus|geri don|cevap|yanit)|ekibimiz(e|den) (ilet|yonlendir)|"
    r"sizi ekibimize|bu (chat|sohbet) uzerinden|otomatik (mesaj|yanit|cevap)|calisma saatlerimiz|"
    r"thank you for contacting|how can we help|let us know how we can help|we are (currently )?(closed|unavailable)"
)
_HARD_NEGATIVE_RE = re.compile(
    r"ilgilenmiyor(um|uz)|istemiyor(um|uz)|dusunmuyor(um|uz)|rahatsiz etme|numarami(zi)? sil|\bstop\b|"
    r"\byazma(yin|yiniz|yin lutfen)?\b|\bmesaj atma(yin|yiniz)?\b|\bbir daha (yazma|arama|atma|mesaj atma)"
)
_SOFT_NEGATIVE_RE = re.compile(r"gerek yok|ihtiyac(im|imiz) yok")  # yanında istek/soru varsa ret değildir
_DEMO_WORD_RE = re.compile(r"\b(demo|video)")
_SEND_RE = re.compile(
    r"\b(gonder|yolla|at)(in|iniz|ir misin|ar misin|ir misiniz|ar misiniz|abilirsin|abilirsiniz|ebilirsin|ebilirsiniz|"
    r"arsan|arsaniz|irsen|irseniz)?\b"
    r"|^(merhaba\w*|selam\w*)?[\s,.!]*(olur|evet|tabi|tabii|tabiki|tabii ki)\b"  # "demo gönderebilirim" sorusuna evet
)
_ASK_RE = re.compile(r"\?|\bfiyat|\bucret|ne kadar|\bbilgi\b|detay")


def _negative(t: str) -> bool:
    if _HARD_NEGATIVE_RE.search(t):
        return True
    return bool(_SOFT_NEGATIVE_RE.search(t)) and not (_DEMO_WORD_RE.search(t) or _ASK_RE.search(t))


def classify(text: str, seconds: Optional[float] = None) -> str:
    """`seconds`: bizim son mesajımızdan bu yana geçen süre (bilinmiyorsa None)."""
    t = fold(text)
    boilerplate = bool(_AUTO_RE.search(t))
    fast = seconds is not None and seconds <= AUTO_SECONDS
    if fast and (boilerplate or len(t) > SHORT_CHARS):
        return AUTO
    if _negative(t):
        return NEGATIVE
    if _DEMO_WORD_RE.search(t):
        return DEMO
    if boilerplate or fast:
        return DEMO if fast and not boilerplate and _SEND_RE.search(t) else AUTO
    if _SEND_RE.search(t):
        return DEMO
    return OTHER
