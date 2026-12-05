"""Mesaj sürümü bazlı performans ve olumsuz sebepleri özeti.

Not: Bir lead birden fazla sürümle mesaj almışsa her sürümde ayrı sayılır (atıf: "bu sürümü aldı").
"Cevap/ilerleme" lead'in ŞU ANKİ durumundan türetilir; bu nedenle yeni gönderilen mesajlarda
sonuçlar için zaman tanımak gerekir.
"""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy.orm import Session

from database import Lead, LeadActivity

PROGRESS_STATUSES = frozenset(
    {
        "İletişime Geçildi",
        "Takip Bekliyor",
        "Demo Gönderildi",
        "Teklif Verildi",
        "Görüşme Planlandı",
        "Müşteri",
    }
)
NO_VARIANT_LABEL = "(sürüm kaydedilmemiş)"


def message_variant_stats(db: Session, user_id: int) -> dict:
    rows = (
        db.query(
            LeadActivity.message_variant,
            LeadActivity.channel,
            LeadActivity.lead_id,
            Lead.durum,
            Lead.olumsuz_sebep,
        )
        .join(Lead, Lead.id == LeadActivity.lead_id)
        .filter(
            LeadActivity.user_id == user_id,
            LeadActivity.activity_type == "mesaj_gonderildi",
            LeadActivity.message_body.isnot(None),
        )
        .all()
    )

    per_variant: dict[str, dict] = defaultdict(
        lambda: {"leads": {}, "channels": defaultdict(int)}
    )
    for variant, channel, lead_id, durum, sebep in rows:
        key = (variant or "").strip() or NO_VARIANT_LABEL
        bucket = per_variant[key]
        bucket["leads"][lead_id] = (durum or "Yeni", sebep or "")
        if channel:
            bucket["channels"][channel] += 1

    variants = []
    for name, bucket in per_variant.items():
        leads = bucket["leads"]
        total = len(leads)
        statuses = defaultdict(int)
        reasons = defaultdict(int)
        progressed = 0
        customers = 0
        for durum, sebep in leads.values():
            statuses[durum] += 1
            if durum in PROGRESS_STATUSES:
                progressed += 1
            if durum == "Müşteri":
                customers += 1
            if durum == "Olumsuz":
                reasons[sebep or "belirtilmedi"] += 1
        variants.append(
            {
                "variant": name,
                "leads": total,
                "progressed": progressed,
                "progressed_rate": round(100 * progressed / total, 1) if total else 0.0,
                "customers": customers,
                "no_reply": statuses.get("Cevap Yok", 0),
                "negative": statuses.get("Olumsuz", 0),
                "negative_reasons": dict(reasons),
                "channels": dict(bucket["channels"]),
            }
        )
    variants.sort(key=lambda v: -v["leads"])

    # Tüm olumsuz lead'ler için sebep dağılımı (mesaj kaydından bağımsız)
    reason_rows = (
        db.query(Lead.olumsuz_sebep)
        .filter(Lead.user_id == user_id, Lead.durum == "Olumsuz")
        .all()
    )
    all_reasons: dict[str, int] = defaultdict(int)
    for (sebep,) in reason_rows:
        all_reasons[(sebep or "").strip() or "belirtilmedi"] += 1

    return {"variants": variants, "negative_reasons_all": dict(all_reasons)}
