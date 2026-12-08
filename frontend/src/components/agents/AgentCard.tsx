import { useState } from 'react';
import { api } from '../../api';
import { ChevronDown, ChevronUp, Pencil } from '../../ui-icons';
import type { AgentInfo, AgentMode, AgentRunItem } from '../../types';
import HunterTargets from './HunterTargets';
import { MODE_HINT, MODE_LABEL, RESOURCE_LABEL, RUN_STATUS, formatDateTime, scheduleText } from './agentUi';

interface Props {
  agent: AgentInfo;
  onChanged: (updated: AgentInfo) => void;
}

const MODES: AgentMode[] = ['off', 'shadow', 'on'];

export default function AgentCard({ agent: a, onChanged }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [editingSchedule, setEditingSchedule] = useState(false);
  const [schedule, setSchedule] = useState(a.schedule);
  const [runs, setRuns] = useState<AgentRunItem[] | null>(null);
  const [showRuns, setShowRuns] = useState(false);

  const save = async (patch: Parameters<typeof api.patchAgent>[1]) => {
    setBusy(true);
    setError('');
    try {
      onChanged(await api.patchAgent(a.key, patch));
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kaydedilemedi');
      return false;
    } finally {
      setBusy(false);
    }
  };

  const toggleRuns = async () => {
    const next = !showRuns;
    setShowRuns(next);
    if (next && runs === null) {
      try {
        setRuns(await api.getAgentRuns(a.key, 10));
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Çalışmalar yüklenemedi');
        setRuns([]);
      }
    }
  };

  const budgets = Object.entries(a.today).filter(([, b]) => b.limit > 0);
  const tokensMonth = a.month_spent.tokens ?? 0;

  return (
    <article className="rounded-xl border border-surface-200 bg-white p-4" data-testid="agent-card">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-surface-900">{a.label}</h3>
          <p className="mt-0.5 text-sm text-surface-800/70">{a.description}</p>
        </div>
        <div role="radiogroup" aria-label={`${a.label} modu`} className="inline-flex rounded-lg border border-surface-200 p-0.5">
          {MODES.map((m) => {
            const on = a.mode === m;
            const blocked = m !== 'off' && !a.implemented;
            return (
              <button
                key={m}
                type="button"
                role="radio"
                aria-checked={on}
                disabled={busy || blocked || on}
                title={blocked ? 'Bu ajan henüz yazılmadı' : MODE_HINT[m]}
                onClick={() => void save({ mode: m })}
                className={`rounded-md px-3 py-1 text-xs transition ${
                  on ? 'bg-surface-900 font-semibold text-white' : 'text-surface-800/70 hover:bg-surface-100'
                } disabled:cursor-not-allowed ${blocked ? 'opacity-40' : ''}`}
              >
                {MODE_LABEL[m]}
              </button>
            );
          })}
        </div>
      </div>

      {!a.implemented ? (
        <p className="mt-2 rounded-lg bg-surface-50 px-3 py-2 text-xs text-surface-800/65">
          Bu ajan henüz yazılmadı; sırası gelince açılabilecek.
        </p>
      ) : a.mode === 'shadow' ? (
        <p className="mt-2 text-xs text-surface-800/60">{MODE_HINT.shadow}</p>
      ) : null}

      <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <dt className="text-xs text-surface-800/50">Takvim</dt>
          <dd className="flex items-center gap-1.5 text-surface-900">
            {editingSchedule ? (
              <form
                className="flex items-center gap-1.5"
                onSubmit={(e) => {
                  e.preventDefault();
                  void save({ schedule }).then((ok) => ok && setEditingSchedule(false));
                }}
              >
                <input
                  className="input-field w-32 py-1 font-mono text-xs"
                  value={schedule}
                  onChange={(e) => setSchedule(e.target.value)}
                  aria-label="Takvim (cron)"
                  title="dakika saat gün ay haftanın-günü — ör. 0 4 * * *"
                />
                <button type="submit" className="text-xs text-brand-700 hover:underline" disabled={busy}>
                  Kaydet
                </button>
                <button
                  type="button"
                  className="text-xs text-surface-800/60 hover:underline"
                  onClick={() => {
                    setSchedule(a.schedule);
                    setEditingSchedule(false);
                  }}
                >
                  Vazgeç
                </button>
              </form>
            ) : (
              <>
                {scheduleText(a.schedule)}
                <button
                  type="button"
                  className="text-surface-800/45 hover:text-surface-900"
                  aria-label="Takvimi düzenle"
                  onClick={() => setEditingSchedule(true)}
                >
                  <Pencil size={13} />
                </button>
              </>
            )}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-surface-800/50">Bekleyen öneri</dt>
          <dd className="text-surface-900">{a.pending}</dd>
        </div>
        <div>
          <dt className="text-xs text-surface-800/50">Onay oranı (30 gün)</dt>
          <dd className="text-surface-900">
            {a.approval_rate_30d == null ? '—' : `%${Math.round(a.approval_rate_30d * 100)}`}
            {a.decided_30d ? <span className="text-surface-800/50"> · {a.decided_30d} karar</span> : null}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-surface-800/50">Son çalışma</dt>
          <dd className="flex flex-wrap items-center gap-1.5 text-surface-900">
            {a.last_run ? (
              <>
                <span className={`rounded px-1.5 py-0.5 text-xs ${RUN_STATUS[a.last_run.status].cls}`}>
                  {RUN_STATUS[a.last_run.status].label}
                </span>
                <span className="text-xs text-surface-800/55">{formatDateTime(a.last_run.started_at)}</span>
              </>
            ) : (
              '—'
            )}
          </dd>
        </div>
      </dl>

      {budgets.length || tokensMonth ? (
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-surface-800/60">
          {budgets.map(([res, b]) => (
            <span key={res}>
              Bugün {RESOURCE_LABEL[res] ?? res}: <span className="text-surface-900">{b.used}/{b.limit}</span>
            </span>
          ))}
          {tokensMonth ? (
            <span>
              Bu ay jeton: <span className="text-surface-900">{tokensMonth.toLocaleString('tr-TR')}</span>
            </span>
          ) : null}
        </div>
      ) : null}

      {a.key === 'lead_hunter' && a.implemented ? <HunterTargets agent={a} onChanged={onChanged} /> : null}

      {error ? <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p> : null}

      <button
        type="button"
        className="mt-3 inline-flex items-center gap-1 text-xs text-surface-800/60 hover:text-surface-900"
        onClick={() => void toggleRuns()}
        aria-expanded={showRuns}
      >
        {showRuns ? <ChevronUp size={14} /> : <ChevronDown size={14} />} Çalışma günlüğü
      </button>
      {showRuns ? (
        runs === null ? (
          <p className="mt-2 text-xs text-surface-800/55">Yükleniyor…</p>
        ) : runs.length === 0 ? (
          <p className="mt-2 text-xs text-surface-800/55">Henüz çalışmadı.</p>
        ) : (
          <ul className="mt-2 space-y-2">
            {runs.map((r) => (
              <li key={r.id} className="rounded-lg border border-surface-100 px-3 py-2 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded px-1.5 py-0.5 ${RUN_STATUS[r.status].cls}`}>{RUN_STATUS[r.status].label}</span>
                  <span className="text-surface-800/55">{formatDateTime(r.started_at)}</span>
                  {r.mode === 'shadow' ? <span className="text-surface-800/55">· gölge</span> : null}
                  <span className="text-surface-800/55">
                    · {r.findings_created} öneri{r.findings_skipped_duplicate ? `, ${r.findings_skipped_duplicate} tekrar atlandı` : ''}
                  </span>
                  {r.error_code ? <span className="text-rose-700">· {r.error_code}</span> : null}
                </div>
                {r.log?.length ? (
                  <ul className="mt-1.5 space-y-0.5 text-surface-800/70">
                    {r.log.slice(-8).map((l, i) => (
                      <li key={i}>{l.msg}</li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ul>
        )
      ) : null}
    </article>
  );
}
