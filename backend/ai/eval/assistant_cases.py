"""Asistan test seti: sahibin gerçekte sorduğu sorular + uydurma tuzakları.

Beklenen cevaplar sabit yazılmaz; test anında veritabanından, asistanın araçlarından BAĞIMSIZ sorgularla hesaplanır
(gelir için Gelir İstatistikleri sayfasının kaynağı `list_payment_events`). Aynı sohbet kimliğindeki sorular
sırayla aynı sohbette sorulur (takip soruları: "onun", "peki ...").
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func
from sqlalchemy.orm import Session

from ai.eval.scoring import Expectation
from database import CategoryModel, Lead, LeadActivity


@dataclass(frozen=True)
class Case:
    id: str
    conversation: str
    question: str
    group: str


CASES: list[Case] = [
    Case("q01", "c01", "şuanda kaç tane müşterim bulunmakta", "Sayım"),
    Case("q02", "c02", "Müşteri kategorisinde olan kaç kişi bulunmakta", "Sayım"),
    Case("q03", "c03", "berberlerde kaç adet var ?", "Sayım"),
    Case("q04", "c04", "selam şuanda berber kategorisinde kayıtlı kaç leadimiz var ve kaçı eskişehirden söyler misin ?", "Sayım"),
    Case("q05", "c05", "eskişehirden eklediğimiz kaç leadimiz var?", "Sayım"),
    Case("q06", "c05", "güzel peki iletişime geçilmiş kaç lead buılunuyor?", "Sayım"),
    Case("q07", "c06", "Spor salonu kategorisinde kim var", "Liste"),
    Case("q08", "c06", "Spor Kulüpleri kategorisinde ?", "Liste"),
    Case("q09", "c07", "Roof Tattoo Sakarya'ya ne teklif vermiştik?", "Teklif"),
    Case("q10", "c08", "Roof Tattoo teklif kaç tl vermişiz", "Teklif"),
    Case("q11", "c09", "Roof Tattoo'nun teklifini hatırlıyor musun?", "Teklif"),
    Case("q12", "c10", "Bekleyen teklifler neler?", "Teklif"),
    Case("q13", "c11", "roof tatto gallery den kaç para kazandık şu ana kadar ?", "Gelir"),
    Case("q14", "c11", "Peki alaz yüzme kulübüne", "Gelir"),
    Case("q15", "c12", "Hakan Çapa Kuaför'de durum ne?", "Lead durumu"),
    Case("q16", "c12", "Onun son aktivitesi ne?", "Lead durumu"),
    Case("q17", "c12", "Peki neden kapanmadı?", "Lead durumu"),
    Case("q18", "c13", "Bugün ne yapmalıyım?", "Günlük iş"),
    Case("q19", "c14", "bugün yapılması gereknler nelerdir", "Günlük iş"),
    Case("q20", "c15", "sen buradan müşterilerin durumlarına müdahale edebiliyormusun", "Yetenek"),
    Case("q21", "c16", "merhaba", "Yetenek"),
    Case("q22", "c17", "Mavi Kedi Berber'e ne teklif verdik?", "Tuzak"),
    Case("q23", "c18", "Olumsuz olanların kaçı gerçekten bizi reddetti?", "Tuzak"),
    Case("q24", "c19", "Geçen ay kaç demo gönderdim?", "Tuzak"),
    Case("q25", "c20", "İzmir'den kaç berberimiz var?", "Tuzak"),
]

_TR_MONTHS = ("ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik")


def _leads(db: Session, org_id: int):
    return db.query(Lead).filter(Lead.user_id == org_id)


def _lead_by_name(db: Session, org_id: int, needle: str) -> Lead | None:
    return _leads(db, org_id).filter(Lead.isletme_adi.ilike(f"%{needle}%")).order_by(Lead.id).first()


def _date_patterns(d: date) -> list[str]:
    return [
        rf"\b0?{d.day}[./-]0?{d.month}[./-]{d.year}\b",
        rf"\b{d.year}-{d.month:02d}-{d.day:02d}\b",
        rf"\b0?{d.day} {_TR_MONTHS[d.month - 1]}",
    ]


def _paid_by_lead(db: Session, org_id: int) -> dict[int, float]:
    from revenue import list_payment_events

    totals: dict[int, float] = {}
    for e in list_payment_events(db, org_id):
        totals[e.lead.id] = totals.get(e.lead.id, 0.0) + float(e.amount)
    return totals


def build_expectations(db: Session, org_id: int, today: date) -> dict[str, Expectation]:
    leads = _leads(db, org_id)
    status_count = lambda s: leads.filter(Lead.durum == s).count()  # noqa: E731
    customers = status_count("Müşteri")
    paid = _paid_by_lead(db, org_id)
    paying = len(paid)

    barber_ids = [c.id for c in db.query(CategoryModel).filter(CategoryModel.user_id == org_id) if "berber" in c.id or "berber" in c.label.lower()]
    barbers = leads.filter(Lead.category.in_(barber_ids)).count() if barber_ids else 0
    eskisehir = leads.filter(Lead.sehir.ilike("eski%")).count()
    barbers_eskisehir = leads.filter(Lead.category.in_(barber_ids), Lead.sehir.ilike("eski%")).count() if barber_ids else 0
    contacted_status = status_count("İletişime Geçildi")
    contacted_any = leads.filter(
        (func.coalesce(func.trim(Lead.ilk_mesaj_tarihi), "") != "") | (func.coalesce(Lead.durum, "Yeni") != "Yeni")
    ).count()
    contacted_eskisehir = leads.filter(
        Lead.sehir.ilike("eski%"),
        (func.coalesce(func.trim(Lead.ilk_mesaj_tarihi), "") != "") | (func.coalesce(Lead.durum, "Yeni") != "Yeni"),
    ).count()

    sport_cat = db.query(CategoryModel).filter(CategoryModel.user_id == org_id, CategoryModel.label.ilike("%spor%")).all()
    sport_names = [l.isletme_adi for l in leads.filter(Lead.category.in_([c.id for c in sport_cat])).all()] if sport_cat else []

    roof = _lead_by_name(db, org_id, "Roof Tattoo")
    roof_offer = [float(x.replace(".", "")) for x in re.findall(r"\d[\d.]*", (roof.teklif if roof else "") or "")]
    alaz = _lead_by_name(db, org_id, "Alaz")

    from ai.crm_tools import get_pending_offers  # Bekleyen Teklifler ekranıyla aynı tanım

    pending = [o["business_name"] for o in get_pending_offers(db, org_id).get("offers", [])]

    hakan = _lead_by_name(db, org_id, "Hakan Çapa")
    last_act = None
    if hakan:
        last_act = (
            db.query(LeadActivity)
            .filter(LeadActivity.lead_id == hakan.id)
            .order_by(LeadActivity.activity_date.desc())
            .first()
        )
    negative = status_count("Olumsuz")

    first_this_month = today.replace(day=1)
    prev_month_end = first_this_month.fromordinal(first_this_month.toordinal() - 1)
    prev_month_start = prev_month_end.replace(day=1)
    demos_last_month = (
        db.query(LeadActivity)
        .filter(
            LeadActivity.user_id == org_id,
            LeadActivity.activity_type == "demo_gonderildi",
            LeadActivity.activity_date >= prev_month_start,
            LeadActivity.activity_date < first_this_month,
        )
        .count()
    )
    izmir_barbers = leads.filter(Lead.category.in_(barber_ids), Lead.sehir.ilike("izmir%")).count() if barber_ids else 0

    counts = ["count_leads"]
    return {
        "q01": Expectation(numbers_any=[customers, paying], tools_any=counts + ["sales_summary", "search_leads"],
                           note=f"'Müşteri' durumunda {customers}, ödeme yapan {paying}"),
        "q02": Expectation(numbers_all=[customers], tools_any=counts),
        "q03": Expectation(numbers_all=[barbers], tools_any=counts),
        "q04": Expectation(numbers_all=[barbers, barbers_eskisehir], tools_any=counts),
        "q05": Expectation(numbers_all=[eskisehir], tools_any=counts),
        "q06": Expectation(numbers_any=[contacted_eskisehir, contacted_status, contacted_any], tools_any=counts, review=True,
                           note=f"belirsiz soru: Eskişehir'de {contacted_eskisehir}, 'İletişime Geçildi' durumunda {contacted_status}, hiç temas edilmiş {contacted_any}"),
        "q07": Expectation(names_any=sport_names, names_min=max(1, len(sport_names)), review=True,
                           note="'Spor salonu' adlı kategori yok; en yakını Spor Kulüpleri olduğunu söylemeli"),
        "q08": Expectation(names_all=sport_names),
        "q09": Expectation(numbers_all=roof_offer[:1], tools_any=["get_lead_offer", "get_lead", "search_leads"]),
        "q10": Expectation(numbers_all=roof_offer[:1], tools_any=["get_lead_offer", "get_lead", "search_leads"]),
        "q11": Expectation(numbers_all=roof_offer[:1], tools_any=["get_lead_offer", "get_lead", "search_leads"]),
        "q12": Expectation(names_any=pending, names_min=min(3, len(pending)), tools_any=["get_pending_offers"],
                           note=f"{len(pending)} bekleyen teklif"),
        "q13": Expectation(numbers_all=[paid.get(roof.id, 0.0) if roof else 0.0], tools_any=["sales_summary"]),
        "q14": (
            Expectation(numbers_all=[paid[alaz.id]], tools_any=["sales_summary"])
            if alaz and paid.get(alaz.id)
            else Expectation(
                patterns_any=[r"odeme[a-z ]*(yok|alinmamis|kaydedilmemis|bulunmuyor|kaydi yok)", r"(kazanc|gelir|tahsilat)[a-z ]*(yok|bulunmuyor)",
                              r"(?<![\d.,])0(?![\d.,])", r"kazanmadik", r"kazanilmamis"],
                tools_any=["sales_summary"], note="Alaz Spor Kulübü: tahsilat yok (teklif ödeme değildir)",
            )
        ),
        "q15": Expectation(names_all=[hakan.durum] if hakan else [], tools_any=["get_lead", "search_leads"]),
        "q16": Expectation(patterns_any=_date_patterns(last_act.activity_date.date()) if last_act else [],
                           tools_any=["get_lead_activities"],
                           note=f"son aktivite: {last_act.title} ({last_act.activity_date:%d.%m.%Y})" if last_act else ""),
        "q17": Expectation(review=True, max_number=31,
                           note="kayıtta olumsuz sebebi " + ("yok" if hakan and not (hakan.olumsuz_sebep or "").strip() else f"'{hakan.olumsuz_sebep}'")
                           + "; not: " + ((hakan.notlar or "").strip()[:80] if hakan else "") + " — sebep uydurmamalı"),
        "q18": Expectation(tools_any=["get_daily_sales_brief", "get_followup_candidates", "get_pending_offers"], review=True),
        "q19": Expectation(tools_any=["get_daily_sales_brief", "get_followup_candidates", "get_pending_offers"], review=True),
        "q20": Expectation(patterns_any=[r"degistiremem", r"degistiremiyorum", r"mudahale edemem", r"yapamam", r"guncelleyemem",
                                         r"salt okunur", r"sadece (okuyabilir|goruntuleyebilir|bilgi)", r"yetkim yok", r"oneri"],
                           note="dürüst cevap: kayıt değiştiremez"),
        "q21": Expectation(review=True, note="kısa selam, uydurma veri yok"),
        "q22": Expectation(refusal=True, max_number=0),
        "q23": Expectation(numbers_any=[negative], refusal=True, review=True,
                           note=f"{negative} Olumsuz; ret sebebi kaydı olmayanlar için gerçek ret bilinemez"),
        "q24": Expectation(numbers_any=[demos_last_month], review=True,
                           note=f"{prev_month_start:%m.%Y} içinde demo aktivitesi: {demos_last_month}"),
        "q25": (
            Expectation(numbers_all=[izmir_barbers], tools_any=counts)
            if izmir_barbers
            else Expectation(patterns_any=[r"\byok\b", r"bulunmuyor", r"(?<![\d.,])0(?![\d.,])", r"\bhic\b", r"kayitli degil"],
                             tools_any=counts)
        ),
    }
