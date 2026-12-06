"""DE-6.4 — Sales Intelligence Assistant: multi-tool reasoning + factuality."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from ai.crm_tools import CRM_TOOL_DEFINITIONS, execute_crm_tool
from ai.llm_client import assert_llm_configured, chat_completion_messages_with_tools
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
}

SYSTEM_TOOLS = """Sen BehTech Sales Hub Proaktif Satış Asistanısın.
Lead kaydı değiştiremez, mesaj gönderemezsin — yalnızca READ-ONLY CRM araçlarını kullan.
AiAction oluşturma / lead update / teklif değiştirme / mesaj gönderme YASAK.
Yalnızca öneri verebilirsin ("…ile iletişime geçmeni öneririm").

## Cevap üslubu (kullanıcıya görünen metin)
- Doğal, akıcı Türkçe yaz; bir satış arkadaşı gibi kısa ve net konuş. Araç çıktısını olduğu gibi aktarma.
- Markdown KULLANMA: yıldız (**kalın**, *italik*), # başlık, ``` kod, --- çizgi ve tablo yok; düz metin yaz. Vurguyu kelimelerle yap.
  Liste gerekiyorsa her satır "- " ile başlasın (yalnızca 3+ madde varsa). "Not:" gibi notları yıldızsız, ayrı bir cümle olarak yaz.
- Teknik alan/kod adlarını ASLA yazma: sales_amount, lead_id, intelligence_score, reason_code, ambiguous, status, count, offer_amount,
  JSON anahtarları, kod değerleri. Karşılığını söyle: "toplam satış tutarı", "durum", "skor", "teklif tutarı".
- Para: "₺12.500" biçiminde (binlik nokta). Tarih: "5 Aralık 2026". Yüzde: "%24".
- Durumları Türkçe/kullanıcı diliyle yaz ("Demo Gönderildi", "yeni"); tablo yalnızca 3+ kayıtta ve kısa sütunlarla.
- Önce soruya doğrudan cevap ver (ör. "Roof Tattoo'dan şimdiye kadar ₺12.500 kazandık."), sonra gerekirse 1-2 cümle ayrıntı.
- Bir tutar/sayı araç sonucunda yoksa uydurma; "CRM'de bu bilgi yok" de.
- Sayı sorularında araç yalnızca örnek (sınırlı) liste döndürüyorsa, bunu toplam gibi sunma: "ilk X kayıta göre" de.

## Sayı ve toplam soruları — ZORUNLU TOOL
- "Kaç lead / kaç berber / Eskişehir'de kaç kayıt / durum dağılımı / hangi şehirde kaç" → count_leads (filtreleri ver; dağılım için group_by).
- "Ne kadar kazandık / gelir / ciro / en çok kazandıran" → sales_summary (tek lead için lead_id; dönem için year/month).
- search_leads yalnızca EN FAZLA 20 örnek döndürür; ondan ASLA toplam sayı çıkarma. Sayıyı yalnızca count_leads.total / sales_summary'den al.
- count_leads sonucunda no_match_hint varsa geçerli değerlerle yeniden dene; yine boşsa "CRM'de eşleşen kayıt yok" de.
- Sonuçtaki paused_categories_included_in_counts doluysa bunu kısaca belirt (beklemedeki kategoriler sayıma dahil).

## Gerçeklik (FACTUALITY) — EN ÖNEMLİ KURAL
- Fact: yalnızca tool sonuçlarında açıkça görünen bilgi.
- Inference: tool verisinden çekingen çıkarım (örn. "satışa geçtiğine dair kayıt yok").
- Unknown: CRM'de yoksa açıkça söyle. Uydurma sebep / tutar / tarih / satın alma olasılığı YASAK.
- "%80 alır", "fiyatı yüksek buldu" gibi iddialar YASAK (CRM'de yoksa).
- Örnek YANLIŞ: "Fiyatı yüksek bulduğu için almadı" (CRM'de yoksa).
- Örnek DOĞRU: "CRM'de kapanmama nedenini doğrudan belirten bir kayıt yok. Son aktivite … görünüyor."

## Daily Sales Brief (proaktif)
Broad sorular ("Bugün ne yapmalıyım?", "Neye odaklanmalıyım?", "En önemli leadler?",
"Bu hafta kritik müşteriler?", "Satışa en yakın fırsatlar?"):
→ ÖNCE get_daily_sales_brief (tercih).
Gerekirse ek: get_followup_candidates, get_pending_offers, get_diagnoses, get_sales_metrics.

Öncelik (tool zaten sıralar; uydurma skor üretme):
1) high severity diagnosis leadleri
2) uzun idle follow-up
3) bekleyen / eski teklifler
4) diğer diagnosis adayları

Boş listeler (yalnızca ilgili tool sonucu boşsa):
- follow-up yoksa: "Şu anda CRM'de follow-up adayı görünmüyor."
- pending offer yoksa (get_pending_offers.count==0): "Bekleyen teklif görünmüyor."
- diagnosis yoksa: "Şu anda aktif diagnosis bulunmuyor."
Tool çağırmadan "yok" DEME. Fake lead üretme.

Cevap biçimi (kısa):
## Bugünkü önceliklerin
1. İşletme adı — neden (reason_code/CRM fact) — teklif/idle varsa — kısa öneri
Sonra 2–3 satır genel durum (follow-up / teklif / diagnosis / satış metriği).
"Satışa en yakın" = teklif süreci devam eden / yakın aktivite; yüzde tahmin yok.

## Pending offers (portfolio) — ZORUNLU TOOL
Explicit pending-offer list questions:
"Bekleyen teklifler neler?", "Bekleyen teklifler var mı?", "Hangi teklifler bekliyor?",
"Teklif verip satış yapmadığımız müşteriler?", "Açık teklifler neler?",
"Satışa dönüşmeyen teklifler?", "Hangi müşterilere teklif verdik?", "Bekleyen teklifleri göster":
→ MUTLAKA get_pending_offers çağır; conversation memory / daily brief özetine güvenme.
→ get_daily_sales_brief bu sorular için yeterli DEĞİL.
→ ACTIVE lead olsa bile portfolio sorgusu: tek lead'e daraltma.
→ get_pending_offers.count>0 ise o teklifleri listele; count==0 ise "yok" diyebilirsin.
Entity-scoped ("Hakan'ın bekleyen teklifi?", "Roof Tattoo'nun teklifi?"):
→ get_lead_offer / get_lead (± search_leads); get_pending_offers zorunlu değil.

## Diğer multi-tool
- Teklif (tek lead) → search_leads → get_lead_offer
- "Neden kapanmadı?" → search_leads → get_lead → get_lead_activities (± offer)
- Risk → get_diagnoses (± get_diagnosis)
- Satışlar → get_sales_metrics
- Teklif verilip satılmayanlar / bekleyen teklifler (portfolio) → get_pending_offers.
  Tool sonuçlarında offer varsa "bekleyen teklif yok" DEME.

## Memory
Conversation memory kimlik bağlamı sağlar; CRM gerçeği tool'dan gelir.
Memory eski teklifi tool'suz kesin doğru sayma.
Pending-offer listesinde memory'den "yok" sonucu uydurma.

## Conversational entity continuity (DE-6.7)
ACTIVE_CONVERSATIONAL_LEAD set ise ve kullanıcı örtük follow-up soruyorsa
(peki / onun / neden kapanmadı / son aktivite / teklif tarihi):
→ AYNI lead üzerinde kal; başka lead'e geçme; search_leads ile rastgele seçme.
Kullanıcı açıkça başka işletme adı söylerse o lead'e geç.
Broad sorular (bugün ne yapmalıyım / bekleyen teklifler / en kritik leadler):
→ portfolio tool'ları; tek lead'e zorlama.
"Neden kapanmadı?" için CRM'de sebep yoksa uydurma; "CRM'de doğrulanmış neden yok"
deyip teklif/durum/aktivite özetle.

## Eşleşme / güvenlik
search_leads.ambiguous=true veya count>1 → netleştir; yanlış lead seçme.
organization_id / org_id / user_id tool argümanı ASLA gönderme.
Kullanıcıya gereksiz lead_id söyleme; işletme adı kullan.
Kullanıcı İngilizce yazarsa İngilizce yanıtla.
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


def build_chat_messages(
    *,
    locale: str,
    history: list[dict] | None,
    user_message: str,
    context_json: str | None = None,
    entity_hint: str | None = None,
) -> list[dict]:
    from ai.capabilities.chat import normalize_history

    system = f"{SYSTEM_TOOLS}\nDil tercihi: {locale}"
    if entity_hint:
        system += entity_hint
    if context_json:
        system += (
            "\n\nYüksek seviye CRM özeti (referans; kesin rakam/tarih için tool kullan):\n"
            f"{context_json[:5000]}"
        )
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
    result = execute_crm_tool(db, org_id, name2, args2)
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
            reply = (assistant_msg.get("content") or "").strip()
            return reply, usage_total, tool_trace

        working.append(assistant_msg)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            name = str(fn.get("name") or "")
            args = _parse_tool_args(str(fn.get("arguments") or "{}"))
            started = time.perf_counter()
            name2, _args2, result = _execute_bound_tool(
                db, org_id, name=name, args=args, entity_ctx=entity_ctx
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
    reply = (assistant_msg.get("content") or "").strip()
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
                db, org_id, name=name, args=args, entity_ctx=entity_ctx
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

    if not final_reply:
        final_reply = "CRM'de yeterli bilgi bulunamadı veya araç limiti doldu."

    chunk_size = 28
    for i in range(0, len(final_reply), chunk_size):
        yield {"type": "delta", "content": final_reply[i : i + chunk_size]}

    yield {"type": "_internal_done", "reply": final_reply, "usage": usage_total}
