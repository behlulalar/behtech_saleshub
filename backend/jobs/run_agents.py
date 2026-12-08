#!/usr/bin/env python3
"""Ajan ekibi çalıştırıcısı (crontab: 15 dakikada bir `--due`).

  --due                     Takvimi gelen ajanları çalıştırır (yalnızca modu kapalı olmayanlar).
  --agent KEY --org ID      Tek ajanı elle çalıştırır; --force ile kapalı moddaysa gölge modda çalışır.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents import runners  # noqa: F401,E402 — ajanları RUNNERS'a kaydeder
from agents.constants import AGENTS  # noqa: E402
from agents.orchestrator import due_agents, run_agent  # noqa: E402
from app_timezone import local_now  # noqa: E402
from database import AgentSetting, SessionLocal, init_db  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="BehTech ajan ekibi")
    parser.add_argument("--due", action="store_true")
    parser.add_argument("--agent", choices=sorted(AGENTS))
    parser.add_argument("--org", type=int)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not args.due and not (args.agent and args.org):
        parser.error("--due ya da --agent KEY --org ID gerekli")

    init_db()
    db = SessionLocal()
    try:
        if args.agent:
            run = run_agent(db, args.org, args.agent, force=args.force)
            print(f"[agents] {args.agent} org={args.org}: {run.status if run else 'kapalı'}")
            return 0
        now = local_now().replace(tzinfo=None)
        orgs = [
            org_id
            for (org_id,) in db.query(AgentSetting.organization_id)
            .filter(AgentSetting.mode != "off")
            .distinct()
            .all()
        ]
        for org_id in orgs:
            for key in due_agents(db, org_id, now):
                run = run_agent(db, org_id, key)
                print(f"[agents] {key} org={org_id}: {run.status if run else 'kapalı'}")
        if not orgs:
            print("[agents] açık ajan yok")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
