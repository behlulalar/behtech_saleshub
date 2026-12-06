"""Asistan cevaplarına Doğru/Yanlış geri bildirimi: kayıt, uç noktalar ve düzeltmelerin talimata örnek olarak eklenmesi."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ai.assistant_feedback import examples_block, select_examples, set_feedback
from ai.capabilities.chat_tools import build_chat_messages
from ai.deps import get_ai_context
from database import AssistantConversation, AssistantFeedback, AssistantMessage, Base
from main import app


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(
        engine, tables=[AssistantConversation.__table__, AssistantMessage.__table__, AssistantFeedback.__table__]
    )
    s = sessionmaker(bind=engine)()
    s.add_all([
        AssistantConversation(id=1, user_id=1, organization_id=1, title="a"),
        AssistantConversation(id=2, user_id=5, organization_id=2, title="b"),
    ])
    s.add_all([
        AssistantMessage(id=1, conversation_id=1, organization_id=1, user_id=1, role="user", content="Roof Tattoo'dan ne kadar kazandık?"),
        AssistantMessage(id=2, conversation_id=1, organization_id=1, user_id=1, role="assistant", content="Toplam gelir ₺265.000."),
        AssistantMessage(id=3, conversation_id=1, organization_id=1, user_id=1, role="user", content="Bugün ne yapmalıyım?"),
        AssistantMessage(id=4, conversation_id=1, organization_id=1, user_id=1, role="assistant", content="Alaz'ı ara."),
        AssistantMessage(id=5, conversation_id=2, organization_id=2, user_id=5, role="assistant", content="Başka kuruluş"),
    ])
    s.commit()
    yield s
    s.close()


@pytest.fixture()
def client(db):
    user = SimpleNamespace(id=1)
    app.dependency_overrides[get_ai_context] = lambda: (db, user, 1)
    yield TestClient(app)
    app.dependency_overrides.pop(get_ai_context, None)


def test_wrong_answer_is_saved_with_question_and_correction(db):
    msg = db.get(AssistantMessage, 2)
    row = set_feedback(db, organization_id=1, user_id=1, message=msg, verdict="wrong", correction="Roof Tattoo'dan ₺12.000 geldi.")
    assert row.question.startswith("Roof Tattoo") and row.answer == "Toplam gelir ₺265.000."
    # aynı cevap yeniden işaretlenince yeni satır açılmaz; doğru deyince düzeltme temizlenir
    set_feedback(db, organization_id=1, user_id=1, message=msg, verdict="correct", correction="boş kalmalı")
    rows = db.query(AssistantFeedback).all()
    assert len(rows) == 1 and rows[0].verdict == "correct" and rows[0].correction == ""


def test_user_messages_cannot_be_rated(db):
    with pytest.raises(ValueError):
        set_feedback(db, organization_id=1, user_id=1, message=db.get(AssistantMessage, 1), verdict="wrong")


def test_examples_pick_the_most_similar_wrong_answer(db):
    set_feedback(db, organization_id=1, user_id=1, message=db.get(AssistantMessage, 2), verdict="wrong",
                 correction="Tek işletme sorulunca yalnız o işletmenin gelirini ver: ₺12.000.")
    set_feedback(db, organization_id=1, user_id=1, message=db.get(AssistantMessage, 4), verdict="wrong",
                 correction="Önce bekleyen teklifler.")
    picked = select_examples(db, organization_id=1, user_message="Mavi Ink Tattoo'dan ne kadar kazandık?")
    assert picked[0].message_id == 2
    block = examples_block(db, organization_id=1, user_message="Mavi Ink Tattoo'dan ne kadar kazandık?")
    assert "YANLIŞ" in block and "₺12.000" in block and len(block) <= 1400
    assert examples_block(db, organization_id=2, user_message="gelir") == ""  # başka kuruluşun düzeltmeleri görünmez


def test_correct_answers_are_not_used_as_corrections(db):
    set_feedback(db, organization_id=1, user_id=1, message=db.get(AssistantMessage, 4), verdict="correct")
    assert examples_block(db, organization_id=1, user_message="Bugün ne yapmalıyım?") == ""


def test_examples_reach_the_system_prompt():
    msgs = build_chat_messages(locale="tr", history=[], user_message="selam", feedback_examples="\n\nÖRNEK-BLOĞU")
    assert msgs[0]["content"].endswith("ÖRNEK-BLOĞU")


def test_feedback_endpoints_round_trip(client, db):
    url = "/api/ai/conversations/1/messages/2/feedback"
    r = client.put(url, json={"verdict": "wrong", "correction": "₺12.000 olmalı"})
    assert r.status_code == 200 and r.json()["feedback"] == "wrong"
    detail = client.get("/api/ai/conversations/1").json()
    rated = {m["id"]: (m["feedback"], m["feedback_correction"]) for m in detail["messages"]}
    assert rated[2] == ("wrong", "₺12.000 olmalı") and rated[4] == (None, None)
    assert client.delete(url).json()["feedback"] is None
    assert db.query(AssistantFeedback).count() == 0


def test_feedback_rejects_user_messages_and_other_orgs(client):
    assert client.put("/api/ai/conversations/1/messages/1/feedback", json={"verdict": "correct"}).status_code == 404
    assert client.put("/api/ai/conversations/2/messages/5/feedback", json={"verdict": "correct"}).status_code == 404
    assert client.put("/api/ai/conversations/1/messages/2/feedback", json={"verdict": "belki"}).status_code == 422
