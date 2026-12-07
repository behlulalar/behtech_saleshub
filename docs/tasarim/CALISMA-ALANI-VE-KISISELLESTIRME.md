# Çalışma Alanı ve Kişiselleştirme — Tasarım Belgesi

> Durum: K1 (görevler + Bugün) ve K2 (panolar) canlıda. Sıradaki: K3 durum akışı. Son güncelleme: 2026-12-07
> İlgili: [docs/ai/ASISTAN-VE-AJANLAR.md](../ai/ASISTAN-VE-AJANLAR.md), [docs/ai/AJAN-EKIBI-TASARIM.md](../ai/AJAN-EKIBI-TASARIM.md)

## 1. Amaç

SalesHub bugün BehTech'in satış akışına göre kurulu. Başka ekipler kullanmaya başlayınca herkesin çalışma tarzı
farklı olacak: kimi kendine günlük görev yazmak, kimi ekibine iş atamak, kimi proje takibi yapmak isteyecek.

Hedef: **CRM çekirdeği sabit kalsın, etrafında herkes kendi çalışma alanını kurabilsin** (Trello'daki gibi kendi
panoların, listelerin ve kartların). Senin hesabın bugünkü haliyle aynen çalışmaya devam eder.

## 2. İlkeler

1. **Çekirdek sabit:** lead, aktivite, teklif, gelir, raporlar, asistan ve ajanların okuduğu veri yapısı
   kullanıcı ayarıyla bozulmaz. Kişiselleştirme çekirdeğin *etrafına* eklenir.
2. **Varsayılan = bugünkü BehTech akışı.** Hiçbir şey ayarlamayan kullanıcı bugünkü sistemi görür.
3. **Kademe kademe:** her kademe tek başına işe yarar, ayrı PR'dır, canlıda denenmeden sonrakine geçilmez.
4. **Trello'yu kopyalamıyoruz:** pano/liste/kart mantığını alıyoruz; eklenti, otomasyon kuralları, sınırsız
   özelleştirme yok. Az ama sağlam.
5. **Gizlilik:** kişisel pano kişinindir; ekip panosu ekibindir (bkz. §11 açık soru 1).
6. **Asistan ve ajanlar görevleri görür ama kendiliğinden görev açmaz;** görev açma her zaman kullanıcı onayıyla.

## 3. Bugünkü durum (koddan)

| Konu | Şu an | Not |
|---|---|---|
| Ekip yapısı | Sahip (`role=owner`) + personel (`role=employee`, `owner_id`); kuruluş = sahibin id'si (`roles.get_org_id`) | Ekip panosu için hazır temel |
| Lead alanları | Sabit kolonlar: `durum`, `takip_1/2`, demo, görüşme, teklif, satış… | Özel alan yok |
| Durumlar | Ön yüzde `DURUM_STATUSES` (types.ts), arka uçta sabit metinler ("Yeni", "Olumsuz" — `category_pause.py`, `daily_activity.py`) | Ad değiştirilirse kod kırılır → §5.3 |
| "Hızlı görev" | `QuickTaskForm`: görüşme/demo/takip seçince lead'in durumunu ve tarihini değiştirir | Gerçek görev değil, lead güncellemesi |
| Hatırlatmalar | `reminders.build_followup_reminders`: son temas tarihinden takip hatırlatması | "Bugün" görünümüne kaynak olur |
| Zaten kişiye göre | Kategoriler, etiketler, mesaj şablonları | Bu desen genişletilecek |

## 4. Kavramlar

- **Çalışma alanı:** kuruluş (sahip + personeli). Her şey kuruluşa göre filtrelenir.
- **Görev (kart):** başlık, açıklama, son tarih (ve isteğe bağlı saat), atanan kişi, durum (açık/tamam),
  öncelik, etiketler, kontrol listesi. İsteğe bağlı olarak **bir lead'e bağlanır** — böylece CRM ile kopmaz.
- **Pano:** görevlerin sütunlara dizildiği alan. İki tür:
  - *Kişisel pano* — yalnızca sahibi görür ("Bugün / Bu hafta / Bekleyen / Bitti").
  - *Ekip panosu* — kuruluştaki herkes görür, görev atanabilir (ör. "Proje: X müşterisi kurulumu").
- **Liste (sütun):** panonun sütunu; adı ve sırası kullanıcıya ait. Bir sütun "bitti" olarak işaretlenebilir.
- **Bugün görünümü:** tüm panolardan bugüne/geçmişe tarihli görevler + CRM takip hatırlatmaları tek listede.

## 5. Veri modeli (taslak)

### 5.1 Görevler ve panolar

```
boards            id, organization_id, owner_user_id, name, kind(personal|team), position, archived_at, created_at
board_columns     id, board_id, name, position, is_done_column
tasks             id, organization_id, board_id, column_id, position,
                  title, description, due_date, due_time, priority,
                  assignee_user_id, created_by_user_id, lead_id (NULL olabilir, SET NULL),
                  recurrence (none|daily|weekdays|weekly|monthly), completed_at, archived_at,
                  source (manual|assistant|agent|lead_quick_task), created_at, updated_at
task_checklist_items  id, task_id, text, done, position
task_tags         task_id, tag_id   (mevcut etiket tablosu yeniden kullanılır)
```

- Tekrarlayan görev: tamamlanınca bir sonraki kopya açılır (cron gerekmez).
- Silme yok, arşiv var (yanlışlıkla kaybı önlemek için).
- Lead silinirse görev kalır, bağlantı boşalır.

### 5.2 Kullanıcı tercihleri

```
user_preferences  user_id, key, value(JSON)
```
Örnek anahtarlar: varsayılan açılış sayfası (Bugün / Lead listesi / bir pano), lead tablosunda görünen kolonlar,
sabah e-postası bölümleri (görevler, takipler, yapay zekâ paragrafı) açık/kapalı.

### 5.3 Durum akışı (kademe 3)

```
pipeline_stages   id, organization_id, label, color, position, system_key
```
- `system_key` sabit anlamı taşır: `new`, `contacted`, `meeting`, `offer`, `won`, `lost`… Kod (ara verme,
  günlük özet, raporlar, asistan, ajanlar) **etikete değil `system_key`'e** bakar. Böylece biri "Yeni"yi
  "Havuz" yaparsa hiçbir şey kırılmaz.
- Kullanıcı yeni ara aşama ekleyebilir (ör. "Fiyat bekleniyor"); bu aşama bir `system_key`'e bağlanır
  ya da "ara aşama" olarak kalır.
- Mevcut `leads.durum` metinleri geçişte BehTech'in varsayılan aşamalarına eşlenir; veri kaybı olmaz.

### 5.4 Özel alanlar (kademe 4)

```
custom_field_defs  id, organization_id, entity(lead|task), label, type(text|number|date|select|checkbox), options(JSON), position, archived_at
leads.custom_values   JSON   (alan id'si → değer)
```
Hazır alanlar gizlenebilir ama silinmez (raporlar ve asistan onları kullanıyor).

## 6. Arayüz

- Kenar çubuğuna **"Bugün"** ve **"Panolar"** eklenir (Lead listesinin üstünde).
- **Bugün:** gecikmiş / bugün / yarın grupları; her satırda tamamla kutusu, bağlı lead'e tıklanabilir bağlantı.
  CRM takip hatırlatmaları aynı listede, farklı simgeyle.
- **Pano:** sütunlar, sürükle-bırak kartlar, kart açılınca yan panel (açıklama, kontrol listesi, tarih, atanan,
  bağlı lead, etkinlik geçmişi).
- **Lead detayı:** "Görevler" sekmesi — o lead'e bağlı görevler ve "görev ekle".
- **Hızlı görev formu:** bugünkü davranış korunur, yanına "görev olarak da ekle" seçeneği gelir.
- Görsel dil, tasarım oturumunda seçilen yöne uyar (sevilen referanslar: Things 3, folk, Granola, Ramp,
  Teenage Engineering). Things 3'ün "Bugün" mantığı bu özelliğe doğrudan örnek.

## 7. Asistan, ajanlar ve sabah e-postası

| Parça | Ne yapar | Ne yapmaz |
|---|---|---|
| Asistan | `list_tasks` aracı (salt okunur): "bugün ne yapmam lazım?", "X lead'iyle ilgili açık görev var mı?" | Kendiliğinden görev açmaz. Sonraki adımda "görev olarak ekle" önerisi, kullanıcı onayıyla |
| Ajanlar | Onaylanan bulgu (ör. yeni aday) isteğe bağlı olarak görev açar ("Ara: X işletmesi") | Görevi kendisi kapatmaz, kimseye atamaz |
| Sabah e-postası | "Bugünkü görevlerin" bölümü (kişiye göre) | Tercihlerde kapatılabilir |

Bu bölüm yapıldığında [ASISTAN-VE-AJANLAR.md](../ai/ASISTAN-VE-AJANLAR.md) güncellenir.

## 8. Kademeler

| Kademe | Kapsam | Neden bu sırada | Kabul ölçütü |
|---|---|---|---|
| **K1 — Görevler + Bugün** | `tasks` (pano olmadan, tek liste), lead'e bağlama, tekrarlama, Bugün görünümü, lead detayında Görevler sekmesi, sabah e-postası bölümü | En çok fayda, en az risk; çekirdeğe dokunmuyor | Sen bir hafta kendi günlük görevlerini burada tutabiliyorsun |
| **K2 — Panolar** | `boards`, `board_columns`, sürükle-bırak, kişisel/ekip panosu, atama | K1'in görevlerini sütunlara dizer | Bir müşteri projesini baştan sona panoda takip edebiliyorsun |
| **K3 — Durum akışı** | `pipeline_stages` + `system_key` geçişi | En riskli (çekirdek); önce K1–K2 otursun | Aşama adı değiştirmek rapor/asistan/ajanı bozmuyor (testlerle) |
| **K4 — Özel alanlar + tercihler** | `custom_field_defs`, `user_preferences`, kolon gizleme | K3'ten sonra veri modeli netleşmiş olur | Yeni bir ekip kendi alanlarını ekleyip kullanabiliyor |
| **K5 — Hazır şablonlar** | Yeni hesapta "Saha satışı / Ajans / Freelancer" gibi hazır pano + aşama setleri | Başka insanlara açılırken ilk izlenim | Yeni kullanıcı 2 dakikada kendine uygun düzeni seçiyor |

Her kademe: göç (migration) → arka uç + testler → arayüz → belge, ayrı commit'ler; canlıya alındıktan sonra
bir süre kullanılıp bir sonrakine geçilir.

### K1 arka ucu — yapılanlar (2026-12-07)

- Tablo `tasks` (uygulama açılışında `create_all` ile oluşur; mevcut tablolara dokunulmaz).
  Kontrol listesi ve etiketler K2'ye bırakıldı.
- Uç noktalar (`backend/tasks.py`, önek `/api/tasks`):
  `GET ""` (view=open|done|all, lead_id) · `GET /today` · `POST ""` · `GET/PATCH/DELETE /{id}` (DELETE = arşiv) ·
  `POST /{id}/complete` (tekrarlayansa sonraki kopyayı açar; ikinci tıklama kopya açmaz) · `POST /{id}/reopen`.
- Görünürlük: oluşturan + atanan. Atama yalnızca aynı kuruluşa; lead bağlantısı yalnızca kuruluşun lead'ine.
- Tekrarlama: daily, weekdays, weekly, monthly (ay sonu taşması kırpılır: 31 Ocak → 28 Şubat).
  Geciken görev tamamlanınca sonraki tarih bugüne sarar; geçmiş günler için yığın oluşmaz.
- Bugün: gecikmiş / bugün / yarın görevleri + CRM lead takipleri (bugün ve yarın) tek yanıtta.
- Sabah e-postası: "Yapılacakların (N, M gecikmiş)" bölümü; hata olursa bölüm atlanır, e-posta yine gider.
  Varsayılan kararlar (§11 cevaplanana kadar): kişisel görevi sahip görmez, atama ekip içinde serbest,
  tekrarlama K1'de var, bildirim yalnızca sabah e-postası.
- Testler: `backend/tests/test_tasks.py` (9 test).

### K1 arayüzü — yapılanlar (2026-12-07)

- Menüde **Görevler** (herkese açık; personel de kullanır). Açık / Tamamlanan sekmeleri; açık görevler
  Gecikmiş · Bugün · Yarın · Önümüzdeki 7 gün · Daha sonra · Tarihsiz gruplarında.
- **Bugün** ekranında "Yapılacaklarım": gecikmiş + bugünkü görevler, hızlı ekleme; üstteki cümle görevleri de sayar.
- **Müşteri detayında** Görevler sekmesi: o müşteriye bağlı görevler ve hızlı ekleme.
- Hızlı ekleme: yaz + Enter; tarih kısayolları Bugün / Yarın / Tarihsiz / tarih seç.
- Satır: yuvarlak tamamla kutusu (yüksek öncelikte kırmızı), başlığa tıklayınca satır içi düzenleme
  (not, tarih, saat, öncelik, tekrar, kaldır). Kod: `frontend/src/components/tasks/`.

### K2 panolar — yapılanlar (2026-12-07)

- Tablolar `boards`, `board_columns`; `tasks` tablosuna `board_id`, `column_id`, `position` eklendi
  (`migrate_auth.run_migrations`, yalnızca ek sütun; mevcut görevler panosuz kalır).
- Kurallar (kodda): kişisel pano yalnızca sahibine görünür (şirket sahibi dahil kimse göremez); ekip panosunu
  yalnızca şirket sahibi açar ve sütunlarını yönetir, kuruluştaki herkes görür, kart ekler, taşır ve atar.
  Ekip panosundaki kart kuruluştaki herkese görünür.
- "Bitti" sütunu = tamamlandı: karta bırakmak tamamlar, geri çekmek yeniden açar; listede tamamlanan kart
  panoda "Bitti"ye geçer. Tekrarlayan kartın sonraki kopyası aynı panonun ilk açık sütununa gelir.
- Pano silinmez, arşivlenir; kartları panosuz görev olarak Liste'de kalır. Sütun yalnızca boşsa silinir;
  yeni açık sütun "Bitti"nin önüne eklenir. Bitti sütununda son 30 kart gösterilir.
- Uç noktalar (`backend/boards.py`, önek `/api/boards`): liste, oluştur (varsayılan sütunlar Yapılacak /
  Yapılıyor / Bitti), detay (kartlar + üyeler), yeniden adlandır, arşivle, sütun ekle/değiştir/sil;
  `POST /api/tasks/{id}/move` (sütun + sıra).
- Arayüz: Görevler sayfasında sekmeler (Liste · panolar · + Yeni pano). Pano ekranı ekrana yayılır; kartlar
  sürükle-bırak ile taşınır (bırakılacak yer çizgiyle gösterilir), karta tıklayınca pencere açılır (tarih,
  öncelik, tekrar, atanan, sütun). Dokunmatik ekranda sürükleme yerine penceredeki "Sütun" seçimi kullanılır.
  Görevler sayfası Liste görünümünde de ekrana yayılır (sağda özet ve tekrarlayan işler).
- Testler: `backend/tests/test_tasks.py` (14 test; 5'i pano).

## 9. Riskler ve önlemler

| Risk | Önlem |
|---|---|
| Durum adları değişince rapor/asistan/ajan kırılır | `system_key` (§5.3); K3'e kadar durumlar sabit |
| Kapsam şişmesi (Trello'nun her şeyi) | Bu belgedeki kapsam dışı her şey yeni bir karar gerektirir |
| Görevler ile lead takipleri karışır | Bugün görünümünde ayrı simge; lead takibi lead'de, görev görevde kalır |
| Personel başkasının kişisel panosunu görür | Yetki kontrolü arka uçta; testle doğrulanır |
| Büyük listelerde yavaşlık | `organization_id`, `assignee_user_id`, `due_date` indeksleri; sayfalama |

## 10. Kapsam dışı (şimdilik)

Otomasyon kuralları ("kart şu sütuna gelince…"), dosya ekleri (lead eklerinde zaten var), zaman takibi,
Gantt, dış entegrasyonlar (Google Takvim vb.), herkese açık panolar.

## 11. Açık sorular (sahibin kararı)

1. **Kişisel panoyu şirket sahibi görebilsin mi?** (Öneri: hayır; ekip işleri ekip panosunda olur.)
2. **Sahip/personel kime görev atayabilir?** (Öneri: ekip panosunda herkes herkese; kişisel panoda atama yok.)
3. **Tekrarlayan görevler K1'de olsun mu?** (Öneri: evet, "günlük görev" isteğinin özü bu.)
4. **Bildirim:** yalnızca sabah e-postası mı, yoksa uygulama içi bildirim / günün belirli saatinde e-posta da mı?
5. **Bireysel hesaplar** (`account_type=individual`) ekip panosunu görmesin mi? (Öneri: görmesin, yalnız kişisel.)
6. **K1'e hemen başlayalım mı,** yoksa önce tasarım oturumundaki yeni görsel dil mi otursun? (Öneri: K1'in arka ucu
   şimdi, arayüzü yeni görsel dille.)
