# Model Haritası — Ajan Ordusu İçin Ücretsiz ve Kendi Sunucumuzdaki Modeller

> Durum: **Ön tahmin v0.2 (2026-12-08)** — kendi GPU: RTX 5090 32 GB; önce API; Upwork kapsam dışı. Rol ↔ model eşleştirmesi henüz ölçülmedi; her rol için
> [ölçüm yöntemi](ASISTAN-VE-AJANLAR.md#6-ölçüm-yöntemi) ile karşılaştırma yapılıp kesinleşecek.
> Üst belgeler: [ASISTAN-VE-AJANLAR.md](ASISTAN-VE-AJANLAR.md) (canlıdaki modeller ve ölçümler),
> [AJAN-EKIBI-TASARIM.md](AJAN-EKIBI-TASARIM.md) (gelen kutusu, bütçe, doğrulama kuralı).

## 1. Neden birden çok model

- **Limitleri çoğaltmak:** Her ücretsiz sağlayıcının kendi dakika/gün sınırı var. İşleri ajanlara ve
  sağlayıcılara bölersek toplam günlük hak, tek sağlayıcıdakinin birkaç katı olur.
- **İşe uygun model:** Sınıflandırma gibi kısa işler küçük ve hızlı modelde; rapor ve İngilizce yazı güçlü modelde.
- **Çapraz kontrol:** Bir modelin yazdığını *başka aileden* bir model denetler; aynı modelin kendi hatasını
  görmesi zordur. Bu, uydurma bilgiye karşı kodla yapılan kontrollere (tasarım §6) ek katmandır.
- **Yedek:** Bir sağlayıcı 429 (sınır) ya da kesinti verirse iş, aynı roldeki yedek modele geçer.
  Yedekler de ücretsizdir; OpenAI'a kendiliğinden geçiş yoktur (ana belge §1).

## 2. Veri kuralı: hangi veri nereye gidebilir

Bazı ücretsiz katmanlar gönderilen veriyi kendi modellerini geliştirmek için kaydediyor. Bu yüzden:

| Veri | Örnek | Gidebileceği yer |
|---|---|---|
| **Herkese açık** | Web arama sonuçları, işletmenin sitesi, sektör haberleri, rakip sayfaları | Her sağlayıcı (eğitime kullanan dahil: Gemini ücretsiz, NVIDIA deneme) |
| **CRM verisi** | Müşteri notları, teklif tutarları, görüşme geçmişi, telefonlar | Eğitime kullanmayan sağlayıcı (Groq, Cloudflare) ya da **kendi GPU sunucumuz** |

Not: Bugün asistan ve sabah e-postası CRM verisini NVIDIA'ya gönderiyor. NVIDIA'nın deneme koşulları
girdilerin kaydedilip ürün geliştirmede kullanılabileceğini söylüyor (kaynaklar çelişkili, bkz. §7).
Kendi GPU sunucumuz hazır olunca CRM verisi işleyen ajanların oraya taşınması önerilir.

## 3. Ücretsiz sağlayıcılar (Aralık 2026)

Limitler üçüncü taraf listelerinden derlendi ve sık değişiyor; kullanmadan önce sağlayıcının kendi panelinden
doğrulanmalı. ✅ = bizim tarafımızdan canlıda ölçüldü.

| Sağlayıcı | Limit (yaklaşık) | Kart | Veri eğitime | Öne çıkan ücretsiz modeller |
|---|---|---|---|---|
| **NVIDIA build** ✅ | 40 istek/dk; günlük ~10.000 istek (bir kaynak) | Hayır (telefon doğrulaması) | Kaydedilebilir (deneme koşulları) | Nemotron 3.5 Super ✅, Nemotron 3 Ultra ✅, Nemotron 3.5 Lightning, Nemotron 3.5 Bolt, DeepSeek V4.1 Flash, GLM-5.3 Flash, MiniMax M3.1 Flash, Gemma 4 31B, Step-5 preview, gpt-oss-20b |
| **Groq** | Model başına 30 istek/dk, 1.000 istek/gün, 200k jeton/gün | Hayır | Hayır | gpt-oss-120b, gpt-oss-20b, Qwen3.8 27B (çok hızlı) |
| **Google Gemini (AI Studio)** | Model başına; yalnızca panelde görünüyor | Hayır | **Evet** (AB/UK dışı) | Gemini 3.8 Flash, 3.6 Flash, 2.5 Flash/Flash-Lite — 1M jeton bağlam |
| **Cloudflare Workers AI** | 10.000 "neuron"/gün (jeton değil) | Hayır | Hayır | gpt-oss-120b, Llama 3.3 70B |
| **OpenRouter `:free`** | 20 istek/dk, 50/gün (bir kez 10$ yüklenirse 1.000/gün) | Hayır | Modele göre değişir | Dönen liste; denemeye yarar, ana kaynak olmaz |
| **SambaNova** | 20 istek/dk, 20 istek/gün | Hayır | Doğrulanmadı | gpt-oss-120b, DeepSeek V3.1, Gemma 4 31B |
| **Z.ai** | Panelde | Hayır | Hayır | GLM-4.7 Flash |

Artık ücretsiz olmayanlar (listelerde hâlâ geçebilir): Cerebras (30 günlük 5$ deneme, kart ister),
GitHub Models (kapandı), Mistral (ücretsiz katman kaldırıldı).

## 4. Kendi GPU sunucumuz (RTX 5090, 32 GB)

Sahip kararı (2026-12-08): Sales Hub ajanları **önce API** ile çalışır; kendi sunucu test ortamı, gizli veri
için yedek ve çok çağrı gerektiren işler (doğrulayıcı) içindir. Sınırı yok, veri dışarı çıkmaz.

32 GB'a sığan adaylar (bellek değerleri yaklaşık; kurulumda ölçülecek):

| Model | Biçim | Yaklaşık bellek | Neden aday |
|---|---|---|---|
| **Qwen3.6-35B-A3B** | 4-bit | ~20 GB | Uzmanlar karışımı (her adımda ~3B çalışır): hızlı; araç çağırmada güçlü, uzun bağlam |
| **Gemma 4 31B** | 4-bit | ~18–20 GB | Çok dilli; Türkçe taslak kalitesi için ilk aday |
| **Nemotron 3.5 Lightning 30B-A3B** | 4-bit / 8-bit | ~17 / ~31 GB | Canlıda kullandığımız Super ile aynı aile; davranışları benzer olur |
| **gpt-oss-20b** | kendi biçimi (MXFP4) | ~13 GB | Küçük, hızlı; yönlendirici ve sınıflandırma için |

Sığmayanlar: Nemotron 3.5 Super (120B), gpt-oss-120b, GLM-5, Kimi K2, DeepSeek V4 — bunlar API'den kullanılır.

Uyarılar:
- 4-bit altına inen sıkıştırma araç çağırmayı bozuyor; bağlam önbelleğini sıkıştırmak da araç çağırmayı
  zayıflatabiliyor.
- Uzun bağlam bellek ister: 32 GB'ta model + 32k civarı bağlam gerçekçi; Gemini'nin 1M bağlamı bunun yerini tutmaz.
- Lisanslar farklı; seçilen modelin lisansı kurulumdan önce okunmalı.
- Sunum için vLLM (OpenAI uyumlu uç nokta) önerilir; `llm_config`'e yeni bir `self_hosted` sağlayıcı olarak eklenir.
- Sunucuya dışarıdan erişim yalnızca anahtar ve IP kısıtıyla (açık uç nokta bırakılmaz).

## 5. Rol ↔ model ön tahmini

Kapsam: satış, pazarlama, müşteri bulma ve pazar araştırması. Upwork tarafı bu sisteme bağlanmaz (sahip kararı,
2026-12-08): ilan arama ve teklif işi Claude üzerinden Upwork bağlantısıyla yürür, ayrı model gerekmez.

"Ana" ilk denenecek model, "Yedek" ana model sınıra takılınca devreye giren. Her rolde **önce kod** çalışır
(arama, ayıklama, doğrulama); model yalnızca seçme, sınıflandırma, çıkarma, özetleme ve taslak yazma yapar.
Rollerin ayrıntılı iş tanımı: [AJAN-EKIBI-TASARIM.md §11](AJAN-EKIBI-TASARIM.md#11-sonraki-ajanlar).

| # | Ajan / adım | İş | Veri | Ana (API) | Yedek | Kendi GPU'da |
|---|---|---|---|---|---|---|
| 1 | Yönlendirici | Sorgu üretme, kısa sınıflandırma | Karışık | Nemotron 3.5 Bolt / Lightning (NVIDIA) | gpt-oss-20b (Groq) | gpt-oss-20b |
| 2 | Müşteri avcısı | Places sonuçlarından aday seçme, uygunluk | Açık | Nemotron 3.5 Super, düşünme kapalı (NVIDIA) ✅ | gpt-oss-120b (Groq) | Lightning |
| 3 | Zenginleştirme | Site/Instagram/telefon seçimi | Açık | Nemotron 3.5 Super, düşünme kapalı ✅ (canlıda) | gpt-oss-120b (Groq) | Lightning |
| 4 | Satış takipçisi | Kimi neden şimdi aramalı; takip görevi | **CRM** | gpt-oss-120b (Groq) | Nemotron 3.5 Super (NVIDIA)* | Qwen3.6-35B-A3B |
| 5 | Mesaj taslakçısı (TR) | WhatsApp/e-posta taslağı | **CRM** | Qwen3.8 27B (Groq) | gpt-oss-120b (Groq) | Gemma 4 31B |
| 6 | Pazar araştırması: okuma ve çıkarma | Sayfalardan alıntılı iddia çıkarma | Açık | Gemini Flash (1M bağlam) | DeepSeek V4.1 Flash (NVIDIA) | Qwen3.6-35B-A3B (kısa sayfalar) |
| 7 | Pazar araştırması: rapor | Onaylı iddialardan haftalık rapor | Açık | Nemotron 3 Ultra (NVIDIA) | Nemotron 3.5 Super, düşünme açık | — |
| 8 | Doğrulayıcı | Her iddiayı kaynağındaki alıntıyla karşılaştırır | Açık | GLM-5.3 Flash (NVIDIA) | Gemma 4 31B (NVIDIA) | **Gemma 4 31B** (çok çağrı → sınırsız yerde) |
| 9 | Pazarlama taslakçısı | Kanal mesajları, tanıtım metni, kampanya fikri | Açık + onaylı notlar | Nemotron 3.5 Super, düşünme açık | Gemini Flash | Gemma 4 31B |
| 10 | Gönderici (kademe 4) | Onaylı taslağı gönderir | **CRM** | Model yok — yalnızca kod | — | — |

\* NVIDIA yedek olarak CRM verisi alırsa §2'deki kayıt riski geçerli; kendi GPU hazır olunca yedek oraya geçer.

Doğrulayıcı, yazan modelden **farklı aile** olmalı (Gemini/DeepSeek yazar → GLM/Gemma denetler).

### Günlük kapasite (kabaca)

- NVIDIA'nın dakikada 40 istek sınırı tüm NVIDIA rolleri arasında paylaşılır; ajanlar sırayla çalışır (tasarım §7).
- Groq'ta her model ayrı sayılır: gpt-oss-120b, Qwen3.8 27B, gpt-oss-20b → 3 × 1.000 istek/gün.
- Gemini ayrı havuz (model başına sınır panelde).
- Kendi GPU sınırsız; doğrulayıcı gibi çok çağrı yapan iş oraya gidince API hakları rapor ve taslaklara kalır.

## 6. Sıradaki adımlar

1. Kendi GPU'ya vLLM ile Qwen3.6-35B-A3B ve Gemma 4 31B kurulup OpenAI uyumlu uç noktadan denenir
   (sunucuya erişim ve kurulum sahibin onayıyla).
2. Groq ve Gemini anahtarları alınır (sahip hesap açar; anahtarlar yalnızca sunucu `.env`'inde).
3. Her rol için küçük test seti (asistan testindeki gibi) → ana/yedek/kendi GPU adayları yarıştırılır; sonuç ana
   belgenin §8 bölümüne yazılır. Türkçe taslak için sahibin puanladığı 20 örnek.
4. `llm_config`'e rol bazlı sağlayıcı/model seçimi ve 429'da yedeğe geçiş eklenir (ayrı PR).

## 7. Kaynaklar ve doğrulama durumu

- NVIDIA ücretsiz model listesi ve 40 istek/dk + 10.000/gün: [awesome-free-ai-coding / NVIDIA NIM](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/) (2026-12-07 doğrulanmış).
  Başka kaynaklar günlük sınırı farklı veriyor; hesabın gerçek sınırı build.nvidia.com sağ üst menüsünde görünür.
- Groq, Cloudflare, SambaNova, Z.ai, Cerebras/GitHub/Mistral değişiklikleri: [Plugsky free LLM API limits](https://plugsky.com/free-llm-api) (2026-11-20 kontrol).
- Sağlayıcı karşılaştırması ve eğitim politikaları: [OpenRouter — Free LLM APIs compared](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/) (verisi Mart–Nisan 2026, kısmen eski).
- Kendi sunucu modelleri: [Best open-weight LLMs for agents (2026)](https://blog.sandbase.ai/open-weight-llms-for-agents-comparison-2026/),
  [Best local LLM for agents and tool calling](https://vdf.ai/blog/best-local-llm-for-agents-tool-calling/).
- Çelişkiler: NVIDIA'nın veriyi eğitime kullanıp kullanmadığı ve günlük sınırı kaynaklar arasında farklı;
  Groq'tan Llama modellerinin ücretsiz plandan çıkarıldığı (Ağustos 2026) bir kaynakta var, diğerinde yok.
