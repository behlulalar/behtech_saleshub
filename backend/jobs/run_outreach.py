#!/usr/bin/env python3
"""Otomatik ilk mesaj göndericisi (crontab: dakikada bir). Günün partisini kendiliğinden hazırlar (ayar açıksa onaylar da); her çağrıda en çok bir mesaj yollar; yalnızca modu "on" olan şirketler.

  * * * * * /opt/behtech-sales-hub/deploy/run-outreach.sh >> /var/log/behtech-outreach.log 2>&1
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import OutreachSettings, SessionLocal  # noqa: E402
from outreach.planner import auto_plan  # noqa: E402
from outreach.sender import send_due  # noqa: E402


def main() -> int:
    # Şema uygulama açılışında kurulur; dakikada bir çalışan işte göç/şema denetimi yapılmaz.
    db = SessionLocal()
    try:
        for (org_id,) in db.query(OutreachSettings.organization_id).filter(OutreachSettings.mode == "on").all():
            plan = auto_plan(db, org_id)
            if plan["action"].startswith(("hazırlandı", "onaylandı")):
                print(f"[outreach] org={org_id} {plan}")
            result = send_due(db, org_id)
            if result["action"] in ("gönderildi", "atlandı", "hata", "otomatik duraklatıldı", "bağlı değil", "kontrol hatası", "yapılandırma yok"):
                print(f"[outreach] org={org_id} {result}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
