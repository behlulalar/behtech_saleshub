/** Sahibin Ekip sayfası: kişi başına müşteri, temas ve sonuç sayıları; çalışanların son yaptıkları. */
import { useCallback, useEffect, useState } from 'react';
import { Users } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import { useTeamCopy } from '../../teamCopy';
import type { TeamMemberRow, TeamOverview } from '../../types';

const COLS = ['leads', 'new_leads', 'calls', 'messages', 'visits', 'demos', 'offers', 'payments', 'overdue_tasks'] as const;
const PERIODS = [1, 7, 30];

export default function TeamPage({
  onOpenLead,
  onShowLeads,
  onManageEmployees,
  refreshKey,
}: {
  onOpenLead: (leadId: number) => void;
  /** Kişinin müşterilerini listede açar ("none": sahibindekiler). */
  onShowLeads: (assignee: string) => void;
  onManageEmployees: () => void;
  refreshKey: unknown;
}) {
  const t = useTeamCopy();
  const { locale } = useLocale();
  const [days, setDays] = useState(7);
  const [data, setData] = useState<TeamOverview | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.getTeam(days));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [days]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  const when = (value: string) =>
    new Date(`${value}Z`).toLocaleString(locale === 'en' ? 'en-GB' : 'tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

  const subtitle = (m: TeamMemberRow) => {
    if (m.is_owner) return t.owner;
    if (!m.email_verified) return t.notVerified;
    return m.last_activity_at ? `${t.lastSeen}: ${when(m.last_activity_at)}` : t.never;
  };

  const cell = (m: TeamMemberRow, key: (typeof COLS)[number]) => {
    const value = m[key];
    if (key === 'leads') {
      return (
        <button type="button" onClick={() => onShowLeads(m.is_owner ? 'none' : String(m.id))} className="font-mono text-surface-900 underline decoration-surface-300 underline-offset-4 hover:decoration-surface-900">
          {value}
        </button>
      );
    }
    const tone = value === 0 ? 'text-surface-400' : key === 'overdue_tasks' ? 'font-semibold text-red-700' : 'text-surface-900';
    return <span className={`font-mono ${tone}`}>{value}</span>;
  };

  return (
    <div className="w-full space-y-8 pb-10" data-testid="team-page">
      <div className="flex flex-wrap items-center gap-3">
        <div className="tabs-secondary" role="tablist" aria-label={t.team}>
          {PERIODS.map((p) => (
            <button key={p} type="button" role="tab" aria-selected={days === p} onClick={() => setDays(p)} className="tab-secondary">
              {t.periods[p]}
            </button>
          ))}
        </div>
        <button type="button" onClick={onManageEmployees} className="btn-secondary ml-auto px-3 py-1.5 text-sm">
          <Users size={15} />
          {t.addMember}
        </button>
      </div>

      {failed ? (
        <p className="text-sm text-surface-800/70">
          {t.loadFailed}{' '}
          <button type="button" onClick={() => void load()} className="underline">
            {t.retry}
          </button>
        </p>
      ) : null}

      {data ? (
        <>
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-900 text-left">
                  <th className="eyebrow py-2 pr-4 font-normal">{t.assignee}</th>
                  {COLS.map((key) => (
                    <th key={key} className="eyebrow whitespace-nowrap px-2 py-2 text-right font-normal">
                      {t.cols[key]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.members.map((m) => (
                  <tr key={m.id} className="border-b border-dashed border-surface-300">
                    <td className="py-3 pr-4">
                      <p className="font-medium text-surface-900">{m.name}</p>
                      <p className="text-xs text-surface-800/55">{subtitle(m)}</p>
                    </td>
                    {COLS.map((key) => (
                      <td key={key} className="px-2 py-3 text-right">
                        {cell(m, key)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <ul className="space-y-5 md:hidden">
            {data.members.map((m) => (
              <li key={m.id} className="border-b border-dashed border-surface-300 pb-4">
                <p className="font-medium text-surface-900">{m.name}</p>
                <p className="text-xs text-surface-800/55">{subtitle(m)}</p>
                <dl className="mt-2 grid grid-cols-3 gap-x-4 gap-y-1.5 text-sm">
                  {COLS.map((key) => (
                    <div key={key} className="flex items-baseline justify-between gap-2">
                      <dt className="text-xs text-surface-800/60">{t.cols[key]}</dt>
                      <dd>{cell(m, key)}</dd>
                    </div>
                  ))}
                </dl>
              </li>
            ))}
          </ul>

          {data.members.length === 1 ? <p className="text-sm text-surface-800/60">{t.noEmployees}</p> : (
            <section>
              <h3 className="eyebrow border-b border-surface-900 pb-1.5">{t.feed}</h3>
              {data.feed.length === 0 ? <p className="py-3 text-sm text-surface-800/60">{t.feedEmpty}</p> : (
                <ul>
                  {data.feed.map((f) => (
                    <li key={f.id} className="flex flex-wrap items-baseline gap-x-2 border-b border-dashed border-surface-300 py-2 text-sm">
                      <span className="font-medium text-surface-900">{f.actor_name}</span>
                      <button type="button" onClick={() => onOpenLead(f.lead_id)} className="text-left text-surface-900 hover:underline">
                        {f.lead_name}
                      </button>
                      <span className="text-surface-800/70">{[f.title, f.description].filter(Boolean).join(': ')}</span>
                      <time className="ml-auto font-mono text-[11px] text-surface-500">{when(f.created_at)}</time>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}
        </>
      ) : failed ? null : (
        <p className="text-sm text-surface-800/50">…</p>
      )}
    </div>
  );
}
