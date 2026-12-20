import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { useScans } from '../../api/hooks';
import { formatDateTime } from '../../lib/dates';
import { newScanText as t, scanStatusLabels, sourceTypeLabels } from '../../strings';
import { GlassCard, SectionLabel, Skeleton } from '../../ui';

/** Right column of New scan: the five steps, and the latest scans for quick access. */
export function NewScanAside() {
  const scans = useScans(4);
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <GlassCard as="section" variant="strong" aria-labelledby="steps-title" className="px-6 py-6">
        <SectionLabel as="h2" id="steps-title">
          {t.stepsTitle}
        </SectionLabel>
        <ol className="mt-4 flex flex-col gap-3.5">
          {t.steps.map((s, i) => (
            <li key={s.name} className="flex gap-3">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-white text-[12px] font-semibold text-accent shadow-pill">
                {i + 1}
              </span>
              <span className="flex flex-col">
                <span className="text-[14px] font-medium text-ink-1">{s.name}</span>
                <span className="text-[13px] leading-5 text-ink-2">{s.body}</span>
              </span>
            </li>
          ))}
        </ol>
      </GlassCard>

      <GlassCard as="section" variant="strong" aria-labelledby="recent-title" className="px-6 py-6">
        <SectionLabel as="h2" id="recent-title">
          {t.recentTitle}
        </SectionLabel>
        <div className="mt-3 flex flex-col gap-1">
          {scans.isPending && [0, 1, 2].map((i) => <Skeleton key={i} className="my-2 w-3/4" />)}
          {scans.data?.length === 0 && <p className="text-body text-ink-2">{t.recentEmpty}</p>}
          {scans.data?.map((s) => (
            <Link
              key={s.id}
              to={
                s.report_id
                  ? `/reports/${encodeURIComponent(s.report_id)}`
                  : `/scans/${encodeURIComponent(s.id)}`
              }
              className="group -mx-2 flex items-center gap-3 rounded-[16px] px-2 py-2 hover:bg-white/60"
            >
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate text-[14px] font-medium text-ink-1">{s.title}</span>
                <span className="truncate text-[12px] text-ink-2">
                  {sourceTypeLabels[s.source_type]} ·{' '}
                  {s.score !== null ? `${s.score}/100` : scanStatusLabels[s.status]} ·{' '}
                  {formatDateTime(s.created_at)}
                </span>
              </span>
              <ChevronRight
                className="h-4 w-4 shrink-0 text-ink-label group-hover:text-ink-1"
                strokeWidth={1.5}
                aria-hidden="true"
              />
            </Link>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}
