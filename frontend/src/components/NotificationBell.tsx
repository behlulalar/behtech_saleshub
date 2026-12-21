import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import type { AgentAlert, DashboardData, OutreachReply } from '../types';
import { AlertTriangle, Bell, Bot, X } from '../ui-icons';
import { formatDateTime } from './agents/agentUi';

/**
 * Üst çubuktaki bildirim ikonu. İki sekme:
 * - Hatırlatmalar: müşteriyle ilgili (sahipte WhatsApp'tan yazanlar; cevap bekleyenler, yaklaşan görüşme/demo/takip). Sahip ve personel.
 * - Ajanlar: sistemle ilgili (çalışmayan/hata veren ajanlar). Yalnız sahip.
 */

type Tab = 'reminders' | 'agents';

export default function NotificationBell({
  data,
  isOwner,
  onOpenLead,
  onOpenAgents,
}: {
  data: DashboardData | null;
  isOwner: boolean;
  onOpenLead: (leadId: number) => void;
  onOpenAgents?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<Tab>('reminders');
  const [alerts, setAlerts] = useState<AgentAlert[]>([]);
  const [replies, setReplies] = useState<OutreachReply[]>([]);

  const loadAlerts = useCallback(() => {
    if (!isOwner) return;
    api.getAgentAlerts().then((r) => setAlerts(r.alerts)).catch(() => setAlerts([]));
    api.getOutreachReplies().then((r) => setReplies(r.items)).catch(() => setReplies([]));
  }, [isOwner]);

  useEffect(() => {
    loadAlerts();
    const t = window.setInterval(loadAlerts, 5 * 60_000);
    return () => window.clearInterval(t);
  }, [loadAlerts]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  const waiting = data?.cevap_bekleyen_liste ?? [];
  const upcoming = (data?.otomasyon_bildirimleri ?? []).filter((n) => n.kind === 'yaklasan' || n.kind === 'bugun');
  const reminderCount = replies.length + waiting.length + upcoming.length;
  const total = reminderCount + alerts.length;

  const openLead = (id: number) => {
    setOpen(false);
    onOpenLead(id);
  };

  const tabBtn = (id: Tab, label: string, count: number) => (
    <button
      type="button"
      role="tab"
      aria-selected={tab === id}
      onClick={() => setTab(id)}
      className={`border-b-2 px-3 py-2 text-sm transition ${
        tab === id ? 'border-surface-900 font-medium text-surface-900' : 'border-transparent text-surface-800/60 hover:text-surface-900'
      }`}
    >
      {label} <span className="font-mono text-xs text-surface-500">{count}</span>
    </button>
  );

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="relative rounded-lg p-2 text-surface-800/70 transition hover:bg-surface-900/5 hover:text-surface-900"
        aria-label={`Bildirimler${total ? `, ${total} yeni` : ''}`}
        title="Bildirimler"
      >
        <Bell size={20} />
        {total > 0 ? (
          <span className="absolute right-0.5 top-0.5 min-w-[16px] rounded bg-surface-900 px-1 text-center font-mono text-[10px] leading-4 text-white">
            {total > 99 ? '99+' : total}
          </span>
        ) : null}
      </button>

      {open ? (
        <div className="fixed inset-0 z-50 flex items-start justify-end bg-black/25 p-3 pt-14 sm:p-5 sm:pt-16" onClick={() => setOpen(false)}>
          <div
            role="dialog"
            aria-label="Bildirimler"
            className="flex max-h-[80vh] w-full max-w-md flex-col overflow-hidden rounded-lg border border-surface-200 bg-card shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center border-b border-surface-200 pr-2">
              <div role="tablist" className="flex flex-1">
                {tabBtn('reminders', 'Hatırlatmalar', reminderCount)}
                {isOwner ? tabBtn('agents', 'Ajanlar', alerts.length) : null}
              </div>
              <button type="button" onClick={() => setOpen(false)} aria-label="Kapat" className="rounded p-1.5 text-surface-500 hover:bg-surface-900/5">
                <X size={16} />
              </button>
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto">
              {tab === 'reminders' ? (
                reminderCount === 0 ? (
                  <p className="px-4 py-8 text-center text-sm text-surface-800/60">Şu an hatırlatma yok.</p>
                ) : (
                  <>
                    {replies.length > 0 ? (
                      <section>
                        <h4 className="eyebrow px-4 pb-1 pt-3">WhatsApp'tan yazanlar</h4>
                        <ul>
                          {replies.map((r) => (
                            <li key={r.lead_id}>
                              <button type="button" onClick={() => openLead(r.lead_id)} className="w-full px-4 py-2 text-left hover:bg-surface-900/5">
                                <span className="block truncate text-sm font-medium text-surface-900">{r.lead_name}</span>
                                <span className={`block truncate text-xs ${r.kind === 'demo' ? 'text-emerald-700' : 'text-surface-800/60'}`}>{r.text}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </section>
                    ) : null}
                    {upcoming.length > 0 ? (
                      <section>
                        <h4 className="eyebrow px-4 pb-1 pt-3">Yaklaşanlar</h4>
                        <ul>
                          {upcoming.map((n) => (
                            <li key={`${n.id}-${n.type}-${n.date}`}>
                              <button type="button" onClick={() => openLead(n.id)} className="w-full px-4 py-2 text-left hover:bg-surface-900/5">
                                <span className="block truncate text-sm font-medium text-surface-900">{n.isletme_adi}</span>
                                <span className="block truncate text-xs text-surface-800/60">{n.message}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </section>
                    ) : null}
                    {waiting.length > 0 ? (
                      <section>
                        <h4 className="eyebrow px-4 pb-1 pt-3">Cevap bekleyenler ({data?.cevap_bekleyen_gun ?? 3}+ gün)</h4>
                        <ul>
                          {[...waiting].sort((a, b) => b.days_waiting - a.days_waiting).map((w) => (
                            <li key={`${w.id}-${w.last_contact_date}`}>
                              <button type="button" onClick={() => openLead(w.id)} className="flex w-full items-center gap-3 px-4 py-2 text-left hover:bg-surface-900/5">
                                <span className="min-w-0 flex-1">
                                  <span className="block truncate text-sm font-medium text-surface-900">{w.isletme_adi}</span>
                                  <span className="block truncate text-xs text-surface-800/60">{w.category_label}{w.detail ? ` · ${w.detail}` : ''}</span>
                                </span>
                                <span className="shrink-0 font-mono text-xs text-red-700">{w.days_waiting} gün</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </section>
                    ) : null}
                  </>
                )
              ) : alerts.length === 0 ? (
                <p className="px-4 py-8 text-center text-sm text-surface-800/60">Ajanlarda sorun yok.</p>
              ) : (
                <ul className="divide-y divide-surface-100">
                  {alerts.map((a) => (
                    <li key={`${a.agent_key}-${a.run_id ?? a.at}`} className="px-4 py-3">
                      <div className="flex items-start gap-2">
                        {a.level === 'info' ? (
                          <Bot size={15} className="mt-0.5 shrink-0 text-surface-500" />
                        ) : (
                          <AlertTriangle size={15} className={`mt-0.5 shrink-0 ${a.level === 'error' ? 'text-red-600' : 'text-amber-600'}`} />
                        )}
                        <div className="min-w-0">
                          <p className="text-sm text-surface-900">
                            <span className="font-semibold">{a.label}:</span> {a.title}
                          </p>
                          {a.reasons.length ? (
                            <ul className="mt-1 space-y-0.5 text-xs text-surface-800/60">
                              {a.reasons.map((r, i) => (
                                <li key={i}>• {r}</li>
                              ))}
                            </ul>
                          ) : null}
                          {a.at ? <p className="mt-1 text-[11px] text-surface-500">{formatDateTime(a.at)}</p> : null}
                        </div>
                      </div>
                    </li>
                  ))}
                  {onOpenAgents ? (
                    <li className="px-4 py-2 text-right">
                      <button type="button" onClick={() => { setOpen(false); onOpenAgents(); }} className="text-xs font-medium text-surface-900 underline">
                        Ajanlara git
                      </button>
                    </li>
                  ) : null}
                </ul>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
