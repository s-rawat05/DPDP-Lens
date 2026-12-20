import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, Menu, Search, User } from 'lucide-react';
import { useDashboard } from '../api/hooks';
import { nav } from '../strings';
import { IconButton, iconButtonClasses, PillInput } from '../ui';

export interface TopbarProps {
  /** Receives the element pages can portal controls into (see <TopbarSlot>). */
  slotRef: (el: HTMLDivElement | null) => void;
  onOpenMenu: () => void;
}

/** Top row: page controls on the left; rules search, notifications and profile on the right. */
export function Topbar({ slotRef, onOpenMenu }: TopbarProps) {
  const navigate = useNavigate();
  const [q, setQ] = useState('');
  const dashboard = useDashboard({ staleTime: 60_000 });
  const due =
    (dashboard.data?.requests_due_this_week ?? 0) + (dashboard.data?.overdue_requests ?? 0);

  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    const term = q.trim();
    navigate(term ? `/rules?q=${encodeURIComponent(term)}` : '/rules');
  };

  return (
    <header className="flex min-h-[44px] flex-wrap items-center gap-3">
      <IconButton
        className="md:hidden"
        label={nav.openMenu}
        icon={<Menu className="h-[18px] w-[18px]" strokeWidth={1.5} />}
        onClick={onOpenMenu}
      />
      <div ref={slotRef} className="flex min-w-0 flex-1 items-center" />
      <div className="flex items-center gap-2.5">
        <form role="search" onSubmit={onSearch} className="hidden w-[180px] sm:block lg:w-[260px]">
          <PillInput
            label={nav.searchLabel}
            placeholder={nav.search}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            icon={<Search className="h-4 w-4" strokeWidth={1.5} />}
            size="sm"
            type="search"
          />
        </form>
        <Link
          to="/ledger"
          aria-label={nav.notificationsDue(due)}
          title={nav.notificationsDue(due)}
          className={iconButtonClasses('glass')}
        >
          <Bell className="h-[18px] w-[18px]" strokeWidth={1.5} aria-hidden="true" />
          {due > 0 && (
            <span
              className="absolute right-[8px] top-[8px] h-2 w-2 rounded-full bg-accent ring-2 ring-white"
              aria-hidden="true"
            />
          )}
        </Link>
        <Link
          to="/org"
          aria-label={nav.profile}
          title={nav.profile}
          className={iconButtonClasses('glass')}
        >
          <User className="h-[18px] w-[18px]" strokeWidth={1.5} aria-hidden="true" />
        </Link>
      </div>
    </header>
  );
}
