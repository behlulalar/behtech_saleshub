import { useEffect, useMemo, useState } from 'react';
import { api } from '../../api';
import { AlertTriangle, Check, Loader2, PauseCircle, Play, Plus, Radar, Save, Trash2 } from '../../ui-icons';
import type { AgentInfo, AgentRunItem, Category } from '../../types';

export interface HunterSegment {
  sector: string;
  city: string;
  district: string;
  category: string;
  priority: 'yuksek' | 'orta' | 'dusuk';
  active: boolean;
}

interface Props {
  agent: AgentInfo;
  onChanged: (updated: AgentInfo) => void;
}

const PRIORITY_LABEL: Record<HunterSegment['priority'], string> = {
  yuksek: 'Yüksek · her gün',
  orta: 'Orta · 2 günde bir',
  dusuk: 'Düşük · 4 günde bir',
};

function readSegments(config: Record<string, unknown>): HunterSegment[] {
  const raw = Array.isArray(config.segments) ? (config.segments as Partial<HunterSegment>[]) : [];
  return raw.map((s) => ({
    sector: String(s.sector ?? ''),
    city: String(s.city ?? ''),
    district: String(s.district ?? ''),
    category: String(s.category ?? ''),
    priority: (s.priority as HunterSegment['priority']) ?? 'orta',
    active: s.active !== false,
  }));
}

function segmentKey(s: HunterSegment): string {
  return JSON.stringify([s.sector.trim(), s.city.trim(), s.district.trim(), s.category, s.priority, s.active]);
}

/** Elle başlatılan taramanın sonucunu sade bir cümleye çevirir. */
function scanResultText(run: AgentRunItem): { ok: boolean; text: string } {
  const lastLog = run.log?.length ? run.log[run.log.length - 1].msg : '';
  if (run.status === 'skipped_locked') return { ok: false, text: 'Şu an başka bir ajan çalışıyor; birkaç dakika sonra tekrar deneyin.' };
  if (run.status === 'skipped_budget') return { ok: false, text: lastLog || 'Bugünkü tarama hakkı bitti.' };
  if (run.status === 'failed') return { ok: false, text: `Tarama yapılamadı${lastLog ? `: ${lastLog}` : '.'}` };
  const n = run.findings_created;
  const base = n ? `${n} yeni aday gelen kutusuna düştü.` : 'Yeni aday çıkmadı; bulunanlar zaten listede ya da elendi.';
  return { ok: true, text: run.status === 'partial' ? `${base} Bugünkü Places hakkı bittiği için tarama yarım kaldı.` : base };
}

/** Müşteri avcısının hedef listesi (sektör + şehir/ilçe + CRM kategorisi + öncelik) ve günlük aday sayısı. */
export default function HunterTargets({ agent, onChanged }: Props) {
  const [segments, setSegments] = useState<HunterSegment[]>(() => readSegments(agent.config));
  const [daily, setDaily] = useState<number>(Number(agent.config.daily_candidates ?? 15));
  const [categories, setCategories] = useState<Category[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const [scanning, setScanning] = useState<number | null>(null);
  const [showPassive, setShowPassive] = useState(false);
  const [scanResult, setScanResult] = useState<{ row: number; ok: boolean; text: string } | null>(null);

  // Kayıtlı hal (sunucudaki ayar) ile ekrandaki hal karşılaştırılır: değişen/yeni satır "Kaydedilmedi" olur
  const savedSegments = useMemo(() => readSegments(agent.config), [agent.config]);
  const savedKeys = useMemo(() => new Set(savedSegments.map(segmentKey)), [savedSegments]);
  const savedDaily = Number(agent.config.daily_candidates ?? 15);
  const unsavedRows = segments.map((s) => !savedKeys.has(segmentKey(s)));
  const removedCount = Math.max(0, savedSegments.length - segments.filter((_, i) => !unsavedRows[i]).length);
  const dirty =
    daily !== savedDaily ||
    segments.length !== savedSegments.length ||
    segments.some((s, i) => segmentKey(s) !== segmentKey(savedSegments[i]));

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  useEffect(() => {
    api.getCategories().then(setCategories).catch(() => setCategories([]));
  }, []);

  const update = (i: number, patch: Partial<HunterSegment>) => {
    setSegments((list) => list.map((s, j) => (j === i ? { ...s, ...patch } : s)));
    setSaved(false);
    setError('');
  };

  const add = () => {
    setSegments((list) => [
      ...list,
      { sector: '', city: '', district: '', category: categories[0]?.id ?? '', priority: 'orta', active: true },
    ]);
    setSaved(false);
  };

  const scan = async (i: number) => {
    const s = segments[i];
    setScanning(i);
    setScanResult(null);
    try {
      const run = await api.scanHunterTarget({ sector: s.sector.trim(), city: s.city.trim(), district: s.district.trim() });
      setScanResult({ row: i, ...scanResultText(run) });
      // Kartın "son çalışma" ve bekleyen sayısı güncellensin
      const fresh = await api.getAgents().catch(() => null);
      const me = fresh?.agents.find((a) => a.key === agent.key);
      if (me) onChanged(me);
    } catch (err) {
      setScanResult({ row: i, ok: false, text: err instanceof Error ? err.message : 'Tarama yapılamadı' });
    } finally {
      setScanning(null);
    }
  };

  const save = async () => {
    setBusy(true);
    setError('');
    try {
      const cleaned = segments.map((s) => ({ ...s, sector: s.sector.trim(), city: s.city.trim(), district: s.district.trim() }));
      onChanged(await api.patchAgent(agent.key, { config: { ...agent.config, segments: cleaned, daily_candidates: daily } }));
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kaydedilemedi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={`mt-3 rounded-lg border p-3 ${dirty ? 'border-amber-300 bg-amber-50/30' : 'border-surface-100'}`}>
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="text-xs font-semibold uppercase tracking-wide text-surface-800/60">Hedefler</h4>
        <label className="ml-auto flex items-center gap-1.5 text-xs text-surface-800/70">
          Günde en fazla
          <input
            type="number"
            min={1}
            max={50}
            className="input-field w-16 py-1 text-xs"
            value={daily}
            onChange={(e) => {
              setDaily(Math.max(1, Math.min(50, Number(e.target.value) || 1)));
              setSaved(false);
            }}
          />
          aday
        </label>
      </div>

      {dirty ? (
        <p className="mt-2 flex items-start gap-2 rounded-lg bg-amber-100/70 px-3 py-2 text-sm text-amber-900">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          <span>
            <strong className="font-semibold">Kaydedilmemiş değişiklik var.</strong>{' '}
            {[
              unsavedRows.some(Boolean) ? 'Kaydetmezseniz ajan yeni ve değişen hedefleri taramaz.' : '',
              removedCount ? `Silinen ${removedCount} hedef, kaydedene kadar taranmaya devam eder.` : '',
              daily !== savedDaily ? 'Günlük aday sayısı kaydedene kadar eski haliyle kalır.' : '',
            ]
              .filter(Boolean)
              .join(' ')}
          </span>
        </p>
      ) : null}

      {segments.length === 0 ? (
        <p className="mt-2 text-xs text-surface-800/60">
          Henüz hedef yok. Örnek: sektör "yüzme kulübü", şehir "Sakarya". Kategori, onaylanan adayın CRM'de düşeceği listedir.
        </p>
      ) : (
        <div className="mt-3 space-y-3">
          {segments.map((s, i) => (!s.active ? null : (
            <div
              key={i}
              className={`grid items-center gap-2 rounded-md sm:grid-cols-[repeat(5,minmax(0,1fr))_auto_auto_auto] ${
                ''
              } ${
                unsavedRows[i] ? 'outline outline-2 outline-offset-4 outline-amber-400' : ''
              }`}
            >
              <input
                className="input-field py-1.5 text-sm"
                placeholder="Sektör (ör. berber)"
                aria-label="Sektör"
                value={s.sector}
                onChange={(e) => update(i, { sector: e.target.value })}
              />
              <input
                className="input-field py-1.5 text-sm"
                placeholder="Şehir"
                aria-label="Şehir"
                value={s.city}
                onChange={(e) => update(i, { city: e.target.value })}
              />
              <input
                className="input-field py-1.5 text-sm"
                placeholder="İlçe (isteğe bağlı)"
                aria-label="İlçe"
                value={s.district}
                onChange={(e) => update(i, { district: e.target.value })}
              />
              <select
                className="input-field py-1.5 text-sm"
                aria-label="Kategori"
                value={s.category}
                onChange={(e) => update(i, { category: e.target.value })}
              >
                <option value="">Kategori seçin</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.label}
                  </option>
                ))}
              </select>
              <select
                className="input-field py-1.5 text-sm"
                aria-label="Öncelik"
                value={s.priority}
                onChange={(e) => update(i, { priority: e.target.value as HunterSegment['priority'] })}
              >
                {(Object.keys(PRIORITY_LABEL) as HunterSegment['priority'][]).map((p) => (
                  <option key={p} value={p}>
                    {PRIORITY_LABEL[p]}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn-secondary justify-self-start py-1.5 text-sm"
                disabled={unsavedRows[i] || scanning !== null || !s.active}
                title={!s.active ? 'Pasif hedef taranmaz' : unsavedRows[i] ? 'Önce hedefleri kaydedin' : 'Bu hedefi şimdi tarar (en fazla 5 Places sorgusu)'}
                onClick={() => void scan(i)}
              >
                {scanning === i ? <Loader2 size={15} className="animate-spin" /> : <Radar size={15} />}
                {scanning === i ? 'Taranıyor…' : 'Şimdi tara'}
              </button>
              <button
                type="button"
                className="justify-self-center px-1 text-surface-800/60 hover:text-surface-900"
                aria-label={s.active ? 'Hedefi pasife al' : 'Hedefi aktife al'}
                title={s.active ? 'Pasife al (taranmaz, listede kalır)' : 'Aktife al'}
                onClick={() => update(i, { active: !s.active })}
              >
                {s.active ? <PauseCircle size={16} /> : <Play size={16} />}
              </button>
              <button
                type="button"
                className="justify-self-center px-1 text-surface-800/45 hover:text-rose-600"
                aria-label="Hedefi sil"
                onClick={() => {
                  setSegments((list) => list.filter((_, j) => j !== i));
                  setScanResult(null);
                  setSaved(false);
                  setError('');
                }}
              >
                <Trash2 size={16} />
              </button>
              {scanResult?.row === i ? (
                <p role="status" className={`col-span-full text-xs ${scanResult.ok ? 'text-emerald-700' : 'text-rose-700'}`}>
                  {scanResult.text}
                </p>
              ) : null}
              {unsavedRows[i] ? (
                <span className="col-span-full inline-flex items-center gap-1.5 justify-self-start rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
                  <span className="h-1.5 w-1.5 rounded-full bg-amber-500" /> Kaydedilmedi
                </span>
              ) : null}
            </div>
          )))}
        </div>
      )}

      {segments.some((s) => !s.active) ? (
        <div className="mt-4">
          <button type="button" onClick={() => setShowPassive(!showPassive)} aria-expanded={showPassive} className="text-xs text-surface-800/60 hover:text-surface-900">
            {showPassive ? 'Beklemeye alınanları gizle' : `Beklemeye alınanlar (${segments.filter((s) => !s.active).length})`}
          </button>
          {showPassive ? (
            <ul className="mt-3">
              {segments.map((s, i) =>
                s.active ? null : (
                  <li key={i} className="flex items-center gap-3 border-b border-surface-200 py-2.5 text-sm">
                    <span className="min-w-0 flex-1 truncate text-surface-900">
                      {s.sector} / {s.district ? `${s.district}, ` : ''}{s.city}
                      <span className="text-xs text-surface-500"> · {categories.find((c) => c.id === s.category)?.label ?? s.category}</span>
                    </span>
                    <button type="button" className="btn-secondary py-1 text-xs" onClick={() => update(i, { active: true })}>
                      <Play size={13} /> Aktife al
                    </button>
                    <button
                      type="button"
                      className="px-1 text-surface-800/45 hover:text-rose-600"
                      aria-label="Hedefi sil"
                      onClick={() => {
                        setSegments((list) => list.filter((_, j) => j !== i));
                        setSaved(false);
                        setError('');
                      }}
                    >
                      <Trash2 size={16} />
                    </button>
                  </li>
                ),
              )}
            </ul>
          ) : null}
        </div>
      ) : null}

      {error ? <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p> : null}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" className="btn-secondary py-1.5 text-sm" onClick={add}>
          <Plus size={15} /> Hedef ekle
        </button>
        <button type="button" className="btn-primary py-1.5 text-sm" onClick={() => void save()} disabled={busy || !dirty}>
          <Save size={15} /> Hedefleri kaydet
        </button>
        {!dirty && saved ? (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
            <Check size={14} /> Kaydedildi
          </span>
        ) : null}
      </div>
    </div>
  );
}
