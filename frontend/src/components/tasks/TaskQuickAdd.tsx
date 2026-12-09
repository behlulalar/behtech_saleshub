/**
 * Hızlı görev ekleme: yaz, Enter'a bas. Tarih kısayolları (Bugün / Yarın / Tarihsiz / tarih seç).
 */

import { useState } from 'react';
import { Loader2, Plus } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { TaskItem, TaskPriority } from '../../types';
import { addDays, localISO } from './taskDates';

type DueChoice = 'today' | 'tomorrow' | 'none' | 'pick';

export default function TaskQuickAdd({
  leadId,
  defaultDue = 'today',
  onCreated,
  autoFocus = false,
}: {
  leadId?: number;
  defaultDue?: 'today' | 'none';
  onCreated: (task: TaskItem) => void;
  autoFocus?: boolean;
}) {
  const { app } = useLocale();
  const t = app.tasks;
  const [title, setTitle] = useState('');
  const [due, setDue] = useState<DueChoice>(defaultDue);
  const [picked, setPicked] = useState(localISO());
  const [priority, setPriority] = useState<TaskPriority | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const dueDate = due === 'today' ? localISO() : due === 'tomorrow' ? addDays(localISO(), 1) : due === 'pick' ? picked : null;

  const submit = async () => {
    const clean = title.trim();
    if (!clean || busy) return;
    setBusy(true);
    setErr('');
    try {
      const task = await api.createTask({ title: clean, due_date: dueDate, ...(priority ? { priority } : {}), ...(leadId ? { lead_id: leadId } : {}) });
      setTitle('');
      setPriority(null);
      onCreated(task);
    } catch {
      setErr(t.failed);
    } finally {
      setBusy(false);
    }
  };

  const chip = (value: DueChoice, label: string) => (
    <button
      type="button"
      onClick={() => setDue(value)}
      aria-pressed={due === value}
      className={`rounded-full border px-2.5 py-0.5 text-xs transition ${
        due === value
          ? 'border-surface-900 bg-surface-900 text-white dark:border-surface-100 dark:bg-surface-100 dark:text-surface-900'
          : 'border-surface-200 text-surface-800/70 hover:border-surface-400'
      }`}
    >
      {label}
    </button>
  );

  return (
    <div className="space-y-2" data-testid="task-quick-add">
      <div className="flex items-center gap-2 border-b border-surface-300 pb-1.5 focus-within:border-surface-900">
        <Plus size={16} className="shrink-0 text-surface-500" />
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value.slice(0, 255))}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
              e.preventDefault();
              void submit();
            }
          }}
          placeholder={t.addPlaceholder}
          autoFocus={autoFocus}
          aria-label={t.addPlaceholder}
          className="min-w-0 flex-1 bg-transparent py-1 text-[15px] text-surface-900 placeholder:text-surface-800/40 focus:outline-none"
        />
        {busy ? <Loader2 size={14} className="animate-spin text-surface-500" /> : null}
        <button type="button" onClick={() => void submit()} disabled={!title.trim() || busy} className="btn-secondary px-2.5 py-1 text-xs disabled:opacity-40">
          {t.add}
        </button>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        {chip('today', t.dueToday)}
        {chip('tomorrow', t.dueTomorrow)}
        {chip('none', t.noDate)}
        {chip('pick', t.pickDate)}
        {due === 'pick' ? (
          <input
            type="date"
            value={picked}
            onChange={(e) => setPicked(e.target.value || localISO())}
            className="input-field w-auto px-2 py-0.5 text-xs"
            aria-label={t.date}
          />
        ) : null}
        <span className="mx-1 h-3 w-px bg-surface-300" aria-hidden />
        {(['dusuk', 'orta', 'yuksek'] as const).map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => setPriority(priority === p ? null : p)}
            aria-pressed={priority === p}
            title={t.priority}
            className={`rounded-full border px-2.5 py-0.5 text-xs transition ${
              priority === p
                ? p === 'yuksek'
                  ? 'border-red-600 bg-red-600 text-white'
                  : 'border-surface-900 bg-surface-900 text-white dark:border-surface-100 dark:bg-surface-100 dark:text-surface-900'
                : 'border-surface-200 text-surface-800/70 hover:border-surface-400'
            }`}
          >
            {t.priorities[p]}
          </button>
        ))}
        {err ? <span className="text-xs text-red-700">{err}</span> : null}
      </div>
    </div>
  );
}
