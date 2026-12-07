import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, Loader2, Play } from '../../ui-icons';
import { api } from '../../api';
import type { EnrichBestSignal, EnrichPreview, EnrichResultItem, EnrichStatus, SignalFeedbackSummary } from '../../types';
import LeadSignalsPanel from './LeadSignalsPanel';
import { ConfidenceChip, isHttpUrl } from './signalUi';

const POLL_MS = 3000;
const LIMIT_OPTIONS = [10, 25, 50, 100];

function Cell({ s }: { s: EnrichBestSignal | null }) {
  if (!s) return <span className="text-surface-800/30">—</span>;
  const muted = s.confidence === 'not_found';
  return (
    <div className="min-w-0 space-y-0.5">
      <p className={`truncate text-sm ${muted ? 'text-surface-800/50' : 'font-medium text-surface-900'}`} title={s.value}>
        {isHttpUrl(s.value) ? s.value.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '') : s.value}
      </p>
      <ConfidenceChip confidence={s.confidence} />
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-1">
      <span className="text-[11px] font-medium uppercase tracking-wide text-surface-800/50">{label}</span>
      {children}
    </label>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-base font-semibold text-surface-900">{value}</span>
      <span className="text-xs text-surface-800/55">{label}</span>
    </div>
  );
}

export default function AgentEnrichmentView() {
  const [status, setStatus] = useState<EnrichStatus | null>(null);
  const [results, setResults] = useState<EnrichResultItem[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [category, setCategory] = useState('');
  const [city, setCity] = useState('');
  const [limit, setLimit] = useState(25);
  const [preview, setPreview] = useState<EnrichPreview | null>(null);
  const [starting, setStarting] = useState(false);
  const [openLead, setOpenLead] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<SignalFeedbackSummary | null>(null);
  const mounted = useRef(true);

  const refresh = useCallback(async () => {
    try {
      const [s, r, f] = await Promise.all([api.getEnrichStatus(), api.getEnrichResults(100), api.getFeedbackSummary()]);
      if (!mounted.current) return;
      setStatus(s);
      setResults(r.items);
      setFeedback(f);
      setError('');
    } catch (err) {
      if (mounted.current) setError(err instanceof Error && err.message ? err.message : 'Veri alınamadı');
    }
  }, []);

  const loadPreview = useCallback(async (cat: string, cty: string) => {
    try {
      const p = await api.getEnrichPreview({ category: cat || undefined, city: cty || undefined });
      if (mounted.current) setPreview(p);
    } catch {
      if (mounted.current) setPreview(null);
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    void refresh();
    return () => {
      mounted.current = false;
    };
  }, [refresh]);

  useEffect(() => {
    void loadPreview(category, city);
  }, [category, city, loadPreview]);

  const active = Boolean(status?.batch?.active);
  useEffect(() => {
    if (!active) return undefined;
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [active, refresh]);

  // Bir iş bitince taranabilir sayıları yenile
  useEffect(() => {
    if (!active) void loadPreview(category, city);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  const start = async () => {
    setStarting(true);
    setNotice('');
    try {
      const res = await api.runEnrichment({ limit, category: category || undefined, city: city || undefined });
      setNotice(res.message);
      await refresh();
    } catch (err) {
      setNotice(err instanceof Error && err.message ? err.message : 'Başlatılamadı');
    } finally {
      setStarting(false);
    }
  };

  if (error && !status) {
    return <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>;
  }
  if (!status) {
    return <div className="flex items-center justify-center py-24 text-surface-800/50">Yükleniyor…</div>;
  }

  const batch = status.batch;
  const doneShare = batch && batch.total > 0 ? Math.round(((batch.done + batch.failed) / batch.total) * 100) : 0;
  const eligible = preview?.eligible ?? 0;
  const willScan = Math.min(limit, eligible);
  const keyMissing = !status.tavily_configured;

  return (
    <div className="mx-auto min-w-0 max-w-6xl space-y-5" data-testid="agent-enrichment">
      <section className="card p-0">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-100 px-5 py-4">
          <div className="min-w-0">
            <h3 className="text-base font-semibold text-surface-900">Lead zenginleştirme</h3>
            <p className="mt-0.5 text-sm text-surface-800/60">Web sitesi, Instagram ve randevu sistemi taraması</p>
          </div>
          <div className="flex items-center gap-4">
            <Stat label="taranan lead" value={status.totals.leads_done} />
            <Stat label="arama" value={status.totals.searches_used} />
            {feedback && feedback.precision !== null && feedback.correct + feedback.wrong > 0 ? (
              <span data-testid="agent-precision" title={`${feedback.correct} doğru, ${feedback.wrong} yanlış işaretlendi`}>
                <Stat label="isabet" value={`%${Math.round(feedback.precision * 100)}`} />
              </span>
            ) : null}
          </div>
        </div>

        <div className="grid gap-3 px-5 py-4 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_8rem_auto] lg:items-end">
          <Field label="Kategori">
            <select
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setCity('');
              }}
              disabled={active || starting}
              className="input-field py-2 text-sm"
              aria-label="Kategori"
              data-testid="agent-category"
            >
              <option value="">Tüm kategoriler</option>
              {(preview?.categories ?? []).map((c) => (
                <option key={c.id} value={c.id} disabled={c.paused || c.eligible === 0}>
                  {c.label}
                  {c.paused ? ' (beklemede)' : ` (${c.eligible})`}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Şehir">
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              disabled={active || starting}
              className="input-field py-2 text-sm"
              aria-label="Şehir"
              data-testid="agent-city"
            >
              <option value="">Tüm şehirler</option>
              {(preview?.cities ?? []).map((c) => (
                <option key={c.value} value={c.value}>
                  {c.value} ({c.count})
                </option>
              ))}
            </select>
          </Field>
          <Field label="Adet">
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              disabled={active || starting}
              className="input-field py-2 text-sm"
              aria-label="Lead sayısı"
            >
              {LIMIT_OPTIONS.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </Field>
          <button
            type="button"
            onClick={start}
            disabled={active || starting || keyMissing || willScan === 0}
            className="btn-primary h-[38px] justify-center gap-2 px-5 text-sm disabled:opacity-50"
            data-testid="agent-start"
          >
            {active || starting ? <Loader2 size={15} className="animate-spin" /> : <Play size={14} />}
            {active ? 'Çalışıyor' : starting ? 'Başlatılıyor' : 'Taramayı başlat'}
          </button>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-surface-100 bg-surface-50/60 px-5 py-2.5 text-xs text-surface-800/65" data-testid="agent-summary">
          <span>
            <b className="text-surface-900">{willScan}</b> lead taranacak
            <span className="text-surface-800/45"> · filtreye uyan {eligible}</span>
            {preview && preview.paused_skipped > 0 ? (
              <span className="text-surface-800/45"> · {preview.paused_skipped} lead beklemedeki kategoride, atlanır</span>
            ) : null}
          </span>
          {keyMissing ? <span className="font-medium text-rose-600">Tavily anahtarı tanımlı değil</span> : null}
        </div>
        {notice ? <p className="border-t border-surface-100 px-5 py-2.5 text-sm text-brand-800">{notice}</p> : null}
      </section>

      {batch ? (
        <section className="card space-y-3 p-5" data-testid="agent-batch">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-surface-900">{batch.active ? 'Tarama sürüyor' : 'Son tarama'}</h3>
            <span className="text-xs text-surface-800/50">
              {batch.started_at ? new Date(batch.started_at).toLocaleString('tr-TR') : ''}
            </span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-100">
            <div className="h-full rounded-full bg-brand-500 transition-all" style={{ width: `${doneShare}%` }} />
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-1">
            <Stat label="toplam" value={batch.total} />
            <Stat label="tamamlandı" value={batch.done} />
            <Stat label="başarısız" value={batch.failed} />
            <Stat label="sırada" value={batch.pending + batch.running} />
            <Stat label="sayfa okundu" value={batch.pages_fetched} />
          </div>
          {status.failures.length > 0 ? (
            <ul className="space-y-1 text-xs text-rose-700">
              {status.failures.map((f) => (
                <li key={f.lead_id}>
                  <b>{f.name || `#${f.lead_id}`}</b>: {f.error ?? 'bilinmeyen hata'}
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}

      <section className="card overflow-hidden p-0">
        <div className="border-b border-surface-100 px-5 py-4">
          <h3 className="text-base font-semibold text-surface-900">Sonuçlar</h3>
        </div>
        {results.length === 0 ? (
          <p className="px-5 py-12 text-center text-sm text-surface-800/50">Henüz taranmış lead yok.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm" data-testid="agent-results">
              <thead className="bg-surface-50 text-[11px] uppercase tracking-wide text-surface-800/50">
                <tr>
                  <th className="w-8 px-3 py-2.5" />
                  <th className="px-3 py-2.5">İşletme</th>
                  <th className="px-3 py-2.5">Web sitesi</th>
                  <th className="px-3 py-2.5">Instagram</th>
                  <th className="px-3 py-2.5">Randevu sistemi</th>
                  <th className="px-3 py-2.5">WhatsApp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {results.map((item) => {
                  const open = openLead === item.lead_id;
                  return (
                    <Fragment key={item.lead_id}>
                      <tr className="cursor-pointer align-top hover:bg-surface-50/70" onClick={() => setOpenLead(open ? null : item.lead_id)}>
                        <td className="px-3 py-3 text-surface-800/50">{open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}</td>
                        <td className="px-3 py-3">
                          <p className="font-medium text-surface-900">{item.name}</p>
                          <p className="text-xs text-surface-800/50">{item.city}</p>
                        </td>
                        <td className="max-w-[200px] px-3 py-3"><Cell s={item.website} /></td>
                        <td className="max-w-[160px] px-3 py-3"><Cell s={item.instagram} /></td>
                        <td className="max-w-[160px] px-3 py-3"><Cell s={item.booking} /></td>
                        <td className="max-w-[140px] px-3 py-3"><Cell s={item.whatsapp} /></td>
                      </tr>
                      {open ? (
                        <tr>
                          <td colSpan={6} className="bg-surface-50/60 px-5 py-4">
                            <LeadSignalsPanel leadId={item.lead_id} />
                          </td>
                        </tr>
                      ) : null}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
