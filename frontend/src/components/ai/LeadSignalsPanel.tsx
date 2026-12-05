import { useCallback, useEffect, useRef, useState } from 'react';
import { ExternalLink, Loader2, Radar } from 'lucide-react';
import { api } from '../../api';
import type { LeadSignalItem, LeadSignalsResponse } from '../../types';
import { ConfidenceChip, isHttpUrl, signalTypeLabel } from './signalUi';

const POLL_MS = 3000;
const MAX_POLLS = 60;

function SignalRow({ s }: { s: LeadSignalItem }) {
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
    </li>
  );
}

export default function LeadSignalsPanel({ leadId }: { leadId: number }) {
  const [data, setData] = useState<LeadSignalsResponse | null>(null);
  const [error, setError] = useState('');
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState('');
  const mounted = useRef(true);

  const load = useCallback(async () => {
    try {
      const res = await api.getLeadSignals(leadId);
      if (mounted.current) {
        setData(res);
        setError('');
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
          Henüz taranmadı. Web sitesi, Instagram ve randevu sistemi kaynaklı olarak aranır; hiçbir mesaj gönderilmez.
        </p>
      ) : null}

      {data && data.signals.length > 0 ? (
        <>
          <ul className="space-y-2">
            {data.signals.map((s) => (
              <SignalRow key={s.id} s={s} />
            ))}
          </ul>
          <p className="mt-2 text-[11px] text-surface-800/45">
            Bilgiler otomatik toplanır. <b>Çıkarım</b> kaynağı doğrulanmamış demektir; <b>Tespit edilmedi</b> yokluk kanıtı
            değildir. {data.enriched_at ? `Son tarama: ${new Date(data.enriched_at).toLocaleString('tr-TR')}.` : ''}
            {data.last_error ? ` Not: ${data.last_error}` : ''}
          </p>
        </>
      ) : null}
    </section>
  );
}
