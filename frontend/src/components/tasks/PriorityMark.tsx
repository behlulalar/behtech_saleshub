/** Görev önceliği işareti: yalnızca Yüksek ve Düşük görünür (Orta varsayılandır, gürültü yapmaz). */
import { useLocale } from '../../i18n/locale';
import type { TaskPriority } from '../../types';

export default function PriorityMark({ priority }: { priority: TaskPriority }) {
  const { app } = useLocale();
  if (priority === 'orta') return null;
  const high = priority === 'yuksek';
  return (
    <span
      className={`inline-flex items-center gap-1 text-xs ${high ? 'font-medium text-red-700' : 'text-surface-800/55'}`}
      data-testid="priority-mark"
    >
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${high ? 'bg-red-600' : 'bg-surface-400'}`} />
      {app.tasks.priorities[priority]}
    </span>
  );
}
