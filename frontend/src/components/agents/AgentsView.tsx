import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api';
import { Inbox, Loader2, RefreshCw } from '../../ui-icons';
import type { AgentFindingItem, AgentInfo, AgentKey, AgentsOverview, Category } from '../../types';
import AgentCard from './AgentCard';
import FindingCard from './FindingCard';
import BulkBar from './BulkBar';
import { groupByCategory, groupByDay } from './agentUi';

interface Props {
  onOpenLead: (leadId: number) => void;
}

type Tab = 'inbox' | 'agents';
type InboxTab = AgentKey | 'decided';

const DECIDED = 'approved,edited,rejected,expired';

/** Gelen kutusu sekmeleri işe göre adlandırılır; sıra burada. */
const INBOX_TABS: { key: AgentKey; label: string }[] = [
  { key: 'sales_follower', label: 'Takip edilecekler' },
  { key: 'lead_hunter', label: 'Yeni adaylar' },
  { key: 'market_researcher', label: 'Pazar notları' },
  { key: 'marketing_drafter', label: 'Pazarlama taslakları' },
];

export default function AgentsView({ onOpenLead }: Props) {
  const [tab, setTab] = useState<Tab>('inbox');
  const [overview, setOverview] = useState<AgentsOverview | null>(null);
  const [findings, setFindings] = useState<AgentFindingItem[] | null>(null);
  const [inboxTab, setInboxTab] = useState<InboxTab | null>(null);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [cats, setCats] = useState<Category[]>([]);
  const [groupMode, setGroupMode] = useState<'category' | 'day'>('category');

  const loadOverview = useCallback(async () => {
    try {
      setOverview(await api.getAgents());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ajanlar yüklenemedi');
    }
  }, []);

  const loadFindings = useCallback(async () => {
    if (inboxTab === null) return;
    setFindings(null);
    setSelected(new Set());
    try {
      setFindings(
        inboxTab === 'decided'
          ? await api.getAgentFindings(DECIDED)
          : await api.getAgentFindings('new', inboxTab),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Öneriler yüklenemedi');
      setFindings([]);
    }
  }, [inboxTab]);

  useEffect(() => {
    void api.getCategories().then(setCats).catch(() => setCats([]));
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    void loadFindings();
  }, [loadFindings]);

  // Yazılmış ajanların sekmeleri (bekleyeni olan yazılmamış ajan da görünür).
  const tabs = INBOX_TABS.filter((t) => {
    const a = overview?.agents.find((x) => x.key === t.key);
    return a && (a.implemented || a.pending > 0);
  });

  // İlk açılışta bekleyeni olan ilk sekme.
  useEffect(() => {
    if (inboxTab !== null || !overview) return;
    const first = tabs.find((t) => (overview.agents.find((a) => a.key === t.key)?.pending ?? 0) > 0);
    setInboxTab(first?.key ?? tabs[0]?.key ?? 'decided');
  }, [overview, inboxTab, tabs]);

  const onDecided = (updated: AgentFindingItem) => {
    setSelected((sel) => {
      if (!sel.has(updated.id)) return sel;
      const next = new Set(sel);
      next.delete(updated.id);
      return next;
    });
    // Bekleyen sekmesinde karar verilen öneri listeden kalkar (Karar verilenler'e geçer).
    setFindings((list) =>
      list
        ? updated.status !== 'new' && inboxTab !== 'decided'
          ? list.filter((f) => f.id !== updated.id)
          : list.map((f) => (f.id === updated.id ? updated : f))
        : list,
    );
    void loadOverview();
  };

  const onAgentChanged = (updated: AgentInfo) => {
    setOverview((o) => (o ? { ...o, agents: o.agents.map((a) => (a.key === updated.key ? updated : a)) } : o));
  };

  const agentFilter = inboxTab && inboxTab !== 'decided' ? inboxTab : null;

  const toggle = (id: number) =>
    setSelected((sel) => {
      const next = new Set(sel);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const onBulkDone = async (doneIds: number[]) => {
    setFindings((list) => (list ? list.filter((f) => !doneIds.includes(f.id)) : list));
    setSelected((sel) => new Set([...sel].filter((id) => !doneIds.includes(id))));
    await loadOverview();
  };

  const pendingTotal = overview?.agents.reduce((n, a) => n + a.pending, 0) ?? 0;
  const tokens = overview?.tokens;
  const tokenPct = tokens && tokens.quota ? Math.min(100, Math.round((tokens.used / tokens.quota) * 100)) : 0;

  return (
    <div className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div role="tablist" aria-label="Ajanlar" className="tabs-secondary">
          {(
            [
              ['inbox', `Gelen kutusu${pendingTotal ? ` (${pendingTotal})` : ''}`],
              ['agents', 'Ajanlar'],
            ] as [Tab, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className="tab-secondary"
            >
              {label}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="ml-auto inline-flex items-center gap-1 text-xs text-surface-800/60 hover:text-surface-900"
          onClick={() => {
            void loadOverview();
            void loadFindings();
          }}
        >
          <RefreshCw size={14} /> Yenile
        </button>
      </div>

      {error ? (
        <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">
          {error}{' '}
          <button type="button" className="underline" onClick={() => setError('')}>
            Kapat
          </button>
        </p>
      ) : null}

      {tab === 'inbox' ? (
        <section className="space-y-3">
          <div className="flex gap-5 overflow-x-auto whitespace-nowrap shadow-[inset_0_-1px_0_rgb(var(--surface-200))]" role="tablist" aria-label="Gelen kutusu">
            {[...tabs.map((t) => ({ key: t.key as InboxTab, label: t.label, count: overview?.agents.find((a) => a.key === t.key)?.pending ?? 0 })),
              { key: 'decided' as InboxTab, label: 'Karar verilenler', count: 0 }].map((t) => (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={inboxTab === t.key}
                onClick={() => setInboxTab(t.key)}
                className={`inline-flex items-center gap-2 border-b-2 px-0.5 pb-2 pt-1.5 text-[13px] transition ${
                  inboxTab === t.key
                    ? 'border-surface-900 font-semibold text-surface-900'
                    : 'border-transparent text-surface-800/55 hover:border-surface-300 hover:text-surface-900'
                }`}
              >
                {t.label}
                {t.count ? (
                  <span
                    className={`rounded px-1.5 py-px font-mono text-xs ${
                      inboxTab === t.key ? 'bg-surface-900 text-white' : 'bg-surface-100 text-surface-800/70'
                    }`}
                  >
                    {t.count}
                  </span>
                ) : null}
              </button>
            ))}
          </div>
          {inboxTab === 'lead_hunter' ? (
            <div role="group" aria-label="Gruplama" className="flex items-center gap-3 text-xs text-surface-800/60">
              Gruplama:
              {([['category', 'Sektöre göre'], ['day', 'Güne göre']] as const).map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  aria-pressed={groupMode === k}
                  onClick={() => setGroupMode(k)}
                  className={groupMode === k ? 'font-semibold text-surface-900' : 'hover:text-surface-900'}
                >
                  {label}
                </button>
              ))}
            </div>
          ) : null}
          {agentFilter && findings ? (
            <BulkBar
              findings={findings}
              selected={selected}
              onSelect={setSelected}
              rejectReasons={overview?.reject_reasons ?? []}
              onDone={onBulkDone}
            />
          ) : null}

          {findings === null ? (
            <div className="flex items-center gap-2 py-8 text-sm text-surface-800/60">
              <Loader2 size={16} className="animate-spin" /> Yükleniyor…
            </div>
          ) : findings.length === 0 ? (
            <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-surface-200 py-10 text-center text-sm text-surface-800/60">
              <Inbox size={22} />
              {inboxTab !== 'decided'
                ? 'Bekleyen öneri yok. Ajanlar çalıştıkça buldukları buraya düşer; siz onaylamadan hiçbir şey CRM\'e girmez.'
                : 'Henüz karar verilmiş öneri yok.'}
            </div>
          ) : (
            <div className="space-y-5">
              {(inboxTab === 'lead_hunter' && groupMode === 'category'
                ? groupByCategory(findings, (id) => cats.find((c) => c.id === id)?.label ?? id)
                : groupByDay(findings)
              ).map((g) => (
                <div key={g.label}>
                  <div className="mb-2 flex items-baseline gap-2 border-b border-surface-200 pb-1.5">
                    {agentFilter ? (
                      <input
                        type="checkbox"
                        className="h-4 w-4 shrink-0 translate-y-[2px] accent-surface-900"
                        checked={g.items.every((f) => selected.has(f.id))}
                        ref={(el) => {
                          if (el) {
                            const n = g.items.filter((f) => selected.has(f.id)).length;
                            el.indeterminate = n > 0 && n < g.items.length;
                          }
                        }}
                        onChange={(e) => {
                          const next = new Set(selected);
                          for (const f of g.items) {
                            if (e.target.checked) next.add(f.id);
                            else next.delete(f.id);
                          }
                          setSelected(next);
                        }}
                        aria-label={`${g.label} grubunun tüm önerilerini seç`}
                      />
                    ) : null}
                    <p className="text-sm font-semibold text-surface-900">{g.label}</p>
                    <p className="font-mono text-xs text-surface-800/55">{g.items.length} öneri</p>
                  </div>
                  <div className="space-y-1.5">
                    {g.items.map((f) =>
                      agentFilter ? (
                        <div key={f.id} className="flex items-start gap-2.5">
                          <input
                            type="checkbox"
                            className="mt-[15px] h-4 w-4 shrink-0 accent-surface-900"
                            checked={selected.has(f.id)}
                            onChange={() => toggle(f.id)}
                            aria-label={`${f.title} seç`}
                          />
                          <div className="min-w-0 flex-1">
                            <FindingCard
                              collapsible
                              finding={f}
                              rejectReasons={overview?.reject_reasons ?? []}
                              onDecided={onDecided}
                              onOpenLead={onOpenLead}
                            />
                          </div>
                        </div>
                      ) : (
                        <FindingCard
                          key={f.id}
                          collapsible
                          finding={f}
                          rejectReasons={overview?.reject_reasons ?? []}
                          onDecided={onDecided}
                          onOpenLead={onOpenLead}
                        />
                      ),
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      ) : (
        <section className="space-y-3">
          {tokens ? (
            <div className="rounded-xl border border-surface-200 bg-white p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                <span className="font-medium text-surface-900">Ajanların bu ayki jeton kotası</span>
                <span className="text-surface-800/70">
                  {tokens.used.toLocaleString('tr-TR')} / {tokens.quota.toLocaleString('tr-TR')}
                </span>
              </div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-100" role="progressbar" aria-valuenow={tokenPct} aria-valuemin={0} aria-valuemax={100}>
                <div
                  className={`h-full rounded-full ${tokenPct >= 90 ? 'bg-rose-500' : tokenPct >= 70 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                  style={{ width: `${tokenPct}%` }}
                />
              </div>
              <p className="mt-1.5 text-xs text-surface-800/55">
                Sohbet asistanının kotasından ayrıdır. Kota biterse ajanlar ay sonuna kadar çalışmaz.
              </p>
            </div>
          ) : null}
          {overview === null ? (
            <div className="flex items-center gap-2 py-8 text-sm text-surface-800/60">
              <Loader2 size={16} className="animate-spin" /> Yükleniyor…
            </div>
          ) : (
            overview.agents.map((a) => <AgentCard key={a.key} agent={a} onChanged={onAgentChanged} />)
          )}
        </section>
      )}
    </div>
  );
}
