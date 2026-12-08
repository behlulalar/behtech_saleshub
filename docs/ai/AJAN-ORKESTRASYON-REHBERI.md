# Ajanlar ve Orkestrasyon — Rehber (Jev dahil)

> 2026-12-08. Sahibin "ajanlar nasıl kullanılır, orkestrasyon nasıl kurulur, Jev nedir" sorusuna cevap.
> Bizim sistemdeki karşılıkları: [AJAN-EKIBI-TASARIM.md](AJAN-EKIBI-TASARIM.md),
> modeller: [MODEL-HARITASI.md](MODEL-HARITASI.md).

## 1. Ajan nedir, sohbet botundan farkı ne

| | Sohbet botu / asistan | Ajan |
|---|---|---|
| Kim başlatır | Sen soru sorarsın | Takvim ya da bir olay (gece 04:00, yeni lead geldi) |
| Ne yapar | Tek cevap verir | Birkaç adımlı bir işi baştan sona yürütür: arar, okur, seçer, yazar |
| Araçlar | Okuma araçları | Arama, sayfa indirme, CRM okuma; ileride mesaj gönderme |
| Çıktı | Ekranda metin | Kayıt: bulgu, görev, taslak, rapor |
| Bizdeki örnek | Satış Asistanı | Zenginleştirme ajanı (çalışıyor), müşteri avcısı (sırada) |

Bir ajanın dört parçası vardır:
1. **Görev tanımı:** ne yapar, ne yapmaz, başarı ölçütü.
2. **Araçlar:** dış dünyaya dokunduğu yerler (Places, Tavily, CRM, sayfa indirme).
3. **Model:** karar veren ya da metin yazan "beyin". Bizde yalnızca seçme, çıkarma, özetleme ve taslak yazar.
4. **Hafıza ve kayıt:** ne yaptığı, ne harcadığı, neyin onaylanıp neyin reddedildiği.

## 2. Orkestrasyon nedir

Birden çok ajan (ve modeli) **kimin ne zaman, hangi sırayla, hangi bilgiyle** çalışacağına karar veren düzen.
Orkestra şefi gibi: müzisyenler (ajanlar) kendi işini bilir, şef sırayı ve uyumu sağlar.

Orkestrasyonun cevapladığı sorular:
- Bu iş hangi ajanın işi? (yönlendirme)
- Sıra ne? Biri bitmeden öteki başlamalı mı? (akış)
- Hangi işler aynı anda yapılabilir? (paralellik)
- Sonuç yeterince iyi mi, yoksa geri mi dönsün? (kalite kapısı)
- Ne zaman insana sorulmalı? (onay)
- Limit doldu, sağlayıcı çöktü: ne olacak? (bütçe ve yedek)

## 3. Yaygın orkestrasyon kalıpları

| Kalıp | Nasıl çalışır | Artısı | Eksisi | Bize uygun mu |
|---|---|---|---|---|
| **Sabit akış (boru hattı)** | Adımlar kodda sabit: ara → oku → çıkar → doğrula | Öngörülebilir, test edilebilir, ucuz | Esnek değil | **Evet — ana yapımız** |
| **Yönlendirici** | Küçük bir model gelen işi sınıflandırıp doğru ajana gönderir | Hızlı, ucuz | Yanlış sınıflandırma olabilir | Evet, sınırlı (kararsızsa insana) |
| **Paralel dağıtma** | Aynı iş birkaç ajana/modele bölünür, sonuçlar birleşir | Hız; limitleri yaymak | Birleştirme kuralı gerekir | Evet (farklı sağlayıcılara bölmek) |
| **Yazar + denetçi** | Biri yazar, başka aileden model denetler, gerekirse bir kez geri gönderir | Uydurmayı azaltır | Çağrı sayısı ikiye katlanır | **Evet — doğrulayıcı** |
| **Yönetici ajan (supervisor)** | Büyük bir model planı kendisi kurar, alt ajanlara iş dağıtır | Çok esnek | Öngörülemez, pahalı, hatası zor bulunur | Şimdilik hayır |
| **Serbest ajan konuşması** | Ajanlar birbirine mesaj atarak çalışır | Gösterişli | Döngüye girer, uydurma yayılır, denetlenemez | Hayır (tasarım §1) |
| **İnsan onayı kapısı** | Belli adımlarda akış durur, sahip onaylar | Hata dışarı çıkmaz | Sahibin zamanı | **Evet — gelen kutusu** |

Kural: **karar ve politika kodda, model yalnızca kodun sorduğu dar soruya cevap verir.** Şirket işi yaptığımız
ve hata payı en düşük olmalı dediğimiz için "modele bırak, ne yaparsa yapsın" düzeni kurmuyoruz.

## 4. Bizim orkestrasyonumuz

```
                    ┌──────────── crontab (gece takvimi) ────────────┐
                    ▼                                                 │
              Orkestratör (kod)                                       │
   ├─ bütçe kontrolü: Tavily / Places / model çağrısı yetiyor mu?     │
   ├─ kilit: aynı anda tek ajan (NVIDIA dakika sınırı için)           │
   ├─ sağlayıcı seçimi: rolün ana modeli → 429 ise yedek → kendi GPU  │
   └─ ajanı çalıştırır ───────────────────────────────────────────────┘
          │
          ▼
   Ajan (sabit akış)
   1. Ara      (kod + küçük model sorgu üretir)
   2. Oku      (kod)
   3. Çıkar    (model: iddia + birebir alıntı + kaynak)
   4. Doğrula  (kod: alıntı sayfada var mı · ikinci model: alıntı iddiayı destekliyor mu)
          │
          ▼
   Gelen kutusu ──> Sahip: onayla / düzelt / reddet ──> CRM'e etki + öğrenme
          │
          ▼
   08:00 sabah e-postası: "dün gece ajanlar ne buldu"
```

Ajanlar arasındaki tek bağlantı **onaylı bulgular**: pazar araştırmacısının onaylanan notu pazarlama
taslakçısına girdi olur; onaylanan `segment_suggestion` müşteri avcısının listesine girer. Ajanlar birbirine
doğrudan iş vermez; her bağlantı senin onayından geçer.

## 5. Jev nedir

> Not: "Jevs" diye sorulan şeyin, TypeSafe AI'ın **Jev** adlı karar modeli olduğunu varsaydım; ajan orkestrasyonu
> bağlamında bu adla bulunan tek ürün bu. Başka bir şey kastedildiyse bu bölüm ona göre yeniden yazılır.

**Ne:** Metin üretmeyen, yalnızca **karar veren** bir model. Akıştaki bir durumu (JSON/metin) alır, kodun sorduğu
dar sorulara olasılıkla cevap verir. Üretici: TypeSafe AI; Eylül 2026'da tanıtıldı.

**Soru türleri:**
- **Choice (seçim):** seçeneklerden birini seçer ("bu iş hangi ajana gitmeli: avcı / takipçi / araştırmacı").
  Güven eşiğin altındaysa "emin değilim" dalına gider (ör. insana sor).
- **Score (puan):** bir ölçeğe göre puanlar ("taslak: zayıf / orta / iyi"); dallanmaz, sonucu saklar.
- **Noul (evet/hayır):** eşikli evet-hayır kontrolü ("bu cevap için araç çağırmak gerekiyor mu?");
  evet / hayır / emin değilim dallarına ayrılır.

**Nasıl kullanılıyor:** Orkestrasyon kodunda karar noktalarına yerleştiriliyor. Yazma ve planlamayı yine büyük
modeller yapıyor; Jev "şimdi büyük modeli çağırmaya gerek var mı, sonuç yeterli mi, insana mı sorulmalı"
sorularını cevaplıyor. Örnek akış (açık kaynak örnek depo): puanla → kodla dallan → seç → kontrol et →
araç çalıştır → bitir; emin olunmayan yerde insana gider.

**Önerilen kullanım düzeni (tanıtım yazılarından):**
1. Önce gölge modda çalıştır: Jev'in kararını kaydet ama eski yoldan devam et.
2. Yüksek güvenli kararlar otomatik, orta güvenliler onaya, düşük güvenliler eski yola ya da insana.
3. Yetki ve kurallar her zaman kodda kalır; Jev'in kararı "izin" değildir.

**İddia edilen artıları:** karar başına 70–500 ms; büyük modelle karar vermekten çok ucuz (bir ölçümde karar
başına 0,00002$, büyük modelle 0,002–0,005$). Tek bir küçük ölçümde (24 mesaj) sınıflandırma doğruluğu %76.

**Bilmediklerimiz:** fiyat ve ücretsiz katman yayımlanmamış; bağımsız bir ölçüm yok; kapalı ve barındırılan bir
servis (veri onların sunucusuna gider); Türkçe başarısı bilinmiyor.

## 6. Jev bize lazım mı

**Şimdilik hayır; ileride denemeye değer.** Gerekçe:

| Jev'in yaptığı | Bizde zaten karşılığı |
|---|---|
| Yönlendirme (Choice) | Ajanlar takvimle ve sabit akışla çalışıyor; yönlendirilecek serbest iş yok. Gerekirse küçük model (Nemotron Bolt / gpt-oss-20b) aynı işi ücretsiz yapar |
| Kalite kapısı (Score/Noul) | Doğrulayıcı adımı: kodla alıntı kontrolü + farklı aileden model |
| Güvene göre insana sorma | Gelen kutusu: her bulgu zaten onaydan geçiyor |
| Gölge mod | Tasarımda var (`shadow` modu, §3) |

Fikri olarak tasarımımıza yakın: "karar kodda, model dar soruya cevap verir, emin değilse insana sor".
Ama bugün eklersek ücretsiz-öncelikli düzene fiyatı bilinmeyen kapalı bir servis, veri kuralına (MODEL-HARITASI §2)
yeni bir dış alıcı ve ölçülmemiş bir parça eklenir.

Ne zaman tekrar bakılır: ajan sayısı artıp gelen kutusundaki onay yükü ağırlaşırsa. O zaman "hangi bulgular
onaysız geçebilir" kararını vermek için Jev ile kendi küçük modelimiz gölge modda yarıştırılır.

## 7. Kaynaklar

- [Jev by TypeSafe AI — Cobus Greyling](https://cobusgreyling.substack.com/p/jev-by-typesafe-ai-611) (21 Eylül 2026)
- [prove-ai/jev-orchestration (GitHub)](https://github.com/prove-ai/jev-orchestration) (örnek akışlar ve küçük ölçüm, 25 Eylül 2026)
- [How to build more reliable AI agents with Jev — Hugging Face](https://huggingface.co/blog/sora-2/how-to-build-more-reliable-ai-agents-with-jev-ai-r) (23 Eylül 2026)
- [Jev support — AgentConnect](https://www.agentconnect.md/blog/introducing-jev-support/)
