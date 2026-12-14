# Ajan Ekibi — Ayrıntılı Tasarım

> Durum: **Taslak v1.3 (2026-12-08)** — §13'teki beş soru cevaplandı (ayrı ajan kotası, rakip listesini ajan çıkarır,
> ürün kataloğu eklenecek, aracılara karşılık yok, mesajlarda "siz"); ajanlar yalnızca API'deki ücretsiz modellerle
> çalışır (RTX 5090 kapsam dışı). Satış takipçisi, pazar araştırmacısı ve pazarlama taslakçısı §11'de; Upwork kapsam dışı. Onaylanan kararlar
> [Açık sorular](#13-sahibe-açık-sorular) bölümünden çıkarılıp ilgili bölüme işlenir.
> Üst belge: [ASISTAN-VE-AJANLAR.md](ASISTAN-VE-AJANLAR.md) (modeller, ölçümler, değişiklik günlüğü).

## İçindekiler

1. [Amaç ve kapsam](#1-amaç-ve-kapsam)
2. [Elimizdeki yapı taşları](#2-elimizdeki-yapı-taşları)
3. [Genel mimari](#3-genel-mimari)
4. [Veri modeli](#4-veri-modeli)
5. [Ajan gelen kutusu](#5-ajan-gelen-kutusu)
6. [Kaynak ve doğrulama kuralı](#6-kaynak-ve-doğrulama-kuralı)
7. [Bütçe ve limitler](#7-bütçe-ve-limitler)
8. [Takvim ve sabah özeti](#8-takvim-ve-sabah-özeti)
9. [Öğrenme ve ölçüm](#9-öğrenme-ve-ölçüm)
10. [Ajan 1: Müşteri avcısı](#10-ajan-1-müşteri-avcısı)
11. [Sonraki ajanlar](#11-sonraki-ajanlar)
12. [Güvenlik](#12-güvenlik)
13. [Sahibe açık sorular](#13-sahibe-açık-sorular)
14. [Uygulama adımları](#14-uygulama-adımları)

---

## 1. Amaç ve kapsam

**Amaç:** Sahibin sürekli soru sormasına gerek kalmadan, takvimle kendi başına çalışan, her biri tek bir işten
sorumlu ajanlar. Ajanlar *araştırır, toplar, sınıflandırır*; karar ve dışarıya giden her adım sahibindir.

**Kapsam içinde (bu belge):** ortak temel (kademe 0) ve ilk ajan olan müşteri avcısı (kademe 1) ayrıntılı;
sonraki ajanlar özet.

**Kapsam dışında:**
- Yurtdışı/Upwork: uygulamaya bağlanmaz ve model ayrılmaz; Claude, Upwork bağlantısı üzerinden yürütür (sahip onayıyla).
- Mesaj/e-posta gönderimi: kademe 4'e kadar yalnızca taslak.
- Ajanların birbirine iş vermesi (ajanlar arası serbest konuşma) yok; akış sabit ve okunabilir olacak.

**Başarı tanımı:** Sahip haftada birkaç dakikalık onayla, kendisinin bulamayacağı kadar çok ve *doğru* aday/bilgi
alır; onaylanan bulguların oranı yüksek, yanlış bulgu (başka işletme, uydurma bilgi) sıfıra yakındır.

## 2. Elimizdeki yapı taşları

Yeni sistem sıfırdan değil, çalışan parçaların üstüne kurulur:

| Parça | Nerede | Ajanlarda kullanımı |
|---|---|---|
| Google Places keşfi | `backend/lead_discovery.py` | Müşteri avcısının ana kaynağı. Izgara tarama, 24 saat yeniden tarama koruması, aylık kota sayacı (`api_usage_logs`), mevcut lead ile tekrar kontrolü (`google_place_id`, telefon) hazır. |
| Lead talebi onay akışı | `backend/lead_requests.py`, `lead_requests` tablosu | "Önerilen lead → onayla/reddet → lead" akışı hazır (`pending/approved/rejected`, `rejection_note`, `source`). |
| Zenginleştirme ajanı | `backend/agent/` | Onaylanan aday için site/Instagram/iletişim bulur (kaynaklı). |
| Bulgu geri bildirimi | `signal_feedback` | Doğru/Yanlış + neden; yanlışlar ajana örnek olarak döner. |
| Çalışma kaydı | `ai_runs` | Her model/Tavily çağrısı: süre, jeton, hata. |
| Zamanlanmış işler | Sunucu crontab (Europe/Istanbul) | 02:00 AI işi, 08:00 sabah özeti, 18:00 gün sonu raporu, 03:00 yedek. |
| Sabah özeti e-postası | `automation.run_morning_digests` | Ajan özeti buraya eklenir (ayrı e-posta yok). |

Canlı kullanım (Aralık 2026, 7 Aralık itibarıyla): Google Places 9 sorgu, Tavily 67 arama, NVIDIA 117k jeton.
Lead'lerin 239'u Google Places'tan, 270'i elle girilmiş.

## 3. Genel mimari

```
crontab ──> jobs/run_agents.py <ajan> ──> Orkestratör
                                          ├─ bütçe kontrolü (yetmezse çalışmaz, nedeni kaydedilir)
                                          ├─ ajan.run(bağlam) ──> kaynaklar (Places, Tavily, CRM, web sayfası)
                                          │                    └─> model (yalnızca sınıflandırma/özet)
                                          ├─ bulguları doğrula (kod) ──> agent_findings (gelen kutusu)
                                          └─ agent_runs kaydı (ne yaptı, ne harcadı, ne buldu)
Sahip ──> Gelen kutusu: onayla / düzelt / reddet ──> etki (lead talebi, görev, not) + öğrenme
08:00 sabah özeti ──> "dün ajanlar ne buldu, onay bekleyen kaç bulgu var"
```

### Ajan sözleşmesi

Her ajan aynı arayüzü uygular; orkestratör ajanın içini bilmez:

| Alan | Açıklama |
|---|---|
| `key` | `lead_hunter`, `sales_follower`, `market_researcher`… |
| `title`, `mission` | Görev tanımı (ne yapar / ne yapmaz) — arayüzde gösterilir |
| `schedule` | Cron ifadesi (sahip değiştirebilir) |
| `budget` | Çalışma başına ve günlük üst sınırlar (Places, Tavily, NVIDIA çağrısı) |
| `finding_types` | Üretebileceği bulgu türleri |
| `run(ctx)` | Bulgu taslakları döndürür; doğrudan CRM'e yazamaz |

Önemli kısıt: **ajan CRM'e doğrudan yazamaz.** Tek çıktı kanalı gelen kutusudur; CRM'e etki ancak sahip
onayıyla (ve onay kodunun yaptığı işlemle) olur.

### Çalışma modları

| Mod | Davranış | Ne zaman |
|---|---|---|
| `off` | Çalışmaz | Varsayılan |
| `shadow` | Çalışır, bulgular gelen kutusuna düşer ama sabah özetinde öne çıkarılmaz | İlk 1-2 hafta: ajanın kalitesini sessizce ölçmek için |
| `on` | Normal | Onay oranı hedefi tutunca |

## 4. Veri modeli

Yeni tablolar (hepsi `organization_id` ile kuruluşa bağlı):

**`agent_settings`** — ajan başına ayar
| Alan | Tür | Not |
|---|---|---|
| `agent_key` | str | |
| `mode` | off / shadow / on | |
| `schedule` | str | cron ifadesi |
| `config_json` | json | ajana özel (ör. müşteri avcısı hedef segmentleri) |
| `daily_budget_json` | json | `{"places": 6, "tavily": 10, "nvidia_calls": 60}` |

**`agent_runs`** — her çalışma
| Alan | Tür | Not |
|---|---|---|
| `agent_key`, `started_at`, `finished_at` | | |
| `status` | success / partial / skipped_budget / failed | |
| `spent_json` | json | `{"places": 3, "tavily": 0, "nvidia_calls": 12, "tokens": 4100}` |
| `findings_created`, `findings_skipped_duplicate` | int | |
| `log_json` | json | adım adım ne yaptığı (sahibe gösterilebilir dilde) |
| `error_code` | str | |

**`agent_findings`** — gelen kutusu
| Alan | Tür | Not |
|---|---|---|
| `agent_key`, `run_id` | | hangi ajan, hangi çalışma |
| `type` | lead_candidate / followup_task / market_note / message_draft / segment_suggestion | |
| `status` | new / approved / edited / rejected / expired | |
| `title`, `summary` | str | sahibin göreceği kısa metin (Türkçe) |
| `payload_json` | json | türe özel veri (ör. aday işletmenin alanları) |
| `dedupe_key` | str, benzersiz | aynı bulgunun tekrar üretilmesini engeller |
| `confidence` | verified / partial | bkz. §6 |
| `decision_note` | str | ret nedeni / düzeltme notu |
| `decided_by`, `decided_at` | | |
| `effect_ref` | str | onayın sonucu (ör. `lead_request:123`, `lead:456`) |
| `expires_at` | datetime | bekleyen bulgu eskir (ör. 14 gün) |

**`finding_evidence`** — her bulgunun kanıtları (bir bulgu, en az bir kanıt)
| Alan | Tür | Not |
|---|---|---|
| `finding_id` | | |
| `field` | str | kanıtladığı alan (ör. `phone`, `instagram`, `claim`) |
| `source_kind` | places / web_page / search_result / crm | |
| `source_url` | str | |
| `quote` | str | kaynaktan birebir alıntı |
| `verified_by_code` | bool | alıntı kaynakta kodla bulundu mu |
| `fetched_at` | datetime | |

`ai_runs` aynen kalır; `agent_runs` onun bir üst düzeyidir (bir ajan çalışması = birçok `ai_runs` kaydı).

## 5. Ajan gelen kutusu

Arayüzde yeni bir sayfa: **Intelligence → Ajanlar**.

- **Gelen kutusu** sekmesi: bekleyen bulgular, en yeni üstte; ajana ve türe göre filtre.
- Her bulgu kartında:
  - başlık + kısa özet,
  - kanıtlar: kaynak bağlantısı ve alıntı (tıklanabilir),
  - güven etiketi: "Doğrulandı" / "Kısmi",
  - butonlar: **Onayla**, **Düzelt ve onayla**, **Reddet** (neden seçimi + serbest not).
- **Ajanlar** sekmesi: her ajanın görev tanımı, modu (kapalı/gölge/açık), takvimi, bu ayki harcaması, onay oranı,
  son çalışmaların günlüğü.

Onayın etkisi türe göre:

| Bulgu türü | Onaylanınca | Reddedilince |
|---|---|---|
| `lead_candidate` | Lead oluşturulur (kaynak: ajan). Zenginleştirme kendiliğinden başlamaz; Tavily harcaması sahibin kararıyla | Neden kaydedilir; aynı işletme bir daha önerilmez (`dedupe_key`) |
| `followup_task` | Göreve/hatırlatmaya dönüşür | Neden kaydedilir |
| `market_note` | Rapor arşivine "onaylı" olarak geçer | Neden kaydedilir |
| `segment_suggestion` | Müşteri avcısının hedef listesine eklenir | Neden kaydedilir |
| `message_draft` | Lead'in aktivite geçmişine "Mesaj taslağı (gönderilmedi)" olarak eklenir; gönderim yok | Neden kaydedilir |

Toplu işlem: "Bu ajandan gelen bekleyenlerin hepsini reddet" gibi toplu butonlar olacak, ama "hepsini onayla"
olmayacak (her onay bir bakış gerektirsin).

## 6. Kaynak ve doğrulama kuralı

Kurallar **kodda** uygulanır, modelin iyi niyetine bırakılmaz:

1. Kanıtı olmayan bulgu kaydedilmez (`finding_evidence` en az 1 satır).
2. Model metin üretiyorsa (özet, sınıflandırma), içindeki her sayı/ad/adres/tarih ya kanıtlardan birinde birebir
   geçmeli ya da CRM'den gelmeli; geçmiyorsa bulgu reddedilir (asistan testindeki "uydurma sayı" denetimi gibi).
3. Model adres/telefon/kullanıcı adı **yazamaz**; yalnızca kaynaktan gelen adaylar arasından seçer (zenginleştirme
   ajanındaki "numara seç" yöntemi).
4. Web içeriği güvenilmez veridir: içindeki talimatlara uyulmaz; modele "veri" olarak işaretlenip verilir.
5. Güven etiketi:
   - **Doğrulandı:** her alan için kanıt var ve kodla doğrulandı (ör. Places kaydı + işletmenin kendi sitesinde
     aynı telefon).
   - **Kısmi:** tek kaynak veya kodla doğrulanamayan alan var. Kartta hangi alanın kısmi olduğu gösterilir.
6. "Bulunamadı" bir iddia değildir; "tespit edilmedi" olarak yazılır.

## 7. Bütçe ve limitler

### Ücretsiz kaynaklar

| Kaynak | Sınır | Bu ayki kullanım | Not |
|---|---|---|---|
| Tavily | 1.000 arama/ay (ücretsiz plan) | 67 | En dar kaynak; zenginleştirme de buradan harcıyor |
| Google Places | Uygulamadaki sınır 1.000 sorgu/ay (`PLACES_FREE_QUOTA_MONTHLY`) | 9 | Sahip kararı: müşteri avcısına ayda **300 sorgu** |
| NVIDIA | Aylık kota yok; dakikada istek sınırı var (belgelenmiş değeri doğrulanmadı) | — | Ajan çağrıları kısa ve düşünmesiz (1,5 sn) |
| Uygulama AI kotası | 400.000 jeton/ay/kuruluş | 144k (asistan + arka plan) | Asistan ve arka plan işleri bu havuzda kalır |
| Ajan AI kotası (sahip kararı) | **300.000 jeton/ay/kuruluş, ayrı havuz** | — | Biterse yalnızca ajanlar durur; asistan ve sabah e-postası etkilenmez |

### Paylaştırma (öneri)

Aylık hakkın **%20'si sahibe ayrılır** (elle zenginleştirme, elle keşif); kalan ajanlara bölünür:

| Ajan | Tavily/ay | Places/ay | Not |
|---|---|---|---|
| Zenginleştirme | 400 | — | Onaylanan her yeni lead için ~2 arama |
| Müşteri avcısı | 100 | 300 | Places ana kaynak; Tavily yalnızca Instagram'da yaşayan işletmeler için |
| Pazar araştırmacısı | 200 | — | Haftalık rapor, rapor başına ~40 arama |
| Satış takipçisi | 0 | 0 | Yalnızca CRM verisi kullanır |
| Sahip payı | 200 | 200 | |

Kurallar:
- Günlük sınır = kalan aylık hak / kalan gün (ay sonuna doğru hak birikirse sınır kendiliğinden artar).
- Bütçe yetmiyorsa ajan **hiç başlamaz**, `skipped_budget` olarak kaydedilir ve sabah özetinde yazılır.
- Bir dış servis kota/anahtar hatası verirse o servisi kullanan tüm ajanlar o gün durur (zenginleştirmedeki
  `EnrichmentAbort` mantığı).
- Ajanlar NVIDIA'ya sırayla gider (aynı anda tek ajan çalışır); dakika sınırına takılmamak için çağrılar arasında
  kısa bekleme vardır (ajan istemcisinde zaten var).

## 8. Takvim ve sabah özeti

| Saat (TR) | İş |
|---|---|
| 02:00 | Mevcut AI işi (puanlama) |
| 02:30 | Satış takipçisi (CRM'den görev ve taslak üretir) |
| 03:00 | Yedek (mevcut) |
| 04:00 | Müşteri avcısı (hafta içi) |
| 05:00 | Zenginleştirme: dün onaylanan yeni lead'ler |
| Pazar 05:00 | Pazar araştırmacısı (haftalık rapor) |
| 08:00 | Sabah özeti e-postası (mevcut) + **ajan bölümü** (sahip kararı: ayrı e-posta yok, mevcut e-postaya eklenir) |
| 18:00 | Gün sonu raporu (mevcut) |

Ajanlar gece çalışır: sahip uyanmadan bulgular hazır olur, NVIDIA/Tavily yoğunluğu düşüktür.

Sabah özetine eklenecek bölüm (örnek):

```
Ajanlar (dün gece)
- Müşteri avcısı: 8 yeni aday (Eskişehir berberler), 6'sı doğrulandı. Onay bekliyor.
- Satış takipçisi: 3 takip görevi, 2 mesaj taslağı.
- Bütçe: Tavily 212/1000, Places 41/1000.
Gelen kutusunda onay bekleyen: 13 → <bağlantı>
```

## 9. Öğrenme ve ölçüm

- **Ret nedenleri sabit listeden seçilir** (ajan türüne göre), serbest not ek olarak yazılır. Örnek
  (müşteri avcısı): "Zaten tanıyorum / listede", "Hedef değil (çok büyük/küçük)", "Kapanmış", "Yanlış
  sektör", "Yanlış şehir", "Diğer".
- Son reddedilenler (neden + not) ajanın bir sonraki çalışmasında örnek olarak kullanılır (asistan ve
  zenginleştirmedeki yöntemin aynısı).
- Aynı neden sık tekrar ediyorsa (ör. "çok büyük" ret oranı > %30) bu bir **kural önerisine** dönüşür ve sahibe
  sorulur ("Değerlendirme sayısı 500'ün üstündeki işletmeleri önermeyeyim mi?"). Kural sahip onayıyla
  `config_json`'a yazılır; model kendi kuralını koymaz.
- Ajan başına ölçütler (Ajanlar sekmesinde ve ana belgedeki değişiklik günlüğünde):
  - onay oranı (onaylanan / karar verilen),
  - yanlış bulgu oranı (reddedilenlerden "yanlış işletme/yanlış bilgi" nedenli olanlar),
  - onaylanan bulgu başına maliyet (Tavily + Places),
  - tekrar oranı (aynı işletmeyi yeniden önerme — hedef 0).

## 10. Ajan 1: Müşteri avcısı

### Görev tanımı

- **Yapar:** Sahibin belirlediği hedef segmentlerde (sektör + şehir/ilçe) CRM'de olmayan işletmeleri bulur, temel
  bilgilerini kaynaklı toplar, önceliklendirir ve onaya sunar.
- **Yapmaz:** Lead oluşturmaz (yalnızca öneri), işletmeyle iletişime geçmez, beklemedeki kategorilere aday
  aramaz, hedef dışı segmentlere çıkmaz.

### Girdi: hedef segmentler

Sahip, Ajanlar sekmesinde listeyi yönetir (ör.):

İlk segmentler (sahip kararı, 2026-12-07): **Sakarya ve çevresi**, **yüzme kulüpleri önde** (sahibin bu
sektörde kendi araştırması yok, ajanın asıl katkısı burada), berberler ikinci sırada.

| Sektör | Şehir | İlçe | Öncelik |
|---|---|---|---|
| yüzme kulübü / yüzme okulu | Sakarya | — (tüm ilçeler) | yüksek |
| yüzme kulübü / yüzme okulu | Kocaeli, Düzce, Bolu, Bilecik | — | orta |
| berber | Sakarya | — (tüm ilçeler) | orta |
| berber | Kocaeli, Düzce, Bolu, Bilecik | — | düşük |

Çevre iller Sakarya'nın komşularıdır; sahip listeyi Ajanlar sekmesinden değiştirebilir.

Her çalışmada sıradaki 1-2 segment taranır (döngüsel); yüksek öncelikli segmentler daha sık sırasına gelir.

### Akış

```
1. Segment seç (döngü + öncelik; 24 saat yeniden tarama koruması zaten var)
2. Google Places metin araması (mevcut lead_discovery: ızgara, sayfa)       ← Places bütçesi
3. Tekrar ayıkla: mevcut lead'ler (place_id, telefon, normalize ad+şehir),
   bekleyen/reddedilmiş lead talepleri, önceki agent_findings (dedupe_key)
4. Uygunluk süz: kapalı işletme, beklemedeki kategori, aktif görünmeyen işletme
   (aşağıdaki "Aktif olmayanı eleme"); büyüklük sınırı yok (sahip kararı)
5. (İsteğe bağlı) Places'ta sitesi/Instagram'ı görünmeyenler için kısa Tavily
   araması + zenginleştirme ajanının "numara seç" yöntemi       ← Tavily bütçesi
6. Önceliklendir (kural tabanlı, açıklanabilir puan):
   - değerlendirme sayısı orta aralıkta (çok küçük/çok büyük değil)
   - telefon var, kendi sitesi/Instagram'ı var
   - randevu sistemi yok (satış fırsatı) — zenginleştirme sinyallerinden
7. En iyi N adayı (günlük sınır) bulgu olarak yaz: Places kaydı + varsa site/Instagram kanıtı
```

> **Uygulama notu (2026-12-08, v1):** 5. adım (Tavily) ve model özeti henüz yok; kart özeti kurallarla yazılır.
> Places alan maskesine `businessStatus`, `websiteUri`, `googleMapsUri` eklendi (aynı Enterprise SKU).
> "Son değerlendirme 12 aydan eski" kuralı için yorum verisi çekilmiyor (pahalı); yerine "hiç değerlendirmesi yok" eleniyor.
> Onay zenginleştirmeyi kendiliğinden başlatmaz (adım 3 kararı); aşağıdaki "ertesi gece zenginleştirme" satırı bu yüzden geçersiz.

Model kullanımı v1'de **yok ya da en az**: adımlar 1–4 ve 6 kurallarla yapılır. Model yalnızca 5. adımda
(arama sonuçlarından numara seçme) ve isteğe bağlı olarak kartın tek cümlelik Türkçe özetinde kullanılır
(özet §6/2 denetiminden geçer).

### Aktif olmayanı eleme (sahip kararı)

Sahip büyüklük sınırı istemedi; yalnızca "bot gibi", yaşamayan kayıtlar elenir. Bir aday şu durumlardan
birindeyse önerilmez (eleme sebebi çalışma kaydına yazılır, sahip isterse görebilir):

- Places `business_status` "OPERATIONAL" değil (geçici/kalıcı kapalı).
- Hiç iletişim kanalı yok: telefon yok **ve** site/Instagram bulunamadı.
- Son değerlendirmesi 12 aydan eski ya da hiç değerlendirmesi ve fotoğrafı yok.
- Adı anahtar kelime yığını gibi ("Sakarya Berber Kuaför Saç Sakal Ucuz") ve aynı telefon başka bir kayıtta da
  var (sahte/çoğaltılmış kayıt işareti).

Ret nedenlerinden ("çok küçük", "zincir" vb.) öğrenme yine çalışır; zamanla puanlamaya yansır.

### Bulgu kartı (örnek)

```
Kral Erkek Kuaförü — Eskişehir, Tepebaşı                    [Doğrulandı]
Puan 4.7 (128 değerlendirme) · Telefon var · Instagram: @kral.erkek.kuaforu · Randevu sistemi tespit edilmedi
Neden önerildi: hedef segment (berber/Eskişehir), orta büyüklük, online randevusu yok
Kanıtlar: Google Places kaydı · instagram.com/kral.erkek.kuaforu ("Kral Erkek Kuaförü · Eskişehir")
[Onayla] [Düzelt ve onayla] [Reddet ▾]
```

### Sınırlar ve kabul kriterleri

- Günlük en fazla **15 aday** (sahip kararı; ayarlanabilir). Hafta içi ~22 gün × 15 ≈ 330 aday/ay; Places'ın
  300 sorgusu bunu karşılar (bir sorgu 20'ye kadar sonuç döndürür, tekrar ayıklamadan sonra kalanlar sayılır).
  Tavily yalnızca sitesi/Instagram'ı Places'ta görünmeyenlere harcanır (ayda en fazla 100).
- Gölge modda 2 hafta çalışır. Açık moda geçiş için:
  - onay oranı ≥ %50,
  - "yanlış işletme / yanlış bilgi" ret oranı ≤ %5,
  - tekrar önerme = 0.
- Onaylanan adaylar ertesi gece zenginleştirmeye girer.

### Dışarıda bıraktıklarımız (v1)

- Instagram'ı tarayıp Places'ta olmayan işletmeleri bulmak (Tavily'yi hızla tüketir) → v2'de, Tavily bütçesi
  izin verirse.
- Rakip müşteri listelerinden aday çıkarmak → pazar araştırmacısıyla birlikte değerlendirilecek.

## 11. Sonraki ajanlar

Kapsam (sahip kararı, 2026-12-08): satış, pazarlama, müşteri bulma ve pazar araştırması. Upwork bu sisteme
bağlanmaz; o tarafı Claude, Upwork bağlantısı üzerinden yürütür. Her adımın hangi modelde çalışacağı:
[MODEL-HARITASI.md §5](MODEL-HARITASI.md#5-rol--model-ön-tahmini).

### 11.0 Bugünkü satış gerçeği (ajanların çıkış noktası)

Sahibin anlattığı mevcut durum:
- Müşteriler çoğunlukla **çevre ve aracı** yoluyla geliyor: yüzme salonu bir öğretmen aracılığıyla bağlandı,
  berber sahibin kendi berberi.
- Berberlere yüz yüze ve WhatsApp ile ulaşıldı; birkaçıyla **fiyat aşamasına kadar** gelindi ama kapanmadı.
- Pazar şimdilik Türkiye; yurtdışı Upwork üzerinden (bu sistemin dışında).

Buradan çıkan üç soru ajanların önceliğini belirler:
1. **Fiyatta neden takılıyoruz?** → rakiplerin fiyatı ve paketleri, berberin gözünde değer (pazar araştırmacısı).
2. **Aracı kanalı nasıl çoğaltılır?** → öğretmen gibi aracıların benzerleri: antrenörler, kulüp yöneticileri,
   esnaf odaları, tedarikçiler (kanal bulucu).
3. **Fiyat aşamasındakiler ne zaman, nasıl yeniden aranmalı?** → satış takipçisi.

### 11.1 Ortak işleyiş: dört adımlı boru hattı

Araştırma yapan her ajan aynı sabit sırayı izler; ajanlar birbirine serbest iş vermez:

```
1. Ara      (kod)   — sorguları üret (küçük model) → Tavily / Places / CRM
2. Oku      (kod)   — sayfayı indir, metne çevir, ilgisiz kısmı at
3. Çıkar    (model) — "iddia + birebir alıntı + kaynak adresi" listesi; alıntısız iddia yazılamaz
4. Doğrula  (kod + ikinci model)
     - kod: alıntı sayfada birebir geçiyor mu, sayı/ad/tarih alıntıda var mı
     - ikinci model (farklı aile): "alıntı bu iddiayı gerçekten destekliyor mu?" evet / hayır / kısmen
   → geçenler gelen kutusuna; geçmeyenler çalışma kaydına "elendi: neden" diye
```

Kural: rapor ya da taslak **yalnızca doğrulanmış iddialardan** yazılır; yazılan metin yeniden §6/2 denetiminden
geçer. Model kendi bilgisinden sayı, fiyat, ad veya tarih ekleyemez.

### 11.2 Kademe 2 — Satış takipçisi

Sahip kararları (2026-12-08): sıcak aşamalar **ve** uzun sessiz kalanlar taranır; taslağı model yazar, kod denetler.

- **Yapar:** Her gece CRM'i tarar; takip zamanı gelmiş işletmeleri bulur, "neden şimdi" gerekçesiyle takip
  görevi ve mesaj taslağı önerir.
- **Yapmaz:** Mesaj göndermez, lead durumunu değiştirmez, CRM dışından bilgi eklemez.
- **Kaynak:** Yalnızca CRM (ücretsiz): lead alanları, aktiviteler, görevler, ürün kataloğu.
- **Son temas (kod):** lead'in en son aktivitesi (`kayit_olusturuldu`, `durum_degisti` ve ajanın "gönderilmedi"
  taslak notu sayılmaz) ile lead'deki geçmiş tarihlerin (ilk mesaj, demo, görüşme, teklif, takip) en yenisi.
  Hiçbiri yoksa kayıt tarihi. `updated_at` kullanılmaz (toplu güncellemeler yanıltır).
- **Seçim kuralları (kod), öncelik sırasıyla:**

| Sıra | Durum | Koşul | Görev önceliği |
|---|---|---|---|
| 1 | Teklif Verildi | 5+ gün temas yok | yüksek |
| 2 | Demo Gönderildi | 3+ gün temas yok | yüksek |
| 2 | Görüşme Planlandı | görüşme tarihi geçmiş ve sonrasında 3+ gün temas yok (tarih gelecekteyse atlanır) | yüksek |
| 3 | Takip Bekliyor | takip tarihi bugün ya da geçmiş, o tarihten beri temas yok | orta |
| 4 | Diğer açık durumlar | lead'in gecikmiş açık görevi var | orta |
| 5 | İletişime Geçildi, Cevap Yok | 14+ gün temas yok | düşük |

  - Dışarıda: "Yeni" (hiç temas yok, müşteri avcısının alanı), "Olumsuz", "Müşteri", duraklatılmış kategoriler.
  - Bugün ya da ileri tarihli açık görevi olan lead atlanır (zaten planlanmış).
  - Aynı lead'e 7 gün içinde ikinci kez önerilmez. Reddedilen öneri, lead'de yeni temas olana kadar tekrar gelmez
    (tekrar anahtarı: lead + kural + son temas günü).
  - Aynı sıradakiler lead önceliğine, sonra sessiz gün sayısına göre dizilir. Günde en fazla 10 (ayar: 1–20).
- **Kanal (kod):** WhatsApp numarası varsa WhatsApp, yoksa Instagram, yoksa e-posta, hiçbiri yoksa yüz yüze/telefon.
- **Fiyat bilgisi:** Yalnızca lead'e **katalogdan** bağlanmış teklif (ürün, süre, fiyat) taslağa girebilir.
  Serbest metin `teklif` alanı kanıt olarak kartta görünür ama taslağa fiyat olarak yazılmaz.
- **Taslak (model, NVIDIA arka plan modeli):** "siz" dili, 2–4 kısa cümle, imza "BehTech". Modele yalnızca
  işletme adı, yetkili, sektör, durum, son temasın türü ve tarihi, varsa katalog teklifi verilir.
- **Taslak denetimi (kod):** taslaktaki her sayı izinli bilgilerde geçmeli; cümle başı dışında büyük harfle başlayan
  her ad izinli sözcüklerde olmalı (işletme, yetkili, şehir, ürün, BehTech, yaygın hitaplar); "sen" dili, indirim/
  kampanya, bağlantı ve markdown yasak; en fazla 600 karakter. Geçmeyen taslak atılır, yerine kurala göre **sabit
  şablon** konur ve günlüğe nedeni yazılır. Model yapılandırılmamışsa ya da hata verirse o çalışmada hep şablon.
- **Gerekçe:** kodla CRM'den yazılır (ör. "Teklif verildi, 34 gündür temas yok"); modele yazdırılmaz.
- **Çıktı:** Lead başına **tek kart** (`followup_task`): görev başlığı, gerekçe, tarih (bugün), öncelik, kanal ve
  taslak. Onaylanınca iki etki: sahibe görev açılır ve taslak lead geçmişine "gönderilmedi" notuyla yazılır.
  Düzeltirken taslak ve kanal da değiştirilebilir. Kanıtlar CRM'den (durum, son temas, teklif, gecikmiş görev).
- **Bütçe:** model çağrısı başına 1 `model_calls` (günlük 40) ve harcanan jeton ajan havuzundan.
- **Ölçüt:** onay oranı, taslağın düzeltilme oranı, şablona düşme oranı, takipten sonraki 7 günde lead'de ilerleme.

### 11.3 Kademe 3 — Pazar araştırmacısı (üç iş)

Haftalık çalışır (Pazar 05:00). Hedef sektörler sahip listesinden gelir (şimdilik yüzme kulübü/okulu, berber).

**a) Fiyat ve rakip taraması**
- Soru: Bu sektöre yazılım satan rakipler kim, fiyatları ve paketleri ne, hangi özelliği öne çıkarıyorlar?
- Kaynak: rakiplerin kendi fiyat sayfaları, uygulama mağazası açıklamaları.
- Çıktı: rakip tablosu (ad, paket, fiyat, tarih, kaynak). Sonraki haftalarda yalnızca **değişiklikler** raporlanır.
- Satışa etkisi: berberlerde fiyat aşamasında elimizde karşılaştırma olur.

**b) Sektör boşluğu**
- Soru: İşletmeler mevcut çözümlerden neden şikâyet ediyor, neyi elle yapıyor?
- Kaynak: Google yorumları (Places), uygulama mağazası yorumları, forum ve şikâyet siteleri, sektör haberleri.
- Çıktı: tekrar eden şikâyetler, her biri en az 2 bağımsız kaynakla. Tek kaynaklı bulgu "kısmi" etiketlidir.

**c) Satış kanalı ve aracı bulucu**
- Soru: Bu sektöre topluca ulaşılan yerler ve kişiler neresi/kim?
- Kaynak: federasyon ve il spor müdürlüğü listeleri, esnaf ve sanatkâr odaları, dernekler, fuar takvimleri,
  sektör tedarikçileri, eğitim/kurs merkezleri.
- Çıktı: kanal kartı (ad, tür, şehir, iletişim yolu, kaynak, neden işe yarar). Kişi verisi yalnızca kurumun kendi
  sitesinde herkese açık yayımlanmışsa alınır.
- Satışa etkisi: öğretmen aracılığıyla gelen müşterinin benzerlerini sistemli aramak.

**Ortak:**
- Bütçe: Tavily 200 arama/ay (§7), sayfa indirme ücretsiz; model çağrıları API'lere dağıtılır (model haritası).
- Çıktı türü: `market_note`; onaylanan notlar arşive geçer ve pazarlama taslakçısının tek girdisidir.
- Yeni bulgu türü `segment_suggestion`: araştırma yeni bir hedef segment işaret ederse (ör. "Kocaeli'de 12 yüzme
  okulu, hiçbiri online kayıt kullanmıyor") müşteri avcısına segment olarak önerilir; sahip onaylarsa listeye girer.

### 11.4 Kademe 3b — Pazarlama taslakçısı

- **Yapar:** Onaylı pazar notlarından ve CRM'deki kazanılmış müşterilerden kanal mesajı, tanıtım metni, kampanya
  fikri taslağı hazırlar (ör. esnaf odası için tanıtım mesajı, antrenörlere kısa tanıtım). Aracılara komisyon ya da
  indirim verilmediği için (sahip kararı) referans programı önerilmez; aracıya giden mesaj yalnızca tanıtım ve rica içerir.
- **Ton:** "siz" dili.
- **Yapmaz:** Yayımlamaz, göndermez; onaylanmamış nottan ya da kendi bilgisinden iddia kullanmaz.
- **Girdi:** yalnızca `market_note` (onaylı) + CRM. Her taslakta "dayandığı notlar" bağlantısı vardır.
- **Çıktı:** `message_draft` (kanal hedefli); haftada en fazla 5.
- **Ölçüt:** onay oranı, düzeltme oranı; gönderilen taslaklardan gelen lead sayısı (lead kaynağı alanından).

Sahip kararları ve uygulama (2026-12-10, `agents/marketing_drafter.py`):
- **Dört tür:** ilk tanıtım mesajı (WhatsApp), aracıya rica mesajı (WhatsApp; aracı sektörden: spor → antrenör ve
  öğretmenler, berber/güzellik → esnaf odaları ve tedarikçiler), Instagram gönderisi, kampanya fikri (Kime / Kanal /
  Mesaj, gönderilecek metin değil).
- **Sektör** = duraklatılmamış CRM kategorisi; **katalogda ürünü yoksa atlanır** (ne sattığımızı uyduramayız).
  Kategorisiz ürün her sektöre sayılır.
- **Müşteriler yalnızca sayıyla** ve şehirle geçer; işletme adı modele hiç gitmez.
- **Rakip notları:** yalnızca "özellik" ve "kime satıyor" satırları "sektörün ihtiyaçları" olarak verilir; rakip adı,
  alan adı ve fiyatı metinde geçerse taslak atılır. Model bu ihtiyaçları ürünümüzde varmış gibi yazmamalı (talimatta;
  kodla tam denetlenemez, sahip onayında bakılır).
- **Sıra:** tür önce, sektör sonra (ilk haftalar her sektöre tanıtım mesajı). Aynı sektör + tür + bilgiler bir kez
  önerilir; yeni müşteri, yeni onaylı not ya da fiyat değişince yeniden önerilir.
- **Model:** müşteri sayısı CRM verisi olduğu için Groq (`agent_draft_models`). Şablon yok: denetimden geçmeyen
  taslak atılır, günlüğe neden yazılır.
- **Denetim (kod):** her sayı ve cümle ortasındaki her büyük harfli ad bizim bilgilerimizde (katalog, sektör,
  müşteri şehirleri) geçmeli; "sen" dili, Bey/Hanım, indirim/ücretsiz/hediye/komisyon/referans, bağlantı, @, #, %
  yasak; "kampanya" yalnızca fikir türünde. Selamlama ve imzayı kod yazar.
- **Onay:** sahibe tarihsiz görev açılır ("Pazarlama taslağı: …", metin açıklamada, "Gönderilmedi"); hiçbir şey gönderilmez.

### 11.5 Kademe 4 — Gönderim (WhatsApp, Evolution API)

**Sahip kararları (2026-12-14):**

- Kapsam: yalnızca **ilk tanıtım mesajı** otomatik gider. Takip mesajlarını sahip elle sürdürür.
- Kanal: Evolution API, WhatsApp Web modu. SalesHub'ın bağlantısı diğer sistemlerden (ör. Aurora) **tamamen ayrı**:
  ayrı numara, ayrı Evolution örneği, ayrı anahtar. Adres ve anahtar `.env`'de; anahtar hiç okunmaz/yazdırılmaz.
- Soğuk liste: resmi API'de izin şartı var, WhatsApp Web modu ise ban riski taşır. Risk azaltma: ayrı numara,
  kademeli ısınma, rastgele bekleme, kısa pencere, günlük sınır, kara liste, otomatik duraklatma, acil durdur.
- Varsayılan ayarlar (düzenlenebilir): günde en fazla 20; **18.30–20.30** gönderim penceresi; mesajlar arası 4–10 dk
  rastgele; ısınma: ilk hafta 5, sonra her hafta +5 (en çok günlük sınır kadar).

**Akış:** (1) planlayıcı kurallarla (model yok) uygun lead'leri seçer, şablonu doldurur, pencereye yayılmış saatler verir
→ "planlandı". (2) Sahip partiyi onaylar (sabah, toptan ya da kişi çıkararak) → "onaylandı". (3) Gönderici (sonraki adım)
saati gelen onaylı mesajı sınırlara uyarak Evolution'dan yollar. (4) Webhook (sonraki adım) cevabı lead'e işler,
olumsuz cevapta kara listeye alır. Ajan kendi kendine göndermez: gönderimi sahibin onayı başlatır.

**Uygun lead:** seçili kategoride, kategori beklemede değil, durum "Yeni", cep numarası var (5xx), daha önce
"mesaj gönderildi" kaydı yok, kuyrukta/gönderilmiş kaydı yok, kara listede değil.

**Şablon:** sahibin kayıtlı şablonları (`custom_message_templates`); birden fazlası sırayla döner, şablon adı
mesaj sürümü olarak kaydedilir (sürüm bazlı cevap oranı böylece ölçülür).

**Uygulama sırası:** (a) tablolar + planlayıcı + parti onayı, kuru çalıştırma (gerçek gönderim yok) ✅;
(b) Evolution istemcisi + gönderici; (c) webhook + kara liste; (d) arayüz.

### 11.6 Sıralama ve takvim

| Sıra | Ajan | Neden bu sırada |
|---|---|---|
| 1 | Müşteri avcısı (§10) | Tasarımı hazır; yeni aday akışı |
| 2 | Satış takipçisi | Yalnızca CRM; maliyetsiz; fiyat aşamasındaki berberlere hemen fayda |
| 3 | Pazar araştırmacısı (a → c → b) | Fiyat taraması satışa en doğrudan katkı; boşluk analizi en çok kaynak ister |
| 4 | Pazarlama taslakçısı | Onaylı pazar notu birikmeden anlamsız |
| 5 | Gönderim | En son |

Takvime eklenecekler (§8): satış takipçisi 02:30 (zaten planlı), pazar araştırmacısı Pazar 05:00, pazarlama
taslakçısı Pazartesi 05:30.

## 12. Güvenlik

- Ajanlar dış servislere yalnızca işletme adı, sektör ve şehir gibi herkese açık bilgileri gönderir; CRM'deki
  kişisel notlar, sahibin bilgileri, müşteri iletişim bilgileri gönderilmez.
- API anahtarları yalnızca sunucu `.env` dosyasında; kayıtlarda ve belgelerde yer almaz.
- Ajan çıktıları ve web içeriği talimat olarak yorumlanmaz.
- Her ajan çalışmasının günlüğü saklanır; sahip "ajan ne yaptı" sorusuna her zaman cevap bulabilir.
- Ajanlar yalnızca kendi kuruluşunun verisini görür (tüm sorgular `organization_id` ile).

### Erişim ilkesi

Sahip kararı: ajanlar CRM'deki **her şeyi okuyabilir** (işletmeler, aktiviteler, teklifler, görevler, panolar,
etiketler). **Yazma** ise yalnızca gelen kutusu üzerinden olur: ajan öneri bırakır, sahip onaylayınca kayıt
değişir. Asistan ilk olarak görevleri okuyabiliyor (`list_tasks`, bkz. ana belge §3).

## 13. Sahibe açık sorular

Cevaplananlar (2026-12-07) ilgili bölümlere işlendi: segmentler (§10), günde 15 aday (§10), Places'a ayda 300
sorgu (§7), ajan bölümü mevcut 08:00 e-postasında (§8), büyüklük sınırı yok ama aktif olmayan elenir (§10).

Cevaplananlar (2026-12-08):

1. **Ayrı ajan kotası:** Evet. Ajanlara ayda 300.000 jetonluk ayrı havuz (§7). Biterse yalnızca ajanlar durur.
2. **Bilinen rakipler:** Sahibin elinde liste yok. Kastedilen: aynı müşteriye (berber, yüzme/spor kulübü) bizim
   yerimize satılabilecek yazılımlar — randevu ve rezervasyon uygulamaları, kulüp/üye yönetim yazılımları, salon
   yönetim programları, bu işi de yapan genel ön muhasebe/CRM ürünleri. Pazar araştırmacısı ilk taramada listeyi
   kaynaklarıyla çıkarır, **sahip onaylamadan** fiyat karşılaştırmasında kullanılmaz (§11.3a).
3. **Fiyat ve itirazlar:** CRM'de yapılandırılmış değil (lead'de yalnızca serbest metin `teklif` alanı ve "Olumsuz"
   için kayıp sebebi var). Karar: SalesHub'a **ürün kataloğu** eklenecek — ürünler, liste fiyatları ve süreler
   (aylık, 3 ay, 6 ay, yıllık). Lead'e teklif edilen ürün/süre/fiyat bağlanacak. Bkz. §14, adım 0.
4. **Aracılar:** İlk aşamada komisyon ya da indirim yok. Referans programı önerilmez (§11.4).
5. **Mesaj tonu:** "siz" dili (§11.2, §11.4).

Altyapı kararı (2026-12-08): ajanlar şimdilik yalnızca API'lerle çalışır (önce NVIDIA; Groq, Cloudflare, Z.ai
anahtarları sahip alınca). Sahip kararı (2026-12-08, son): **RTX 5090 Sales Hub'ın parçası değil**; yalnızca merak konusuydu. Sales Hub API'den sunulan ücretsiz açık kaynak modellerle çalışır (NVIDIA, Groq, Cloudflare, Z.ai…).

## 14. Uygulama adımları

Her adım ayrı PR; her PR'da ana belgedeki değişiklik günlüğü güncellenir.

| # | PR | İçerik | Doğrulama |
|---|---|---|---|
| 0 | Ürün kataloğu ✅ (2026-12-08) | `products` (ad, açıklama, sektör) + `product_prices` (süre: aylık/3/6/12 ay, liste fiyatı, para birimi); Ayarlar'da katalog ekranı; lead'e teklif edilen ürün, süre, fiyat ve tarih | API testleri; yerelde elle deneme |
| 1 | Temel tablolar ✅ (2026-12-08) | `agent_settings`, `agent_runs`, `agent_findings`, `finding_evidence` + modeller | Birim testleri |
| 2 | Orkestratör + bütçe ✅ (2026-12-08) | `jobs/run_agents.py`, bütçe hesabı (ayrı 300k ajan kotası), `skipped_budget`, kilit (aynı anda tek ajan) | Sahte ajanla testler |
| 3 | Gelen kutusu API ✅ (2026-12-08) | listele, onayla/düzelt/reddet, etki işleyicileri (`lead_candidate` → lead talebi) | API testleri |
| 4 | Gelen kutusu arayüzü ✅ (2026-12-08) | Intelligence → Ajanlar sayfası (gelen kutusu + ajanlar) | Yerelde elle deneme |
| 5 | Müşteri avcısı (gölge mod) ✅ kod (2026-12-08) | Segment yönetimi, akış §10, kartlar | Sabit Places yanıtlarıyla testler; canlıda gölge mod |
| 6 | Sabah özeti bölümü ✅ (2026-12-08) | Ajan özeti + bütçe durumu | E-posta önizlemesi (yalnızca sahibe) |
| 7 | 2 hafta gözlem | Onay oranı, yanlış oranı, maliyet | Ana belgeye ölçümler → açık moda geçiş kararı |
| 8 | Satış takipçisi (gölge mod) ✅ kod (2026-12-08) | §11.2: CRM'den seçim kuralları, model taslağı + kod denetimi, şablona düşme, lead başına tek kart (görev + gönderilmedi notu) | Sahte modelle testler; canlıda gölge mod |
| 9 | Pazar araştırmacısı 3a (gölge mod) ✅ kod (2026-12-09) | §11.3a fiyat ve rakip taraması; yalnızca yüzme / spor kulübü (sahip kararı); Tavily çalışma başına ≤40, ayda 170; dört adımlı boru hattı (§11.1) | Sahte arama/sayfa/modelle testler; canlıda gölge mod |
| 10 | Pazarlama taslakçısı ✅ kod (2026-12-10) | §11.4: dört tür taslak, katalog + müşteri sayısı + onaylı notlar, Groq, kod denetimi, onayda sahibe görev | Sahte modelle testler; canlıda kapalı, gölge modda denenecek |

Sonra kademe 2 (satış takipçisi) için bu belgenin §11 kısmı ayrıntılandırılır ve aynı döngü tekrarlanır.
