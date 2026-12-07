import { getOncelikOption } from '../types';
import { useLocale } from '../i18n/locale';

interface Props {
  oncelik: string;
  size?: 'xs' | 'sm' | 'md';
  showIcon?: boolean;
}

const LEVEL: Record<string, number> = { yuksek: 3, orta: 2, dusuk: 1 };

/** Öncelik: renkli hap yerine üç kutulu gösterge (■■□) + yazı. */
export default function PriorityBadge({ oncelik, size = 'sm', showIcon = true }: Props) {
  const { app } = useLocale();
  const option = getOncelikOption(oncelik);
  const label = app.priorities[oncelik] ?? option?.label ?? app.priorities.orta;
  const level = LEVEL[oncelik] ?? 2;
  const high = level === 3;
  const textClass = size === 'xs' ? 'text-[10px]' : size === 'md' ? 'text-sm' : 'text-xs';
  const box = size === 'md' ? 'h-3 w-2' : 'h-2.5 w-1.5';

  return (
    <span className={`inline-flex items-center gap-1.5 font-mono text-surface-800 ${textClass}`}>
      {showIcon && (
        <span className="inline-flex gap-[2px]" aria-hidden>
          {[1, 2, 3].map((n) => (
            <span
              key={n}
              className={`${box} border ${
                n <= level
                  ? high
                    ? 'border-red-500 bg-red-500'
                    : 'border-surface-800 bg-surface-800'
                  : 'border-surface-400'
              }`}
            />
          ))}
        </span>
      )}
      {label}
    </span>
  );
}
