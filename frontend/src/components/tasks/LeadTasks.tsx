/**
 * Müşteri detayındaki "Görevler" sekmesi: bu müşteriye bağlı görevler ve hızlı ekleme.
 */

import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { TaskItem } from '../../types';
import TaskQuickAdd from './TaskQuickAdd';
import TaskRow from './TaskRow';
import { notifyTasksChanged } from './taskEvents';

export default function LeadTasks({ leadId, readOnly = false }: { leadId: number; readOnly?: boolean }) {
  const { app } = useLocale();
  const t = app.tasks;
  const [tasks, setTasks] = useState<TaskItem[] | null>(null);

  const load = useCallback(async () => {
    try {
      setTasks(await api.listTasks({ view: 'all', lead_id: leadId }));
    } catch {
      setTasks([]);
    }
  }, [leadId]);

  useEffect(() => {
    void load();
  }, [load]);

  const open = (tasks ?? []).filter((task) => !task.completed);
  const done = (tasks ?? []).filter((task) => task.completed);

  return (
    <div className="space-y-4" data-testid="lead-tasks">
      {!readOnly ? <TaskQuickAdd leadId={leadId} defaultDue="none" onCreated={() => { void load(); notifyTasksChanged(); }} /> : null}
      {tasks && tasks.length === 0 ? <p className="text-sm text-surface-800/60">{t.emptyLead}</p> : null}
      {open.length > 0 ? (
        <ul>
          {open.map((task) => (
            <TaskRow key={task.id} task={task} onChanged={() => { void load(); notifyTasksChanged(); }} hideLead />
          ))}
        </ul>
      ) : null}
      {done.length > 0 ? (
        <div>
          <h4 className="eyebrow mb-1">{t.done}</h4>
          <ul>
            {done.map((task) => (
              <TaskRow key={task.id} task={task} onChanged={() => { void load(); notifyTasksChanged(); }} hideLead />
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
