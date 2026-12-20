import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ChevronLeft } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useScan, useScanEvents } from '../../api/hooks';
import { TopbarSlot } from '../../layout/TopbarSlot';
import { nav, scanStateText as t } from '../../strings';
import { ErrorState, LoadingState, pillClasses } from '../../ui';
import { ReviewView } from './review/ReviewView';
import { ScanDoneView, ScanErrorView } from './ScanOutcomes';
import { ScanProgress } from './ScanProgress';
import { isRunning, pickEvents, viewForStatus } from './scanView';
import { SiteView } from './SiteView';

const POLL_MS = 3000;

/** /scans/:id: progress while running, then review, site view, error or "checked". */
export default function ScanPage() {
  const { id } = useParams<{ id: string }>();
  const [poll, setPoll] = useState(false);
  const scan = useScan(id, { refetchInterval: poll ? POLL_MS : false });
  const running = isRunning(scan.data?.status);
  const live = useScanEvents(id, running);
  // Scan id the user chose to review again (so it resets when the route changes).
  const [reviewAgainId, setReviewAgainId] = useState<string | null>(null);

  // The SSE stream dropped before the end: fall back to polling the scan.
  useEffect(() => setPoll(running && live.lost), [running, live.lost]);

  const back = (
    <TopbarSlot>
      <Link to="/reports" className={pillClasses(false)}>
        <ChevronLeft className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
        {nav.reports}
      </Link>
    </TopbarSlot>
  );

  if (scan.isPending) return <LoadingState />;
  if (scan.isError) {
    return (
      <ErrorState
        title={t.loadError}
        body={errorMessage(scan.error)}
        onRetry={() => void scan.refetch()}
      />
    );
  }

  const data = scan.data;
  const status = running ? (live.status ?? data.status) : data.status;
  const view = viewForStatus(data.status);
  // One ReviewView position, so a second review pass keeps its state when the status flips back.
  const reviewAgain = reviewAgainId === data.id;
  const showReview = view === 'review' || (view === 'done' && reviewAgain);

  return (
    <>
      {back}
      {view === 'progress' && (
        <ScanProgress
          scan={data}
          status={status}
          events={pickEvents(live.events, data.events)}
          lost={live.lost}
        />
      )}
      {showReview && <ReviewView key={data.id} scan={data} />}
      {view === 'done' && !reviewAgain && (
        <ScanDoneView scan={data} onReview={() => setReviewAgainId(data.id)} />
      )}
      {view === 'site' && <SiteView scan={data} />}
      {view === 'error' && <ScanErrorView scan={data} />}
    </>
  );
}
