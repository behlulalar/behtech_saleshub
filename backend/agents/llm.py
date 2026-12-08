"""Ajanların model çağrıları: iş başına sıralı model listesi, ilki olmazsa sıradaki.

Asistanın sağlayıcı seçiminden bağımsızdır. CRM verisi içeren işler yalnızca gönderilen veriyi eğitime
kullanmayan sağlayıcılara gider (`CRM_SAFE_PROVIDERS`); listede başka sağlayıcı olsa bile atlanır.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import httpx
from openai import OpenAI

from config import settings

CRM_SAFE_PROVIDERS = ("groq",)
PROVIDER_LABELS = {"groq": "Groq", "nvidia": "NVIDIA"}
MODEL_LABELS = {
    "qwen/qwen3.8-27b": "Qwen3.8 27B",
    "openai/gpt-oss-120b": "gpt-oss-120b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b": "Nemotron 3.5 Super",
}
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class NoModelAvailable(Exception):
    """Bu iş için tanımlı ve anahtarı olan model yok."""


@dataclass(frozen=True)
class ModelChoice:
    provider: str
    model: str

    @property
    def label(self) -> str:
        return f"{PROVIDER_LABELS.get(self.provider, self.provider)} · {MODEL_LABELS.get(self.model, self.model)}"


def parse_models(raw: str) -> list[ModelChoice]:
    out = []
    for item in (raw or "").split(","):
        provider, _, model = item.strip().partition(":")
        if provider and model:
            out.append(ModelChoice(provider.strip().lower(), model.strip()))
    return out


def provider_configured(provider: str) -> bool:
    if provider == "groq":
        return bool(settings.groq_api_key.strip())
    if provider == "nvidia":
        return bool(settings.nvidia_api_key.strip())
    return False


def available(raw: str, *, crm_data: bool) -> list[ModelChoice]:
    return [
        c for c in parse_models(raw)
        if provider_configured(c.provider) and (not crm_data or c.provider in CRM_SAFE_PROVIDERS)
    ]


def _client(provider: str) -> OpenAI:
    if provider == "groq":
        return OpenAI(api_key=settings.groq_api_key.strip(), base_url=settings.groq_base_url.strip(),
                      timeout=settings.groq_timeout_sec, max_retries=1,
                      http_client=httpx.Client(timeout=settings.groq_timeout_sec))
    if provider == "nvidia":
        return OpenAI(api_key=settings.nvidia_api_key.strip(), base_url=settings.nvidia_base_url.strip(),
                      timeout=settings.nvidia_timeout_sec, max_retries=1,
                      http_client=httpx.Client(timeout=settings.nvidia_timeout_sec))
    raise NoModelAvailable(provider)


def _extra(choice: ModelChoice) -> Optional[dict]:
    if choice.provider == "groq" and choice.model.startswith("openai/gpt-oss"):
        return {"reasoning_effort": "low"}
    if choice.provider == "nvidia":
        return {"chat_template_kwargs": {"enable_thinking": False}}
    return None


def call(choice: ModelChoice, *, system: str, user: str, max_tokens: int) -> tuple[str, int]:
    """Tek modele tek çağrı: (metin, toplam jeton)."""
    response = _client(choice.provider).chat.completions.create(
        model=choice.model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_tokens=max_tokens,
        temperature=0.4,
        extra_body=_extra(choice),
    )
    text = (response.choices[0].message.content or "") if response.choices else ""
    usage = getattr(response, "usage", None)
    return _THINK.sub("", text).strip(), int(getattr(usage, "total_tokens", 0) or 0)


def complete(raw_models: str, *, system: str, user: str, crm_data: bool,
             max_tokens: int = 1200) -> tuple[str, int, ModelChoice, list[str]]:
    """Listedeki modelleri sırayla dener. (metin, jeton, kullanılan model, atlanan modellerin notları).

    Hiçbiri kullanılamazsa NoModelAvailable; hepsi hata verirse son hata yükselir.
    """
    choices = available(raw_models, crm_data=crm_data)
    if not choices:
        raise NoModelAvailable("tanımlı model yok")
    notes: list[str] = []
    spent = 0
    last: Optional[Exception] = None
    for choice in choices:
        try:
            text, tokens = call(choice, system=system, user=user, max_tokens=max_tokens)
        except Exception as exc:  # noqa: BLE001 — sıradaki modele geç
            notes.append(f"{choice.label} hata verdi ({type(exc).__name__})")
            last = exc
            continue
        spent += tokens
        if text:
            return text, spent, choice, notes
        notes.append(f"{choice.label} boş cevap verdi")
    raise last or NoModelAvailable("hiçbir model cevap vermedi")
