import { useMemo } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ChevronLeft, Wand2 } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useFix } from '../../api/hooks';
import { TopbarSlot } from '../../layout/TopbarSlot';
import { formatDateTime } from '../../lib/dates';
import { fixText as t } from '../../strings';
import { ErrorState, GlassCard, LoadingState, pillClasses, Stagger } from '../../ui';
import { ExportsCard } from './ExportsCard';
import { fieldLabelMap, shortHash } from './fixLogic';
import { FormDiff } from './FormDiff';
import { NoticePreview } from './NoticePreview';
import { CoverageCard, PublishCard } from './PublishCard';

/** /fixes/:id (docs/SPEC.md 15.5): corrected form, EN/HI notice, exports and publishing. */
export default function FixPage() {
  const { id } = useParams<{ id: string }>();
  const fix = useFix(id);
  const labels = useMemo(() => fieldLabelMap(fix.data?.corrected_form.changes ?? []), [fix.data]);

  if (fix.isPending) return <LoadingState />;
  if (fix.isError) {
    return (
      <ErrorState
        title={t.loadError}
        body={errorMessage(fix.error)}
        onRetry={() => void fix.refetch()}
      />
    );
  }
  const f = fix.data;

  return (
    <>
      <TopbarSlot>
        <Link to={`/reports/${encodeURIComponent(f.report_id)}`} className={pillClasses(false)}>
          <ChevronLeft className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          {t.backToReport}
        </Link>
      </TopbarSlot>
      <Stagger className="flex flex-col gap-5">
        <GlassCard
          as="section"
          variant="strong"
          radius="pill"
          className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2.5 pl-2.5 pr-6"
        >
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-orb-coral to-orb-pink text-white shadow-pill">
            <Wand2 className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-[18px] font-medium leading-7 text-ink-1">
              {t.title}: {f.form_title}
            </h1>
            <p className="text-[12px] text-ink-2">
              <time dateTime={f.created_at}>{t.created(formatDateTime(f.created_at))}</time>
            </p>
          </div>
          <span className="font-mono text-[11px] text-ink-label" title={f.notice_version_hash}>
            {t.version(shortHash(f.notice_version_hash))}
          </span>
        </GlassCard>

        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <div className="flex min-w-0 flex-col gap-5">
            <FormDiff changes={f.corrected_form.changes} summary={f.corrected_form.summary_en} />
            <CoverageCard coverage={f.rule3_coverage} />
            <PublishCard fix={f} />
          </div>
          <div className="flex min-w-0 flex-col gap-5">
            <NoticePreview en={f.notice_en} hi={f.notice_hi} fieldLabels={labels} />
            <ExportsCard fix={f} />
          </div>
        </div>
      </Stagger>
    </>
  );
}
