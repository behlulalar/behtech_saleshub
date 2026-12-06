"""Günlük e-posta AI özeti: çalışma kaydı cron işinde de kalıcı olmalı (commit)."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ai.capabilities import daily_email_paragraph as d
from config import settings
from database import AiRun, Base


@pytest.fixture()
def maker():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[AiRun.__table__])
    return sessionmaker(bind=engine)


@pytest.fixture(autouse=True)
def stubs(monkeypatch):
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "ai_daily_email", True)
    monkeypatch.setattr(d, "ai_is_configured", lambda: True)
    monkeypatch.setattr(d, "get_org_profile", lambda *a, **k: {"period_label": "Aralık", "yeni_kayit": 3})
    monkeypatch.setattr(d, "list_active_insights", lambda *a, **k: [])
    monkeypatch.setattr(d, "provider_and_model", lambda scope="assistant": ("nvidia", "nemotron"))


def test_successful_paragraph_run_survives_session_close(maker, monkeypatch):
    monkeypatch.setattr(d, "chat_completion", lambda **kw: ("Kısa özet.", {"total_tokens": 42}))
    db = maker()
    assert d.build_daily_email_paragraph(db, 1, requested_by=1) == "Kısa özet."
    db.close()  # cron işi gibi: commit yok, oturum kapanıyor
    row = maker().query(AiRun).one()
    assert (row.run_type, row.status, row.provider, row.tokens_total) == ("daily_email_paragraph", "success", "nvidia", 42)


def test_failed_llm_call_is_logged_too(maker, monkeypatch):
    def boom(**kw):
        raise RuntimeError("down")

    monkeypatch.setattr(d, "chat_completion", boom)
    db = maker()
    assert d.build_daily_email_paragraph(db, 1, requested_by=1) is None
    db.close()
    row = maker().query(AiRun).one()
    assert (row.status, row.error_code) == ("failed", "llm_error")


def test_empty_answer_is_logged_as_failed(maker, monkeypatch):
    monkeypatch.setattr(d, "chat_completion", lambda **kw: ("   ", {}))
    db = maker()
    assert d.build_daily_email_paragraph(db, 1, requested_by=1) is None
    db.close()
    assert maker().query(AiRun).one().error_code == "empty"


def test_complete_sentences_drops_the_half_finished_tail():
    assert d.complete_sentences("Birinci cümle. İkinci cümle bitiyor. Üçüncü yarım kal") == "Birinci cümle. İkinci cümle bitiyor."
    assert d.complete_sentences("Hiç nokta yok") == ""
    assert d.complete_sentences("Tam bitti!") == "Tam bitti!"


def test_truncated_model_answer_never_reaches_the_email(maker, monkeypatch):
    monkeypatch.setattr(d, "chat_completion", lambda **kw: ("İlk cümle tam. İkinci cümle yar", {"finish_reason": "length", "total_tokens": 9}))
    db = maker()
    assert d.build_daily_email_paragraph(db, 1, requested_by=1) == "İlk cümle tam."
    db.close()
    assert maker().query(AiRun).one().status == "success"


def test_answer_cut_without_a_length_flag_is_also_trimmed(maker, monkeypatch):
    monkeypatch.setattr(d, "chat_completion", lambda **kw: ("Tam cümle. Kesilmiş bir", {"finish_reason": "stop"}))
    assert d.build_daily_email_paragraph(maker(), 1, requested_by=1) == "Tam cümle."


def test_only_a_fragment_means_no_paragraph(maker, monkeypatch):
    monkeypatch.setattr(d, "chat_completion", lambda **kw: ("Yarım bir söz", {"finish_reason": "length"}))
    assert d.build_daily_email_paragraph(maker(), 1, requested_by=1) is None
