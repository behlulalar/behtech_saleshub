/**
 * Bugün ekranındaki "Yapılacaklarım" bölümü: gecikmiş + bugünkü görevler ve hızlı ekleme.
 */

import { useCallback, useEffect, useState } from 'react';
import { useTasksChanged } from './taskEvents';
import { ArrowRight } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { TaskItem } from '../../types';
import TaskQuickAdd from './TaskQuickAdd';
import TaskRow from './TaskRow';

export default function TodayTasks({
  onOpenLead,
  onSeeAll,
  onChanged,
  onCount,
}: {
  onOpenLead?: (leadId: number) => void;
  onSeeAll?: () => void;
  onChanged?: () => void;
  /** Gecikmiş + bugünkü açık görev sayısı (Bugün cümlesi için). */
  onCount?: (count: number) => void;
}) {
  const { app } = useLocale();
  const t = app.tasks;
  const [tasks, setTasks] = useState<TaskItem[] | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await api.getTasksToday();
      const list = [...data.overdue, ...data.today];
      setTasks(list);
      onCount?.(list.length);
    } catch {
      setTasks([]);
    }
  }, [onCount]);

  useEffect(() => {
    void load();
  }, [load]);
  useTasksChanged(() => void load());

  const changed = () => {
    void load();
    onChanged?.();
  };

  return (
    <div className="mt-8" data-testid="today-tasks">
      <div className="flex items-baseline gap-2 border-b border-surface-900 pb-1.5">
        <h3 className="eyebrow">{t.myTasks}</h3>
        <span className="font-mono text-xs text-surface-500">{tasks?.length ?? ''}</span>
        {onSeeAll ? (
          <button type="button" onClick={onSeeAll} className="ml-auto inline-flex items-center gap-1 text-xs text-surface-800/65 hover:text-surface-900">
            {t.seeAll}
            <ArrowRight size={12} />
          </button>
        ) : null}
      </div>
      {tasks && tasks.length > 0 ? (
        <ul>
          {tasks.map((task) => (
            <TaskRow key={task.id} task={task} onChanged={changed} onOpenLead={onOpenLead} />
          ))}
        </ul>
      ) : tasks ? (
        <p className="py-3 text-sm text-surface-800/60">{t.emptyToday}</p>
      ) : null}
      <div className="mt-3">
        <TaskQuickAdd onCreated={changed} />
      </div>
    </div>
  );
}
