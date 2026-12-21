import type { LandingLocale } from './i18n/landing';

/** Durum "Olumsuz" iken seçilen sebep. Anahtarlar backend (lost_reasons.py) ile aynı olmalı. */
export const OLUMSUZ_SEBEPLER = [
  { key: 'fiyat', tr: 'Fiyat yüksek / bütçe yok', en: 'Price too high / no budget' },
  { key: 'ilgisiz', tr: 'İlgilenmiyor / ihtiyacı yok', en: 'Not interested / no need' },
  { key: 'mevcut_sistem', tr: 'Zaten bir sistem kullanıyor', en: 'Already uses a system' },
  { key: 'yanlis_kisi', tr: 'Yanlış kişi / numara', en: 'Wrong person / number' },
  { key: 'zamani_degil', tr: 'Şimdilik zamanı değil', en: 'Not the right time' },
  { key: 'cevap_yok', tr: 'Cevap vermedi, kapatıldı', en: 'No reply, closed' },
  { key: 'demo_sessiz', tr: 'Demodan sonra dönmedi', en: 'Went silent after demo' },
  { key: 'diger', tr: 'Diğer', en: 'Other' },
] as const;

export function lostReasonLabel(key: string, locale: LandingLocale): string {
  const item = OLUMSUZ_SEBEPLER.find((r) => r.key === key);
  if (!item) return key;
  return locale === 'en' ? item.en : item.tr;
}

export const LOST_REASON_COPY = {
  tr: { label: 'Olumsuz sebebi', none: 'Sebep seçin (isteğe bağlı)' },
  en: { label: 'Reason for negative', none: 'Select a reason (optional)' },
} as const;
