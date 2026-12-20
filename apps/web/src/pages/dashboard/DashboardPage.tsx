import { useState, type ReactNode } from 'react';
import { useDashboard, useSystem } from '../../api/hooks';
import { errorMessage } from '../../api/client';
import type { SourceType } from '../../api/types';
import { displayName } from '../../lib/greeting';
import { useCurrentMe } from '../../layout/meContext';
import { TopbarSlot } from '../../layout/TopbarSlot';
import { common, dashboard as t } from '../../strings';
import {
  ArtTile,
  Button,
  ChipGroup,
  GlassCard,
  Skeleton,
  Stagger,
  type ChipOption,
} from '../../ui';
import { AskLensCard } from './AskLensCard';
import { CountdownCard } from './CountdownCard';
import { HeroCard } from './HeroCard';
import { LastScanPill } from './LastScanPill';

const MODES: ChipOption<SourceType>[] = (['google_form', 'website', 'paper'] as const).map(
  (value) => ({
    value,
    label: t.chips[value],
  }),
);

function Detail({ loading, children }: { loading: boolean; children: ReactNode }) {
  return loading ? <Skeleton className="mt-1.5 w-28" /> : <>{children}</>;
}

/** Dashboard (docs/SPEC.md 15.1): live data only, empty states when there is none. */
export default function DashboardPage() {
  const me = useCurrentMe();
  const system = useSystem();
  const dash = useDashboard();
  const [mode, setMode] = useState<SourceType>('google_form');
  const d = dash.data;
  const loading = dash.isPending;

  const requestsDetail = d
    ? [
        t.dueThisWeek(d.requests_due_this_week),
        d.overdue_requests > 0 ? t.overdue(d.overdue_requests) : null,
      ]
        .filter(Boolean)
        .join(', ')
    : '';
  const consentDetail = d
    ? d.consents_given + d.consents_withdrawn === 0
      ? t.noConsents
      : t.consentSummary(d.consents_given, d.consents_withdrawn)
    : '';

  return (
    <>
      <TopbarSlot>
        <ChipGroup label={t.inputChipsLabel} options={MODES} value={mode} onChange={setMode} />
      </TopbarSlot>

      <Stagger className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.06fr)]">
        <div className="flex min-w-0 flex-col gap-5">
          <ArtTile
            to="/scan/new"
            label={t.scanTile}
            detail={t.scanTileHint}
            palette="scan"
            className="h-[176px]"
          />
          <HeroCard name={displayName(me)} mode={mode} onModeChange={setMode} />
          <CountdownCard effectiveDate={system.data?.duties_effective_date} />
        </div>

        <div className="flex min-w-0 flex-col gap-5">
          <div>
            <h2 className="sr-only">{t.lastScan}</h2>
            {dash.isError ? (
              <GlassCard
                variant="strong"
                radius="tile"
                role="alert"
                className="flex flex-wrap items-center gap-3 px-5 py-3"
              >
                <p className="flex-1 text-body text-ink-1">
                  {t.loadError} <span className="text-ink-2">{errorMessage(dash.error)}</span>
                </p>
                <Button variant="soft" size="sm" onClick={() => void dash.refetch()}>
                  {common.retry}
                </Button>
              </GlassCard>
            ) : (
              <LastScanPill scan={d?.last_scan} loading={loading} />
            )}
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
            <ArtTile
              to="/ledger?tab=requests"
              label={t.requestsTile}
              detail={<Detail loading={loading}>{requestsDetail}</Detail>}
              palette="requests"
              className="h-[228px]"
            />
            <ArtTile
              to="/ledger?tab=consents"
              label={t.consentTile}
              detail={<Detail loading={loading}>{consentDetail}</Detail>}
              palette="consent"
              className="h-[228px]"
            />
          </div>

          <AskLensCard className="flex-1" />
        </div>
      </Stagger>
    </>
  );
}
