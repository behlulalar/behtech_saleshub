import {
  Calendar,
  CalendarClock,
  CheckCircle,
  Edit2,
  AppIcon,
  Plus,
  TrendingUp,
} from '../ui-icons';
import { useState, type ReactNode } from 'react';
import type { TaskType } from './QuickTaskForm';
import type { DashboardData, DashboardItem, DashboardTaskItem } from '../types';
import { useLocale } from '../i18n/locale';
import StatusBadge from './StatusBadge';
import TodayTasks from './tasks/TodayTasks';

interface Props {
  data: DashboardData | null;
  loading: boolean;
  error?: string | null;
  onRetry?: () => void;
  onSelectCategory: (categoryId: string) => void;
  onAddCategory: () => void;
  hasCategories?: boolean;
  onEditLead: (leadId: number) => void;
  onAddTask: (type?: TaskType, date?: string) => void;
  onSeeAllTasks?: () => void;
  userName?: string | null;
  /** Verilirse (şirket sahibi) panoda ajan bildirimleri kutusu gösterilir. */
}

/** Şablondaki {anahtar} yerlerine kalın değer koyar: "En acili {name}" → En acili <b>Fatih</b> */
function fill(template: string, vars: Record<string, string | number>): ReactNode[] {
  return template.split(/(\{\w+\})/).map((part, index) => {
    const key = part.match(/^\{(\w+)\}$/)?.[1];
    if (key && key in vars) {
      return (
        <b key={index} className="font-semibold text-surface-900">
          {vars[key]}
        </b>
      );
    }
    return part;
  });
}

interface NextUpItem {
  key: string;
  id: number;
  name: string;
  category: string;
  reason: string;
  when: string;
  late: boolean;
}

/** Menüdeki "Bugün" sayısı: sıradaki işler listesindeki ayrı işletme sayısıyla aynı. */
export function nextUpCount(data: DashboardData | null): number {
  if (!data) return 0;
  const ids = new Set<number>();
  (data.cevap_bekleyen_liste ?? []).forEach((item) => ids.add(item.id));
  (data.bugunku_gorevler_liste ?? []).forEach((item) => ids.add(item.id));
  return ids.size;
}

const typeColors: Record<string, string> = {
  gorusme: 'text-brand-600 bg-brand-50',
  demo: 'text-blue-600 bg-blue-50',
  takip: 'text-amber-600 bg-amber-50',
  'cevap-bekliyor': 'text-orange-600 bg-orange-50',
  'takip-1': 'text-amber-600 bg-amber-50',
  'takip-2': 'text-amber-600 bg-amber-50',
};

export default function Dashboard({
  data,
  loading,
  error,
  onRetry,
  onSelectCategory,
  onAddCategory,
  hasCategories = false,
  onEditLead,
  onAddTask,
  onSeeAllTasks,
  userName,
}: Props) {
  const [showAllNext, setShowAllNext] = useState(false);
  const [todoCount, setTodoCount] = useState(0);
  const { app, locale } = useLocale();
  const d = app.dashboard;
  const c = app.common;

  if (loading && !data) {
    return (
      <div className="flex items-center justify-center py-24 text-surface-800/50">
        {d.loading}
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="card flex flex-col items-center justify-center py-16 text-center">
        <p className="text-surface-800/70">{d.loadFailed}</p>
        <p className="mt-2 text-sm text-surface-800/50">{error}</p>
        {onRetry ? (
          <button onClick={onRetry} className="btn-primary mt-4">
            {d.retry}
          </button>
        ) : null}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex items-center justify-center py-24 text-surface-800/50">
        {d.loading}
      </div>
    );
  }

  const today = new Date().toISOString().slice(0, 10);

  const safeData: DashboardData = {
    ...data,
    bugunku_gorevler_liste: data.bugunku_gorevler_liste ?? [],
    yaklasan_takipler: data.yaklasan_takipler ?? [],
    son_gorusmeler: data.son_gorusmeler ?? [],
    son_musteriler: data.son_musteriler ?? [],
    cevap_bekleyen_liste: data.cevap_bekleyen_liste ?? [],
    cevap_bekleyen_sayisi: data.cevap_bekleyen_sayisi ?? 0,
    cevap_bekleyen_gun: data.cevap_bekleyen_gun ?? 3,
    otomasyon_bildirimleri: data.otomasyon_bildirimleri ?? [],
    gunluk_ozet: data.gunluk_ozet ?? {
      date: today,
      yeni_kayit: 0,
      yeni_musteri: 0,
      satis_sayisi: 0,
      toplam_gelir: 0,
      donusum_orani: null,
      toplam_iletisim: 0,
      kategori_iletisim: [],
    },
  };

  const isEmpty = safeData.toplam_kayit === 0;

  // Sıradaki işler: önce en uzun süredir sessiz olanlar, sonra bugünün planlı işleri
  const nextUp: NextUpItem[] = [];
  const seen = new Set<number>();
  [...safeData.cevap_bekleyen_liste]
    .sort((a, b) => b.days_waiting - a.days_waiting)
    .forEach((item) => {
      if (seen.has(item.id)) return;
      seen.add(item.id);
      nextUp.push({
        key: `r-${item.id}`,
        id: item.id,
        name: item.isletme_adi,
        category: item.category_label,
        reason: item.detail || d.awaitingCustomers,
        when: d.silentFor.replace('{days}', String(item.days_waiting)),
        late: true,
      });
    });
  safeData.bugunku_gorevler_liste.forEach((item, index) => {
    if (seen.has(item.id)) return;
    seen.add(item.id);
    nextUp.push({
      key: `t-${item.id}-${index}`,
      id: item.id,
      name: item.isletme_adi,
      category: item.category_label,
      reason: [item.type_label, item.detail].filter(Boolean).join(' · '),
      when: d.dueToday,
      late: false,
    });
  });
  const visibleNext = showAllNext ? nextUp : nextUp.slice(0, 5);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? d.greetingMorning : hour < 18 ? d.greetingDay : d.greetingEvening;
  const firstName = (userName || '').trim().split(/\s+/)[0];
  const mostUrgent = [...safeData.cevap_bekleyen_liste].sort((a, b) => b.days_waiting - a.days_waiting)[0];

  const weekLines = [
    { label: d.totalLeads, value: safeData.toplam_kayit },
    { label: d.activeFollowUp, value: safeData.aktif_takip },
    { label: d.addedThisWeek, value: safeData.bu_hafta_eklenen },
    { label: d.awaitingReply, value: safeData.cevap_bekleyen_sayisi },
  ];

  return (
    <div className="min-w-0 space-y-6 max-lg:space-y-4">
      <section className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_260px] lg:gap-10">
        <div className="min-w-0">
          <p className="eyebrow">
            {new Date().toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-US', { day: 'numeric', month: 'long', weekday: 'long' })}
          </p>
          <h2 className="mt-2 text-3xl font-bold leading-[1.05] tracking-[-0.04em] text-surface-900 lg:text-[40px]">
            {firstName ? `${greeting} ${firstName}.` : `${greeting}.`}
          </h2>
          <p className="mt-3 max-w-2xl text-base leading-relaxed text-surface-800/75 lg:text-lg">
            {nextUp.length + todoCount > 0
              ? fill(d.sentenceTasks, { count: nextUp.length + todoCount })
              : d.sentenceNoTasks}{' '}
            {mostUrgent
              ? fill(d.sentenceUrgent, { name: mostUrgent.isletme_adi, days: mostUrgent.days_waiting })
              : null}
          </p>

          <div className="mt-6">
            <div className="flex items-baseline gap-2 border-b border-surface-900 pb-1.5">
              <h3 className="eyebrow">{d.todayTitle}</h3>
              <span className="ml-auto font-mono text-xs text-surface-500">{nextUp.length + todoCount}</span>
            </div>
            <p className="mt-3 text-[11px] uppercase tracking-wide text-surface-500">
              {d.customerWork} <span className="font-mono">{nextUp.length}</span>
            </p>
            {nextUp.length === 0 ? (
              <p className="py-5 text-sm text-surface-800/60">{d.nextUpEmpty}</p>
            ) : (
              <ul>
                {visibleNext.map((item, index) => (
                  <li key={item.key} className="grid grid-cols-[28px_minmax(0,1fr)_auto] items-center gap-3 border-b border-surface-200 py-3">
                    <span className="font-mono text-xs text-surface-500">{String(index + 1).padStart(2, '0')}</span>
                    <div className="min-w-0">
                      <p className="truncate text-[15px] font-semibold text-surface-900">{item.name}</p>
                      <p className="truncate text-[13px] text-surface-800/65">
                        {item.reason}
                        {item.category ? ` · ${item.category}` : ''}
                        {' · '}
                        <span className={`font-mono text-xs ${item.late ? 'text-red-700' : 'text-surface-500'}`}>{item.when}</span>
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onEditLead(item.id)}
                      className={index === 0 ? 'btn-primary px-3 py-1.5 text-sm' : 'btn-secondary px-3 py-1.5 text-sm'}
                    >
                      {d.openLead}
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {nextUp.length > 5 ? (
              <button
                type="button"
                onClick={() => setShowAllNext((v) => !v)}
                className="py-3 text-sm text-surface-800/70 hover:text-surface-900"
              >
                {showAllNext ? d.nextUpLess : `${d.nextUpMore.replace('{count}', String(nextUp.length - 5))} →`}
              </button>
            ) : null}
          </div>

          <TodayTasks onOpenLead={onEditLead} onSeeAll={onSeeAllTasks} onCount={setTodoCount} />
        </div>

        <aside className="space-y-5">
          <div className="border-t border-surface-900 pt-1.5">
            <h3 className="eyebrow">{d.thisWeekTitle}</h3>
            {weekLines.map((line) => (
              <div key={line.label} className="flex items-baseline justify-between border-b border-dashed border-surface-300 py-2 text-sm text-surface-800/75">
                {line.label}
                <span className="kpi-number text-lg">{line.value}</span>
              </div>
            ))}
          </div>
          <button onClick={() => onAddTask('gorusme', today)} className="btn-secondary w-full justify-center">
            <Plus size={16} />
            {d.planMeeting}
          </button>
        </aside>
      </section>

      <div className="flex items-baseline gap-2 border-b border-surface-200 pb-1.5 pt-2">
        <h3 className="eyebrow">{d.detailsTitle}</h3>
      </div>

      {isEmpty && (
        <div className="card flex flex-col items-center justify-center gap-3 px-4 py-6 text-center sm:flex-row sm:justify-between sm:text-left">
          <p className="text-sm text-surface-800/60">
            {hasCategories ? d.emptyNoLeads : d.empty}
          </p>
          {!hasCategories ? (
            <button onClick={onAddCategory} className="btn-primary shrink-0">
              <Plus size={16} />
              {d.addCategory}
            </button>
          ) : null}
        </div>
      )}

      <div className="card p-4">
        <div className="mb-3 flex items-center gap-2">
          <TrendingUp size={16} className="text-brand-500" />
          <h3 className="eyebrow">{d.dailySummaryTitle}</h3>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <SummaryStat label={d.dailyNewLeads} value={safeData.gunluk_ozet!.yeni_kayit} />
          <SummaryStat label={d.dailyNewCustomers} value={safeData.gunluk_ozet!.yeni_musteri} />
          <SummaryStat
            label={d.dailyContacts}
            value={safeData.gunluk_ozet!.toplam_iletisim ?? 0}
          />
          <SummaryStat label={d.dailyDemoSent} value={safeData.gunluk_ozet!.aktivite?.demo ?? 0} />
          <SummaryStat label={d.dailyOffers} value={safeData.gunluk_ozet!.aktivite?.teklif ?? 0} />
          <SummaryStat label={d.dailyNegative} value={safeData.gunluk_ozet!.aktivite?.olumsuz ?? 0} />
          {safeData.gunluk_ozet!.satis_sayisi != null ? (
            <SummaryStat label={d.dailySales} value={safeData.gunluk_ozet!.satis_sayisi} />
          ) : null}
          {safeData.gunluk_ozet!.toplam_gelir != null ? (
            <SummaryStat
              label={d.dailyRevenue}
              value={`${Math.round(safeData.gunluk_ozet!.toplam_gelir).toLocaleString('tr-TR')} ₺`}
            />
          ) : null}
        </div>
        {safeData.gunluk_ozet!.durum_toplam ? (
          <div className="mt-4 border-t border-surface-100 pt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-surface-800/45">
              {d.totalsTitle}
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {Object.entries(safeData.gunluk_ozet!.durum_toplam).map(([status, count]) => (
                <div key={status} className="flex items-center justify-between rounded-lg bg-surface-50 px-3 py-2">
                  <StatusBadge durum={status} size="xs" />
                  <span className="text-base font-semibold text-surface-900">{count}</span>
                </div>
              ))}
            </div>
          </div>
        ) : null}
        {(safeData.gunluk_ozet!.kategori_iletisim?.length ?? 0) > 0 ? (
          <div className="mt-4 border-t border-surface-100 pt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-surface-800/45">
              {d.dailyContactsByCategory}
            </p>
            <ul className="space-y-2">
              {safeData.gunluk_ozet!.kategori_iletisim!.map((item) => (
                <li
                  key={item.category}
                  className="flex items-center justify-between rounded-lg bg-surface-50 px-3 py-2 text-sm"
                >
                  <span className="font-medium text-surface-900">{item.category_label}</span>
                  <span className="text-surface-800/70">
                    {item.iletisim_sayisi} {d.contactCount}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="mt-3 text-xs text-surface-800/45">{d.dailyContactsEmpty}</p>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <TaskList
          title={d.upcomingFollowUps}
          icon={CalendarClock}
          items={safeData.yaklasan_takipler}
          emptyText={d.noUpcomingFollowUps}
          showDays
          onSelect={onSelectCategory}
          onEdit={onEditLead}
          onAdd={() => onAddTask('gorusme')}
          addLabel={c.add}
          addTaskLabel={d.planMeeting}
          daysLabel={c.days}
          editTitle={c.edit}
        />
        <LeadList
          title={d.recentMeetings}
          icon={Calendar}
          items={safeData.son_gorusmeler}
          emptyText={d.noRecentMeetings}
          onSelect={onSelectCategory}
          onEdit={onEditLead}
          editTitle={c.edit}
        />
        <LeadList
          title={d.recentCustomers}
          icon={CheckCircle}
          items={safeData.son_musteriler}
          emptyText={d.noRecentCustomers}
          onSelect={onSelectCategory}
          onEdit={onEditLead}
          editTitle={c.edit}
        />
      </div>
    </div>
  );
}

function EditButton({ onClick, title }: { onClick: () => void; title: string }) {
  return (
    <button
      onClick={(e) => {
        e.stopPropagation();
        onClick();
      }}
      className="rounded-lg p-1.5 text-surface-800/40 transition hover:bg-brand-50 hover:text-brand-500"
      title={title}
    >
      <Edit2 size={14} />
    </button>
  );
}

function TaskList({
  title,
  icon: Icon,
  items,
  emptyText,
  showDays,
  onSelect,
  onEdit,
  onAdd,
  addLabel,
  addTaskLabel,
  daysLabel,
  editTitle,
}: {
  title: string;
  icon: AppIcon;
  items: DashboardTaskItem[];
  emptyText: string;
  showDays?: boolean;
  onSelect: (categoryId: string) => void;
  onEdit: (leadId: number) => void;
  onAdd?: () => void;
  addLabel: string;
  addTaskLabel: string;
  daysLabel: string;
  editTitle: string;
}) {
  return (
    <div className="card overflow-hidden">
      <div className="flex items-center gap-2 border-b border-surface-200 px-3 py-2.5 lg:px-4 lg:py-3">
        <Icon size={16} className="text-brand-500" />
        <h3 className="eyebrow">{title}</h3>
        <span className="rounded bg-surface-100 px-2 py-0.5 text-xs text-surface-800/60">
          {items.length}
        </span>
        {onAdd && (
          <button
            onClick={onAdd}
            className="ml-auto flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-brand-500 transition hover:bg-brand-50"
          >
            <Plus size={14} />
            {addLabel}
          </button>
        )}
      </div>
      <div className="divide-y divide-surface-100">
        {items.length === 0 ? (
          <div className="px-4 py-8 text-center">
            <p className="text-sm text-surface-800/40">{emptyText}</p>
            {onAdd && (
              <button onClick={onAdd} className="btn-secondary mx-auto mt-3 text-xs">
                <Plus size={14} />
                {addTaskLabel}
              </button>
            )}
          </div>
        ) : (
          items.map((item) => (
            <div
              key={`${item.id}-${item.type}-${item.date}`}
              className="flex items-start gap-2 px-3.5 py-2.5 transition hover:bg-surface-50 lg:px-4 lg:py-3"
            >
              <button
                onClick={() => onSelect(item.category)}
                className="flex min-w-0 flex-1 items-start gap-3 text-left"
              >
                <div className={`mt-0.5 shrink-0 rounded-md px-2 py-0.5 text-xs font-medium ${typeColors[item.type] || 'bg-surface-100'}`}>
                  {item.type_label}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-surface-900">{item.isletme_adi}</p>
                  <p className="text-xs text-surface-800/50">{item.category_label}</p>
                </div>
                <div className="shrink-0 text-right">
                  <p className="text-xs font-medium text-surface-800">{item.date}</p>
                  {showDays && item.days_until !== undefined && (
                    <p className="text-xs text-brand-500">{item.days_until} {daysLabel}</p>
                  )}
                  <StatusBadge durum={item.durum} size="xs" />
                </div>
              </button>
              <EditButton onClick={() => onEdit(item.id)} title={editTitle} />
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function LeadList({
  title,
  icon: Icon,
  items,
  emptyText,
  onSelect,
  onEdit,
  editTitle,
}: {
  title: string;
  icon: AppIcon;
  items: DashboardItem[];
  emptyText: string;
  onSelect: (categoryId: string) => void;
  onEdit: (leadId: number) => void;
  editTitle: string;
}) {
  return (
    <div className="card overflow-hidden">
      <div className="flex items-center gap-2 border-b border-surface-200 px-3 py-2.5 lg:px-4 lg:py-3">
        <Icon size={16} className="text-brand-500" />
        <h3 className="eyebrow">{title}</h3>
        <span className="ml-auto rounded bg-surface-100 px-2 py-0.5 text-xs text-surface-800/60">
          {items.length}
        </span>
      </div>
      <div className="divide-y divide-surface-100">
        {items.length === 0 ? (
          <p className="px-4 py-8 text-center text-sm text-surface-800/40">{emptyText}</p>
        ) : (
          items.map((item) => (
            <div
              key={`${item.id}-${item.date}`}
              className="flex items-center gap-2 px-3.5 py-2.5 transition hover:bg-surface-50 lg:px-4 lg:py-3"
            >
              <button
                onClick={() => onSelect(item.category)}
                className="flex min-w-0 flex-1 items-center gap-3 text-left"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-surface-900">{item.isletme_adi}</p>
                  <p className="text-xs text-surface-800/50">
                    {item.category_label}{item.detail ? ` · ${item.detail}` : ''}
                  </p>
                </div>
                <div className="shrink-0 text-right">
                  <p className="text-xs text-surface-800">{item.date}</p>
                  <StatusBadge durum={item.durum} size="xs" />
                </div>
              </button>
              <EditButton onClick={() => onEdit(item.id)} title={editTitle} />
            </div>
          ))
        )}
      </div>
    </div>
  );
}

function SummaryStat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="border-t border-surface-200 px-1 py-2">
      <p className="text-[11px] text-surface-800/50">{label}</p>
      <p className="kpi-number text-lg font-bold leading-tight lg:text-2xl">{value}</p>
    </div>
  );
}
