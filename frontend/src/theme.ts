import { useCallback, useEffect, useState } from 'react';

export type ThemeMode = 'light' | 'dark';

const STORAGE_KEY = 'crm-theme';

export function getStoredTheme(): ThemeMode {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'dark' ? 'dark' : 'light';
  } catch {
    return 'light';
  }
}

/** Seçili temayı html'e uygular. Yalnızca giriş yapılmış uygulama içinde çağrılır. */
export function applyTheme(theme: ThemeMode | null) {
  const root = document.documentElement;
  root.classList.toggle('dark', theme === 'dark');
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', theme === 'dark' ? '#11110e' : '#FAFAF7');
}

export function useTheme(active: boolean) {
  const [theme, setThemeState] = useState<ThemeMode>(getStoredTheme);

  useEffect(() => {
    if (!active) return;
    applyTheme(theme);
    return () => applyTheme(null);
  }, [active, theme]);

  const setTheme = useCallback((next: ThemeMode) => {
    setThemeState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* depolama kapalıysa yalnızca bu oturumda geçerli olur */
    }
  }, []);

  return { theme, setTheme };
}
