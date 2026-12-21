"""Asistan için salt-okunur SAYMA ve TOPLAMA araçları (hesabı veritabanı/kod yapar, model değil).

Neden: `search_leads` en fazla 20 kayıt döndürür; model bunu "toplam" sanabilir. Bu araçlar tüm lead'leri sayar,
gruplar ve gelir toplar. Eşleştirme Türkçe harf katlamasıyla yapılır ("eskişehirden" → Eskişehir, "berber" → Berberler).

organization_id her zaman kimlik doğrulamasından gelir (model argümanı değil).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from agent.signals import fold
from ai.crm_tools import CrmToolError
from database import CategoryModel, Lead
from revenue import list_payment_events

MAX_GROUPS = 30
GROUP_FIELDS = ("city", "category", "status", "priority", "source", "month_created", "rejection_reason", "none")
REVENUE_GROUPS = ("none", "category", "city", "month", "customer")


def _matches(value: str, needle: str) -> bool:
    """Katlanmış karşılaştırma: tam eşitlik ya da biri diğerini içeriyor (ek almış yazımlar için: "eskişehirden")."""
    v, n = fold(value).strip(), fold(needle).strip()
    if not v or not n:
        return False
    if v == n:
        return True
    return (len(n) >= 3 and n in v) or (len(v) >= 3 and v in n)


def _exact_or_loose(values: list[str], needle: str) -> set[str]:
    """Önce tam eşleşme; yoksa gevşek eşleşme (aynı alan içinde 'Yeni' ile 'Yeni ...' karışmasın diye)."""
    n = fold(needle).strip()
    exact = {v for v in values if fold(v).strip() == n}
    return exact or {v for v in values if _matches(v, needle)}


def _parse_day(text: Any) -> date | None:
    try:
        return date.fromisoformat(str(text).strip()[:10])
    except (TypeError, ValueError):
        return None


def _category_labels(db: Session, org_id: int) -> tuple[dict[str, str], list[str]]:
    rows = db.query(CategoryModel).filter(CategoryModel.user_id == org_id).all()
    return {c.id: c.label for c in rows}, [c.label for c in rows if getattr(c, "paused", False)]


def count_leads(
    db: Session,
    org_id: int,
    *,
    city: str | None = None,
    category: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    source: str | None = None,
    rejection_reason: str | None = None,
    contacted: bool | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    group_by: str = "none",
) -> dict:
    group_by = (group_by or "none").strip().lower()
    if group_by not in GROUP_FIELDS:
        raise CrmToolError("invalid_group_by")

    labels, paused = _category_labels(db, org_id)
    rows = (
        db.query(
            Lead.id, Lead.category, Lead.sehir, Lead.durum, Lead.oncelik, Lead.source,
            Lead.olumsuz_sebep, Lead.ilk_mesaj_tarihi, Lead.created_at,
        )
        .filter(Lead.user_id == org_id)
        .all()
    )
    leads = [
        {
            "category": labels.get(r.category, r.category or ""),
            "category_id": r.category or "",
            "city": (r.sehir or "").strip(),
            "status": (r.durum or "").strip(),
            "priority": (r.oncelik or "").strip(),
            "source": (r.source or "").strip(),
            "rejection_reason": (r.olumsuz_sebep or "").strip(),
            "contacted": bool((r.ilk_mesaj_tarihi or "").strip()) or (r.durum or "Yeni") != "Yeni",
            "created": r.created_at.date() if r.created_at else None,
        }
        for r in rows
    ]
    universe = len(leads)

    applied: list[str] = []
    hints: dict[str, list[str]] = {}

    def apply_text(field: str, needle: str | None, label: str) -> None:
        nonlocal leads
        if not needle or not str(needle).strip():
            return
        values = sorted({lead[field] for lead in leads if lead[field]})
        if field == "category":  # kategori hem etiket hem kimlikle aranabilir
            ids = {lead["category_id"] for lead in leads}
            wanted = _exact_or_loose(values, needle)
            id_hits = _exact_or_loose(sorted(ids), needle)
            leads = [l for l in leads if l["category"] in wanted or l["category_id"] in id_hits]
        else:
            wanted = _exact_or_loose(values, needle)
            leads = [l for l in leads if l[field] in wanted]
        applied.append(f"{label}: {needle}")
        if not leads:
            hints[label] = values[:40]

    notes: list[str] = []
    # "Müşteri kategorisi" gibi: kategori olmayan ama bir DURUM adı olan değer durum filtresi olarak uygulanır
    if category and str(category).strip() and not status:
        cat_values = sorted({l["category"] for l in leads if l["category"]} | {l["category_id"] for l in leads})
        status_values = sorted({l["status"] for l in leads if l["status"]})
        if not _exact_or_loose(cat_values, category) and _exact_or_loose(status_values, category):
            notes.append(f"'{category}' bir kategori değil, durum olarak sayıldı.")
            status, category = category, None

    apply_text("city", city, "şehir")
    apply_text("category", category, "kategori")
    apply_text("status", status, "durum")
    apply_text("priority", priority, "öncelik")
    apply_text("source", source, "kaynak")
    apply_text("rejection_reason", rejection_reason, "olumsuz sebebi")

    if contacted is not None:
        leads = [l for l in leads if l["contacted"] == bool(contacted)]
        applied.append("iletişime geçilmiş" if contacted else "hiç iletişime geçilmemiş")
    start, end = _parse_day(created_from), _parse_day(created_to)
    if start:
        leads = [l for l in leads if l["created"] and l["created"] >= start]
        applied.append(f"eklenme ≥ {start.isoformat()}")
    if end:
        leads = [l for l in leads if l["created"] and l["created"] <= end]
        applied.append(f"eklenme ≤ {end.isoformat()}")

    groups: list[dict] = []
    truncated = False
    if group_by != "none":
        counter: Counter[str] = Counter()
        for lead in leads:
            if group_by == "month_created":
                key = lead["created"].strftime("%Y-%m") if lead["created"] else "(bilinmiyor)"
            else:
                key = lead[group_by] or "(boş)"
            counter[key] += 1
        ordered = counter.most_common()
        truncated = len(ordered) > MAX_GROUPS
        groups = [{"value": k, "count": c} for k, c in ordered[:MAX_GROUPS]]

    out: dict[str, Any] = {
        "total": len(leads),
        "all_leads_in_crm": universe,
        "filters_applied": applied,
        "group_by": group_by,
        "groups": groups,
        "groups_truncated": truncated,
        "note": "Toplam tüm eşleşen lead'lerin gerçek sayısıdır (örnek liste değil).",
    }
    # Not yalnızca kategoriye göre sayımda: genel sayımlarda model bunu ilgisiz cevaplara ekliyordu
    paused_in_result = sorted({l["category"] for l in leads if l["category"] in paused}) if category else []
    if paused_in_result:
        out["paused_categories_in_this_count"] = paused_in_result
    if notes:
        out["interpretation"] = notes
    if hints:
        out["no_match_hint"] = {
            "message": "Bir filtre hiç kayıtla eşleşmedi; geçerli değerlerden birini deneyin.",
            "valid_values": hints,
        }
    return out


def sales_summary(
    db: Session,
    org_id: int,
    *,
    year: int | None = None,
    month: int | None = None,
    category: str | None = None,
    city: str | None = None,
    lead_id: int | None = None,
    business_name: str | None = None,
    group_by: str = "none",
    top: int = 10,
) -> dict:
    """Tahsil edilen gelir (Gelir İstatistikleri sayfasıyla aynı ödeme kayıtları)."""
    matched_name = None
    if business_name and str(business_name).strip() and lead_id is None:
        from ai.lead_match import match_leads_by_name

        hits = match_leads_by_name(db, org_id, str(business_name))
        if not hits:
            return {
                "business_name_query": business_name,
                "no_match": True,
                "total_revenue": None,
                "note": "Bu adla eşleşen işletme yok; toplam geliri bu işletmenin geliri gibi SUNMA.",
            }
        if len(hits) > 1:
            paid: dict[int, float] = defaultdict(float)
            for e in list_payment_events(db, org_id):
                paid[e.lead.id] += e.amount
            return {
                "business_name_query": business_name,
                "ambiguous": True,
                "candidates": [{"business_name": h.isletme_adi, "city": h.sehir or "", "revenue": round(paid.get(h.id, 0.0), 2)} for h in hits],
                "note": "Birden fazla işletme eşleşti; hangisi olduğunu sor.",
            }
        lead_id, matched_name = hits[0].id, hits[0].isletme_adi
    group_by = (group_by or "none").strip().lower()
    if group_by not in REVENUE_GROUPS:
        raise CrmToolError("invalid_group_by")
    top = max(1, min(int(top or 10), 25))
    if month is not None and year is None:
        year = date.today().year
    if month is not None and not 1 <= int(month) <= 12:
        raise CrmToolError("invalid_month")

    labels, _paused = _category_labels(db, org_id)
    events = list_payment_events(db, org_id)
    all_time_total = round(sum(e.amount for e in events), 2)

    def keep(event) -> bool:
        lead = event.lead
        if lead_id is not None and lead.id != int(lead_id):
            return False
        if category and not (
            _matches(labels.get(lead.category, lead.category or ""), category) or _matches(lead.category or "", category)
        ):
            return False
        if city and not _matches(lead.sehir or "", city):
            return False
        if year is not None:
            if event.paid_on is None or event.paid_on.year != int(year):
                return False
            if month is not None and event.paid_on.month != int(month):
                return False
        return True

    chosen = [e for e in events if keep(e)]
    total = round(sum(e.amount for e in chosen), 2)
    customers = defaultdict(float)
    for e in chosen:
        customers[e.lead.isletme_adi] += e.amount

    groups: list[dict] = []
    if group_by != "none":
        agg: dict[str, float] = defaultdict(float)
        count: Counter[str] = Counter()
        for e in chosen:
            if group_by == "category":
                key = labels.get(e.lead.category, e.lead.category or "(boş)")
            elif group_by == "city":
                key = (e.lead.sehir or "").strip() or "(boş)"
            elif group_by == "month":
                key = e.paid_on.strftime("%Y-%m") if e.paid_on else "(tarihsiz)"
            else:
                key = e.lead.isletme_adi
            agg[key] += e.amount
            count[key] += 1
        groups = [
            {"value": k, "revenue": round(v, 2), "payments": count[k]}
            for k, v in sorted(agg.items(), key=lambda kv: kv[1], reverse=True)[:MAX_GROUPS]
        ]

    period = "tüm zamanlar"
    if year is not None:
        period = f"{int(year)}-{int(month):02d}" if month is not None else str(int(year))
    scope = f"tek işletme: {matched_name or (chosen[0].lead.isletme_adi if chosen else lead_id)}" if lead_id is not None else "seçilen filtre / tüm işletmeler"
    out = {
        "scope": scope,
        "period": period,
        "total_revenue": total,
        "payment_count": len(chosen),
        "customer_count": len(customers),
        "average_payment": round(total / len(chosen), 2) if chosen else 0.0,
        "top_customers": [
            {"business_name": name, "revenue": round(v, 2)}
            for name, v in sorted(customers.items(), key=lambda kv: kv[1], reverse=True)[:top]
        ],
        "group_by": group_by,
        "groups": groups,
        "note": "Gelir, kaydedilen tahsilatlardan (Gelir İstatistikleri ile aynı kaynak) hesaplanır; tahmin değildir.",
    }
    if lead_id is None:  # tek işletmede genel toplam verilmez: model onu işletmenin geliri sanıp karıştırıyordu
        out["all_time_revenue_in_crm"] = all_time_total
    return out


ACTIVITY_LABELS = {
    "demo_gonderildi": "Demo gönderildi",
    "mesaj_gonderildi": "Mesaj gönderildi",
    "teklif_verildi": "Teklif verildi",
    "takip_yapildi": "Takip yapıldı",
    "gorusme_planlandi": "Görüşme planlandı",
    "gorusme_yapildi": "Görüşme yapıldı",
    "telefon_gorusmesi": "Telefon görüşmesi",
    "arama_cevapsiz": "Arandı, ulaşılamadı",
    "ziyaret": "Ziyaret edildi",
    "satis_kaydedildi": "Satış kaydedildi",
    "durum_degisti": "Durum değişti",
    "kayit_olusturuldu": "Kayıt oluşturuldu",
    "diger": "Diğer",
}


def count_activities(
    db: Session,
    org_id: int,
    *,
    activity_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    group_by: str = "type",
) -> dict:
    """Aktivite sayıları (demo, mesaj, teklif, takip, görüşme, satış) tarih aralığında. Tarihler YYYY-MM-DD, iki uç dahil."""
    from datetime import datetime, timedelta

    from database import LeadActivity

    start, end = _parse_day(date_from), _parse_day(date_to)
    q = db.query(LeadActivity.activity_type, LeadActivity.activity_date).filter(LeadActivity.user_id == org_id)
    if start:
        q = q.filter(LeadActivity.activity_date >= datetime.combine(start, datetime.min.time()))
    if end:
        q = q.filter(LeadActivity.activity_date < datetime.combine(end + timedelta(days=1), datetime.min.time()))
    rows = q.all()
    wanted: set[str] | None = None
    if activity_type and str(activity_type).strip():
        needle = fold(str(activity_type))
        wanted = {k for k, label in ACTIVITY_LABELS.items() if needle in fold(label) or needle in k or fold(label).split()[0] in needle}
        if not wanted:
            raise CrmToolError("unknown_activity_type")
    counter: Counter[str] = Counter()
    for kind, when in rows:
        if wanted is not None and kind not in wanted:
            continue
        key = ACTIVITY_LABELS.get(kind, kind) if group_by != "month" else (when.strftime("%Y-%m") if when else "(tarihsiz)")
        counter[key] += 1
    return {
        "period": f"{start.isoformat() if start else 'başlangıç'} – {end.isoformat() if end else 'bugün'}",
        "activity_filter": sorted(ACTIVITY_LABELS[k] for k in wanted) if wanted else "tümü",
        "total": sum(counter.values()),
        "groups": [{"value": k, "count": c} for k, c in counter.most_common()],
        "note": "Aktivite kayıtlarından sayılır (lead durumundan değil).",
    }
