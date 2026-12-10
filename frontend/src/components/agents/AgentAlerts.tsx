import { useEffect, useState } from 'react';
import { api } from '../../api';
import type { AgentAlert } from '../../types';
import { AlertTriangle, Bot, ChevronDown, ChevronUp } from '../../ui-icons';
import { formatDateTime } from './agentUi';
import { readDashboardSectionOpen, writeDashboardSectionOpen } from '../../utils/dashboardSectionPrefs';

const LEVEL: Record<AgentAlert['level'], { dot: string; text: string }> = {
  error: { dot: 'bg-red-500', text: 'text-red-700' },
  warning: { dot: 'bg-amber-500', text: 'text-amber-800' },
  info: { dot: 'bg-surface-800/30', text: 'text-surface-900' },
};

/** Panoda: açık ajanlardan çalışmayan, hata veren ya da öneri çıkarmayanlar ve nedeni. Yalnız sahibe. */
export default function AgentAlerts({ onOpenAgents }: { onOpenAgents?: () => void }) {
  const [alerts, setAlerts] = useState<AgentAlert[] | null>(null);
  const [open, setOpen] = useState(() => readDashboardSectionOpen('agentAlerts'));

  useEffect(() => {
    let alive = true;
    api
      .getAgentAlerts()
      .then((res) => alive && setAlerts(res.alerts))
      .catch(() => alive && setAlerts([]));
    return () => {
      alive = false;
    };
  }, []);

  if (!alerts || alerts.length === 0) return null;
  const hasProblem = alerts.some((a) => a.level !== 'info');

  return (
    <div className="card overflow-hidden border-brand-100" data-testid="agent-alerts">
      <div className="border-b border-surface-200 bg-brand-50/40 px-3 py-2 lg:px-4 lg:py-2.5">
        <button
          type="button"
          onClick={() =>
            setOpen((v) => {
              writeDashboardSectionOpen('agentAlerts', !v);
              return !v;
            })
          }
          className="flex w-full items-center gap-2 rounded-lg text-left transition hover:bg-brand-50/80 lg:gap-2.5"
          aria-expanded={open}
        >
          {hasProblem ? (
            <AlertTriangle size={16} className="shrink-0 text-amber-600" />
          ) : (
            <Bot size={16} className="shrink-0 text-brand-500" />
          )}
          <h3 className="eyebrow min-w-0 flex-1">Ajan bildirimleri</h3>
          <span className="rounded bg-white px-2 py-0.5 text-xs font-medium tabular-nums text-surface-800/60">
            {alerts.length}
          </span>
          <span className="shrink-0 text-surface-800/40" aria-hidden>
            {open ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
          </span>
        </button>
      </div>
      {open ? (
        <div className="divide-y divide-surface-100">
          {alerts.map((a) => (
            <div key={`${a.agent_key}-${a.run_id ?? a.at}`} className="px-3.5 py-2.5 lg:px-4 lg:py-3">
              <div className="flex items-start gap-2">
                <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${LEVEL[a.level].dot}`} aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className={`text-sm ${LEVEL[a.level].text}`}>
                    <span className="font-semibold">{a.label}:</span> {a.title}
                  </p>
                  {a.reasons.length ? (
                    <ul className="mt-1 space-y-0.5 text-xs text-surface-800/60">
                      {a.reasons.map((r, i) => (
                        <li key={i}>• {r}</li>
                      ))}
                    </ul>
                  ) : null}
                  <p className="mt-1 text-[11px] text-surface-800/45">{formatDateTime(a.at)}</p>
                </div>
              </div>
            </div>
          ))}
          {onOpenAgents ? (
            <div className="px-3.5 py-2 text-right lg:px-4">
              <button type="button" onClick={onOpenAgents} className="text-xs font-medium text-brand-700 hover:underline">
                Ajanlara git
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
