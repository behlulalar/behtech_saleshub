import { useEffect, useMemo, useState } from 'react';
import { api } from '../../api';
import { ChevronDown, ChevronUp, ExternalLink, Loader2, Store, Trash2 } from '../../ui-icons';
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

interface CardProps {
  latest: AgentFindingItem;
  older: AgentFindingItem[];
  onRemoved: (ids: number[]) => void;
  /** Toplu seçim açıkken kartın başında seçim kutusu görünür. */
  selection?: { checked: boolean; onToggle: () => void };
}

function CompetitorCard({ latest, older, onRemoved, selection }: CardProps) {
  const [showSources, setShowSources] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState('');

  const remove = async () => {
    const ids = [latest.id, ...older.map((f) => f.id)];
    setRemoving(true);
    setRemoveError('');
    try {
      await api.removeArchivedFindings(ids);
      onRemoved(ids);
    } catch (e: unknown) {
      setRemoveError(e instanceof Error ? e.message : 'Kaldırılamadı');
      setRemoving(false);
    }
  };
  const claims = claimsOf(latest);
  const website = safeHttpUrl(fieldText(latest.payload.website));
  const vendor = fieldText(latest.payload.vendor);
  const product = fieldText(latest.payload.product) || latest.title.replace(/^Rakip:\s*/, '');
  const edited = latest.status === 'edited';
  const market = fieldText(latest.payload.kind) === 'market_range';

  return (
    <article className="flex flex-col rounded-xl border border-surface-200 bg-white p-4">
      <header className="flex items-start justify-between gap-3">
        {selection ? (
          <input
            type="checkbox"
            className="mt-1 h-4 w-4 shrink-0 accent-surface-900"
            checked={selection.checked}
            onChange={selection.onToggle}
            aria-label={`${latest.title} seç`}
          />
        ) : null}
        <div className="min-w-0 flex-1">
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
          <span className="flex items-center gap-3">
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
            <button
              type="button"
              onClick={() => setConfirming(true)}
              aria-label="Kartı kaldır"
              title="Kartı kaldır"
              className="inline-flex items-center text-surface-800/50 hover:text-rose-700"
            >
              <Trash2 size={14} />
            </button>
          </span>
        </div>
        {showSources ? <SourceList f={latest} /> : null}
        {confirming ? (
          <div role="alertdialog" aria-label="Kartı kaldır" className="mt-2.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm">
            <p className="text-surface-900">
              Bu kart Rakipler'den kaldırılsın mı?
              {older.length ? ` ${older.length} önceki kaydıyla birlikte kalkar.` : ''}
            </p>
            <p className="mt-0.5 text-xs text-surface-800/65">
              Ajan aynı bilgiyi yeniden önermez; fiyatı değişirse yeni not olarak gelir.
            </p>
            {removeError ? <p className="mt-1 text-xs text-rose-700">{removeError}</p> : null}
            <div className="mt-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirming(false)}
                disabled={removing}
                className="rounded-md px-2.5 py-1 text-surface-800/75 hover:bg-white"
              >
                Vazgeç
              </button>
              <button
                type="button"
                onClick={remove}
                disabled={removing}
                className="inline-flex items-center gap-1.5 rounded-md bg-rose-700 px-2.5 py-1 font-medium text-white hover:bg-rose-800 disabled:opacity-60"
              >
                {removing ? <Loader2 size={13} className="animate-spin" /> : null}
                Kaldır
              </button>
            </div>
          </div>
        ) : null}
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

  const [selecting, setSelecting] = useState(false);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);

  const onRemoved = (ids: number[]) => setNotes((prev) => (prev ?? []).filter((f) => !ids.includes(f.id)));
  const togglePick = (id: number) =>
    setPicked((p) => {
      const next = new Set(p);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const stopSelecting = () => {
    setSelecting(false);
    setPicked(new Set());
    setConfirming(false);
  };
  const groups = useMemo(() => groupBySite(notes ?? []), [notes]);
  const competitors = groups.filter((g) => fieldText(g.latest.payload.kind) !== 'market_range');
  const market = groups.filter((g) => fieldText(g.latest.payload.kind) === 'market_range');

  const pickedGroups = groups.filter((g) => picked.has(g.latest.id));
  const removePicked = async () => {
    const ids = pickedGroups.flatMap((g) => [g.latest.id, ...g.older.map((f) => f.id)]);
    setBusy(true);
    try {
      await api.removeArchivedFindings(ids);
      onRemoved(ids);
      stopSelecting();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Kaldırılamadı');
    } finally {
      setBusy(false);
    }
  };
  const card = (g: { latest: AgentFindingItem; older: AgentFindingItem[] }) => (
    <CompetitorCard
      key={g.latest.id}
      latest={g.latest}
      older={g.older}
      onRemoved={onRemoved}
      selection={selecting ? { checked: picked.has(g.latest.id), onToggle: () => togglePick(g.latest.id) } : undefined}
    />
  );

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

  const allPicked = picked.size > 0 && picked.size === groups.length;

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <div className="flex min-h-[34px] flex-wrap items-center gap-x-3 gap-y-2 text-sm">
          {selecting ? (
            <>
              <label className="inline-flex cursor-pointer items-center gap-2 text-surface-800/75">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-surface-900"
                  checked={allPicked}
                  onChange={() => setPicked(allPicked ? new Set() : new Set(groups.map((g) => g.latest.id)))}
                />
                {picked.size ? `${picked.size} kart seçili` : 'Tümünü seç'}
              </label>
              <div className="ml-auto flex items-center gap-2">
                <button
                  type="button"
                  onClick={stopSelecting}
                  className="rounded-md px-3 py-1.5 text-surface-800/75 hover:bg-surface-100"
                >
                  Vazgeç
                </button>
                <button
                  type="button"
                  disabled={!picked.size}
                  onClick={() => setConfirming(true)}
                  className="rounded-md border border-rose-200 bg-white px-3 py-1.5 text-rose-700 hover:border-rose-300 disabled:opacity-50"
                >
                  Kaldır ({picked.size})
                </button>
              </div>
            </>
          ) : (
            <button
              type="button"
              onClick={() => setSelecting(true)}
              className="ml-auto rounded-md border border-surface-200 bg-white px-3 py-1.5 text-surface-900 hover:border-surface-300"
            >
              Seç
            </button>
          )}
        </div>
        {confirming && picked.size ? (
          <div role="alertdialog" aria-label="Kartları kaldır" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm">
            <p className="font-medium text-surface-900">{picked.size} kart Rakipler'den kaldırılsın mı?</p>
            <p className="mt-0.5 text-xs text-surface-800/65">
              Önceki kayıtlarıyla birlikte kalkarlar. Notlar silinmez; ajan aynı bilgiyi yeniden önermez, fiyat
              değişirse yeni not gelir.
            </p>
            <div className="mt-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirming(false)}
                disabled={busy}
                className="rounded-md px-2.5 py-1 text-surface-800/75 hover:bg-white"
              >
                Vazgeç
              </button>
              <button
                type="button"
                onClick={() => void removePicked()}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-md bg-rose-700 px-2.5 py-1 font-medium text-white hover:bg-rose-800 disabled:opacity-60"
              >
                {busy ? <Loader2 size={13} className="animate-spin" /> : null}
                Kaldır
              </button>
            </div>
          </div>
        ) : null}
      </div>
      {competitors.length ? (
        <section>
          <div className="mb-2 flex items-baseline gap-2 border-b border-surface-200 pb-1.5">
            <p className="text-sm font-semibold text-surface-900">Rakipler</p>
            <p className="font-mono text-xs text-surface-800/55">{competitors.length}</p>
          </div>
          <div className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
            {competitors.map(card)}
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
            {market.map(card)}
          </div>
        </section>
      ) : null}
    </div>
  );
}
