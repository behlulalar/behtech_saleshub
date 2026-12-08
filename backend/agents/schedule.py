"""Küçük cron eşleştirici (dakika saat gün ay haftagünü; *, sayı, liste, aralık, */adım).

Ajanların takvimi `agent_settings.schedule`'da tutulur; sunucu crontab'ı yalnızca 15 dakikada bir
`jobs/run_agents.py --due` çalıştırır, hangi ajanın zamanı geldiğine burası karar verir.
"""

from __future__ import annotations

from datetime import datetime, timedelta

_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))


def _field(expr: str, lo: int, hi: int) -> set[int]:
    out: set[int] = set()
    for part in expr.split(","):
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            step = int(step_s)
            if step <= 0:
                raise ValueError("Geçersiz adım")
        if part == "*":
            a, b = lo, hi
        elif "-" in part:
            a_s, b_s = part.split("-", 1)
            a, b = int(a_s), int(b_s)
        else:
            a = b = int(part)
        if a < lo or b > hi or a > b:
            raise ValueError(f"Aralık dışı: {part}")
        out.update(range(a, b + 1, step))
    return out


def parse_cron(expr: str) -> tuple[set[int], ...]:
    parts = (expr or "").split()
    if len(parts) != 5:
        raise ValueError("Cron ifadesi 5 alan olmalı")
    fields = tuple(_field(p, lo, hi) for p, (lo, hi) in zip(parts, _RANGES))
    if 7 in fields[4]:  # Pazar hem 0 hem 7 yazılabilsin
        fields[4].add(0)
    return fields


def matches(expr: str, when: datetime) -> bool:
    minute, hour, dom, month, dow = parse_cron(expr)
    cron_dow = (when.weekday() + 1) % 7  # Python: Pazartesi=0 → cron: Pazar=0
    return when.minute in minute and when.hour in hour and when.day in dom and when.month in month and cron_dow in dow


def last_fire_within(expr: str, now: datetime, window_minutes: int) -> datetime | None:
    """`now`'dan geriye `window_minutes` içinde takvimin tetiklendiği son dakika (yerel saat)."""
    base = now.replace(second=0, microsecond=0)
    for back in range(window_minutes):
        t = base - timedelta(minutes=back)
        if matches(expr, t):
            return t
    return None
