# BehTech Sales Hub — Devir Özeti (21 Aralık 2026)

Bu dosya yeni bir sohbete devretmek için yazıldı. Yeni sohbetin ilk mesajı şu olabilir:

> `docs/DEVIR-OZETI.md` dosyasını oku, sonra "Sıradaki iş" bölümünden devam et.

§1–§4'ün çoğu PR #90'a kadar (10 Aralık) günceldir; sonrası için **§2.1 Mesaj hattı ve PR #91–#124** ile **§2.2 Çalışan tarafı** bölümlerine bakın. Önceki devir özeti (6 Aralık, PR #21'e kadar): `~/Desktop/Editler/PROJE-DEVIR-OZETI.md`. Bu belge onun
yerine geçer; oradaki altyapı bilgileri burada güncellendi.

Ayrıntılı teknik belgeler (bunları da oku, burada tekrar edilmedi):

| Belge | İçerik |
|---|---|
| [docs/ai/ASISTAN-VE-AJANLAR.md](ai/ASISTAN-VE-AJANLAR.md) | Asistan, zenginleştirme ajanı, modeller, ayarlar, **değişiklik günlüğü (§7)**, açık işler (§10). Her AI PR'ında güncellenir |
| [docs/ai/AJAN-EKIBI-TASARIM.md](ai/AJAN-EKIBI-TASARIM.md) | Ajan ekibinin tasarımı: veri modeli, gelen kutusu, bütçe, müşteri avcısı (§10), sonraki ajanlar (§11), sahip kararları (§13), **uygulama adımları (§14)** |
| [docs/ai/MODEL-HARITASI.md](ai/MODEL-HARITASI.md) | Rol ↔ model ön tahmini, ücretsiz sağlayıcılar |
| [docs/ai/AJAN-ORKESTRASYON-REHBERI.md](ai/AJAN-ORKESTRASYON-REHBERI.md) | Ajan/orkestrasyon kavramları |
| [docs/tasarim/CALISMA-ALANI-VE-KISISELLESTIRME.md](tasarim/CALISMA-ALANI-VE-KISISELLESTIRME.md) | Görevler (K1), panolar (K2) ve sonraki kademeler (K3–K5) |

---

## 0. Kullanıcı ve çalışma biçimi (ÖNEMLİ)

**Kullanıcı:** BehTech kurucusu, yazılımcı. Türkçe ve samimi yazar. Müşterileri: dövme stüdyosu, berber, yüzme
kulübü/antrenör. SalesHub kendi şirketinin CRM'i; başkalarına da gösteriyor, özgün görünmesini istiyor.

**Hedef:** SalesHub üzerinde, **uydurma sıfır** ilkesiyle, takvimle kendi başına çalışan bir ajan ekibi.
Ajanlar dışarıya mesaj göndermez; her öneri gelen kutusuna düşer, sahip onaylamadan CRM'e girmez.

### Her iş bittiğinde (kullanıcının kalıcı talimatı — sormadan yap)

1. İşi **küçük, mantıklı commit'lere** böl (şema / backend / arayüz / test / doküman ayrı). Her commit tek başına
   derlenir ve testleri geçer. Conventional Commits, mesajlar İngilizce olabilir. Commit sonuna oturumun verdiği
   `Co-Authored-By` satırı. Boş commit yok, push edilmiş geçmişe force push yok.
2. Dalı push et, PR aç (başlık ve açıklama **Türkçe**), `gh pr merge N --merge` (squash değil).
3. **Canlıya al** (aşağıdaki sıra). "Canlıya alayım mı?" diye sorma. Not: Claude Code'un otomatik izin denetimi
   sunucuya `sudo cp` / `chmod` / `chown` içeren komutları zaman zaman durduruyor. Durdurursa dolanma; kullanıcıya
   ne yapacağını söyleyip tek soruyla onay al ("Evet, canlıya al" dediğinde aynı komut geçiyor).
4. Kullanıcının ana yerel klasörünü eşitle: `cd ~/Desktop/musteri_takip_programi && git pull --ff-only`
   (engel olursa önce `git checkout frontend/tsconfig.tsbuildinfo`). Klasörde gerçek kod değişikliği varsa çekme, sor.
5. AI/ajan/model değişikliği olan her PR'da `docs/ai/ASISTAN-VE-AJANLAR.md` §7 değişiklik günlüğüne satır ekle
   (ölçülen etkiyle) ve "Son güncelleme"yi değiştir. Ajan adımı bittiyse `AJAN-EKIBI-TASARIM.md` §14 tablosunu işaretle.

### Önce sorulacaklar (sormadan yapma)

- E-posta göndermek (örnek e-posta **yalnızca 1 numaralı sahibe**, 7'ye asla).
- Tavily veya ücretli API kredisi harcamak; canlıda ajanı elle çalıştırmak Places kotası harcar (gölge modda
  kullanıcı açıkça "test edelim" dediyse yapıldı).
- **Canlıdaki veri satırlarını değiştirmek veya silmek** (lead, bulgu, ayar). Kod düzeltmesiyle çözülebiliyorsa
  veriye dokunma (ör. PR #55'te eski bulgular onay anında düzeltiliyor, satırlar değişmedi).
- Dışarıya giden her işlem (mesaj, gönderi, Upwork teklifi).

### Yasaklar

- Anahtar/parola değerlerini asla okuma veya yazdırma; yalnızca "tanımlı mı" say (`grep -c "^KEY=."`).
- Kullanıcının e-postasını dış servislere yazma.
- `rsync --delete` kullanma (`deploy/upload-to-server.sh` içinde var, çalıştırma).
- `~/.claude/CLAUDE.md` (global talimat) dosyasını değiştirme.
- Commit etme: `docs/akis*`, `docs/leads`, `docs/test`, `pdf/` (kullanıcının), `frontend/tsconfig.tsbuildinfo`.
- Gemini kullanma (sahip kararı). Upwork işine model bağlanmaz; Upwork'ü Claude bağlantı üzerinden, her dış adımda
  onayla yürütür. Ajanlar yalnızca API'deki ücretsiz açık kaynak modellerle çalışır (NVIDIA, Groq, Cloudflare, Z.ai); RTX 5090 Sales Hub'ın parçası değil. CRM verisi NVIDIA'ya gitmez; satış takipçisi taslağı Groq'ta Qwen3.8 27B, yedeği gpt-oss-120b. Groq anahtarı canlıda tanımlı (8 Aralık); ölçüm ve karar: `ASISTAN-VE-AJANLAR.md` §8 "Satış takipçisi — mesaj taslağı".
- Taslak mesajlarda "siz" dili; referans programı önerme; aracılara komisyon/indirim yok.

### Üslup

- Kullanıcıya görünen her şey **Türkçe**: sohbet, görev listesi, sonraki-adım kutusu (özet, soru, düğmeler), PR
  başlığı/açıklaması. Kod ve commit mesajı İngilizce olabilir.
- Kısa ve sade yaz. Uzun açıklama paragraflarını sevmez. Jargon yok ("Lead", "Dashboard", "Intelligence" yerine
  müşteri, Bugün, Asistan…). Asistan cevaplarında markdown/yıldız yok; teknik alan adları görünmez.
- **Doğrulama:** "Tamam / kontrol ettim" demeden önce canlıda kanıtla doğrula. Görmediğin şeyden sonuç çıkarma;
  yapmadığını ya da bakmadığını açıkça söyle.
- Kullanıcı kısa onaylarla ilerler ("Evet, geç", "Evet, düzelt"). Her işin sonunda tek bir sonraki adım öner.

### Arayüz dili ("Atölye Defteri", PR #32–#36)

Sıcak kâğıt nötrleri, zeytin mürekkep marka skalası, tek imza rengi lime (`--sig`). Yazı tipi **Host Grotesk**
(metin + başlık), sayılar **Spline Sans Mono**. İkonlar **IBM Carbon**, hepsi `frontend/src/ui-icons.tsx`
üzerinden (paketi doğrudan içe aktarma). Gradyan, hap şeklinde etiket, mor, cam efekti, illüstrasyon yok.
Menü 9 kapı: Bugün, Asistan, Müşteriler, Yeni işletme bul, Rakamlar, Talepler, Ayarlar (+ tema/dil/çıkış);
sekmeli gruplar `frontend/src/navGroups.ts`.

---

## 1. Altyapı

> **29 Aralık 2026 — sunucu değişti.** Canlı sistem artık `ssh berbersaas` üzerinde, `/opt/behtech-sales-hub` altında
> Docker ile çalışıyor: `saleshub_backend` (`127.0.0.1:18080`) ve `saleshub_db` (Postgres 16). Kurulum dosyaları
> [deploy/izole/](../deploy/izole/), yedekler [deploy/BACKUP.md](../deploy/BACKUP.md). Aşağıdaki tablo ve "Canlıya alma
> sırası"ndaki `ssh demo`, systemd ve cron bilgileri **eski sunucuya aittir**, uygulama.
> Aynı sunucuda Berber çalışıyor (`/opt/berber`, `berber_*`, `gdrive_berber`): **hiçbirine dokunma.**
> Mesaj hattı ve özet e-postaları yeni sunucuda bilerek kapalı. Ajanlardan yalnız müşteri avcısı açık (her gün 04:00; berber: Düzce,
> Kocaeli, Bursa). Google Places anahtarı IP kısıtlıdır: sunucu değişirse yeni
> IP Google Cloud'da anahtara eklenmeli, yoksa 403 ACCESS_DENIED döner (29 Aralık'ta `88.209.248.29` eklendi).
> **Evolution (WhatsApp):** SalesHub'ın kendi konteynerleri `saleshub_evolution` + `saleshub_evolution_db`; dışarıya port açmaz,
> CRM veritabanına ve Berber'e erişemez. Kurulum `izole/evolution-kur.sh` (yeniden çalıştırılabilir), QR uygulamadan okutulur.
> Yönetici anahtarı `izole/.env`'de, uygulama yalnız kendi örneğinin anahtarını bilir (`backend.env`).
> WhatsApp oturumu gece yedeğine girmez; kaybolursa QR yeniden okutulur.
> SalesHub numarası 29 Aralık'ta bağlandı; eski sohbetler de geldi. Groq ve Google Places anahtarları tanımlı.
> **Eski mesajlar:** WhatsApp geçmişinde 30 Kasım–24 Aralık arasında 134 kişiye tanıtım mesajı var. 14–24 Aralık'takiler (63)
> CRM'deki tarihli kayıtlarla gün gün uyuşuyor. 30 Kasım–9 Aralık'taki 71 mesaj kişi kişi eşleştirilemedi (WhatsApp numara yerine
> gizli kimlik veriyor); 28 Aralık'ta yüklenen "Mesaj doğrulanmadı" / "kayıtsız sohbet" notlu kayıtlar bunlar olabilir.
> CRM'de "Yeni" durumunda berber yok, hat yalnız "Yeni"lere yazar. Risk, avcının CRM'de olmayan eski bir kişiyi yeniden bulmasıdır.
> **Mesaj hattı hâlâ kapalı:** ayarı ve şablonu yok. Dakikalık gönderici yeni sunucuda kurulu (`/etc/cron.d/saleshub`), uygulamada
> hat açılana kadar bir şey göndermez. Eski `deploy/run-outreach.sh` Docker'da kullanılmaz.
> **WhatsApp kaydı sınırlı (sahip kararı):** rehber, sohbet listesi ve geçmiş kaydedilmez; `izole/evolution-temizle.sh` 5 dakikada bir
> tanıtım mesajı yazmadığımız kişilerin mesajlarını siler (eski 134 sohbet `saleshub.sakla` listesinde).
> **Servis anahtarları:** `ssh -t berbersaas /opt/behtech-sales-hub/izole/anahtar-ekle.sh` (gizli giriş; Groq ve Google Places).
> Canlı sayım: `ssh berbersaas 'docker exec saleshub_db psql -U behtech_crm_user -d behtech_crm_db -Atc "select count(*) from leads"'`
> (29 Aralık: **589**).

| Konu | Değer |
|---|---|
| Depo | `~/Desktop/musteri_takip_programi` (GitHub `behlulalar/behtech_saleshub`, `main` = canlı) |
| Çalışma dalları | Claude oturumları `.claude/worktrees/<ad>` altında çalışır; iş bitince ana klasör `git pull --ff-only` |
| Canlı sunucu | `ssh demo`. Docker değil: systemd `behtech-crm` (uvicorn `127.0.0.1:18080`), host Postgres 14, DB `behtech_crm_db`, nginx → `saleshub.behtechlabs.com`. Dizin `/opt/behtech-sales-hub`. Python 3.10, `backend/venv`. Disk ~%77 dolu |
| Yedekler | `/root/deploy-backups/` ve `/root/crm-before-*.tgz`, frontend için `frontend/dist.bak-<TS>` |
| Cron (İstanbul) | 02:00 AI toplu işi · 03:00 yedek · 08:00 sabah özeti · 18:00 gün sonu özeti · **her 15 dk `run-agents.sh`** (ajan takvimi `agent_settings.schedule`, `--due`) |
| Ajan günlüğü | `/var/log/behtech-agents.log` |
| Servis kum havuzu | `behtech-crm` servisi `ProtectSystem=strict`: uygulama **yalnız `/opt/behtech-sales-hub/backend`'e yazabilir**, `/tmp` ona salt okunur. Cron ise root olarak çalışır. Uygulamanın yazacağı her dosya backend klasöründe olmalı. Canlı deneme `sudo -u behtech` ile yapılırsa bu kısıt görünmez; aynı ortamı `sudo systemd-run --wait --pipe -p User=behtech -p ProtectSystem=strict -p ProtectHome=true -p ReadWritePaths=/opt/behtech-sales-hub/backend -p EnvironmentFile=…/.env -p WorkingDirectory=…/backend venv/bin/python …` ile kur |
| Ajan kilidi | `backend/.agents.lock` (root:behtech, 660; git dışında). Ayar `agent_lock_path`, `agent_lock_group=behtech` |
| Yerel arayüz denemesi | Başka oturumlar 8000/5173'ü tutuyor olabilir; geçici `.claude/launch.json` ile api 8011 + web 5181 ve `/api`'yi 8011'e yönlendiren geçici `frontend/vite.bulktest.config.ts` kullanıldı. Ayrı DB (`create database crm_cards_ui`), iş bitince `drop database … with (force)` ve geçici dosyaları sil. Places'i taklit eden betikle gerçek hak harcanmaz |
| Yerel çalıştırma | Backend: `DATABASE_URL=… GOOGLE_PLACES_API_KEY= venv/bin/uvicorn main:app --port 8000`. Frontend: `npx vite --port 5173`. Seed/sim betikleri `PYTHONPATH=.` ister |
| Yerel DB | Docker `crm_postgres` (5433). Ana yerel DB bozuk (artık kayıtlar); denemeler için `crm_e2e` ya da oturumdaki QA DB. Parolayı `.env`'den oku, yazdırma |
| Testler | Worktree'de `cd backend && ../../../../backend/venv/bin/python -m pytest -q -p no:warnings <dosyalar>`. **Tam paket yerelde takılır** (`test_de5_diagnosis_api` vb.); ilgili dosyaları tek tek çalıştır. `test_lead_discovery_employee` yerel DB yüzünden hata verir (main'de de) |

### Canlıya alma sırası (değişmez)

1. PR birleşti → değişen dosyaların canlıdaki md5'ini bir önceki main ile karşılaştır (canlıda elle değişiklik var mı).
2. Yedek: `sudo tar czf /root/crm-before-<ad>-$TS.tgz -C /opt/behtech-sales-hub <değişen yollar>`;
   şema değişiyorsa `sudo -u postgres pg_dump behtech_crm_db | gzip | sudo tee /root/deploy-backups/pre-<ad>.sql.gz`.
3. Backend: dosyaları `scp`, sunucuda `./venv/bin/python -m py_compile …`, `sudo systemctl restart behtech-crm`,
   ~12 sn bekle. Yeni tablolar açılışta `create_all` ile oluşur.
4. Frontend: yerelde `npm run build`; sunucuda `cp -a frontend/dist frontend/dist.bak-$TS`; sonra `rsync -a`
   (**`--delete` yok**, `--exclude=robots.txt --exclude=sitemap.xml --exclude='*.png' --exclude=vite.svg`).
5. Doğrula: `systemctl is-active behtech-crm`, sağlık 200, canlı `assets/index-*.js` adı = yerel build, journal temiz,
   lead sayısı beklenmedik değişmedi (10 Aralık: **507**), yeni uçlar girişsiz 401.
6. zsh notu: dosya listesini `FILES=(a b c)` dizisiyle ver; `$FILES` zsh'de bölünmez.
7. Canlı sayıları salt okunur kontrol: `ssh demo 'sudo -u postgres psql -Atc "select count(*) from leads" behtech_crm_db'`
   ("could not change directory" uyarısı zararsız).

---

## 2. Bu projede yapılanlar (PR #22–#90)

Daha eskisi (#1–#21) önceki devir özetinde. Ayrıntılar `docs/ai/ASISTAN-VE-AJANLAR.md` §7'de.

| PR | Konu |
|---|---|
| #22–#23 | E-posta: Gmail koyu modda mavi vurgular ve düğme görsel olarak |
| #24–#25 | Asistan testi (25 soru) ve doğruluk düzeltmeleri: yazım hatalı ad eşleşmesi, listeleme, aktivite sayısı, sade Türkçe cevap, kısa talimat |
| #26 | Asistan cevaplarına Doğru/Yanlış geri bildirimi, düzeltmeler talimata örnek |
| #27, #29 | Varsayılan model **Nemotron 3.5 Super**; boş cevap düzeltmesi; OpenAI kendiliğinden devreye girmez |
| #28 | Ajan ekibi tasarım taslağı |
| #30–#31, #39–#40 | Görevler ve Bugün ekranı (K1) |
| #32–#38 | Yeni arayüz dili, yazı tipleri, ikonlar, sade menü, koyu tema |
| #41 | Trello tarzı panolar (K2) |
| #42 | Asistana görev okuma aracı |
| #43–#45, #47 | Model haritası, ajan tasarımı v1.3 ve sahip kararları |
| #46, #48 | Model seçicide "Sağlayıcı · kısa model adı" |
| #49 | **Ürün kataloğu** (aylık/3/6/12 ay fiyat) ve lead'e katalogdan teklif |
| #50 | Ajan adım 1 — tablolar (`agent_settings`, `agent_runs`, `agent_findings`, `finding_evidence`), kanıt kuralı |
| #51 | Ajan adım 2 — orkestratör, tek ajan kilidi, bütçe, **ayrı 300k/ay ajan jeton kotası**, cron |
| #52 | Ajan adım 3 — `/api/agents` gelen kutusu API'si ve onay etkileri |
| #53 | Ajan adım 4 — Asistan → **Ajanlar** sekmesi (gelen kutusu + ajan kartları) |
| #54 | Ajan adım 5 — **Müşteri avcısı v1** (Google Places + kurallar, gölge mod) |
| #55 | Müşteri avcısı: Instagram bağlantısı Instagram alanına, izleme ekleri temizlenir |
| #56 | Devir özeti (bu belgenin ilk hali) |
| #57 | Ajan adım 6 — sabah e-postasına ajan bölümü (`agents/digest.py`) |
| #58–#63 | **Satış takipçisi** (kademe 2): takip zamanı gelen müşteriler → görev + mesaj taslağı. Taslak Groq'ta Qwen3.8 27B (müşteri verisi NVIDIA'ya gitmez); selamlamayı kod yazar, uydurma ürün/teklif ve cinsiyet tahmini engellenir |
| #64–#77 | Arayüz düzenlemeleri: gelen kutusu işe göre sekmeler, ajan kartları sadeleşti, kaydedilmemiş hedef uyarısı, üst/alt sekme düzeyleri ayrı tasarım, başlık altı açıklamalar kaldırıldı, Asistan'dan Şirket özeti / Neler aksıyor / Önerilen işler sekmeleri kaldırıldı ([YAPILACAKLAR.md](YAPILACAKLAR.md)) |
| #78 | Aday kartlarında Instagram ayrı satırda ve tıklanabilir |
| #79 | Gelen kutusu önerileri güne göre gruplanır (Bugün, Dün, tarih) |
| #80–#83 | **Pazar araştırmacısı** (gölge): Tavily + sayfa okuma + iki ayrı model ailesiyle iddia doğrulama; kulüplerin kendi sayfaları rakip sayılmaz; yedek modele geçiş günlükte yazar |
| #84–#85 | Asistan → **Rakipler** sekmesi: onaylanan pazar notları bilgi kartı olur; kart kaldırılabilir (not silinmez, tekrar önerilmez) |
| #86 | Görevler: işletme adına tıklayınca müşteri kartı açılır (ayrı oturumda yapıldı) |
| #87 | **Toplu işlemler**: gelen kutusunda seçim kutuları, toplu onay / toplu ret (nedenle); Rakipler'de toplu kaldırma. Uç `POST /agents/findings/bulk` |
| #88–#90 | Müşteri avcısı **"Şimdi tara"**: her kayıtlı hedefin yanında düğme, sıraya bakmadan o hedefi hemen tarar (`POST /agents/lead_hunter/scan`, 24 saat kuralı, günlük Places hakkından). Kilit uygulama klasörüne taşındı (#90 — önceki hali canlıda `/tmp` salt okunur olduğu için hata veriyordu) |

---

### 2.1 Mesaj hattı ve PR #91–#124 (10–21 Aralık)

- **Mesaj hattı** (`backend/outreach/`, Asistan → Mesaj hattı): seçilen kategorideki "Yeni" müşterilere WhatsApp'tan ilk
  tanıtım mesajı. Evolution API; cron dakikada bir `deploy/run-outreach.sh`, günlük `/var/log/behtech-outreach.log`.
  - `planner.py` parti ve saatler (pencere, ısınma, günlük sınır), `sender.py` gönderim (3 hatada kendini durdurur),
    `inbound.py` gelen mesaj (webhook), `classify.py` cevap türü (otomatik / ret / demo / diğer), `feed.py` sayfa özetleri.
  - Canlıda **açık**, otomatik onaylı, yalnızca berber. 21 Aralık'a kadar 67 mesaj, 2 gerçek cevap, 10 otomatik yanıt.
  - Uygun müşteri bitince hat boş kalır (18–20 Aralık'ta 2 mesaj gitti); besleyen, onaylanan avcı adaylarıdır.
- Dört ajan da 14 Aralık'tan beri **açık** modda. Avcı onay oranı %90 (88/98). Pazarlama taslakçısı yazıldı (#94, #96).
- Ayrıca: bildirim çanı (#103), menüde alt sayfalar (#98–#99), avcı hedeflerini beklemeye alma (#116, #121),
  adayları sektöre göre gruplama ve elle tarama bütçesi (#122–#123).

### 2.2 Çalışan tarafı (21 Aralık)

Sahip kararları: çalışan telefonla arar, WhatsApp'tan yazar, sahaya gider; **yalnız kendine verilen müşterileri** görür;
durum ve kayıt girme, müşteri ekleme, teklif ve ödeme girme onaysızdır.

- **Atama:** `leads.assigned_user_id` (boş = sahibinde). Listede toplu "Çalışana ver", kartta "Sorumlu". Çalışan silinince
  müşterileri sahibine döner. Çalışanın eklediği ya da keşfettiği müşteri kendisine atanır.
- **Görünürlüğün tek kapısı** `roles.scope_leads` / `roles.find_lead_or_404`. Müşteri okuyan yeni uç bunlardan geçmeli.
- **Kim yaptı:** `lead_activities.actor_user_id`; oturumdaki kişi `database._stamp_activity_actor` ile kendiliğinden yazılır,
  otomatik kayıtlarda boştur. Çalışan yalnız kendi kaydını düzenler.
- **`backend/team.py`:** çalışanın Bugün ekranı, arama/ziyaret kaydı (durum + takip görevi), sahibin Ekip sayfası.
- **Atanmış müşteriye** mesaj hattı kendiliğinden yazmaz, satış takipçisi sahibe öneri üretmez; demo isteği görevi çalışana düşer.
- Silme, toplu güncelleme, dosyalar, gelir, raporlar, sohbet asistanı ve ajanlar sahibindedir.
- Eski talep onayı kalktı; "Talepler" menüde yalnız bekleyen eski talep varken görünür.

---

## 3. Ajan ekibi — şu anki durum

### Kod haritası (`backend/agents/`)

| Dosya | Görev |
|---|---|
| `store.py` | Bulgu kaydı: kanıtsız bulgu yok, alıntı kaynak metinde kodla aranır, aynı bulgu iki kez yazılmaz, bekleyen 14 günde eskir |
| `orchestrator.py`, `budget.py`, `schedule.py` | Çalıştırma, kilit, günlük/aylık bütçe, cron eşleştirme. Dış servis hatasında (`ServiceAbort`) o servis o gün durur |
| `inbox.py` | Onayla / düzelt / reddet ve etkileri: `lead_candidate` → lead talebi, takip → görev, taslak → "gönderilmedi" notu, hedef önerisi → avcı hedefleri |
| `router.py` | `/api/agents` (yalnızca sahip). Yazılmamış ajan açılamaz (400), avcı ayarı `validate_config` ile denetlenir |
| `lead_hunter.py` | Müşteri avcısı (aşağıda). `run_agent(..., options={"only_segment": key})` ile tek hedef |
| `sales_follower.py` | Satış takipçisi: takip zamanı gelen müşteri → görev + "siz" dilinde taslak (Groq) |
| `market_researcher.py` | Pazar araştırmacısı: rakip ürün/fiyat notları, kanıt alıntısı sayfada aranır, ikinci model onaylar |
| `digest.py` | Sabah e-postasındaki ajan bölümü |
| `runners.py` | Ajan kayıtları (`RUNNERS`) |
| `jobs/run_agents.py` | Cron giriş noktası. Elle: `cd backend && TZ=Europe/Istanbul venv/bin/python jobs/run_agents.py --agent lead_hunter --org 1` |

Arayüz: `frontend/src/components/agents/` — `AgentsView.tsx` (Gelen kutusu / Ajanlar sekmeleri), `BulkBar.tsx`
(toplu seçim), `FindingCard.tsx`, `AgentCard.tsx`, `HunterTargets.tsx` (hedef listesi + "Şimdi tara"),
`CompetitorsView.tsx` (Rakipler sekmesi), `agentUi.tsx` (etiketler, güne göre gruplama).

### Modlar

- **Kapalı:** çalışmaz. **Gölge:** takvimle çalışır, önerileri gelen kutusuna yazar, sabah e-postasında öne
  çıkarılmaz (adım 6 yazılınca). **Açık:** tam çalışır. Hiçbir modda onaysız CRM'e bir şey girmez.
- Açık moda geçiş ölçütü (2 hafta gölge sonrası): onay oranı ≥ %50, "yanlış bilgi" reddi ≤ %5, tekrar öneri 0.

### Müşteri avcısı v1 (`lead_hunter.py`)

- Model ve Tavily yok; yalnızca Google Places + kurallar.
- Hedef = {sektör, şehir, ilçe, CRM kategorisi, öncelik}. Yüksek öncelik her gün, orta 2, düşük 4 günde bir;
  24 saat yeniden tarama koruması (elle keşifle ortak `LeadDiscoveryScan`). Çalışma başına 2 hedef, hedef başına
  5 sorgu, 8 km yarıçap.
- Eleme: kapalı işletme, telefon/site/Instagram hiçbiri yok, hiç değerlendirme yok, anahtar kelime yığını ad +
  çoğaltılmış telefon. CRM'de olan (yer kimliği, telefon, ad+şehir) ve bekleyen talepler atlanır.
- Puan: 10–300 değerlendirme +3, telefon +2, site veya Instagram +1, puan ≥ 4.3 +1. Kartta "Neden önerildi".
- Günde en fazla 15 aday (1–50 ayarlanır). En iyi aday gelen kutusunda en üstte.
- Places sorgusu hem ajan bütçesinden hem genel Places sayacından düşer; 403/429'da o gün durur.

### Pazar araştırmacısı (`market_researcher.py`)

- İlk iş "fiyat ve rakip", sektör yalnız "Yüzme / spor kulübü". Haftalık (Pazar 05:00), Tavily ~40/hafta.
- Akış: sabit sorgularla Tavily → sayfa + fiyat sayfası → çıkarım modeli sayfayı "ürün / piyasa / diğer" diye ayırır
  ve alıntılı iddialar çıkarır → kod denetimi (alıntı sayfada, sayılar alıntıda, fiyat iddiasında tutar) → farklı
  aileden ikinci model "evet" demezse atılır.
- Modeller: `agent_research_models` (Groq gpt-oss-120b, yedek NVIDIA Nemotron 3.5 Super),
  `agent_verify_models` (Groq Qwen3.8 27B, …). Bu ajanda CRM verisi yok; NVIDIA serbest.
- Onaylanan not Rakipler sekmesine bilgi kartı olarak geçer (aynı siteden eski notlar "önceki kayıt").
- Bütçe: `budget_per_run` — haftalık ajan gün başına değil, ayın kalanıyla sınırlanır.

### Canlı durum (10 Aralık 2026 gecesi)

| Ajan | Mod | Takvim | Not |
|---|---|---|---|
| Müşteri avcısı | gölge | her gün 04:00 | Hedefler: Yüzme Kulübü / Sakarya (yüksek), Yüzme Kulübü / Kocaeli (yüksek), Berber / Eskişehir (orta). Günlük Places 10 |
| Satış takipçisi | gölge | her gün 04:30 | Günde en fazla 10; 17 takip onaylandı |
| Pazar araştırmacısı | gölge | Pazar 05:00 | Tavily 40/gün, model 40. Elle 2 kez çalıştırıldı (9 Aralık) |
| Pazarlama taslakçısı | kapalı | — | Henüz yazılmadı |

- Gelen kutusunda bekleyen: **49 aday** (avcı), **8 pazar notu**. Pazar notlarından 1'i onaylı (Rakipler'de 1 kart),
  6'sı reddedildi (4 yanlış, 2 eski kopya).
- 10 Aralık gecesi kullanıcı "Şimdi tara" ile Berber / Eskişehir'i taradı, çalıştı (15 aday).
- Lead sayısı 507.
- Groq: kullanım çok düşük; 9 Aralık'ta gpt-oss iki kez kısa istek sınırına takıldı, yedek model devraldı.
  (Kullanıcının gördüğü "free credit expired" e-postası **ngrok**'tan; SalesHub ngrok kullanmıyor.)
- Gölge dönem ölçümü kullanıcının onay/ret kararlarına dayanıyor; reddederken neden seçmesi önemli.

## 4. Sıradaki iş

1. ~~Ajan adım 6 — sabah e-postasına ajan bölümü~~ ✅ (`agents/digest.py`). Örnek e-posta yalnızca 1 numaralı
   sahibe ve kullanıcı onayıyla gönderilir.
2. **Adım 7 — 2 hafta gözlem** (~22 Aralık'a kadar): onay oranı, yanlış oranı, maliyet ana belgeye yazılır;
   açık moda geçiş kararı.
3. **Gelen kutusundaki 49 aday ve 8 pazar notu** kullanıcının kararını bekliyor (toplu onay/ret artık var).
   Kararlar birikince gölge dönem ölçümü anlamlı olur.
4. Avcı iyileştirmeleri (onay/ret verisi birikince): puanlamayı ayırt edici yapmak, aynı adreste çift kayıt tespiti,
   genel spor tesislerini ayıklama; v2'de Tavily adımı.
5. ~~Kademe 2: satış takipçisi~~ ✅ gölgede çalışıyor; 2 hafta izlenecek.
6. Pazar araştırmacısının diğer işleri (tasarım §11.3): aracı kanalları, sektör şikâyetleri — başlanmadı, istenirse.
7. Pazarlama taslakçısı (kademe 4) — yazılmadı.

### Diğer açık işler

- Ekrandan kaldırılıp ileride yeniden kurulacak işler (satış teşhisi, önerilen işler, şirket özeti): [YAPILACAKLAR.md](YAPILACAKLAR.md).
- Yerel geliştirme DB'sindeki artık kayıtları temizlemeyi teklif et (önce sor).
- Bilinen küçük hata: müşteri penceresinden görev eklenince liste yenilenmiyor.
- `ASISTAN-VE-AJANLAR.md` §10'daki açık maddeler (search_leads sınırı, geri bildirim etkisi ölçümü, sabah
  e-postasına görev bölümü, model haritası ölçümleri, asistan test setine görev soruları).
- Çalışma alanı: sıradaki kademe K3 (durum akışı) — tasarım belgesinde, henüz istenmedi.
