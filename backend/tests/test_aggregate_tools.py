"""Asistanın sayma/toplama araçları: tam toplamlar, Türkçe eşleşme, gelir, güvenlik."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai import aggregate_tools as agg
from ai.crm_tools import CrmToolError, execute_crm_tool
from database import Base, CategoryModel, Lead, LeadActivity


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Lead.__table__, CategoryModel.__table__, LeadActivity.__table__])
    session = sessionmaker(bind=engine)()
    session.add_all([
        CategoryModel(user_id=1, id="berber", label="Berberler"),
        CategoryModel(user_id=1, id="guzellik", label="Güzellik", paused=True),
        CategoryModel(user_id=1, id="dovme", label="Dövme"),
        CategoryModel(user_id=2, id="berber", label="Berberler"),
    ])
    n = 0

    def add(user, cat, city, durum="Yeni", **kw):
        nonlocal n
        n += 1
        session.add(Lead(user_id=user, category=cat, isletme_adi=f"İşletme {n}", sehir=city, durum=durum,
                         created_at=kw.pop("created_at", datetime(2026, 11, 29)), **kw))

    for _ in range(30):
        add(1, "berber", "Eskişehir")  # örnek limiti (20) aşılsın
    for _ in range(11):
        add(1, "berber", "İstanbul", "Cevap Yok", ilk_mesaj_tarihi="2026-11-30")
    add(1, "berber", "Bolu", "Olumsuz", olumsuz_sebep="Fiyat")
    for _ in range(5):
        add(1, "guzellik", "Eskişehir")
    add(1, "dovme", "Eskişehir", "Müşteri", satis_tutari=12500, satis_tarihi="2026-11-20")
    add(1, "dovme", "Sakarya", "Müşteri", satis_tutari=4000, satis_tarihi="2026-12-02")
    add(2, "berber", "Eskişehir")  # başka kuruluş: asla sayılmamalı
    session.commit()
    yield session
    session.close()


def test_total_is_the_real_count_not_a_capped_sample(db):
    out = agg.count_leads(db, 1, category="berber")
    assert out["total"] == 42 and out["all_leads_in_crm"] == 49  # 20'lik örnek limiti yok, başka kuruluş yok


def test_turkish_forms_match_city_and_category(db):
    assert agg.count_leads(db, 1, city="eskişehirden", category="berber")["total"] == 30
    assert agg.count_leads(db, 1, city="ESKISEHIR", category="Berberler")["total"] == 30
    assert agg.count_leads(db, 1, city="İstanbul")["total"] == 11


def test_group_by_and_status_filter(db):
    out = agg.count_leads(db, 1, category="berber", group_by="city")
    assert {g["value"]: g["count"] for g in out["groups"]} == {"Eskişehir": 30, "İstanbul": 11, "Bolu": 1}
    assert agg.count_leads(db, 1, status="cevap yok")["total"] == 11
    assert agg.count_leads(db, 1, status="Yeni")["total"] == 35  # "Yeni" tam eşleşir, başka durumlara taşmaz


def test_contacted_and_date_filters(db):
    assert agg.count_leads(db, 1, category="berber", contacted=True)["total"] == 12  # 11 mesajlı + 1 olumsuz durum
    assert agg.count_leads(db, 1, category="berber", contacted=False)["total"] == 30
    assert agg.count_leads(db, 1, created_from="2026-12-01")["total"] == 0
    assert agg.count_leads(db, 1, created_from="2026-11-01", created_to="2026-11-30")["total"] == 49


def test_no_match_returns_valid_values_hint_and_zero(db):
    out = agg.count_leads(db, 1, city="Atlantis")
    assert out["total"] == 0 and "Eskişehir" in out["no_match_hint"]["valid_values"]["şehir"]


def test_paused_categories_are_reported_and_included(db):
    out = agg.count_leads(db, 1, category="güzellik")
    assert out["total"] == 5 and out["paused_categories_in_this_count"] == ["Güzellik"]
    assert "paused_categories_in_this_count" not in agg.count_leads(db, 1, category="berber")  # ilgisizse not yok
    assert "paused_categories_in_this_count" not in agg.count_leads(db, 1, city="Eskişehir")  # genel sayımda not yok


def test_invalid_group_by_is_rejected(db):
    with pytest.raises(CrmToolError):
        agg.count_leads(db, 1, group_by="password")


def test_sales_summary_totals_groups_and_period(db):
    out = agg.sales_summary(db, 1)
    assert out["total_revenue"] == 16500 and out["payment_count"] == 2 and out["customer_count"] == 2
    assert agg.sales_summary(db, 1, year=2026, month=11)["total_revenue"] == 12500
    assert agg.sales_summary(db, 1, year=2026, month=12)["total_revenue"] == 4000
    by_city = agg.sales_summary(db, 1, group_by="city")["groups"]
    assert by_city[0] == {"value": "Eskişehir", "revenue": 12500.0, "payments": 1}
    assert agg.sales_summary(db, 1, category="dövme")["total_revenue"] == 16500
    assert agg.sales_summary(db, 1, category="berber")["total_revenue"] == 0


def test_sales_summary_for_one_lead_and_other_org_isolated(db):
    lead = db.query(Lead).filter(Lead.satis_tutari == 12500).one()
    assert agg.sales_summary(db, 1, lead_id=lead.id)["total_revenue"] == 12500
    assert agg.sales_summary(db, 2)["total_revenue"] == 0


def test_dispatcher_runs_tools_and_blocks_org_override(db):
    ok = execute_crm_tool(db, 1, "count_leads", {"city": "Eskişehir", "group_by": "category"})
    assert ok["ok"] is True and ok["result"]["total"] == 36
    blocked = execute_crm_tool(db, 1, "count_leads", {"user_id": 2})
    assert blocked == {"ok": False, "tool": "count_leads", "error": "forbidden_arg"}
    bad = execute_crm_tool(db, 1, "count_leads", {"group_by": "x"})
    assert bad["ok"] is False and bad["error"] == "invalid_group_by"
    assert execute_crm_tool(db, 1, "sales_summary", {"year": 2026})["result"]["total_revenue"] == 16500
