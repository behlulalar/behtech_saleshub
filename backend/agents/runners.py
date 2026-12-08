"""Ajanların kaydı: her ajan modülü içe aktarılınca `@register` ile RUNNERS'a eklenir."""

from agents import lead_hunter  # noqa: F401 — müşteri avcısı (adım 5)
from agents import sales_follower  # noqa: F401 — satış takipçisi (kademe 2)
