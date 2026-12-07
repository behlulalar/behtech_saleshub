/**
 * Görevler sayfası: kendi yapılacakların, tarihe göre gruplu (Things'in "Yakında" mantığı).
 */

import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { TaskItem } from '../../types';
import TaskQuickAdd from './TaskQuickAdd';
import TaskRow from './TaskRow';
import { dayDiff, localISO } from './taskDates';

type GroupKey = 'overdue' | 'today' | 'tomorrow' | 'thisWeek' | 'later' | 'noDateGroup';
const ORDER: GroupKey[] = ['overdue', 'today', 'tomorrow', 'thisWeek', 'later', 'noDateGroup'];

function groupOf(task: TaskItem, today: string): GroupKey {
  if (!task.due_date) return 'noDateGroup';
  const diff = dayDiff(today, task.due_date);
  if (diff < 0) return 'overdue';
  if (diff === 0) return 'today';
  if (diff === 1) return 'tomorrow';
  if (diff <= 7) return 'thisWeek';
  return 'later';
}

export default function TasksPage({ onOpenLead, onChanged }: { onOpenLead?: (leadId: number) => void; onChanged?: () => void }) {
  const { app } = useLocale();
  const t = app.tasks;
  const [view, setView] = useState<'open' | 'done'>('open');
  const [tasks, setTasks] = useState<TaskItem[] | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      setTasks(await api.listTasks({ view, limit: 500 }));
      setError('');
    } catch {
      setError(t.failed);
    }
  }, [view, t.failed]);

  useEffect(() => {
    setTasks(null);
    void load();
  }, [load]);

  const changed = () => {
    void load();
    onChanged?.();
  };

  const today = localISO();
  const groups = new Map<GroupKey, TaskItem[]>();
  (tasks ?? []).forEach((task) => {
    const key = groupOf(task, today);
    groups.set(key, [...(groups.get(key) ?? []), task]);
  });

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 pb-10" data-testid="tasks-page">
      <div className="flex items-center gap-1 border-b border-surface-200">
        {(['open', 'done'] as const).map((v) => (
          <button
            key={v}
            type="button"
            onClick={() => setView(v)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium ${
              view === v ? 'border-surface-900 text-surface-900' : 'border-transparent text-surface-800/55 hover:text-surface-900'
            }`}
          >
            {v === 'open' ? t.open : t.done}
          </button>
        ))}
      </div>

      {view === 'open' ? <TaskQuickAdd onCreated={changed} autoFocus /> : null}

      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      {tasks === null && !error ? <p className="py-6 text-sm text-surface-800/50">…</p> : null}

      {tasks && tasks.length === 0 ? (
        <p className="py-6 text-sm text-surface-800/60">{view === 'open' ? t.empty : t.emptyDone}</p>
      ) : null}

      {tasks && view === 'done' && tasks.length > 0 ? (
        <ul>
          {tasks.map((task) => (
            <TaskRow key={task.id} task={task} onChanged={changed} onOpenLead={onOpenLead} />
          ))}
        </ul>
      ) : null}

      {tasks && view === 'open'
        ? ORDER.filter((key) => groups.has(key)).map((key) => (
            <section key={key}>
              <div className="flex items-baseline gap-2 border-b border-surface-900 pb-1.5">
                <h3 className={`eyebrow ${key === 'overdue' ? 'text-red-700' : ''}`}>{t[key]}</h3>
                <span className="ml-auto font-mono text-xs text-surface-500">{groups.get(key)!.length}</span>
              </div>
              <ul>
                {groups.get(key)!.map((task) => (
                  <TaskRow key={task.id} task={task} onChanged={changed} onOpenLead={onOpenLead} />
                ))}
              </ul>
            </section>
          ))
        : null}
    </div>
  );
}
