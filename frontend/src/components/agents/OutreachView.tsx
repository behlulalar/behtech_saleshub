import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api';
import { useConfirmDialog } from '../../hooks/useConfirmDialog';
import { Check, ChevronDown, ChevronUp, Loader2, PauseCircle, Play, Send, X } from '../../ui-icons';
import type { Category, CustomMessageTemplate, OutreachConfig, OutreachItem, OutreachMode, OutreachOverview, OutreachStatus } from '../../types';

/** WhatsApp'a otomatik ilk tanıtım mesajı: durum, günün partisi, kuyruk ve ayarlar. Sınırlar sunucuda da denetlenir. */

const MODES: { id: OutreachMode; label: string; hint: string }[] = [
  { id: 'off', label: 'Kapalı', hint: 'Kapalı: hiçbir mesaj hazırlanmaz ya da gönderilmez.' },
  { id: 'dry', label: 'Deneme', hint: 'Deneme: mesajlar hazırlanır, listede görürsünüz ama hiçbiri gönderilmez.' },
  { id: 'on', label: 'Açık', hint: 'Açık: onayladığınız mesajlar, ayarladığınız saatlerde WhatsApp\'tan gönderilir.' },
];

const STATUS_LABEL: Record<OutreachStatus, string> = {
  planned: 'Onay bekliyor',
  approved: 'Sırada',
  sending: 'Gönderiliyor',
  sent: 'Gönderildi',
  replied: 'Cevap geldi',
  failed: 'Hata',
  cancelled: 'İptal',
  skipped: 'Atlandı',
};

const COUNT_ORDER: OutreachStatus[] = ['planned', 'approved', 'sent', 'replied', 'failed', 'skipped'];

function hhmm(iso: string | null): string {
  if (!iso) return '';
  const d = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
}

function errText(e: unknown): string {
  return e instanceof Error ? e.message : 'İşlem yapılamadı';
}

export default function OutreachView() {
  const { confirm, dialog } = useConfirmDialog();
  const [data, setData] = useState<OutreachOverview | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [openRow, setOpenRow] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await api.getOutreach());
      setError('');
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  useEffect(() => {
    void load();
    const t = window.setInterval(() => void load(), 60_000);
    return () => window.clearInterval(t);
  }, [load]);

  const run = async (fn: () => Promise<unknown>, done?: (r: never) => string) => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const r = await fn();
      if (done) setNotice(done(r as never));
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  if (!data) {
    return <div className="py-16 text-center text-sm text-surface-800/60">{error || 'Yükleniyor…'}</div>;
  }

  const { config, counts, queue } = data;
  const planned = queue.filter((q) => q.status === 'planned');

  const setMode = async (mode: OutreachMode) => {
    if (mode === data.mode) return;
    if (mode === 'on') {
      const ok = await confirm({
        title: 'Otomatik göndermeyi aç',
        message:
          'Onayladığınız mesajlar, belirlediğiniz saat aralığında WhatsApp numaranızdan gönderilecek. Soğuk mesajlar numaranızın engellenmesine yol açabilir. Açılsın mı?',
        confirmLabel: 'Aç',
        variant: 'danger',
      });
      if (!ok) return;
    }
    void run(() => api.patchOutreach({ mode }));
  };

  const approveAll = async () => {
    const ok = await confirm({
      title: 'Partiyi onayla',
      message: `${planned.length} mesaj onaylanacak ve ${config.window_start}–${config.window_end} arasına yayılarak gönderilecek${
        data.mode === 'on' ? '' : ' (mod açık değil, şimdilik gönderilmez)'
      }. Onaylansın mı?`,
      confirmLabel: 'Onayla',
    });
    if (!ok) return;
    void run(
      () => api.approveOutreach(),
      (r: { approved: number; skipped: number }) =>
        `${r.approved} mesaj onaylandı${r.skipped ? `, ${r.skipped} tanesi pencereye sığmadı` : ''}.`,
    );
  };

  return (
    <div className="min-w-0 space-y-8 pb-10">
      {dialog}

      <p className="text-sm text-surface-800/75">
        Mesaj hattı, yeni müşterilere <strong>ilk mesajı</strong> sizin yerinize WhatsApp'tan gönderir. Üç adım: numarayı bağla, kime ve ne
        gideceğini seç, sonra her gün gönderimi başlat. Sonraki mesajlaşmayı siz telefondan sürdürürsünüz.
      </p>

      <ConnectionCard confirm={confirm} />

      <SettingsForm
        config={config}
        defaults={data.defaults}
        eligible={data.eligible_count}
        busy={busy}
        onSave={(cfg) => run(() => api.patchOutreach({ config: cfg }))}
      />

      {/* Durum */}
      <section>
        <div className="flex flex-wrap items-center gap-3 border-b border-surface-900 pb-2">
          <h3 className="eyebrow">3 · Gönderimi başlat</h3>
          <div role="group" aria-label="Mesaj hattı modu" className="ml-auto flex overflow-hidden rounded border border-surface-300">
            {MODES.map((m) => (
              <button
                key={m.id}
                type="button"
                disabled={busy}
                onClick={() => void setMode(m.id)}
                aria-pressed={data.mode === m.id}
                title={m.hint}
                className={`px-3 py-1 text-xs transition ${
                  data.mode === m.id ? 'bg-surface-900 text-white' : 'text-surface-800/70 hover:bg-surface-900/5'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() => void run(() => api.patchOutreach({ config: { paused: !config.paused } }))}
            className={`inline-flex items-center gap-1.5 rounded border px-3 py-1 text-xs transition ${
              config.paused ? 'border-amber-600 bg-amber-50 text-amber-900' : 'border-surface-300 text-surface-800/70 hover:bg-surface-900/5'
            }`}
          >
            {config.paused ? <Play size={13} /> : <PauseCircle size={13} />}
            {config.paused ? 'Duraklatıldı, sürdür' : 'Acil durdur'}
          </button>
        </div>
        <p className="mt-2 text-xs text-surface-800/60">{MODES.find((m) => m.id === data.mode)?.hint}</p>
        <dl className="mt-4 flex flex-wrap gap-x-8 gap-y-3">
          <div>
            <dt className="text-[11px] uppercase tracking-wide text-surface-500">Bugünkü sınır</dt>
            <dd className="font-mono text-xl text-surface-900">{data.today_cap}</dd>
          </div>
          {COUNT_ORDER.map((s) => (
            <div key={s}>
              <dt className="text-[11px] uppercase tracking-wide text-surface-500">{STATUS_LABEL[s]}</dt>
              <dd className="font-mono text-xl text-surface-900">{counts[s] ?? 0}</dd>
            </div>
          ))}
        </dl>
        {!config.warmup_start ? (
          <p className="mt-3 text-xs text-surface-800/60">
            Isınma, ilk onayladığınız günde başlar: ilk hafta günde {config.warmup_start_cap}, sonra her hafta +{config.warmup_step} (en çok {config.daily_cap}).
          </p>
        ) : null}
      </section>

      {error ? <p className="text-sm text-red-700" role="alert">{error}</p> : null}
      {notice ? <p className="text-sm text-surface-900">{notice}</p> : null}

      {/* Günün partisi */}
      <section>
        <div className="flex flex-wrap items-center gap-2 border-b border-surface-900 pb-2">
          <h3 className="eyebrow">Bugünün mesajları</h3>
          <span className="font-mono text-xs text-surface-500">{queue.length}</span>
          <div className="ml-auto flex gap-2">
            <button
              type="button"
              disabled={busy || data.mode === 'off'}
              title={data.mode === 'off' ? 'Önce modu Deneme ya da Açık yapın' : undefined}
              onClick={() =>
                void run(
                  () => api.prepareOutreach(),
                  (r: { created?: number; reason?: string; skipped_unresolved?: number }) =>
                    r.reason ? r.reason : `${r.created ?? 0} mesaj hazırlandı${r.skipped_unresolved ? `, ${r.skipped_unresolved} tanesi eksik değişken yüzünden atlandı` : ''}.`,
                )
              }
              className="btn-secondary inline-flex items-center gap-1.5 text-xs disabled:opacity-50"
            >
              {busy ? <Loader2 size={13} className="animate-spin" /> : <Send size={13} />}
              Bugünün mesajlarını hazırla
            </button>
            <button
              type="button"
              disabled={busy || planned.length === 0}
              onClick={() => void approveAll()}
              className="btn-primary inline-flex items-center gap-1.5 text-xs disabled:opacity-50"
            >
              <Check size={13} />
              Hepsini onayla ({planned.length})
            </button>
          </div>
        </div>

        {queue.length === 0 ? (
          <p className="py-6 text-sm text-surface-800/60">
            {data.mode === 'off'
              ? 'Mesaj hattı kapalı, bu yüzden hiçbir şey hazırlanmaz. Yukarıda ayarları kaydedin, sonra modu Deneme (göndermeden dene) ya da Açık yapın.'
              : `Bugün için hazırlanmış mesaj yok. Mod Açıkken parti her gün ${config.window_start}'da kendiliğinden hazırlanır${config.auto_approve ? ' ve onaylanır' : '; çıkan listeyi görüp "Hepsini onayla" demeniz yeterli'}. Hemen denemek için "Bugünün mesajlarını hazırla"ya basabilirsiniz.`}
          </p>
        ) : (
          <ul>
            {queue.map((m) => (
              <QueueRow
                key={m.id}
                m={m}
                open={openRow === m.id}
                onToggle={() => setOpenRow(openRow === m.id ? null : m.id)}
                onCancel={() => void run(() => api.cancelOutreach([m.id]))}
                busy={busy}
              />
            ))}
          </ul>
        )}
      </section>

    </div>
  );
}

function QueueRow({
  m,
  open,
  onToggle,
  onCancel,
  busy,
}: {
  m: OutreachItem;
  open: boolean;
  onToggle: () => void;
  onCancel: () => void;
  busy: boolean;
}) {
  const cancellable = m.status === 'planned' || m.status === 'approved';
  return (
    <li className="border-b border-surface-200 py-2.5">
      <div className="flex items-center gap-3">
        <span className="w-12 shrink-0 font-mono text-xs text-surface-500">{hhmm(m.sent_at ?? m.scheduled_at)}</span>
        <button type="button" onClick={onToggle} className="min-w-0 flex-1 text-left">
          <span className="block truncate text-sm font-medium text-surface-900">{m.lead_name}</span>
          <span className="block truncate text-xs text-surface-500">
            {m.variant ?? 'Şablon'} · {m.phone}
          </span>
        </button>
        <span className={`shrink-0 text-xs ${m.status === 'failed' ? 'text-red-700' : m.status === 'replied' ? 'text-emerald-700' : 'text-surface-800/70'}`}>
          {STATUS_LABEL[m.status]}
        </span>
        {cancellable ? (
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            title="İptal et"
            aria-label="İptal et"
            className="rounded p-1.5 text-surface-500 hover:bg-surface-900/5 hover:text-surface-900"
          >
            <X size={14} />
          </button>
        ) : (
          <button type="button" onClick={onToggle} aria-label="Mesajı göster" className="rounded p-1.5 text-surface-400">
            {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
        )}
      </div>
      {open ? (
        <div className="mt-2 pl-[3.75rem]">
          <p className="whitespace-pre-wrap text-sm text-surface-800">{m.body}</p>
          {m.error ? <p className="mt-1 text-xs text-red-700">{m.error}</p> : null}
        </div>
      ) : null}
    </li>
  );
}

function SettingsForm({
  config,
  defaults,
  eligible,
  busy,
  onSave,
}: {
  config: OutreachConfig;
  defaults: OutreachConfig;
  eligible: number;
  busy: boolean;
  onSave: (cfg: Partial<OutreachConfig>) => Promise<void>;
}) {
  const [draft, setDraft] = useState<OutreachConfig>(config);
  const [cats, setCats] = useState<Category[]>([]);
  const [tpls, setTpls] = useState<CustomMessageTemplate[]>([]);
  const [advanced, setAdvanced] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => setDraft(config), [config]);
  useEffect(() => {
    void api.getCategories().then(setCats).catch(() => setCats([]));
    void api.getMessageTemplates().then(setTpls).catch(() => setTpls([]));
  }, []);

  const num = (key: keyof OutreachConfig, v: string) => {
    setSaved(false);
    setDraft({ ...draft, [key]: v === '' ? 0 : Number(v) });
  };
  const change = (next: OutreachConfig) => {
    setSaved(false);
    setDraft(next);
  };
  const toggle = <T,>(list: T[], v: T) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const dirty = JSON.stringify(draft) !== JSON.stringify(config);
  const save = async () => {
    await onSave(draft);
    setSaved(true);
  };

  const field = 'w-24 rounded border border-surface-300 bg-transparent px-2 py-1 text-sm font-mono';
  const missing = !draft.categories.length ? 'Henüz hiçbir liste seçilmedi.' : !draft.template_ids.length ? 'Henüz mesaj seçilmedi.' : '';

  return (
    <section>
      <div className="border-b border-surface-900 pb-2">
        <h3 className="eyebrow">2 · Kime, hangi mesaj, ne zaman</h3>
      </div>
      <div className="space-y-6 py-4">
        <fieldset>
          <legend className="text-sm font-medium text-surface-900">Hangi listedeki müşterilere?</legend>
          <p className="mb-2 text-xs text-surface-800/60">Yalnızca durumu "Yeni" olan, cep numarası kayıtlı ve daha önce mesaj gitmemiş müşteriler. Seçmediğiniz listeye hiçbir şey gitmez.</p>
          <div className="flex flex-wrap gap-x-5 gap-y-1.5">
            {cats.map((c) => (
              <label key={c.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={draft.categories.includes(c.id)} onChange={() => change({ ...draft, categories: toggle(draft.categories, c.id) })} />
                {c.label}
                {c.paused ? <span className="text-xs text-amber-700">(beklemede)</span> : null}
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend className="text-sm font-medium text-surface-900">Hangi mesaj?</legend>
          <p className="mb-2 text-xs text-surface-800/60">Birden fazla seçerseniz sırayla dönerler, böylece hangisinin daha çok cevap aldığı ölçülür. Mesajları müşteri kartındaki mesaj bölümünden şablon olarak kaydedersiniz.</p>
          {tpls.length === 0 ? (
            <p className="text-xs text-surface-500">Kayıtlı şablon yok.</p>
          ) : (
            <div className="space-y-1.5">
              {tpls.map((t) => (
                <label key={t.id} className="flex items-start gap-2 text-sm">
                  <input className="mt-1" type="checkbox" checked={draft.template_ids.includes(t.id)} onChange={() => change({ ...draft, template_ids: toggle(draft.template_ids, t.id) })} />
                  <span>
                    <span className="font-medium">{t.name}</span>
                    <span className="block text-xs text-surface-500">{t.body.length > 110 ? `${t.body.slice(0, 110)}…` : t.body}</span>
                  </span>
                </label>
              ))}
            </div>
          )}
        </fieldset>

        <fieldset>
          <legend className="text-sm font-medium text-surface-900">Hangi saatlerde, günde kaç mesaj?</legend>
          <p className="mb-2 text-xs text-surface-800/60">Mesajlar bu saat aralığına rastgele aralıklarla yayılır; hepsi aynı anda gitmez. Yeni numara ban yememek için ilk hafta düşük başlar.</p>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
            <label className="text-xs text-surface-800/70">Başlangıç<br /><input type="time" className={field} value={draft.window_start} onChange={(e) => change({ ...draft, window_start: e.target.value })} /></label>
            <label className="text-xs text-surface-800/70">Bitiş<br /><input type="time" className={field} value={draft.window_end} onChange={(e) => change({ ...draft, window_end: e.target.value })} /></label>
            <label className="text-xs text-surface-800/70">Günde en çok<br /><input type="number" min={1} max={40} className={field} value={draft.daily_cap} onChange={(e) => num('daily_cap', e.target.value)} /></label>
          </div>
          <label className="mt-4 flex items-start gap-2 text-sm text-surface-900">
            <input type="checkbox" className="mt-1" checked={!!draft.auto_approve} onChange={(e) => change({ ...draft, auto_approve: e.target.checked })} />
            <span>
              Otomatik onayla
              <span className="block text-xs text-surface-800/60">
                Kapalıyken: parti her gün pencere başında kendiliğinden hazırlanır, ama siz "Hepsini onayla" deyince gider. Açıkken: onay beklemeden gider (mod Açık olmalı).
              </span>
            </span>
          </label>
          <button type="button" onClick={() => setAdvanced(!advanced)} aria-expanded={advanced} className="mt-3 text-xs text-surface-800/60 hover:text-surface-900">
            {advanced ? 'Gelişmişi gizle' : 'Gelişmiş ayarlar (bekleme süresi, ısınma)'}
          </button>
          {advanced ? (
            <div className="mt-3 flex flex-wrap items-end gap-x-6 gap-y-3">
              <label className="text-xs text-surface-800/70">İki mesaj arası en az (dk)<br /><input type="number" min={2} className={field} value={draft.min_delay_min} onChange={(e) => num('min_delay_min', e.target.value)} /></label>
              <label className="text-xs text-surface-800/70">İki mesaj arası en çok (dk)<br /><input type="number" min={2} className={field} value={draft.max_delay_min} onChange={(e) => num('max_delay_min', e.target.value)} /></label>
              <label className="text-xs text-surface-800/70">İlk hafta günde<br /><input type="number" min={1} max={40} className={field} value={draft.warmup_start_cap} onChange={(e) => num('warmup_start_cap', e.target.value)} /></label>
              <label className="text-xs text-surface-800/70">Her hafta artış<br /><input type="number" min={0} max={20} className={field} value={draft.warmup_step} onChange={(e) => num('warmup_step', e.target.value)} /></label>
              <button type="button" disabled={busy} onClick={() => change({ ...draft, window_start: defaults.window_start, window_end: defaults.window_end, daily_cap: defaults.daily_cap, warmup_start_cap: defaults.warmup_start_cap, warmup_step: defaults.warmup_step, min_delay_min: defaults.min_delay_min, max_delay_min: defaults.max_delay_min })} className="text-xs text-surface-800/60 hover:text-surface-900">
                Varsayılana dön
              </button>
            </div>
          ) : null}
        </fieldset>

        <div className="space-y-2 border-t border-surface-200 pt-4">
          <p className="text-sm text-surface-900">
            {missing ? (
              missing
            ) : (
              <>
                Kayıtlı ayarla şu an gönderime uygun <strong className="font-mono">{eligible}</strong> müşteri var; günde en çok{' '}
                <strong className="font-mono">{config.daily_cap}</strong> mesaj, <strong className="font-mono">{config.window_start}–{config.window_end}</strong> arasında.
              </>
            )}
          </p>
          <div className="flex items-center gap-3">
            <button type="button" disabled={busy || !dirty} onClick={() => void save()} className="btn-primary text-xs disabled:opacity-50">Kaydet</button>
            {saved && !dirty ? <span className="inline-flex items-center gap-1 text-xs text-emerald-700"><Check size={13} /> Kaydedildi. Mesajlar henüz gitmez: aşağıda 3. adımı yapın.</span> : null}
            {dirty ? <span className="text-xs text-amber-700">Kaydedilmemiş değişiklik var</span> : null}
          </div>
        </div>
      </div>
    </section>
  );
}

type ConnState = 'open' | 'close' | 'connecting' | 'unknown';

/** WhatsApp numarasının bağlantısı: durum, QR ile bağlama, bağlantıyı kesme. QR kısa sürede eskir; kart kendini yeniler. */
function ConnectionCard({ confirm }: { confirm: (o: { title?: string; message: string; confirmLabel?: string; variant?: 'danger' | 'default' }) => Promise<boolean> }) {
  const [state, setState] = useState<ConnState>('unknown');
  const [configured, setConfigured] = useState(true);
  const [qr, setQr] = useState<string | null>(null);
  const [pairing, setPairing] = useState<string | null>(null);
  const [showQr, setShowQr] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try {
      const r = await api.getOutreachConnection();
      setConfigured(r.configured);
      setState(r.state);
      if (r.state === 'open') setShowQr(false);
      setError(r.error ?? '');
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  const fetchQr = useCallback(async () => {
    try {
      const r = await api.getOutreachQr();
      setState(r.state as ConnState);
      setQr(r.qr);
      setPairing(r.pairing_code);
      setError('');
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  useEffect(() => {
    void refresh();
    const t = window.setInterval(() => void refresh(), showQr ? 3000 : 30_000);
    return () => window.clearInterval(t);
  }, [refresh, showQr]);

  useEffect(() => {
    if (!showQr) return;
    void fetchQr();
    const t = window.setInterval(() => void fetchQr(), 25_000);
    return () => window.clearInterval(t);
  }, [showQr, fetchQr]);

  const logout = async () => {
    const ok = await confirm({
      title: 'Bağlantıyı kes',
      message: 'WhatsApp numaranın SalesHub oturumu kapatılacak. Mesaj hattı durur. Emin misin?',
      confirmLabel: 'Bağlantıyı kes',
      variant: 'danger',
    });
    if (!ok) return;
    setBusy(true);
    try {
      await api.logoutOutreach();
      await refresh();
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const label = state === 'open' ? 'Bağlı' : state === 'connecting' ? 'Bağlanıyor' : state === 'close' ? 'Bağlı değil' : 'Bilinmiyor';

  return (
    <section>
      <div className="flex flex-wrap items-center gap-3 border-b border-surface-900 pb-2">
        <h3 className="eyebrow">1 · WhatsApp numarası</h3>
        <span className={`ml-auto text-xs ${state === 'open' ? 'text-emerald-700' : 'text-surface-800/70'}`}>
          <span className={`mr-1.5 inline-block h-2 w-2 rounded-full ${state === 'open' ? 'bg-emerald-600' : 'bg-surface-400'}`} aria-hidden />
          {configured ? label : 'Sunucuda tanımlı değil'}
        </span>
      </div>
      {error ? <p className="mt-2 text-xs text-red-700" role="alert">{error}</p> : null}
      {configured && state !== 'open' ? (
        <div className="mt-3">
          {!showQr ? (
            <>
              <p className="mb-3 text-sm text-surface-800/70">Göndereceğin numarayı bağla: telefonunda WhatsApp, Bağlı cihazlar, Cihaz bağla.</p>
              <button type="button" onClick={() => setShowQr(true)} className="btn-primary text-xs">QR kodu göster</button>
            </>
          ) : (
            <div className="flex flex-wrap items-start gap-5">
              <div className="flex h-52 w-52 items-center justify-center rounded border border-surface-200 bg-white p-2">
                {qr ? <img src={qr} alt="WhatsApp eşleştirme QR kodu" className="h-full w-full" /> : <Loader2 size={20} className="animate-spin text-surface-400" />}
              </div>
              <div className="min-w-0 flex-1 text-sm text-surface-800/75">
                <p>Telefonunda WhatsApp, Bağlı cihazlar, Cihaz bağla, ardından bu kodu tara.</p>
                <p className="mt-1 text-xs text-surface-500">Kod kısa sürede yenilenir; bağlanınca bu kart kendiliğinden kapanır.</p>
                {pairing ? <p className="mt-3 text-xs">QR olmazsa "telefon numarasıyla bağla" seçeneğinde bu kodu gir: <span className="font-mono text-sm text-surface-900">{pairing}</span></p> : null}
                <button type="button" onClick={() => setShowQr(false)} className="mt-3 text-xs text-surface-800/60 hover:text-surface-900">Vazgeç</button>
              </div>
            </div>
          )}
        </div>
      ) : null}
      {configured && state === 'open' ? (
        <div className="mt-3">
          <button type="button" disabled={busy} onClick={() => void logout()} className="text-xs text-surface-800/60 hover:text-surface-900">Bağlantıyı kes</button>
        </div>
      ) : null}
    </section>
  );
}
