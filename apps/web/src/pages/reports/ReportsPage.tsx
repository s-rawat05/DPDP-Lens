import { Link } from 'react-router-dom';
import { ArrowUpRight, Plus } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useReports } from '../../api/hooks';
import { formatDateTime } from '../../lib/dates';
import { reportsText as t, sourceTypeLabels } from '../../strings';
import {
  Badge,
  buttonClasses,
  EmptyState,
  ErrorState,
  GlassCard,
  SampleBadge,
  Skeleton,
  Stagger,
} from '../../ui';
import { MiniScore } from './MiniScore';

/** /reports: every report, newest first (live from GET /api/reports). */
export default function ReportsPage() {
  const reports = useReports();

  return (
    <Stagger className="flex flex-col gap-5">
      <GlassCard
        as="section"
        variant="strong"
        halftone
        className="flex flex-wrap items-center gap-4 px-6 py-6 sm:px-8"
      >
        <div className="relative min-w-0 flex-1">
          <h1 className="text-[26px] font-medium leading-9 text-ink-1">{t.title}</h1>
          <p className="text-body text-ink-2">{t.subtitle}</p>
        </div>
        <Link to="/scan/new" className={buttonClasses('primary', 'md', 'relative')}>
          <Plus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
          {t.newScan}
        </Link>
      </GlassCard>

      {reports.isPending && (
        <div className="flex flex-col gap-3" aria-busy="true">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} shape="card" className="h-[84px]" />
          ))}
        </div>
      )}

      {reports.isError && (
        <ErrorState
          title={t.loadError}
          body={errorMessage(reports.error)}
          onRetry={() => void reports.refetch()}
        />
      )}

      {reports.data?.length === 0 && (
        <EmptyState
          title={t.empty}
          body={t.emptyBody}
          action={
            <Link to="/scan/new" className={buttonClasses('primary')}>
              {t.newScan}
            </Link>
          }
        />
      )}

      {reports.data && reports.data.length > 0 && (
        <ul className="flex flex-col gap-3">
          {reports.data.map((r) => (
            <li key={r.id}>
              <GlassCard variant="strong" radius="tile" lift>
                <Link
                  to={`/reports/${encodeURIComponent(r.id)}`}
                  aria-label={t.open(r.form_title)}
                  className="flex items-center gap-4 rounded-tile px-5 py-4"
                >
                  <MiniScore score={r.score} />
                  <span className="flex min-w-0 flex-1 flex-col gap-1">
                    <span className="truncate text-[15px] font-medium text-ink-1">
                      {r.form_title}
                    </span>
                    <span className="flex flex-wrap items-center gap-2 text-[12px] text-ink-2">
                      <Badge>{sourceTypeLabels[r.source_type]}</Badge>
                      <Badge tone={r.issues === 0 ? 'ok' : 'flag'}>{t.issues(r.issues)}</Badge>
                      {r.sample && <SampleBadge />}
                      <time dateTime={r.created_at}>{formatDateTime(r.created_at)}</time>
                    </span>
                  </span>
                  <span className="hidden text-[13px] font-medium text-ink-1 sm:inline">
                    {t.score(r.score)}
                  </span>
                  <ArrowUpRight
                    className="h-4 w-4 shrink-0 text-ink-2"
                    strokeWidth={1.5}
                    aria-hidden="true"
                  />
                </Link>
              </GlassCard>
            </li>
          ))}
        </ul>
      )}
    </Stagger>
  );
}
