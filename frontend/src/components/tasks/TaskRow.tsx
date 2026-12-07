/**
 * Tek görev satırı: yuvarlak tamamla kutusu, başlık, tarih/tekrar/müşteri bilgisi.
 * Başlığa tıklayınca satır içinde düzenleme açılır.
 */

import { useState } from 'react';
import { Check, Loader2, RefreshCw, Trash2 } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { TaskItem, TaskPriority, TaskRecurrence } from '../../types';
import { dayDiff, localISO, shortDate } from './taskDates';

const PRIORITIES: TaskPriority[] = ['dusuk', 'orta', 'yuksek'];
const RECURRENCES: TaskRecurrence[] = ['none', 'daily', 'weekdays', 'weekly', 'monthly'];

export default function TaskRow({
  task,
  onChanged,
  onOpenLead,
  hideLead = false,
}: {
  task: TaskItem;
  /** Görev değişti (tamamlandı, düzenlendi, kaldırıldı); liste yeniden yüklenir. */
  onChanged: () => void;
  onOpenLead?: (leadId: number) => void;
  hideLead?: boolean;
}) {
  const { app, locale } = useLocale();
  const t = app.tasks;
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState('');
  const [note, setNote] = useState('');
  const [draft, setDraft] = useState({
    title: task.title,
    description: task.description,
    due_date: task.due_date ?? '',
    due_time: task.due_time,
    priority: task.priority,
    recurrence: task.recurrence,
  });

  const today = localISO();
  const late = !task.completed && task.due_date ? dayDiff(task.due_date, today) : 0;
  const dueLabel = !task.due_date
    ? null
    : late > 0
      ? t.lateDays.replace('{days}', String(late))
      : task.due_date === today
        ? t.dueToday
        : dayDiff(today, task.due_date) === 1
          ? t.dueTomorrow
          : shortDate(task.due_date, locale);

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setErr('');
    try {
      await fn();
      onChanged();
    } catch {
      setErr(t.failed);
    } finally {
      setBusy(false);
    }
  };

  const toggle = () =>
    run(async () => {
      if (task.completed) {
        await api.reopenTask(task.id);
        return;
      }
      const res = await api.completeTask(task.id);
      if (res.next_task?.due_date) setNote(t.nextCreated.replace('{date}', shortDate(res.next_task.due_date, locale)));
    });

  const save = () =>
    run(async () => {
      await api.updateTask(task.id, {
        title: draft.title.trim() || task.title,
        description: draft.description,
        due_time: draft.due_date ? draft.due_time : '',
        priority: draft.priority,
        recurrence: draft.recurrence,
        ...(draft.due_date ? { due_date: draft.due_date } : { clear_due_date: true }),
      });
      setEditing(false);
    });

  const remove = () => {
    if (!window.confirm(t.removeConfirm)) return;
    void run(() => api.archiveTask(task.id));
  };

  return (
    <li className="border-b border-surface-200 py-2.5" data-testid="task-row">
      <div className="grid grid-cols-[22px_minmax(0,1fr)] items-start gap-3">
        <button
          type="button"
          onClick={() => void toggle()}
          disabled={busy}
          aria-label={task.completed ? t.markOpen : t.markDone}
          title={task.completed ? t.markOpen : t.markDone}
          className={`mt-0.5 flex h-[18px] w-[18px] items-center justify-center rounded-full border transition ${
            task.completed
              ? 'border-surface-900 bg-surface-900 text-white dark:border-surface-100 dark:bg-surface-100 dark:text-surface-900'
              : task.priority === 'yuksek'
                ? 'border-red-500 hover:bg-red-50'
                : 'border-surface-400 hover:border-surface-900'
          }`}
        >
          {busy ? <Loader2 size={10} className="animate-spin" /> : task.completed ? <Check size={11} /> : null}
        </button>

        <div className="min-w-0">
          {!editing ? (
            <>
              <button
                type="button"
                onClick={() => setEditing(true)}
                className={`block w-full truncate text-left text-[15px] ${
                  task.completed ? 'text-surface-800/45 line-through' : 'font-medium text-surface-900'
                }`}
              >
                {task.title}
              </button>
              <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[13px] text-surface-800/60">
                {dueLabel ? (
                  <span className={`font-mono text-xs ${late > 0 ? 'text-red-700' : ''}`}>
                    {dueLabel}
                    {task.due_time ? ` · ${task.due_time}` : ''}
                  </span>
                ) : null}
                {task.recurrence !== 'none' ? (
                  <span className="inline-flex items-center gap-1 text-xs" title={t.recurrences[task.recurrence]}>
                    <RefreshCw size={11} />
                    {t.recurrences[task.recurrence]}
                  </span>
                ) : null}
                {!hideLead && task.lead_id && task.lead_name ? (
                  onOpenLead ? (
                    <button type="button" onClick={() => onOpenLead(task.lead_id!)} className="truncate underline-offset-2 hover:underline">
                      {task.lead_name}
                    </button>
                  ) : (
                    <span className="truncate">{task.lead_name}</span>
                  )
                ) : null}
                {task.description ? <span className="truncate text-surface-800/45">{task.description.split('\n')[0]}</span> : null}
              </p>
              {note ? <p className="mt-1 text-xs text-emerald-700">{note}</p> : null}
            </>
          ) : (
            <div className="space-y-2.5 pt-0.5" data-testid="task-editor">
              <input
                value={draft.title}
                onChange={(e) => setDraft({ ...draft, title: e.target.value.slice(0, 255) })}
                aria-label={t.title}
                autoFocus
                className="input-field text-[15px] font-medium"
              />
              <textarea
                value={draft.description}
                onChange={(e) => setDraft({ ...draft, description: e.target.value.slice(0, 5000) })}
                placeholder={t.notesPlaceholder}
                aria-label={t.notes}
                rows={2}
                className="input-field resize-y text-sm"
              />
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <label className="text-xs text-surface-800/60">
                  {t.date}
                  <input
                    type="date"
                    value={draft.due_date}
                    onChange={(e) => setDraft({ ...draft, due_date: e.target.value })}
                    className="input-field mt-1 text-sm"
                  />
                </label>
                <label className="text-xs text-surface-800/60">
                  {t.time}
                  <input
                    type="time"
                    value={draft.due_time}
                    disabled={!draft.due_date}
                    onChange={(e) => setDraft({ ...draft, due_time: e.target.value })}
                    className="input-field mt-1 text-sm disabled:opacity-40"
                  />
                </label>
                <label className="text-xs text-surface-800/60">
                  {t.priority}
                  <select
                    value={draft.priority}
                    onChange={(e) => setDraft({ ...draft, priority: e.target.value as TaskPriority })}
                    className="input-field mt-1 text-sm"
                  >
                    {PRIORITIES.map((p) => (
                      <option key={p} value={p}>
                        {t.priorities[p]}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-xs text-surface-800/60">
                  {t.repeat}
                  <select
                    value={draft.recurrence}
                    onChange={(e) => setDraft({ ...draft, recurrence: e.target.value as TaskRecurrence })}
                    className="input-field mt-1 text-sm"
                  >
                    {RECURRENCES.map((r) => (
                      <option key={r} value={r}>
                        {t.recurrences[r]}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => void save()} disabled={busy} className="btn-primary px-3 py-1.5 text-sm">
                  {t.save}
                </button>
                <button type="button" onClick={() => setEditing(false)} disabled={busy} className="btn-secondary px-3 py-1.5 text-sm">
                  {t.cancel}
                </button>
                <button
                  type="button"
                  onClick={remove}
                  disabled={busy}
                  className="ml-auto inline-flex items-center gap-1 text-xs text-surface-800/55 hover:text-red-700"
                >
                  <Trash2 size={12} />
                  {t.remove}
                </button>
              </div>
            </div>
          )}
          {err ? <p className="mt-1 text-xs text-red-700">{err}</p> : null}
        </div>
      </div>
    </li>
  );
}
