import { NavLink, useNavigate } from 'react-router-dom';
import {
  BookOpen,
  Building2,
  FileText,
  Globe,
  Inbox,
  LayoutGrid,
  LogOut,
  ScanSearch,
  Settings,
  type LucideIcon,
} from 'lucide-react';
import { useLogout } from '../api/hooks';
import { cn } from '../lib/cn';
import { common, nav } from '../strings';
import { GlassCard, Orb, SectionLabel } from '../ui';

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const GENERAL_NAV: NavItem[] = [
  { to: '/', label: nav.dashboard, icon: LayoutGrid, end: true },
  { to: '/scan/new', label: nav.newScan, icon: ScanSearch },
  { to: '/reports', label: nav.reports, icon: FileText },
  { to: '/ledger', label: nav.ledger, icon: Inbox },
  { to: '/rules', label: nav.rules, icon: BookOpen },
];

const OTHER_NAV: NavItem[] = [
  { to: '/org', label: nav.org, icon: Building2 },
  { to: '/notices', label: nav.notices, icon: Globe },
  { to: '/settings', label: nav.settings, icon: Settings },
];

const itemBase =
  'group flex h-[46px] items-center gap-3 rounded-pill text-[14px] transition-[background-color,box-shadow] duration-150';

function itemClasses(active: boolean, compact: boolean) {
  return cn(
    itemBase,
    compact ? 'w-[46px] justify-center' : 'px-4',
    active ? 'bg-white font-semibold text-ink-1 shadow-pill' : 'text-ink-1/85 hover:bg-white/50',
  );
}

function NavIcon({ icon: Icon, active }: { icon: LucideIcon; active: boolean }) {
  return (
    <Icon
      className={cn(
        'h-[18px] w-[18px] shrink-0',
        active ? 'text-accent' : 'text-ink-2 group-hover:text-ink-1',
      )}
      strokeWidth={1.5}
      aria-hidden="true"
    />
  );
}

function NavList({
  items,
  compact,
  onNavigate,
}: {
  items: NavItem[];
  compact: boolean;
  onNavigate?: () => void;
}) {
  return (
    <ul className="flex flex-col gap-1">
      {items.map((item) => (
        <li key={item.to}>
          <NavLink
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            title={compact ? item.label : undefined}
            className={({ isActive }) => itemClasses(isActive, compact)}
          >
            {({ isActive }) => (
              <>
                <NavIcon icon={item.icon} active={isActive} />
                <span className={compact ? 'sr-only' : 'truncate'}>{item.label}</span>
              </>
            )}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

export interface SidebarProps {
  /** Icon-only rail (tablet widths). */
  compact?: boolean;
  /** Called after a link is followed (closes the mobile drawer). */
  onNavigate?: () => void;
  className?: string;
}

/** Glass sidebar: brand, GENERAL navigation, and an OTHERS card with logout. */
export function Sidebar({ compact = false, onNavigate, className }: SidebarProps) {
  const logout = useLogout();
  const navigate = useNavigate();
  const onLogout = () =>
    logout.mutate(undefined, {
      onSettled: () => {
        onNavigate?.();
        navigate('/login', { replace: true });
      },
    });

  return (
    <div className={cn('flex flex-col gap-4', className)}>
      <GlassCard
        as="nav"
        aria-label={nav.mainNav}
        className={cn('flex flex-col', compact ? 'items-center px-3 py-5' : 'px-4 pb-5 pt-6')}
      >
        <NavLink
          to="/"
          onClick={onNavigate}
          className={cn('flex items-center gap-3 rounded-pill', compact ? 'mb-6' : 'mb-8 px-2')}
        >
          <Orb size={compact ? 34 : 40} />
          <span
            className={
              compact ? 'sr-only' : 'text-[22px] font-medium tracking-[-0.01em] text-ink-1'
            }
          >
            {common.appName}
          </span>
        </NavLink>
        {!compact && <SectionLabel className="mb-3 px-3">{nav.general}</SectionLabel>}
        <NavList items={GENERAL_NAV} compact={compact} onNavigate={onNavigate} />
      </GlassCard>

      <GlassCard
        as="nav"
        aria-label={nav.otherNav}
        className={cn('flex flex-col', compact ? 'items-center px-3 py-4' : 'px-4 py-5')}
      >
        {!compact && <SectionLabel className="mb-3 px-3">{nav.others}</SectionLabel>}
        <NavList items={OTHER_NAV} compact={compact} onNavigate={onNavigate} />
        <button
          type="button"
          onClick={onLogout}
          disabled={logout.isPending}
          title={compact ? nav.logout : undefined}
          className={cn(itemClasses(false, compact), 'mt-1 w-full')}
        >
          <NavIcon icon={LogOut} active={false} />
          <span className={compact ? 'sr-only' : ''}>
            {logout.isPending ? nav.loggingOut : nav.logout}
          </span>
        </button>
      </GlassCard>
    </div>
  );
}
