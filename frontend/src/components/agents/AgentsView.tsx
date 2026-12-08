import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api';
import { Inbox, Loader2, RefreshCw } from '../../ui-icons';
import type { AgentFindingItem, AgentInfo, AgentKey, AgentsOverview } from '../../types';
import AgentCard from './AgentCard';
import FindingCard from './FindingCard';

interface Props {
  onOpenLead: (leadId: number) => void;
}

type Tab = 'inbox' | 'agents';
type StatusFilter = 'new' | 'decided';

const DECIDED = 'approved,edited,rejected,expired';

export default function AgentsView({ onOpenLead }: Props) {
  const [tab, setTab] = useState<Tab>('inbox');
  const [overview, setOverview] = useState<AgentsOverview | null>(null);
  const [findings, setFindings] = useState<AgentFindingItem[] | null>(null);
  const [status, setStatus] = useState<StatusFilter>('new');
  const [agentFilter, setAgentFilter] = useState<AgentKey | ''>('');
  const [error, setError] = useState('');
  const [bulkBusy, setBulkBusy] = useState(false);

  const loadOverview = useCallback(async () => {
    try {
      setOverview(await api.getAgents());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ajanlar yüklenemedi');
    }
  }, []);

  const loadFindings = useCallback(async () => {
    setFindings(null);
    try {
      setFindings(await api.getAgentFindings(status === 'new' ? 'new' : DECIDED, agentFilter || undefined));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Öneriler yüklenemedi');
      setFindings([]);
    }
  }, [status, agentFilter]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    void loadFindings();
  }, [loadFindings]);

  const onDecided = (updated: AgentFindingItem) => {
    setFindings((list) => (list ? list.map((f) => (f.id === updated.id ? updated : f)) : list));
    void loadOverview();
  };

  const onAgentChanged = (updated: AgentInfo) => {
    setOverview((o) => (o ? { ...o, agents: o.agents.map((a) => (a.key === updated.key ? updated : a)) } : o));
  };

  const rejectAllFromAgent = async () => {
    if (!agentFilter || !overview) return;
    const agent = overview.agents.find((a) => a.key === agentFilter);
    if (!window.confirm(`${agent?.label ?? 'Bu ajan'} için bekleyen tüm öneriler reddedilsin mi? Bunlar bir daha önerilmez.`)) return;
    setBulkBusy(true);
    try {
      await api.rejectPendingFromAgent(agentFilter, 'diger', 'Toplu ret');
      await Promise.all([loadFindings(), loadOverview()]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reddedilemedi');
    } finally {
      setBulkBusy(false);
    }
  };

  const pendingTotal = overview?.agents.reduce((n, a) => n + a.pending, 0) ?? 0;
  const tokens = overview?.tokens;
  const tokenPct = tokens && tokens.quota ? Math.min(100, Math.round((tokens.used / tokens.quota) * 100)) : 0;
  const pendingOfFilter = agentFilter ? overview?.agents.find((a) => a.key === agentFilter)?.pending ?? 0 : 0;

  return (
    <div className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div role="tablist" aria-label="Ajanlar" className="inline-flex rounded-lg border border-surface-200 p-0.5">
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
              className={`rounded-md px-3 py-1.5 text-sm transition ${
                tab === id ? 'bg-surface-900 font-semibold text-white' : 'text-surface-800/70 hover:bg-surface-100'
              }`}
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
          <div className="flex flex-wrap items-center gap-2">
            <select
              className="input-field w-auto py-1.5 text-sm"
              value={status}
              onChange={(e) => setStatus(e.target.value as StatusFilter)}
              aria-label="Durum"
            >
              <option value="new">Bekleyenler</option>
              <option value="decided">Karar verilenler</option>
            </select>
            <select
              className="input-field w-auto py-1.5 text-sm"
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value as AgentKey | '')}
              aria-label="Ajan"
            >
              <option value="">Tüm ajanlar</option>
              {overview?.agents.map((a) => (
                <option key={a.key} value={a.key}>
                  {a.label}
                </option>
              ))}
            </select>
            {status === 'new' && agentFilter && pendingOfFilter > 0 ? (
              <button
                type="button"
                className="ml-auto text-xs text-rose-700 hover:underline disabled:opacity-50"
                onClick={() => void rejectAllFromAgent()}
                disabled={bulkBusy}
              >
                Bu ajanın bekleyenlerini reddet ({pendingOfFilter})
              </button>
            ) : null}
          </div>

          {findings === null ? (
            <div className="flex items-center gap-2 py-8 text-sm text-surface-800/60">
              <Loader2 size={16} className="animate-spin" /> Yükleniyor…
            </div>
          ) : findings.length === 0 ? (
            <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-surface-200 py-10 text-center text-sm text-surface-800/60">
              <Inbox size={22} />
              {status === 'new'
                ? 'Bekleyen öneri yok. Ajanlar çalıştıkça buldukları buraya düşer; siz onaylamadan hiçbir şey CRM\'e girmez.'
                : 'Henüz karar verilmiş öneri yok.'}
            </div>
          ) : (
            <div className="space-y-3">
              {findings.map((f) => (
                <FindingCard
                  key={f.id}
                  finding={f}
                  rejectReasons={overview?.reject_reasons ?? []}
                  onDecided={onDecided}
                  onOpenLead={onOpenLead}
                />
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
