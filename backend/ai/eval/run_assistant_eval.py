"""Asistan testini gerçek API yolundan (/api/ai/chat, sohbet geçmişiyle) iki modelle çalıştırır.

Yalnızca test veritabanında çalışır (adı _eval veya _e2e ile bitmeli): sohbetler, ai_runs kayıtları ve
sağlayıcı seçimi oraya yazılır; canlı veri ve sohbet geçmişi etkilenmez. Redis sohbet hafızası kapatılır
(canlıyla aynı sohbet kimliğine karışmasın diye).

    DATABASE_URL=.../behtech_crm_eval python -m ai.eval.run_assistant_eval --providers openai,nvidia --out /tmp/eval

Farklı NVIDIA modellerini karşılaştırmak için "nvidia:<model>" verilebilir (yalnız bu süreçte geçerli, canlı ayar değişmez):
    --providers openai,nvidia,nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

os.environ["ASSISTANT_MEMORY_ENABLED"] = "false"


def _db_name(url: str) -> str:
    return url.rsplit("/", 1)[-1].split("?", 1)[0]


def _guard() -> None:
    name = _db_name(os.environ.get("DATABASE_URL", ""))
    if not (name.endswith("_eval") or name.endswith("_e2e")):
        sys.exit(f"Güvenlik: test yalnızca *_eval / *_e2e veritabanında çalışır (şu an: {name or 'tanımsız'}).")


def _reset_eval_quota(org_id: int) -> None:
    _guard()
    from database import AiUsageMonthly, SessionLocal

    db = SessionLocal()
    try:
        db.query(AiUsageMonthly).filter(AiUsageMonthly.user_id == org_id).update({"tokens_total": 0, "request_count": 0})
        db.commit()
    finally:
        db.close()


def split_spec(spec: str) -> tuple[str, str | None]:
    """"nvidia:nvidia/model-adı" → ("nvidia", "nvidia/model-adı"); "openai" → ("openai", None)."""
    provider, _, model = spec.partition(":")
    return provider.strip(), (model.strip() or None)


def merge_reports(paths: list[Path]) -> dict:
    """Ayrı çalıştırmaların sonuçlarını birleştirir; aynı (model, soru) için sonraki çalıştırma geçerlidir."""
    merged: dict[tuple[str, str], dict] = {}
    generated = ""
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        generated = data.get("generated_at", generated)
        for r in data["results"]:
            merged[(r["provider"], r["case"]["id"])] = r
    ordered = sorted(merged.values(), key=lambda r: (r["provider"] != "openai", r["case"]["id"]))
    return {"generated_at": generated, "results": ordered}


def run(providers: list[str], org_id: int, out_dir: Path, only: set[str] | None = None) -> dict:
    _guard()
    from fastapi.testclient import TestClient

    from ai.eval.assistant_cases import CASES, build_expectations
    from ai.eval.scoring import score
    from app_timezone import local_now
    from auth import create_access_token
    from database import AiRun, SessionLocal, User
    from main import app
    from app_timezone import local_today

    out_dir.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    user = db.get(User, org_id)
    token, _ = create_access_token(user.id, user.username, user.token_version or 0)
    expectations = build_expectations(db, org_id, local_today())
    db.close()

    headers = {"Authorization": f"Bearer {token}"}
    cases = [c for c in CASES if not only or c.id in only]
    results: list[dict] = []
    with TestClient(app) as client:
        from ai import llm_config
        from config import settings

        default_nvidia_model = settings.nvidia_model
        for provider in providers:
            base, model_override = split_spec(provider)
            r = client.put("/api/ai/provider", json={"provider": base}, headers=headers)
            if r.status_code != 200:
                print(f"{provider}: seçilemedi ({r.status_code}) — atlanıyor", flush=True)
                continue
            settings.nvidia_model = model_override if base == "nvidia" and model_override else default_nvidia_model
            llm_config.reset_provider_cache()
            _reset_eval_quota(org_id)  # test, aylık AI kotasına takılmasın (yalnız test veritabanında)
            conversations: dict[str, int] = {}
            for case in cases:
                if case.conversation not in conversations:
                    created = client.post("/api/ai/conversations", json={"title": f"TEST {case.conversation}"}, headers=headers)
                    conversations[case.conversation] = created.json()["id"]
                started = time.perf_counter()
                error = None
                reply, run_id = None, None
                try:
                    resp = client.post(
                        "/api/ai/chat",
                        json={"message": case.question, "conversation_id": conversations[case.conversation], "locale": "tr"},
                        headers=headers,
                    )
                    if resp.status_code == 200:
                        body = resp.json()
                        reply, run_id = body.get("reply"), body.get("run_id")
                    else:
                        error = f"HTTP {resp.status_code}: {resp.text[:160]}"
                except Exception as exc:  # noqa: BLE001 — bir sorunun hatası testi durdurmasın
                    error = f"{type(exc).__name__}: {exc}"[:200]
                wall_ms = int((time.perf_counter() - started) * 1000)

                tools, tokens, model = [], None, None
                if run_id:
                    db = SessionLocal()
                    run_row = db.get(AiRun, run_id)
                    if run_row is not None:
                        tools = (json.loads(run_row.output_json or "{}") or {}).get("tools") or []
                        tokens, model = run_row.tokens_total, run_row.model
                    db.close()
                exp = expectations[case.id]
                verdict = score(reply, tools, exp, error=error)
                results.append(
                    {
                        "provider": provider,
                        "model": model,
                        "case": asdict(case),
                        "expected": exp.describe(),
                        "reply": reply,
                        "error": error,
                        "tools": tools,
                        "tokens": tokens,
                        "ms": wall_ms,
                        "verdict": verdict.verdict,
                        "reasons": verdict.reasons,
                        "style": verdict.style,
                    }
                )
                print(f"{provider:7} {case.id} {verdict.verdict:6} {wall_ms/1000:5.1f}s {','.join(tools) or '-'}", flush=True)

    report = {"generated_at": local_now().strftime("%d.%m.%Y %H:%M"), "org_id": org_id, "results": results}
    (out_dir / "assistant_eval.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    from ai.eval.report import render_html

    (out_dir / "assistant_eval.html").write_text(render_html(report), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--providers", default="nvidia", help="ör. nvidia,openai — OpenAI ücretlidir, yalnızca açıkça yazılınca çalışır")
    parser.add_argument("--org", type=int, default=1)
    parser.add_argument("--out", default="eval-out")
    parser.add_argument("--only", default="", help="virgülle soru kimlikleri (q01,q05)")
    args = parser.parse_args()
    only = {x.strip() for x in args.only.split(",") if x.strip()} or None
    run([p.strip() for p in args.providers.split(",") if p.strip()], args.org, Path(args.out), only)


if __name__ == "__main__":
    main()
