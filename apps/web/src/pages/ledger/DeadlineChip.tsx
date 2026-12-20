import { CircleAlert, CircleCheckBig, Clock, Hourglass, type LucideIcon } from 'lucide-react';
import type { RightsRequest } from '../../api/types';
import { cn } from '../../lib/cn';
import { deadlineView, type DeadlineTone } from './deadline';

const STYLES: Record<DeadlineTone, { icon: LucideIcon; cls: string }> = {
  ok: { icon: Clock, cls: 'bg-ok-bg text-ok-fg' },
  soon: { icon: Hourglass, cls: 'bg-flag-bg text-flag-fg' },
  overdue: { icon: CircleAlert, cls: 'bg-fail-bg text-fail-fg' },
  closed: {
    icon: CircleCheckBig,
    cls: 'bg-white/75 text-ink-2 border border-[color:var(--hairline)]',
  },
};

/** Deadline chip: green (ok) -> amber (due within 7 days) -> red (overdue) -> grey (closed). */
export function DeadlineChip({
  request,
  className,
}: {
  request: Pick<RightsRequest, 'status' | 'days_left' | 'deadline_state'>;
  className?: string;
}) {
  const view = deadlineView(request);
  const { icon: Icon, cls } = STYLES[view.tone];
  return (
    <span
      data-tone={view.tone}
      className={cn(
        'inline-flex h-7 items-center gap-1.5 rounded-pill px-3 text-[12px] font-medium whitespace-nowrap',
        cls,
        className,
      )}
    >
      <Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
      {view.label}
    </span>
  );
}
