import { useState } from 'react';
import { api } from '../../api';
import { Check, CheckCircle2, ChevronDown, ChevronUp, ExternalLink, Pencil, X } from '../../ui-icons';
import type { AgentFindingItem } from '../../types';
import { FIELD_LABEL, SOURCE_LABEL, fieldText, formatDateTime, instagramHandle, safeHttpUrl, splitWebPresence } from './agentUi';

interface Props {
  finding: AgentFindingItem;
  rejectReasons: { id: string; label: string }[];
  onDecided: (updated: AgentFindingItem) => void;
  onOpenLead?: (leadId: number) => void;
  /** Gelen kutusu listesinde: kart tek satır durur, tıklayınca açılır. */
  collapsible?: boolean;
}

/** Bulgu türüne göre kartta gösterilecek alanlar. */
const SHOWN: Record<string, string[]> = {
  lead_candidate: ['segment', 'whatsapp', 'website', 'instagram', 'eposta', 'adres'],
  followup_task: ['due_date', 'priority', 'channel', 'draft_model'],
  message_draft: ['channel', 'audience', 'draft_model'],
  market_note: ['website'],
  segment_suggestion: [],
  close_lead: [],
};

const PRIORITY_LABEL: Record<string, string> = { yuksek: 'Yüksek', orta: 'Orta', dusuk: 'Düşük' };

const LONG_FIELDS = new Set(['body', 'description', 'notlar', 'text']);

const STATUS_LABEL: Record<string, string> = {
  approved: 'Onaylandı',
  edited: 'Düzeltilip onaylandı',
  rejected: 'Reddedildi',
  expired: 'Süresi doldu',
};

/** Satırda gösterilecek ad: "İşletme — teklif takibi" başlığının işletme kısmı. */
function rowName(f: AgentFindingItem): string {
  return f.title.split(' — ')[0] || f.title;
}

/** Satırın ikinci bilgisi: takipte neden, adayda puan ve yer. */
function rowDetail(f: AgentFindingItem): string {
  if (f.type === 'lead_candidate') {
    const p = f.payload;
    const bits: string[] = [];
    if (p.google_rating != null) bits.push(`Puan ${Number(p.google_rating).toFixed(1)} · ${fieldText(p.google_rating_count) || 0} değerlendirme`);
    const place = [fieldText(p.ilce), fieldText(p.sehir)].filter(Boolean).join(', ');
    if (place) bits.push(place);
    return bits.join(' · ') || f.summary;
  }
  if (f.type === 'close_lead') return `Kapatılsın mı? ${f.summary}`;
  return f.summary;
}

function rowTag(f: AgentFindingItem): string {
  if (f.type === 'lead_candidate') return fieldText(f.payload.whatsapp) ? 'Telefon var' : '';
  return fieldText(f.payload.channel);
}

function renderField(key: string, value: string) {
  if (key === 'priority') return PRIORITY_LABEL[value] ?? value;
  if (key === 'instagram') {
    const handle = instagramHandle(value);
    if (!handle) return value;
    return (
      <a
        href={`https://www.instagram.com/${handle}/`}
        target="_blank"
        rel="noopener noreferrer"
        className="text-brand-700 underline-offset-2 hover:underline"
      >
        @{handle}
      </a>
    );
  }
  if (key === 'website') {
    const link = safeHttpUrl(value);
    if (!link) return value;
    return (
      <a href={link.href} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline-offset-2 hover:underline">
        {link.label}
      </a>
    );
  }
  return value;
}

export default function FindingCard({ finding: f, rejectReasons, onDecided, onOpenLead, collapsible = false }: Props) {
  const [expanded, setExpanded] = useState(!collapsible);
  const [mode, setMode] = useState<'view' | 'edit' | 'reject'>('view');
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [reason, setReason] = useState(rejectReasons[0]?.id ?? 'diger');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const open = f.status === 'new';

  const startEdit = () => {
    const initial: Record<string, string> = {};
    for (const k of f.editable_fields) initial[k] = fieldText(f.payload[k]);
    setEdits(initial);
    setMode('edit');
    setError('');
  };

  const run = async (fn: () => Promise<AgentFindingItem>) => {
    setBusy(true);
    setError('');
    try {
      onDecided(await fn());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'İşlem başarısız');
      setExpanded(true); // hata satırda görünmez; kartı aç
    } finally {
      setBusy(false);
    }
  };

  const approve = () => run(() => api.approveFinding(f.id));
  const approveEdited = () => {
    const changed: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(edits)) {
      const original = fieldText(f.payload[k]);
      if (v === original) continue;
      if (k === 'segment') {
        try {
          changed[k] = JSON.parse(v);
        } catch {
          setError('Hedef bilgisi geçerli değil');
          return;
        }
      } else changed[k] = v;
    }
    void run(() => api.approveFinding(f.id, changed, note));
  };
  const reject = () => run(() => api.rejectFinding(f.id, reason, note));

  if (!expanded) {
    const tag = rowTag(f);
    return (
      <article
        className="flex items-center gap-3 rounded-lg border border-surface-200 bg-white px-3 py-2 hover:border-surface-300"
        data-testid="finding-row"
      >
        <button
          type="button"
          className="flex min-w-0 flex-1 items-center gap-3 text-left"
          onClick={() => setExpanded(true)}
          aria-expanded={false}
          aria-label={`${rowName(f)} ayrıntıları aç`}
        >
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium text-surface-900">{rowName(f)}</span>
            <span className="block truncate text-xs text-surface-800/60">{rowDetail(f)}</span>
          </span>
          {tag ? <span className="hidden shrink-0 text-xs text-surface-800/55 sm:inline">{tag}</span> : null}
          {!open ? (
            <span className="shrink-0 text-xs font-medium text-surface-800/70">{STATUS_LABEL[f.status] ?? f.status}</span>
          ) : null}
          <ChevronDown size={16} className="shrink-0 text-surface-800/45" />
        </button>
        {open ? (
          <span className="flex shrink-0 gap-1">
            <button
              type="button"
              className="rounded-md p-1.5 text-surface-800/60 hover:bg-rose-50 hover:text-rose-700"
              onClick={() => {
                setExpanded(true);
                setMode('reject');
              }}
              aria-label={`${rowName(f)} reddet`}
              title="Reddet (neden seçilir)"
            >
              <X size={16} />
            </button>
            <button
              type="button"
              className="rounded-md p-1.5 text-surface-800/60 hover:bg-emerald-50 hover:text-emerald-700 disabled:opacity-50"
              onClick={() => void approve()}
              disabled={busy}
              aria-label={`${rowName(f)} onayla`}
              title="Onayla"
            >
              <Check size={16} />
            </button>
          </span>
        ) : null}
      </article>
    );
  }

  // Adaylarda web sitesi alanındaki Instagram adresi Instagram olarak gösterilir (eski bulgular)
  const view: Record<string, unknown> =
    f.type === 'lead_candidate' ? { ...f.payload, ...splitWebPresence(f.payload) } : f.payload;
  const shown = (SHOWN[f.type] ?? []).filter((k) => fieldText(view[k]));
  const body = fieldText(f.payload.body || f.payload.text);

  return (
    <article className="rounded-xl border border-surface-200 bg-white p-4" data-testid="finding-card">
      <header className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded bg-surface-100 px-2 py-0.5 font-medium text-surface-800">{f.type_label}</span>
        <span className="text-surface-800/55">{f.agent_label}</span>
        <span
          className={`rounded px-2 py-0.5 font-medium ${
            f.confidence === 'verified' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
          }`}
          title={
            f.confidence === 'verified'
              ? 'Her bilginin alıntısı kaynakta kodla bulundu'
              : 'En az bir bilginin alıntısı kaynakta doğrulanamadı; kontrol edin'
          }
        >
          {f.confidence === 'verified' ? 'Doğrulandı' : 'Kısmi'}
        </span>
        <span className="ml-auto text-surface-800/45">{formatDateTime(f.created_at)}</span>
        {collapsible ? (
          <button
            type="button"
            className="rounded-md p-1 text-surface-800/50 hover:bg-surface-100"
            onClick={() => {
              setExpanded(false);
              setMode('view');
            }}
            aria-label="Kapat"
            aria-expanded
          >
            <ChevronUp size={16} />
          </button>
        ) : null}
      </header>

      <h3 className="mt-2 text-sm font-semibold text-surface-900">{f.title}</h3>
      {f.summary ? <p className="mt-0.5 text-sm text-surface-800/75">{f.summary}</p> : null}

      {shown.length ? (
        <dl className="mt-2 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
          {shown.map((k) => (
            <div key={k} className="flex min-w-0 gap-1.5">
              <dt className="shrink-0 text-surface-800/50">{FIELD_LABEL[k] ?? k}:</dt>
              <dd className="truncate text-surface-900">
                {renderField(k, fieldText(view[k]))}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}

      {body ? (
        <p className="mt-2 whitespace-pre-wrap rounded-lg bg-surface-50 px-3 py-2 text-sm text-surface-900">{body}</p>
      ) : null}

      {f.evidence.length ? (
        <div className="mt-3 space-y-1.5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-surface-800/45">Kanıtlar</p>
          {f.evidence.map((e, i) => (
            <div key={i} className="rounded-lg border border-surface-100 px-3 py-2 text-sm">
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-surface-800/55">
                {e.verified ? (
                  <CheckCircle2 size={13} className="text-emerald-600" aria-label="Kaynakta bulundu" />
                ) : (
                  <span className="text-amber-700">Doğrulanamadı ·</span>
                )}
                <span>{SOURCE_LABEL[e.source_kind] ?? e.source_kind}</span>
                {e.field && e.field !== 'claim' ? <span>· {FIELD_LABEL[e.field] ?? e.field}</span> : null}
                {e.source_url ? (
                  <a
                    href={e.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ml-auto inline-flex items-center gap-1 text-brand-700 hover:underline"
                  >
                    Kaynağı aç <ExternalLink size={12} />
                  </a>
                ) : null}
              </div>
              <blockquote className="mt-1 border-l-2 border-surface-200 pl-2 text-surface-800">“{e.quote}”</blockquote>
            </div>
          ))}
        </div>
      ) : null}

      {error ? <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p> : null}

      {!open ? (
        <footer className="mt-3 flex flex-wrap items-center gap-2 text-xs text-surface-800/60">
          <span className="font-medium text-surface-800">{STATUS_LABEL[f.status] ?? f.status}</span>
          {f.decided_at ? <span>· {formatDateTime(f.decided_at)}</span> : null}
          {f.decision_reason ? (
            <span>· {rejectReasons.find((r) => r.id === f.decision_reason)?.label ?? f.decision_reason}</span>
          ) : null}
          {f.decision_note ? <span>· {f.decision_note}</span> : null}
          {f.lead_id && onOpenLead ? (
            <button type="button" className="ml-auto text-brand-700 hover:underline" onClick={() => onOpenLead(f.lead_id!)}>
              Lead'i aç
            </button>
          ) : null}
        </footer>
      ) : mode === 'edit' ? (
        <div className="mt-3 space-y-3 border-t border-surface-100 pt-3">
          {f.editable_fields.map((k) => (
            <div key={k}>
              <label className="label-field" htmlFor={`f${f.id}-${k}`}>{FIELD_LABEL[k] ?? k}</label>
              {LONG_FIELDS.has(k) || k === 'segment' ? (
                <textarea
                  id={`f${f.id}-${k}`}
                  className="input-field min-h-[72px]"
                  value={edits[k] ?? ''}
                  onChange={(e) => setEdits({ ...edits, [k]: e.target.value })}
                />
              ) : (
                <input
                  id={`f${f.id}-${k}`}
                  className="input-field"
                  value={edits[k] ?? ''}
                  onChange={(e) => setEdits({ ...edits, [k]: e.target.value })}
                />
              )}
            </div>
          ))}
          <input className="input-field" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Not (isteğe bağlı)" />
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setMode('view')} disabled={busy}>
              Vazgeç
            </button>
            <button type="button" className="btn-primary" onClick={approveEdited} disabled={busy}>
              <Check size={16} /> Düzeltip onayla
            </button>
          </div>
        </div>
      ) : mode === 'reject' ? (
        <div className="mt-3 space-y-3 border-t border-surface-100 pt-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label-field" htmlFor={`r${f.id}`}>Neden</label>
              <select id={`r${f.id}`} className="input-field" value={reason} onChange={(e) => setReason(e.target.value)}>
                {rejectReasons.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-field" htmlFor={`n${f.id}`}>Not</label>
              <input id={`n${f.id}`} className="input-field" value={note} onChange={(e) => setNote(e.target.value)} placeholder="İsteğe bağlı" />
            </div>
          </div>
          <p className="text-xs text-surface-800/55">Reddedilen öneri bir daha gelmez.</p>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setMode('view')} disabled={busy}>
              Vazgeç
            </button>
            <button type="button" className="btn-primary bg-rose-600 hover:bg-rose-700" onClick={() => void reject()} disabled={busy}>
              <X size={16} /> Reddet
            </button>
          </div>
        </div>
      ) : (
        <footer className="mt-3 flex flex-wrap justify-end gap-2 border-t border-surface-100 pt-3">
          <button type="button" className="btn-secondary" onClick={() => { setMode('reject'); setError(''); }} disabled={busy}>
            <X size={16} /> Reddet
          </button>
          {f.editable_fields.length ? (
            <button type="button" className="btn-secondary" onClick={startEdit} disabled={busy}>
              <Pencil size={16} /> Düzelt
            </button>
          ) : null}
          <button type="button" className="btn-primary" onClick={() => void approve()} disabled={busy}>
            <Check size={16} /> Onayla
          </button>
        </footer>
      )}
    </article>
  );
}
