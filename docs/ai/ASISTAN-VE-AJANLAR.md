# Satış Asistanı ve Ajanlar — Teknik Belge

> Bu belge **yaşayan bir belgedir**: asistanda, ajanlarda, modellerde veya ayarlarda yapılan her değişiklik
> aynı PR içinde buraya işlenir. Özellikle "neyi değiştirdik → ne kazandık / ne kaybettik" bilgisi
> [Değişiklik günlüğü](#7-değişiklik-günlüğü-ve-etkisi) bölümünde ölçümüyle birlikte tutulur.
>
> Son güncelleme: 2026-12-29

## İçindekiler

1. [İlkeler](#1-ilkeler)
2. [Modeller ve sağlayıcılar](#2-modeller-ve-sağlayıcılar)
3. [Satış Asistanı](#3-satış-asistanı)
4. [Zenginleştirme ajanı](#4-zenginleştirme-ajanı)
5. [Ayarlar](#5-ayarlar)
6. [Ölçüm yöntemi](#6-ölçüm-yöntemi)
7. [Değişiklik günlüğü ve etkisi](#7-değişiklik-günlüğü-ve-etkisi)
8. [Model karşılaştırmaları](#8-model-karşılaştırmaları)
9. [Ajan ekibi yol haritası](#9-ajan-ekibi-yol-haritası)
10. [Açık işler](#10-açık-işler)

---

## 1. İlkeler

Bu sistem bir şirketin satış işini yürütüyor; hata payı en düşük seviyede olmalı.

- **Uydurma yok.** Model sayı, ad, adres, tutar *yazmaz*; bunlar ya CRM aracından ya da kaynağı olan bir
  web sayfasından gelir. Asistan rakamları araçla doğrular; ajan yalnızca gerçek arama sonuçlarından
  *numara* seçer, adres yazamaz.
- **Kaynaksız bilgi kaydedilmez.** Ajanın bulduğu her sinyal kaynak adresi ve sayfadan alıntı ile saklanır;
  alıntı sayfada kodla doğrulanır.
- **Dışarıya giden her şey onaylı.** Asistan salt okunurdur (kayıt değiştirmez, mesaj göndermez). Mesaj/e-posta
  gönderimi ileride açılacaksa önce taslak + sahip onayı ile.
- **Ücretsiz kaynaklar önce.** Rutin işler NVIDIA (ücretsiz) modellerinde; OpenAI (ücretli) yalnızca kritik işlerde.
- **Ölçmeden değiştirmeyiz.** Model/talimat/ayar değişiklikleri aynı test setiyle önce-sonra ölçülür
  (bkz. [Ölçüm yöntemi](#6-ölçüm-yöntemi)).
- **Sahipten öğrenme.** Asistan cevaplarında ve ajan bulgularında Doğru/Yanlış geri bildirimi var; yanlış
  bulunanlar düzeltmeleriyle modele örnek olarak geri verilir.

## 2. Modeller ve sağlayıcılar

| İş | Sağlayıcı | Model | Neden |
|---|---|---|---|
| Satış Asistanı (sohbet + araç çağırma) | NVIDIA (sahip arayüzden değiştirebilir) | **Nemotron 3.5 Super** (düşünme açık) | Ücretsiz; Ultra ile aynı doğruluk, yarı süre |
| Arka plan metinleri (günlük e-posta paragrafı, lead özeti, mesaj önerisi) | NVIDIA (`AI_BACKGROUND_PROVIDER`) | `NVIDIA_MODEL` | Ücretsiz |
| Zenginleştirme ajanı: aday seçimi | NVIDIA | `NVIDIA_MODEL` (düşünme kapalı) | Ücretsiz; düşünmeden daha güvenli ve 2,5 kat hızlı |
| Teşhis yorumu (DE-3, DE-5.1) | OpenAI (doğrudan API) | gpt-4o-mini | Kritik iş; yalnızca tıklayınca. Canlıda kapalı (`AI_OPENAI_ASSISTANT_ONLY`=true) |
| Web araması | Tavily | — | Ücretsiz plan: ayda 1.000 arama |

- Sağlayıcı seçimi: `PUT /api/ai/provider` (sahip arayüzdeki seçiciden). Seçim `app_settings` tablosunda
  saklanır; NVIDIA modeli ise `.env` içindeki `NVIDIA_MODEL` ile belirlenir ve **asistan, arka plan
  metinleri ve ajanın hepsini** etkiler.
- **OpenAI kendiliğinden devreye girmez.** OpenAI/Azure yalnızca açıkça seçilince kullanılır (arayüzdeki
  seçici ya da `.env`'ye bilerek yazılmış `AI_PROVIDER`). Seçilen sağlayıcının anahtarı yoksa ya da ayar
  okunamazsa OpenAI'a geçilmez: asistan "yapılandırılmamış" der, sabah e-postası yapay zekâ paragrafı
  olmadan gider. Arka plan metinleri (sabah e-postası dahil) her zaman NVIDIA'dadır.
- NVIDIA uç noktası OpenAI uyumludur (`https://integrate.api.nvidia.com/v1`); aynı OpenAI SDK'sı kullanılır.
- NVIDIA cevaplarında kalan hak/limit başlığı yok. Testlerde dakikada ~10 istekte hiç 429 alınmadı.
- Uygulamanın kendi aylık sınırı: `AI_MONTHLY_TOKEN_QUOTA` = 400.000 jeton (kuruluş başına).
  Aralık 2026 canlı kullanım (7 Aralık itibarıyla): NVIDIA 117k, OpenAI 27k jeton; Tavily 67 arama.

### Nemotron'a özgü ayarlar

Nemotron "düşünen" bir modeldir: cevaptan önce görünmez düşünme metni üretir ve bu metin `max_tokens`
bütçesinden harcanır.

| Ayar | Değer | Neden |
|---|---|---|
| Düşünme payı | Düşünme açık her NVIDIA çağrısına `+1500` jeton | Pay yokken kısa çağrılar (ajanın 200 jetonluk seçimi) hiç metin yazamadan kesiliyordu |
| Boş cevapta yeniden deneme | `finish_reason=length` ve metin/araç çağrısı yoksa **bir kez düşünmeden** yeniden sorulur | 3.5 Super günlük özet sorusunda 5.800+ karakter düşünüp boş dönüyordu (502) |
| Asistanda düşünme | `NVIDIA_ENABLE_THINKING=true` (varsayılan) | Kapalıyken asistan araç çağırmayı atlayıp cevap uyduruyor: 2 turda 4 ve 7 yanlış (açıkken 0) |
| Ajanda düşünme | `NVIDIA_AGENT_ENABLE_THINKING=false` (varsayılan) → `chat_template_kwargs.enable_thinking=false` | Kapalıyken 78/82 doğru, hiç yanlış işletme seçmedi; 3.9 sn → 1.5 sn |

## 3. Satış Asistanı

### Akış

```
Kullanıcı sorusu
  → sistem talimatı (SYSTEM_TOOLS, ~3.4k karakter)
    + "Bugün: YYYY-MM-DD (gün)" + dil tercihi
    + aktif işletme ipucu (önceki mesajlarda konuşulan lead)
    + CRM sözlüğü (kategoriler, durumlar, ilk 10 şehir; ≤1.500 karakter)
    + sahibin YANLIŞ bulduğu benzer önceki cevaplar (≤4 örnek, ≤1.400 karakter)
  → model araç çağırır (salt okunur CRM araçları) → araç sonuçları → model cevabı yazar
  → cevap temizleme (Markdown ve teknik terimler kaldırılır)
  → kullanıcıya akış (SSE) + PostgreSQL'e kayıt
```

İlgili dosyalar: `backend/ai/capabilities/chat_tools.py` (talimat, araç döngüsü), `chat_stream.py` (akış),
`chat.py` (bağlam), `backend/ai/crm_tools.py` ve `aggregate_tools.py` (araçlar), `reply_clean.py`,
`assistant_feedback.py`, `lead_match.py`.

### Araçlar (hepsi salt okunur, kuruluşa göre filtreli)

| Araç | Ne yapar |
|---|---|
| `search_leads` | Ad/şehir/kategori/durum ile arama. Boş sorgu + filtre = listeleme (`total` ile). Yazım hatalı adlarda yaklaşık eşleşme (`approximate_match`). Bilinmeyen kategoride geçerli kategorileri döner. |
| `get_lead`, `get_lead_offer`, `get_lead_activities` | Tek işletmenin kaydı, teklifi, aktiviteleri |
| `count_leads` | Sayım ve gruplama. "müşteri" gibi bir *durum* kategori diye verilirse durum olarak uygulanır. |
| `sales_summary` | Gelir. `business_name` ile tek işletme (bulunamazsa `no_match`, birden fazlaysa `ambiguous` + adaylar). Genel toplam tek işletme cevabına karışmaz. |
| `count_activities` | Tarih aralığında demo/mesaj/görüşme/teklif sayısı |
| `get_sales_metrics`, `get_followup_candidates`, `get_pending_offers` | Huni metrikleri, takip adayları, bekleyen teklifler |
| `get_daily_sales_brief` | "Bugün ne yapmalıyım?" özeti. Beklemedeki kategorilerde hiç ulaşılmamış kayıtları ve kapanmış kayıtları ("Olumsuz", "Müşteri") önermez; nedenleri Türkçe yazar. |
| `get_diagnoses`, `get_diagnosis` | Teşhis kayıtları |
| `list_tasks` | Görevler: açık, geciken, bugün, bu hafta, biten; işletmeye göre süzülebilir. Görünürlük görev sayfasıyla aynı: konuşan kişiye atanmış, onun açtığı ya da ekip panosundaki görevler (başkasının kişisel görevi gelmez). |

### Ad eşleştirme (`lead_match.py`)

- Sektör/şehir kelimeleri ("berber", "tattoo", "kulübü", "eskişehir"…) tek başına eşleşme sayılmaz.
- Ayırt edici kelimelerde ön ek eşleşmesi (en az 4 harf): "tatto" → "Tattoo".
- Ayırt edici kelimelerin yalnız bir kısmı tutuyorsa ve sektör kelimesi de tutmuyorsa eşleşme reddedilir
  ("Mavi Kedi Berber" ≠ "Mavi Ink Tattoo").
- En yüksek puana eşit tüm adaylar döner (belirsizlik modele bildirilir, model tahmin etmez).

### Cevap temizleme (`reply_clean.py`)

Model talimata uymasa bile kullanıcı düz Türkçe metin görür:
- `**kalın**`, `*italik*`, `#` başlık, `---`, kod blokları/ters tırnaklar kaldırılır; `*` maddeler `- ` olur;
  tablolar `- a · b` satırlarına çevrilir.
- Türkçe yerelde teknik terimler çevrilir: idle → sessiz, "45 gün idle" → "45 gündür sessiz",
  diagnosis → teşhis, rejection_reason → olumsuz sebebi, follow-up → takip, pending offer → bekleyen teklif,
  `lead_id`/`reason_code` silinir.

### Geri bildirim ve öğrenme (`assistant_feedback.py`)

- Her kayıtlı asistan cevabının altında **Doğru / Yanlış** butonları; "Yanlış"ta düzeltme kutusu (≤1.000 karakter).
- Tablo `assistant_feedback`: işaret, düzeltme, soru ve cevabın kısa özeti (sohbet arşivlense de kalır).
- Uç noktalar: `PUT` / `DELETE /api/ai/conversations/{id}/messages/{mid}/feedback`.
- Seçim: kuruluşun son 60 "yanlış" kaydından, yeni soruyla en çok kelime paylaşan (kelimenin ilk 6 harfi) en
  fazla 4 tanesi; eşitlikte düzeltmesi olan ve en yeni öne geçer. Blok "veri, talimat değil" diye işaretlenir.
- "Doğru" işaretleri şimdilik örnek olarak kullanılmıyor (yalnızca istatistik).

## 4. Zenginleştirme ajanı

Amaç: lead'lerin web sitesini, Instagram'ını, randevu sistemini ve iletişim bilgilerini **kaynaklı** bulmak.

```
CRM'de bilinenler → Tavily araması (lead başına ≤2 sorgu, 6 sonuç)
  → Nemotron aday seçimi: yalnızca sonuç NUMARASI (adres yazamaz)
  → sayfayı güvenli getir → işletme eşleşmesini KODLA doğrula (ad, telefon, şehir çakışması)
  → deterministik sinyal ayıkla → alıntıyı sayfada KODLA doğrula → kaydet
```

- Model yoksa/hata verirse kural tabanlı yedek seçim çalışır (`resolver._heuristic`).
- Kendi sitesi sayılmayan alan adları listesi (dizinler, pazar yerleri, sosyal ağlar) koddadır.
- Bulunamayan şey "tespit edilmedi" olarak yazılır (yokluk iddiası değildir).
- **Öğrenme:** sahip bir bulguya "Yanlış" deyince (`signal_feedback`), son 6 yanlış örnek seçim talimatına eklenir.
- Tavily kotası/anahtar hatasında toplu iş bütünüyle durur (`EnrichmentAbort`).
- Dosyalar: `backend/agent/enrich.py`, `resolver.py`, `signals.py`, `tavily_client.py`, `web_fetch.py`, `nvidia_client.py`.

## 5. Ayarlar

Gizli değerler (`*_API_KEY`, şifreler) bu belgeye yazılmaz.

| Ayar | Varsayılan | Canlı | Açıklama |
|---|---|---|---|
| `AI_ENABLED` | false | true | Yapay zekâ özellikleri |
| `AI_CHAT_ENABLED` | false | true | Satış Asistanı |
| `AI_DAILY_EMAIL` | false | true | Günlük e-posta paragrafı |
| `AI_MONTHLY_TOKEN_QUOTA` | 400000 | 400000 | Kuruluş başına aylık jeton sınırı |
| `AI_MAX_OUTPUT_TOKENS` | 600 | 600 | Cevap bütçesi (NVIDIA'da +1500 düşünme payı) |
| `AI_LLM_TIMEOUT_SEC` | 25 | — | NVIDIA için en az 60 sn kullanılır |
| `AI_PROVIDER` | nvidia (önceden openai) | — | Asistanın sağlayıcısı (arayüz seçimi önceliklidir) |
| `AI_BACKGROUND_PROVIDER` | nvidia | nvidia | Arka plan metinlerinin sağlayıcısı; NVIDIA yoksa OpenAI'a düşmez |
| `AI_OPENAI_ASSISTANT_ONLY` | true | (varsayılan) | OpenAI arka plan işlerinde ve teşhis yorumunda kullanılmaz |
| `OPENAI_CHAT_MODEL` | gpt-4o-mini | gpt-4o-mini | OpenAI modeli |
| `NVIDIA_MODEL` | nvidia/nemotron-3.5-super-vl-120b-a12b | (varsayılan) | Asistan + arka plan + ajan |
| `NVIDIA_ENABLE_THINKING` | true | (varsayılan) | Asistan ve arka plan metinleri; kapatma (bkz. §8) |
| `NVIDIA_AGENT_ENABLE_THINKING` | false | (varsayılan) | Zenginleştirme ajanı ve NVIDIA test ucu |
| `NVIDIA_TIMEOUT_SEC` / `NVIDIA_MAX_RETRIES` | 60 / 2 | — | Ajan istemcisi; 5xx/429'da üstel bekleme |

## 6. Ölçüm yöntemi

### Asistan testi (25 soru)

- Sorular: `backend/ai/eval/assistant_cases.py` — sayım, gelir, tek işletme, listeleme, aktivite sayımı,
  günlük iş, yetenek sınırı, tuzak (olmayan işletme) gibi gruplar. Beklenen değerler **CRM verisinden
  hesaplanır** (elle yazılmaz).
- Puan: `pass` (beklenen sayı/ad/ifade ve doğru araç var), `fail`, `review` (açık uçlu, gözle bakılır), `error`.
- Çalıştırma sunucuda, canlı verinin kopyası olan `behtech_crm_eval` veritabanında yapılır (test, `*_eval`
  dışındaki bir veritabanında çalışmayı reddeder):

```bash
cd /tmp/eval-backend   # sunucu backend'inin kopyası, .env içindeki DATABASE_URL behtech_crm_eval'e çevrilmiş
export DATABASE_URL="$(grep ^DATABASE_URL= .env | cut -d= -f2-)"
venv/bin/python -m ai.eval.run_assistant_eval \
  --providers nvidia:nvidia/nemotron-3-ultra-550b-a55b,nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b \
  --out /tmp/eval-out
```

  `nvidia:<model>` ile birden fazla NVIDIA modeli yan yana karşılaştırılabilir; çıktı HTML + JSON rapordur.

### Ajan eşleştirme testi (41 vaka)

- Tavily harcamadan, sunucuda kayıtlı gerçek arama sonuçlarından kurulur:
  - **own (28):** işletmenin kendi Instagram/sitesi + aynı şehir ve kategoriden 3 benzer işletmenin sonuçları
    → doğru hesap seçilmeli.
  - **none (13):** yalnızca benzer işletmelerin sonuçları → doğru cevap "hiçbiri".
- Her model 2 tur çalışır; hata türü önemlidir: "hiçbiri" demek (bulgu kaçar) güvenli, başka işletmenin
  hesabını seçmek (yanlış veri) tehlikelidir.

## 7. Değişiklik günlüğü ve etkisi

| Tarih | Değişiklik | Ölçülen etki |
|---|---|---|
| 2026-12-06 ([#24](https://github.com/behlulalar/behtech_saleshub/pull/24)) | Asistan test seti ve karşılaştırmalı rapor | İlk ölçüm: OpenAI 13 geçti / 7 kaldı, Ultra 15 / 4 |
| 2026-12-06 ([#25](https://github.com/behlulalar/behtech_saleshub/pull/25)) | Yazım hatalı ad eşleştirme, kategori listeleme, "müşteri" = durum, tek işletme geliri, `count_activities` | Ultra 15 → 17 geçti, kaldı 4 → 0; OpenAI 13 → 17, kaldı 7 → 1 |
| 2026-12-06 (#25) | Talimat 5.9k → 3.4k karakter; 5.000 karakterlik bağlam yerine kısa CRM sözlüğü | Jeton/soru: Ultra 13.8k → 7.7k, OpenAI 7.4k → 4.6k; Ultra ortalama 15.9 → 12.8 sn |
| 2026-12-06 (#25) | Cevap temizleme (Markdown + teknik terimler) | Kullanıcıya giden cevaplarda `**`, `#`, "idle", "diagnosis" kalmadı |
| 2026-12-06 (#25) | Ajan istemcisine +1500 düşünme payı | Ajanın 45 seçiminin tamamı boş dönüp yedeğe düşüyordu → model artık cevap veriyor |
| 2026-12-06 (#25) | Günlük özette beklemedeki kategorilerden hiç ulaşılmamış kayıtlar çıkarıldı | Öneriler gerçekten çalışılan kategorilere odaklandı |
| 2026-12-07 ([#26](https://github.com/behlulalar/behtech_saleshub/pull/26)) | Doğru/Yanlış geri bildirimi + düzeltmelerin talimata örnek olarak eklenmesi | Henüz ölçülmedi (veri birikmesi gerekiyor) |
| 2026-12-07 (#27) | Boş cevapta düşünmeden yeniden deneme | Super'in günlük özet hataları 4/50 → 0/25 |
| 2026-12-07 (#27) | Varsayılan model Ultra → **3.5 Super** | Asistan ort. 10.6 → 6.7 sn (doğruluk aynı, hata 0); ajan 8.6 → 1.5 sn |
| 2026-12-07 (#27) | Ajanda düşünme kapalı, asistanda açık (ayrı ayarlar) | Ajan: yanlış işletme seçimi 2/26 → 0/26 |
| 2026-12-07 | OpenAI'ın kendiliğinden devreye girmesine yol açan 4 durum kapatıldı: varsayılan `AI_PROVIDER` openai → nvidia; NVIDIA yoksa OpenAI/Azure'a sessiz geçiş kaldırıldı (asistan ve arka plan); ayar okunamayınca son seçim korunuyor; test aracının varsayılanı yalnızca NVIDIA | Ücretli API ancak sahip açıkça seçince çağrılır; sabah e-postası her zaman NVIDIA |
| 2026-12-07 | Arayüzde yer değişikliği: "Intelligence" menüsü kalktı. Sohbet, Neler aksıyor (teşhisler), Önerilen işler (aksiyonlar), Şirket özeti ve Araştırmacı (ajan) artık **Asistan** sayfasında sekme; "Yapay zekâ bağlantısı" (AI kullanımı) **Ayarlar** altında. Davranış değişmedi | Yalnızca menü ve başlıklar |
| 2026-12-07 | Bekleyen teklif ve günlük özet: durumu "Olumsuz" ya da "Müşteri" olan kayıtlar, teklif yazısı dursa da önerilmez | Reddeden işletmeler "bekleyen teklif" diye önerilmiyor; asistan test seti henüz yeniden çalıştırılmadı |
| 2026-12-07 | Asistana salt okunur `list_tasks` aracı; "bugün ne yapmalıyım" sorusunda kendi görevleri de söylenir | Henüz ölçülmedi; görev soruları test setine eklenecek |
| 2026-12-08 | Model haritası taslağı: ücretsiz sağlayıcılar (NVIDIA, Groq, Gemini, Cloudflare…), kendi GPU sunucusu adayları, 10 rol için ana/yedek model ön tahmini, "CRM verisi eğitime kullanan sağlayıcıya gitmez" kuralı | Henüz ölçülmedi; her rol için test seti kurulacak |
| 2026-12-08 | Model haritası v0.2: kendi GPU RTX 5090 32 GB (sığan modeller), önce API, Upwork kapsam dışı. Ajan tasarımı v1.2: satış takipçisi, pazar araştırmacısı (fiyat/rakip, boşluk, kanal/aracı), pazarlama taslakçısı; ortak "ara → oku → çıkar → doğrula" hattı | Henüz ölçülmedi; uygulama sırası müşteri avcısı → satış takipçisi → pazar araştırmacısı |
| 2026-12-08 | Model haritası v0.3: Gemini çıkarıldı (sahip kararı); Amazon Bedrock, DeepSeek, Z.ai, Qwen, Kimi, MiniMax, Cohere durumu; uydurma oranı bölümü; araştırma çıkarımı DeepSeek V4.1 Flash, doğrulayıcı yedeği Llama 3.3 70B. Orkestrasyon rehberi ve Jev değerlendirmesi (şimdilik kullanılmıyor) | Henüz ölçülmedi |
| 2026-12-08 | Sohbetteki model seçicide sağlayıcı adının yanında modelin tam adı yazıyor (ör. "NVIDIA Nemotron · nvidia/nemotron-3.5-super-vl-120b-a12b"); ad sunucudaki ayardan geliyor | Yalnızca görünüm |
| 2026-12-08 | Seçicide kısa ad: "Sağlayıcı · kısa model adı" (ör. "NVIDIA · Nemotron 3.5 Super", "OpenAI · GPT-4o mini"); tam kimlik fareyle üzerine gelince görünür. Kısa adlar `llm_config.MODEL_SHORT_NAMES`'te; bilinmeyen modelde kuruluş öneki atılır | Yalnızca görünüm |
| 2026-12-08 | Ajan tasarımı v1.3: sahip kararları — ajanlara ayrı 300k/ay kota, rakip listesini pazar araştırmacısı çıkarıp onaya sunar, ürün kataloğu (aylık/3/6/12 ay fiyatlar) uygulama adımı 0 oldu, aracılara karşılık yok, taslaklarda "siz" dili; ajanlar şimdilik yalnızca API ile (5090 sonra) | Henüz uygulanmadı |
| 2026-12-08 | Ürün kataloğu (ajan tasarımı §14, adım 0): Ayarlar → Ürünler ve fiyatlar (aylık / 3 / 6 / 12 ay liste fiyatı); lead detayında "Katalogdan teklif ver" — ürün, süre, fiyat (indirim girilebilir), tarih. Teklif fiyatı teklif anında saklanır; gelir raporundaki teklif toplamı bu fiyatı kullanır. Satış takipçisi taslakta fiyatı buradan alacak | Henüz ölçülmedi; katalog boşken taslaklar fiyat yazmaz |
| 2026-12-08 | Ajan ekibi adım 1 — ortak temel tablolar: `agent_settings` (mod, takvim, bütçe; varsayılan **kapalı**), `agent_runs`, `agent_findings` (gelen kutusu), `finding_evidence`. `agents/store.py`: kanıtsız bulgu kaydedilmez, alıntı kaynak metninde kodla aranır (Türkçe büyük/küçük harf ve boşluk farkı gözetilmez), aynı bulgu ikinci kez üretilmez, bekleyen bulgu 14 günde eskir | Henüz çalışan ajan yok |
| 2026-12-08 | Ajan ekibi adım 2 — orkestratör (`agents/orchestrator.py`): aynı anda tek ajan (dosya kilidi), bütçe yetmezse hiç başlamaz (`skipped_budget`), **ayrı 300k/ay ajan jeton havuzu** (`AGENT_MONTHLY_TOKEN_QUOTA`), kaynak başına günlük sınır (aylık hak kalan güne bölünür), dış servis hatasında o servisi kullanan ajanlar o gün durur, ajan hatası orkestratörü düşürmez. Takvim `agent_settings.schedule`; crontab 15 dakikada bir `run-agents.sh` | Ajanların hepsi kapalı; çalışan ajan yok |
| 2026-12-08 | Ajan ekibi adım 3 — gelen kutusu API'si (`/api/agents`, yalnızca sahip): ajan listesi (mod, takvim, bütçe, bu ayki harcama, 30 günlük onay oranı), ayar değiştirme, çalışma günlükleri, bulgular (kanıtlarıyla), onayla / düzelt ve onayla / reddet (neden zorunlu), ajandan bekleyenleri toplu reddet ("hepsini onayla" yok). Onay etkileri: aday işletme → lead (zenginleştirme kendiliğinden başlamaz, Tavily harcaması sahibin kararı), takip → görev, mesaj taslağı → aktivite geçmişine "gönderilmedi" notu, hedef önerisi → müşteri avcısı hedeflerine | Ekranı adım 4'te |
| 2026-12-08 | Ajan ekibi adım 4 — Asistan → **Ajanlar** sekmesi (yalnızca sahip). Gelen kutusu: her öneride tür, ajan, "Doğrulandı / Kısmi" işareti, kanıtlar (kaynak bağlantısı + alıntı), Onayla / Düzelt / Reddet (neden seçilir); bekleyen ve karar verilmiş filtreleri; ajan seçiliyken bekleyenleri toplu reddet. Ajanlar: aylık jeton kotası çubuğu, ajan başına Kapalı / Gölge / Açık, takvim düzenleme, bugünkü bütçe, onay oranı, son çalışma ve çalışma günlüğü. Henüz yazılmamış ajan açılamaz (API 400 döner) | Henüz yazılmış ajan yok; ekran boş gelen kutusuyla açılır |
| 2026-12-08 | Ajan ekibi adım 5 — **müşteri avcısı** (`agents/lead_hunter.py`), v1 yalnızca Google Places + kurallar (model ve Tavily yok). Sırası gelen 1–2 hedefi tarar (yüksek öncelik her gün, orta 2, düşük 4 günde bir; 24 saat yeniden tarama koruması elle keşifle ortak), CRM'deki lead'leri (yer kimliği, telefon, ad+şehir) ve bekleyen talepleri ayıklar, aktif görünmeyenleri eler (kapalı, telefonu ve sitesi yok, hiç değerlendirmesi yok, anahtar kelime yığını ad + çoğaltılmış telefon), açıklanabilir kural puanıyla günde en fazla 15 adayı gelen kutusuna yazar. Places sorgusu hem ajan bütçesinden hem genel Places sayacından düşer; anahtar/kota hatasında o gün durur. Ajanlar sekmesinde hedef listesi düzenlenir; onaylanan "hedef önerisi" de doğrulanıp listeye eklenir | Varsayılan **kapalı**; gölge moda sahip alır. Gerçek Places ile henüz çalışmadı |
| 2026-12-08 | Müşteri avcısı ilk canlı çalışma (gölge, yüzme kulübü / Sakarya): 5 Places sorgusu, 22 işletme, 2 elendi, 15 aday. Düzeltme: Places'ın "web sitesi" alanındaki Instagram adresi artık Instagram alanına `@kullaniciadi` olarak yazılıyor; bağlantılardaki izleme ekleri (utm, igshid…) atılıyor; yalnızca Instagram'ı olan işletme elenmiyor. Önceki bulgular onaylanırken de Instagram doğru alana geçiyor | 15 adayın 10'u aynı puanda; puanlama onay/ret verisiyle iyileştirilecek |
| 2026-12-08 | Ajan ekibi adım 6 — sabah e-postasına **ajan bölümü** (`agents/digest.py`, ayrı e-posta yok): son 24 saatte ajan başına ne yaptığı (yeni öneri sayısı ve türü, kaçı doğrulandı; çalışmadı / bütçe doldu / başarısız), onay bekleyen sayısı, bu ayki Places (genel ve ajan payı), Tavily (harcandıysa) ve ajan jetonu. Gölge moddaki ajan "(gölge mod, deneme)" notuyla tek satır; aday adları e-postaya dökülmez. Kapalı ve bekleyeni olmayan ajan yazılmaz. Bölüm salt okunur, hata verirse e-posta bölümsüz gider. Model çağrısı yok | Ek maliyet yok; örnek e-posta yalnızca sahibe, onayla |
| 2026-12-08 | Kademe 2 — **satış takipçisi** (`agents/sales_follower.py`). Yalnızca CRM. Kod seçer: teklif 5+ gün, demo ve geçmiş görüşme 3+ gün temassız, takip tarihi gelmiş, gecikmiş görevli, İletişime Geçildi / Cevap Yok 14+ gün temassız (Yeni, Olumsuz, Müşteri, duraklatılmış kategori ve ileri tarihli görevi olan dışarıda; 7 gün tekrar yok). Son temas aktivitelerden ve lead tarihlerinden; `durum_degisti`, kayıt ve ajan taslak notu sayılmaz. Gerekçe kodla yazılır. Taslağı arka plan modeli (NVIDIA) "siz" diliyle yazar; kod denetler (bilgide olmayan sayı/ad, "sen" dili, indirim/kampanya/bağlantı/markdown, 600 karakter) ve geçmezse sabit şablon koyar. Fiyat yalnızca katalogdan. Lead başına tek kart; onayda görev + "gönderilmedi" taslak notu. Günde en fazla 10; jeton ajan havuzundan | Varsayılan **kapalı**; gölge moda sahip alır. Gerçek modelle henüz çalışmadı |
| 2026-12-08 | Satış takipçisi canlıda ilk elle çalışma (gölge): 10 öneri, 9'unun taslağı Nemotron 3.5 Super (NVIDIA, düşünme açık), 1'i şablon; 14.051 jeton (öneri başına ~1.400; günde 10 öneriyle 300k aylık ajan kotası ~21 günde biter). Taslaklarda "ben/biz" karışık ve işletme adıyla selamlama görüldü. Ayrıca CRM verisi (işletme adı, yetkili, şehir, durum) NVIDIA'ya gitti; bu, model haritası §2 kuralına aykırıydı. Düzeltme: ajan model çağrıları için `agents/llm.py` (iş başına sıralı model listesi, CRM verisi yalnızca Groq'a); satış takipçisi taslağı **Groq · Qwen3.8 27B** (sahip seçimi; Groq'ta önizleme modeli), yedeği **Groq · gpt-oss-120b**, sonra sabit şablon. Talimata "biz" ağzı ve selamlama kuralı, denetime "ben" ağzı eklendi; "Sayın" serbest. Kartta taslağı yazan model görünür (`draft_model`). RTX 5090 Sales Hub'ın parçası değil (sahip kararı) | Groq anahtarı tanımlı değil: şimdilik taslaklar şablondan, NVIDIA'ya müşteri verisi gitmiyor |
| 2026-12-08 | Groq anahtarı eklendi; satış takipçisi taslağı canlıda Groq · Qwen3.8 27B ile ölçüldü (§8 "Satış takipçisi — mesaj taslağı"): taslak başına ~456 jeton (Nemotron'da ~1.405), 0,8 sn, 7'de 6'sı denetimden geçti; gpt-oss-120b 7'de 3. Ölçümde görülen uydurmalar için selamlamayı kod yazıyor; ürün iddiası, CRM'de olmayan teklif/demo, Bey/Hanım tahmini ve işletmenin ağzından yazma taslağı attırıyor (PR #61–#62) | Aylık tahmini harcama 300k ajan hakkının ~%46'sı (Nemotron'la %141 olurdu) |
| 2026-12-09 | Gelen kutusu düzeni (sahip isteği: tüm öneriler tek listede karışıktı): işe göre sekmeler — "Takip edilecekler", "Yeni adaylar", "Karar verilenler" — bekleyen sayılarıyla; açılışta bekleyeni olan ilk sekme. Her öneri tek satır (ad, neden ya da puan/yer, kanal) ve satırdan hızlı Onayla / Reddet (ret nedeni için kart açılır); tıklayınca kanıtlar, taslak ve Düzelt açılır. Karar verilen öneri bekleyen listesinden hemen kalkar. Öncelik "Yüksek/Orta/Düşük" yazılır | Yerelde masaüstü ve telefon genişliğinde denendi |
| 2026-12-09 | Ajan kartları okunaklı hale getirildi (sahip isteği: dört kartın yazıları ayırt edilemiyordu): normal yazıyla büyük ad (sahip isteğiyle ad başında simge yok) (küçük büyük harfli daktilo başlık kaldırıldı), renkli durum etiketi ("Çalışıyor" / "Deneme (gölge)" / "Kapalı"), rakamlar kutu içinde ve büyük. Henüz yazılmamış ajanlar soluk, tek satırlık "Henüz hazır değil" kartı. Ajan açıklamaları sadeleşti ("lead" gibi jargon kalktı) | Yerelde deneme verisiyle görüldü; ajan testleri geçti |
| 2026-12-09 | Asistan'daki "Şirket özeti" sekmesi tamamen kaldırıldı (sahip isteği): "Bugün önce ara (AI)" listesi, "Toplu skor güncelleme / Satış asistanı (sınırlı)" kutusu ve şirket özeti kartı. Şirket özeti kartı (`CompanyIntelligenceCard`) ileride ayrı bir yere taşınmak üzere dosyada duruyor; sunucu uçları ve gece 02:00 skor güncellemesi yerinde | `tsc` ve derleme temiz |
| 2026-12-09 | Asistan'dan "Neler aksıyor" (satış teşhisi) ve "Önerilen işler" (onaylı CRM değişiklikleri) sekmeleri kaldırıldı (sahip kararı: şu haliyle verimli değil). Sunucu kodu ve arayüz dosyaları duruyor; yeniden kurma fikri [YAPILACAKLAR.md](../YAPILACAKLAR.md) | `tsc` temiz |
| 2026-12-09 | Pazar araştırmacısı, ilk iş (fiyat ve rakip taraması) gölge modda (sahip kararı: yalnızca yüzme / spor kulübü sektörü, Tavily çalışma başına en fazla 40, ayda 170). Haftada bir (Pazar 05:00): sabit sorgularla Tavily → sosyal medya/haber/şikâyet siteleri elenir → site ve varsa fiyat sayfası okunur (ek arama yok) → gpt-oss-120b (Groq; yedek Nemotron, NVIDIA) "iddia + birebir alıntı" çıkarır → kod: alıntı sayfada mı, iddiadaki her sayı alıntıda mı, ürün/firma adı sayfada mı → Qwen3.8 27B (Groq) "alıntı iddiayı destekliyor mu" → yalnızca "evet"ler `market_note` olarak gelen kutusuna. Modellere CRM verisi gitmez. Aynı rakip aynı fiyatlarla yeniden önerilmez; fiyat değişirse yeni not gelir. Haftalık ajanların bütçesi artık güne bölünmez (`budget_per_run`) | Sahte arama/sayfa/modelle testler |
| 2026-12-09 | Pazar araştırmacısı kalite düzeltmeleri (ilk canlı çalışma: 8 notun 3'ü zayıftı; sahip onayıyla gölge moda alındı): model önce sayfa türünü seçer — "urun" (rakibin kendi ürünü) → "Rakip:" notu; "piyasa" (blog/rehber) → yalnızca fiyat aralıklarıyla "Piyasa fiyatları:" notu; "diger" (genel ajans, alakasız) → atlanır. Tutar içermeyen "fiyat" ("projeye özel") elenir. Aramalar yüzme kulübüne odaklandı; her aramadan en fazla 2 yeni site alınır, böylece 6 aramanın hepsi kullanılır | Sahte modelle testler; canlıda yeniden çalıştırıldı |
| 2026-12-09 | Pazar araştırmacısı: spor kulübü, yüzme kursu, spor okulu ve salonların kendi tanıtım sayfaları artık rakip sayılmaz ("diger"; ikinci canlı çalışmada bir yüzme kursu "Rakip" notu olmuştu) | Canlıda o sayfayla denendi |
| 2026-12-09 | Asistan'a "Rakipler" sekmesi (sahip isteği): onaylanan pazar notları bilgi kartı olarak burada saklanır — rakip başına tek kart (en yeni onay; eskiler "önceki kayıt" sayısı), fiyat, paketler, öne çıkardıkları, kime sattığı, web sitesi ve açılır kaynak alıntıları. Düzeltilerek onaylanan notta sahibin metni gösterilir. Blog/rehberden gelen "Piyasa fiyatları" ayrı bölümde. Sunucu değişmedi (mevcut `/agents/findings` ucu) | Yerelde deneme notlarıyla görüldü; `tsc` temiz |
| 2026-12-09 | Rakipler kartlarına "Kartı kaldır" (sahip isteği): onay sorulur; kart önceki kayıtlarıyla birlikte kalkar. Notlar silinmez, "reddedildi · Rakipler sekmesinden kaldırıldı" olur (Karar verilenler'de görünür); ajan aynı bilgiyi yeniden önermez, fiyat değişirse yeni not gelir. Uç: `POST /agents/findings/remove-archived` (yalnızca onaylı pazar notları, kuruluş içi) | Testler; yerelde ekranda denendi |
| 2026-12-09 | Toplu işlemler (sahip isteği): gelen kutusunda her öneri satırında seçim kutusu ve "Tümünü seç"; seçilenler toplu onaylanır ya da nedeniyle reddedilir (onay kutusu, onayda türe göre ne olacağı yazar). Biri olmazsa (ör. aday zaten müşteri listesinde) diğerleri sürer, olmayanlar nedeniyle listelenir ve listede kalır. Eski "Bu sekmedekilerin hepsini reddet" bağlantısı bunun yerine geçti. Rakipler'de "Seç" ile kartlar toplu kaldırılır. Uç: `POST /agents/findings/bulk` (en fazla 100) | Testler; yerelde ekranda denendi |
| 2026-12-09 | Müşteri avcısı "Şimdi tara" (sahip isteği): kayıtlı her hedefin yanında düğme; sıraya bakmadan yalnız o hedefi hemen tarar, adaylar gelen kutusuna düşer, sonuç satırın altında yazar. Mod kapalıysa da gölge gibi çalışır; günlük Places hakkından düşer (en fazla 5 sorgu). Son 24 saatte taranmış hedef yeniden taranmaz (aynı işletmeler gelir). Başka ajan çalışıyorsa "birazdan tekrar deneyin" der. Uç: `POST /agents/lead_hunter/scan`; ajan kilidi artık zamanlayıcı ve uygulama arasında paylaşılır (yalnız servis grubuna açık, 660) | Testler; yerelde taklit Places ile ekranda denendi |
| 2026-12-10 | "Şimdi tara" canlıda hata veriyordu: uygulama servisi yalnız kendi klasörüne yazabiliyor (`/tmp` salt okunur), kilit `/tmp`teydi. Ajan kilidi `backend/.agents.lock`a taşındı (zamanlayıcı da aynısını kullanır); kilit açılamazsa sahip anlaşılır mesaj görür | Testler; canlıda servis içinden denendi |
| 2026-12-10 | **Pazarlama taslakçısı** (kademe 3b) yazıldı: haftalık (Pazartesi 06:00), sektör başına dört tür taslak (ilk tanıtım, aracıya rica, Instagram gönderisi, kampanya fikri), haftada en fazla 5. Girdi: katalog (ürünü olmayan sektör atlanır), müşteri sayısı ve şehirleri (ad yok), onaylı pazar notlarının yalnızca özellik/hedef satırları (rakip adı ve fiyatı yok). Model Groq (`agent_draft_models`); kod denetimi: sayı, ad, rakip adı, "sen" dili, indirim/ücretsiz/bağlantı. Onayda sahibe tarihsiz görev açılır | Sahte modelle testler; canlıda henüz çalışmadı (kapalı) |
| 2026-12-10 | Müşteri avcısı 10 Aralık gecesi günlük hedefi atladı: dünkü 04:00 taraması 04:00:05'te, bugünkü 04:00:04'te başladı; "24 saat dolmadan yeniden tarama" kuralı 1 saniye farkla hedefi eledi. Zamanlanmış seçimde 24 saat ve öncelik aralığına 1 saat pay verildi (elle taramada kural aynı). Sırası gelmeyen her hedef için günlüğe neden yazılıyor ("son tarama 8 saat önce; yüksek öncelik her gün taranır") | Canlı çalışma günlüğünden bulundu; testler |
| 2026-12-10 | Panoda "Ajan bildirimleri" kutusu (sahip isteği; yalnız sahibe, bildirim yoksa görünmez): açık her ajan için planlanan saatte hiç çalışmadıysa (40 dk sonra), hata verdiyse, hak/kilit yüzünden atlandıysa ya da çalışıp yeni öneri çıkarmadıysa nedenleriyle tek satır. Uç: `GET /agents/alerts` | Testler; `tsc` ve derleme temiz |
| 2026-12-10 | Araştırmacı: lead kartında "Doğru" denen Instagram / telefon / WhatsApp / e-posta bulgusu lead'in boş alanına yazılır (sahip isteği). Kayıtta aynısı varsa "Kayıttaki … ile aynı" tiki; farklıysa değiştirilmez, "Kayıttakini bununla değiştir" düğmesi çıkar. İletişim bilgilerinde doğrulanan alanın yanında "doğrulandı" tiki. Web sitesi ve randevu sistemi için lead alanı yok, yazılmaz | Testler; `tsc` temiz |
| 2026-12-10 | Pazarlama taslakçısı ilk canlı çalışma (sahip onayıyla gölge mod; 4 Groq çağrısı, Berberler için 4 taslak; spor ve dövme katalogda ürün olmadığı için atlandı). Sorunlar ve düzeltme: ürün açıklamasından "uzantısı üzerinden dağıtım yapılmakta" yarım cümlesi taslağa girmişti → bağlantı ya da dağıtım bilgisi içeren cümle bütünüyle atılır, "SaaS ürünü" "uygulama" olur, teknik terim içeren taslak elenir. Taslaklar fiyat ağırlıklıydı → fiyat yalnız ilk tanıtım mesajına verilir. Kampanya fikri "Kanal: Not" ve tek fiyat cümlesiydi → kanal WhatsApp / Instagram / Telefon / Yüz yüze / E-posta'dan biri olmalı, mesaj en az 5 sözcük | Testler; sonraki çalışmada görülecek |
| 2026-12-14 | WhatsApp ilk mesaj gönderimi canlıya alındı (Evolution, kendi örneği); cevap yakalama webhook'u: cevap → mesaj "replied", lead "İletişime Geçildi", açık ret → "Olumsuz" | Arkadaş numarasıyla gerçek deneme: 1 mesaj ulaştı. Cevap yakalama gerçek veriyle doğrulanacak |
| 2026-12-14 | Mesaj hattı: parti her gün pencere başında kendiliğinden hazırlanır (cron `auto_plan`); "Otomatik onayla" ayarı (varsayılan kapalı) açılırsa onay da beklenmez | Kapalıyken sahip "Hepsini onayla" der; açıkken günlük sınır, ısınma ve 3 hata duraklaması yine geçerli |
| 2026-12-21 | Mesaj hattı: **otomatik yanıt ayrımı ve demo takibi** (`outreach/classify.py`, modelsiz). Karşılama mesajı / Meta AI yanıtı cevap sayılmaz ("Otomatik yanıt"), gerçek cevap beklenir (önceden ilk cevap otomatik yanıtsa sonraki "videoyu atın" hiç kaydedilmiyordu). Demo isteği → sahibe görev + çanda bildirim; "cevap yok" diye kapatılmış müşteri yeniden açılır. Telefondan video gidince müşteri "Demo Gönderildi" olur, görev kapanır. Satış takipçisi: demo hatırlatmasından 4 gün sonra hâlâ ses yoksa **kapatma önerisi** (`close_lead`), sebep "Demodan sonra dönmedi". Ret kalıpları daraltıldı ("bir daha anlatır mısınız", "gerek yok, fiyat verin" ret değil). WhatsApp'ta olmayan numara her gün yeniden denenmez; yarıda kalan gönderim ikinci kez planlanmaz; "Hanım" ünvanı korunur | Canlıdaki 12 cevap elle okundu: 10 otomatik (6–25 sn), 2 gerçek (en erken 153 sn); gerçek cevap oranı %18 değil ~%3. Geçersiz bir numara 7 gün üst üste hak harcamıştı. Telefondan gönderilen videonun yakalanması canlıda henüz görülmedi |
| 2026-12-21 | **Çalışana müşteri atama.** Sohbet asistanı, teşhis ve ajan uçları yalnız sahibe açık (`ai/deps.get_org_user` çalışana 403). Çalışan kendi müşterisinde mesaj önerisi ve özet isteyebilir (`get_ai_lead_context`, `check_lead_access`). Atanmış müşteri mesaj hattının partisine girmez, satış takipçisi onun için öneri üretmez; demo isteği görevi atanan çalışana düşer | `test_team.py`; model ya da talimat değişmedi, ölçüm gerekmedi |
| 2026-12-29 | Yeni sunucuda ajan zamanlayıcısı kuruldu, müşteri avcısı açıldı (berber: Düzce, Kocaeli, Bursa; 6 hedef). Mesaj hattı için iki yeni şablon: dert sorusu (A) ve kısa tanıtım (B); hat kapalı | Eski mesaj: 67 gönderim, 2 gerçek cevap (~%3). Yenilerin etkisi henüz ölçülmedi |

## 8. Model karşılaştırmaları

### Asistan — 25 soru (2026-12-06, ilk karşılaştırma)

| Model | Geçti | Kaldı | Gözden geçirilecek | Hata | Ort. süre | Jeton/soru |
|---|---|---|---|---|---|---|
| OpenAI gpt-4o-mini | 17 | 1 | 7 | 0 | 3.2 sn | 4.6k |
| Nemotron 3 Ultra | 17 | 0 | 8 | 0 | 12.8 sn | 7.7k |
| Nemotron 3.5 Super | 17 | 0 | 7 | 1 | 6.4 sn | 8.7k |
| Nemotron 3.5 Lightning | 14 | 1 | 8 | 2 | 12.5 sn | 9.3k |

- OpenAI hızlı ama ücretli; "hiç reddeden yok" sorusunu yanlış yorumladı.
- Lightning bir cevapta olmayan bir durum uydurdu → asistan için elendi.

### Asistan — Ultra ve 3.5 Super, 2 tur × 25 soru (2026-12-07)

| Model | Geçti | Gözden geçirilecek | Kaldı | Hata | Ort. süre | En uzun | Jeton/soru |
|---|---|---|---|---|---|---|---|
| Nemotron 3 Ultra | 31 | 16 | 3* | 0 | 10.6 sn | 31.0 sn | 8.0k |
| Nemotron 3.5 Super | 34 | 12 | 0 | 4** | 5.0 sn | 17.9 sn | 8.1k |

\* 2'si puanlama hatası (düzeltildi); 1 gerçek hata: Berberler'de 217 kayıt varken "20 kayıt" dedi (arama sınırını toplam sandı).
\*\* Hepsi "Bugün ne yapmalıyım?" sorularında: uzun düşünüp jeton sınırına takıldı → boş cevap. Yeniden deneme ile giderildi.

### Ajan eşleştirme — 41 vaka × 2 tur (2026-12-07)

| Model | Doğru | own | none | Yedeğe düşen | Ort. süre | En uzun |
|---|---|---|---|---|---|---|
| Nemotron 3 Ultra | 78/82 | 54/56 | 24/26 | 9 (NVIDIA hatası) | 8.6 sn | 35.0 sn |
| Nemotron 3.5 Super | 76/82 | 52/56 | 24/26 | 1 | 3.9 sn | 10.8 sn |

- Super'in kaçırdıkları: emin olmadığı 2 işletmede "hiçbiri" dedi (güvenli hata).
- Ultra'nın tehlikeli hatası: "Royal Berber Salonu" için başka bir berberin hesabını seçti, gerekçesi uydurma
  ("kral = Royal"). Ultra'nın 9 yedeğe düşüşünde kural tabanlı yedek doğru sonuç verdi; yani Ultra'nın
  doğrularının bir kısmı modelden değil yedekten geliyor.
- İki model de "Viva Stilist" için "Viva Erkek Kuaförü" hesabını seçti (doğru cevap belirsiz; aynı işletme olabilir).

### Super: düşünme açık/kapalı (2026-12-07, boş cevap düzeltmesiyle)

Asistan, 25 soru:

| Mod | Geçti | Kaldı | Gözden geçirilecek | Hata | Ort. süre | Jeton/soru |
|---|---|---|---|---|---|---|
| Düşünme açık + yeniden deneme | 17 | 0 | 8 | 0 | 6.7 sn | 8.8k |
| Düşünme kapalı (1. tur) | 14 | 4 | 7 | 0 | 2.2 sn | 6.3k |
| Düşünme kapalı (2. tur) | 12 | 7 | 6 | 0 | 2.8 sn | 5.8k |

Düşünme kapalıyken model araca bakmadan cevap veriyor: "28 lead'iniz var" (araç çağrılmadı), kayıtlı
Roof Tattoo için "bulamadım". **Karar: asistanda düşünme açık.**

Ajan eşleştirme, 41 vaka × 2 tur:

| Mod | Doğru | own | none | Ort. süre | En uzun |
|---|---|---|---|---|---|
| Düşünme açık | 76/82 | 52/56 | 24/26 | 3.9 sn | 10.8 sn |
| Düşünme kapalı | 78/82 | 52/56 | **26/26** | **1.5 sn** | 2.6 sn |

Düşünme kapalıyken başka işletmenin hesabını hiç seçmedi; kaçırdığı tek şey yine emin olmadığı 2 işletme.
**Karar: ajanda düşünme kapalı.**

### Satış takipçisi — mesaj taslağı (2026-12-08)

**Görev:** 140+ gündür sessiz kalan bir berbere "siz" diliyle, 2–4 cümlelik kısa bir hatırlatma mesajı yazmak.
Modele yalnızca işletme adı, sektör, şehir, yetkili, durum ve son temasın türü verilir. Ne sattığımız verilmez.

**Nasıl ölçtük:** Canlıda, gerçek müşterilerle. Nemotron'u ajanın ilk çalışmasında (10 kart) ölçtük. Groq
modellerini aynı 7 müşteride, kart oluşturmadan ve aynı talimatla yan yana çalıştırdık. "Denetimden geçti"
kod denetiminin sonucudur: bilgide olmayan ad, sayı ya da olay, ürün iddiası, "sen/ben" dili, cinsiyet tahmini
ve işletmenin ağzından yazma taslağı attırır.

**Jeton:** Modelin okuduğu ve yazdığı metnin miktarı. Ajanların aylık hakkı 300.000 jeton; harcama buna sayılır.

| | Nemotron 3.5 Super | **Qwen3.8 27B** ✅ seçildi | gpt-oss-120b (yedek) |
|---|---|---|---|
| Sağlayıcı | NVIDIA | Groq | Groq |
| Taslak başına jeton | ~1.405 (düşünme açık) | **~456** | ~523 |
| Taslak başına süre | ölçülmedi | 0,8 sn (en uzun 2,1) | 0,6 sn (en uzun 1,0) |
| Denetimden geçen | 9/10 (eski, gevşek denetimle) | **6/7** | 3/7 |
| Görülen sorunlar | "ben/biz" karışık, işletme adıyla selamlama, "Sayın" | 1/7 cinsiyet tahmini ("Berkan Bey") | 2/7 cinsiyet tahmini, 2/7 işletmenin ağzından yazma ("… Kuaförü olarak"), bir kez işletme adını bozdu |
| Türkçe | Düzgün ama kalıp | En doğal | Düzgün, biraz resmî |
| Müşteri verisi | Kaydedilebilir → **CRM için kullanılmaz** | Kaydedilmez | Kaydedilmez |
| Groq'ta durum | — | Önizleme (kaldırılabilir) | Kalıcı |

**Ayda ne kadar harcar?** Günde en fazla 10 taslak → ayda 300 taslak (denetimde atılan taslağın jetonu da sayılır):

| Model | Aylık jeton | 300.000'lik ajan hakkının | Sonuç |
|---|---|---|---|
| Nemotron 3.5 Super | ~421.500 | %141 | Hak ayın ~21'inde biter, ajanlar durur |
| **Qwen3.8 27B** | ~136.800 | **%46** | Rahat yeter; kalan hak diğer ajanlara |
| gpt-oss-120b | ~156.900 | %52 | Yeter |

Groq'un kendi sınırı model başına günde 200.000 jeton ve 1.000 istek; günde 10 taslak bunun ~%2'si.

**Ölçümden çıkan düzeltmeler (PR #60–#62):**

| Görülen | Düzeltme |
|---|---|
| İşletme adıyla selamlama ("Merhaba Togi Erkek Kuaförü") | Selamlamayı kod yazar: yetkili adı varsa "Merhaba Ahmet,", yoksa "Merhaba," |
| Uydurma ürün ("dijital tanıtım çözümlerimiz") | Ürün hiç anılmaz (sahip kararı); "çözüm, yazılım, uygulama, dijital, sistem…" geçen taslak atılır |
| Teklif verilmemiş müşteriye "gönderdiğimiz teklif" | Teklif/demo ancak durum, son temas ya da katalog teklifinde geçiyorsa yazılabilir |
| "Berkan Bey", "Enes Bey" | Bey/Hanım geçen taslak atılır |
| "… Kuaförü olarak size ulaşmak istedik" | İşletmenin ağzından yazılmış taslak atılır |
| "isterim / istedim" ile "dileriz" karışık | Talimatta "biz" ağzı; "ben" ağzı geçen taslak atılır |

Atılan taslağın yerine sabit şablon konur; kart yine gelir, kartta "Taslağı yazan" satırı boş kalır.

**Karar:** Taslağı **Qwen3.8 27B** yazar (en az jeton, en doğal Türkçe, en az atılan), olmazsa **gpt-oss-120b**,
o da olmazsa sabit şablon. Müşteri verisi NVIDIA'ya gitmez. Qwen Groq'tan kaldırılırsa yedek kendiliğinden devreye
girer. Örneklem küçük (7–10 taslak); 2 haftalık gölge dönemde onay ve düzeltme oranıyla yeniden bakılacak.

### Sonuç

- Asistan ve ajan: **Nemotron 3.5 Super** (Ultra'dan hızlı, doğruluk aynı ya da daha güvenli).
- Ultra: gerekirse `NVIDIA_MODEL` ile geri alınabilir.
- OpenAI: yalnızca kritik işler (teşhis yorumu) ve sahip isterse asistan.

## 9. Ajan ekibi yol haritası

Ayrıntılı tasarım: [AJAN-EKIBI-TASARIM.md](AJAN-EKIBI-TASARIM.md) (veri modeli, gelen kutusu, bütçe, takvim, müşteri avcısı).
Model seçimi: [MODEL-HARITASI.md](MODEL-HARITASI.md) (ücretsiz sağlayıcılar, kendi GPU sunucusu, rol ↔ model ön tahmini).
Ajan ve orkestrasyon kavramları, Jev değerlendirmesi: [AJAN-ORKESTRASYON-REHBERI.md](AJAN-ORKESTRASYON-REHBERI.md).

Hedef: sahibin sürekli soru sormasına gerek kalmadan, takvimle **kendi başına çalışan**, her biri tek bir işten
sorumlu ajanlar. Acele yok; her kademe oturduktan sonra sıradakine geçilir.

### Ortak kurallar (her ajan için)

- Ajan "düşünen" değil "araştıran ve toplayan" ajandır: model kendi bilgisinden yazmaz, yalnızca bulunan
  kaynakları sınıflandırır/özetler.
- Her bulgu: kaynak adresi + alıntı + hangi ajanın hangi çalışmada bulduğu.
- Her ajanın görev tanımı yazılı: ne yapar, ne yapmaz, hangi kaynakları kullanır, başarı ölçütü.
- Her ajanın günlük bütçesi (Tavily arama, NVIDIA çağrısı); aşılınca durur ve haber verir.
- Rutin işler hızlı modelde (Super); rapor özetleri güçlü modelde; OpenAI yalnızca kritik işlerde.

### Kademeler

Müşteri avcısının ilk ayarları (sahip kararı, 2026-12-07): Sakarya ve çevresi, yüzme kulüpleri önde, berberler
ikinci; günde 15 aday; Places'a ayda 300 sorgu; büyüklük sınırı yok, aktif görünmeyen işletmeler elenir; özet
mevcut 08:00 e-postasına eklenir.

| Kademe | Ajan | Alanı | Durum |
|---|---|---|---|
| 0 | Ortak temel | Ürün kataloğu (fiyat ve süreler), ajan gelen kutusu (onay/düzelt/reddet), kaynak kuralı, ayrı 300k ajan kotası, çalışma kaydı, geri bildirimden öğrenme | Tasarlandı, sırada |
| — | Zenginleştirme ajanı | Lead'lerin sitesi, Instagram'ı, iletişim bilgileri | **Çalışıyor** |
| 1 | Müşteri avcısı | Hedef sektör/şehirde aday işletme bulur → "önerilen lead" olarak onaya sunar | Sırada |
| 2 | Satış takipçisi | Takip zamanı gelenler (önce fiyat aşamasında kalanlar), bekleyen teklifler, mesaj taslakları | Ayrıntılandı |
| 3 | Pazar araştırmacısı | Fiyat/rakip taraması, sektör boşluğu, satış kanalı ve aracı bulucu; haftalık kaynaklı rapor | Ayrıntılandı |
| 3b | Pazarlama taslakçısı | Onaylı pazar notlarından kanal mesajı, tanıtım metni, kampanya fikri | Kod yazıldı (kapalı) |
| 4 | Gönderim | Onaylı taslakları WhatsApp/e-posta ile gönderir | En son |

### Yurtdışı (Upwork)

Uygulamaya bağlanmayacak ve ayrı model kullanılmayacak (sahip kararı, 2026-12-08); Claude, Upwork bağlantısı üzerinden ilan arama, uygun ilan seçme, teklif taslağı
ve takip işini yürütür. Teklif gönderme, mesaj atma, teklif kabulü gibi dışarıya giden her adım sahibin açık
onayıyla yapılır.

## 10. Açık işler

- [x] 3.5 Super'e geçiş ve düşünme ayarları (2026-12-07)
- [x] Günlük özet bekleyen teklifi olan "Olumsuz" lead'leri öneriyordu — kapanmış durumlar elendi (2026-12-07)
- [ ] `search_leads` sonuç sınırı (20) modele "toplam" gibi görünmesin
- [ ] Geri bildirim birikince: örneklerin asistan doğruluğuna etkisini ölç
- [x] Ajan ekibi ayrıntılı tasarım taslağı (2026-12-07); müşteri avcısı kararları netleşti; §13'teki sorular 2026-12-08'de cevaplandı (ayrı 300k ajan kotası, "siz" dili, aracılara karşılık yok)
- [ ] Aylık AI kotası (400k) yetmezse artırma
- [ ] Teşhis yorumu (OpenAI) canlıda kapalı: kritik iş olarak açılsın mı, sahibin kararı bekleniyor
- [x] Asistana salt okunur `list_tasks` aracı (2026-12-07)
- [ ] Sabah e-postasına görev bölümü — bkz. [Çalışma alanı tasarımı](../tasarim/CALISMA-ALANI-VE-KISISELLESTIRME.md) §7
- [ ] Model haritası: rol başına ana/yedek model ölçümü; kendi GPU sunucusu bilgileri — bkz. [MODEL-HARITASI.md](MODEL-HARITASI.md) §6
- [ ] Asistan test setine görev soruları ("bugün hangi görevlerim var", "geciken görevler")
