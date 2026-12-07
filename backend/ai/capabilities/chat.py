"""Faz 5 / DE-6.2 — Sales assistant chat (read-only CRM tools)."""

import time

from sqlalchemy.orm import Session

from ai.assistant_feedback import examples_block
from ai.capabilities.chat_tools import build_chat_messages, run_tool_loop
from ai.llm_client import assert_llm_configured
from ai.llm_config import provider_and_model
from ai.store import create_run, finish_run_failed, finish_run_success
from ai.usage import ensure_quota, record_usage
from database import User

MAX_HISTORY = 12

SYSTEM_BASE = """Sen BehTech Sales Hub satış asistanısın.
Yalnızca verilen CRM özet verisine dayan; uydurma lead veya rakam yazma.
Lead kaydı değiştiremez, mesaj gönderemezsin — sadece öneri ve yorum.
Kısa, net Türkçe (kullanıcı İngilizce yazarsa İngilizce yanıtla).
"""


def _build_context_block(db: Session, org_id: int, *, include_revenue: bool) -> str:
    """Kısa CRM sözlüğü: modelin filtrelerde doğru değerleri kullanması için (rakamlar araçlardan gelir).

    Eski sürüm şirket profili + KPI + öncelikli lead JSON'unu (~5000 karakter) her istekte gönderiyordu;
    bu hem jeton maliyetini ikiye katlıyordu hem de modelin eski listeden cevap uydurmasına yol açıyordu.
    """
    from collections import Counter

    from database import CategoryModel, Lead

    cats = db.query(CategoryModel).filter(CategoryModel.user_id == org_id).order_by(CategoryModel.label).all()
    rows = db.query(Lead.durum, Lead.sehir).filter(Lead.user_id == org_id).all()
    statuses = Counter((d or "").strip() for d, _ in rows if (d or "").strip())
    cities = Counter((c or "").strip() for _, c in rows if (c or "").strip())
    cat_text = ", ".join(f"{c.label}{' (beklemede)' if c.paused else ''}" for c in cats) or "-"
    status_text = ", ".join(name for name, _ in statuses.most_common()) or "-"
    city_text = ", ".join(name for name, _ in cities.most_common(10)) or "-"
    return f"Kategoriler: {cat_text}\nDurumlar: {status_text}\nŞehirler (en sık): {city_text}"


def normalize_history(history: list[dict] | None) -> list[dict]:
    from ai.conversation_context import (
        MAX_CONTEXT_MESSAGES,
        MAX_MESSAGE_CHARS,
        sanitize_content_for_model,
    )

    if not history:
        return []
    out: list[dict] = []
    for item in history[-max(MAX_HISTORY, MAX_CONTEXT_MESSAGES) :]:
        role = item.get("role")
        content = sanitize_content_for_model(
            (item.get("content") or "").strip(),
            max_chars=MAX_MESSAGE_CHARS,
        )
        if role not in ("user", "assistant") or not content:
            continue
        out.append({"role": role, "content": content})
    return out[-MAX_HISTORY:]


def run_sales_chat(
    db: Session,
    *,
    user: User,
    org_id: int,
    message: str,
    history: list[dict] | None = None,
    locale: str = "tr",
    conversation=None,
) -> tuple[str, int]:
    from ai.conversations_store import ROLE_ASSISTANT, append_message, get_conversation_for_org

    assert_llm_configured()
    ensure_quota(db, org_id, estimated_tokens=1200)

    text = message.strip()
    if not text:
        raise ValueError("empty_message")

    include_revenue = (user.account_type or "company") == "company"
    context = _build_context_block(db, org_id, include_revenue=include_revenue)

    from ai.entity_continuity import (
        active_entity_system_hint,
        resolve_conversational_entity,
        set_conversation_active_entity,
    )

    resolution = resolve_conversational_entity(
        db,
        org_id=org_id,
        conversation=conversation,
        user_message=text,
    )
    if conversation is not None and resolution.persist:
        set_conversation_active_entity(db, conversation, resolution.entity)
        db.flush()

    entity_ctx = {
        "entity": resolution.entity,
        "bind_for_tools": resolution.bind_for_tools,
        "user_message": text,
        "dirty": False,
    }
    messages = build_chat_messages(
        locale=locale,
        history=history,
        user_message=text,
        context_json=context,
        entity_hint=active_entity_system_hint(
            resolution.entity,
            bind_for_tools=resolution.bind_for_tools,
        ),
        feedback_examples=examples_block(db, organization_id=org_id, user_message=text),
    )

    provider, model = provider_and_model()
    run = create_run(
        db,
        org_id=org_id,
        requested_by=user.id,
        run_type="chat",
        input_data={
            "locale": locale,
            "message_len": len(text),
            "conversation_id": conversation.id if conversation is not None else None,
            "tools": True,
            "entity_reason": resolution.reason,
            "entity_bound": bool(resolution.bind_for_tools and resolution.entity),
        },
        provider=provider,
        model=model,
        prompt_version="sales_chat_intel_v1",
    )
    db.flush()
    started = time.perf_counter()

    try:
        reply, usage, tool_trace = run_tool_loop(
            db,
            org_id=org_id,
            messages=messages,
            run=run,
            entity_ctx=entity_ctx,
            viewer_user_id=user.id,
        )
        reply = (reply or "").strip()
        if not reply:
            finish_run_failed(db, run, error_code="empty_reply")
            raise RuntimeError("empty_reply")

        tokens = int(usage.get("total_tokens") or 0)
        if tokens <= 0:
            tokens = max(1, (len(text) + len(reply)) // 4)
        record_usage(db, org_id, tokens)
        duration_ms = int((time.perf_counter() - started) * 1000)
        finish_run_success(
            db,
            run,
            output_data={
                "reply_len": len(reply),
                "tool_calls": len(tool_trace),
                "tools": [t.get("tool") for t in tool_trace],
            },
            tokens_prompt=usage.get("prompt_tokens"),
            tokens_completion=usage.get("completion_tokens"),
            tokens_total=tokens,
            duration_ms=duration_ms,
        )
        if conversation is not None:
            live = get_conversation_for_org(
                db,
                organization_id=org_id,
                conversation_id=conversation.id,
                include_archived=False,
            )
            if live is not None:
                if entity_ctx.get("dirty") and entity_ctx.get("entity") is not None:
                    set_conversation_active_entity(db, live, entity_ctx["entity"])
                append_message(
                    db,
                    conversation=live,
                    user_id=user.id,
                    role=ROLE_ASSISTANT,
                    content=reply,
                    run_id=run.id,
                    touch_conversation=True,
                )
        db.commit()
        return reply, run.id
    except Exception:
        duration_ms = int((time.perf_counter() - started) * 1000)
        finish_run_failed(db, run, error_code="chat_failed", duration_ms=duration_ms)
        db.commit()
        raise
