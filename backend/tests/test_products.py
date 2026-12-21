"""Ürün kataloğu ve lead'e yapılandırılmış teklif (ajan tasarımı §14, adım 0)."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import products
from auth import verify_token
from database import (
    Base,
    BusinessEvent,
    Lead,
    LeadActivity,
    Product,
    ProductPrice,
    TagModel,
    LeadTag,
    User,
    get_db,
)
from main import app
from products import format_money, offer_text


@pytest.fixture()
def db(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            Product.__table__,
            ProductPrice.__table__,
            Lead.__table__,
            LeadActivity.__table__,
            BusinessEvent.__table__,
            TagModel.__table__,
            LeadTag.__table__,
        ],
    )
    s = sessionmaker(bind=engine)()
    s.add_all([
        User(id=1, username="owner", email="o@x.test", password_hash="x", role="owner"),
        User(id=2, username="emp", email="e@x.test", password_hash="x", role="employee", owner_id=1),
        User(id=9, username="other", email="z@x.test", password_hash="x", role="owner"),
    ])
    s.add_all([
        Lead(id=10, user_id=1, category="berber", isletme_adi="Alaz Berber"),
        Lead(id=90, user_id=9, category="berber", isletme_adi="Başka Firma"),
    ])
    s.commit()
    monkeypatch.setattr(products, "local_today", lambda: date(2026, 12, 8))
    yield s
    s.close()


@pytest.fixture()
def as_user(db):
    state = {"id": 1}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[verify_token] = lambda: db.get(User, state["id"])
    client = TestClient(app)

    def switch(user_id: int) -> TestClient:
        state["id"] = user_id
        return client

    yield switch
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(verify_token, None)


PRODUCT = {
    "name": "Randevu Sistemi",
    "description": "Online randevu ve hatırlatma",
    "category": "berber",
    "prices": [{"months": 12, "price": 9000}, {"months": 1, "price": 900}, {"months": 6, "price": 4800}],
}


def _create(client, body=PRODUCT):
    r = client.post("/api/products", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_money_and_offer_text():
    assert format_money(1234.5, "TRY") == "1.234,50 TRY"
    assert format_money(900, "TRY") == "900,00 TRY"
    assert format_money(1250000, "USD") == "1.250.000,00 USD"
    assert offer_text("Randevu", 6, 4800, "TRY") == "Randevu · 6 ay · 4.800,00 TRY"
    assert offer_text("Randevu", 12, 9000, "TRY").startswith("Randevu · Yıllık")


def test_create_and_list_products_sorted_prices(as_user):
    client = as_user(1)
    p = _create(client)
    assert [x["months"] for x in p["prices"]] == [1, 6, 12]
    assert p["prices"][2]["monthly"] == 750.0
    assert p["prices"][0]["label"] == "Aylık"
    listed = client.get("/api/products").json()
    assert [x["name"] for x in listed] == ["Randevu Sistemi"]


def test_invalid_prices_rejected(as_user):
    client = as_user(1)
    bad_months = dict(PRODUCT, prices=[{"months": 2, "price": 100}])
    assert client.post("/api/products", json=bad_months).status_code == 422
    dup = dict(PRODUCT, prices=[{"months": 1, "price": 100}, {"months": 1, "price": 200}])
    assert client.post("/api/products", json=dup).status_code == 422
    neg = dict(PRODUCT, prices=[{"months": 1, "price": -5}])
    assert client.post("/api/products", json=neg).status_code == 422
    assert client.post("/api/products", json=dict(PRODUCT, name="   ")).status_code == 422


def test_update_replaces_prices(as_user):
    client = as_user(1)
    p = _create(client)
    r = client.put(f"/api/products/{p['id']}", json=dict(PRODUCT, prices=[{"months": 3, "price": 2500}]))
    assert r.status_code == 200
    assert [x["months"] for x in r.json()["prices"]] == [3]


def test_archive_hides_and_blocks_offer(as_user):
    client = as_user(1)
    p = _create(client)
    assert client.post(f"/api/products/{p['id']}/archive").json()["archived"] is True
    assert client.get("/api/products").json() == []
    assert len(client.get("/api/products?include_archived=true").json()) == 1
    r = client.put("/api/leads/10/offer", json={"product_id": p["id"], "months": 1})
    assert r.status_code == 400
    assert client.post(f"/api/products/{p['id']}/unarchive").json()["archived"] is False


def test_catalog_is_edited_by_owner_only_and_org_scoped(as_user):
    p = _create(as_user(1))
    emp = as_user(2)
    assert [x["id"] for x in emp.get("/api/products").json()] == [p["id"]]
    assert emp.put(f"/api/products/{p['id']}", json=PRODUCT).status_code == 403
    assert emp.post("/api/products", json=PRODUCT).status_code == 403
    other = as_user(9)
    assert other.get("/api/products").json() == []
    assert other.put(f"/api/products/{p['id']}", json=PRODUCT).status_code == 404
    assert other.put("/api/leads/90/offer", json={"product_id": p["id"], "months": 1}).status_code == 404


def test_offer_uses_catalog_price_and_logs_activity(as_user, db):
    client = as_user(1)
    p = _create(client)
    r = client.put("/api/leads/10/offer", json={"product_id": p["id"], "months": 6})
    assert r.status_code == 200, r.text
    offer = r.json()
    assert offer["price"] == 4800.0 and offer["months"] == 6 and offer["date"] == "2026-12-08"
    assert offer["text"] == "Randevu Sistemi · 6 ay · 4.800,00 TRY"
    lead = db.get(Lead, 10)
    assert lead.teklif == offer["text"]
    acts = db.query(LeadActivity).filter(LeadActivity.lead_id == 10).all()
    assert [a.activity_type for a in acts] == ["teklif_verildi"]
    assert db.query(BusinessEvent).filter(BusinessEvent.lead_id == 10).count() == 1


def test_offer_manual_discount_and_missing_period(as_user):
    client = as_user(1)
    p = _create(client)
    r = client.put("/api/leads/10/offer", json={"product_id": p["id"], "months": 12, "price": 8000, "date": "2026-12-01"})
    assert r.json()["price"] == 8000.0 and r.json()["date"] == "2026-12-01"
    r = client.put("/api/leads/10/offer", json={"product_id": p["id"], "months": 3})
    assert r.status_code == 400  # katalogda 3 ay fiyatı yok, elle girilmeli
    r = client.put("/api/leads/10/offer", json={"product_id": p["id"], "months": 3, "price": 2500})
    assert r.status_code == 200


def test_offer_snapshot_survives_catalog_change(as_user):
    client = as_user(1)
    p = _create(client)
    client.put("/api/leads/10/offer", json={"product_id": p["id"], "months": 1})
    client.put(f"/api/products/{p['id']}", json=dict(PRODUCT, prices=[{"months": 1, "price": 1500}]))
    lead = client.get("/api/leads/10").json()
    assert lead["offer"]["price"] == 900.0
    assert lead["offer"]["product_name"] == "Randevu Sistemi"


def test_employee_offers_only_on_assigned_lead_and_clearable(as_user, db):
    owner = as_user(1)
    p = _create(owner)
    offer = {"product_id": p["id"], "months": 1}
    assert as_user(2).put("/api/leads/10/offer", json=offer).status_code == 404
    db.get(Lead, 10).assigned_user_id = 2
    db.commit()
    assert as_user(2).put("/api/leads/10/offer", json=offer).status_code == 200
    assert as_user(2).get("/api/leads/10").json()["offer"]["product_id"] == p["id"]
    owner = as_user(1)
    assert owner.delete("/api/leads/10/offer").status_code == 204
    assert owner.get("/api/leads/10").json()["offer"] is None


def test_revenue_prefers_structured_offer_price():
    from types import SimpleNamespace

    from revenue import lead_offer_amount

    structured = SimpleNamespace(teklif="Randevu Sistemi · 6 ay · 4.800,00 TRY", teklif_fiyat=4800)
    assert lead_offer_amount(structured) == 4800.0
    legacy = SimpleNamespace(teklif="8.500 TL", teklif_fiyat=None)
    assert lead_offer_amount(legacy) == 8500.0
