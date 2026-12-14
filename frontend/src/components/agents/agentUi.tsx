import type { AgentMode, AgentRunItem } from '../../types';

const DAYS = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];

/** "0 4 * * *" → "Her gün 04:00"; "0 5 * * 0" → "Her Pazar 05:00"; anlaşılmayanlar olduğu gibi. */
export function scheduleText(expr: string): string {
  const parts = (expr || '').trim().split(/\s+/);
  if (parts.length !== 5) return expr || '—';
  const [m, h, dom, mon, dow] = parts;
  if (!/^\d+$/.test(m) || !/^\d+$/.test(h) || dom !== '*' || mon !== '*') return expr;
  const time = `${h.padStart(2, '0')}:${m.padStart(2, '0')}`;
  if (dow === '*') return `Her gün ${time}`;
  if (/^\d$/.test(dow)) return `Her ${DAYS[Number(dow) % 7]} ${time}`;
  if (dow === '1-5') return `Hafta içi her gün ${time}`;
  return expr;
}

export const MODE_LABEL: Record<AgentMode, string> = { off: 'Kapalı', shadow: 'Gölge', on: 'Açık' };
export const MODE_HINT: Record<AgentMode, string> = {
  off: 'Çalışmaz',
  shadow: 'Deneme: çalışır ve önerir; sabah e-postasında "gölge mod, deneme" diye işaretlenir. İlk 1-2 hafta kaliteyi ölçmek için.',
  on: 'Normal çalışır',
};

export const RUN_STATUS: Record<AgentRunItem['status'], { label: string; cls: string }> = {
  running: { label: 'Çalışıyor', cls: 'bg-sky-50 text-sky-700' },
  success: { label: 'Tamamlandı', cls: 'bg-emerald-50 text-emerald-700' },
  partial: { label: 'Yarım (hak bitti)', cls: 'bg-amber-50 text-amber-700' },
  skipped_budget: { label: 'Atlandı (bütçe)', cls: 'bg-amber-50 text-amber-700' },
  skipped_locked: { label: 'Atlandı (sıra)', cls: 'bg-surface-100 text-surface-700' },
  failed: { label: 'Hata', cls: 'bg-rose-50 text-rose-700' },
};

export const RESOURCE_LABEL: Record<string, string> = {
  places: 'Places araması',
  tavily: 'Web araması',
  model_calls: 'Model çağrısı',
  tokens: 'Jeton',
};

export const SOURCE_LABEL: Record<string, string> = {
  places: 'Google Haritalar',
  web_page: 'Web sayfası',
  search_result: 'Arama sonucu',
  crm: 'CRM kaydı',
};

export const FIELD_LABEL: Record<string, string> = {
  isletme_adi: 'İşletme adı',
  category: 'Kategori',
  sehir: 'Şehir',
  whatsapp: 'Telefon / WhatsApp',
  instagram: 'Instagram',
  eposta: 'E-posta',
  yetkili: 'Yetkili',
  notlar: 'Not',
  title: 'Başlık',
  description: 'Açıklama',
  due_date: 'Tarih',
  priority: 'Öncelik',
  body: 'Mesaj',
  channel: 'Kanal',
  draft_model: 'Taslağı yazan',
  text: 'Not',
  segment: 'Hedef',
  phone: 'Telefon',
  claim: 'İddia',
  website: 'Web sitesi',
  adres: 'Adres',
  ilce: 'İlçe',
  audience: 'Kime',
};

export function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('tr-TR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

export function fieldText(value: unknown): string {
  if (value == null) return '';
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return JSON.stringify(value);
}

const INSTAGRAM_RESERVED = new Set(['p', 'reel', 'reels', 'explore', 'stories', 'accounts', 'tv', 'direct', 'about', 'legal']);

/** instagram.com/kullanici?igshid=… → "kullanici"; profil olmayan ya da başka adreslerde null. */
export function instagramHandle(raw: string): string | null {
  const text = raw.trim();
  if (!text) return null;
  if (text.startsWith('@')) {
    const h = text.slice(1);
    return /^[A-Za-z0-9._]{2,30}$/.test(h) ? h.toLowerCase() : null;
  }
  try {
    const url = new URL(/^https?:\/\//i.test(text) ? text : `https://${text}`);
    const host = url.hostname.toLowerCase().replace(/^www\./, '');
    if (host !== 'instagram.com' && host !== 'instagr.am') return null;
    const first = url.pathname.split('/').filter(Boolean)[0]?.replace(/^@/, '') ?? '';
    if (!/^[A-Za-z0-9._]{2,30}$/.test(first) || INSTAGRAM_RESERVED.has(first.toLowerCase())) return null;
    return first.toLowerCase();
  } catch {
    return null;
  }
}

/**
 * Adayın web varlığını ayırır: eski bulgularda Instagram adresi "website" alanında durabilir;
 * öyleyse Instagram olarak gösterilir, web sitesi boş kalır (onayda sunucu da aynısını yapar).
 */
export function splitWebPresence(payload: Record<string, unknown>): { website: string; instagram: string } {
  const website = fieldText(payload.website).trim();
  const instagram = fieldText(payload.instagram).trim();
  const fromWebsite = website ? instagramHandle(website) : null;
  const isInstagramUrl = /(^|\.|\/)instagr(am\.com|\.am)/i.test(website);
  return {
    website: isInstagramUrl ? '' : website,
    instagram: instagram || (fromWebsite ? `@${fromWebsite}` : ''),
  };
}

/** Yalnızca http(s) adresleri bağlantı olur; gösterimde protokol ve izleme ekleri atılır. */
export function safeHttpUrl(raw: string): { href: string; label: string } | null {
  const text = raw.trim();
  if (!text) return null;
  try {
    const url = new URL(/^https?:\/\//i.test(text) ? text : `https://${text}`);
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
    const label = (url.hostname.replace(/^www\./, '') + url.pathname).replace(/\/$/, '');
    return { href: url.toString(), label };
  } catch {
    return null;
  }
}

/** Gelen kutusu tarih başlığı: "Bugün", "Dün", "8 Aralık Pazartesi" (başka yılsa yıl da yazılır). */
export function dayGroupLabel(iso: string | null, now: Date = new Date()): string {
  if (!iso) return 'Tarihsiz';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'Tarihsiz';
  const startOf = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diffDays = Math.round((startOf(now) - startOf(d)) / 86_400_000);
  if (diffDays === 0) return 'Bugün';
  if (diffDays === 1) return 'Dün';
  return d.toLocaleDateString('tr-TR', {
    day: 'numeric',
    month: 'long',
    weekday: 'long',
    ...(d.getFullYear() !== now.getFullYear() ? { year: 'numeric' } : {}),
  });
}

/** Sıralı listeyi (en yeni üstte) güne göre gruplar; sıra korunur. */
export function groupByDay<T extends { created_at: string | null }>(items: T[]): { label: string; items: T[] }[] {
  const groups: { label: string; items: T[] }[] = [];
  for (const item of items) {
    const label = dayGroupLabel(item.created_at);
    const last = groups[groups.length - 1];
    if (last && last.label === label) last.items.push(item);
    else groups.push({ label, items: [item] });
  }
  return groups;
}

/** Öneriler CRM kategorisine (sektör) göre gruplanır; kategorisi olmayanlar "Diğer"e düşer. Grup sırası ilk görülme sırasıdır. */
export function groupByCategory<T extends { payload: Record<string, unknown> }>(
  items: T[],
  labelOf: (categoryId: string) => string,
): { label: string; items: T[] }[] {
  const map = new Map<string, T[]>();
  for (const item of items) {
    const id = typeof item.payload.category === 'string' ? item.payload.category : '';
    const label = id ? labelOf(id) : 'Diğer';
    map.set(label, [...(map.get(label) ?? []), item]);
  }
  return [...map.entries()].map(([label, list]) => ({ label, items: list }));
}
