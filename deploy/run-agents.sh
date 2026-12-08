#!/bin/bash
# Ajan ekibi — takvimi gelen ajanları çalıştırır (ajan tasarımı §8).
# Crontab (Europe/Istanbul):
# */15 * * * * /opt/behtech-sales-hub/deploy/run-agents.sh >> /var/log/behtech-agents.log 2>&1
#
# Hangi ajanın ne zaman çalışacağı uygulamadaki ajan ayarlarında (agent_settings.schedule) tutulur.
# Modu "kapalı" olan ajan çalışmaz; varsayılan hepsi kapalı.

set -euo pipefail
export TZ=Europe/Istanbul

APP_DIR="${APP_DIR:-/opt/behtech-sales-hub}"
VENV_PYTHON="$APP_DIR/backend/venv/bin/python"

if [ ! -x "$VENV_PYTHON" ]; then
  echo "[$(date -Iseconds)] ERROR: Python venv not found: $VENV_PYTHON"
  exit 1
fi

cd "$APP_DIR/backend"
"$VENV_PYTHON" jobs/run_agents.py --due
