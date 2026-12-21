"""Ajan ekibinin sabitleri. Yeni ajan eklenince AGENTS'a bir satır eklenir."""

from __future__ import annotations

MODES = ("off", "shadow", "on")
RUN_STATUSES = ("running", "success", "partial", "skipped_budget", "skipped_locked", "failed")
RESOURCES = ("places", "tavily", "model_calls")
STALE_RUN_HOURS = 3
FINDING_TYPES = ("lead_candidate", "followup_task", "market_note", "message_draft", "segment_suggestion",
                 "close_lead")
FINDING_STATUSES = ("new", "approved", "edited", "rejected", "expired")
OPEN_STATUSES = ("new",)
SOURCE_KINDS = ("places", "web_page", "search_result", "crm")
CONFIDENCE = ("verified", "partial")
FINDING_TTL_DAYS = 14

# Sabah e-postasından ve gelen kutusundan okunabilen Türkçe adlar; varsayılan ayarlar.
AGENTS: dict[str, dict] = {
    "lead_hunter": {
        "label": "Müşteri avcısı",
        "description": "Seçtiğiniz sektör ve şehirde yeni işletmeler bulur, size aday olarak sunar.",
        "schedule": "0 4 * * *",
        "config": {"segments": [], "daily_candidates": 15},
        "daily_budget": {"places": 10, "tavily": 0, "model_calls": 60},
        "monthly_budget": {"places": 300, "tavily": 100},
    },
    "sales_follower": {
        "label": "Satış takipçisi",
        "description": "Takip zamanı gelen müşterileri bulur; nedeniyle birlikte görev ve mesaj taslağı önerir.",
        "schedule": "30 4 * * *",
        "config": {"daily_max": 10},
        "daily_budget": {"places": 0, "tavily": 0, "model_calls": 40},
    },
    "market_researcher": {
        "label": "Pazar araştırmacısı",
        "description": "Rakiplerin ürünlerini ve fiyatlarını araştırır; kaynaklı not çıkarır.",
        "schedule": "0 5 * * 0",
        "config": {"sector": "Yüzme / spor kulübü"},
        # Haftalık ajan: günlük sınır aylık hakkın güne bölünmesiyle değil, çalışma başına uygulanır (sahip: ~40/hafta)
        "daily_budget": {"places": 0, "tavily": 40, "model_calls": 40},
        "monthly_budget": {"tavily": 170},
        "budget_per_run": True,
    },
    "marketing_drafter": {
        "label": "Pazarlama taslakçısı",
        "description": "Onayladığınız pazar notlarından tanıtım metni ve mesaj taslağı hazırlar.",
        "schedule": "0 6 * * 1",
        "config": {"weekly_max": 5},
        "daily_budget": {"places": 0, "tavily": 0, "model_calls": 20},
    },
}

FINDING_TYPE_LABELS = {
    "lead_candidate": "Aday işletme",
    "followup_task": "Takip görevi",
    "market_note": "Pazar notu",
    "message_draft": "Mesaj taslağı",
    "segment_suggestion": "Hedef önerisi",
    "close_lead": "Kapatma önerisi",
}
