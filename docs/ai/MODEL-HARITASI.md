# Model Haritası — Ajan Ordusu İçin Ücretsiz ve Kendi Sunucumuzdaki Modeller

> Durum: **Ön tahmin v0.1 (2026-12-08).** Rol ↔ model eşleştirmesi henüz ölçülmedi; her rol için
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
| **Herkese açık** | Web arama sonuçları, işletmenin sitesi, Upwork ilan metni, sektör haberleri | Her sağlayıcı (eğitime kullanan dahil: Gemini ücretsiz, NVIDIA deneme) |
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

## 4. Kendi GPU sunucumuz

Sınırı yok, veri dışarı çıkmaz; CRM verisi işleyen ajanlar için en güvenli yer. Hangi modelin sığacağı GPU
belleğine bağlı (sunucunun GPU türü ve belleği henüz bilinmiyor):

| GPU belleği | Adaylar (açık ağırlıklı) | Not |
|---|---|---|
| 24–48 GB | Qwen3.6-35B-A3B, Qwen3.8 27B, Gemma 4 31B (4-bit) | Araç çağırmada iyi; Gemma Türkçe dahil çok dilli |
| 80 GB (tek büyük kart) | gpt-oss-120b, **Nemotron 3.5 Super 120B** (4-bit) | Super'i kendimiz çalıştırırsak asistan aynı modelle, limitsiz ve veri dışarı çıkmadan çalışır |
| Çok kartlı (4–8 × 80 GB) | GLM-5.x, Kimi K2.x, DeepSeek V4 | Uzun, çok adımlı ajan işleri; kurulum ve bakım yükü yüksek |

Uyarılar: 4-bit altına inen sıkıştırma araç çağırmayı bozuyor; lisanslar farklı (bazıları ticari kullanıma
kısıtlı) — seçilen modelin lisansı kurulumdan önce okunmalı. Sunum için vLLM (OpenAI uyumlu uç nokta) önerilir;
bizim `llm_config` sağlayıcı yapısına yeni bir "self_hosted" sağlayıcı olarak eklenir.

## 5. Rol ↔ model ön tahmini

"Ana" ilk denenecek model, "Yedek" ana model sınıra takılınca devreye giren. Her rolde **önce kod** çalışır
(arama, ayıklama, doğrulama); model yalnızca seçme, sınıflandırma, özetleme ve taslak yazma yapar.

| # | Ajan / rol | İş | Veri | Ana | Yedek | Neden |
|---|---|---|---|---|---|---|
| 1 | **Yönlendirici** | Gelen işi doğru ajana böler, kısa sınıflandırmalar | Karışık | Nemotron 3.5 Bolt veya Lightning (NVIDIA) | gpt-oss-20b (Groq) | Çok sık çağrılır; küçük ve hızlı model yeter |
| 2 | **Müşteri avcısı** | Places sonuçlarından aday seçme, uygunluk | Açık | Nemotron 3.5 Super, düşünme kapalı (NVIDIA) ✅ | gpt-oss-120b (Groq) | Zenginleştirmede ölçüldü: yanlış seçim 0/26 |
| 3 | **Zenginleştirme** | Site/Instagram/telefon seçimi | Açık | Nemotron 3.5 Super, düşünme kapalı ✅ (canlıda) | gpt-oss-120b (Groq) | Çalışıyor; değiştirmeye gerek yok |
| 4 | **Pazar araştırmacısı** | Sektör boşlukları, rakipler, fiyatlar, satış kanalları, dernekler/fuarlar | Açık | Gemini Flash (1M bağlam: çok kaynağı tek seferde okur) | Nemotron 3 Ultra (NVIDIA) | Uzun kaynak özetleme; veri herkese açık olduğu için eğitime kullanılması sorun değil |
| 5 | **Doğrulayıcı** | Diğer ajanların raporundaki her iddiayı kaynağıyla karşılaştırır | Açık | GLM-5.3 Flash veya Gemma 4 31B (NVIDIA) | Qwen3.8 27B (Groq) | Yazan modelden **farklı aile** olmalı |
| 6 | **Satış takipçisi** | Kimi ne zaman aramalı, takip görevi önerisi | **CRM** | Kendi sunucu (Super / gpt-oss-120b) | Groq gpt-oss-120b | CRM verisi; eğitime kullanmayan yerde kalmalı |
| 7 | **Mesaj taslakçısı (TR)** | WhatsApp/e-posta taslağı | **CRM** | Kendi sunucu (Gemma 4 31B / Super) | Groq Qwen3.8 27B | Türkçe akıcılık ölçülecek; CRM verisi içerir |
| 8 | **Upwork avcısı** | İlan tarama, uygun ilanı seçme, puanlama | Açık | gpt-oss-120b (Groq) | Gemini Flash | İngilizce, hızlı, çok ilan |
| 9 | **Teklif yazarı (EN)** | Upwork teklif taslağı (göndermez) | Açık + profil | Nemotron 3 Ultra (NVIDIA) | Gemini Flash | Kalite önemli, sayı az; gönderim her zaman sahibin onayıyla |
| 10 | **Gönderici** (kademe 4) | Onaylı taslağı gönderir | **CRM** | Model yok — yalnızca kod | — | Gönderim kararı modelde değil, sahibin onayında |

### Günlük kapasite (kabaca)

- NVIDIA 40/dk sınırı tüm NVIDIA rolleri arasında paylaşılır; ajanlar sırayla çalışır (tasarım §7).
- Groq'ta her model ayrı sayılır: 3 model × 1.000 istek/gün.
- Gemini ve kendi sunucu ayrı havuzlar.
- Sonuç: tek sağlayıcıya bağlı kalmaya göre günlük çağrı hakkı birkaç kat artar; gece takviminde (tasarım §8)
  roller farklı sağlayıcılara dağıtıldığı için birbirinin hakkını yemez.

## 6. Sıradaki adımlar

1. Sahibin vereceği görev listesine göre tablo §5 güncellenir (yeni rol, çıkan rol).
2. Kendi GPU sunucusunun kartı ve belleği öğrenilir → §4'ten model seçilir, vLLM ile denenir.
3. Her rol için küçük bir test seti (asistan testindeki gibi) → ana/yedek adayları yarıştırılır; sonuç ana
   belgenin §8 bölümüne yazılır.
4. `llm_config`'e rol bazlı sağlayıcı/model seçimi ve 429'da yedeğe geçiş eklenir (ayrı PR).
5. Groq ve Gemini anahtarları alınır (sahip hesap açar; anahtarlar yalnızca sunucu `.env`'inde).

## 7. Kaynaklar ve doğrulama durumu

- NVIDIA ücretsiz model listesi ve 40 istek/dk + 10.000/gün: [awesome-free-ai-coding / NVIDIA NIM](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/) (2026-12-07 doğrulanmış).
  Başka kaynaklar günlük sınırı farklı veriyor; hesabın gerçek sınırı build.nvidia.com sağ üst menüsünde görünür.
- Groq, Cloudflare, SambaNova, Z.ai, Cerebras/GitHub/Mistral değişiklikleri: [Plugsky free LLM API limits](https://plugsky.com/free-llm-api) (2026-11-20 kontrol).
- Sağlayıcı karşılaştırması ve eğitim politikaları: [OpenRouter — Free LLM APIs compared](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/) (verisi Mart–Nisan 2026, kısmen eski).
- Kendi sunucu modelleri: [Best open-weight LLMs for agents (2026)](https://blog.sandbase.ai/open-weight-llms-for-agents-comparison-2026/),
  [Best local LLM for agents and tool calling](https://vdf.ai/blog/best-local-llm-for-agents-tool-calling/).
- Çelişkiler: NVIDIA'nın veriyi eğitime kullanıp kullanmadığı ve günlük sınırı kaynaklar arasında farklı;
  Groq'tan Llama modellerinin ücretsiz plandan çıkarıldığı (Ağustos 2026) bir kaynakta var, diğerinde yok.
