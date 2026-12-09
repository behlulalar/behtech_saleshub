import { useEffect, useMemo, useState } from 'react';
import { api } from '../../api';
import { ChevronDown, ChevronUp, ExternalLink, Loader2, Store } from '../../ui-icons';
import type { AgentFindingItem } from '../../types';
import { fieldText, safeHttpUrl } from './agentUi';

/** Pazar araştırmacısının onaylanmış notları: rakip başına tek bilgi kartı, en yeni onay üstte. */

type Claim = { tur: string; iddia: string; alinti: string };

const KIND_ORDER: [string, string][] = [
  ['fiyat', 'Fiyat'],
  ['paket', 'Paketler'],
  ['ozellik', 'Öne çıkardıkları'],
  ['hedef', 'Kime satıyor'],
];

function hostOf(f: AgentFindingItem): string {
  const link = safeHttpUrl(fieldText(f.payload.website));
  return link ? link.label.split('/')[0] : f.title;
}

function claimsOf(f: AgentFindingItem): Claim[] {
  const raw = f.payload.claims;
  if (!Array.isArray(raw)) return [];
  return raw.filter((c): c is Claim => !!c && typeof c === 'object' && typeof (c as Claim).iddia === 'string');
}

function formatDay(iso: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' });
}

/** Aynı siteden birden çok onaylı not varsa en yenisi kart olur, eskileri "önceki kayıt" sayılır. */
function groupBySite(notes: AgentFindingItem[]): { latest: AgentFindingItem; older: AgentFindingItem[] }[] {
  const byHost = new Map<string, AgentFindingItem[]>();
  for (const f of notes) {
    const key = hostOf(f);
    byHost.set(key, [...(byHost.get(key) ?? []), f]);
  }
  const decidedAt = (f: AgentFindingItem) => f.decided_at ?? f.created_at ?? '';
  return [...byHost.values()]
    .map((list) => {
      const sorted = [...list].sort((a, b) => decidedAt(b).localeCompare(decidedAt(a)));
      return { latest: sorted[0], older: sorted.slice(1) };
    })
    .sort((a, b) => decidedAt(b.latest).localeCompare(decidedAt(a.latest)));
}

/** Düzeltilmiş notun metni; ilk satır ürün adıysa (başlıkta zaten var) atlanır. */
function editedText(f: AgentFindingItem, product: string): string {
  const lines = fieldText(f.payload.text).split('\n');
  if (lines.length > 1 && lines[0].trim().toLowerCase().startsWith(product.trim().toLowerCase())) lines.shift();
  return lines.join('\n').trim();
}

function SourceList({ f }: { f: AgentFindingItem }) {
  return (
    <ul className="mt-2 space-y-1.5">
      {f.evidence.map((e, i) => {
        const link = safeHttpUrl(e.source_url);
        return (
          <li key={i} className="rounded-md bg-surface-50 px-3 py-2 text-xs text-surface-800/75">
            <span className="text-surface-900">“{e.quote}”</span>
            {link ? (
              <a
                href={link.href}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-0.5 block truncate text-brand-700 underline-offset-2 hover:underline"
              >
                {link.label}
              </a>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

function CompetitorCard({ latest, older }: { latest: AgentFindingItem; older: AgentFindingItem[] }) {
  const [showSources, setShowSources] = useState(false);
  const claims = claimsOf(latest);
  const website = safeHttpUrl(fieldText(latest.payload.website));
  const vendor = fieldText(latest.payload.vendor);
  const product = fieldText(latest.payload.product) || latest.title.replace(/^Rakip:\s*/, '');
  const edited = latest.status === 'edited';
  const market = fieldText(latest.payload.kind) === 'market_range';

  return (
    <article className="flex flex-col rounded-xl border border-surface-200 bg-white p-4">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p role="heading" aria-level={3} className="text-base font-semibold text-surface-900">
            {market ? hostOf(latest) : product}
          </p>
          {vendor && vendor !== product ? <p className="text-sm text-surface-800/65">{vendor}</p> : null}
        </div>
        {website ? (
          <a
            href={website.href}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex shrink-0 items-center gap-1 text-sm text-brand-700 underline-offset-2 hover:underline"
          >
            {website.label.split('/')[0]}
            <ExternalLink size={13} />
          </a>
        ) : null}
      </header>

      {edited ? (
        <p className="mt-3 whitespace-pre-wrap text-sm text-surface-900">{editedText(latest, product)}</p>
      ) : (
        <dl className="mt-3 space-y-2.5 text-sm">
          {KIND_ORDER.map(([kind, label]) => {
            const items = claims.filter((c) => c.tur === kind);
            if (!items.length) {
              return kind === 'fiyat' && !market ? (
                <div key={kind}>
                  <dt className="text-xs font-medium text-surface-800/55">{label}</dt>
                  <dd className="text-surface-800/60">Sitede fiyat yayımlanmamış</dd>
                </div>
              ) : null;
            }
            return (
              <div key={kind}>
                <dt className="text-xs font-medium text-surface-800/55">{label}</dt>
                {items.map((c, i) => (
                  <dd key={i} className={kind === 'fiyat' ? 'font-medium text-surface-900' : 'text-surface-900'}>
                    {c.iddia}
                  </dd>
                ))}
              </div>
            );
          })}
        </dl>
      )}

      <footer className="mt-auto pt-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-surface-100 pt-2.5 text-xs text-surface-800/55">
          <span>
            {edited ? 'Düzeltilerek onaylandı' : 'Onaylandı'} · {formatDay(latest.decided_at)}
            {older.length ? ` · ${older.length} önceki kayıt` : ''}
          </span>
          {latest.evidence.length ? (
            <button
              type="button"
              onClick={() => setShowSources((v) => !v)}
              aria-expanded={showSources}
              className="inline-flex items-center gap-1 text-surface-800/70 hover:text-surface-900"
            >
              Kaynaklar ({latest.evidence.length})
              {showSources ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </button>
          ) : null}
        </div>
        {showSources ? <SourceList f={latest} /> : null}
      </footer>
    </article>
  );
}

export default function CompetitorsView() {
  const [notes, setNotes] = useState<AgentFindingItem[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getAgentFindings('approved,edited', 'market_researcher', 200)
      .then((rows) => setNotes(rows.filter((f) => f.type === 'market_note')))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : 'Yüklenemedi'));
  }, []);

  const groups = useMemo(() => groupBySite(notes ?? []), [notes]);
  const competitors = groups.filter((g) => fieldText(g.latest.payload.kind) !== 'market_range');
  const market = groups.filter((g) => fieldText(g.latest.payload.kind) === 'market_range');

  if (error) return <p className="py-8 text-sm text-rose-700">{error}</p>;
  if (notes === null) {
    return (
      <div className="flex items-center gap-2 py-8 text-sm text-surface-800/60">
        <Loader2 size={16} className="animate-spin" /> Yükleniyor…
      </div>
    );
  }
  if (!groups.length) {
    return (
      <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-surface-200 py-10 text-center text-sm text-surface-800/60">
        <Store size={22} />
        Henüz onaylanmış rakip yok. Pazar araştırmacısının notlarını Ajanlar → Gelen kutusu'nda onayladığınızda burada
        bilgi kartı olarak saklanır.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {competitors.length ? (
        <section>
          <div className="mb-2 flex items-baseline gap-2 border-b border-surface-200 pb-1.5">
            <p className="text-sm font-semibold text-surface-900">Rakipler</p>
            <p className="font-mono text-xs text-surface-800/55">{competitors.length}</p>
          </div>
          <div className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
            {competitors.map((g) => (
              <CompetitorCard key={g.latest.id} latest={g.latest} older={g.older} />
            ))}
          </div>
        </section>
      ) : null}
      {market.length ? (
        <section>
          <div className="mb-2 flex items-baseline gap-2 border-b border-surface-200 pb-1.5">
            <p className="text-sm font-semibold text-surface-900">Piyasa fiyatları</p>
            <p className="font-mono text-xs text-surface-800/55">{market.length}</p>
          </div>
          <div className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
            {market.map((g) => (
              <CompetitorCard key={g.latest.id} latest={g.latest} older={g.older} />
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
