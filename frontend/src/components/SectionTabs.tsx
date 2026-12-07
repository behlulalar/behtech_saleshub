interface Tab {
  id: string;
  label: string;
}

interface Props {
  tabs: Tab[];
  active: string;
  onSelect: (id: string) => void;
  label: string;
}

/** Bir menü kapısının alt sayfaları (Rakamlar, Asistan) için alt çizgili sekme şeridi. */
export default function SectionTabs({ tabs, active, onSelect, label }: Props) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className="section-tabs -mx-1 mb-3 flex shrink-0 gap-5 overflow-x-auto border-b border-surface-200 px-1 max-lg:mb-2 max-lg:gap-4"
    >
      {tabs.map((tab) => {
        const on = tab.id === active;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={on}
            onClick={() => onSelect(tab.id)}
            className={`-mb-px shrink-0 whitespace-nowrap border-b-2 py-2 text-sm transition ${
              on
                ? 'border-surface-900 font-semibold text-surface-900'
                : 'border-transparent text-surface-800/60 hover:text-surface-900'
            }`}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}
