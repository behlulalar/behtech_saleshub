import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api';
import { useConfirmDialog } from '../../hooks/useConfirmDialog';
import { Check, ChevronDown, ChevronUp, Loader2, PauseCircle, Play, Send, X } from '../../ui-icons';
import type { Category, CustomMessageTemplate, OutreachConfig, OutreachItem, OutreachLogEvent, OutreachMode, OutreachOverview, OutreachStatus } from '../../types';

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

function statusText(m: OutreachItem): string {
  if (m.reply === 'demo') return 'Demo istedi';
  if (m.reply === 'real') return 'Cevap geldi';
  if (m.reply === 'auto') return 'Otomatik yanıt';
  return STATUS_LABEL[m.status];
}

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
  const [conn, setConn] = useState<string>('unknown');
  const [cats, setCats] = useState<Category[]>([]);
  const [tpls, setTpls] = useState<CustomMessageTemplate[]>([]);
  const [settingsOpen, setSettingsOpen] = useState<boolean | null>(null);
  const [logAll, setLogAll] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.getOutreach());
      setError('');
      void api.getOutreachConnection().then((r) => setConn(r.state)).catch(() => undefined);
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  useEffect(() => {
    void api.getCategories().then(setCats).catch(() => setCats([]));
    void api.getMessageTemplates().then(setTpls).catch(() => setTpls([]));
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

  const sentToday = (counts.sent ?? 0) + (counts.replied ?? 0);
  const repliedToday = counts.replied ?? 0;
  const totalToday = queue.filter((q) => q.status !== 'cancelled' && q.status !== 'skipped').length;
  const nextMsg = queue.filter((q) => q.status === 'approved' || q.status === 'sending').sort((x, y) => (x.scheduled_at ?? '').localeCompare(y.scheduled_at ?? ''))[0];
  const nowMin = new Date().getHours() * 60 + new Date().getMinutes();
  const toMin = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
  const beforeWindow = nowMin < toMin(config.window_start);
  const afterWindow = nowMin >= toMin(config.window_end);
  const needsSetup = !config.categories.length || !config.template_ids.length;
  const auto = !!config.auto_approve;

  let headline: string;
  if (config.paused) headline = 'Duraklatıldı. Hiçbir mesaj gitmiyor.';
  else if (conn !== 'open' && conn !== 'unknown') headline = 'WhatsApp bağlı değil. Hiçbir mesaj gitmiyor.';
  else if (data.mode === 'off') headline = 'Mesaj hattı kapalı. Hiçbir mesaj gitmiyor.';
  else if (data.mode === 'dry') headline = 'Deneme modu: mesajlar hazırlanır ama gitmez.';
  else if (needsSetup) headline = 'Liste ya da mesaj seçilmedi, mesaj gitmeyecek.';
  else if (totalToday > 0) headline = `Açık · Bugün ${totalToday} mesaj: ${sentToday} gitti${repliedToday ? `, ${repliedToday} cevap geldi` : ''}`;
  else headline = 'Açık · Bugün için henüz mesaj yok';

  let subline = '';
  if (data.mode === 'on' && !config.paused && !needsSetup) {
    if (nextMsg) subline = `Sıradaki: ${hhmm(nextMsg.scheduled_at)} · ${nextMsg.lead_name}`;
    else if (planned.length) subline = auto ? `Onay bekleyen ${planned.length} mesaj ${config.window_start}'da otomatik onaylanır.` : `${planned.length} mesaj onayınızı bekliyor.`;
    else if (totalToday > 0) subline = 'Bugünkü mesajların hepsi tamamlandı.';
    else if (afterWindow) subline = `Bugünün saati (${config.window_start}–${config.window_end}) bitti, parti yarın hazırlanır.`;
    else if (beforeWindow) subline = `Parti ${config.window_start}'da kendiliğinden hazırlanır.`;
    else subline = data.eligible_count === 0 ? 'Uygun müşteri yok.' : 'Parti birazdan hazırlanır.';
  }

  const labelOf = (id: string) => cats.find((c) => c.id === id)?.label ?? id;
  const tplName = (id: number) => tpls.find((t) => t.id === id)?.name ?? `#${id}`;
  const settingsSummary = [
    config.categories.length ? config.categories.map(labelOf).join(', ') : 'Liste seçilmedi',
    config.template_ids.length ? config.template_ids.map(tplName).join(', ') : 'Mesaj seçilmedi',
    `${config.window_start}–${config.window_end}`,
    `günde en çok ${data.today_cap}`,
    auto ? 'otomatik onay açık' : 'elle onay',
  ].join(' · ');
  const showSettings = settingsOpen ?? needsSetup;

  const dayLabel = (iso: string) => {
    const d = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
    const today = new Date();
    const y = new Date();
    y.setDate(today.getDate() - 1);
    if (d.toDateString() === today.toDateString()) return 'Bugün';
    if (d.toDateString() === y.toDateString()) return 'Dün';
    return d.toLocaleDateString('tr-TR', { day: 'numeric', month: 'long' });
  };
  const logShown: OutreachLogEvent[] = logAll ? data.log : data.log.slice(0, 8);
  const nb = data.next_batch;
  const nbToday = nb.day === 'today';

  return (
    <div className="min-w-0 space-y-12 pb-12">
      {dialog}

      {conn !== 'open' && conn !== 'unknown' ? <ConnectionCard confirm={confirm} /> : null}

      {/* Durum */}
      <section>
        <div className="flex flex-wrap items-start gap-4 border-b border-surface-900 pb-5">
          <div className="min-w-0 flex-1">
            <p className="text-lg font-medium text-surface-900">{headline}</p>
            {subline ? <p className="mt-2 text-sm text-surface-800/70">{subline}</p> : null}
          </div>
          <div role="group" aria-label="Mesaj hattı modu" className="flex overflow-hidden rounded border border-surface-300">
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
        <dl className="mt-6 flex flex-wrap gap-x-10 gap-y-5">
          <div>
            <dt className="text-[11px] uppercase tracking-wide text-surface-500">Bugünkü hak</dt>
            <dd className="font-mono text-xl text-surface-900">{data.today_cap}</dd>
          </div>
          {COUNT_ORDER.map((st) => (
            <div key={st}>
              <dt className="text-[11px] uppercase tracking-wide text-surface-500">{STATUS_LABEL[st]}</dt>
              <dd className="font-mono text-xl text-surface-900">{counts[st] ?? 0}</dd>
            </div>
          ))}
        </dl>
        {data.today_cap < config.daily_cap ? (
          <p className="mt-4 text-xs text-surface-800/60">Isınma haftası: hak her hafta +{config.warmup_step} artar, en çok {config.daily_cap}'a çıkar.</p>
        ) : null}
      </section>

      {error ? <p className="text-sm text-red-700" role="alert">{error}</p> : null}
      {notice ? <p className="text-sm text-surface-900">{notice}</p> : null}

      {/* Baştan beri */}
      {data.totals.sent > 0 ? (
        <section>
          <div className="border-b border-surface-900 pb-3">
            <h3 className="eyebrow">Baştan beri</h3>
          </div>
          <dl className="mt-6 flex flex-wrap gap-x-10 gap-y-5">
            {[
              { label: 'Gönderilen', value: data.totals.sent },
              { label: 'Gerçek cevap', value: data.totals.real, pct: true },
              { label: 'Demo isteyen', value: data.totals.demo, pct: true },
              { label: 'Otomatik yanıt', value: data.totals.auto },
            ].map((x) => (
              <div key={x.label}>
                <dt className="text-[11px] uppercase tracking-wide text-surface-500">{x.label}</dt>
                <dd className="font-mono text-xl text-surface-900">
                  {x.value}
                  {x.pct ? <span className="ml-1.5 text-xs text-surface-500">%{Math.round((x.value / data.totals.sent) * 100)}</span> : null}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}

      {/* Bugünün akışı */}
      <section>
        <div className="flex flex-wrap items-center gap-3 border-b border-surface-900 pb-3">
          <h3 className="eyebrow">Bugünün akışı</h3>
          <span className="font-mono text-xs text-surface-500">{queue.length}</span>
          {auto ? (
            <span className="ml-auto text-xs text-surface-800/60">Otomatik: hazırlanır ve onaylanır</span>
          ) : (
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
          )}
        </div>
        {queue.length === 0 ? (
          <p className="py-8 text-sm text-surface-800/60">Bugün için mesaj yok.</p>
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

      {/* Yarın */}
      <section>
        <div className="border-b border-surface-900 pb-3">
          <h3 className="eyebrow">{nbToday ? `Bugün ${config.window_start}'da hazırlanacak` : 'Yarın'}</h3>
        </div>
        <p className="pt-5 text-sm text-surface-900">
          {nb.count > 0 ? (
            <>
              <strong className="font-mono">{nb.count}</strong> mesaj gider. İlk sıradakiler: {nb.next.join(', ')}
              {nb.eligible > nb.next.length ? ' …' : ''}
            </>
          ) : (
            (nbToday ? 'Bugün için uygun müşteri yok.' : 'Yarın için uygun müşteri yok.')
          )}
        </p>
        <p className="mt-2 text-xs text-surface-800/60">
          Uygun müşteri: {nb.eligible} · {nbToday ? 'bugünkü' : 'yarınki'} hak: {nb.cap}
        </p>
      </section>

      {/* Sistem günlüğü */}
      <section>
        <div className="border-b border-surface-900 pb-3">
          <h3 className="eyebrow">Sistem günlüğü</h3>
        </div>
        {data.log.length === 0 ? (
          <p className="py-8 text-sm text-surface-800/60">Henüz kayıt yok.</p>
        ) : (
          <>
            <ul className="pt-2">
              {logShown.map((e, i) => (
                <li key={`${e.at}-${i}`} className="flex gap-4 border-b border-surface-200 py-3 text-sm">
                  <span className="w-24 shrink-0 text-xs text-surface-500">
                    {dayLabel(e.at)} <span className="font-mono">{hhmm(e.at)}</span>
                  </span>
                  <span className={e.kind === 'failed' ? 'text-red-700' : e.kind === 'reply' ? 'text-emerald-700' : 'text-surface-900'}>{e.text}</span>
                </li>
              ))}
            </ul>
            {data.log.length > 8 ? (
              <button type="button" onClick={() => setLogAll(!logAll)} className="mt-4 text-xs text-surface-800/60 hover:text-surface-900">
                {logAll ? 'Daha az göster' : `Tümünü göster (${data.log.length})`}
              </button>
            ) : null}
          </>
        )}
      </section>

      {/* Ayarlar */}
      <section>
        <div className="flex flex-wrap items-center gap-3 border-b border-surface-900 pb-3">
          <h3 className="eyebrow">Ayarlar</h3>
          <button type="button" onClick={() => setSettingsOpen(!showSettings)} aria-expanded={showSettings} className="ml-auto text-xs text-surface-800/60 hover:text-surface-900">
            {showSettings ? 'Kapat' : 'Düzenle'}
          </button>
        </div>
        {!showSettings ? (
          <p className="pt-5 text-sm text-surface-900">{settingsSummary}</p>
        ) : (
          <>
            <SettingsForm
              config={config}
              defaults={data.defaults}
              eligible={data.eligible_count}
              busy={busy}
              cats={cats}
              tpls={tpls}
              onSave={(cfg) => run(() => api.patchOutreach({ config: cfg }))}
            />
            {conn === 'open' ? (
              <div className="mt-10">
                <ConnectionCard confirm={confirm} />
              </div>
            ) : null}
          </>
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
    <li className="border-b border-surface-200 py-4">
      <div className="flex items-center gap-4">
        <span className="w-12 shrink-0 font-mono text-xs text-surface-500">{hhmm(m.sent_at ?? m.scheduled_at)}</span>
        <button type="button" onClick={onToggle} className="min-w-0 flex-1 text-left">
          <span className="block truncate text-sm font-medium text-surface-900">{m.lead_name}</span>
          <span className="block truncate text-xs text-surface-500">
            {m.variant ?? 'Şablon'} · {m.phone}
          </span>
        </button>
        <span className={`shrink-0 text-xs ${m.status === 'failed' ? 'text-red-700' : m.reply === 'demo' || m.reply === 'real' ? 'text-emerald-700' : 'text-surface-800/70'}`}>
          {statusText(m)}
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
  cats,
  tpls,
  onSave,
}: {
  config: OutreachConfig;
  defaults: OutreachConfig;
  eligible: number;
  busy: boolean;
  cats: Category[];
  tpls: CustomMessageTemplate[];
  onSave: (cfg: Partial<OutreachConfig>) => Promise<void>;
}) {
  const [draft, setDraft] = useState<OutreachConfig>(config);
  const [advanced, setAdvanced] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => setDraft(config), [config]);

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

  const field = 'mt-1.5 w-24 rounded border border-surface-300 bg-transparent px-2 py-1 text-sm font-mono';
  const missing = !draft.categories.length ? 'Liste seç.' : !draft.template_ids.length ? 'Mesaj seç.' : '';

  return (
    <section>
      <div className="space-y-9 py-6">
        <fieldset>
          <legend className="mb-3 text-sm font-medium text-surface-900">Liste</legend>
          <div className="flex flex-wrap gap-x-8 gap-y-3">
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
          <legend className="mb-3 text-sm font-medium text-surface-900">Mesaj</legend>
          {tpls.length === 0 ? (
            <p className="text-xs text-surface-500">Kayıtlı şablon yok.</p>
          ) : (
            <div className="space-y-3">
              {tpls.map((t) => (
                <label key={t.id} className="flex items-start gap-2 text-sm">
                  <input className="mt-1" type="checkbox" checked={draft.template_ids.includes(t.id)} onChange={() => change({ ...draft, template_ids: toggle(draft.template_ids, t.id) })} />
                  <span className="font-medium" title={t.body}>{t.name}</span>
                </label>
              ))}
            </div>
          )}
        </fieldset>

        <fieldset>
          <legend className="mb-3 text-sm font-medium text-surface-900">Saat</legend>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
            <label className="text-xs text-surface-800/70">Başlangıç<br /><input type="time" className={field} value={draft.window_start} onChange={(e) => change({ ...draft, window_start: e.target.value })} /></label>
            <label className="text-xs text-surface-800/70">Bitiş<br /><input type="time" className={field} value={draft.window_end} onChange={(e) => change({ ...draft, window_end: e.target.value })} /></label>
            <label className="text-xs text-surface-800/70">Günde en çok<br /><input type="number" min={1} max={40} className={field} value={draft.daily_cap} onChange={(e) => num('daily_cap', e.target.value)} /></label>
          </div>
          <label className="mt-7 flex items-start gap-2 text-sm text-surface-900">
            <input type="checkbox" className="mt-1" checked={!!draft.auto_approve} onChange={(e) => change({ ...draft, auto_approve: e.target.checked })} />
            <span>Otomatik onayla</span>
          </label>
          <button type="button" onClick={() => setAdvanced(!advanced)} aria-expanded={advanced} className="mt-5 block text-xs text-surface-800/60 hover:text-surface-900">
            {advanced ? 'Gelişmişi gizle' : 'Gelişmiş'}
          </button>
          {advanced ? (
            <div className="mt-4 flex flex-wrap items-end gap-x-6 gap-y-4">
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

        <div className="space-y-4 border-t border-surface-200 pt-7">
          <p className="text-sm text-surface-900">
            {missing ? (
              missing
            ) : (
              <>
                <strong className="font-mono">{eligible}</strong> uygun müşteri · günde en çok <span className="font-mono">{config.daily_cap}</span> · <span className="font-mono">{config.window_start}–{config.window_end}</span>
              </>
            )}
          </p>
          <div className="flex items-center gap-3">
            <button type="button" disabled={busy || !dirty} onClick={() => void save()} className="btn-primary text-xs disabled:opacity-50">Kaydet</button>
            {saved && !dirty ? <span className="inline-flex items-center gap-1 text-xs text-emerald-700"><Check size={13} /> Kaydedildi</span> : null}
            {dirty ? <span className="text-xs text-amber-700">Kaydedilmedi</span> : null}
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
      <div className="flex flex-wrap items-center gap-3 border-b border-surface-900 pb-3">
        <h3 className="eyebrow">WhatsApp</h3>
        <span className={`ml-auto text-xs ${state === 'open' ? 'text-emerald-700' : 'text-surface-800/70'}`}>
          <span className={`mr-1.5 inline-block h-2 w-2 rounded-full ${state === 'open' ? 'bg-emerald-600' : 'bg-surface-400'}`} aria-hidden />
          {configured ? label : 'Sunucuda tanımlı değil'}
        </span>
      </div>
      {error ? <p className="mt-2 text-xs text-red-700" role="alert">{error}</p> : null}
      {configured && state !== 'open' ? (
        <div className="mt-5">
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
        <div className="mt-4">
          <button type="button" disabled={busy} onClick={() => void logout()} className="text-xs text-surface-800/60 hover:text-surface-900">Bağlantıyı kes</button>
        </div>
      ) : null}
    </section>
  );
}
