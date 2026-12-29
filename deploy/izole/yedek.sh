#!/usr/bin/env bash
# SalesHub gecelik yedek. Sessiz başarısızlık YOK: her sorun e-posta ile bildirilir.
#   yedek.sh          -> döküm + geri yükleme denemesi + Drive kopyası
#   yedek.sh kontrol  -> son yedek Drive'da ve 26 saatten yeni mi
set -uo pipefail
export TZ=Europe/Istanbul
T=/opt/behtech-sales-hub; B=$T/yedekler; ENVF=$T/backend.env
REMOTE=${SALESHUB_REMOTE:-gdrive_saleshub}; DEST=${SALESHUB_DEST:-SalesHub_Yedekleri_2026}
# Ayrı ayar dosyası: sunucudaki diğer projenin Drive bağlantısıyla hiçbir şey paylaşılmaz.
export RCLONE_CONFIG=$T/rclone/rclone.conf
YEREL_GUN=14
umask 077; mkdir -p "$B"
log(){ echo "$(date -Is) $*"; }
psqlc(){ docker exec -i saleshub_db psql -U behtech_crm_user -v ON_ERROR_STOP=1 "$@"; }
mail(){
  local to; to=$(psqlc -d behtech_crm_db -Atc "select email from users where id=1" 2>/dev/null | head -1)
  TO="${to:-}" SUBJ="$1" BODY="$2" ENVF=$ENVF python3 - <<'PY'
import os, smtplib
from email.message import EmailMessage
c = {}
for l in open(os.environ["ENVF"]):
    if "=" in l and not l.startswith("#"):
        k, v = l.rstrip("\n").split("=", 1); c[k] = v.strip().strip("\"'")
m = EmailMessage(); m["From"] = c.get("SMTP_FROM") or c["SMTP_USER"]
m["To"] = os.environ["TO"] or c["SMTP_USER"]; m["Subject"] = os.environ["SUBJ"]; m.set_content(os.environ["BODY"])
with smtplib.SMTP(c["SMTP_HOST"], int(c.get("SMTP_PORT", "587")), timeout=20) as s:
    s.starttls(); s.login(c["SMTP_USER"], c["SMTP_PASSWORD"]); s.send_message(m)
PY
}
hata(){ log "HATA: $*"; mail "🚨 SalesHub yedeği başarısız" "$(printf '%s\n\nZaman: %s\nGünlük: /var/log/saleshub-yedek.log' "$*" "$(date '+%d.%m.%Y %H:%M')")" || log "UYARI: e-posta da gönderilemedi"; exit 1; }
drive_var(){ command -v rclone >/dev/null && rclone listremotes 2>/dev/null | grep -qx "$REMOTE:"; }

if [ "${1:-}" = kontrol ]; then
  drive_var || hata "Google Drive bağlantısı ($REMOTE) kurulu değil; yedekler yalnızca sunucuda duruyor."
  n=$(rclone lsf "$REMOTE:$DEST" --include "behtech_crm_db_*.sql.gz" --max-age 26h 2>/dev/null | wc -l)
  [ "$n" -gt 0 ] || hata "Drive'da son 26 saate ait veritabanı yedeği yok."
  log "kontrol tamam: Drive'da güncel yedek var"; exit 0
fi

S=$(date +%Y%m%d_%H%M%S); D=$B/behtech_crm_db_$S.sql.gz; U=$B/uploads_$S.tar.gz; X=saleshub_yedek_deneme
docker exec saleshub_db pg_dump -U behtech_crm_user -d behtech_crm_db --no-owner --no-acl | gzip > "$D" || { rm -f "$D"; hata "Veritabanı dökümü alınamadı."; }
tar czf "$U" -C "$T" uploads || hata "Dosya arşivi alınamadı."
# Döküm gerçekten geri yüklenebiliyor mu: geçici veritabanına yükle, lead sayısını karşılaştır.
psqlc -d postgres -qc "drop database if exists $X" -c "create database $X" >/dev/null || hata "Deneme veritabanı açılamadı."
gunzip -c "$D" | psqlc -d $X -q -1 >/dev/null || hata "Yedek geri yüklenemiyor: $D"
a=$(psqlc -d $X -Atc "select count(*) from leads"); c=$(psqlc -d behtech_crm_db -Atc "select count(*) from leads")
psqlc -d postgres -qc "drop database $X" >/dev/null
[ -n "$a" ] && [ "$a" -gt 0 ] && [ $((c>a?c-a:a-c)) -le 20 ] || hata "Yedekteki lead sayısı tutmuyor (yedek: ${a:-?}, canlı: ${c:-?})."
log "yedek doğrulandı: $a lead, $(du -h "$D" | cut -f1)"
find "$B" -name 'behtech_crm_db_*.sql.gz' -mtime +$YEREL_GUN -delete; find "$B" -name 'uploads_*.tar.gz' -mtime +$YEREL_GUN -delete
drive_var || { log "UYARI: Drive bağlantısı ($REMOTE) kurulu değil, yalnızca yerel yedek"; exit 0; }  # sabahki kontrol e-posta atar
rclone copy "$B" "$REMOTE:$DEST" --include "behtech_crm_db_*.sql.gz" --include "uploads_*.tar.gz" --max-age 48h --retries 3 || hata "Yedek alındı ama Drive'a kopyalanamadı."
log "Drive kopyası tamam"
