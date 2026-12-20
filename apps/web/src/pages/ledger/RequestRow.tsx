import { useId, useState, type ReactNode } from 'react';
import { ChevronDown } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { usePatchRequest } from '../../api/hooks';
import type { RequestStatus, RightsRequest } from '../../api/types';
import { cn } from '../../lib/cn';
import { formatShortDate } from '../../lib/dates';
import { ledgerText as t, requestStatusLabels, requestTypeLabels } from '../../strings';
import { Badge, Select, useToast } from '../../ui';
import { DeadlineChip } from './DeadlineChip';
import { monoCls } from './format';

export const REQUEST_GRID =
  'lg:grid lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1.5fr)_minmax(0,0.9fr)_minmax(0,1.25fr)_minmax(0,1.1fr)_minmax(150px,0.95fr)] lg:items-center lg:gap-4';

const STATUS_OPTIONS = (Object.keys(requestStatusLabels) as RequestStatus[]).map((value) => ({
  value,
  label: requestStatusLabels[value],
}));

/** Cell with a visible label on small screens (the header row labels the columns on desktop). */
function Cell({
  label,
  children,
  className,
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('flex min-w-0 flex-col gap-1', className)}>
      <span className="section-label lg:sr-only">{label}</span>
      {children}
    </div>
  );
}

/** One rights request: reference, type, form, dates, deadline chip, masked contact, status. */
export function RequestRow({ request: r }: { request: RightsRequest }) {
  const [open, setOpen] = useState(false);
  const detailsId = useId();
  const patch = usePatchRequest();
  const toast = useToast();
  const hasDetails = r.details.trim().length > 0;

  const onStatus = (status: RequestStatus) =>
    patch.mutate(
      { id: r.id, body: { status } },
      {
        onSuccess: (updated) =>
          toast.show(
            t.statusSaved(updated.reference, requestStatusLabels[updated.status]),
            'success',
          ),
        onError: (err) => toast.show(errorMessage(err), 'error'),
      },
    );

  return (
    <li className="border-t border-[color:var(--hairline)] px-5 py-4 first:border-t-0 sm:px-6">
      <div className={cn('grid grid-cols-2 gap-x-4 gap-y-3', REQUEST_GRID)}>
        <Cell label={t.columns.reference}>
          <span className={cn(monoCls, 'font-semibold text-ink-1')}>{r.reference}</span>
          <Badge tone="info" className="self-start">
            {requestTypeLabels[r.type]}
          </Badge>
        </Cell>
        <Cell label={t.columns.form}>
          <span className="line-clamp-2 text-body text-ink-1">{r.form_title}</span>
        </Cell>
        <Cell label={t.columns.received}>
          <span className="text-body text-ink-1">{formatShortDate(r.received_at)}</span>
        </Cell>
        <Cell label={t.columns.due}>
          <span className="text-body text-ink-1">{formatShortDate(r.due_at)}</span>
          <DeadlineChip request={r} className="self-start" />
        </Cell>
        <Cell label={t.columns.contact}>
          <span className={cn(monoCls, 'truncate text-ink-1')} title={t.contactNote}>
            {r.requester_contact_masked}
          </span>
        </Cell>
        <Cell label={t.columns.status} className="col-span-2 lg:col-span-1">
          <Select
            aria-label={t.statusSelect(r.reference)}
            options={STATUS_OPTIONS}
            value={r.status}
            disabled={patch.isPending}
            onChange={(e) => onStatus(e.target.value as RequestStatus)}
          />
        </Cell>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-ink-2">
        {hasDetails ? (
          <button
            type="button"
            aria-expanded={open}
            aria-controls={detailsId}
            onClick={() => setOpen((v) => !v)}
            className="inline-flex items-center gap-1 font-medium text-ink-1 hover:text-[#A8431B]"
          >
            <ChevronDown
              className={cn('h-3.5 w-3.5 transition-transform', open && 'rotate-180')}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            {open ? t.hideDetails : t.showDetails}
          </button>
        ) : (
          <span>{t.noDetails}</span>
        )}
        {r.closed_at && <span>{t.closedOn(formatShortDate(r.closed_at))}</span>}
        {r.purge_after && <span>{t.contactPurgeOn(formatShortDate(r.purge_after))}</span>}
      </div>
      {hasDetails && open && (
        <p
          id={detailsId}
          className="mt-2 whitespace-pre-line rounded-[16px] bg-white/70 px-4 py-3 text-body text-ink-1"
        >
          {r.details}
        </p>
      )}
    </li>
  );
}
