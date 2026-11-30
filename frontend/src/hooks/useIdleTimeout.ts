import { useEffect, useRef } from 'react';
import { api } from '../api';
import { clearSessionExpired, getIdleTimeoutMs } from '../auth';

const EXTEND_EVERY_MS = 5 * 60 * 1000;

export function useIdleTimeout(onTimeout: () => void, enabled: boolean) {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onTimeoutRef = useRef(onTimeout);
  const lastExtendRef = useRef(Date.now());

  useEffect(() => {
    onTimeoutRef.current = onTimeout;
  }, [onTimeout]);

  useEffect(() => {
    if (!enabled) return;

    const reset = () => {
      // Aktifken token'ı arka planda yenile; boşta kalınca yenilenmez ve süre dolar.
      const now = Date.now();
      if (now - lastExtendRef.current > EXTEND_EVERY_MS) {
        lastExtendRef.current = now;
        api.extendSession().catch(() => undefined);
      }
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => {
        clearSessionExpired();
        onTimeoutRef.current();
      }, getIdleTimeoutMs());
    };

    const events = ['mousedown', 'keydown', 'touchstart', 'scroll', 'click', 'pointerdown'];
    events.forEach((e) => window.addEventListener(e, reset, { passive: true }));

    const onVisibility = () => {
      if (document.visibilityState === 'visible') reset();
    };
    document.addEventListener('visibilitychange', onVisibility);

    reset();

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
      events.forEach((e) => window.removeEventListener(e, reset));
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [enabled]);
}
