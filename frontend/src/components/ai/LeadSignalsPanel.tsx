import { useCallback, useEffect, useRef, useState } from 'react';
import { Check, ExternalLink, Loader2, Radar, X } from '../../ui-icons';
import { api } from '../../api';
import type { LeadSignalItem, LeadSignalsResponse } from '../../types';
import { ConfidenceChip, isHttpUrl, signalTypeLabel } from './signalUi';

const POLL_MS = 3000;
const MAX_POLLS = 60;

const WRONG_REASONS = ['Başka işletme', 'Başka şehir', 'Hesap/site artık yok', 'Diğer'];

const FIELD_LABEL: Record<string, string> = { instagram: 'Instagram', whatsapp: 'telefon', eposta: 'e-posta' };

/** Bulgunun lead kaydıyla ilişkisi: kayıtta aynısı var mı, boş mu, farklı mı. */
function LeadFieldNote({ s }: { s: LeadSignalItem }) {
  if (!s.lead_field || !s.lead_status) return null;
  const field = FIELD_LABEL[s.lead_field] ?? s.lead_field;
  if (s.lead_status === 'same') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700" data-testid="signal-in-lead">
        <Check size={12} /> Kayıttaki {field} ile aynı
      </span>
    );
  }
  if (s.lead_status === 'different') {
    return <span className="text-[11px] text-amber-800">Kayıtta farklı bir {field} var</span>;
  }
  return <span className="text-[11px] text-surface-800/55">Kayıtta {field} yok; doğru derseniz eklenir</span>;
}

function FeedbackButtons({ s, onDone }: { s: LeadSignalItem; onDone: (applied: boolean) => void }) {
  const [busy, setBusy] = useState(false);
  const [askReason, setAskReason] = useState(false);
  const [err, setErr] = useState('');

  const send = async (verdict: 'correct' | 'wrong', reason = '', replace = false) => {
    setBusy(true);
    setErr('');
    try {
      const res = await api.sendSignalFeedback(s.id, verdict, reason, replace);
      onDone(Boolean(res.applied_field));
    } catch (e) {
      setErr(e instanceof Error && e.message ? e.message : 'Kaydedilemedi');
      setBusy(false);
    }
  };

  if (s.feedback === 'correct') {
    return (
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700"><Check size={12} /> Doğru işaretlendi</span>
        {s.lead_status === 'different' && s.lead_field ? (
          <button type="button" disabled={busy} onClick={() => void send('correct', '', true)}
            className="rounded border border-surface-200 bg-white px-2 py-0.5 text-[11px] font-medium text-surface-800 hover:bg-surface-50 disabled:opacity-50"
            data-testid="signal-replace">
            Kayıttakini bununla değiştir
          </button>
        ) : null}
        {err ? <span className="text-[11px] text-red-700">{err}</span> : null}
      </div>
    );
  }
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5" data-testid="signal-feedback">
      {askReason ? (
        <>
          <span className="text-[11px] text-surface-800/60">Neden yanlış?</span>
          {WRONG_REASONS.map((r) => (
            <button key={r} type="button" disabled={busy} onClick={() => void send('wrong', r)}
              className="rounded border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 hover:bg-red-100 disabled:opacity-50">
              {r}
            </button>
          ))}
          <button type="button" onClick={() => setAskReason(false)} className="text-[11px] text-surface-800/50 hover:underline">Vazgeç</button>
        </>
      ) : (
        <>
          <button type="button" disabled={busy} onClick={() => void send('correct')}
            className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100 disabled:opacity-50"
            data-testid="signal-correct">
            <Check size={11} /> Doğru
          </button>
          <button type="button" disabled={busy} onClick={() => setAskReason(true)}
            className="inline-flex items-center gap-1 rounded border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 hover:bg-red-100 disabled:opacity-50"
            data-testid="signal-wrong">
            <X size={11} /> Yanlış
          </button>
        </>
      )}
      {err ? <span className="text-[11px] text-red-700">{err}</span> : null}
    </div>
  );
}

function SignalRow({ s, onFeedback }: { s: LeadSignalItem; onFeedback: (applied: boolean) => void }) {
  const muted = s.confidence === 'not_found';
  return (
    <li className={`rounded-lg border px-3 py-2 ${muted ? 'border-surface-100 bg-surface-50/60' : 'border-surface-200 bg-white'}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-surface-800/50">{signalTypeLabel(s.type)}</span>
        <ConfidenceChip confidence={s.confidence} />
        <span className="min-w-0 flex-1 truncate text-sm font-medium text-surface-900" title={s.value}>
          {isHttpUrl(s.value) ? (
            <a href={s.value} target="_blank" rel="noopener noreferrer" className="text-brand-700 hover:underline">
              {s.value}
            </a>
          ) : (
            s.value
          )}
        </span>
      </div>
      {s.quote || s.source_url ? (
        <p className="mt-1 text-xs text-surface-800/60">
          {s.quote ? <span className="italic">“{s.quote}”</span> : null}
          {isHttpUrl(s.source_url) ? (
            <a
              href={s.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="ml-2 inline-flex items-center gap-1 font-medium text-brand-700 hover:underline"
            >
              Kaynak <ExternalLink size={11} />
            </a>
          ) : s.source_kind === 'crm' ? (
            <span className="ml-2">(CRM kaydı)</span>
          ) : null}
        </p>
      ) : null}
      {!muted && s.lead_status ? (
        <div className="mt-1">
          <LeadFieldNote s={s} />
        </div>
      ) : null}
      {!muted ? <FeedbackButtons s={s} onDone={onFeedback} /> : null}
    </li>
  );
}

export default function LeadSignalsPanel({
  leadId,
  onLeadChanged,
  onSignals,
}: {
  leadId: number;
  /** Doğru bulgu lead alanına yazıldığında lead'i yeniden yüklemek için. */
  onLeadChanged?: () => void;
  /** Yüklenen sinyaller (iletişim kartındaki doğrulama tikleri için). */
  onSignals?: (signals: LeadSignalItem[]) => void;
}) {
  const [data, setData] = useState<LeadSignalsResponse | null>(null);
  const [error, setError] = useState('');
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState('');
  const mounted = useRef(true);
  const onSignalsRef = useRef(onSignals);
  onSignalsRef.current = onSignals;

  const load = useCallback(async () => {
    try {
      const res = await api.getLeadSignals(leadId);
      if (mounted.current) {
        setData(res);
        setError('');
        onSignalsRef.current?.(res.signals);
      }
    } catch (err) {
      if (mounted.current) setError(err instanceof Error && err.message ? err.message : 'Sinyaller alınamadı');
    }
  }, [leadId]);

  useEffect(() => {
    mounted.current = true;
    void load();
    return () => {
      mounted.current = false;
    };
  }, [load]);

  const scan = async () => {
    setRunning(true);
    setNotice('');
    try {
      const started = await api.runEnrichment({ lead_ids: [leadId], include_done: true });
      if (!started.batch_id) {
        setNotice(started.message);
        return;
      }
      for (let i = 0; i < MAX_POLLS; i += 1) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        if (!mounted.current) return;
        const status = await api.getEnrichStatus();
        if (!status.batch?.active) break;
      }
      await load();
    } catch (err) {
      setNotice(err instanceof Error && err.message ? err.message : 'Tarama başlatılamadı');
    } finally {
      if (mounted.current) setRunning(false);
    }
  };

  return (
    <section data-testid="lead-signals">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-surface-800">
          <Radar size={15} /> Kanıtlı sinyaller
        </h3>
        <button
          type="button"
          onClick={scan}
          disabled={running}
          className="btn-secondary gap-1.5 px-2.5 py-1 text-xs disabled:opacity-50"
          data-testid="lead-signals-scan"
        >
          {running ? <Loader2 size={13} className="animate-spin" /> : <Radar size={13} />}
          {running ? 'Taranıyor…' : data?.signals.length ? 'Yeniden tara' : 'Bu lead\'i tara'}
        </button>
      </div>

      {error ? <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700">{error}</p> : null}
      {notice ? <p className="mb-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{notice}</p> : null}

      {data && data.signals.length === 0 && !error ? (
        <p className="rounded-lg border border-dashed border-surface-200 px-3 py-4 text-center text-xs text-surface-800/50">
          Henüz taranmadı.
        </p>
      ) : null}

      {data && data.signals.length > 0 ? (
        <>
          <ul className="space-y-2">
            {data.signals.map((s) => (
              <SignalRow
                key={s.id}
                s={s}
                onFeedback={(applied) => {
                  void load();
                  if (applied) onLeadChanged?.();
                }}
              />
            ))}
          </ul>
          {data.enriched_at ? (
            <p className="mt-2 text-[11px] text-surface-800/45">
              Son tarama: {new Date(data.enriched_at).toLocaleString('tr-TR')}
            </p>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
