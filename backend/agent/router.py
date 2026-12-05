"""NVIDIA/Nemotron uç noktaları: bağlantı testi ve kullanım özeti (yalnızca şirket sahibi)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.nvidia_client import (
    NvidiaCallError,
    NvidiaNotConfiguredError,
    chat,
    is_configured,
)
from agent.usage import nvidia_usage_summary
from config import settings
from database import User, get_db
from roles import require_owner

router = APIRouter()

TEST_PURPOSE = "nvidia_test"
TEST_PROMPT = "Reply with exactly one word: pong"


class NvidiaTestResponse(BaseModel):
    ok: bool
    configured: bool
    model_requested: str
    model_returned: str | None = None
    latency_ms: int | None = None
    tokens_total: int | None = None
    reply: str | None = None
    attempts: int | None = None
    run_id: int | None = None
    error_code: str | None = None
    http_status: int | None = None
    message: str | None = None


@router.get("/nvidia/usage")
def get_nvidia_usage(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    return nvidia_usage_summary(db, user.id)


@router.post("/nvidia/test", response_model=NvidiaTestResponse)
def post_nvidia_test(db: Session = Depends(get_db), user: User = Depends(require_owner)):
    """Tek küçük çağrı atar; cevapta NVIDIA'nın döndürdüğü model adını ve süreyi gösterir.

    Hata durumunda da HTTP 200 döner (ok=false + hata kodu), böylece arayüz nedeni gösterebilir.
    """
    requested = settings.nvidia_model
    if not is_configured():
        return NvidiaTestResponse(
            ok=False,
            configured=False,
            model_requested=requested,
            error_code="nvidia_not_configured",
            message="NVIDIA_API_KEY tanımlı değil (backend/.env dosyasına ekleyin ve backend'i yeniden başlatın)",
        )
    try:
        result = chat(
            db,
            org_id=user.id,
            requested_by=user.id,
            purpose=TEST_PURPOSE,
            messages=[{"role": "user", "content": TEST_PROMPT}],
            max_tokens=64,
            temperature=0.0,
            prompt_version="nvidia_test_v1",
            record_output_preview=True,
        )
    except NvidiaNotConfiguredError:
        return NvidiaTestResponse(
            ok=False, configured=False, model_requested=requested, error_code="nvidia_not_configured",
            message="NVIDIA_API_KEY tanımlı değil",
        )
    except NvidiaCallError as exc:
        return NvidiaTestResponse(
            ok=False,
            configured=True,
            model_requested=requested,
            error_code=exc.code,
            http_status=exc.status_code,
            run_id=exc.run_id,
            message=str(exc),
        )
    return NvidiaTestResponse(
        ok=True,
        configured=True,
        model_requested=requested,
        model_returned=result.model_returned,
        latency_ms=result.duration_ms,
        tokens_total=result.tokens_total,
        reply=result.text.strip()[:200],
        attempts=result.attempts,
        run_id=result.run_id,
    )
