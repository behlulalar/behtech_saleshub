"""NVIDIA hosted NIM (OpenAI uyumlu) istemcisi.

- Her mantıksal çağrı `ai_runs` tablosuna `provider="nvidia"` ve **API'nin cevapta döndürdüğü gerçek
  model adıyla** yazılır; böylece "Nemotron kullanıyor muyuz" sorusunun kanıtı bizim etiketimiz değil,
  NVIDIA'nın kendi cevabıdır.
- İstek içeriği (müşteri verisi olabilir) kaydedilmez; yalnızca sayılar (mesaj sayısı, karakter, token).
- 429/5xx/zaman aşımı için kendi yeniden denememiz var (her deneme `steps_json`'a yazılır).
- API anahtarı hiçbir log, hata mesajı veya kayıtta görünmez.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
    UnprocessableEntityError,
)
from sqlalchemy.orm import Session

from ai.store import append_run_step, create_run, finish_run_failed, finish_run_success
from config import settings

PROVIDER = "nvidia"

# Ücretsiz katmanın dakikada ~40 istek olduğu forum kaynaklı bir tahmindir (resmî değil). Kendi süreç içi
# patlamalarımızın limite çarpmaması için çağrılar arasında en az bu kadar bekleriz.
MIN_INTERVAL_SEC = 1.5
MAX_RETRY_AFTER_SEC = 20.0

_throttle_lock = threading.Lock()
_last_call_at = 0.0


class NvidiaNotConfiguredError(RuntimeError):
    """NVIDIA_API_KEY tanımlı değil."""


class NvidiaCallError(RuntimeError):
    def __init__(self, code: str, message: str, *, status_code: int | None = None, run_id: int | None = None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.run_id = run_id


@dataclass
class NvidiaResult:
    text: str
    model_returned: str
    tokens_prompt: int | None
    tokens_completion: int | None
    tokens_total: int | None
    duration_ms: int
    run_id: int
    attempts: int
    finish_reason: str | None = None


def is_configured() -> bool:
    return bool((settings.nvidia_api_key or "").strip())


def classify_error(exc: BaseException) -> tuple[str, int | None, str, bool]:
    """(hata_kodu, http_durumu, güvenli_mesaj, yeniden_denenebilir). Mesaj asla anahtar/ham yanıt içermez."""
    if isinstance(exc, RateLimitError):
        return "nvidia_rate_limited", 429, "NVIDIA istek limiti doldu (429)", True
    if isinstance(exc, AuthenticationError):
        return "nvidia_auth_failed", 401, "NVIDIA anahtarı reddedildi (401): anahtar geçersiz veya yetkisiz", False
    if isinstance(exc, PermissionDeniedError):
        # Gerçek denemede geçersiz bir anahtara NVIDIA 401 değil 403 döndü; ikisi de olabilir
        return (
            "nvidia_forbidden",
            403,
            "NVIDIA erişimi reddetti (403): anahtar geçersiz olabilir veya hesabın bu modele izni yok",
            False,
        )
    if isinstance(exc, NotFoundError):
        return "nvidia_not_found", 404, "Model veya uç nokta bulunamadı (404)", False
    if isinstance(exc, (BadRequestError, UnprocessableEntityError)):
        status = getattr(exc, "status_code", 400)
        return "nvidia_bad_request", status, f"NVIDIA isteği geçersiz buldu ({status})", False
    if isinstance(exc, APITimeoutError):
        return "nvidia_timeout", None, "NVIDIA yanıt zaman aşımına uğradı", True
    if isinstance(exc, APIConnectionError):
        return "nvidia_connection", None, "NVIDIA'ya bağlanılamadı", True
    if isinstance(exc, APIStatusError):
        status = exc.status_code
        if status >= 500:
            return "nvidia_server_error", status, f"NVIDIA sunucu hatası ({status})", True
        return "nvidia_error", status, f"NVIDIA hatası ({status})", False
    return "nvidia_error", None, "Beklenmeyen NVIDIA istemci hatası", False


def _retry_delay(exc: BaseException, attempt: int) -> float:
    """Retry-After başlığı varsa ona uy, yoksa üstel bekleme (1s, 2s, ...)."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        raw = headers.get("retry-after")
        try:
            if raw is not None:
                return min(max(float(raw), 0.0), MAX_RETRY_AFTER_SEC)
        except (TypeError, ValueError):
            pass
    return float(2**attempt)


def _throttle() -> None:
    global _last_call_at
    with _throttle_lock:
        wait = MIN_INTERVAL_SEC - (time.monotonic() - _last_call_at)
        if wait > 0:
            time.sleep(wait)
        _last_call_at = time.monotonic()


def _make_client() -> OpenAI:
    return OpenAI(
        api_key=settings.nvidia_api_key.strip(),
        base_url=settings.nvidia_base_url.strip(),
        timeout=settings.nvidia_timeout_sec,
        max_retries=0,  # yeniden denemeleri biz yapıp kaydediyoruz
    )


# Nemotron "düşünen" bir model: düşünme jetonları da max_tokens'tan harcanır. Pay verilmezse cevap
# metni hiç yazılamadan kesilir (finish_reason=length, boş metin) — eşleştiricinin 200 jetonluk çağrıları böyle boş dönüyordu.
REASONING_HEADROOM_TOKENS = 1500


def chat(
    db: Session,
    *,
    org_id: int,
    requested_by: int | None,
    purpose: str,
    messages: list[dict[str, str]],
    max_tokens: int = 512,
    temperature: float = 0.2,
    prompt_version: str = "",
    record_output_preview: bool = False,
    client: Any | None = None,
) -> NvidiaResult:
    """Tek bir Nemotron sohbet çağrısı. Başarı da hata da `ai_runs`'a yazılır."""
    if not is_configured():
        raise NvidiaNotConfiguredError("NVIDIA_API_KEY tanımlı değil")

    requested_model = settings.nvidia_model.strip()
    run = create_run(
        db,
        org_id=org_id,
        requested_by=requested_by,
        run_type=purpose,
        input_data={
            "messages": len(messages),
            "chars": sum(len(m.get("content", "")) for m in messages),
            "max_tokens": max_tokens,
            "temperature": temperature,
            "model_requested": requested_model,
        },
        provider=PROVIDER,
        model=requested_model,
        prompt_version=prompt_version,
    )
    db.commit()

    sdk = client or _make_client()
    thinking = settings.nvidia_agent_enable_thinking  # ajan: kısa sınıflandırma işleri, düşünmeden daha iyi
    max_attempts = 1 + max(0, int(settings.nvidia_max_retries))
    started = time.perf_counter()
    last_code, last_status, last_message = "nvidia_error", None, "Bilinmeyen hata"

    for attempt in range(1, max_attempts + 1):
        _throttle()
        attempt_started = time.perf_counter()
        try:
            response = sdk.chat.completions.create(
                model=requested_model,
                messages=messages,
                max_tokens=max_tokens + (REASONING_HEADROOM_TOKENS if thinking else 0),
                temperature=temperature,
                extra_body=None if thinking else {"chat_template_kwargs": {"enable_thinking": False}},
            )
        except Exception as exc:  # noqa: BLE001 — sınıflandırıp kaydediyoruz
            code, status, message, retryable = classify_error(exc)
            last_code, last_status, last_message = code, status, message
            append_run_step(
                db,
                run,
                {
                    "attempt": attempt,
                    "ok": False,
                    "code": code,
                    "http_status": status,
                    "latency_ms": int((time.perf_counter() - attempt_started) * 1000),
                },
            )
            db.commit()
            if retryable and attempt < max_attempts:
                time.sleep(_retry_delay(exc, attempt))
                continue
            break

        choice = response.choices[0] if response.choices else None
        text = (choice.message.content or "") if choice and choice.message else ""
        usage = getattr(response, "usage", None)
        returned_model = (getattr(response, "model", None) or requested_model).strip()
        duration_ms = int((time.perf_counter() - started) * 1000)
        append_run_step(
            db,
            run,
            {
                "attempt": attempt,
                "ok": True,
                "latency_ms": int((time.perf_counter() - attempt_started) * 1000),
            },
        )
        run.model = returned_model  # kanıt: sağlayıcının cevapta döndürdüğü model adı
        finish_run_success(
            db,
            run,
            output_data={
                "model_returned": returned_model,
                "finish_reason": getattr(choice, "finish_reason", None),
                "chars": len(text),
                "preview": text[:200] if record_output_preview else None,
            },
            tokens_prompt=getattr(usage, "prompt_tokens", None),
            tokens_completion=getattr(usage, "completion_tokens", None),
            tokens_total=getattr(usage, "total_tokens", None),
            duration_ms=duration_ms,
        )
        db.commit()
        return NvidiaResult(
            text=text,
            model_returned=returned_model,
            tokens_prompt=getattr(usage, "prompt_tokens", None),
            tokens_completion=getattr(usage, "completion_tokens", None),
            tokens_total=getattr(usage, "total_tokens", None),
            duration_ms=duration_ms,
            run_id=run.id,
            attempts=attempt,
            finish_reason=getattr(choice, "finish_reason", None),
        )

    duration_ms = int((time.perf_counter() - started) * 1000)
    finish_run_failed(
        db,
        run,
        error_code=last_code,
        duration_ms=duration_ms,
        output_data={"http_status": last_status, "message": last_message},
    )
    db.commit()
    raise NvidiaCallError(last_code, last_message, status_code=last_status, run_id=run.id)
