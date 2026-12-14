#!/bin/bash
# Otomatik ilk mesaj göndericisi. Crontab (Europe/Istanbul):
# * * * * * /opt/behtech-sales-hub/deploy/run-outreach.sh >> /var/log/behtech-outreach.log 2>&1
# Yalnızca outreach_settings.mode = "on" olan şirketler için çalışır; pencere ve sınırları uygulama denetler.

set -euo pipefail
export TZ=Europe/Istanbul

APP_DIR="${APP_DIR:-/opt/behtech-sales-hub}"
VENV_PYTHON="$APP_DIR/backend/venv/bin/python"

[ -x "$VENV_PYTHON" ] || { echo "[$(date -Iseconds)] ERROR: Python venv not found: $VENV_PYTHON"; exit 1; }

cd "$APP_DIR/backend"
exec "$VENV_PYTHON" jobs/run_outreach.py
