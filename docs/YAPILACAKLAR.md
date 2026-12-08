# Yapılacaklar

Şimdilik ekrandan kaldırılan ama fikri ileride yeniden kurulacak işler. Yapay zekâ tarafı (ajanlar, modeller) güçlendikçe buradakiler o yapının üstüne oturtulacak.

## 1. Satış teşhisi ("Neler aksıyor") — yeniden kurulacak

**Kaldırıldı:** 2026-12-09, Asistan › Neler aksıyor sekmesi (sahip kararı: şu haliyle verimli değil).

**Ne yapıyordu:** Kurallarla (yapay zekâsız) CRM'e bakıp bu ayı geçen ayla karşılaştırıyordu:
- Huni düşüşü: demo → teklif ve teklif → müşteri oranı geçen aya göre en az %20 ve 5 puan düştüyse (aşamada en az 5 kişi varsa).
- Takipsiz kalanlar: aktif müşteriyle 5+ gün temas yoksa orta, 10+ gün yüksek önem.
- Bekleyen teklifler: en az 2 teklif 5+ gündür cevapsızsa.
- Her uyarıda etkilenen müşteriler ve öncelik; "Kaydet" ile geçmişe yazılıp zaman içindeki gidiş izleniyordu.
- "Yapay zekâ yorumu" düğmesi OpenAI gpt-4o-mini'ye "neden ve ne yapmalı" soruyordu; canlıda OpenAI anahtarı sohbet asistanına ayrıldığı için çalışmıyordu.

**Yeniden kurarken düşünülecekler:**
- Kurallar sağlam; sorun sunumdaydı. Teşhis ayrı bir sekme yerine sabah e-postasına ve ajanların işine girmeli (ör. "pazar araştırmacısı" ya da yeni bir "satış analisti" ajanı haftada bir teşhisleri çıkarıp gelen kutusuna gerekçeli not olarak koysun).
- Yorum modeli, ajan kuralına uymalı: CRM verisi yalnızca veriyi eğitimde kullanmayan sağlayıcıya (şu an Groq) gider; NVIDIA'ya gitmez.
- Az veriyle yanlış alarm vermesin: eşikler (5 kişi, %20, 5 puan) korunmalı.

**Kod nerede (silinmedi):**
- Sunucu: `backend/intelligence/diagnosis/` (kurallar `rules.py`, eşikler `constants.py`), uçlar `backend/intelligence/router.py` (`/intelligence/diagnoses`, `/diagnoses/sync`), yorum `backend/ai/capabilities/diagnosis_interpreter.py`.
- Arayüz: `frontend/src/components/ai/SalesDiagnosesCard.tsx` (artık hiçbir sayfada kullanılmıyor).

## 2. Önerilen işler (onaylı CRM değişiklikleri) — ajan gelen kutusuna taşınacak

**Kaldırıldı:** 2026-12-09, Asistan › Önerilen işler sekmesi.

**Ne yapıyordu:** İki onay listesi vardı; onaylanınca CRM'de gerçek değişiklik yapılıyordu:
- *AI aksiyon önerileri:* teşhis yorumunun önerdiği işler (takip tarihi koy, öncelik değiştir, aşama değiştir, not ekle, aktivite yaz). Onay + "uygula" ile müşteri kaydı değişiyordu.
- *Onay bekleyen AI aksiyonları:* kaldırılan "Bugün önce ara" listesinden gönderilenler; onayda takip/görüşme tarihi konuyor, gerekirse aşama "Görüşme Planlandı" oluyordu.

**Neden kaldırıldı:** İkisini besleyen kaynak kalmadı (yorum canlıda kapalı, "Bugün önce ara" kaldırıldı). Son kayıtlar Ağustos 2026'dan; aynı işi bugün satış takipçisi ajanı gelen kutusunda yapıyor.

**Yeniden kurarken düşünülecekler:**
- Ayrı bir onay ekranı açılmayacak; tek onay yeri ajan gelen kutusu. Öncelik / aşama değiştirme, not ekleme gibi işler yeni bulgu türleri olarak gelen kutusuna eklenebilir (`backend/agents/inbox.py` etkileri).
- Hazır güvenlik yapısı yeniden kullanılabilir: işlem türleri, kurallar, onay → uygula akışı ve tekrar önleme (`backend/ai/actions/`).
- Canlıda 6 eski "önerildi" kaydı duruyor (`ai_actions`); taşırken temizlenmeli (silmeden önce sahibe sorulacak).

**Kod nerede (silinmedi):**
- Sunucu: `backend/ai/actions/`, `backend/intelligence/action_proposals.py`, `backend/intelligence/proposal_effects.py`.
- Arayüz: `frontend/src/components/ai/AiDe4ActionsInbox.tsx`, `frontend/src/components/ai/AiActionProposals.tsx` (kullanılmıyor).

## 3. Şirket özeti — ayrı bir yere konacak

**Kaldırıldı:** 2026-12-09, Asistan › Şirket özeti sekmesi (içindeki "Bugün önce ara" listesi ve skor/asistan kutusuyla).

**Yapılacak:** Şirket özeti kartı için uygun bir yer seçilecek (ör. Bugün ekranı ya da Rakamlar). Kart: `frontend/src/components/ai/CompanyIntelligenceCard.tsx`. Gece 02:00 skor güncellemesi sunucuda çalışmaya devam ediyor.
