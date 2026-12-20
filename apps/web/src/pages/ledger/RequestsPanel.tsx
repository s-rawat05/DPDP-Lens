import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useRequests } from '../../api/hooks';
import { cn } from '../../lib/cn';
import { ledgerText as t, requestStatusLabels } from '../../strings';
import {
  buttonClasses,
  ChipGroup,
  EmptyState,
  ErrorState,
  GlassCard,
  LoadingState,
} from '../../ui';
import { sortByUrgency } from './deadline';
import { STATUS_FILTERS, type StatusFilter } from './ledgerParams';
import { REQUEST_GRID, RequestRow } from './RequestRow';

/** Requests tab: status filter + list with deadline chips and status changes. */
export function RequestsPanel({
  filter,
  onFilterChange,
}: {
  filter: StatusFilter;
  onFilterChange: (f: StatusFilter) => void;
}) {
  const requests = useRequests(filter === 'all' ? undefined : filter);
  const list = useMemo(() => sortByUrgency(requests.data ?? []), [requests.data]);

  let body;
  if (requests.isPending) body = <LoadingState bare />;
  else if (requests.isError)
    body = (
      <ErrorState
        bare
        title={t.loadError}
        body={errorMessage(requests.error)}
        onRetry={() => void requests.refetch()}
      />
    );
  else if (list.length === 0)
    body =
      filter === 'all' ? (
        <EmptyState
          bare
          title={t.emptyRequests}
          body={t.emptyRequestsBody}
          action={
            <Link to="/notices" className={buttonClasses('soft')}>
              {t.toNotices}
            </Link>
          }
        />
      ) : (
        <EmptyState
          bare
          title={t.emptyFiltered(requestStatusLabels[filter])}
          body={t.emptyFilteredBody}
        />
      );
  else
    body = (
      <>
        <div aria-hidden="true" className={cn('hidden px-6 pb-2 pt-1 section-label', REQUEST_GRID)}>
          <span>{t.columns.reference}</span>
          <span>{t.columns.form}</span>
          <span>{t.columns.received}</span>
          <span>{t.columns.deadline}</span>
          <span>{t.columns.contact}</span>
          <span>{t.columns.status}</span>
        </div>
        <ul aria-label={t.tabs.requests}>
          {list.map((r) => (
            <RequestRow key={r.id} request={r} />
          ))}
        </ul>
      </>
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ChipGroup
          label={t.filterLabel}
          options={STATUS_FILTERS}
          value={filter}
          onChange={onFilterChange}
        />
        <p className="flex items-center gap-1.5 text-[12px] text-ink-2">
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          {t.contactNote}
        </p>
      </div>
      <GlassCard variant="strong" rise={false} className="overflow-hidden py-2">
        {body}
      </GlassCard>
    </div>
  );
}
