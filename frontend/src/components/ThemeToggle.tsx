import { Moon, Sun } from 'lucide-react';
import type { ThemeMode } from '../theme';
import { useLocale } from '../i18n/locale';

interface Props {
  theme: ThemeMode;
  onChange: (theme: ThemeMode) => void;
}

export default function ThemeToggle({ theme, onChange }: Props) {
  const { locale } = useLocale();
  const isDark = theme === 'dark';
  const label =
    locale === 'tr'
      ? isDark
        ? 'Açık temaya geç'
        : 'Koyu temaya geç'
      : isDark
        ? 'Switch to light theme'
        : 'Switch to dark theme';

  return (
    <button
      type="button"
      onClick={() => onChange(isDark ? 'light' : 'dark')}
      className="flex h-9 w-9 items-center justify-center rounded-lg border border-surface-200 bg-card text-surface-800/70 transition hover:bg-brand-50"
      aria-label={label}
      title={label}
    >
      {isDark ? <Sun size={16} /> : <Moon size={16} />}
    </button>
  );
}
