"""NVIDIA bağlantı testi ucu: cevap eşlemesi (chat() taklit edilir; ağ/veritabanı yok)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from agent import nvidia_client as nc
from agent import router as r
from config import settings

USER = SimpleNamespace(id=1)


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "nvapi-TEST-KEY-NOT-REAL")
    monkeypatch.setattr(settings, "nvidia_model", "nvidia/nemotron-3-ultra-550b-a55b")


def test_success_returns_model_reported_by_provider(monkeypatch):
    monkeypatch.setattr(
        r,
        "chat",
        lambda db, **kw: nc.NvidiaResult(
            text=" pong \n",
            model_returned="nvidia/nemotron-3-ultra-550b-a55b",
            tokens_prompt=10,
            tokens_completion=3,
            tokens_total=13,
            duration_ms=1234,
            run_id=5,
            attempts=1,
        ),
    )
    out = r.post_nvidia_test(db=None, user=USER)
    assert out.ok and out.configured
    assert out.model_returned == "nvidia/nemotron-3-ultra-550b-a55b"
    assert out.reply == "pong" and out.latency_ms == 1234 and out.run_id == 5 and out.tokens_total == 13
    assert "nvapi" not in out.model_dump_json()


def test_provider_failure_is_reported_not_raised(monkeypatch):
    def boom(db, **kw):
        raise nc.NvidiaCallError("nvidia_auth_failed", "NVIDIA anahtarı reddedildi (401)", status_code=401, run_id=9)

    monkeypatch.setattr(r, "chat", boom)
    out = r.post_nvidia_test(db=None, user=USER)
    assert out.ok is False and out.configured is True
    assert out.error_code == "nvidia_auth_failed" and out.http_status == 401 and out.run_id == 9
    assert "401" in out.message


def test_missing_key_is_reported_without_calling_provider(monkeypatch):
    monkeypatch.setattr(settings, "nvidia_api_key", "")

    def must_not_call(db, **kw):  # pragma: no cover
        raise AssertionError("anahtar yokken NVIDIA çağrılmamalı")

    monkeypatch.setattr(r, "chat", must_not_call)
    out = r.post_nvidia_test(db=None, user=USER)
    assert out.ok is False and out.configured is False and out.error_code == "nvidia_not_configured"
