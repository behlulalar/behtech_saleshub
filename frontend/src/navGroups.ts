import { ANALYTICS_VIEWS, type AnalyticsView, type IntelligenceView } from './types';

/**
 * Menüde tek kapı, sayfanın üstünde sekme olan sayfa grupları.
 * "Asistan": sohbet, teşhis, öneriler, şirket özeti, araştırmacı.
 * "Rakamlar": 8 analiz + gelir + raporlar.
 * Yapay zekâ bağlantısı (intel-ai-usage) Ayarlar altında, gruba dahil değil.
 */
export const ASSISTANT_TABS: IntelligenceView[] = [
  'intel-assistant',
  'intel-diagnoses',
  'intel-actions',
  'intel-agents',
  'intel-overview',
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

