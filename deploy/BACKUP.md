# BehTech Sales Hub — Yedekleme (Google Drive)

## Güncel kurulum (29 Aralık 2026'dan beri)

Canlı sistem `berbersaas` sunucusunda, Berber'den izole çalışır. Yedeği tek betik alır: `deploy/izole/yedek.sh`.

| | |
|---|---|
| **Zaman** | 03:00 yedek, 09:00 kontrol (İstanbul) — `/etc/cron.d/saleshub` |
| **Sunucudaki yedekler** | `/opt/behtech-sales-hub/yedekler`, 14 gün |
| **Drive klasörü** | `SalesHub_Yedekleri_2026` (otomatik silme yok) |
| **rclone bağlantısı** | `gdrive_saleshub`, kapsam `drive.file` |
| **rclone ayar dosyası** | `/opt/behtech-sales-hub/rclone/rclone.conf` (600) |
| **Günlük** | `/var/log/saleshub-yedek.log` |

- Her gece döküm geçici bir veritabanına yüklenip müşteri sayısı karşılaştırılır. Hata olursa e-posta gider.
- **Berber'in `/root/.config/rclone/rclone.conf` dosyasına ve `gdrive_berber` bağlantısına dokunma.** Elle rclone
  çalıştırırken her zaman SalesHub'ın dosyasını ver.
- **Açık iş:** bağlantı rclone'un ortak Google istemcisini kullanıyor; rclone bunun 2026 içinde kapatılacağını
  bildiriyor. SalesHub'a ait bir `client_id` ile yeniden bağlanılmalı. `drive.file` izni istemci başına geçerli
  olduğundan, ortak istemci başka rclone kurulumlarının oluşturduğu klasörleri de görebiliyor; kendi istemcimiz
  bunu da ayırır. Yeni istemci bugünkü klasörü göremeyebilir, geçişten sonra `yedek.sh kontrol` çalıştır.
- Eski yedekler (27 Ekim 2026'ya kadar) Drive'da `saleshub_yedekleri` klasöründe duruyor.

Son yedekleri indirme:

```bash
export RCLONE_CONFIG=/opt/behtech-sales-hub/rclone/rclone.conf
rclone copy gdrive_saleshub:SalesHub_Yedekleri_2026 /root/geri-yukleme --max-age 26h
```

Canlının üzerine yükleme; önce `saleshub_db` içinde geçici bir veritabanına yükleyip kontrol et.

---

## Eski kurulum (artık kullanılmıyor)

Berber sisteminizdeki **`randevu_yedekleri`** mantığının aynısı: dump dosyası doğrudan Drive'daki klasöre gider.

## Hesap ve klasör

| | |
|---|---|
| **Google hesabı** | `behlulalar32@gmail.com` |
| **Drive klasörü** | Siz oluşturursunuz, örn. **`saleshub_yedekleri`** |
| **rclone remote adı** | `gdrive` |

Drive'da klasör yapısı (düz — alt klasör yok):

```
Google Drive (behlulalar32@gmail.com)
└── saleshub_yedekleri/
    ├── behtech_crm_20260717_030001.sql.gz    ← DB dump
    ├── behtech_crm_20260718_030001.sql.gz
    └── uploads_20260717_030002.tar.gz        ← sözleşme dosyaları (varsa)
```

Klasör adını değiştirirseniz `deploy/backup.env` içindeki `RCLONE_DEST` ile **aynı** yazın.

## Sistem bunu nereden biliyor?

1. **Hangi hesap?** → Sunucuda `rclone config` ile `behlulalar32@gmail.com` bağlanır (`gdrive` remote).
2. **Hangi klasör?** → `deploy/backup.env` → `RCLONE_DEST=saleshub_yedekleri`
3. **Script** → `gdrive:saleshub_yedekleri` yoluna `.sql.gz` ve `.tar.gz` kopyalar.

## Kurulum (sunucuda, bir kez)

```bash
ssh root@45.141.150.48
/opt/behtech-sales-hub/deploy/setup-rclone-drive.sh
rclone config
```

`rclone config` sırasında linki **Mac'inizde** açıp **behlulalar32@gmail.com** ile giriş yapın.

Drive'da (tarayıcıdan) klasör oluşturun: **`saleshub_yedekleri`**

```bash
cp /opt/behtech-sales-hub/deploy/backup.env.example /opt/behtech-sales-hub/deploy/backup.env
chmod 600 /opt/behtech-sales-hub/deploy/backup.env
mkdir -p /var/backups/behtech-crm/uploads
/opt/behtech-sales-hub/deploy/backup-all.sh
```

Kontrol:

```bash
rclone ls gdrive:saleshub_yedekleri
```

## Otomatik (cron)

```cron
0 3 * * * /opt/behtech-sales-hub/deploy/backup-all.sh >> /var/log/behtech-crm-backup.log 2>&1
```

- Sunucuda yedek **7 gün** kalır (disk dolmasın)
- Drive'da **365 gün** kalır (5 TB plan)

## backup.env özeti

```bash
RCLONE_REMOTE=gdrive
RCLONE_DEST=saleshub_yedekleri   # ← Drive'daki klasör adınız
DRIVE_RETENTION_DAYS=365
RETENTION_DAYS=7                   # sunucuda kısa tut
```

## Drive'dan geri yükleme

```bash
# En son dump'ı indir
rclone copy gdrive:saleshub_yedekleri/ /tmp/restore/ --include "*.sql.gz" --max-age 48h
gunzip -c /tmp/restore/behtech_crm_*.sql.gz | psql -h 127.0.0.1 -U behtech_crm_user -d behtech_crm
```

Dosya yedekleri için:

```bash
rclone copy gdrive:saleshub_yedekleri/ /tmp/restore/ --include "uploads_*.tar.gz" --max-age 48h
systemctl stop behtech-crm
tar -xzf /tmp/restore/uploads_*.tar.gz -C /opt/behtech-sales-hub/backend
chown -R behtech:behtech /opt/behtech-sales-hub/backend/uploads
systemctl start behtech-crm
```
