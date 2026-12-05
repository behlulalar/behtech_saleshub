import { useState } from 'react';
import { PauseCircle } from 'lucide-react';
import { categoryPauseCopy } from '../categoryPause';
import { useLocale } from '../i18n/locale';
import type { Category } from '../types';

interface Props {
  category: Category;
  canResume: boolean;
  onResume: () => Promise<void>;
}

export default function CategoryPauseBanner({ category, canResume, onResume }: Props) {
  const { locale } = useLocale();
  const c = categoryPauseCopy(locale);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const resume = async () => {
    setBusy(true);
    setError('');
    try {
      await onResume();
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : c.resumeFailed);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      data-testid="category-pause-banner"
      className="mb-3 flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-amber-900"
    >
      <PauseCircle size={20} className="shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold">
          {c.bannerTitle}
          {typeof category.uncontacted_count === 'number' ? (
            <span className="ml-2 font-normal text-amber-800/80">
              · {category.uncontacted_count} {c.uncontacted}
            </span>
          ) : null}
        </p>
        <p className="text-xs text-amber-900/80">{c.bannerBody}</p>
        {error ? <p className="mt-1 text-xs font-medium text-red-700">{error}</p> : null}
      </div>
      {canResume ? (
        <button
          type="button"
          onClick={resume}
          disabled={busy}
          className="btn-secondary shrink-0 px-3 py-1.5 text-sm disabled:opacity-50"
        >
          {busy ? c.resuming : c.resume}
        </button>
      ) : null}
    </div>
  );
}
