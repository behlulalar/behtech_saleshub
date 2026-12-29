#!/usr/bin/env bash
# SalesHub'a ait Evolution'ı (WhatsApp) kurar. Yeniden çalıştırmak güvenlidir: var olan anahtar ve örnek korunur.
# Mesaj hattını AÇMAZ ve hiçbir mesaj göndermez. Anahtarlar burada üretilir, ekrana yazılmaz.
set -euo pipefail
umask 077
T=/opt/behtech-sales-hub; cd "$T/izole"
S=$(date +%Y%m%d_%H%M%S)
cp -p .env ".env.bak-$S"; cp -p "$T/backend.env" "$T/backend.env.bak-$S"

# ekle DOSYA AD DEĞER: ad yoksa ekler, varsa dokunmaz.
ekle(){
  grep -q "^$2=." "$1" && return 0
  sed -i "/^$2=\$/d" "$1"
  [ -z "$(tail -c1 "$1")" ] || echo >> "$1"
  printf '%s=%s\n' "$2" "$3" >> "$1"
}
ekle .env EVOLUTION_DB_PASSWORD "$(openssl rand -hex 24)"
ekle .env EVOLUTION_ADMIN_KEY "$(openssl rand -hex 32)"
# Uygulama yönetici anahtarını değil, yalnızca kendi örneğinin anahtarını bilir.
ekle "$T/backend.env" EVOLUTION_BASE_URL http://saleshub_evolution:8080
ekle "$T/backend.env" EVOLUTION_INSTANCE saleshub
ekle "$T/backend.env" EVOLUTION_API_KEY "$(openssl rand -hex 32)"
ekle "$T/backend.env" OUTREACH_WEBHOOK_SECRET "$(openssl rand -hex 32)"

docker compose up -d evolution_db evolution

IP=$(docker inspect saleshub_evolution --format '{{(index .NetworkSettings.Networks "saleshub_evolution_net").IPAddress}}')
IP=$IP T=$T python3 - <<'PY'
import json, os, time, urllib.error, urllib.request

def oku(yol):
    return dict(s.rstrip("\n").split("=", 1) for s in open(yol) if "=" in s and not s.startswith("#"))

T = os.environ["T"]
admin = oku(f"{T}/izole/.env")["EVOLUTION_ADMIN_KEY"]
app = oku(f"{T}/backend.env")
ornek, token = app["EVOLUTION_INSTANCE"], app["EVOLUTION_API_KEY"]
kok = f"http://{os.environ['IP']}:8080"

def istek(yontem, yol, govde=None, anahtar=admin):
    r = urllib.request.Request(kok + yol, method=yontem, data=json.dumps(govde).encode() if govde is not None else None,
                               headers={"apikey": anahtar, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as c:
            return c.status, json.loads(c.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}

for _ in range(60):
    try:
        if istek("GET", "/")[0] == 200:
            break
    except OSError:
        pass
    time.sleep(2)
else:
    raise SystemExit("HATA: Evolution 2 dakikada açılmadı")

kod, _ = istek("GET", f"/instance/connectionState/{ornek}")
if kod == 404:
    kod, _ = istek("POST", "/instance/create", {
        "instanceName": ornek, "token": token, "integration": "WHATSAPP-BAILEYS", "qrcode": False,
        "groupsIgnore": True, "rejectCall": False, "readMessages": False, "alwaysOnline": False, "syncFullHistory": False,
    })
    if kod not in (200, 201):
        raise SystemExit(f"HATA: örnek açılamadı ({kod})")
    print("örnek açıldı:", ornek)
else:
    print("örnek zaten var:", ornek, kod)

kod, _ = istek("POST", f"/webhook/set/{ornek}", {"webhook": {
    "enabled": True, "url": f"http://saleshub_backend:8000/api/outreach/webhook/{app['OUTREACH_WEBHOOK_SECRET']}",
    "byEvents": False, "base64": False, "events": ["MESSAGES_UPSERT"]}})
if kod not in (200, 201):
    raise SystemExit(f"HATA: webhook ayarlanamadı ({kod})")
kod, d = istek("GET", f"/instance/connectionState/{ornek}", anahtar=token)
if kod != 200:
    raise SystemExit(f"HATA: uygulama anahtarı kabul edilmedi ({kod})")
print("webhook tamam, durum:", d.get("instance", {}).get("state"))
PY

docker compose up -d --no-build backend
for _ in $(seq 40); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' saleshub_backend)" = healthy ] && { echo "backend sağlıklı"; exit 0; }
  sleep 3
done
echo "HATA: backend sağlıklı duruma gelmedi"; exit 1
