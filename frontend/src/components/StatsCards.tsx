import { BarChart3, CheckCircle, Send, Users } from 'lucide-react';
import type { Stats } from '../types';
import { ONCELIK_OPTIONS } from '../types';
import { useLocale } from '../i18n/locale';
import PriorityBadge from './PriorityBadge';

interface Props {
  stats: Stats | null;
}

export default function StatsCards({ stats }: Props) {
  const { app } = useLocale();
  const s = app.stats;

  // Veri gelene kadar aynı yerleşimi "—" ile tut: sayfa, istatistikler gelince aşağı zıplamasın
  const pending = !stats;
  const activeCount = stats
    ? Object.entries(stats.by_status)
        .filter(([status]) => !['Olumsuz', 'Cevap Yok'].includes(status))
        .reduce((sum, [, count]) => sum + count, 0)
    : null;

  const items = [
    { label: s.total, value: stats ? stats.total : '—', icon: Users, color: 'text-brand-500' },
    { label: s.active, value: activeCount ?? '—', icon: BarChart3, color: 'text-amber-600' },
    { label: s.demo, value: stats ? stats.demo_gonderildi : '—', icon: Send, color: 'text-indigo-600' },
    { label: s.customer, value: stats ? stats.by_status['Müşteri'] || 0 : '—', icon: CheckCircle, color: 'text-emerald-600' },
  ];

  return (
    <div
      aria-busy={pending}
      className={`flex min-w-0 shrink-0 flex-wrap items-end gap-x-10 gap-y-3 px-1 pb-4 pt-1 transition-opacity max-lg:hidden ${
        pending ? 'opacity-50' : ''
      }`}
    >
      {items.map((item) => (
        <div key={item.label} className="min-w-[84px]">
          <div className="flex items-center gap-1.5 text-xs text-surface-800/60">
            <item.icon size={13} className={item.color} />
            {item.label}
          </div>
          <p className="kpi-number mt-0.5 text-3xl font-bold leading-tight">{item.value}</p>
        </div>
      ))}
      {stats?.by_priority && (
        <div className="ml-auto flex flex-wrap items-center gap-x-4 gap-y-1 pb-1">
          {ONCELIK_OPTIONS.map((option) => (
            <div key={option.value} className="flex items-center gap-1.5">
              <PriorityBadge oncelik={option.value} size="xs" showIcon={false} />
              <span className="text-sm font-semibold text-surface-900">{stats.by_priority[option.value] || 0}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
