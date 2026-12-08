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
      className="section-tabs tabs-primary mb-4 max-lg:mb-2"
    >
      {tabs.map((tab) => {
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={tab.id === active}
            onClick={() => onSelect(tab.id)}
            className="tab-primary"
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}
