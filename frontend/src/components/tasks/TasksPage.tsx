/**
 * Görevler sayfası: kendi yapılacakların, tarihe göre gruplu (Things'in "Yakında" mantığı).
 */

import { useCallback, useEffect, useState } from 'react';
import { Plus } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { BoardSummary, TaskItem } from '../../types';
import BoardView from './BoardView';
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

function ListView({ onOpenLead, onChanged }: { onOpenLead?: (leadId: number) => void; onChanged?: () => void }) {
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

  const openTasks = view === 'open' ? tasks ?? [] : [];
  const recurring = openTasks.filter((task) => task.recurrence !== 'none');
  const summary: { label: string; value: number; target?: GroupKey; tone?: string }[] = [
    { label: t.openTotal, value: openTasks.length },
    { label: t.overdue, value: groups.get('overdue')?.length ?? 0, target: 'overdue', tone: 'text-red-700' },
    { label: t.today, value: groups.get('today')?.length ?? 0, target: 'today' },
    { label: t.thisWeek, value: (groups.get('tomorrow')?.length ?? 0) + (groups.get('thisWeek')?.length ?? 0), target: 'tomorrow' },
    { label: t.noDateGroup, value: groups.get('noDateGroup')?.length ?? 0, target: 'noDateGroup' },
    { label: t.highPriority, value: openTasks.filter((task) => task.priority === 'yuksek').length },
    { label: t.linkedTitle, value: openTasks.filter((task) => task.lead_id).length },
  ];
  const jump = (key?: GroupKey) => {
    if (!key) return;
    document.getElementById(`task-group-${key}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="grid w-full gap-6 pb-10 lg:grid-cols-[minmax(0,1fr)_280px] lg:gap-10" data-testid="tasks-page">
      <div className="min-w-0 space-y-6">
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
              <section key={key} id={`task-group-${key}`} className="scroll-mt-4">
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

      <aside className="space-y-6 lg:sticky lg:top-0 lg:self-start">
        <div className="border-t border-surface-900 pt-1.5">
          <h3 className="eyebrow">{t.summaryTitle}</h3>
          {summary.map((row) => (
            <button
              key={row.label}
              type="button"
              onClick={() => jump(row.target)}
              disabled={!row.target || !row.value || view !== 'open'}
              className="flex w-full items-baseline justify-between border-b border-dashed border-surface-300 py-2 text-left text-sm text-surface-800/75 enabled:hover:text-surface-900"
            >
              {row.label}
              <span className={`kpi-number text-lg ${row.value && row.tone ? row.tone : ''}`}>{view === 'open' ? row.value : '–'}</span>
            </button>
          ))}
        </div>

        <div className="border-t border-surface-900 pt-1.5">
          <h3 className="eyebrow">{t.recurringTitle}</h3>
          {recurring.length === 0 ? (
            <p className="py-2 text-sm text-surface-800/55">{t.recurringEmpty}</p>
          ) : (
            <ul>
              {recurring.map((task) => (
                <li key={task.id} className="flex items-baseline justify-between gap-3 border-b border-dashed border-surface-300 py-2 text-sm">
                  <span className="truncate text-surface-900">{task.title}</span>
                  <span className="shrink-0 font-mono text-[11px] text-surface-500">{t.recurrences[task.recurrence]}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </aside>
    </div>
  );
}

const VIEW_KEY = 'saleshub.tasks.view';

function NewBoardForm({
  canCreateTeam,
  onCreated,
  onCancel,
}: {
  canCreateTeam: boolean;
  onCreated: (board: BoardSummary) => void;
  onCancel: () => void;
}) {
  const { app } = useLocale();
  const t = app.tasks;
  const [name, setName] = useState('');
  const [kind, setKind] = useState<'personal' | 'team'>('personal');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const submit = async () => {
    if (!name.trim() || busy) return;
    setBusy(true);
    setErr('');
    try {
      onCreated(await api.createBoard({ name: name.trim(), kind }));
    } catch (e) {
      setErr(e instanceof Error ? e.message : t.failed);
      setBusy(false);
    }
  };

  return (
    <div className="mb-5 space-y-3 rounded-xl border border-surface-200 bg-surface-50 p-4" data-testid="new-board-form">
      <input
        value={name}
        autoFocus
        onChange={(e) => setName(e.target.value.slice(0, 120))}
        onKeyDown={(e) => {
          if (e.key === 'Enter') void submit();
          if (e.key === 'Escape') onCancel();
        }}
        placeholder={t.boardNamePlaceholder}
        className="input-field"
      />
      {canCreateTeam ? (
        <div className="flex flex-wrap gap-2">
          {(['personal', 'team'] as const).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setKind(k)}
              aria-pressed={kind === k}
              className={`rounded-lg border px-3 py-2 text-left text-sm transition ${
                kind === k ? 'border-surface-900 bg-white text-surface-900 dark:bg-surface-100' : 'border-surface-200 text-surface-800/65 hover:border-surface-400'
              }`}
            >
              <span className="block font-medium">{k === 'team' ? t.teamBoard : t.personalBoard}</span>
              <span className="block text-xs text-surface-800/55">{k === 'team' ? t.teamHint : t.personalHint}</span>
            </button>
          ))}
        </div>
      ) : null}
      <div className="flex items-center gap-2">
        <button type="button" onClick={() => void submit()} disabled={!name.trim() || busy} className="btn-primary px-3 py-1.5 text-sm">
          {t.createBoard}
        </button>
        <button type="button" onClick={onCancel} className="btn-secondary px-3 py-1.5 text-sm">
          {t.cancel}
        </button>
        {err ? <span className="text-xs text-red-700">{err}</span> : null}
      </div>
    </div>
  );
}

export default function TasksPage({
  onOpenLead,
  onChanged,
  canCreateTeamBoard = false,
}: {
  onOpenLead?: (leadId: number) => void;
  onChanged?: () => void;
  canCreateTeamBoard?: boolean;
}) {
  const { app } = useLocale();
  const t = app.tasks;
  const [boards, setBoards] = useState<BoardSummary[]>([]);
  const [view, setView] = useState<string>(() => localStorage.getItem(VIEW_KEY) || 'list');
  const [creating, setCreating] = useState(false);

  const loadBoards = useCallback(async () => {
    try {
      setBoards(await api.listBoards());
    } catch {
      setBoards([]);
    }
  }, []);

  useEffect(() => {
    void loadBoards();
  }, [loadBoards]);

  const select = (next: string) => {
    setView(next);
    localStorage.setItem(VIEW_KEY, next);
  };

  const boardId = view.startsWith('board-') ? Number(view.slice(6)) : null;
  const activeBoard = boardId != null ? boards.find((b) => b.id === boardId) : undefined;
  // Kayıtlı pano artık yoksa (arşivlendi / erişim gitti) listeye dön
  const showBoard = boardId != null && activeBoard != null;

  const tab = (id: string, label: string, hint?: string) => (
    <button
      key={id}
      type="button"
      onClick={() => select(id)}
      className={`-mb-px shrink-0 border-b-2 px-3 py-2 text-sm font-medium ${
        (id === 'list' ? !showBoard : view === id) ? 'border-surface-900 text-surface-900' : 'border-transparent text-surface-800/55 hover:text-surface-900'
      }`}
    >
      {label}
      {hint ? <span className="ml-1.5 font-mono text-[10px] text-surface-500">{hint}</span> : null}
    </button>
  );

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="mb-5 flex items-center gap-1 overflow-x-auto border-b border-surface-200">
        {tab('list', t.listView)}
        {boards.map((b) => tab(`board-${b.id}`, b.name, b.kind === 'team' ? t.teamBoard : undefined))}
        <button
          type="button"
          onClick={() => setCreating(true)}
          className="ml-1 inline-flex shrink-0 items-center gap-1 px-2 py-2 text-sm text-surface-800/55 hover:text-surface-900"
        >
          <Plus size={14} />
          {t.newBoard}
        </button>
      </div>

      {creating ? (
        <NewBoardForm
          canCreateTeam={canCreateTeamBoard}
          onCancel={() => setCreating(false)}
          onCreated={(board) => {
            setCreating(false);
            setBoards((prev) => [...prev, board]);
            select(`board-${board.id}`);
          }}
        />
      ) : null}

      <div className="min-h-0 flex-1">
        {showBoard ? (
          <BoardView
            key={boardId}
            boardId={boardId!}
            onOpenLead={onOpenLead}
            onRenamed={() => void loadBoards()}
            onArchived={() => {
              select('list');
              void loadBoards();
            }}
          />
        ) : (
          <ListView onOpenLead={onOpenLead} onChanged={onChanged} />
        )}
      </div>
    </div>
  );
}
