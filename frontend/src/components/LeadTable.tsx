import { Compass, Edit2, ExternalLink, FileSpreadsheet, Filter, Instagram, Mail, MessageCircle, Phone, Plus, Search, Trash2, X } from '../ui-icons';
import { useEffect, useState, type MouseEvent } from 'react';
import type { Employee, Lead, LeadBulkUpdateData, Tag } from '../types';
import { DURUM_STATUSES, ONCELIK_OPTIONS } from '../types';
import { useLocale } from '../i18n/locale';
import { LOST_REASON_COPY, OLUMSUZ_SEBEPLER, lostReasonLabel } from '../lostReasons';
import { useTeamCopy } from '../teamCopy';
import { toInstagramUrl, toMailtoUrl, toTelUrl, toWhatsAppUrl } from '../utils';
import LeadListSkeleton from './LeadListSkeleton';
import PriorityBadge from './PriorityBadge';
import StatusBadge from './StatusBadge';
import TagBadges from './TagBadges';

interface Props {
  leads: Lead[];
  tags: Tag[];
  loading: boolean;
  search: string;
  durumFilter: string;
  tagFilter: string;
  oncelikFilter: string;
  sehirFilter: string;
  cities: string[];
  page: number;
  totalPages: number;
  total: number;
  onSearchChange: (v: string) => void;
  onDurumChange: (v: string) => void;
  onTagChange: (v: string) => void;
  onOncelikChange: (v: string) => void;
  onSehirChange: (v: string) => void;
  onPageChange: (page: number) => void;
  onAdd: () => void;
  onImport?: () => void;
  onDiscover?: () => void;
  onView: (lead: Lead) => void;
  onEdit: (lead: Lead) => void;
  /** Silme ve toplu işlem yalnızca sahibinde. */
  onDelete?: (lead: Lead) => void;
  onBulkUpdate?: (leadIds: number[], changes: LeadBulkUpdateData) => Promise<void>;
  /** Doluysa sorumluya göre süzülür ve toplu atama açılır. */
  employees?: Employee[];
  assigneeFilter?: string;
  onAssigneeChange?: (value: string) => void;
  onAssign?: (leadIds: number[], employeeId: number | null) => Promise<void>;
  statusCounts?: Record<string, number>;
}

function ContactQuickActions({
  lead,
  stopPropagation,
}: {
  lead: Lead;
  stopPropagation: (e: MouseEvent) => void;
}) {
  const { app } = useLocale();
  const c = app.communication;
  const instagramUrl = lead.instagram ? toInstagramUrl(lead.instagram) : null;
  const whatsAppUrl = lead.whatsapp ? toWhatsAppUrl(lead.whatsapp) : null;
  const telUrl = lead.whatsapp ? toTelUrl(lead.whatsapp) : null;
  const mailUrl = toMailtoUrl({
    email: lead.eposta,
    subject: `${lead.isletme_adi} — BehTech Sales Hub`,
  });

  const btn =
    'rounded-md p-1 text-surface-800/50 hover:bg-surface-100 hover:text-brand-500 disabled:opacity-30';

  return (
    <div className="mt-1 flex items-center gap-0.5">
      <button
        type="button"
        disabled={!whatsAppUrl}
        title={c.whatsapp}
        className={btn}
        onClick={(e) => {
          stopPropagation(e);
          if (whatsAppUrl) window.open(whatsAppUrl, '_blank', 'noopener,noreferrer');
        }}
      >
        <MessageCircle size={13} />
      </button>
      <button
        type="button"
        disabled={!telUrl}
        title={c.call}
        className={btn}
        onClick={(e) => {
          stopPropagation(e);
          if (telUrl) window.open(telUrl, '_blank', 'noopener,noreferrer');
        }}
      >
        <Phone size={13} />
      </button>
      <button
        type="button"
        disabled={!instagramUrl}
        title={c.instagram}
        className={btn}
        onClick={(e) => {
          stopPropagation(e);
          if (instagramUrl) window.open(instagramUrl, '_blank', 'noopener,noreferrer');
        }}
      >
        <Instagram size={13} />
      </button>
      <button
        type="button"
        title={c.email}
        className={btn}
        onClick={(e) => {
          stopPropagation(e);
          window.open(mailUrl, '_blank', 'noopener,noreferrer');
        }}
      >
        <Mail size={13} />
      </button>
    </div>
  );
}

function BulkActionBar({
  count,
  tags,
  employees,
  onApply,
  onAssign,
  onClear,
}: {
  count: number;
  tags: Tag[];
  employees: Employee[];
  onAssign: (employeeId: number | null) => Promise<void>;
  onApply: (changes: LeadBulkUpdateData) => Promise<void>;
  onClear: () => void;
}) {
  const { app, locale } = useLocale();
  const c = app.common;
  const [oncelik, setOncelik] = useState('');
  const [durum, setDurum] = useState('');
  const [sebep, setSebep] = useState('');
  const t = useTeamCopy();
  const [assignee, setAssignee] = useState('');
  const [addTag, setAddTag] = useState('');
  const [removeTag, setRemoveTag] = useState('');
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState('');
  const hasChanges = Boolean(oncelik || durum || addTag || removeTag || assignee);

  const apply = async () => {
    const changes: LeadBulkUpdateData = {};
    if (oncelik) changes.oncelik = oncelik;
    if (durum) changes.durum = durum;
    if (durum === 'Olumsuz' && sebep) changes.olumsuz_sebep = sebep;
    if (addTag) changes.add_tag_ids = [addTag];
    if (removeTag) changes.remove_tag_ids = [removeTag];
    setApplying(true);
    setError('');
    try {
      if (Object.keys(changes).length > 0) await onApply(changes);
      if (assignee) await onAssign(assignee === 'none' ? null : Number(assignee));
      setAssignee('');
      setOncelik('');
      setDurum('');
      setSebep('');
      setAddTag('');
      setRemoveTag('');
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : c.bulkFailed);
    } finally {
      setApplying(false);
    }
  };

  const select = 'input-field min-w-0 py-1.5 text-sm';

  return (
    <div className="shrink-0 border-b border-brand-200 bg-brand-50/60 px-3 py-2 max-lg:px-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-brand-700">
          {c.bulkSelected.replace('{count}', String(count))}
        </span>
        <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:flex-wrap">
          {employees.length > 0 ? (
            <select className={select} value={assignee} disabled={applying} onChange={(e) => setAssignee(e.target.value)} data-testid="bulk-assign">
              <option value="">{t.bulkAssign}</option>
              {employees.map((person) => (
                <option key={person.id} value={person.id}>{person.display_name?.trim() || person.username}</option>
              ))}
              <option value="none">{t.takeBack}</option>
            </select>
          ) : null}
          <select className={select} value={oncelik} disabled={applying} onChange={(e) => setOncelik(e.target.value)}>
            <option value="">{c.bulkPriority}</option>
            {ONCELIK_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{app.priorities[option.value] ?? option.label}</option>
            ))}
          </select>
          <select className={select} value={durum} disabled={applying} onChange={(e) => setDurum(e.target.value)}>
            <option value="">{c.bulkStatus}</option>
            {DURUM_STATUSES.map((status) => (
              <option key={status.value} value={status.value}>{app.statuses[status.value] ?? status.label}</option>
            ))}
          </select>
          {durum === 'Olumsuz' ? (
            <select
              className={select}
              value={sebep}
              disabled={applying}
              onChange={(e) => setSebep(e.target.value)}
              data-testid="bulk-olumsuz-sebep"
            >
              <option value="">{LOST_REASON_COPY[locale === 'en' ? 'en' : 'tr'].none}</option>
              {OLUMSUZ_SEBEPLER.map((r) => (
                <option key={r.key} value={r.key}>{lostReasonLabel(r.key, locale)}</option>
              ))}
            </select>
          ) : null}
          <select className={select} value={addTag} disabled={applying} onChange={(e) => setAddTag(e.target.value)}>
            <option value="">{c.bulkAddTag}</option>
            {tags.map((tag) => (
              <option key={tag.id} value={tag.id}>{tag.label}</option>
            ))}
          </select>
          <select className={select} value={removeTag} disabled={applying} onChange={(e) => setRemoveTag(e.target.value)}>
            <option value="">{c.bulkRemoveTag}</option>
            {tags.map((tag) => (
              <option key={tag.id} value={tag.id}>{tag.label}</option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={apply}
            disabled={!hasChanges || applying}
            className="btn-primary py-1.5 text-sm disabled:opacity-40"
          >
            {applying ? c.loading : c.bulkApply}
          </button>
          <button
            type="button"
            onClick={onClear}
            disabled={applying}
            className="btn-secondary px-2.5 py-1.5 text-sm"
            title={c.bulkClear}
            aria-label={c.bulkClear}
          >
            <X size={15} />
          </button>
        </div>
      </div>
      {error ? <p className="mt-1.5 text-xs text-red-600">{error}</p> : null}
    </div>
  );
}

function ProcessSummary({ lead }: { lead: Lead }) {
  const parts: string[] = [];
  if (lead.demo_gonderildi) parts.push(`Demo: ${lead.demo_tarihi || '✓'}`);
  if (lead.gorusme_tarihi) {
    parts.push(`Görüşme: ${lead.gorusme_tarihi}${lead.gorusme_saati ? ` ${lead.gorusme_saati}` : ''}`);
  }
  if (lead.teklif) parts.push(`Teklif: ${lead.teklif}`);

  if (!parts.length) return <span className="text-surface-800/40">—</span>;

  return (
    <div className="space-y-0.5 text-xs text-surface-800/70">
      {parts.map((part) => (
        <p key={part} className="truncate" title={part}>{part}</p>
      ))}
    </div>
  );
}

export default function LeadTable({
  leads,
  tags,
  loading,
  search,
  durumFilter,
  tagFilter,
  oncelikFilter,
  sehirFilter,
  cities,
  page,
  totalPages,
  total,
  onSearchChange,
  onDurumChange,
  onTagChange,
  onOncelikChange,
  onSehirChange,
  onPageChange,
  onAdd,
  onImport,
  onDiscover,
  onView,
  onEdit,
  onDelete,
  onBulkUpdate,
  employees = [],
  assigneeFilter = '',
  onAssigneeChange,
  onAssign,
  statusCounts,
}: Props) {
  const { app } = useLocale();
  const c = app.common;
  const discoverLabel = app.leadDiscovery.discoverLeads;
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const t = useTeamCopy();
  const selectable = Boolean(onBulkUpdate);
  const allSelected = leads.length > 0 && leads.every((lead) => selectedIds.has(lead.id));

  // Liste değiştiğinde (sayfa, filtre, kategori, yenileme) seçim sıfırlanır; görünmeyen kayıtlar yanlışlıkla güncellenmez.
  useEffect(() => {
    setSelectedIds(new Set());
  }, [leads]);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    setSelectedIds(allSelected ? new Set() : new Set(leads.map((lead) => lead.id)));
  };

  const selectBox = (lead: Lead, className = '') => (
    <input
      type="checkbox"
      className={`h-4 w-4 cursor-pointer accent-brand-500 ${className}`}
      checked={selectedIds.has(lead.id)}
      aria-label={c.selectLead}
      onClick={(e) => e.stopPropagation()}
      onChange={() => toggleSelect(lead.id)}
    />
  );
  const gridClass = selectable ? 'lead-grid lead-grid-sel' : 'lead-grid';
  const activeFilterCount = [durumFilter, tagFilter, oncelikFilter, sehirFilter, assigneeFilter].filter(Boolean).length;

  const durumSelect = (
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={durumFilter}
        onChange={(e) => {
          onDurumChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allStatuses}</option>
        {DURUM_STATUSES.map((status) => (
          <option key={status.value} value={status.value}>{app.statuses[status.value] ?? status.label}</option>
        ))}
      </select>
  );

  const showAssignee = employees.length > 0;
  const assigneeSelect = showAssignee && onAssigneeChange ? (
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={assigneeFilter}
        aria-label={t.assignee}
        onChange={(e) => {
          onAssigneeChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{t.everyone}</option>
        <option value="none">{t.unassigned}</option>
        {employees.map((person) => (
          <option key={person.id} value={person.id}>{person.display_name?.trim() || person.username}</option>
        ))}
      </select>
  ) : null;

  const filterSelects = (
    <>
      {durumSelect}
      {assigneeSelect}
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={tagFilter}
        onChange={(e) => {
          onTagChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allTags}</option>
        {tags.map((tag) => (
          <option key={tag.id} value={tag.id}>{tag.label}</option>
        ))}
      </select>
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={oncelikFilter}
        onChange={(e) => {
          onOncelikChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allPriorities}</option>
        {ONCELIK_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>{app.priorities[option.value] ?? option.label}</option>
        ))}
      </select>
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={sehirFilter}
        onChange={(e) => {
          onSehirChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allCities}</option>
        {cities.map((city) => (
          <option key={city} value={city}>{city}</option>
        ))}
      </select>
    </>
  );

  const desktopFilterSelects = (
    <>
      {assigneeSelect}
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={tagFilter}
        onChange={(e) => {
          onTagChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allTags}</option>
        {tags.map((tag) => (
          <option key={tag.id} value={tag.id}>{tag.label}</option>
        ))}
      </select>
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={oncelikFilter}
        onChange={(e) => {
          onOncelikChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allPriorities}</option>
        {ONCELIK_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>{app.priorities[option.value] ?? option.label}</option>
        ))}
      </select>
      <select
        className="input-field w-auto min-w-0 max-w-full py-1.5 text-sm"
        value={sehirFilter}
        onChange={(e) => {
          onSehirChange(e.target.value);
          onPageChange(1);
        }}
      >
        <option value="">{c.allCities}</option>
        {cities.map((city) => (
          <option key={city} value={city}>{city}</option>
        ))}
      </select>
    </>
  );

  return (
    <div className="card flex min-h-0 flex-1 flex-col overflow-hidden max-lg:min-w-0 max-lg:rounded-none max-lg:border-x-0 max-lg:shadow-none">
      <div className="hidden flex-wrap items-center gap-2 px-4 pt-4 lg:flex">
        <button
          type="button"
          onClick={() => {
            onDurumChange('');
            onPageChange(1);
          }}
          className={`status-chip ${durumFilter === '' ? 'status-chip-active' : ''}`}
        >
          {c.allStatuses}
          {statusCounts ? <span className="status-chip-n">{Object.values(statusCounts).reduce((sum, n) => sum + n, 0)}</span> : null}
        </button>
        {DURUM_STATUSES.filter((status) => durumFilter === status.value || (statusCounts ? (statusCounts[status.value] ?? 0) > 0 : true)).map((status) => (
          <button
            key={status.value}
            type="button"
            onClick={() => {
              onDurumChange(durumFilter === status.value ? '' : status.value);
              onPageChange(1);
            }}
            className={`status-chip ${durumFilter === status.value ? 'status-chip-active' : ''}`}
          >
            {app.statuses[status.value] ?? status.label}
            {statusCounts ? <span className="status-chip-n">{statusCounts[status.value] ?? 0}</span> : null}
          </button>
        ))}
      </div>

      <div className="shrink-0 border-b border-surface-200 p-3 max-lg:p-2.5">
        <div className="flex flex-col gap-2 lg:flex-row lg:flex-wrap lg:items-center">
          <div className="relative min-w-0 flex-1 lg:min-w-[12rem]">
            <Search size={15} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-surface-800/40" />
            <input
              className="input-field py-1.5 pl-8 text-sm"
              placeholder={c.search}
              value={search}
              onChange={(e) => {
                onSearchChange(e.target.value);
                onPageChange(1);
              }}
            />
          </div>

          <div className="flex items-center gap-2 lg:hidden">
            <button
              type="button"
              onClick={() => setMobileFiltersOpen((open) => !open)}
              className={`btn-secondary min-h-9 flex-1 justify-center py-2 text-xs ${
                activeFilterCount > 0 ? 'border-brand-500 text-brand-600' : ''
              }`}
            >
              <Filter size={14} />
              {c.filters}
              {activeFilterCount > 0 ? ` (${activeFilterCount})` : ''}
            </button>
            <button onClick={onAdd} className="btn-primary min-h-9 shrink-0 px-3 py-2" aria-label={c.newLead}>
              <Plus size={16} />
            </button>
            {onImport ? (
              <button onClick={onImport} className="btn-secondary min-h-9 shrink-0 px-3 py-2" aria-label={c.importExcel}>
                <FileSpreadsheet size={16} />
              </button>
            ) : null}
            {onDiscover ? (
              <button onClick={onDiscover} className="btn-secondary min-h-9 shrink-0 px-3 py-2" aria-label={discoverLabel}>
                <Compass size={16} />
              </button>
            ) : null}
          </div>

          {mobileFiltersOpen ? (
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:hidden">
              {filterSelects}
            </div>
          ) : null}

          <div className="hidden min-w-0 max-w-full flex-wrap items-center gap-2 lg:flex lg:w-auto">
            {desktopFilterSelects}
            <button onClick={onAdd} className="btn-primary justify-center py-1.5 text-sm">
              <Plus size={15} />
              {c.newLead}
            </button>
            {onImport ? (
              <button onClick={onImport} className="btn-secondary justify-center py-1.5 text-sm">
                <FileSpreadsheet size={15} />
                {c.importExcel}
              </button>
            ) : null}
            {onDiscover ? (
              <button onClick={onDiscover} className="btn-secondary justify-center py-1.5 text-sm">
                <Compass size={15} />
                {discoverLabel}
              </button>
            ) : null}
          </div>
        </div>
      </div>

      {selectable && selectedIds.size > 0 && onBulkUpdate ? (
        <BulkActionBar
          count={selectedIds.size}
          tags={tags}
          onApply={(changes) => onBulkUpdate([...selectedIds], changes)}
          employees={onAssign ? employees : []}
          onAssign={async (employeeId) => { await onAssign?.([...selectedIds], employeeId); }}
          onClear={() => setSelectedIds(new Set())}
        />
      ) : null}

      <div className="mobile-scroll-pane bg-white lg:hidden">
        {!loading && total > 0 ? (
          <div className="sticky top-0 z-10 flex items-center gap-2.5 border-b border-surface-200 bg-surface-50 px-3.5 py-2 text-xs font-medium text-surface-800/70">
            {selectable ? (
              <input
                type="checkbox"
                className="h-4 w-4 cursor-pointer accent-brand-500"
                checked={allSelected}
                aria-label={c.selectAll}
                title={c.selectAll}
                onChange={toggleSelectAll}
              />
            ) : null}
            {app.stats.total}: {total}
          </div>
        ) : null}
        {loading ? (
          <LeadListSkeleton label={c.loading} />
        ) : leads.length === 0 ? (
          <p className="px-3 py-10 text-center text-sm text-surface-800/50">{c.noRecords}</p>
        ) : (
          <div className="divide-y divide-surface-200">
            {leads.map((lead) => {
              const contactLine = lead.whatsapp || lead.instagram || lead.eposta || null;

              return (
                <article
                  key={lead.id}
                  onClick={() => onView(lead)}
                  className="cursor-pointer px-3.5 py-3 transition active:bg-brand-50/50"
                >
                  <div className="flex items-start gap-2.5">
                    {selectable ? selectBox(lead, 'mt-0.5 shrink-0') : null}
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold leading-snug text-surface-900 line-clamp-2">
                        {lead.isletme_adi}
                      </p>
                      {(lead.yetkili || lead.sehir || (showAssignee && lead.assignee_name)) ? (
                        <p className="mt-0.5 text-xs leading-relaxed text-surface-800/65">
                          {[lead.yetkili, lead.sehir, showAssignee && lead.assignee_name].filter(Boolean).join(' · ')}
                        </p>
                      ) : (
                        <p className="mt-0.5 text-xs text-surface-800/45">#{lead.id}</p>
                      )}
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <StatusBadge durum={lead.durum} size="xs" />
                        <PriorityBadge oncelik={lead.oncelik || 'orta'} size="xs" />
                        <TagBadges tags={lead.tags || []} />
                      </div>
                      {contactLine ? (
                        <p className="mt-1.5 truncate text-xs text-surface-800/60">{contactLine}</p>
                      ) : null}
                    </div>
                    <div className="flex shrink-0 flex-col gap-0.5">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            onEdit(lead);
                          }}
                          className="rounded-lg p-2 text-surface-800/60 hover:bg-brand-50 hover:text-brand-500"
                          title="Düzenle"
                        >
                          <Edit2 size={15} />
                        </button>
                        {onDelete ? (
<button
                          onClick={(e) => {
                            e.stopPropagation();
                            onDelete(lead);
                          }}
                          className="rounded-lg p-2 text-surface-800/60 hover:bg-red-50 hover:text-red-600"
                          title="Sil"
                        >
                          <Trash2 size={15} />
                        </button>
) : null}
                      </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>

      <div className="hidden min-h-0 flex-1 overflow-auto lg:block">
        <div className={`${gridClass} lead-row-head sticky top-0 z-10 grid items-center gap-x-4 border-b border-surface-200 bg-surface-50 px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-surface-800/50`}>
          {selectable ? (
            <input
              type="checkbox"
              className="h-4 w-4 cursor-pointer accent-brand-500"
              checked={allSelected}
              disabled={loading || leads.length === 0}
              aria-label={c.selectAll}
              title={c.selectAll}
              onChange={toggleSelectAll}
            />
          ) : null}
          <span>{c.business}</span>
          <span>{c.status}</span>
          <span>{c.priority}</span>
          <span>{c.contact}</span>
          <span className="hidden xl:block">{c.process}</span>
          <span className="text-right">{c.actions}</span>
        </div>

        {loading ? (
          <LeadListSkeleton label={c.loading} />
        ) : leads.length === 0 ? (
          <p className="px-3 py-10 text-center text-surface-800/50">{c.noRecords}</p>
        ) : (
          leads.map((lead) => {
            const instagramUrl = lead.instagram ? toInstagramUrl(lead.instagram) : null;

            return (
              <div
                key={lead.id}
                onClick={() => onView(lead)}
                className={`${gridClass} lead-row grid cursor-pointer items-center gap-x-4 border-b border-surface-100 px-5 py-3.5 transition hover:bg-brand-50/60 ${
                  selectedIds.has(lead.id) ? 'bg-brand-50' : ''
                }`}
              >
                {selectable ? <div>{selectBox(lead)}</div> : null}
                <div className="flex min-w-0 items-center gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-[15px] font-semibold text-surface-900" title={lead.isletme_adi}>
                      {lead.isletme_adi}
                    </p>
                    <p className="truncate text-xs text-surface-800/60">
                      {[lead.yetkili, lead.sehir, showAssignee && lead.assignee_name].filter(Boolean).join(' · ') || `#${lead.id}`}
                    </p>
                    {(lead.tags?.length ?? 0) > 0 ? (
                      <div className="mt-1">
                        <TagBadges tags={lead.tags || []} />
                      </div>
                    ) : null}
                  </div>
                </div>
                <div>
                  <StatusBadge durum={lead.durum} size="xs" />
                </div>
                <div className="whitespace-nowrap">
                  <PriorityBadge oncelik={lead.oncelik || 'orta'} size="xs" />
                </div>
                <div className="min-w-0 space-y-0.5 text-xs">
                  {lead.instagram ? (
                    instagramUrl ? (
                      <a
                        href={instagramUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="inline-flex max-w-full items-center gap-1 truncate text-brand-500 hover:underline"
                      >
                        {lead.instagram}
                        <ExternalLink size={10} />
                      </a>
                    ) : (
                      <span className="truncate">{lead.instagram}</span>
                    )
                  ) : null}
                  {lead.whatsapp && <p className="truncate font-mono text-surface-800">{lead.whatsapp}</p>}
                  {!lead.instagram && !lead.whatsapp && !lead.eposta && '—'}
                  <ContactQuickActions lead={lead} stopPropagation={(e) => e.stopPropagation()} />
                </div>
                <div className="hidden min-w-0 xl:block">
                  <ProcessSummary lead={lead} />
                </div>
                <div className="flex items-center justify-end gap-1">
                  <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onEdit(lead);
                        }}
                        className="rounded-lg p-2 text-surface-800/60 hover:bg-brand-50 hover:text-brand-500"
                        title="Düzenle"
                      >
                        <Edit2 size={15} />
                      </button>
                      {onDelete ? (
<button
                        onClick={(e) => {
                          e.stopPropagation();
                          onDelete(lead);
                        }}
                        className="rounded-lg p-2 text-surface-800/60 hover:bg-red-50 hover:text-red-600"
                        title="Sil"
                      >
                        <Trash2 size={15} />
                      </button>
) : null}
                </div>
              </div>
            );
          })
        )}
      </div>

      {totalPages > 1 && (
        <div className="flex shrink-0 items-center justify-between gap-2 border-t border-surface-200 px-3.5 py-2.5 text-xs max-lg:safe-bottom">
          <span className="text-surface-800/50">
            {c.page.replace('{page}', String(page)).replace('{total}', String(totalPages))}
            {total > 0 ? ` · ${total}` : ''}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={page <= 1 || loading}
              onClick={() => onPageChange(page - 1)}
              className="btn-secondary px-2.5 py-1.5 text-xs disabled:opacity-40"
            >
              {c.previousPage}
            </button>
            <button
              type="button"
              disabled={page >= totalPages || loading}
              onClick={() => onPageChange(page + 1)}
              className="btn-secondary px-2.5 py-1.5 text-xs disabled:opacity-40"
            >
              {c.nextPage}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
