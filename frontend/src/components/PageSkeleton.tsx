/**
 * Tembel yüklenen sayfalar için hafif iskelet. Menü ve başlık ekranda kalır, yalnızca içerik alanı
 * bu iskeleti gösterir; böylece sayfa geçişlerinde tam ekran boşluk/beyaz yanıp sönme olmaz.
 * Animasyon `prefers-reduced-motion` ile kapanır (bkz. index.css `.skeleton-pulse`).
 */
export default function PageSkeleton() {
  return (
    <div className="flex h-full min-h-0 flex-col gap-4 p-1" role="status" aria-busy="true" aria-live="polite">
      <span className="sr-only">Yükleniyor…</span>
      <div className="skeleton-pulse h-7 w-48 rounded-lg bg-surface-200/70" />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="skeleton-pulse h-16 rounded-xl bg-surface-200/60" />
        ))}
      </div>
      <div className="skeleton-pulse min-h-0 flex-1 rounded-xl bg-surface-200/50" />
    </div>
  );
}

/** Kök (tam sayfa) yedek ekran: marka renginde, kısa gecikmeyle görünür (hızlı yüklemelerde hiç yanıp sönmez). */
export function AppSplash() {
  return (
    <div className="splash-delayed flex min-h-dvh items-center justify-center bg-surface-50" role="status" aria-busy="true">
      <div className="flex flex-col items-center gap-3">
        <img src="/behtech-mark.png" alt="BehTech" className="h-12 w-12 rounded-xl" />
        <div className="skeleton-pulse h-1.5 w-24 rounded-full bg-brand-200" />
        <span className="sr-only">Yükleniyor…</span>
      </div>
    </div>
  );
}
