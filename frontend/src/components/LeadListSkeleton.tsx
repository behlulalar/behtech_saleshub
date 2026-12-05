/** Lead listesi yüklenirken gösterilen iskelet satırlar (düz "Yükleniyor" yazısı yerine; yerleşim zıplamaz). */
export default function LeadListSkeleton({ rows = 6, label }: { rows?: number; label: string }) {
  return (
    <div role="status" aria-busy="true" aria-live="polite" data-testid="lead-list-skeleton" className="divide-y divide-surface-100">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-3 px-3 py-3.5">
          <div className="skeleton-pulse h-10 w-10 shrink-0 rounded-full bg-surface-200/70" />
          <div className="min-w-0 flex-1 space-y-2">
            <div className="skeleton-pulse h-3.5 w-1/3 rounded bg-surface-200/70" />
            <div className="skeleton-pulse h-3 w-1/5 rounded bg-surface-200/50" />
          </div>
          <div className="skeleton-pulse hidden h-5 w-20 rounded-full bg-surface-200/60 sm:block" />
          <div className="skeleton-pulse hidden h-5 w-16 rounded-full bg-surface-200/60 md:block" />
        </div>
      ))}
    </div>
  );
}
