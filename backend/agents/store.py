"""Ajan ayarları, çalışma kayıtları ve gelen kutusu bulguları için ortak işlemler.

Kurallar (ajan tasarımı §3, §6):
- Ajan CRM'e doğrudan yazmaz; yalnızca bulgu üretir. Etki sahibin onayıyla olur.
- Kaynağı ve alıntısı olmayan bulgu kaydedilmez (en az bir kanıt zorunlu).
- Alıntı, kaynağın metninde kodla aranır; bulunursa kanıt "doğrulandı" sayılır.
  Bütün kanıtlar doğrulanmışsa bulgu "verified", değilse "partial".
- Aynı bulgu (ajan + dedupe_key) hangi durumda olursa olsun ikinci kez üretilmez;
  reddedilen bir işletme bir daha önerilmez.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agents.constants import (
    AGENTS,
    FINDING_TTL_DAYS,
    FINDING_TYPES,
    MODES,
    SOURCE_KINDS,
)
from database import AgentFinding, AgentRun, AgentSetting, FindingEvidence

MAX_QUOTE_CHARS = 600
MIN_QUOTE_CHARS = 3


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def load_json(raw: str | None, default: Any) -> Any:
    try:
        return json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default


# --- Ayarlar -------------------------------------------------------------------------------------


def get_settings(db: Session, org_id: int, agent_key: str) -> AgentSetting:
    """Ajanın ayarı; yoksa varsayılanlarla ve **kapalı** modda oluşturur."""
    if agent_key not in AGENTS:
        raise ValueError(f"Bilinmeyen ajan: {agent_key}")
    row = (
        db.query(AgentSetting)
        .filter(AgentSetting.organization_id == org_id, AgentSetting.agent_key == agent_key)
        .first()
    )
    if row:
        return row
    spec = AGENTS[agent_key]
    row = AgentSetting(
        organization_id=org_id,
        agent_key=agent_key,
        mode="off",
        schedule=spec["schedule"],
        config_json=_dump(spec["config"]),
        daily_budget_json=_dump(spec["daily_budget"]),
    )
    db.add(row)
    db.flush()
    return row


def set_mode(db: Session, org_id: int, agent_key: str, mode: str) -> AgentSetting:
    if mode not in MODES:
        raise ValueError(f"Geçersiz mod: {mode}")
    row = get_settings(db, org_id, agent_key)
    row.mode = mode
    return row


# --- Kanıt doğrulama ------------------------------------------------------------------------------


def normalize_text(text: str) -> str:
    """Karşılaştırma için: Unicode NFKC, Türkçe büyük İ/I, küçük harf, boşluklar teke, tırnaklar düz."""
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("İ", "i").replace("I", "ı")
    text = text.lower()
    text = re.sub(r"[‘’‚′]", "'", text)
    text = re.sub(r"[“”„″]", '"', text)
    text = re.sub(r"[–—]", "-", text)
    return re.sub(r"\s+", " ", text).strip()


def quote_in_source(quote: str, source_text: str) -> bool:
    """Alıntı kaynakta birebir (büyük/küçük harf ve boşluk farkı gözetmeden) geçiyor mu?"""
    q = normalize_text(quote)
    if len(q) < MIN_QUOTE_CHARS:
        return False
    return q in normalize_text(source_text)


@dataclass
class EvidenceIn:
    source_kind: str
    quote: str
    source_url: str = ""
    field: str = "claim"
    # Alıntının aranacağı kaynak metni (sayfa metni, arama sonucu, Places yanıtı). Verilmezse doğrulanamaz.
    source_text: Optional[str] = None
    # CRM'den gelen veri gibi kaynağın kendisi olduğu durumlarda çağıran doğrudan işaretler.
    trusted: bool = False


def _evidence_row(ev: EvidenceIn) -> FindingEvidence:
    if ev.source_kind not in SOURCE_KINDS:
        raise ValueError(f"Geçersiz kaynak türü: {ev.source_kind}")
    quote = (ev.quote or "").strip()
    if not quote:
        raise ValueError("Kanıtın alıntısı boş olamaz")
    if ev.source_kind != "crm" and not (ev.source_url or "").strip():
        raise ValueError("Dış kaynaklı kanıtın adresi olmalı")
    verified = ev.trusted if ev.source_kind == "crm" else (
        ev.source_text is not None and quote_in_source(quote, ev.source_text)
    )
    return FindingEvidence(
        field=(ev.field or "claim")[:40],
        source_kind=ev.source_kind,
        source_url=(ev.source_url or "")[:1000],
        quote=quote[:MAX_QUOTE_CHARS],
        verified_by_code=bool(verified),
    )


# --- Bulgular -------------------------------------------------------------------------------------


def finding_exists(db: Session, org_id: int, agent_key: str, dedupe_key: str) -> bool:
    return (
        db.query(AgentFinding.id)
        .filter(
            AgentFinding.organization_id == org_id,
            AgentFinding.agent_key == agent_key,
            AgentFinding.dedupe_key == dedupe_key,
        )
        .first()
        is not None
    )


def record_finding(
    db: Session,
    *,
    org_id: int,
    agent_key: str,
    finding_type: str,
    title: str,
    dedupe_key: str,
    evidence: list[EvidenceIn],
    summary: str = "",
    payload: Optional[dict] = None,
    run: Optional[AgentRun] = None,
    lead_id: Optional[int] = None,
    now: Optional[datetime] = None,
) -> AgentFinding | None:
    """Bulguyu kanıtlarıyla kaydeder. Daha önce üretilmişse None döner (çalışma sayacı artar).

    Kanıt yoksa ya da geçersizse ValueError: kaynaksız bulgu gelen kutusuna giremez.
    """
    if agent_key not in AGENTS:
        raise ValueError(f"Bilinmeyen ajan: {agent_key}")
    if finding_type not in FINDING_TYPES:
        raise ValueError(f"Geçersiz bulgu türü: {finding_type}")
    title = (title or "").strip()
    dedupe_key = (dedupe_key or "").strip()
    if not title or not dedupe_key:
        raise ValueError("Bulgunun başlığı ve tekrar anahtarı olmalı")
    if not evidence:
        raise ValueError("Kaynağı olmayan bulgu kaydedilmez")
    rows = [_evidence_row(ev) for ev in evidence]

    if finding_exists(db, org_id, agent_key, dedupe_key):
        if run is not None:
            run.findings_skipped_duplicate = (run.findings_skipped_duplicate or 0) + 1
        return None

    now = now or datetime.utcnow()
    finding = AgentFinding(
        organization_id=org_id,
        agent_key=agent_key,
        run_id=run.id if run is not None else None,
        type=finding_type,
        status="new",
        title=title[:255],
        summary=(summary or "").strip(),
        payload_json=_dump(payload or {}),
        dedupe_key=dedupe_key[:255],
        confidence="verified" if all(r.verified_by_code for r in rows) else "partial",
        lead_id=lead_id,
        expires_at=now + timedelta(days=FINDING_TTL_DAYS),
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(finding)
            db.flush()
    except IntegrityError:  # aynı anda iki kayıt: tekrar sayılır
        if run is not None:
            run.findings_skipped_duplicate = (run.findings_skipped_duplicate or 0) + 1
        return None
    for row in rows:
        row.finding_id = finding.id
        db.add(row)
    if run is not None:
        run.findings_created = (run.findings_created or 0) + 1
    return finding


def expire_stale_findings(db: Session, org_id: int, now: Optional[datetime] = None) -> int:
    """Süresi geçen bekleyen bulguları "expired" yapar. Tekrar anahtarı korunur (yeniden önerilmez)."""
    now = now or datetime.utcnow()
    return (
        db.query(AgentFinding)
        .filter(
            AgentFinding.organization_id == org_id,
            AgentFinding.status == "new",
            AgentFinding.expires_at.isnot(None),
            AgentFinding.expires_at < now,
        )
        .update({AgentFinding.status: "expired"}, synchronize_session=False)
    )
