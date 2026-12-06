from collections.abc import Iterator

import httpx
from openai import AzureOpenAI, OpenAI

from ai.llm_config import (
    active_provider,
    ai_is_configured,
    diagnosis_provider_and_model,
    provider_and_model,
    uses_openai_api,
)
from config import settings


class AiNotConfiguredError(RuntimeError):
    pass


class DiagnosisOpenAiRequiredError(AiNotConfiguredError):
    """DE-3 interpret requires direct OpenAI API; Azure is not used."""


def assert_llm_configured() -> None:
    if not settings.ai_enabled:
        raise AiNotConfiguredError("AI disabled")
    if not ai_is_configured():
        raise AiNotConfiguredError("No AI provider configured (OpenAI, Azure OpenAI or NVIDIA)")


def assert_diagnosis_openai_configured() -> None:
    if not settings.ai_enabled:
        raise AiNotConfiguredError("AI disabled")
    if not uses_openai_api():
        raise DiagnosisOpenAiRequiredError(
            "Teşhis yorumu için OpenAI gerekli (OPENAI_API_KEY). Azure bu özellikte kullanılmaz."
        )


# Nemotron gibi "düşünen" modeller, düşünme jetonlarını da max_tokens'tan harcar; metne yer kalsın diye pay eklenir.
_REASONING_HEADROOM_TOKENS = 1500


def _output_budget(provider: str) -> int:
    base = int(settings.ai_max_output_tokens)
    return base + _REASONING_HEADROOM_TOKENS if provider == "nvidia" else base


_NO_THINKING = {"chat_template_kwargs": {"enable_thinking": False}}


def _nvidia_extra(provider: str, *, thinking: bool | None = None) -> dict | None:
    """NVIDIA için düşünme ayarı (extra_body). Diğer sağlayıcılara hiçbir şey eklenmez."""
    if provider != "nvidia":
        return None
    on = settings.nvidia_enable_thinking if thinking is None else thinking
    return None if on else dict(_NO_THINKING)


def _cut_off_empty(response) -> bool:
    """Model düşünürken jeton sınırına takılıp hiç metin/araç çağrısı yazamadı mı?"""
    choice = response.choices[0] if response.choices else None
    if choice is None or getattr(choice, "finish_reason", None) != "length":
        return False
    msg = choice.message
    return not (msg.content or "").strip() and not getattr(msg, "tool_calls", None)


def _add_usage(a: dict, b: dict) -> dict:
    return {k: (a.get(k) or 0) + (b.get(k) or 0) for k in ("prompt_tokens", "completion_tokens", "total_tokens")}


def chat_completion(*, system: str, user: str) -> tuple[str, dict]:
    assert_llm_configured()
    _provider, model = provider_and_model("background")
    client = _openai_client("background")

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        max_tokens=_output_budget(_provider),
        temperature=0.7,
        extra_body=_nvidia_extra(_provider),
    )
    choice = response.choices[0].message.content or ""
    usage_obj = response.usage
    usage = {
        "finish_reason": getattr(response.choices[0], "finish_reason", None),
        "prompt_tokens": getattr(usage_obj, "prompt_tokens", None) if usage_obj else None,
        "completion_tokens": getattr(usage_obj, "completion_tokens", None) if usage_obj else None,
        "total_tokens": getattr(usage_obj, "total_tokens", None) if usage_obj else None,
    }
    return choice, usage


def chat_completion_messages(*, messages: list[dict]) -> tuple[str, dict]:
    assert_llm_configured()
    _provider, model = provider_and_model("background")
    client = _openai_client("background")

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=_output_budget(_provider),
        temperature=0.5,
        extra_body=_nvidia_extra(_provider),
    )
    choice = response.choices[0].message.content or ""
    usage_obj = response.usage
    usage = {
        "finish_reason": getattr(response.choices[0], "finish_reason", None),
        "prompt_tokens": getattr(usage_obj, "prompt_tokens", None) if usage_obj else None,
        "completion_tokens": getattr(usage_obj, "completion_tokens", None) if usage_obj else None,
        "total_tokens": getattr(usage_obj, "total_tokens", None) if usage_obj else None,
    }
    return choice, usage


def chat_completion_messages_with_tools(
    *,
    messages: list[dict],
    tools: list[dict],
    tool_choice: str | dict = "auto",
    temperature: float = 0.3,
) -> tuple[dict, dict]:
    """
    Non-streaming chat completion that may return tool_calls.
    Returns (assistant_message_dict, usage).
    assistant_message_dict keys: role, content, tool_calls (optional list of dicts).
    """
    assert_llm_configured()
    _provider, model = provider_and_model()
    client = _openai_client()
    def _call(thinking: bool | None):
        return client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice=tool_choice,
            max_tokens=_output_budget(_provider),
            temperature=temperature,
            extra_body=_nvidia_extra(_provider, thinking=thinking),
        )

    response = _call(None)
    usage = _usage_from_response(response)
    if _provider == "nvidia" and _cut_off_empty(response):
        # Uzun düşünüp boş döndü (ör. 3.5 Super günlük özette): bir kez düşünmeden yeniden sor.
        response = _call(False)
        usage = _add_usage(usage, _usage_from_response(response))
    msg = response.choices[0].message
    tool_calls_out: list[dict] = []
    raw_calls = getattr(msg, "tool_calls", None) or []
    for tc in raw_calls:
        fn = getattr(tc, "function", None)
        tool_calls_out.append(
            {
                "id": getattr(tc, "id", "") or "",
                "type": "function",
                "function": {
                    "name": getattr(fn, "name", "") if fn else "",
                    "arguments": getattr(fn, "arguments", "") if fn else "{}",
                },
            }
        )
    assistant_message: dict = {
        "role": "assistant",
        "content": msg.content,
    }
    if tool_calls_out:
        assistant_message["tool_calls"] = tool_calls_out
    return assistant_message, usage


def _openai_client(scope: str = "assistant"):
    """Seçili sağlayıcının OpenAI uyumlu istemcisi (OpenAI, Azure OpenAI veya NVIDIA/Nemotron)."""
    timeout = settings.ai_llm_timeout_sec
    http_client = httpx.Client(timeout=timeout)
    provider = active_provider(scope)
    if provider == "nvidia":
        return OpenAI(
            api_key=settings.nvidia_api_key.strip(),
            base_url=settings.nvidia_base_url.strip(),
            timeout=max(timeout, 60),  # Nemotron yanıtları daha uzun sürebilir
            http_client=http_client,
        )
    if provider == "openai":
        return OpenAI(api_key=settings.openai_api_key, timeout=timeout, http_client=http_client)
    return AzureOpenAI(
        api_key=settings.azure_openai_api_key,
        api_version="2024-08-01-preview",
        azure_endpoint=settings.azure_openai_endpoint.rstrip("/"),
        timeout=timeout,
        http_client=http_client,
    )


def _openai_direct_client() -> OpenAI:
    """DE-3 only: direct OpenAI API (never AzureOpenAI)."""
    timeout = settings.ai_llm_timeout_sec
    http_client = httpx.Client(timeout=timeout)
    return OpenAI(
        api_key=settings.openai_api_key,
        timeout=timeout,
        http_client=http_client,
    )


def stream_chat_completion_messages(
    *,
    messages: list[dict],
    usage_out: dict | None = None,
) -> Iterator[str]:
    assert_llm_configured()
    _provider, model = provider_and_model()
    client = _openai_client()
    create_kwargs: dict = {
        "model": model,
        "messages": messages,
        "max_tokens": _output_budget(_provider),
        "temperature": 0.5,
        "stream": True,
    }
    if active_provider() == "openai":
        create_kwargs["stream_options"] = {"include_usage": True}
    extra = _nvidia_extra(_provider)
    if extra:
        create_kwargs["extra_body"] = extra
    stream = client.chat.completions.create(**create_kwargs)
    for chunk in stream:
        usage_obj = getattr(chunk, "usage", None)
        if usage_obj and usage_out is not None:
            usage_out["prompt_tokens"] = getattr(usage_obj, "prompt_tokens", None)
            usage_out["completion_tokens"] = getattr(usage_obj, "completion_tokens", None)
            usage_out["total_tokens"] = getattr(usage_obj, "total_tokens", None)
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def strip_llm_json_content(text: str) -> str:
    """Remove optional markdown fences from model output before JSON parse."""
    s = (text or "").strip()
    if not s.startswith("```"):
        return s
    lines = s.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _usage_from_response(response) -> dict:
    usage_obj = response.usage
    return {
        "prompt_tokens": getattr(usage_obj, "prompt_tokens", None) if usage_obj else None,
        "completion_tokens": getattr(usage_obj, "completion_tokens", None) if usage_obj else None,
        "total_tokens": getattr(usage_obj, "total_tokens", None) if usage_obj else None,
    }


def chat_completion_structured(
    *,
    system: str,
    user: str,
    temperature: float | None = None,
    max_tokens: int | None = None,
    model: str | None = None,
) -> tuple[str, dict]:
    """
    Chat completion with JSON object response (DE-3 diagnosis interpret).
    Always uses direct OpenAI API; never AzureOpenAI.
    Does not alter existing chat_completion / chat_completion_messages behavior.
    """
    assert_diagnosis_openai_configured()
    _provider, resolved_model = diagnosis_provider_and_model()
    assert _provider == "openai"
    resolved_model = model or resolved_model
    temp = settings.ai_diagnosis_interpret_temperature if temperature is None else temperature
    max_out = settings.ai_diagnosis_interpret_max_output_tokens if max_tokens is None else max_tokens

    client = _openai_direct_client()
    create_kwargs: dict = {
        "model": resolved_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_out,
        "temperature": temp,
        "response_format": {"type": "json_object"},
    }
    response = client.chat.completions.create(**create_kwargs)
    choice_obj = response.choices[0]
    choice = choice_obj.message.content or ""
    usage = _usage_from_response(response)
    usage["finish_reason"] = getattr(choice_obj, "finish_reason", None)
    return strip_llm_json_content(choice), usage
