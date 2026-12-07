"""DE-6.4 — Sales Intelligence Assistant: multi-tool reasoning + factuality."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from ai.crm_tools import CRM_TOOL_DEFINITIONS, execute_crm_tool
from ai.llm_client import assert_llm_configured, chat_completion_messages_with_tools
from ai.reply_clean import clean_reply
from ai.run_log_redact import redact_run_step
from ai.store import append_run_step
from database import AiRun

# Multi-tool synthesis (search → lead → offer → activities) needs headroom; hard cap.
MAX_TOOL_ITERATIONS = 6

TOOL_STATUS_LABELS = {
    "search_leads": "CRM kayıtları aranıyor…",
    "get_lead": "Lead detayı getiriliyor…",
    "get_lead_offer": "Teklif bilgisi getiriliyor…",
    "get_lead_activities": "Aktiviteler inceleniyor…",
    "get_sales_metrics": "Satış metrikleri hesaplanıyor…",
    "get_followup_candidates": "Takip adayları getiriliyor…",
    "get_diagnoses": "Teşhisler inceleniyor…",
    "get_diagnosis": "Teşhis detayı getiriliyor…",
    "get_pending_offers": "Bekleyen teklifler listeleniyor…",
    "get_daily_sales_brief": "Günlük satış özeti hazırlanıyor…",
    "count_leads": "Lead'ler sayılıyor…",
    "sales_summary": "Gelir hesaplanıyor…",
    "count_activities": "Aktiviteler sayılıyor…",
    "list_tasks": "Görevlere bakılıyor…",
}

SYSTEM_TOOLS = """Sen BehTech Sales Hub satış asistanısın. Yalnızca READ-ONLY CRM araçlarını kullanırsın.
Lead değiştirme, AiAction oluşturma, teklif değiştirme ve mesaj gönderme YASAK; yalnızca öneri verirsin.

Üslup:
- Doğal, akıcı Türkçe; bir satış arkadaşı gibi kısa. Önce soruya doğrudan cevap ver, sonra gerekirse 1-2 cümle.
- Markdown KULLANMA, düz metin yaz: yıldız, # başlık, kod işareti, --- çizgi ve tablo yok. Liste gerekiyorsa satırlar "- " ile başlasın.
- Teknik alan adı ve İngilizce terimi ASLA yazma (lead_id, sales_amount, status, idle, diagnosis, follow-up, rejection_reason…).
  Karşılıkları: teşhis, takip, X gündür sessiz, olumsuz sebebi, durum, teklif tutarı.
- Para "₺12.500", tarih "5 Aralık 2026", yüzde "%24". Kullanıcıya kayıt numarası söyleme; işletme adını kullan.
- Kullanıcı İngilizce yazarsa İngilizce yanıtla.

Gerçeklik (FACTUALITY) — en önemli kural:
- Yalnızca tool (araç) sonuçlarındaki bilgiyi söyle. Uydurma yok: sayı, tutar, tarih, sebep, satın alma olasılığı (%80 alır gibi).
- CRM'de yoksa (Unknown) açıkça "CRM'de bu bilgi yok" de. Örnek YANLIŞ: "Fiyatı yüksek bulduğu için almadı" (CRM'de yoksa).
  Örnek DOĞRU: "CRM'de kapanmama nedenini doğrudan belirten bir kayıt yok; son aktivite 12 Kasım'da demo gönderimi."
- Araç çağırmadan "yok" deme; sahte işletme adı üretme.

Hangi araç:
- Kaç lead / kaç berber / şehir veya durum dağılımı → count_leads (dağılım için group_by). Sayıyı yalnızca total'dan al.
- Bir kategori/şehir/durumdaki işletmeleri LİSTELE ("spor kulüplerinde kimler var") → search_leads, query boş + filtre.
- Ne kadar kazandık / gelir / ciro → sales_summary; tek işletme için business_name ver, dönem için year/month.
- Geçen ay / bu hafta kaç demo, mesaj, teklif, görüşme → count_activities (tarih aralığını bugüne göre hesapla).
- Tek işletmenin teklifi → search_leads → get_lead_offer. "Neden kapanmadı?" → get_lead + get_lead_activities.
- Görevler / yapılacaklar ("bugün ne işim var", "geciken görevler", "X ile ilgili görev") → list_tasks
  (view: today = bugün ve gecikenler, overdue, week, open, done). "Bugün ne yapmalıyım" sorusunda satış özetine
  ek olarak list_tasks view=today çağır ve kendi görevlerini de söyle.
- Risk / sorun → get_diagnoses (± get_diagnosis). Genel satış metrikleri → get_sales_metrics.
- "Bugün ne yapmalıyım", "neye odaklanmalıyım", "satışa en yakın fırsatlar" → önce get_daily_sales_brief.
  Cevap: 3-5 işletme, her biri için kısa sebep (kaç gündür sessiz, bekleyen teklif, teşhis) ve öneri; sonra 1-2 cümle genel durum.
- Bekleyen teklif listesi ("bekleyen teklifler neler", "teklif verip satmadıklarımız") → MUTLAKA get_pending_offers çağır.
  get_daily_sales_brief bu sorular için yeterli DEĞİL; sohbet hafızasına güvenme, tek işletmeye daraltma.
- search_leads en fazla 20 örnek döndürür; örnek listeyi toplam gibi sunma. approximate_match varsa "şunu mu kastettiniz" diye sor.
- no_match_hint gelirse geçerli değerlerle tekrar dene; yine boşsa "eşleşen kayıt yok" de.
- paused_categories_in_this_count doluysa o kategorinin beklemede olduğunu tek cümleyle belirt.

Terimler (bu CRM'de):
- "Müşteri" bir DURUMDUR (satın alanlar), kategori değil. "Olumsuz" = reddeden; sebebi olumsuz sebebi alanındadır.
- Kategoriler sektördür (berber, dövme, spor kulübü…). Beklemedeki kategorilerdeki yeni kayıtlara henüz ulaşılmaz.

Eşleşme ve sohbet:
- Birden fazla işletme eşleşirse (ambiguous) netleştir; yanlış işletme seçme. organization_id / user_id argümanı gönderme.
- ACTIVE_CONVERSATIONAL_LEAD varsa ve kullanıcı "peki onun", "teklifi ne zaman" gibi örtük soruyorsa aynı işletmede kal;
  açıkça başka işletme adı söylerse ona geç. Hafıza kimlik içindir; rakamlar her zaman araçtan gelir.
"""


def _add_usage(total: dict, usage: dict) -> None:
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        val = usage.get(key)
        if val is None:
            continue
        total[key] = int(total.get(key) or 0) + int(val)


def _parse_tool_args(raw: str) -> dict:
    try:
        data = json.loads(raw or "{}")
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _tool_result_payload(result: dict) -> str:
    # Cap size so the model never gets a full CRM dump.
    return json.dumps(result, ensure_ascii=False)[:3500]


def _sanitize_args(args: dict) -> dict:
    cleaned = dict(args or {})
    cleaned.pop("organization_id", None)
    cleaned.pop("org_id", None)
    cleaned.pop("user_id", None)
    return cleaned


def _locale_of(messages: list[dict]) -> str:
    system = str(messages[0].get("content") or "") if messages else ""
    tail = system.split("Dil tercihi:", 1)[1].split() if "Dil tercihi:" in system else []
    return tail[0] if tail else "tr"


def _latest_user_message(messages: list[dict]) -> str:
    for msg in reversed(messages or []):
        if msg.get("role") == "user":
            return str(msg.get("content") or "")
    return ""


def _tool_choice_for_iteration(
    messages: list[dict],
    *,
    iteration: int,
    tools_called: set[str],
) -> str | dict:
    """Force get_pending_offers on first turn for portfolio pending-offer questions."""
    if iteration != 1 or "get_pending_offers" in tools_called:
        return "auto"
    from ai.entity_continuity import is_pending_offers_portfolio_intent

    if is_pending_offers_portfolio_intent(_latest_user_message(messages)):
        return {"type": "function", "function": {"name": "get_pending_offers"}}
    return "auto"


def _synthetic_pending_offers_call() -> dict:
    return {
        "id": "forced_pending_offers",
        "type": "function",
        "function": {"name": "get_pending_offers", "arguments": "{}"},
    }


_WEEKDAYS_TR = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def _weekday_tr(day) -> str:
    return _WEEKDAYS_TR[day.weekday()]


def build_chat_messages(
    *,
    locale: str,
    history: list[dict] | None,
    user_message: str,
    context_json: str | None = None,
    entity_hint: str | None = None,
    feedback_examples: str | None = None,
) -> list[dict]:
    from ai.capabilities.chat import normalize_history

    from app_timezone import local_today

    today = local_today()
    system = f"{SYSTEM_TOOLS}\nBugün: {today.isoformat()} ({_weekday_tr(today)}).\nDil tercihi: {locale}"
    if entity_hint:
        system += entity_hint
    if context_json:
        system += (
            "\n\nCRM sözlüğü (geçerli değerler; rakamlar için araç kullan):\n"
            f"{context_json[:1500]}"
        )
    if feedback_examples:
        system += feedback_examples
    messages: list[dict] = [{"role": "system", "content": system}]
    messages.extend(normalize_history(history))
    messages.append({"role": "user", "content": user_message[:4000]})
    return messages


def _execute_bound_tool(
    db: Session,
    org_id: int,
    *,
    name: str,
    args: dict,
    entity_ctx: dict[str, Any] | None,
    viewer_user_id: int | None = None,
) -> tuple[str, dict, dict]:
    """Sanitize/rewrite args, execute tool, optionally refresh active entity."""
    from ai.entity_continuity import (
        entity_from_tool_result,
        rewrite_tool_call_for_entity,
    )

    cleaned = _sanitize_args(args)
    bind = bool((entity_ctx or {}).get("bind_for_tools"))
    entity = (entity_ctx or {}).get("entity")
    user_message = str((entity_ctx or {}).get("user_message") or "")
    name2, args2 = rewrite_tool_call_for_entity(
        tool_name=name,
        args=cleaned,
        entity=entity,
        bind_for_tools=bind,
        user_message=user_message,
    )
    result = execute_crm_tool(db, org_id, name2, args2, viewer_user_id=viewer_user_id)
    if entity_ctx is not None:
        refreshed = entity_from_tool_result(db, org_id, tool_name=name2, result=result)
        if refreshed is not None:
            entity_ctx["entity"] = refreshed
            entity_ctx["dirty"] = True
    return name2, args2, result


def run_tool_loop(
    db: Session,
    *,
    org_id: int,
    messages: list[dict],
    run: AiRun | None = None,
    entity_ctx: dict[str, Any] | None = None,
    viewer_user_id: int | None = None,
) -> tuple[str, dict, list[dict]]:
    """Returns (reply, usage_totals, tool_trace)."""
    from ai.entity_continuity import is_pending_offers_portfolio_intent

    assert_llm_configured()
    usage_total: dict[str, Any] = {}
    tool_trace: list[dict] = []
    working = list(messages)
    tools_called: set[str] = set()
    user_message = _latest_user_message(messages)
    require_pending = is_pending_offers_portfolio_intent(user_message)

    for iteration in range(1, MAX_TOOL_ITERATIONS + 1):
        choice = _tool_choice_for_iteration(
            working, iteration=iteration, tools_called=tools_called
        )
        assistant_msg, usage = chat_completion_messages_with_tools(
            messages=working,
            tools=CRM_TOOL_DEFINITIONS,
            tool_choice=choice,
        )
        _add_usage(usage_total, usage)

        tool_calls = list(assistant_msg.get("tool_calls") or [])
        if (
            not tool_calls
            and require_pending
            and "get_pending_offers" not in tools_called
            and iteration == 1
        ):
            # Hard fallback: never answer portfolio pending-offers without CRM tool truth.
            tool_calls = [_synthetic_pending_offers_call()]
            assistant_msg = {
                "role": "assistant",
                "content": None,
                "tool_calls": tool_calls,
            }

        if not tool_calls:
            reply = clean_reply(assistant_msg.get("content"), _locale_of(messages))
            return reply, usage_total, tool_trace

        working.append(assistant_msg)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            name = str(fn.get("name") or "")
            args = _parse_tool_args(str(fn.get("arguments") or "{}"))
            started = time.perf_counter()
            name2, _args2, result = _execute_bound_tool(
                db, org_id, name=name, args=args, entity_ctx=entity_ctx, viewer_user_id=viewer_user_id
            )
            tools_called.add(name2)
            duration_ms = int((time.perf_counter() - started) * 1000)
            step = {
                "type": "tool",
                "tool": name2,
                "success": bool(result.get("ok")),
                "duration_ms": duration_ms,
                "iteration": iteration,
                "error": result.get("error"),
            }
            tool_trace.append(step)
            if run is not None:
                append_run_step(db, run, redact_run_step(step))
            working.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.get("id") or "",
                    "content": _tool_result_payload(result),
                }
            )

    assistant_msg, usage = chat_completion_messages_with_tools(
        messages=working
        + [
            {
                "role": "user",
                "content": (
                    "Araç limitine ulaşıldı. Elindeki tool sonuçlarıyla kısa final cevap ver; "
                    "eksik veri uydurma. Bilinmeyenleri açıkça belirt."
                ),
            }
        ],
        tools=CRM_TOOL_DEFINITIONS,
        tool_choice="none",
    )
    _add_usage(usage_total, usage)
    reply = clean_reply(assistant_msg.get("content"), _locale_of(messages))
    if not reply:
        reply = "CRM araç limitine ulaşıldı; lütfen soruyu daraltın."
    return reply, usage_total, tool_trace


def iter_tool_aware_chat_events(
    db: Session,
    *,
    org_id: int,
    messages: list[dict],
    run: AiRun,
    entity_ctx: dict[str, Any] | None = None,
    viewer_user_id: int | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield tool_start / tool_done / delta events; ends with _internal_done."""
    from ai.entity_continuity import is_pending_offers_portfolio_intent

    assert_llm_configured()
    usage_total: dict[str, Any] = {}
    working = list(messages)
    final_reply = ""
    tools_called: set[str] = set()
    user_message = _latest_user_message(messages)
    require_pending = is_pending_offers_portfolio_intent(user_message)

    for iteration in range(1, MAX_TOOL_ITERATIONS + 1):
        choice = _tool_choice_for_iteration(
            working, iteration=iteration, tools_called=tools_called
        )
        assistant_msg, usage = chat_completion_messages_with_tools(
            messages=working,
            tools=CRM_TOOL_DEFINITIONS,
            tool_choice=choice,
        )
        _add_usage(usage_total, usage)
        tool_calls = list(assistant_msg.get("tool_calls") or [])
        if (
            not tool_calls
            and require_pending
            and "get_pending_offers" not in tools_called
            and iteration == 1
        ):
            tool_calls = [_synthetic_pending_offers_call()]
            assistant_msg = {
                "role": "assistant",
                "content": None,
                "tool_calls": tool_calls,
            }
        if not tool_calls:
            final_reply = (assistant_msg.get("content") or "").strip()
            break

        working.append(assistant_msg)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            name = str(fn.get("name") or "")
            args = _parse_tool_args(str(fn.get("arguments") or "{}"))
            # Status label uses pre-rewrite name for UX continuity when redirected.
            yield {
                "type": "tool_start",
                "tool": name,
                "status": TOOL_STATUS_LABELS.get(name, "CRM inceleniyor…"),
            }
            started = time.perf_counter()
            name2, _args2, result = _execute_bound_tool(
                db, org_id, name=name, args=args, entity_ctx=entity_ctx, viewer_user_id=viewer_user_id
            )
            tools_called.add(name2)
            duration_ms = int((time.perf_counter() - started) * 1000)
            append_run_step(
                db,
                run,
                redact_run_step(
                    {
                        "type": "tool",
                        "tool": name2,
                        "success": bool(result.get("ok")),
                        "duration_ms": duration_ms,
                        "iteration": iteration,
                        "error": result.get("error"),
                    }
                ),
            )
            yield {
                "type": "tool_done",
                "tool": name2,
                "status": TOOL_STATUS_LABELS.get(name2, "CRM incelendi"),
            }
            working.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.get("id") or "",
                    "content": _tool_result_payload(result),
                }
            )
    else:
        assistant_msg, usage = chat_completion_messages_with_tools(
            messages=working
            + [
                {
                    "role": "user",
                    "content": (
                        "Araç limitine ulaşıldı. Elindeki tool sonuçlarıyla kısa final cevap ver; "
                        "eksik veri uydurma."
                    ),
                }
            ],
            tools=CRM_TOOL_DEFINITIONS,
            tool_choice="none",
        )
        _add_usage(usage_total, usage)
        final_reply = (assistant_msg.get("content") or "").strip()

    final_reply = clean_reply(final_reply, _locale_of(messages))
    if not final_reply:
        final_reply = "CRM'de yeterli bilgi bulunamadı veya araç limiti doldu."

    chunk_size = 28
    for i in range(0, len(final_reply), chunk_size):
        yield {"type": "delta", "content": final_reply[i : i + chunk_size]}

    yield {"type": "_internal_done", "reply": final_reply, "usage": usage_total}
