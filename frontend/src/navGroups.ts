import { ANALYTICS_VIEWS, type AnalyticsView, type IntelligenceView } from './types';

/** Bütün sektörlerdeki müşteriler; sunucu aynı değeri kategori yerine kabul eder. */
export const ALL_LEADS_VIEW = '_all';

/**
 * Menüde tek kapı, sayfanın üstünde sekme olan sayfa grupları.
 * "Asistan": sohbet, teşhis, öneriler, şirket özeti, araştırmacı.
 * "Rakamlar": 8 analiz + gelir + raporlar.
 * Yapay zekâ bağlantısı (intel-ai-usage) Ayarlar altında, gruba dahil değil.
 */
export const ASSISTANT_TABS: IntelligenceView[] = [
  'intel-assistant',
  'intel-agents',
  'intel-outreach',
  'intel-competitors',
  'intel-agent',
];

export type NumbersTab = AnalyticsView | 'gelir' | 'raporlar';

export function numbersTabs(includeRevenue: boolean): NumbersTab[] {
  return [...ANALYTICS_VIEWS, ...(includeRevenue ? (['gelir'] as const) : []), 'raporlar'];
}

export function isAssistantView(view: string): view is IntelligenceView {
  return (ASSISTANT_TABS as string[]).includes(view);
}

export function isNumbersView(view: string): boolean {
  return (ANALYTICS_VIEWS as string[]).includes(view) || view === 'gelir' || view === 'raporlar';
}

