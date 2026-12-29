#!/usr/bin/env bash
# Servis anahtarını gizli girişle backend.env'e yazar; değer ekrana, günlüğe ve komut geçmişine düşmez.
#   ssh -t berbersaas /opt/behtech-sales-hub/izole/anahtar-ekle.sh
# Boş geçilen anahtar değişmez.
set -euo pipefail
umask 077
T=/opt/behtech-sales-hub; F=$T/backend.env; degisti=
for ad in "${@:-}"; do
  case "$ad" in ""|GROQ_API_KEY|GOOGLE_PLACES_API_KEY|NVIDIA_API_KEY|TAVILY_API_KEY) ;; *) echo "Bilinmeyen anahtar: $ad"; exit 1;; esac
done
[ -n "${1:-}" ] || set -- GROQ_API_KEY GOOGLE_PLACES_API_KEY
for ad in "$@"; do
  read -rsp "$ad (yapıştır, Enter; boş = değiştirme): " v; echo
  v=$(printf '%s' "$v" | tr -d '[:space:]')
  [ -n "$v" ] || continue
  [[ $v =~ ^[A-Za-z0-9._-]{20,}$ ]] || { echo "Anahtar biçimi beklenmedik, yazılmadı: $ad"; continue; }
  [ -n "$degisti" ] || cp -p "$F" "$F.bak-$(date +%Y%m%d_%H%M%S)"
  sed -i "/^$ad=/d" "$F"
  [ -z "$(tail -c1 "$F")" ] || echo >> "$F"
  printf '%s=%s\n' "$ad" "$v" >> "$F"
  degisti=1; echo "$ad yazıldı"
done
[ -n "$degisti" ] || { echo "Değişiklik yok"; exit 0; }
cd "$T/izole" && docker compose up -d --no-build backend
