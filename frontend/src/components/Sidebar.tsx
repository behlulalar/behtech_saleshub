import { useEffect, useState, type ReactNode } from 'react';
import {
  Plus,
  Calendar,
  CheckCircle,
  BarChart3,
  ChevronDown,
  ChevronsLeft,
  ChevronsRight,
  ClipboardList,
  Compass,
  Layers,
  Cpu,
  LogOut,
  MessageSquareText,
  PauseCircle,
  Settings,
  Tag,
  User,
  Users,
  X,
  ShoppingBag,
} from '../ui-icons';
import BrandLogo from './BrandLogo';
import { useLocale } from '../i18n/locale';
import { ALL_LEADS_VIEW } from '../navGroups';
import { useTeamCopy } from '../teamCopy';
import type { AnalyticsView, AccountType, Category, IntelligenceView, UserRole } from '../types';
import { CategoryIcon } from '../icons';
import type { ThemeMode } from '../theme';
import ThemeToggle from './ThemeToggle';
import LocaleToggle from './LocaleToggle';
import { isAssistantView, isNumbersView } from '../navGroups';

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
  muted?: boolean;
  /** Etkin grubun başlığı: kutu çizmez, yalnızca koyu yazı (kutu etkin alt sayfada). */
  groupCurrent?: boolean;
}

function NavItem({ active = false, icon, label, onClick, badge, muted = false, groupCurrent = false }: NavItemProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={label}
      aria-label={label}
      className={`nav-item relative flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-xs font-medium transition lg:text-sm ${
        active ? 'nav-active' : 'nav-inactive'
      } ${groupCurrent ? 'nav-group-current font-semibold text-surface-900' : ''} ${muted ? 'opacity-60' : ''}`}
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

interface SubItem {
  id: string;
  label: string;
}

interface NavGroupProps {
  groupId: string;
  active: boolean;
  activeSub: string;
  icon: ReactNode;
  label: string;
  items: SubItem[];
  onOpen: () => void;
  onSelectSub: (id: string) => void;
}

/** Alt sayfası olan kapı: tıklayınca altında alt sayfalar açılır, etkin grup açık kalır. */
function NavGroup({ groupId, active, activeSub, icon, label, items, onOpen, onSelectSub }: NavGroupProps) {
  // Etkin kapı açık başlar; başka kapıya geçilince kendiliğinden kapanır. Durum saklanmaz.
  const [open, setOpen] = useState(active);
  useEffect(() => {
    setOpen(active);
  }, [active]);
  const toggle = () => setOpen((prev) => !prev);
  const panelId = `sidebar-group-${groupId}`;
  return (
    <div>
      <NavItem
        groupCurrent={active}
        icon={icon}
        label={label}
        onClick={active ? toggle : onOpen}
        badge={
          <ChevronDown
            size={14}
            className={`rail-hide ml-auto shrink-0 text-surface-400 transition ${open ? '' : '-rotate-90'}`}
            aria-hidden
          />
        }
      />
      <div className={`sidebar-collapse nav-subgroup ${open ? 'open' : ''}`}>
        <div className="sidebar-collapse-inner">
          <div id={panelId} className="sidebar-collapse-content ml-6 mt-0.5 space-y-0.5 border-l border-surface-200 py-0.5 pl-2">
            {items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSub(item.id)}
                aria-current={active && item.id === activeSub ? 'page' : undefined}
                tabIndex={open ? 0 : -1}
                className={`nav-item flex w-full items-center rounded-lg px-3 py-1.5 text-left text-xs lg:text-sm ${
                  active && item.id === activeSub
                    ? 'bg-surface-900/[0.07] font-medium text-surface-900'
                    : 'nav-inactive'
                }`}
              >
                <span className="nav-label min-w-0 flex-1 truncate">{item.label}</span>
              </button>
            ))}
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
  userName?: string | null;
  pendingRequestCount?: number;
  todayCount?: number;
  theme: ThemeMode;
  onThemeChange: (theme: ThemeMode) => void;
  onLogout: () => void;
  mobileOpen?: boolean;
  onMobileClose?: () => void;
  onSelectDashboard: () => void;
  onSelectLeadDiscovery?: () => void;
  onSelectRequests: () => void;
  onSelectTeam: () => void;
  onSelectTasks?: () => void;
  onSelectAnalytics: (view: AnalyticsView) => void;
  onSelectIntelligence: (view: IntelligenceView) => void;
  assistantItems: SubItem[];
  numbersItems: SubItem[];
  onSelectNumbersTab: (id: string) => void;
  onSelect: (id: string) => void;
  onManageCategories: () => void;
  onManageTags: () => void;
  onManageProducts: () => void;
  onManageEmployees: () => void;
  onManageAccount: () => void;
}

interface RailProps {
  rail?: boolean;
  onToggleRail?: () => void;
}

function CountBadge({ value, strong = false }: { value?: number; strong?: boolean }) {
  if (!value) return null;
  return (
    <span
      className={`nav-badge ml-auto rounded px-1.5 py-0.5 font-mono text-[10px] font-medium ${
        strong ? 'ink-chip' : 'text-surface-500'
      }`}
    >
      {value}
    </span>
  );
}

function SidebarPanel({
  categories,
  active,
  role,
  accountType,
  companyName,
  userName,
  pendingRequestCount,
  todayCount,
  theme,
  onThemeChange,
  onLogout,
  onNavigate,
  onSelectDashboard,
  onSelectLeadDiscovery,
  onSelectRequests,
  onSelectTeam,
  onSelectTasks,
  onSelectAnalytics,
  onSelectIntelligence,
  assistantItems,
  numbersItems,
  onSelectNumbersTab,
  onSelect,
  onManageCategories,
  onManageTags,
  onManageProducts,
  onManageEmployees,
  onManageAccount,
  showClose,
  onClose,
  rail = false,
  onToggleRail,
}: Props & RailProps & { onNavigate?: () => void; showClose?: boolean; onClose?: () => void }) {
  const { app } = useLocale();
  const t = useTeamCopy();
  const isOwner = role === 'owner';
  const showCompanyFeatures = isOwner && accountType === 'company';
  const isCategoryActive = active === ALL_LEADS_VIEW || categories.some((cat) => cat.id === active);
  const [settingsOpen, setSettingsOpen] = useSidebarSection('settings', false, active === 'intel-ai-usage');

  const go = (action: () => void) => () => {
    action();
    onNavigate?.();
  };

  const iconSize = 18;
  const initials = (userName || '?').trim().slice(0, 2).toLocaleUpperCase('tr-TR');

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
        <div className="rail-hide flex-1" />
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

      {/* Menü: yapılacak işe göre birkaç kapı. Alt sayfalar (analizler, asistan bölümleri) sayfanın üstünde sekme. */}
      <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto overscroll-contain p-3">
        <NavItem
          active={active === 'dashboard'}
          icon={<Calendar size={iconSize} />}
          label={app.sidebar.dashboard}
          onClick={go(onSelectDashboard)}
          badge={<CountBadge value={todayCount} strong />}
        />
        {isOwner ? (
            <NavGroup
              groupId="assistant"
              active={isAssistantView(active)}
              activeSub={active}
              icon={<MessageSquareText size={iconSize} />}
              label={app.sidebar.intelligence}
              items={assistantItems}
              onOpen={go(() => onSelectIntelligence('intel-assistant'))}
              onSelectSub={(id) => go(() => onSelectIntelligence(id as IntelligenceView))()}
            />
        ) : null}
        {onSelectTasks ? (
          <NavItem
            active={active === 'gorevler'}
            icon={<CheckCircle size={iconSize} />}
            label={app.sidebar.tasks}
            onClick={go(onSelectTasks)}
          />
        ) : null}

        {showCompanyFeatures ? (
          <NavItem active={active === 'ekip'} icon={<Users size={iconSize} />} label={t.team} onClick={go(onSelectTeam)} />
        ) : null}

        <SidebarCollapsibleSection
          sectionId="categories"
          title={app.sidebar.categories}
          forceOpen={isCategoryActive}
          expandLabel={app.sidebar.expandSection}
          collapseLabel={app.sidebar.collapseSection}
          className="pt-3"
        >
          {categories.length > 0 ? (
            <NavItem
              active={active === ALL_LEADS_VIEW}
              icon={<Layers size={iconSize} />}
              label={isOwner ? t.allLeads : t.myLeads}
              onClick={go(() => onSelect(ALL_LEADS_VIEW))}
            />
          ) : null}
          {categories.length === 0 && !isOwner ? (
            <p className="nav-label px-3 py-2 text-xs text-surface-500 lg:text-sm">{app.sidebar.noCategoriesEmployee}</p>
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
          {isOwner ? (
            <NavItem icon={<Plus size={iconSize} />} label={app.sidebar.newList} onClick={go(onManageCategories)} muted />
          ) : null}
        </SidebarCollapsibleSection>

        <div className="space-y-1 pt-3">
          {onSelectLeadDiscovery ? (
            <NavItem icon={<Compass size={iconSize} />} label={app.sidebar.leadDiscovery} onClick={go(onSelectLeadDiscovery)} />
          ) : null}
          {isOwner ? (
            <NavGroup
              groupId="numbers"
              active={isNumbersView(active)}
              activeSub={active}
              icon={<BarChart3 size={iconSize} />}
              label={app.sidebar.analytics}
              items={numbersItems}
              onOpen={go(() => onSelectAnalytics('satis-hunisi'))}
              onSelectSub={(id) => go(() => onSelectNumbersTab(id))()}
            />
          ) : null}
          {/* Çalışan artık doğrudan ekler; bu kapı yalnızca eski bekleyen talepler için açılır. */}
          {showCompanyFeatures && (Boolean(pendingRequestCount) || active === 'talepler') ? (
            <NavItem
              active={active === 'talepler'}
              icon={<ClipboardList size={iconSize} />}
              label={app.sidebar.requests}
              onClick={go(onSelectRequests)}
              badge={<CountBadge value={pendingRequestCount} strong />}
            />
          ) : null}
        </div>
      </nav>

      {/* Alt kısım: ayarlar, tema, dil, çıkış. Eskiden üst çubuktaydı. */}
      <div className="sidebar-foot max-h-[55%] shrink-0 space-y-1 overflow-y-auto border-t border-surface-200 p-3">
        {isOwner ? (
          <>
            <NavItem
              active={active === 'intel-ai-usage'}
              icon={<Settings size={iconSize} />}
              label={app.sidebar.settings}
              onClick={setSettingsOpen}
              badge={
                <ChevronDown
                  size={14}
                  className={`rail-hide ml-auto shrink-0 text-surface-400 transition ${settingsOpen ? '' : '-rotate-90'}`}
                  aria-hidden
                />
              }
            />
            {settingsOpen ? (
              <div className="space-y-1 pb-1 pl-3 max-lg:pl-2">
                <NavItem icon={<Layers size={16} />} label={app.sidebar.manageCategories} onClick={go(onManageCategories)} />
                <NavItem icon={<Tag size={16} />} label={app.sidebar.manageTags} onClick={go(onManageTags)} />
                <NavItem icon={<ShoppingBag size={16} />} label={app.sidebar.manageProducts} onClick={go(onManageProducts)} />
                {showCompanyFeatures ? (
                  <NavItem icon={<Users size={16} />} label={app.sidebar.manageEmployees} onClick={go(onManageEmployees)} />
                ) : null}
                <NavItem
                  active={active === 'intel-ai-usage'}
                  icon={<Cpu size={16} />}
                  label={app.sidebar.intelligenceItems['intel-ai-usage']}
                  onClick={go(() => onSelectIntelligence('intel-ai-usage'))}
                />
                <NavItem icon={<User size={16} />} label={app.sidebar.accountSettings} onClick={go(onManageAccount)} />
              </div>
            ) : null}
          </>
        ) : (
          <NavItem icon={<User size={iconSize} />} label={app.sidebar.accountSettings} onClick={go(onManageAccount)} />
        )}

        <div className="flex items-center gap-2 px-1 pt-2">
          <button
            type="button"
            onClick={go(onManageAccount)}
            className="flex min-w-0 flex-1 items-center gap-2 rounded-md px-1 py-1 text-left transition hover:bg-surface-900/5"
            title={app.sidebar.accountSettings}
          >
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded font-mono text-[11px] font-medium ink-chip">
              {initials}
            </span>
            <span className="rail-hide min-w-0">
              <span className="block truncate text-sm font-medium text-surface-900">{userName}</span>
              {companyName ? <span className="block truncate text-[11px] text-surface-500">{companyName}</span> : null}
            </span>
          </button>
          <button
            type="button"
            onClick={onLogout}
            className="rail-hide rounded-md p-2 text-surface-500 transition hover:bg-surface-900/5 hover:text-surface-900"
            title={app.header.logout}
            aria-label={app.header.logout}
          >
            <LogOut size={16} />
          </button>
        </div>
        <div className="rail-hide flex items-center gap-2 px-1 pt-1">
          <ThemeToggle theme={theme} onChange={onThemeChange} />
          <LocaleToggle />
          {onToggleRail ? (
            <button
              type="button"
              onClick={onToggleRail}
              title={app.sidebar.collapseMenu}
              aria-label={app.sidebar.collapseMenu}
              className="rail-toggle ml-auto hidden rounded-md p-2 text-surface-500 transition hover:bg-surface-900/5 hover:text-surface-900 lg:block"
            >
              <ChevronsLeft size={16} />
            </button>
          ) : null}
        </div>
        {rail && onToggleRail ? (
          <button
            type="button"
            onClick={onToggleRail}
            title={app.sidebar.expandMenu}
            aria-label={app.sidebar.expandMenu}
            className="rail-toggle flex w-full items-center justify-center rounded-lg py-2 text-surface-500 transition hover:bg-surface-900/5 hover:text-surface-900"
          >
            <ChevronsRight size={16} />
          </button>
        ) : null}
      </div>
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
