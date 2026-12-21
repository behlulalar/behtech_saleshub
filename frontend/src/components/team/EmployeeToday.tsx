/** Çalışanın Bugün ekranı: takibi gelenler, kendi görevleri, yeni verilen müşteriler. */
import { useCallback, useEffect, useState } from 'react';
import { Plus } from '../../ui-icons';
import { api } from '../../api';
import { useTeamCopy } from '../../teamCopy';
import type { MyDay, MyDayLead } from '../../types';
import StatusBadge from '../StatusBadge';
import TodayTasks from '../tasks/TodayTasks';
import ContactLogger from './ContactLogger';

const COUNT_KEYS = ['calls', 'messages', 'visits', 'demos', 'offers', 'payments'] as const;

export default function EmployeeToday({
  onOpenLead,
  onAddLead,
  onSeeAllLeads,
  onSeeAllTasks,
  refreshKey,
}: {
  onOpenLead: (leadId: number) => void;
  onAddLead: () => void;
  onSeeAllLeads: () => void;
  onSeeAllTasks: () => void;
  /** Değişince ekran yeniden yüklenir (müşteri kartı kapandı, kayıt eklendi). */
  refreshKey: unknown;
}) {
  const t = useTeamCopy();
  const [day, setDay] = useState<MyDay | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    try {
      setDay(await api.getMyDay());
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  if (!day) {
    return failed ? (
      <div className="py-16 text-center text-sm text-surface-800/70">
        <p>{t.loadFailed}</p>
        <button type="button" onClick={() => void load()} className="btn-secondary mt-3">
          {t.retry}
        </button>
      </div>
    ) : (
      <p className="py-6 text-sm text-surface-800/50">…</p>
    );
  }

  const done = COUNT_KEYS.filter((key) => day.counts[key] > 0);
  const section = (title: string, count: number, leads: MyDayLead[]) =>
    leads.length > 0 ? (
      <section className="mt-8">
        <div className="flex items-baseline gap-2 border-b border-surface-900 pb-1.5">
          <h3 className="eyebrow">{title}</h3>
          <span className="font-mono text-xs text-surface-500">{count}</span>
        </div>
        <ul>
          {leads.map((lead) => (
            <li key={lead.id} className="border-b border-dashed border-surface-300 py-3">
              <div className="mb-2 flex flex-wrap items-center gap-x-2 gap-y-1">
                <button type="button" onClick={() => onOpenLead(lead.id)} className="min-w-0 truncate text-left font-medium text-surface-900 hover:underline">
                  {lead.isletme_adi}
                </button>
                {lead.sehir ? <span className="text-xs text-surface-800/60">{lead.sehir}</span> : null}
                <span className="ml-auto flex items-center gap-2 text-xs text-surface-800/60">
                  {lead.note}
                  {lead.durum !== 'Yeni' ? <StatusBadge durum={lead.durum} size="xs" /> : null}
                </span>
              </div>
              <ContactLogger lead={lead} onLogged={() => void load()} onMessage={() => onOpenLead(lead.id)} />
            </li>
          ))}
        </ul>
      </section>
    ) : null;

  return (
    <div className="mx-auto w-full max-w-3xl pb-10" data-testid="employee-today">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-surface-800/75">
          {done.length === 0
            ? t.todayNone
            : done.map((key, i) => (
                <span key={key}>
                  {i > 0 ? ' · ' : ''}
                  <b className="font-semibold text-surface-900">{day.counts[key]}</b> {t.todayCounts[key]}
                </span>
              ))}
        </p>
        <button type="button" onClick={onAddLead} className="btn-primary px-3 py-1.5 text-sm">
          <Plus size={15} />
          {t.addLead}
        </button>
      </div>

      {section(t.followups, day.followups.length, day.followups)}
      <TodayTasks onOpenLead={onOpenLead} onSeeAll={onSeeAllTasks} onChanged={() => void load()} />
      {section(t.newLeads, day.new_total, day.new_leads)}
      {day.new_total > day.new_leads.length ? (
        <button type="button" onClick={onSeeAllLeads} className="mt-3 text-sm text-surface-800/70 underline hover:text-surface-900">
          {t.more.replace('{count}', String(day.new_total - day.new_leads.length))}
        </button>
      ) : null}
      {day.lead_total === 0 ? <p className="mt-8 text-sm text-surface-800/60">{t.noLeads}</p> : null}
      {day.lead_total > 0 && day.new_total === 0 && day.followups.length === 0 ? (
        <p className="mt-8 text-sm text-surface-800/60">{t.allDone}</p>
      ) : null}
    </div>
  );
}
