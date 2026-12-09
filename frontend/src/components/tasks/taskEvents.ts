/**
 * Görev listeleri arası haber: müşteri penceresinde görev eklenince/değişince arkadaki
 * Bugün / Görevler / pano listeleri kendini yeniler.
 */
import { useEffect, useRef } from 'react';

const EVENT = 'saleshub:tasks-changed';

export function notifyTasksChanged() {
  window.dispatchEvent(new Event(EVENT));
}

export function useTasksChanged(callback: () => void) {
  const ref = useRef(callback);
  ref.current = callback;
  useEffect(() => {
    const handler = () => ref.current();
    window.addEventListener(EVENT, handler);
    return () => window.removeEventListener(EVENT, handler);
  }, []);
}
