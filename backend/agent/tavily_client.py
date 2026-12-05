"""Tavily web arama istemcisi.

- Her arama `ai_runs`'a provider="tavily" ile yazılır; böylece kredi harcaması ve hatalar denetlenebilir.
- Anahtar hiçbir log, hata mesajı veya kayıtta görünmez.
- 429/5xx/zaman aşımında kısa yeniden deneme; kota/plan hatası (432/433) yeniden denenmez.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.orm import Session

from ai.store import append_run_step, create_run, finish_run_failed, finish_run_success
from config import settings

PROVIDER = "tavily"
MODEL_LABEL = "search-basic"
MIN_INTERVAL_SEC = 0.5
MAX_RETRY_AFTER_SEC = 15.0

_lock = threading.Lock()
_last_call_at = 0.0


class TavilyNotConfiguredError(RuntimeError):
    """TAVILY_API_KEY tanımlı değil."""


class TavilyError(RuntimeError):
    def __init__(self, code: str, message: str, *, status_code: int | None = None, run_id: int | None = None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.run_id = run_id


@dataclass
class SearchHit:
    title: str
    url: str
    content: str
    score: float | None


@dataclass
class SearchResponse:
    hits: list[SearchHit]
    credits: int
    duration_ms: int
    run_id: int


def is_configured() -> bool:
    return bool((settings.tavily_api_key or "").strip())


def classify_status(status: int) -> tuple[str, str, bool]:
    """(hata_kodu, güvenli_mesaj, yeniden_denenebilir)."""
    if status in (401, 403):
        return "tavily_auth_failed", f"Tavily anahtarı reddedildi ({status})", False
    if status == 429:
        return "tavily_rate_limited", "Tavily istek limiti doldu (429)", True
    if status in (432, 433):
        return "tavily_quota_exceeded", f"Tavily kredi/plan limiti doldu ({status})", False
    if status == 400 or status == 422:
        return "tavily_bad_request", f"Tavily isteği geçersiz buldu ({status})", False
    if status >= 500:
        return "tavily_server_error", f"Tavily sunucu hatası ({status})", True
    return "tavily_error", f"Tavily hatası ({status})", False


def _throttle() -> None:
    global _last_call_at
    with _lock:
        wait = MIN_INTERVAL_SEC - (time.monotonic() - _last_call_at)
        if wait > 0:
            time.sleep(wait)
        _last_call_at = time.monotonic()


def _retry_delay(response: httpx.Response | None, attempt: int) -> float:
    raw = response.headers.get("retry-after") if response is not None else None
    try:
        if raw is not None:
            return min(max(float(raw), 0.0), MAX_RETRY_AFTER_SEC)
    except (TypeError, ValueError):
        pass
    return float(2**attempt)


def _parse_hits(payload: dict[str, Any]) -> list[SearchHit]:
    hits: list[SearchHit] = []
    for item in payload.get("results") or []:
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        score = item.get("score")
        hits.append(
            SearchHit(
                title=str(item.get("title") or "").strip(),
                url=url,
                content=str(item.get("content") or "").strip(),
                score=float(score) if isinstance(score, (int, float)) else None,
            )
        )
    return hits


def search(
    db: Session,
    *,
    org_id: int,
    requested_by: int | None,
    query: str,
    max_results: int = 5,
    purpose: str = "tavily_search",
    client: httpx.Client | None = None,
) -> SearchResponse:
    if not is_configured():
        raise TavilyNotConfiguredError("TAVILY_API_KEY tanımlı değil")

    query = query.strip()
    run = create_run(
        db,
        org_id=org_id,
        requested_by=requested_by,
        run_type=purpose,
        input_data={"query": query[:200], "max_results": max_results, "depth": "basic"},
        provider=PROVIDER,
        model=MODEL_LABEL,
    )
    db.commit()

    own_client = client is None
    http = client or httpx.Client(timeout=settings.tavily_timeout_sec)
    url = settings.tavily_base_url.rstrip("/") + "/search"
    headers = {"Authorization": f"Bearer {settings.tavily_api_key.strip()}", "Content-Type": "application/json"}
    payload = {
        "query": query,
        "search_depth": "basic",
        "max_results": max_results,
        "include_answer": False,
        "include_raw_content": False,
        "include_images": False,
    }

    started = time.perf_counter()
    max_attempts = 3
    last_code, last_status, last_message = "tavily_error", None, "Bilinmeyen hata"
    try:
        for attempt in range(1, max_attempts + 1):
            _throttle()
            attempt_started = time.perf_counter()
            response: httpx.Response | None = None
            try:
                response = http.post(url, json=payload, headers=headers)
            except httpx.TimeoutException:
                last_code, last_status, last_message, retryable = "tavily_timeout", None, "Tavily zaman aşımına uğradı", True
            except httpx.HTTPError:
                last_code, last_status, last_message, retryable = "tavily_connection", None, "Tavily'ye bağlanılamadı", True
            else:
                if response.status_code == 200:
                    data = response.json()
                    hits = _parse_hits(data if isinstance(data, dict) else {})
                    usage = data.get("usage") if isinstance(data, dict) else None
                    credits = int(usage.get("credits", 1)) if isinstance(usage, dict) else 1
                    duration_ms = int((time.perf_counter() - started) * 1000)
                    append_run_step(db, run, {"attempt": attempt, "ok": True, "latency_ms": int((time.perf_counter() - attempt_started) * 1000)})
                    finish_run_success(
                        db,
                        run,
                        output_data={"results": len(hits), "credits": credits},
                        duration_ms=duration_ms,
                    )
                    db.commit()
                    return SearchResponse(hits=hits, credits=credits, duration_ms=duration_ms, run_id=run.id)
                last_code, last_message, retryable = classify_status(response.status_code)
                last_status = response.status_code

            append_run_step(
                db,
                run,
                {
                    "attempt": attempt,
                    "ok": False,
                    "code": last_code,
                    "http_status": last_status,
                    "latency_ms": int((time.perf_counter() - attempt_started) * 1000),
                },
            )
            db.commit()
            if retryable and attempt < max_attempts:
                time.sleep(_retry_delay(response, attempt))
                continue
            break
    finally:
        if own_client:
            http.close()

    finish_run_failed(
        db,
        run,
        error_code=last_code,
        duration_ms=int((time.perf_counter() - started) * 1000),
        output_data={"http_status": last_status, "message": last_message},
    )
    db.commit()
    raise TavilyError(last_code, last_message, status_code=last_status, run_id=run.id)
