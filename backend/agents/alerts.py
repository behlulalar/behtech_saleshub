"""Ajan bildirimleri: açık ajanların son çalışması sahibe ne söylemeli?

Panodaki "Ajan bildirimleri" kutusu buradan beslenir. Her açık ajan için en fazla bir bildirim:
- Planlanan saatte hiç çalışmadıysa (sunucu zamanlayıcısı durmuş olabilir) → hata
- Son çalışma hata verdiyse ya da hak/kilit yüzünden atlandıysa → hata / uyarı
- Çalıştı ama yeni öneri çıkarmadıysa → bilgi, günlükteki gerekçeleriyle
Son çalışma öneri çıkardıysa bildirim yoktur.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from agents.constants import AGENTS
from agents.schedule import parse_cron
from agents.store import get_settings, load_json
from app_timezone import APP_TZ
from database import AgentRun

# Takvim tetiklendikten sonra bu süre içinde çalışma yoksa "çalışmadı" sayılır (cron 15 dakikada bir döner).
MISSED_AFTER = timedelta(minutes=40)
LOOKBACK = timedelta(days=8)
MAX_REASONS = 6

ERROR_TEXT = {
    "stale": "Çalışma yarıda kaldı (süreç kapandı)",
}


def last_fire(expr: str, now_local: datetime, lookback: timedelta = LOOKBACK) -> Optional[datetime]:
    """`now_local`'dan geriye takvimin son tetiklendiği dakika (yerel saat, saat dilimsiz)."""
    minute, hour, dom, month, dow = parse_cron(expr)
    t = now_local.replace(second=0, microsecond=0)
    end = t - lookback
    while t >= end:
        if t.hour in hour and t.day in dom and t.month in month and (t.weekday() + 1) % 7 in dow:
            if t.minute in minute:
                return t
            t -= timedelta(minutes=1)
        else:
            # Bu saat hiç uymuyorsa saatin başına atla
            t = t.replace(minute=0) - timedelta(minutes=1)
    return None


def _to_utc(local: datetime) -> datetime:
    return local.replace(tzinfo=APP_TZ).astimezone(timezone.utc).replace(tzinfo=None)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def _log_lines(run: AgentRun) -> list[str]:
    return [str(x.get("msg")) for x in load_json(run.log_json, []) if isinstance(x, dict) and x.get("msg")]


def _run_alert(run: AgentRun) -> Optional[dict]:
    lines = _log_lines(run)
    if run.status == "failed":
        code = run.error_code or ""
        if code.startswith("service_abort:"):
            title = f"{code.split(':', 1)[1]} servisi hata verdi; ajan durdu"
        else:
            title = ERROR_TEXT.get(code, "Çalışma hata verdi")
        return {"level": "error", "title": title, "reasons": lines[-MAX_REASONS:]}
    if run.status == "skipped_budget":
        return {"level": "warning", "title": "Hak yetmediği için çalışmadı", "reasons": lines[-MAX_REASONS:]}
    if run.status == "skipped_locked":
        return {"level": "warning", "title": "Başka bir ajan çalışıyordu; bir sonraki takvimde yeniden denenecek",
                "reasons": []}
    if run.status in ("success", "partial") and not (run.findings_created or 0):
        return {"level": "info", "title": "Çalıştı ama yeni öneri çıkmadı", "reasons": lines[-MAX_REASONS:]}
    return None


def agent_alerts(db: Session, org_id: int, now_utc: Optional[datetime] = None) -> list[dict]:
    now_utc = now_utc or datetime.utcnow()
    now_local = now_utc.replace(tzinfo=timezone.utc).astimezone(APP_TZ).replace(tzinfo=None)
    out: list[dict] = []
    for key, meta in AGENTS.items():
        row = get_settings(db, org_id, key)
        if row.mode == "off":
            continue
        last = (
            db.query(AgentRun)
            .filter(AgentRun.organization_id == org_id, AgentRun.agent_key == key, AgentRun.status != "running",
                    AgentRun.started_at >= now_utc - LOOKBACK)
            .order_by(AgentRun.started_at.desc(), AgentRun.id.desc())
            .first()
        )
        fired = None
        if row.schedule:
            try:
                fired = last_fire(row.schedule, now_local)
            except ValueError:
                fired = None
        base = {"agent_key": key, "label": meta["label"]}
        if fired is not None:
            fired_utc = _to_utc(fired)
            if now_utc - fired_utc >= MISSED_AFTER and (last is None or last.started_at < fired_utc):
                out.append({**base, "level": "error", "at": _iso(fired_utc),
                            "title": f"Planlanan saatte ({fired.strftime('%d.%m %H:%M')}) çalışmadı",
                            "reasons": ["Sunucudaki zamanlayıcı çalışmıyor olabilir"]})
                continue
        if last is None:
            continue
        alert = _run_alert(last)
        if alert:
            out.append({**base, **alert, "at": _iso(last.started_at), "run_id": last.id})
    db.commit()
    order = {"error": 0, "warning": 1, "info": 2}
    out.sort(key=lambda a: order[a["level"]])
    return out
