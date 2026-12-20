import { Link, useNavigate } from 'react-router-dom';
import { FileCheck2, ImageUp, ListChecks, RotateCw, Wand2 } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useRescan } from '../../api/hooks';
import type { ScanDetail } from '../../api/types';
import { common, scanStateText as t } from '../../strings';
import { Button, buttonClasses, ErrorState, GlassCard, Orb, useToast } from '../../ui';

const enc = encodeURIComponent;

/** status "error": the friendly message and two ways forward. */
export function ScanErrorView({ scan }: { scan: ScanDetail }) {
  const navigate = useNavigate();
  const rescan = useRescan();
  const toast = useToast();
  const canRescan = scan.source_type !== 'paper' && Boolean(scan.source_url);

  return (
    <ErrorState
      title={t.errorTitle}
      body={scan.error || common.genericError}
      action={
        <>
          {canRescan ? (
            <Button
              variant="primary"
              loading={rescan.isPending}
              icon={<RotateCw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
              onClick={() =>
                rescan.mutate(scan.id, {
                  onSuccess: (r) => navigate(`/scans/${enc(r.scan_id)}`),
                  onError: (err) => toast.show(errorMessage(err), 'error'),
                })
              }
            >
              {t.tryAgain}
            </Button>
          ) : (
            <Link to={`/scan/new?type=${scan.source_type}`} className={buttonClasses('primary')}>
              <RotateCw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              {t.tryAgain}
            </Link>
          )}
          <Link to="/scan/new?type=paper" className={buttonClasses('soft')}>
            <ImageUp className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            {t.uploadInstead}
          </Link>
        </>
      }
    />
  );
}

/** status "checked" / "fixed": point to the report (and the fix); allow another review pass. */
export function ScanDoneView({ scan, onReview }: { scan: ScanDetail; onReview: () => void }) {
  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      aria-labelledby="done-title"
      className="flex flex-col items-center px-6 py-12 text-center"
    >
      <Orb size="lg" className="relative" />
      <h1 id="done-title" className="relative mt-5 text-[24px] font-medium leading-8 text-ink-1">
        {t.doneTitle}
      </h1>
      <p className="relative mt-1 max-w-md text-body text-ink-2">
        {scan.title}. {t.doneBody}
      </p>
      <div className="relative mt-6 flex flex-wrap items-center justify-center gap-2">
        {scan.report_id && (
          <Link to={`/reports/${enc(scan.report_id)}`} className={buttonClasses('primary', 'lg')}>
            <ListChecks className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            {t.openReport}
          </Link>
        )}
        {scan.fix_id && (
          <Link to={`/fixes/${enc(scan.fix_id)}`} className={buttonClasses('soft', 'lg')}>
            <Wand2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            {t.openFix}
          </Link>
        )}
        <Button
          variant="ghost"
          size="lg"
          onClick={onReview}
          icon={<FileCheck2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
        >
          {t.reviewAgain}
        </Button>
      </div>
    </GlassCard>
  );
}
