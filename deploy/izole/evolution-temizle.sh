#!/usr/bin/env bash
# SalesHub Evolution'ında yalnızca bizim tanıtım mesajı yazdığımız kişilerin mesajları kalır; gerisi silinir.
# Telefondaki sohbetlere dokunmaz. Son 10 dakika bekletilir (cevap işlenirken kayıt gerekebilir).
#   saklanan: mesaj hattından yazılan numaralar + saleshub.sakla listesindeki eski sohbetler
set -euo pipefail
crm(){ docker exec saleshub_db psql -U behtech_crm_user -d behtech_crm_db -v ON_ERROR_STOP=1 -Atc "$1"; }
# Numara listesi okunamazsa betik burada durur ve hiçbir şey silinmez.
N=$(crm "select distinct phone from outreach_messages where status in ('sending','sent','replied') and phone ~ '^[0-9]+\$'")
n=$({
cat <<'SQL'
set client_min_messages = warning;
begin;
create schema if not exists saleshub;
create table if not exists saleshub.sakla (jid text primary key);
create temp table izin (jid text primary key) on commit drop;
copy izin from stdin;
SQL
[ -z "$N" ] || sed 's/$/@s.whatsapp.net/' <<<"$N"
cat <<'SQL'
\.
insert into izin select jid from saleshub.sakla on conflict do nothing;
-- Aynı kişinin gizli kimliği (LID): numarasıyla birlikte göründüğü mesajdan
insert into izin select distinct key->>'remoteJid' from "Message" where key->>'remoteJidAlt' in (select jid from izin) on conflict do nothing;
with d as (
  delete from "Message" m where "messageTimestamp" < extract(epoch from now() - interval '10 minutes')
    and not exists (select 1 from izin where jid = m.key->>'remoteJid') returning 1
) select count(*) from d;
delete from "Contact" c where not exists (select 1 from izin where jid = c."remoteJid");
delete from "Chat" c where not exists (select 1 from izin where jid = c."remoteJid");
delete from "IsOnWhatsapp" c where not exists (select 1 from izin where jid = c."remoteJid");
commit;
SQL
} | docker exec -i saleshub_evolution_db psql -U evolution -d evolution -v ON_ERROR_STOP=1 -qAt)
[ "${n:-0}" = 0 ] || echo "$(date -Is) $n mesaj silindi"
