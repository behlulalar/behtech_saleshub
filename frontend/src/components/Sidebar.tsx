import { useEffect, useState, type ReactNode } from 'react';
import {
  Sparkles,
  CalendarDays,
  ChevronDown,
  ChevronsLeft,
  ChevronsRight,
  CircleDollarSign,
  ClipboardList,
  Clock,
  Compass,
  Cpu,
  FileBarChart,
  Filter,
  FlaskConical,
  LayoutDashboard,
  Layers,
  MapPin,
  MessageCircle,
  MessageSquareText,
  PauseCircle,
  Percent,
  Radar,
  Settings,
  Stethoscope,
  Tag,
  User,
  Users,
  Zap,
  X,
} from 'lucide-react';
import BrandLogo from './BrandLogo';
import { useLocale } from '../i18n/locale';
import type { AnalyticsView, AccountType, Category, IntelligenceView, UserRole } from '../types';
import { CategoryIcon } from '../icons';

const ANALYTICS_ICONS: { id: AnalyticsView; icon: typeof Filter }[] = [
  { id: 'satis-hunisi', icon: Filter },
  { id: 'analiz-donusum', icon: Percent },
  { id: 'analiz-sehir', icon: MapPin },
  { id: 'analiz-kategori', icon: Layers },
  { id: 'analiz-saat', icon: Clock },
  { id: 'analiz-gun', icon: CalendarDays },
  { id: 'analiz-gunluk-iletisim', icon: MessageCircle },
  { id: 'analiz-mesaj-surumleri', icon: FlaskConical },
];

const ANALYTICS_IDS = new Set(ANALYTICS_ICONS.map((item) => item.id));

const INTELLIGENCE_ICONS: { id: IntelligenceView; icon: typeof Sparkles }[] = [
  { id: 'intel-overview', icon: Sparkles },
  { id: 'intel-diagnoses', icon: Stethoscope },
  { id: 'intel-actions', icon: Zap },
  { id: 'intel-assistant', icon: MessageSquareText },
  { id: 'intel-ai-usage', icon: Cpu },
  { id: 'intel-agent', icon: Radar },
];

const INTELLIGENCE_IDS = new Set(INTELLIGENCE_ICONS.map((item) => item.id));
const STORAGE_PREFIX = 'crm-sidebar-section-';

function readSectionOpen(sectionId: string, defaultOpen: boolean) {
  const stored = localStorage.getItem(`${STORAGE_PREFIX}${sectionId}`);
  if (stored === '1') return true;
  if (stored === '0') return false;
  return defaultOpen;
}

function writeSectionOpen(sectionId: string, open: boolean) {
  localStorage.setItem(`${STORAGE_PREFIX}${sectionId}`, open ? '1' : '0');
}

function useSidebarSection(sectionId: string, defaultOpen: boolean, forceOpen: boolean) {
  const [open, setOpen] = useState(() => readSectionOpen(sectionId, defaultOpen));

  useEffect(() => {
    if (forceOpen) {
      setOpen(true);
      writeSectionOpen(sectionId, true);
    }
  }, [forceOpen, sectionId]);

  const toggle = () => {
    setOpen((prev) => {
      const next = !prev;
      writeSectionOpen(sectionId, next);
      return next;
    });
  };

  return [open, toggle] as const;
}

interface NavItemProps {
  active?: boolean;
  icon: ReactNode;
  label: string;
  onClick: () => void;
  badge?: ReactNode;
}

function NavItem({ active = false, icon, label, onClick, badge }: NavItemProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={label}
      aria-label={label}
      className={`nav-item relative flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-xs font-medium transition lg:text-sm ${
        active ? 'nav-active' : 'nav-inactive'
      }`}
    >
      {icon}
      <span className="nav-label min-w-0 flex-1 truncate">{label}</span>
      {badge}
    </button>
  );
}

interface SidebarSectionProps {
  sectionId: string;
  title: string;
  children: ReactNode;
  defaultOpen?: boolean;
  forceOpen?: boolean;
  className?: string;
  expandLabel: string;
  collapseLabel: string;
}

function SidebarCollapsibleSection({
  sectionId,
  title,
  children,
  defaultOpen = true,
  forceOpen = false,
  className = '',
  expandLabel,
  collapseLabel,
}: SidebarSectionProps) {
  const [open, toggle] = useSidebarSection(sectionId, defaultOpen, forceOpen);
  const panelId = `sidebar-section-${sectionId}`;

  return (
    <div className={`sidebar-section ${className}`}>
      <button
        type="button"
        onClick={toggle}
        aria-expanded={open}
        aria-controls={panelId}
        className="sidebar-section-head flex w-full items-center gap-1 rounded-lg px-3 py-2 text-left transition hover:bg-surface-900/5"
      >
        <span className="min-w-0 flex-1 truncate text-[11px] font-semibold uppercase tracking-[0.12em] text-surface-500">
          {title}
        </span>
        <ChevronDown
          size={14}
          className={`sidebar-section-chevron shrink-0 text-surface-400 ${open ? 'open' : ''}`}
          aria-hidden
        />
        <span className="sr-only">{open ? collapseLabel : expandLabel}</span>
      </button>

      <div className={`sidebar-collapse ${open ? 'open' : ''}`}>
        <div className="sidebar-collapse-inner">
          <div id={panelId} className="sidebar-collapse-content space-y-1 pb-1">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}

interface Props {
  categories: Category[];
  active: string;
  role: UserRole;
  accountType: AccountType;
  companyName?: string | null;
  pendingRequestCount?: number;
  mobileOpen?: boolean;
  onMobileClose?: () => void;
  onSelectDashboard: () => void;
  onSelectRevenue: () => void;
  onSelectReports: () => void;
  onSelectLeadDiscovery?: () => void;
  onSelectRequests: () => void;
  onSelectAnalytics: (view: AnalyticsView) => void;
  onSelectIntelligence: (view: IntelligenceView) => void;
  onSelect: (id: string) => void;
  onManageCategories: () => void;
  onManageTags: () => void;
  onManageEmployees: () => void;
  onManageAccount: () => void;
}

interface RailProps {
  rail?: boolean;
  onToggleRail?: () => void;
}

function SidebarPanel({
  categories,
  active,
  role,
  accountType,
  companyName,
  pendingRequestCount,
  onNavigate,
  onSelectDashboard,
  onSelectRevenue,
  onSelectReports,
  onSelectLeadDiscovery,
  onSelectRequests,
  onSelectAnalytics,
  onSelectIntelligence,
  onSelect,
  onManageCategories,
  onManageTags,
  onManageEmployees,
  onManageAccount,
  showClose,
  onClose,
  rail = false,
  onToggleRail,
}: Props & RailProps & { onNavigate?: () => void; showClose?: boolean; onClose?: () => void }) {
  const { app } = useLocale();
  const isOwner = role === 'owner';
  const isCompanyAccount = accountType === 'company';
  const showCompanyFeatures = isOwner && isCompanyAccount;
  const isDashboard = active === 'dashboard';
  const isRevenue = active === 'gelir';
  const isReports = active === 'raporlar';
  const isRequests = active === 'talepler';
  const isAnalyticsActive = ANALYTICS_IDS.has(active as AnalyticsView);
  const isIntelligenceActive = INTELLIGENCE_IDS.has(active as IntelligenceView);
  const isCategoryActive = categories.some((cat) => cat.id === active);

  const go = (action: () => void) => () => {
    action();
    onNavigate?.();
  };

  const sectionLabels = {
    expand: app.sidebar.expandSection,
    collapse: app.sidebar.collapseSection,
  };

  const iconSize = 18;
  const catalogSection = (
    <SidebarCollapsibleSection
      sectionId="categories"
      title={app.sidebar.categories}
      forceOpen={isCategoryActive}
      expandLabel={sectionLabels.expand}
      collapseLabel={sectionLabels.collapse}
      className="pt-3"
    >
      {categories.length === 0 ? (
        <p className="nav-label px-3 py-2 text-xs text-surface-500 lg:text-sm">
          {isOwner ? app.sidebar.noCategoriesOwner : app.sidebar.noCategoriesEmployee}
        </p>
      ) : (
        categories.map((cat) => (
          <NavItem
            key={cat.id}
            active={active === cat.id}
            icon={<CategoryIcon name={cat.icon} size={iconSize} />}
            label={cat.label}
            onClick={go(() => onSelect(cat.id))}
            badge={cat.paused ? <PauseCircle size={13} className="shrink-0 text-amber-400" aria-hidden="true" /> : undefined}
          />
        ))
      )}
    </SidebarCollapsibleSection>
  );

  return (
    <>
      <div className="sidebar-head flex shrink-0 items-center gap-2 border-b border-surface-200 px-3 py-3">
        <div className="sidebar-logo shrink-0">
          {rail ? (
            <img src="/behtech-mark.png" alt="BehTech" />
          ) : (
            <BrandLogo className="h-9" showTagline={false} />
          )}
        </div>
        {companyName ? (
          <div className="rail-hide min-w-0 flex-1 border-l border-surface-200 pl-2">
            <p className="truncate text-xs font-semibold leading-tight text-surface-900 lg:text-sm" title={companyName}>
              {companyName}
            </p>
          </div>
        ) : (
          <div className="rail-hide flex-1" />
        )}
        {showClose && onClose ? (
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-surface-800/60 hover:bg-surface-100 lg:hidden"
            aria-label={app.header.closeMenu}
          >
            <X size={20} />
          </button>
        ) : null}
      </div>

      <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto overscroll-contain p-3">
        {isOwner && (
          <>
            <NavItem
              active={isDashboard}
              icon={<LayoutDashboard size={iconSize} />}
              label={app.sidebar.dashboard}
              onClick={go(onSelectDashboard)}
            />

            <SidebarCollapsibleSection
              sectionId="intelligence"
              title={app.sidebar.intelligence}
              forceOpen={isIntelligenceActive}
              expandLabel={sectionLabels.expand}
              collapseLabel={sectionLabels.collapse}
              className="pt-3"
            >
              {INTELLIGENCE_ICONS.map((item) => {
                const Icon = item.icon;
                return (
                  <NavItem
                    key={item.id}
                    active={active === item.id}
                    icon={<Icon size={iconSize} />}
                    label={app.sidebar.intelligenceItems[item.id]}
                    onClick={go(() => onSelectIntelligence(item.id))}
                  />
                );
              })}
            </SidebarCollapsibleSection>

            {showCompanyFeatures && (
              <>
                <NavItem
                  active={isRevenue}
                  icon={<CircleDollarSign size={iconSize} />}
                  label={app.sidebar.revenue}
                  onClick={go(onSelectRevenue)}
                />
                <NavItem
                  active={isRequests}
                  icon={<ClipboardList size={iconSize} />}
                  label={app.sidebar.requests}
                  onClick={go(onSelectRequests)}
                  badge={
                    (pendingRequestCount ?? 0) > 0 ? (
                      <span className="nav-badge ml-auto rounded bg-surface-900 px-1.5 py-0.5 font-mono text-[10px] font-medium text-sig">
                        {pendingRequestCount}
                      </span>
                    ) : null
                  }
                />
              </>
            )}

            <NavItem
              active={isReports}
              icon={<FileBarChart size={iconSize} />}
              label={app.sidebar.reports}
              onClick={go(onSelectReports)}
            />

            {onSelectLeadDiscovery ? (
              <NavItem
                icon={<Compass size={iconSize} />}
                label={app.sidebar.leadDiscovery}
                onClick={go(onSelectLeadDiscovery)}
              />
            ) : null}

            <SidebarCollapsibleSection
              sectionId="analytics"
              title={app.sidebar.analytics}
              forceOpen={isAnalyticsActive}
              expandLabel={sectionLabels.expand}
              collapseLabel={sectionLabels.collapse}
              className="pt-3"
            >
              {ANALYTICS_ICONS.map((item) => {
                const Icon = item.icon;
                return (
                  <NavItem
                    key={item.id}
                    active={active === item.id}
                    icon={<Icon size={iconSize} />}
                    label={app.sidebar.analyticsItems[item.id]}
                    onClick={go(() => onSelectAnalytics(item.id))}
                  />
                );
              })}
            </SidebarCollapsibleSection>
          </>
        )}

        {!isOwner && (
          <NavItem
            active={isRequests}
            icon={<ClipboardList size={iconSize} />}
            label={app.sidebar.myRequests}
            onClick={go(onSelectRequests)}
          />
        )}

        {!isOwner && onSelectLeadDiscovery ? (
          <NavItem
            icon={<Compass size={iconSize} />}
            label={app.sidebar.leadDiscovery}
            onClick={go(onSelectLeadDiscovery)}
          />
        ) : null}

        {catalogSection}

        {/* Organizasyon ve hesap ayarları ayrı bir alt bölüm değil, menünün devamı: kaydırınca en altta görünür */}
        {isOwner && (
          <SidebarCollapsibleSection
            sectionId="organization"
            title={showCompanyFeatures ? app.sidebar.organization : app.sidebar.settings}
            defaultOpen={false}
            expandLabel={sectionLabels.expand}
            collapseLabel={sectionLabels.collapse}
            className="pt-3"
          >
            <NavItem
              icon={<Settings size={iconSize} />}
              label={app.sidebar.manageCategories}
              onClick={go(onManageCategories)}
            />
            <NavItem
              icon={<Tag size={iconSize} />}
              label={app.sidebar.manageTags}
              onClick={go(onManageTags)}
            />
            {showCompanyFeatures && (
              <NavItem
                icon={<Users size={iconSize} />}
                label={app.sidebar.manageEmployees}
                onClick={go(onManageEmployees)}
              />
            )}
          </SidebarCollapsibleSection>
        )}

        <div className="pt-1">
          <NavItem
            icon={<User size={iconSize} />}
            label={app.sidebar.accountSettings}
            onClick={go(onManageAccount)}
          />
        </div>
      </nav>

      {onToggleRail ? (
        <div className="hidden shrink-0 border-t border-surface-200 p-3 lg:block">
          <button
            type="button"
            onClick={onToggleRail}
            title={rail ? 'Menüyü genişlet' : 'Menüyü daralt'}
            aria-label={rail ? 'Menüyü genişlet' : 'Menüyü daralt'}
            className="rail-toggle flex w-full items-center justify-center rounded-lg py-2 text-surface-500 transition hover:bg-surface-900/5 hover:text-surface-900"
          >
            {rail ? <ChevronsRight size={16} /> : <ChevronsLeft size={16} />}
          </button>
        </div>
      ) : null}
    </>
  );
}

const RAIL_KEY = 'crm-sidebar-rail';

export default function Sidebar(props: Props) {
  const { mobileOpen, onMobileClose, ...panelProps } = props;
  const { app } = useLocale();
  const [rail, setRail] = useState(() => localStorage.getItem(RAIL_KEY) !== '0');

  const toggleRail = () => {
    setRail((prev) => {
      localStorage.setItem(RAIL_KEY, prev ? '0' : '1');
      return !prev;
    });
  };

  return (
    <>
      <aside
        className={`app-sidebar hidden h-full shrink-0 flex-col border-r border-surface-200 bg-white lg:flex ${
          rail ? 'rail w-[88px]' : 'w-60 xl:w-64'
        }`}
      >
        <SidebarPanel {...panelProps} rail={rail} onToggleRail={toggleRail} />
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 overflow-hidden touch-none lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-black/40"
            aria-label={app.header.closeMenu}
            onClick={onMobileClose}
          />
          <aside className="app-content app-sidebar relative flex h-full w-[min(100%,288px)] max-w-[85vw] flex-col overflow-hidden bg-white shadow-2xl">
            <SidebarPanel {...panelProps} showClose onClose={onMobileClose} onNavigate={onMobileClose} />
          </aside>
        </div>
      ) : null}
    </>
  );
}
