import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Loader2, Plug, XCircle } from 'lucide-react';
import { api } from '../../api';
import { useLocale } from '../../i18n/locale';
import type { NvidiaTestResult, NvidiaUsage } from '../../types';

const COPY = {
  tr: {
    loading: 'Yükleniyor…',
    loadError: 'Kullanım verisi alınamadı',
    connection: 'NVIDIA bağlantısı',
    keyOk: 'Anahtar tanımlı',
    keyMissing: 'Anahtar tanımlı değil',
    model: 'Yapılandırılan model',
    endpoint: 'Uç nokta',
    test: 'Bağlantıyı test et',
    testing: 'Test ediliyor…',
    testHint: 'Tek küçük bir istek atar; NVIDIA\'nın cevapta bildirdiği model adı ve süre aşağıda görünür.',
    okTitle: 'NVIDIA yanıt verdi',
    failTitle: 'Bağlantı başarısız',
    requested: 'İstenen model',
    returned: 'NVIDIA\'nın bildirdiği model',
    latency: 'Süre',
    tokens: 'Token',
    reply: 'Cevap',
    attempts: 'Deneme',
    code: 'Hata kodu',
    hints: {
      nvidia_not_configured: 'backend/.env dosyasına NVIDIA_API_KEY ekleyip backend\'i yeniden başlatın.',
      nvidia_auth_failed: 'Anahtar geçersiz veya yetkisiz. build.nvidia.com/settings/api-keys adresinden yenisini oluşturun.',
      nvidia_forbidden: 'Anahtar geçersiz olabilir (NVIDIA bazen 401 yerine 403 döner) ya da hesabın bu modele izni yok. build.nvidia.com/settings/api-keys adresinden anahtarı ve hesap doğrulamasını kontrol edin.',
      nvidia_rate_limited: 'İstek limiti doldu. Biraz bekleyip yeniden deneyin.',
      nvidia_timeout: 'Yanıt zaman aşımına uğradı; tekrar deneyin.',
      nvidia_connection: 'NVIDIA\'ya ulaşılamadı; internet bağlantısını kontrol edin.',
      nvidia_not_found: 'Model adı veya uç nokta yanlış olabilir (NVIDIA_MODEL / NVIDIA_BASE_URL).',
    } as Record<string, string>,
    usage: 'Kullanım',
    totalCalls: 'Toplam çağrı',
    success: 'Başarılı',
    failed: 'Başarısız',
    rateLimited: '429 (limit)',
    totalTokens: 'Toplam token',
    avgLatency: 'Ort. süre',
    last24h: 'Son 24 saat',
    lastMinute: 'Son dakika',
    rateNote: 'Ücretsiz katmanda dakikada yaklaşık 40 istek sınırı konuşuluyor (resmî değil, forum kaynaklı).',
    byModel: 'Model bazında',
    byPurpose: 'Amaç bazında',
    recent: 'Son çağrılar',
    colTime: 'Zaman',
    colPurpose: 'Amaç',
    colModel: 'Model',
    colStatus: 'Durum',
    colTokens: 'Token',
    colMs: 'Süre',
    colAttempts: 'Deneme',
    colError: 'Hata',
    none: 'Henüz NVIDIA çağrısı yok. "Bağlantıyı test et" ile ilk çağrıyı yapabilirsiniz.',
    done: 'Başarılı',
  },
  en: {
    loading: 'Loading…',
    loadError: 'Could not load usage data',
    connection: 'NVIDIA connection',
    keyOk: 'Key configured',
    keyMissing: 'Key not configured',
    model: 'Configured model',
    endpoint: 'Endpoint',
    test: 'Test connection',
    testing: 'Testing…',
    testHint: 'Sends one tiny request; the model name NVIDIA reports and the latency appear below.',
    okTitle: 'NVIDIA responded',
    failTitle: 'Connection failed',
    requested: 'Requested model',
    returned: 'Model reported by NVIDIA',
    latency: 'Latency',
    tokens: 'Tokens',
    reply: 'Reply',
    attempts: 'Attempts',
    code: 'Error code',
    hints: {
      nvidia_not_configured: 'Add NVIDIA_API_KEY to backend/.env and restart the backend.',
      nvidia_auth_failed: 'The key is invalid or unauthorized. Create a new one at build.nvidia.com/settings/api-keys.',
      nvidia_forbidden: 'The key may be invalid (NVIDIA sometimes returns 403 instead of 401) or your account lacks access to this model. Check the key and account verification at build.nvidia.com/settings/api-keys.',
      nvidia_rate_limited: 'Rate limit reached. Wait a bit and try again.',
      nvidia_timeout: 'The request timed out; try again.',
      nvidia_connection: 'Could not reach NVIDIA; check your internet connection.',
      nvidia_not_found: 'The model name or endpoint may be wrong (NVIDIA_MODEL / NVIDIA_BASE_URL).',
    } as Record<string, string>,
    usage: 'Usage',
    totalCalls: 'Total calls',
    success: 'Successful',
    failed: 'Failed',
    rateLimited: '429 (rate limit)',
    totalTokens: 'Total tokens',
    avgLatency: 'Avg. latency',
    last24h: 'Last 24 hours',
    lastMinute: 'Last minute',
    rateNote: 'The free tier is reported to allow about 40 requests per minute (not official, forum-sourced).',
    byModel: 'By model',
    byPurpose: 'By purpose',
    recent: 'Recent calls',
    colTime: 'Time',
    colPurpose: 'Purpose',
    colModel: 'Model',
    colStatus: 'Status',
    colTokens: 'Tokens',
    colMs: 'Latency',
    colAttempts: 'Attempts',
    colError: 'Error',
    none: 'No NVIDIA calls yet. Use "Test connection" to make the first one.',
    done: 'Success',
  },
} as const;

function fmtMs(ms: number | null | undefined) {
  if (ms === null || ms === undefined) return '—';
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} sn` : `${ms} ms`;
}

function Tile({ label, value, tone = 'default' }: { label: string; value: string | number; tone?: 'default' | 'bad' }) {
  return (
    <div className="rounded-lg bg-surface-50 px-3 py-2">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">{label}</p>
      <p className={`text-lg font-semibold ${tone === 'bad' ? 'text-red-600' : 'text-surface-900'}`}>{value}</p>
    </div>
  );
}

export default function NvidiaUsageView() {
  const { locale } = useLocale();
  const c = COPY[locale === 'en' ? 'en' : 'tr'];
  const [usage, setUsage] = useState<NvidiaUsage | null>(null);
  const [error, setError] = useState('');
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<NvidiaTestResult | null>(null);

  const load = useCallback(async () => {
    try {
      setError('');
      setUsage(await api.getNvidiaUsage());
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : c.loadError);
    }
  }, [c.loadError]);

  useEffect(() => {
    void load();
  }, [load]);

  const runTest = async () => {
    setTesting(true);
    setResult(null);
    try {
      setResult(await api.testNvidia());
    } catch (err) {
      setResult({
        ok: false,
        configured: usage?.config.configured ?? false,
        model_requested: usage?.config.model ?? '',
        error_code: 'request_failed',
        message: err instanceof Error ? err.message : c.loadError,
      });
    } finally {
      setTesting(false);
      void load();
    }
  };

  if (error && !usage) {
    return <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>;
  }
  if (!usage) {
    return <div className="flex items-center justify-center py-24 text-surface-800/50">{c.loading}</div>;
  }

  const { config, totals } = usage;

  return (
    <div className="mx-auto min-w-0 max-w-4xl space-y-6" data-testid="nvidia-usage">
      <section className="card space-y-4 p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="flex items-center gap-2 text-base font-semibold text-surface-900">
              <Plug size={18} className="text-brand-500" />
              {c.connection}
            </h3>
            <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-surface-800/70">
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  config.configured ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-700'
                }`}
              >
                {config.configured ? c.keyOk : c.keyMissing}
              </span>
              <span>
                {c.model}: <b className="text-surface-900">{config.model}</b>
              </span>
            </p>
            <p className="mt-1 truncate text-xs text-surface-800/50">
              {c.endpoint}: {config.base_url}
            </p>
          </div>
          <button
            type="button"
            onClick={runTest}
            disabled={testing}
            className="btn-primary shrink-0 gap-2 px-4 py-2 text-sm disabled:opacity-50"
            data-testid="nvidia-test-button"
          >
            {testing ? <Loader2 size={16} className="animate-spin" /> : <Plug size={16} />}
            {testing ? c.testing : c.test}
          </button>
        </div>
        <p className="text-xs text-surface-800/55">{c.testHint}</p>

        {result ? (
          result.ok ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4" data-testid="nvidia-test-ok">
              <p className="flex items-center gap-2 text-sm font-semibold text-emerald-800">
                <CheckCircle2 size={18} /> {c.okTitle}
              </p>
              <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-xs text-emerald-900/60">{c.requested}</dt>
                  <dd className="font-medium text-emerald-950">{result.model_requested}</dd>
                </div>
                <div>
                  <dt className="text-xs text-emerald-900/60">{c.returned}</dt>
                  <dd className="font-semibold text-emerald-950" data-testid="nvidia-model-returned">
                    {result.model_returned}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-emerald-900/60">{c.latency}</dt>
                  <dd className="font-medium text-emerald-950">{fmtMs(result.latency_ms)}</dd>
                </div>
                <div>
                  <dt className="text-xs text-emerald-900/60">{c.tokens}</dt>
                  <dd className="font-medium text-emerald-950">{result.tokens_total ?? '—'}</dd>
                </div>
                <div>
                  <dt className="text-xs text-emerald-900/60">{c.reply}</dt>
                  <dd className="font-medium text-emerald-950">{result.reply || '—'}</dd>
                </div>
                <div>
                  <dt className="text-xs text-emerald-900/60">{c.attempts}</dt>
                  <dd className="font-medium text-emerald-950">{result.attempts ?? 1}</dd>
                </div>
              </dl>
            </div>
          ) : (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4" data-testid="nvidia-test-fail">
              <p className="flex items-center gap-2 text-sm font-semibold text-red-800">
                <XCircle size={18} /> {c.failTitle}
              </p>
              <p className="mt-2 text-sm text-red-900">{result.message}</p>
              {result.error_code ? (
                <p className="mt-1 text-xs text-red-900/70">
                  {c.code}: {result.error_code}
                  {result.http_status ? ` · HTTP ${result.http_status}` : ''}
                </p>
              ) : null}
              {result.error_code && c.hints[result.error_code] ? (
                <p className="mt-2 text-sm text-red-900/90">{c.hints[result.error_code]}</p>
              ) : null}
            </div>
          )
        ) : null}
      </section>

      <section className="card space-y-4 p-4">
        <h3 className="text-base font-semibold text-surface-900">{c.usage}</h3>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Tile label={c.totalCalls} value={totals.calls} />
          <Tile label={c.success} value={totals.success} />
          <Tile label={c.failed} value={totals.failed} tone={totals.failed > 0 ? 'bad' : 'default'} />
          <Tile label={c.rateLimited} value={totals.rate_limited} tone={totals.rate_limited > 0 ? 'bad' : 'default'} />
          <Tile label={c.totalTokens} value={totals.tokens.toLocaleString('tr-TR')} />
          <Tile label={c.avgLatency} value={fmtMs(totals.avg_ms)} />
          <Tile label={c.last24h} value={totals.last_24h} />
          <Tile label={c.lastMinute} value={totals.last_minute} />
        </div>
        <p className="text-xs text-surface-800/50">{c.rateNote}</p>

        {usage.by_model.length > 0 ? (
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">{c.byModel}</p>
              <ul className="space-y-1 text-sm">
                {usage.by_model.map((m) => (
                  <li key={m.model} className="flex items-center justify-between gap-3 border-b border-surface-100 py-1">
                    <span className="truncate font-medium text-surface-900">{m.model}</span>
                    <span className="shrink-0 text-surface-800/70">
                      {m.calls} · {m.tokens.toLocaleString('tr-TR')} · {fmtMs(m.avg_ms)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-surface-800/45">{c.byPurpose}</p>
              <ul className="space-y-1 text-sm">
                {usage.by_purpose.map((p) => (
                  <li key={p.purpose} className="flex items-center justify-between gap-3 border-b border-surface-100 py-1">
                    <span className="truncate font-medium text-surface-900">{p.purpose}</span>
                    <span className="shrink-0 text-surface-800/70">
                      {p.calls} · {p.tokens.toLocaleString('tr-TR')}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}
      </section>

      <section className="card overflow-hidden">
        <div className="border-b border-surface-200 px-4 py-3">
          <h3 className="text-base font-semibold text-surface-900">{c.recent}</h3>
        </div>
        {usage.recent.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-surface-800/50">{c.none}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm" data-testid="nvidia-recent">
              <thead className="bg-surface-50 text-[11px] uppercase tracking-wide text-surface-800/50">
                <tr>
                  <th className="px-4 py-2">{c.colTime}</th>
                  <th className="px-4 py-2">{c.colPurpose}</th>
                  <th className="px-4 py-2">{c.colModel}</th>
                  <th className="px-4 py-2">{c.colStatus}</th>
                  <th className="px-4 py-2 text-right">{c.colTokens}</th>
                  <th className="px-4 py-2 text-right">{c.colMs}</th>
                  <th className="px-4 py-2 text-right">{c.colAttempts}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {usage.recent.map((run) => (
                  <tr key={run.id}>
                    <td className="whitespace-nowrap px-4 py-2 text-surface-800/70">
                      {run.created_at ? new Date(run.created_at).toLocaleString(locale === 'en' ? 'en-GB' : 'tr-TR') : '—'}
                    </td>
                    <td className="px-4 py-2 font-medium text-surface-900">{run.purpose}</td>
                    <td className="max-w-[220px] truncate px-4 py-2 text-surface-800/80" title={run.model ?? ''}>
                      {run.model ?? '—'}
                    </td>
                    <td className="px-4 py-2">
                      {run.status === 'done' ? (
                        <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800">{c.done}</span>
                      ) : (
                        <span
                          className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-semibold text-red-700"
                          title={run.error_code ?? ''}
                        >
                          {run.error_code ?? run.status}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2 text-right">{run.tokens ?? '—'}</td>
                    <td className="px-4 py-2 text-right">{fmtMs(run.duration_ms)}</td>
                    <td className="px-4 py-2 text-right">{run.attempts || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
