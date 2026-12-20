import { Link, useNavigate } from 'react-router-dom';
import { RotateCw } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useRescan } from '../../api/hooks';
import type { Dashboard } from '../../api/types';
import { artSwatch } from '../../ui/artPalettes';
import { dashboard as t, scanStatusLabels, sourceTypeLabels } from '../../strings';
import { Button, GlassCard, Skeleton, useToast } from '../../ui';

type LastScan = NonNullable<Dashboard['last_scan']>;

function Thumb() {
  return (
    <span
      className="h-12 w-12 shrink-0 rounded-full border-2 border-white shadow-pill"
      style={{ background: artSwatch('scan') }}
      aria-hidden="true"
    />
  );
}

/** "Now playing"-style pill for the latest scan, with a round re-scan button. */
export function LastScanPill({
  scan,
  loading,
}: {
  scan: LastScan | null | undefined;
  loading?: boolean;
}) {
  const navigate = useNavigate();
  const rescan = useRescan();
  const toast = useToast();

  if (loading) {
    return (
      <GlassCard
        variant="strong"
        radius="pill"
        className="flex h-[68px] items-center gap-3 px-2.5"
        aria-busy="true"
      >
        <Skeleton shape="circle" className="h-12 w-12" />
        <span className="flex flex-1 flex-col gap-2">
          <Skeleton className="w-2/3" />
          <Skeleton className="w-1/3" />
        </span>
      </GlassCard>
    );
  }

  if (!scan) {
    return (
      <GlassCard
        variant="strong"
        radius="pill"
        className="flex h-[68px] items-center gap-3 pl-2.5 pr-6"
      >
        <Thumb />
        <span className="flex min-w-0 flex-col">
          <span className="text-[15px] font-medium text-ink-1">{t.noScans}</span>
          <span className="text-[13px] text-ink-2">{t.noScansHint}</span>
        </span>
      </GlassCard>
    );
  }

  const target = scan.report_id
    ? `/reports/${encodeURIComponent(scan.report_id)}`
    : `/scans/${encodeURIComponent(scan.scan_id)}`;
  const outcome = scan.score !== null ? t.scoreSuffix(scan.score) : scanStatusLabels[scan.status];

  const onRescan = () =>
    rescan.mutate(scan.scan_id, {
      onSuccess: (r) => navigate(`/scans/${encodeURIComponent(r.scan_id)}`),
      onError: (err) => toast.show(errorMessage(err), 'error'),
    });

  return (
    <GlassCard
      variant="strong"
      radius="pill"
      lift
      className="flex h-[68px] items-center gap-3 px-2.5"
    >
      <Link
        to={target}
        className="flex min-w-0 flex-1 items-center gap-3 rounded-pill"
        aria-label={`${t.openLastScan}: ${scan.form_title}, ${sourceTypeLabels[scan.source_type]}, ${outcome}`}
      >
        <Thumb />
        <span className="flex min-w-0 flex-col">
          <span className="truncate text-[15px] font-medium text-ink-1">{scan.form_title}</span>
          <span className="flex items-center gap-2 text-[13px] text-ink-2">
            <span>{sourceTypeLabels[scan.source_type]}</span>
            <span className="h-1 w-1 rounded-full bg-ink-label" aria-hidden="true" />
            <span className={scan.score !== null ? 'font-medium text-ink-1' : undefined}>
              {outcome}
            </span>
          </span>
        </span>
      </Link>
      <Button
        variant="round"
        size="lg"
        onClick={onRescan}
        loading={rescan.isPending}
        aria-label={t.rescan}
        title={t.rescan}
        icon={
          rescan.isPending ? undefined : (
            <RotateCw className="h-[18px] w-[18px]" strokeWidth={2} aria-hidden="true" />
          )
        }
      />
    </GlassCard>
  );
}
