/**
 * Giriş yapıldıktan sonra, tarayıcı boştayken tembel yüklenen sayfaları önceden indirir; böylece menüde
 * ilk tıklamada chunk beklenmez. Bu import'lar App.tsx'teki `lazy()` çağrılarıyla aynı modüllerdir
 * (aynı chunk, ikinci kez indirilmez). Veri tasarrufu (Save-Data) açıksa hiçbir şey yapmaz.
 */
let started = false;

export function prefetchAppPages(): void {
  if (started || typeof window === 'undefined') return;
  const connection = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
  if (connection?.saveData) return;
  started = true;

  const load = () => {
    void import('./components/AnalyticsPage');
    void import('./components/IntelligencePage');
    void import('./components/ReportsPage');
    void import('./components/RevenuePage');
    void import('./components/RequestsPage');
    void import('./components/LeadImportModal');
    void import('./components/LeadDiscoveryModal');
  };

  const idle = (window as Window & { requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number })
    .requestIdleCallback;
  if (typeof idle === 'function') {
    idle(load, { timeout: 3000 });
  } else {
    window.setTimeout(load, 1500);
  }
}
