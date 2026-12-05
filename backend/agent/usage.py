"""NVIDIA/Nemotron kullanım özeti: ai_runs tablosundaki provider="nvidia" kayıtlarından türetilir."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from agent.nvidia_client import PROVIDER, is_configured
from config import settings
from database import AiRun


def _iso_utc(value: datetime | None) -> str | None:
    if not value:
        return None
    return value.replace(tzinfo=None).isoformat(timespec="seconds") + "Z"


def _attempts(run: AiRun) -> int:
    try:
        steps = json.loads(run.steps_json or "[]")
        return len(steps) if isinstance(steps, list) else 0
    except json.JSONDecodeError:
        return 0


def nvidia_usage_summary(db: Session, org_id: int, *, recent_limit: int = 20) -> dict:
    base = (AiRun.user_id == org_id) & (AiRun.provider == PROVIDER)
    now = datetime.utcnow()

    totals = (
        db.query(
            func.count(AiRun.id),
            func.coalesce(func.sum(case((AiRun.status == "success", 1), else_=0)), 0),
            func.coalesce(func.sum(case((AiRun.status == "failed", 1), else_=0)), 0),
            func.coalesce(func.sum(case((AiRun.error_code == "nvidia_rate_limited", 1), else_=0)), 0),
            func.coalesce(func.sum(AiRun.tokens_total), 0),
            func.avg(case((AiRun.status == "success", AiRun.duration_ms), else_=None)),
            func.max(AiRun.created_at),
        )
        .filter(base)
        .one()
    )
    calls, success, failed, rate_limited, tokens, avg_ms, last_at = totals

    last_24h = db.query(func.count(AiRun.id)).filter(base, AiRun.created_at >= now - timedelta(hours=24)).scalar() or 0
    last_minute = db.query(func.count(AiRun.id)).filter(base, AiRun.created_at >= now - timedelta(seconds=60)).scalar() or 0

    by_model = [
        {
            "model": model or "-",
            "calls": int(n),
            "tokens": int(tok or 0),
            "avg_ms": int(avg) if avg is not None else None,
        }
        for model, n, tok, avg in db.query(
            AiRun.model,
            func.count(AiRun.id),
            func.coalesce(func.sum(AiRun.tokens_total), 0),
            func.avg(case((AiRun.status == "success", AiRun.duration_ms), else_=None)),
        )
        .filter(base)
        .group_by(AiRun.model)
        .order_by(func.count(AiRun.id).desc())
        .all()
    ]

    by_purpose = [
        {"purpose": purpose, "calls": int(n), "tokens": int(tok or 0)}
        for purpose, n, tok in db.query(
            AiRun.run_type, func.count(AiRun.id), func.coalesce(func.sum(AiRun.tokens_total), 0)
        )
        .filter(base)
        .group_by(AiRun.run_type)
        .order_by(func.count(AiRun.id).desc())
        .all()
    ]

    recent = [
        {
            "id": run.id,
            "purpose": run.run_type,
            "status": "done" if run.status == "success" else run.status,
            "model": run.model,
            "tokens": run.tokens_total,
            "duration_ms": run.duration_ms,
            "error_code": run.error_code,
            "attempts": _attempts(run),
            "created_at": _iso_utc(run.created_at),
        }
        for run in db.query(AiRun).filter(base).order_by(AiRun.created_at.desc()).limit(recent_limit).all()
    ]

    return {
        "config": {
            "configured": is_configured(),  # yalnızca var/yok; anahtar asla döndürülmez
            "model": settings.nvidia_model,
            "base_url": settings.nvidia_base_url,
            "max_retries": settings.nvidia_max_retries,
        },
        "totals": {
            "calls": int(calls or 0),
            "success": int(success or 0),
            "failed": int(failed or 0),
            "rate_limited": int(rate_limited or 0),
            "tokens": int(tokens or 0),
            "avg_ms": int(avg_ms) if avg_ms is not None else None,
            "last_call_at": _iso_utc(last_at),
            "last_24h": int(last_24h),
            "last_minute": int(last_minute),
        },
        "by_model": by_model,
        "by_purpose": by_purpose,
        "recent": recent,
    }
