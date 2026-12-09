/** Açık sayfayı adres çubuğunda (#/ad) tutar; yenileyince aynı sayfada kalınır. */
export function readViewFromHash(): string | null {
  const raw = window.location.hash.replace(/^#\/?/, '');
  if (!raw) return null;
  try {
    return decodeURIComponent(raw);
  } catch {
    return null;
  }
}

export function writeViewToHash(view: string) {
  const next = view ? `#/${encodeURIComponent(view)}` : '';
  if (window.location.hash === next) return;
  window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}${next}`);
}
