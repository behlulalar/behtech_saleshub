import { useEffect, useState } from 'react';
import { Cpu } from 'lucide-react';
import { api } from '../../api';
import type { AiProvidersResponse } from '../../types';

/** Asistanın hangi yapay zekâ modeliyle çalışacağını seçer (OpenAI / Azure / NVIDIA Nemotron). Yalnızca anahtarı tanımlı olanlar seçilebilir. */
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
        title={active ? active.model : undefined}
        className="max-w-[10.5rem] rounded-lg border border-surface-200 bg-white px-2 py-1 text-xs text-surface-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 disabled:opacity-50"
      >
        {data.providers.map((p) => (
          <option key={p.id} value={p.id} disabled={!p.configured}>
            {p.label}
            {p.configured ? '' : ' (anahtar yok)'}
          </option>
        ))}
      </select>
      {error ? <span className="text-[11px] text-rose-600">{error}</span> : null}
    </div>
  );
}
