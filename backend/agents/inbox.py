"""Gelen kutusu kararları ve onayın CRM'e etkisi (ajan tasarımı §5).

Onay etkileri (bulgu türüne göre):
- lead_candidate     → yeni lead (kaynak: ajan). Zenginleştirme kendiliğinden başlamaz: Tavily harcaması
                       sahibin kararıyla (mevcut "Zenginleştir" düğmesi).
- followup_task      → sahibe atanmış görev (kaynak: agent), lead'e bağlı; taslağı varsa geçmişe "gönderilmedi" notu.
- message_draft      → lead'in aktivite geçmişine "gönderilmedi" notuyla taslak; hiçbir şey gönderilmez.
                       Lead'e bağlı olmayan pazarlama taslağı → sahibe "paylaş" görevi (metin açıklamada).
- market_note        → yalnızca "onaylı" olarak arşivde kalır.
- segment_suggestion → müşteri avcısının hedef listesine eklenir.
- close_lead         → lead "Olumsuz" olur (sebep: demodan sonra dönmedi); durumu bu arada değiştiyse uygulanmaz.

Ret: neden + not kaydedilir; tekrar anahtarı kaldığı için aynı bulgu bir daha önerilmez.
"Hepsini onayla" yoktur; toplu işlem yalnızca reddetmedir.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from activities import activities_for_new_lead, log_activity, record_activities
from agents.constants import AGENTS
from agents.store import _dump, get_settings, load_json
from app_timezone import local_today
from database import AgentFinding, CategoryModel, Lead, Task, User
from lead_automation import apply_lead_automation
from lost_reasons import normalize_olumsuz_sebep, olumsuz_sebep_label
from text_format import normalize_lead_text_fields

REJECT_REASONS = {
    "yanlis_bilgi": "Yanlış ya da eksik bilgi",
    "ilgisiz": "Hedefimize uymuyor",
    "zaten_var": "Zaten biliyoruz / listede var",
    "zamani_degil": "Şimdi değil",
    "diger": "Diğer",
}

# Onaylarken sahibin düzeltebileceği alanlar (türe göre).
EDITABLE = {
    "lead_candidate": ("isletme_adi", "category", "sehir", "whatsapp", "instagram", "eposta", "yetkili", "notlar"),
    "followup_task": ("title", "description", "due_date", "priority", "body", "channel"),
    "message_draft": ("body", "channel"),
    "market_note": ("text",),
    "segment_suggestion": ("segment",),
}


def _finding_or_404(db: Session, org_id: int, finding_id: int) -> AgentFinding:
    f = db.get(AgentFinding, finding_id)
    if not f or f.organization_id != org_id:
        raise HTTPException(status_code=404, detail="Bulgu bulunamadı")
    return f


def _require_open(f: AgentFinding) -> None:
    if f.status != "new":
        raise HTTPException(status_code=400, detail="Bu bulgu zaten karara bağlanmış")


def _lead_of_org(db: Session, org_id: int, lead_id: Any) -> Lead:
    try:
        lead_id = int(lead_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Bulgunun bağlı olduğu lead yok") from None
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.user_id == org_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Bulgunun bağlı olduğu lead bulunamadı")
    return lead


def _apply_lead_candidate(db: Session, owner: User, org_id: int, f: AgentFinding, data: dict) -> str:
    name = str(data.get("isletme_adi") or f.title).strip()
    category = str(data.get("category") or "").strip()
    if not name or not category:
        raise HTTPException(status_code=400, detail="İşletme adı ve kategori gerekli")
    if not db.query(CategoryModel).filter(CategoryModel.user_id == org_id, CategoryModel.id == category).first():
        raise HTTPException(status_code=400, detail="Kategori bulunamadı; düzeltirken var olan bir kategori seçin")
    place_id = (data.get("google_place_id") or "").strip() or None
    if place_id and db.query(Lead.id).filter(Lead.user_id == org_id, Lead.google_place_id == place_id).first():
        raise HTTPException(status_code=409, detail="Bu işletme zaten müşteri listesinde; bulguyu reddedebilirsiniz")

    # Eski bulgularda Instagram adresi "website" alanında kalmış olabilir (müşteri avcısı v1)
    if not data.get("instagram") and data.get("website"):
        from agents.lead_hunter import split_web_presence

        _, handle = split_web_presence(str(data["website"]))
        if handle:
            data = {**data, "instagram": handle}
    text = normalize_lead_text_fields({
        "isletme_adi": name,
        "yetkili": str(data.get("yetkili") or ""),
        "sehir": str(data.get("sehir") or ""),
        "instagram": str(data.get("instagram") or ""),
        "whatsapp": str(data.get("whatsapp") or ""),
        "eposta": str(data.get("eposta") or ""),
        "notlar": str(data.get("notlar") or ""),
    })
    payload = apply_lead_automation({"category": category, "durum": "Yeni", "oncelik": "orta", **text})
    lead = Lead(
        user_id=org_id,
        source=f"agent:{f.agent_key}"[:50],
        google_place_id=place_id,
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
        google_rating=data.get("google_rating"),
        google_rating_count=data.get("google_rating_count"),
        **payload,
    )
    db.add(lead)
    db.flush()
    record_activities(db, org_id, lead.id, activities_for_new_lead({"isletme_adi": lead.isletme_adi, "durum": lead.durum}))
    log_activity(
        db,
        user_id=org_id,
        lead_id=lead.id,
        activity_type="diger",
        title="Ajan önerisi onaylandı",
        description=f"{AGENTS[f.agent_key]['label']} önerdi; {owner.display_name or owner.username} onayladı",
    )
    f.lead_id = lead.id
    return f"lead:{lead.id}"


def _apply_followup(db: Session, owner: User, org_id: int, f: AgentFinding, data: dict) -> str:
    lead = _lead_of_org(db, org_id, data.get("lead_id") or f.lead_id)
    due = data.get("due_date")
    try:
        due_date = date.fromisoformat(str(due)) if due else local_today()
    except ValueError:
        raise HTTPException(status_code=400, detail="Geçersiz tarih") from None
    priority = data.get("priority") if data.get("priority") in ("dusuk", "orta", "yuksek") else "orta"
    title = str(data.get("title") or f.title).strip()[:255]
    task = Task(
        organization_id=org_id,
        created_by_user_id=owner.id,
        assignee_user_id=owner.id,
        lead_id=lead.id,
        title=title,
        description=str(data.get("description") or f.summary or ""),
        due_date=due_date,
        priority=priority,
        source="agent",
    )
    db.add(task)
    db.flush()
    ref = f"task:{task.id}"
    if str(data.get("body") or "").strip():  # satış takipçisi: taslak da geçmişe "gönderilmedi" notuyla
        ref += "," + _apply_message_draft(db, owner, org_id, f, data)
    return ref


def _apply_marketing_draft(db: Session, owner: User, org_id: int, f: AgentFinding, data: dict) -> str:
    """Pazarlama taslağı bir müşteriye ait değil: kopyalanıp paylaşılsın diye sahibe tarihsiz görev açılır."""
    body = str(data.get("body") or "").strip()
    if not body:
        raise HTTPException(status_code=400, detail="Taslak metni boş")
    channel = str(data.get("channel") or "").strip()
    task = Task(
        organization_id=org_id,
        created_by_user_id=owner.id,
        assignee_user_id=owner.id,
        title=f"Pazarlama taslağı: {f.title}"[:255],
        description=(f"Kanal: {channel}\n\n" if channel and channel != "Not" else "") + body + "\n\n(Gönderilmedi)",
        due_date=None,
        priority="orta",
        source="agent",
    )
    db.add(task)
    db.flush()
    return f"task:{task.id}"


def _apply_message_draft(db: Session, owner: User, org_id: int, f: AgentFinding, data: dict) -> str:
    if not (data.get("lead_id") or f.lead_id):
        return _apply_marketing_draft(db, owner, org_id, f, data)
    lead = _lead_of_org(db, org_id, data.get("lead_id") or f.lead_id)
    body = str(data.get("body") or "").strip()
    if not body:
        raise HTTPException(status_code=400, detail="Taslak metni boş")
    channel = str(data.get("channel") or "").strip() or None
    activity = log_activity(
        db,
        user_id=org_id,
        lead_id=lead.id,
        activity_type="diger",
        title="Mesaj taslağı (gönderilmedi)",
        description=f"{AGENTS[f.agent_key]['label']} hazırladı, onaylandı. Göndermek için kopyalayın.",
        message_body=body,
        channel=channel,
    )
    db.flush()
    return f"activity:{activity.id}"


def _apply_segment(db: Session, owner: User, org_id: int, f: AgentFinding, data: dict) -> str:
    from agents.lead_hunter import clean_segment, segment_key

    try:
        segment = clean_segment(data.get("segment"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Hedef bilgisi geçersiz: {exc}") from None
    if not db.query(CategoryModel).filter(CategoryModel.user_id == org_id, CategoryModel.id == segment["category"]).first():
        raise HTTPException(status_code=400, detail="Kategori bulunamadı; düzeltirken var olan bir kategori seçin")
    row = get_settings(db, org_id, "lead_hunter")
    config = load_json(row.config_json, {})
    segments = list(config.get("segments") or [])
    if segment_key(segment) not in {segment_key(s) for s in segments if isinstance(s, dict) and s.get("sector") and s.get("city")}:
        segments.append(segment)
    config["segments"] = segments
    row.config_json = _dump(config)
    return "agent_settings:lead_hunter"


def _apply_close(db: Session, owner: User, org_id: int, f: AgentFinding, data: dict) -> str:
    lead = _lead_of_org(db, org_id, data.get("lead_id") or f.lead_id)
    if lead.durum != data.get("from_status"):
        raise HTTPException(status_code=409, detail="Müşterinin durumu bu arada değişmiş; öneriyi reddedebilirsiniz")
    reason = normalize_olumsuz_sebep("Olumsuz", data.get("reason"))
    log_activity(
        db, user_id=org_id, lead_id=lead.id, activity_type="durum_degisti", title="Durum değişti",
        description=f"{lead.durum} → Olumsuz (sebep: {olumsuz_sebep_label(reason)})",
    )
    lead.durum = "Olumsuz"
    lead.olumsuz_sebep = reason
    return f"lead:{lead.id}"


EFFECTS = {
    "close_lead": _apply_close,
    "lead_candidate": _apply_lead_candidate,
    "followup_task": _apply_followup,
    "message_draft": _apply_message_draft,
    "segment_suggestion": _apply_segment,
}


def approve(db: Session, owner: User, org_id: int, finding_id: int, edits: Optional[dict] = None, note: str = "") -> AgentFinding:
    f = _finding_or_404(db, org_id, finding_id)
    _require_open(f)
    data = load_json(f.payload_json, {})
    edited = False
    if edits:
        allowed = EDITABLE.get(f.type, ())
        unknown = set(edits) - set(allowed)
        if unknown:
            raise HTTPException(status_code=400, detail=f"Bu alanlar düzeltilemez: {', '.join(sorted(unknown))}")
        changed = {k: v for k, v in edits.items() if data.get(k) != v}
        if changed:
            data.update(changed)
            edited = True
    effect = EFFECTS.get(f.type)
    f.effect_ref = effect(db, owner, org_id, f, data) if effect else ""
    if edited:
        f.payload_json = _dump(data)
    f.status = "edited" if edited else "approved"
    f.decision_note = (note or "").strip()[:2000]
    f.decided_by = owner.id
    f.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(f)
    return f


def reject(db: Session, owner: User, org_id: int, finding_id: int, reason: str, note: str = "") -> AgentFinding:
    if reason not in REJECT_REASONS:
        raise HTTPException(status_code=400, detail="Geçersiz ret nedeni")
    f = _finding_or_404(db, org_id, finding_id)
    _require_open(f)
    f.status = "rejected"
    f.decision_reason = reason
    f.decision_note = (note or "").strip()[:2000]
    f.decided_by = owner.id
    f.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(f)
    return f


BULK_MAX = 100


def bulk_decide(db: Session, owner: User, org_id: int, action: str, finding_ids: list[int],
                reason: str = "", note: str = "") -> dict:
    """Seçilen bekleyen önerileri tek tek onaylar ya da reddeder. Biri olmazsa diğerleri sürer.

    Dönüş: {"done": [id...], "failed": [{"id", "title", "detail"}...]}. Onayda her önerinin kendi etkisi uygulanır
    (aday → müşteri listesi, takip → görev …); düzeltme yapılmaz.
    """
    if action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="Geçersiz işlem")
    if action == "reject" and reason not in REJECT_REASONS:
        raise HTTPException(status_code=400, detail="Geçersiz ret nedeni")
    ids = list(dict.fromkeys(int(i) for i in finding_ids))
    if not ids or len(ids) > BULK_MAX:
        raise HTTPException(status_code=400, detail=f"1 ile {BULK_MAX} arasında öneri seçin")
    done: list[int] = []
    failed: list[dict] = []
    for fid in ids:
        title = ""
        try:
            f = _finding_or_404(db, org_id, fid)
            title = f.title
            if action == "approve":
                approve(db, owner, org_id, fid, None, note)
            else:
                reject(db, owner, org_id, fid, reason, note)
            done.append(fid)
        except HTTPException as exc:
            db.rollback()
            failed.append({"id": fid, "title": title, "detail": str(exc.detail)})
    return {"done": done, "failed": failed}


ARCHIVE_TYPES = ("market_note",)
REMOVED_NOTE = "Rakipler sekmesinden kaldırıldı"


def remove_from_archive(db: Session, owner: User, org_id: int, finding_ids: list[int]) -> int:
    """Onaylanmış pazar notlarını arşivden (Rakipler sekmesi) kaldırır: "reddedildi" olur, nedeni not düşülür.

    Silinmez; tekrar anahtarı korunur, aynı not yeniden önerilmez. Fiyat değişirse yeni not gelir.
    """
    ids = sorted({int(i) for i in finding_ids})
    if not ids or len(ids) > 50:
        raise HTTPException(status_code=400, detail="Kaldırılacak kart seçilmedi")
    rows = [_finding_or_404(db, org_id, i) for i in ids]
    for f in rows:
        if f.type not in ARCHIVE_TYPES or f.status not in ("approved", "edited"):
            raise HTTPException(status_code=400, detail="Yalnızca onaylanmış pazar notları kaldırılabilir")
    now = datetime.utcnow()
    for f in rows:
        f.status = "rejected"
        f.decision_reason = "diger"
        f.decision_note = REMOVED_NOTE
        f.decided_by = owner.id
        f.decided_at = now
    db.commit()
    return len(rows)


def reject_all_from_agent(db: Session, owner: User, org_id: int, agent_key: str, reason: str, note: str = "") -> int:
    if agent_key not in AGENTS:
        raise HTTPException(status_code=404, detail="Ajan bulunamadı")
    if reason not in REJECT_REASONS:
        raise HTTPException(status_code=400, detail="Geçersiz ret nedeni")
    count = (
        db.query(AgentFinding)
        .filter(AgentFinding.organization_id == org_id, AgentFinding.agent_key == agent_key, AgentFinding.status == "new")
        .update(
            {
                AgentFinding.status: "rejected",
                AgentFinding.decision_reason: reason,
                AgentFinding.decision_note: (note or "").strip()[:2000],
                AgentFinding.decided_by: owner.id,
                AgentFinding.decided_at: datetime.utcnow(),
            },
            synchronize_session=False,
        )
    )
    db.commit()
    return count
