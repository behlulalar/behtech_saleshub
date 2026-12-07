/**
 * Uygulamanın tek ikon kaynağı: IBM Carbon (Apache 2.0).
 *
 * Lucide 2026-12-07'de bırakıldı (ikon laboratuvarında Carbon seçildi). Eski bileşen
 * adları burada korunuyor ki kullanan dosyalar yalnızca import yolunu değiştirsin;
 * yeni kodda da ikonları buradan al, doğrudan '@carbon/icons-react' içe aktarma.
 */
import type { ComponentType, SVGProps } from 'react';
import {
  Activity as CActivity,
  Add as CAdd,
  AiGenerate as CAiGenerate,
  Archive as CArchive,
  ArrowDownRight as CArrowDownRight,
  ArrowLeft as CArrowLeft,
  ArrowRight as CArrowRight,
  ArrowUp as CArrowUp,
  ArrowUpRight as CArrowUpRight,
  Bot as CBot,
  Building as CBuilding,
  Cafe as CCafe,
  Calendar as CCalendar,
  CalendarHeatMap as CCalendarHeatMap,
  Car as CCar,
  ChartBar as CChartBar,
  Chat as CChat,
  ChatLaunch as CChatLaunch,
  Checkmark as CCheckmark,
  CheckmarkOutline as CCheckmarkOutline,
  Chemistry as CChemistry,
  ChevronDown as CChevronDown,
  ChevronLeft as CChevronLeft,
  ChevronRight as CChevronRight,
  ChevronUp as CChevronUp,
  Chip as CChip,
  Close as CClose,
  CloseOutline as CCloseOutline,
  ColorPalette as CColorPalette,
  Compass as CCompass,
  Copy as CCopy,
  Currency as CCurrency,
  Cut as CCut,
  Dashboard as CDashboard,
  DataTable as CDataTable,
  Document as CDocument,
  Download as CDownload,
  Earth as CEarth,
  Edit as CEdit,
  Email as CEmail,
  EventSchedule as CEventSchedule,
  Favorite as CFavorite,
  Filter as CFilter,
  Flash as CFlash,
  Gem as CGem,
  Home as CHome,
  Launch as CLaunch,
  Layers as CLayers,
  Location as CLocation,
  Locked as CLocked,
  Login as CLogin,
  LogoInstagram as CLogoInstagram,
  Logout as CLogout,
  Menu as CMenu,
  Money as CMoney,
  Moon as CMoon,
  Notification as CNotification,
  PageFirst as CPageFirst,
  PageLast as CPageLast,
  PauseOutline as CPauseOutline,
  PenFountain as CPenFountain,
  Percentage as CPercentage,
  Phone as CPhone,
  Play as CPlay,
  Plug as CPlug,
  Portfolio as CPortfolio,
  Radar as CRadar,
  RecentlyViewed as CRecentlyViewed,
  Renew as CRenew,
  Report as CReport,
  Save as CSave,
  Search as CSearch,
  Security as CSecurity,
  Send as CSend,
  Settings as CSettings,
  ShoppingBag as CShoppingBag,
  SidePanelClose as CSidePanelClose,
  Sprout as CSprout,
  Star as CStar,
  Stethoscope as CStethoscope,
  Store as CStore,
  Sun as CSun,
  Tag as CTag,
  TagGroup as CTagGroup,
  TaskView as CTaskView,
  Time as CTime,
  TrashCan as CTrashCan,
  Upload as CUpload,
  User as CUser,
  UserFollow as CUserFollow,
  UserMultiple as CUserMultiple,
  View as CView,
  ViewOff as CViewOff,
  Wallet as CWallet,
  Warning as CWarning,
  WarningAlt as CWarningAlt,
  WarningSquare as CWarningSquare,
  type CarbonIconType,
} from '@carbon/icons-react';

export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'ref'> {
  size?: number | string;
  /** Lucide'dan kalma; Carbon dolgulu çizildiği için yok sayılır. */
  strokeWidth?: number | string;
  absoluteStrokeWidth?: boolean;
}

export type AppIcon = ComponentType<IconProps>;

function carbon(Glyph: CarbonIconType, name: string): AppIcon {
  const Icon = ({ size = 24, strokeWidth, absoluteStrokeWidth, ...rest }: IconProps) => (
    <Glyph size={size} {...rest} />
  );
  Icon.displayName = name;
  return Icon;
}

/** Carbon'da dönen yükleme ikonu yok: aynı çizgi kalınlığında yarım halka. */
export const Loader2: AppIcon = ({ size = 24, strokeWidth, absoluteStrokeWidth, ...rest }) => (
  <svg width={size} height={size} viewBox="0 0 16 16" fill="none" aria-hidden="true" {...rest}>
    <circle cx="8" cy="8" r="6" stroke="currentColor" strokeOpacity="0.2" strokeWidth="1.6" />
    <path d="M14 8a6 6 0 0 0-6-6" stroke="currentColor" strokeWidth="1.6" />
  </svg>
);

export const Activity = carbon(CActivity, 'Activity');
export const AlertCircle = carbon(CWarningAlt, 'AlertCircle');
export const AlertTriangle = carbon(CWarning, 'AlertTriangle');
export const Archive = carbon(CArchive, 'Archive');
export const ArrowLeft = carbon(CArrowLeft, 'ArrowLeft');
export const ArrowRight = carbon(CArrowRight, 'ArrowRight');
export const ArrowUp = carbon(CArrowUp, 'ArrowUp');
export const Banknote = carbon(CMoney, 'Banknote');
export const BarChart3 = carbon(CChartBar, 'BarChart3');
export const Bell = carbon(CNotification, 'Bell');
export const Bot = carbon(CBot, 'Bot');
export const Briefcase = carbon(CPortfolio, 'Briefcase');
export const Building2 = carbon(CBuilding, 'Building2');
export const Calendar = carbon(CCalendar, 'Calendar');
export const CalendarClock = carbon(CEventSchedule, 'CalendarClock');
export const CalendarDays = carbon(CCalendar, 'CalendarDays');
export const CalendarRange = carbon(CCalendarHeatMap, 'CalendarRange');
export const Car = carbon(CCar, 'Car');
export const Check = carbon(CCheckmark, 'Check');
export const CheckCircle = carbon(CCheckmarkOutline, 'CheckCircle');
export const CheckCircle2 = carbon(CCheckmarkOutline, 'CheckCircle2');
export const ChevronDown = carbon(CChevronDown, 'ChevronDown');
export const ChevronLeft = carbon(CChevronLeft, 'ChevronLeft');
export const ChevronRight = carbon(CChevronRight, 'ChevronRight');
export const ChevronUp = carbon(CChevronUp, 'ChevronUp');
export const ChevronsLeft = carbon(CPageFirst, 'ChevronsLeft');
export const ChevronsRight = carbon(CPageLast, 'ChevronsRight');
export const CircleDollarSign = carbon(CCurrency, 'CircleDollarSign');
export const ClipboardList = carbon(CTaskView, 'ClipboardList');
export const Clock = carbon(CTime, 'Clock');
export const Coffee = carbon(CCafe, 'Coffee');
export const Compass = carbon(CCompass, 'Compass');
export const Copy = carbon(CCopy, 'Copy');
export const Cpu = carbon(CChip, 'Cpu');
export const Download = carbon(CDownload, 'Download');
export const Edit2 = carbon(CEdit, 'Edit2');
export const ExternalLink = carbon(CLaunch, 'ExternalLink');
export const Eye = carbon(CView, 'Eye');
export const EyeOff = carbon(CViewOff, 'EyeOff');
export const FileBarChart = carbon(CReport, 'FileBarChart');
export const FileSpreadsheet = carbon(CDataTable, 'FileSpreadsheet');
export const FileText = carbon(CDocument, 'FileText');
export const Filter = carbon(CFilter, 'Filter');
export const FlaskConical = carbon(CChemistry, 'FlaskConical');
export const Flower2 = carbon(CSprout, 'Flower2');
export const Gem = carbon(CGem, 'Gem');
export const Globe = carbon(CEarth, 'Globe');
export const Heart = carbon(CFavorite, 'Heart');
export const History = carbon(CRecentlyViewed, 'History');
export const Home = carbon(CHome, 'Home');
export const Inbox = carbon(CEmail, 'Inbox');
export const Instagram = carbon(CLogoInstagram, 'Instagram');
export const Layers = carbon(CLayers, 'Layers');
export const LayoutDashboard = carbon(CDashboard, 'LayoutDashboard');
export const Lock = carbon(CLocked, 'Lock');
export const LogIn = carbon(CLogin, 'LogIn');
export const LogOut = carbon(CLogout, 'LogOut');
export const Mail = carbon(CEmail, 'Mail');
export const MapPin = carbon(CLocation, 'MapPin');
export const Menu = carbon(CMenu, 'Menu');
export const MessageCircle = carbon(CChat, 'MessageCircle');
export const MessageSquare = carbon(CChat, 'MessageSquare');
export const MessageSquareText = carbon(CChatLaunch, 'MessageSquareText');
export const MessageSquareWarning = carbon(CWarningSquare, 'MessageSquareWarning');
export const Moon = carbon(CMoon, 'Moon');
export const Palette = carbon(CColorPalette, 'Palette');
export const PanelLeftClose = carbon(CSidePanelClose, 'PanelLeftClose');
export const PauseCircle = carbon(CPauseOutline, 'PauseCircle');
export const PenTool = carbon(CPenFountain, 'PenTool');
export const Pencil = carbon(CEdit, 'Pencil');
export const Percent = carbon(CPercentage, 'Percent');
export const Phone = carbon(CPhone, 'Phone');
export const Play = carbon(CPlay, 'Play');
export const Plug = carbon(CPlug, 'Plug');
export const Plus = carbon(CAdd, 'Plus');
export const Radar = carbon(CRadar, 'Radar');
export const RefreshCw = carbon(CRenew, 'RefreshCw');
export const Save = carbon(CSave, 'Save');
export const Scissors = carbon(CCut, 'Scissors');
export const ScissorsLineDashed = carbon(CCut, 'ScissorsLineDashed');
export const Search = carbon(CSearch, 'Search');
export const Send = carbon(CSend, 'Send');
export const Settings = carbon(CSettings, 'Settings');
export const Shield = carbon(CSecurity, 'Shield');
export const ShieldCheck = carbon(CSecurity, 'ShieldCheck');
export const ShoppingBag = carbon(CShoppingBag, 'ShoppingBag');
export const Sparkles = carbon(CAiGenerate, 'Sparkles');
export const SquarePen = carbon(CEdit, 'SquarePen');
export const Star = carbon(CStar, 'Star');
export const Stethoscope = carbon(CStethoscope, 'Stethoscope');
export const Store = carbon(CStore, 'Store');
export const Sun = carbon(CSun, 'Sun');
export const Tag = carbon(CTag, 'Tag');
export const Tags = carbon(CTagGroup, 'Tags');
export const Trash2 = carbon(CTrashCan, 'Trash2');
export const TrendingDown = carbon(CArrowDownRight, 'TrendingDown');
export const TrendingUp = carbon(CArrowUpRight, 'TrendingUp');
export const Upload = carbon(CUpload, 'Upload');
export const User = carbon(CUser, 'User');
export const UserCheck = carbon(CUserFollow, 'UserCheck');
export const UserPlus = carbon(CUserFollow, 'UserPlus');
export const Users = carbon(CUserMultiple, 'Users');
export const Wallet = carbon(CWallet, 'Wallet');
export const X = carbon(CClose, 'X');
export const XCircle = carbon(CCloseOutline, 'XCircle');
export const Zap = carbon(CFlash, 'Zap');
