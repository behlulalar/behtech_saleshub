import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, ChevronDown, ChevronRight, Loader2, Radar } from 'lucide-react';
import { api } from '../../api';
import type { EnrichBestSignal, EnrichResultItem, EnrichStatus, SignalFeedbackSummary } from '../../types';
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

function Tile({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg bg-surface-50 px-3 py-2">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">{label}</p>
      <p className="text-lg font-semibold text-surface-900">{value}</p>
    </div>
  );
}

export default function AgentEnrichmentView() {
  const [status, setStatus] = useState<EnrichStatus | null>(null);
  const [results, setResults] = useState<EnrichResultItem[]>([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [limit, setLimit] = useState(25);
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

  useEffect(() => {
    mounted.current = true;
    void refresh();
    return () => {
      mounted.current = false;
    };
  }, [refresh]);

  const active = Boolean(status?.batch?.active);
  useEffect(() => {
    if (!active) return undefined;
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [active, refresh]);

  const start = async () => {
    setStarting(true);
    setNotice('');
    try {
      const res = await api.runEnrichment({ limit });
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

  return (
    <div className="mx-auto min-w-0 max-w-5xl space-y-6" data-testid="agent-enrichment">
      <section className="card space-y-4 p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="flex items-center gap-2 text-base font-semibold text-surface-900">
              <Radar size={18} className="text-brand-500" /> Lead zenginleştirme ajanı
            </h3>
            <p className="mt-1 max-w-2xl text-sm text-surface-800/70">
              Aranmamış lead'ler için web sitesi, Instagram ve randevu sistemini internetten arar. Her bulgu <b>kaynak adresi ve
              alıntıyla</b> kaydedilir; alıntı kodla doğrulanır. <b>Hiçbir mesaj gönderilmez.</b> Beklemedeki kategoriler (örn.
              güzellik) ve aranmış lead'ler atlanır.
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              disabled={active || starting}
              className="input-field w-auto py-1.5 text-sm"
              aria-label="Lead sayısı"
            >
              {LIMIT_OPTIONS.map((n) => (
                <option key={n} value={n}>
                  {n} lead
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={start}
              disabled={active || starting || !status.tavily_configured}
              className="btn-primary gap-2 px-4 py-2 text-sm disabled:opacity-50"
              data-testid="agent-start"
            >
              {active || starting ? <Loader2 size={16} className="animate-spin" /> : <Radar size={16} />}
              {active ? 'Çalışıyor…' : starting ? 'Başlatılıyor…' : 'Zenginleştirmeyi başlat'}
            </button>
          </div>
        </div>

        {!status.tavily_configured ? (
          <p className="flex items-center gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
            <AlertTriangle size={15} /> TAVILY_API_KEY tanımlı değil. backend/.env dosyasına ekleyip backend'i yeniden başlatın.
          </p>
        ) : null}
        {notice ? <p className="rounded-lg bg-brand-50 px-3 py-2 text-sm text-brand-800">{notice}</p> : null}

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Tile label="Taranan lead" value={status.totals.leads_done} />
          <Tile label="Web araması (kredi)" value={status.totals.searches_used} />
          <Tile label="Aylık ücretsiz kredi" value="1.000" />
          <Tile label="Anahtar" value={status.tavily_configured ? 'Tanımlı' : 'Yok'} />
        </div>
        {feedback && feedback.correct + feedback.wrong > 0 ? (
          <p className="text-xs text-surface-800/60" data-testid="agent-precision">
            Sizin işaretlediğiniz bulgular: <b className="text-emerald-700">{feedback.correct} doğru</b>,{' '}
            <b className="text-red-700">{feedback.wrong} yanlış</b>
            {feedback.precision !== null ? ` · isabet %${Math.round(feedback.precision * 100)}` : ''}. Yanlışlar silinir ve
            ajan sonraki taramalarda bunlardan kaçınır.
          </p>
        ) : null}
      </section>

      {batch ? (
        <section className="card space-y-3 p-4" data-testid="agent-batch">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-surface-900">Son iş {batch.active ? '(devam ediyor)' : ''}</h3>
            <span className="text-xs text-surface-800/50">
              {batch.started_at ? new Date(batch.started_at).toLocaleString('tr-TR') : ''}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-surface-100">
            <div className="h-full rounded-full bg-brand-500 transition-all" style={{ width: `${doneShare}%` }} />
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
            <Tile label="Toplam" value={batch.total} />
            <Tile label="Tamamlandı" value={batch.done} />
            <Tile label="Başarısız" value={batch.failed} />
            <Tile label="Sırada" value={batch.pending + batch.running} />
            <Tile label="Sayfa okundu" value={batch.pages_fetched} />
          </div>
          {status.failures.length > 0 ? (
            <ul className="space-y-1 text-xs text-red-700">
              {status.failures.map((f) => (
                <li key={f.lead_id}>
                  <b>{f.name || `#${f.lead_id}`}</b>: {f.error ?? 'bilinmeyen hata'}
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}

      <section className="card overflow-hidden">
        <div className="border-b border-surface-200 px-4 py-3">
          <h3 className="text-base font-semibold text-surface-900">Sonuçlar</h3>
          <p className="text-xs text-surface-800/55">Satıra tıklayınca bulguların kaynağı ve alıntısı açılır.</p>
        </div>
        {results.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-surface-800/50">
            Henüz taranmış lead yok. "Zenginleştirmeyi başlat" ile başlayın.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm" data-testid="agent-results">
              <thead className="bg-surface-50 text-[11px] uppercase tracking-wide text-surface-800/50">
                <tr>
                  <th className="w-8 px-3 py-2" />
                  <th className="px-3 py-2">İşletme</th>
                  <th className="px-3 py-2">Web sitesi</th>
                  <th className="px-3 py-2">Instagram</th>
                  <th className="px-3 py-2">Randevu sistemi</th>
                  <th className="px-3 py-2">WhatsApp</th>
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
                          <td colSpan={6} className="bg-surface-50/60 px-4 py-4">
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
