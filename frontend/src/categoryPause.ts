import type { LandingLocale } from './i18n/landing';

/** Kategori "beklemede" anahtarı metinleri (TR/EN). Davranış: backend/category_pause.py */
export const CATEGORY_PAUSE_COPY = {
  tr: {
    toggleLabel: 'Yeni teması beklemeye al',
    toggleHint:
      'Açıkken bu kategoride hiç aranmamış lead\'ler öncelik listesine girmez ve lead keşfi durur. Ulaşılmış lead\'lerin takibi sürer.',
    chip: 'Beklemede',
    bannerTitle: 'Bu kategori beklemede',
    bannerBody:
      'Yeni temas durduruldu: aranmamış lead\'ler öncelik listesinde yok ve lead keşfi/içe aktarma kapalı. Ulaşılmış lead\'lerin takibi normal sürüyor.',
    uncontacted: 'aranmamış lead',
    resume: 'Beklemeyi kapat',
    resuming: 'Kapatılıyor…',
    resumeFailed: 'Beklemeyi kapatma başarısız',
  },
  en: {
    toggleLabel: 'Pause new outreach',
    toggleHint:
      'While on, never-contacted leads in this category are left out of the priority list and lead discovery is blocked. Follow-ups of contacted leads continue.',
    chip: 'Paused',
    bannerTitle: 'This category is paused',
    bannerBody:
      'New outreach is stopped: never-contacted leads are not in the priority list and discovery/import is off. Follow-ups of contacted leads continue as usual.',
    uncontacted: 'uncontacted leads',
    resume: 'Resume',
    resuming: 'Resuming…',
    resumeFailed: 'Could not resume',
  },
} as const;

export function categoryPauseCopy(locale: LandingLocale) {
  return CATEGORY_PAUSE_COPY[locale === 'en' ? 'en' : 'tr'];
}
