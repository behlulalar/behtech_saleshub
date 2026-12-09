/**
 * Pano görünümü (Trello tarzı): sütunlar yan yana, kartlar sürükle-bırak ile taşınır.
 * "Bitti" sütununa bırakılan kart tamamlanır; geri çekilince yeniden açılır (sunucu kuralı).
 * Dokunmatik ekranda sürükleme yerine kartı açıp "Sütun" seçilir.
 */

import { useCallback, useEffect, useRef, useState, type DragEvent } from 'react';
import PriorityMark from './PriorityMark';
import { useTasksChanged } from './taskEvents';
import { Check, Loader2, Plus, RefreshCw, Store, Trash2, X } from '../../ui-icons';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { BoardColumnItem, BoardDetail, TaskItem } from '../../types';
import TaskRow from './TaskRow';
import { dayDiff, localISO, shortDate } from './taskDates';

function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0] ?? '')
    .join('')
    .toLocaleUpperCase('tr-TR');
}

function Card({
  task,
  memberName,
  onOpen,
  onOpenLead,
  onDragStart,
  onDragEnd,
  dragging,
}: {
  task: TaskItem;
  memberName?: string;
  onOpen: () => void;
  onOpenLead?: (leadId: number) => void;
  onDragStart: (e: DragEvent<HTMLDivElement>) => void;
  onDragEnd: () => void;
  dragging: boolean;
}) {
  const { app, locale } = useLocale();
  const t = app.tasks;
  const today = localISO();
  const late = !task.completed && task.due_date ? dayDiff(task.due_date, today) : 0;
  const due = task.due_date
    ? late > 0
      ? t.lateDays.replace('{days}', String(late))
      : task.due_date === today
        ? t.dueToday
        : shortDate(task.due_date, locale)
    : null;
  return (
    <div
      role="button"
      tabIndex={0}
      draggable
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onClick={onOpen}
      onKeyDown={(e) => {
        if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault();
          onOpen();
        }
      }}
      data-card-id={task.id}
      className={`board-card block w-full rounded-lg border bg-white p-3 text-left shadow-[0_1px_0_rgba(0,0,0,0.04)] transition hover:border-surface-400 dark:bg-surface-100 ${
        task.priority === 'yuksek' ? 'border-l-2 border-l-red-500 border-surface-200' : 'border-surface-200'
      } ${dragging ? 'opacity-40' : ''}`}
    >
      <p className={`text-sm leading-snug ${task.completed ? 'text-surface-800/50 line-through' : 'font-medium text-surface-900'}`}>
        {task.completed ? <Check size={12} className="mr-1 inline text-emerald-600" /> : null}
        {task.title}
      </p>
      {due || task.lead_name || task.recurrence !== 'none' || memberName || task.priority !== 'orta' ? (
        <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] text-surface-800/60">
          {due ? <span className={`font-mono text-[11px] ${late > 0 ? 'text-red-700' : ''}`}>{due}</span> : null}
          <PriorityMark priority={task.priority} />
          {task.recurrence !== 'none' ? <RefreshCw size={11} aria-label={t.recurrences[task.recurrence]} /> : null}
          {task.lead_name ? (
            task.lead_id && onOpenLead ? (
              <button
                type="button"
                draggable={false}
                onClick={(e) => {
                  e.stopPropagation();
                  onOpenLead(task.lead_id!);
                }}
                title="Müşteri kartını aç"
                className="inline-flex min-w-0 items-center gap-1 text-brand-700 underline-offset-2 hover:underline"
              >
                <Store size={11} className="shrink-0" />
                <span className="truncate">{task.lead_name}</span>
              </button>
            ) : (
              <span className="truncate">{task.lead_name}</span>
            )
          ) : null}
          {memberName ? (
            <span
              className="ml-auto flex h-5 w-5 items-center justify-center rounded-full bg-surface-900 text-[9px] font-semibold text-white dark:bg-surface-800 dark:text-surface-50"
              title={memberName}
            >
              {initials(memberName)}
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function AddCard({ columnId, boardId, onAdded }: { columnId: number; boardId: number; onAdded: () => void }) {
  const { app } = useLocale();
  const t = app.tasks;
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    const clean = title.trim();
    if (!clean || busy) return;
    setBusy(true);
    try {
      await api.createTask({ title: clean, board_id: boardId, column_id: columnId });
      setTitle('');
      onAdded();
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex w-full items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm text-surface-800/60 hover:bg-surface-200/60 hover:text-surface-900"
      >
        <Plus size={14} />
        {t.addCard}
      </button>
    );
  }
  return (
    <div className="space-y-1.5">
      <textarea
        value={title}
        autoFocus
        rows={2}
        onChange={(e) => setTitle(e.target.value.slice(0, 255))}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            void submit();
          }
          if (e.key === 'Escape') setOpen(false);
        }}
        placeholder={t.addCardPlaceholder}
        className="input-field resize-none text-sm"
      />
      <div className="flex items-center gap-2">
        <button type="button" onClick={() => void submit()} disabled={busy || !title.trim()} className="btn-primary px-3 py-1 text-xs">
          {busy ? <Loader2 size={12} className="animate-spin" /> : null}
          {t.add}
        </button>
        <button type="button" onClick={() => setOpen(false)} className="p-1 text-surface-800/55 hover:text-surface-900" aria-label={t.cancel}>
          <X size={14} />
        </button>
      </div>
    </div>
  );
}

function ColumnHeader({
  column,
  count,
  canManage,
  onChanged,
}: {
  column: BoardColumnItem;
  count: number;
  canManage: boolean;
  onChanged: () => void;
}) {
  const { app } = useLocale();
  const t = app.tasks;
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(column.name);
  const [err, setErr] = useState('');

  const save = async () => {
    const clean = name.trim();
    setEditing(false);
    if (!clean || clean === column.name) {
      setName(column.name);
      return;
    }
    await api.updateBoardColumn(column.id, { name: clean }).catch(() => setName(column.name));
    onChanged();
  };

  const remove = async () => {
    if (count > 0) {
      setErr(t.deleteColumnBlocked);
      return;
    }
    try {
      await api.deleteBoardColumn(column.id);
      onChanged();
    } catch (e) {
      setErr(e instanceof Error ? e.message : t.failed);
    }
  };

  return (
    <div className="mb-2 px-1">
      <div className="group flex items-center gap-2">
        {editing ? (
          <input
            value={name}
            autoFocus
            onChange={(e) => setName(e.target.value.slice(0, 80))}
            onBlur={() => void save()}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void save();
              if (e.key === 'Escape') {
                setName(column.name);
                setEditing(false);
              }
            }}
            className="input-field px-2 py-1 text-sm font-semibold"
          />
        ) : (
          <button
            type="button"
            disabled={!canManage}
            onClick={() => setEditing(true)}
            title={canManage ? t.rename : undefined}
            className="eyebrow truncate text-left enabled:hover:text-surface-900"
          >
            {column.is_done_column ? <Check size={11} className="mr-1 inline" /> : null}
            {column.name}
          </button>
        )}
        <span className="font-mono text-xs text-surface-500">{count}</span>
        {canManage && !editing ? (
          <button
            type="button"
            onClick={() => void remove()}
            className="ml-auto rounded p-1 text-surface-800/40 opacity-0 transition hover:text-red-700 group-hover:opacity-100"
            aria-label={t.deleteColumn}
            title={t.deleteColumn}
          >
            <Trash2 size={12} />
          </button>
        ) : null}
      </div>
      {err ? <p className="mt-1 text-xs text-red-700">{err}</p> : null}
    </div>
  );
}

export default function BoardView({
  boardId,
  onOpenLead,
  onArchived,
  onRenamed,
}: {
  boardId: number;
  onOpenLead?: (leadId: number) => void;
  onArchived: () => void;
  onRenamed: () => void;
}) {
  const { app } = useLocale();
  const t = app.tasks;
  const [board, setBoard] = useState<BoardDetail | null>(null);
  const [error, setError] = useState('');
  const [openTaskId, setOpenTaskId] = useState<number | null>(null);
  const [dragId, setDragId] = useState<number | null>(null);
  const [dropTarget, setDropTarget] = useState<{ column: number; index: number } | null>(null);
  const [newColumn, setNewColumn] = useState<string | null>(null);
  const [renaming, setRenaming] = useState<string | null>(null);
  const listRefs = useRef(new Map<number, HTMLDivElement>());

  const load = useCallback(async () => {
    try {
      setBoard(await api.getBoard(boardId));
      setError('');
    } catch {
      setError(t.failed);
    }
  }, [boardId, t.failed]);

  useEffect(() => {
    setBoard(null);
    setOpenTaskId(null);
    void load();
  }, [load]);
  useTasksChanged(() => void load());

  if (!board) {
    return <p className="py-6 text-sm text-surface-800/50">{error || '…'}</p>;
  }

  const byColumn = new Map<number, TaskItem[]>();
  board.columns.forEach((c) => byColumn.set(c.id, []));
  board.tasks
    .slice()
    .sort((a, b) => a.position - b.position || a.id - b.id)
    .forEach((task) => {
      if (task.column_id != null && byColumn.has(task.column_id)) byColumn.get(task.column_id)!.push(task);
    });
  const memberName = (id: number) => board.members.find((m) => m.id === id)?.name;
  const openTask = board.tasks.find((task) => task.id === openTaskId) ?? null;

  const indexAt = (columnId: number, clientY: number): number => {
    const el = listRefs.current.get(columnId);
    if (!el) return 0;
    const cards = Array.from(el.querySelectorAll<HTMLElement>('[data-card-id]')).filter(
      (card) => Number(card.dataset.cardId) !== dragId,
    );
    const i = cards.findIndex((card) => {
      const r = card.getBoundingClientRect();
      return clientY < r.top + r.height / 2;
    });
    return i === -1 ? cards.length : i;
  };

  const drop = async (columnId: number, index: number) => {
    const id = dragId;
    setDragId(null);
    setDropTarget(null);
    if (id == null) return;
    // İyimser güncelleme: kart hemen yerine geçsin, sonra sunucudan tazele
    setBoard((prev) => {
      if (!prev) return prev;
      const moving = prev.tasks.find((task) => task.id === id);
      if (!moving) return prev;
      const target = prev.tasks
        .filter((task) => task.column_id === columnId && task.id !== id)
        .sort((a, b) => a.position - b.position);
      target.splice(index, 0, { ...moving, column_id: columnId });
      const positions = new Map(target.map((task, pos) => [task.id, pos]));
      return {
        ...prev,
        tasks: prev.tasks.map((task) =>
          task.id === id ? { ...task, column_id: columnId, position: positions.get(id)! } : positions.has(task.id) ? { ...task, position: positions.get(task.id)! } : task,
        ),
      };
    });
    try {
      await api.moveTask(id, columnId, index);
    } catch {
      setError(t.moveFailed);
    }
    void load();
  };

  const addColumn = async () => {
    const clean = (newColumn ?? '').trim();
    setNewColumn(null);
    if (!clean) return;
    await api.addBoardColumn(board.id, { name: clean }).catch(() => setError(t.failed));
    void load();
  };

  const renameBoard = async () => {
    const clean = (renaming ?? '').trim();
    setRenaming(null);
    if (!clean || clean === board.name) return;
    await api.updateBoard(board.id, { name: clean }).catch(() => setError(t.failed));
    void load();
    onRenamed();
  };

  const archive = async () => {
    if (!window.confirm(t.archiveBoardConfirm)) return;
    await api.archiveBoard(board.id);
    onArchived();
  };

  return (
    <div className="flex h-full min-h-[60vh] flex-col" data-testid="board-view">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {renaming !== null ? (
          <input
            value={renaming}
            autoFocus
            onChange={(e) => setRenaming(e.target.value.slice(0, 120))}
            onBlur={() => void renameBoard()}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void renameBoard();
              if (e.key === 'Escape') setRenaming(null);
            }}
            className="input-field w-auto min-w-[260px] text-lg font-semibold"
          />
        ) : (
          <button
            type="button"
            disabled={!board.can_manage}
            onClick={() => setRenaming(board.name)}
            title={board.can_manage ? t.rename : undefined}
            className="text-xl font-bold tracking-tight text-surface-900"
          >
            {board.name}
          </button>
        )}
        <span className="rounded-full border border-surface-300 px-2 py-0.5 text-[11px] text-surface-800/65">
          {board.kind === 'team' ? t.teamBoard : t.personalBoard} · {board.kind === 'team' ? t.teamHint : t.personalHint}
        </span>
        {error ? <span className="text-xs text-red-700">{error}</span> : null}
        {board.can_manage ? (
          <button type="button" onClick={() => void archive()} className="ml-auto text-xs text-surface-800/55 hover:text-red-700">
            {t.archiveBoard}
          </button>
        ) : null}
      </div>

      <div className="flex min-h-0 flex-1 gap-4 overflow-x-auto pb-4">
        {board.columns.map((column) => {
          const cards = byColumn.get(column.id) ?? [];
          const isTarget = dropTarget?.column === column.id;
          return (
            <section
              key={column.id}
              className={`flex w-[290px] shrink-0 flex-col rounded-xl border p-2.5 transition ${
                isTarget ? 'border-surface-900 bg-surface-100' : 'border-surface-200 bg-surface-50'
              }`}
              onDragOver={(e) => {
                if (dragId == null) return;
                e.preventDefault();
                const index = indexAt(column.id, e.clientY);
                if (dropTarget?.column !== column.id || dropTarget.index !== index) setDropTarget({ column: column.id, index });
              }}
              onDragLeave={(e) => {
                if (!e.currentTarget.contains(e.relatedTarget as Node)) setDropTarget(null);
              }}
              onDrop={(e) => {
                e.preventDefault();
                void drop(column.id, indexAt(column.id, e.clientY));
              }}
            >
              <ColumnHeader column={column} count={cards.length} canManage={board.can_manage} onChanged={() => void load()} />
              <div
                ref={(el) => {
                  if (el) listRefs.current.set(column.id, el);
                  else listRefs.current.delete(column.id);
                }}
                className="min-h-[40px] flex-1 space-y-2 overflow-y-auto"
              >
                {cards.map((task, i) => (
                  <div key={task.id}>
                    {isTarget && dropTarget!.index === i && dragId !== task.id ? <div className="mb-2 h-1 rounded bg-surface-900" /> : null}
                    <Card
                      task={task}
                      memberName={board.kind === 'team' ? memberName(task.assignee_user_id) : undefined}
                      dragging={dragId === task.id}
                      onOpen={() => setOpenTaskId(task.id)}
                      onOpenLead={onOpenLead}
                      onDragStart={(e) => {
                        e.dataTransfer.effectAllowed = 'move';
                        e.dataTransfer.setData('text/plain', String(task.id));
                        setDragId(task.id);
                      }}
                      onDragEnd={() => {
                        setDragId(null);
                        setDropTarget(null);
                      }}
                    />
                  </div>
                ))}
                {isTarget && dropTarget!.index >= cards.filter((c) => c.id !== dragId).length ? (
                  <div className="h-1 rounded bg-surface-900" />
                ) : null}
                {cards.length === 0 && !isTarget ? <p className="px-2 py-3 text-xs text-surface-800/40">{t.noCards}</p> : null}
              </div>
              {!column.is_done_column ? (
                <div className="mt-2">
                  <AddCard columnId={column.id} boardId={board.id} onAdded={() => void load()} />
                </div>
              ) : null}
            </section>
          );
        })}

        {board.can_manage ? (
          <div className="w-[260px] shrink-0">
            {newColumn === null ? (
              <button
                type="button"
                onClick={() => setNewColumn('')}
                className="flex w-full items-center gap-1.5 rounded-xl border border-dashed border-surface-300 px-3 py-2.5 text-sm text-surface-800/60 hover:border-surface-500 hover:text-surface-900"
              >
                <Plus size={14} />
                {t.addColumn}
              </button>
            ) : (
              <input
                value={newColumn}
                autoFocus
                placeholder={t.columnNamePlaceholder}
                onChange={(e) => setNewColumn(e.target.value.slice(0, 80))}
                onBlur={() => void addColumn()}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') void addColumn();
                  if (e.key === 'Escape') setNewColumn(null);
                }}
                className="input-field text-sm"
              />
            )}
          </div>
        ) : null}
      </div>

      {openTask ? (
        <div className="modal-overlay" onClick={() => setOpenTaskId(null)}>
          <div className="modal-panel modal-panel-lg overflow-y-auto p-5" onClick={(e) => e.stopPropagation()}>
            <ul>
              <TaskRow
                key={openTask.id}
                task={openTask}
                initialEditing
                members={board.kind === 'team' ? board.members : undefined}
                columns={board.columns}
                onOpenLead={onOpenLead}
                onCloseEditor={() => setOpenTaskId(null)}
                onChanged={() => {
                  setOpenTaskId(null);
                  void load();
                }}
              />
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  );
}
