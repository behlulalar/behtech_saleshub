"""Uygulama takvimi — Türkiye (Europe/Istanbul). Otomasyon ve 'bugün' mantığı için."""
from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

APP_TZ = ZoneInfo("Europe/Istanbul")


def local_now() -> datetime:
    return datetime.now(APP_TZ)


def local_today() -> date:
    return local_now().date()


def utc_naive_to_local_date(value: datetime) -> date:
    """DB'deki naive UTC zaman damgasını İstanbul takvim gününe çevirir."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(APP_TZ).date()
