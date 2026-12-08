import { useEffect, useState } from 'react';
import { Cpu } from '../../ui-icons';
import { api } from '../../api';
import type { AiProviderInfo, AiProvidersResponse } from '../../types';

/** Asistanın hangi yapay zekâ modeliyle çalışacağını seçer (OpenAI / Azure / NVIDIA). Yalnızca anahtarı tanımlı olanlar seçilebilir. */
export default function ProviderPicker() {
  const [data, setData] = useState<AiProvidersResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    api
      .getAiProviders()
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch(() => {
        if (!cancelled) setData(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (!data) return null;
  const active = data.providers.find((p) => p.id === data.active);
  const name = (p: AiProviderInfo) => {
    const short = p.model_short || p.model;
    return short ? `${p.label} · ${short}` : p.label;
  };
  const background = data.providers.find((p) => p.id === data.background);
  const hint =
    data.openai_assistant_only && background && background.id !== data.active
      ? `Asistan: ${active?.model ?? ''}. E-posta özeti, lead özeti ve mesaj önerisi: ${background.model || background.label} (OpenAI yalnızca asistanda kullanılır).`
      : active?.model;

  const change = async (id: string) => {
    setBusy(true);
    setError('');
    try {
      setData(await api.setAiProvider(id));
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : 'Değiştirilemedi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-0.5 flex shrink-0 items-center gap-1.5" data-testid="provider-picker">
      <Cpu size={14} className="text-surface-800/45" aria-hidden="true" />
      <select
        value={data.active ?? ''}
        onChange={(e) => void change(e.target.value)}
        disabled={busy}
        aria-label="Yapay zekâ modeli"
        title={hint}
        className="max-w-[10.5rem] truncate rounded-lg sm:max-w-[16rem] border border-transparent bg-transparent px-2 py-1 text-xs text-surface-800/70 hover:border-surface-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 disabled:opacity-50"
      >
        {data.providers.map((p) => (
          <option key={p.id} value={p.id} disabled={!p.configured}>
            {name(p)}
            {p.configured ? '' : ' (anahtar yok)'}
          </option>
        ))}
      </select>
      {error ? <span className="text-[11px] text-rose-600">{error}</span> : null}
    </div>
  );
}
