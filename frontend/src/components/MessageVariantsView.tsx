import { useEffect, useState } from 'react';
import { api } from '../api';
import { useLocale } from '../i18n/locale';
import { lostReasonLabel } from '../lostReasons';
import type { MessageVariantStat, MessageVariantStats } from '../types';

const MIN_SAMPLE = 20;

const COPY = {
  tr: {
    loading: 'Yükleniyor…',
    error: 'Veri alınamadı',
    empty:
      'Henüz kayıtlı mesaj yok. Lead detayındaki iletişim panelinden Kopyala veya WhatsApp\'a bastıkça mesaj sürümleri burada görünür.',
    note:
      'İlerleme = lead\'in şu anki durumu "İletişime Geçildi" veya daha ileri bir aşama. Yeni gönderilen mesajlarda sonucun oluşması için zaman tanıyın. Bir lead birden fazla sürümle mesaj aldıysa her sürümde ayrı sayılır.',
    smallSample: `Örnek küçük (n<${MIN_SAMPLE}): yön gösterir, kesin sonuç değildir.`,
    leads: 'lead',
    progressed: 'İlerleyen',
    customers: 'Müşteri',
    noReply: 'Cevap yok',
    negative: 'Olumsuz',
    negativeReasons: 'Olumsuz sebepleri',
    allNegative: 'Tüm olumsuz lead\'lerin sebepleri',
    unspecified: 'Belirtilmedi',
    noNegative: 'Olumsuz lead yok.',
  },
  en: {
    loading: 'Loading…',
    error: 'Could not load data',
    empty:
      'No recorded messages yet. Variants appear here as you press Copy or WhatsApp in a lead\'s communication panel.',
    note:
      'Progress = the lead\'s current status is "Contacted" or any later stage. Give new messages time to get results. A lead that received several variants is counted in each.',
    smallSample: `Small sample (n<${MIN_SAMPLE}): indicative only, not conclusive.`,
    leads: 'leads',
    progressed: 'Progressed',
    customers: 'Customers',
    noReply: 'No reply',
    negative: 'Negative',
    negativeReasons: 'Negative reasons',
    allNegative: 'Reasons across all negative leads',
    unspecified: 'Not specified',
    noNegative: 'No negative leads.',
  },
} as const;

function Bar({ value, max, className }: { value: number; max: number; className: string }) {
  const width = max > 0 ? Math.max((value / max) * 100, value > 0 ? 6 : 0) : 0;
  return (
    <div className="h-2 overflow-hidden rounded-full bg-surface-100">
      <div className={`h-full rounded-full ${className}`} style={{ width: `${width}%` }} />
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-surface-50 px-3 py-2">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">{label}</p>
      <p className="text-lg font-semibold text-surface-900">{value}</p>
    </div>
  );
}

function ReasonList({
  reasons,
  labelFor,
  empty,
}: {
  reasons: Record<string, number>;
  labelFor: (key: string) => string;
  empty: string;
}) {
  const entries = Object.entries(reasons).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) return <p className="text-sm text-surface-800/50">{empty}</p>;
  const max = Math.max(...entries.map(([, n]) => n), 1);
  return (
    <div className="space-y-2">
      {entries.map(([key, count]) => (
        <div key={key} className="space-y-1">
          <div className="flex items-center justify-between gap-3 text-sm">
            <span className="truncate text-surface-900">{labelFor(key)}</span>
            <span className="shrink-0 text-surface-800/70">{count}</span>
          </div>
          <Bar value={count} max={max} className="bg-red-400" />
        </div>
      ))}
    </div>
  );
}

function VariantCard({
  stat,
  c,
  labelFor,
}: {
  stat: MessageVariantStat;
  c: (typeof COPY)['tr'] | (typeof COPY)['en'];
  labelFor: (key: string) => string;
}) {
  return (
    <div className="card space-y-4 p-4" data-testid="variant-card">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate text-base font-semibold text-surface-900">{stat.variant}</h3>
          <p className="text-sm text-surface-800/60">
            {stat.leads} {c.leads}
            {Object.keys(stat.channels).length > 0
              ? ' · ' +
                Object.entries(stat.channels)
                  .map(([ch, n]) => `${ch} ${n}`)
                  .join(', ')
              : ''}
          </p>
        </div>
        <div className="text-right">
          <p className="text-2xl font-semibold text-brand-700">%{stat.progressed_rate}</p>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">{c.progressed}</p>
        </div>
      </div>

      <Bar value={stat.progressed} max={stat.leads} className="bg-brand-500" />

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label={c.progressed} value={stat.progressed} />
        <Stat label={c.customers} value={stat.customers} />
        <Stat label={c.noReply} value={stat.no_reply} />
        <Stat label={c.negative} value={stat.negative} />
      </div>

      {stat.negative > 0 ? (
        <div>
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">
            {c.negativeReasons}
          </p>
          <ReasonList reasons={stat.negative_reasons} labelFor={labelFor} empty={c.noNegative} />
        </div>
      ) : null}

      {stat.leads < MIN_SAMPLE ? (
        <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800">{c.smallSample}</p>
      ) : null}
    </div>
  );
}

export default function MessageVariantsView() {
  const { locale } = useLocale();
  const c = COPY[locale === 'en' ? 'en' : 'tr'];
  const [data, setData] = useState<MessageVariantStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    api
      .getMessageVariantStats()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error && err.message ? err.message : c.error);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [c.error]);

  const labelFor = (key: string) => (key === 'belirtilmedi' ? c.unspecified : lostReasonLabel(key, locale));

  if (loading) {
    return <div className="flex items-center justify-center py-24 text-surface-800/50">{c.loading}</div>;
  }
  if (error) {
    return <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>;
  }
  if (!data || data.variants.length === 0) {
    return (
      <div className="mx-auto max-w-4xl rounded-xl border border-dashed border-surface-200 py-12 px-6 text-center text-sm text-surface-800/55">
        {c.empty}
      </div>
    );
  }

  return (
    <div className="mx-auto min-w-0 max-w-4xl space-y-6">
      <p className="rounded-xl border border-brand-100 bg-brand-50/50 px-4 py-3 text-sm text-surface-800/75">{c.note}</p>

      <div className="grid gap-4 md:grid-cols-2">
        {data.variants.map((stat) => (
          <VariantCard key={stat.variant} stat={stat} c={c} labelFor={labelFor} />
        ))}
      </div>

      <div className="card space-y-3 p-4">
        <h3 className="text-sm font-semibold text-surface-900">{c.allNegative}</h3>
        <ReasonList reasons={data.negative_reasons_all} labelFor={labelFor} empty={c.noNegative} />
      </div>
    </div>
  );
}
