import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ChevronLeft } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useReport } from '../../api/hooks';
import { TopbarSlot } from '../../layout/TopbarSlot';
import { reportText as t, scanFlow } from '../../strings';
import { ErrorState, LoadingState, pillClasses, Stagger } from '../../ui';
import { FieldTable } from './FieldTable';
import { FixDialog } from './FixDialog';
import { FormGroups, NotesCard } from './FormGroups';
import { ReportActions } from './ReportActions';
import { ReportHeader } from './ReportHeader';
import { unclearFindings } from './reportLogic';
import { ScoreCard } from './ScoreCard';
import { WhyDrawer } from './WhyDrawer';

/** /reports/:id (docs/SPEC.md 15.4). */
export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const report = useReport(id);
  const [why, setWhy] = useState<{ ruleId: string | null; open: boolean }>({
    ruleId: null,
    open: false,
  });
  const [fixOpen, setFixOpen] = useState(false);
  const unclear = useMemo(() => (report.data ? unclearFindings(report.data) : []), [report.data]);
  const openWhy = (ruleId: string) => setWhy({ ruleId, open: true });

  const back = (
    <TopbarSlot>
      <Link to="/reports" className={pillClasses(false)}>
        <ChevronLeft className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
        {scanFlow.backToReports}
      </Link>
    </TopbarSlot>
  );

  if (report.isPending) return <LoadingState />;
  if (report.isError) {
    return (
      <>
        {back}
        <ErrorState
          title={t.loadError}
          body={errorMessage(report.error)}
          onRetry={() => void report.refetch()}
        />
      </>
    );
  }

  const r = report.data;
  return (
    <>
      {back}
      <Stagger className="flex flex-col gap-5">
        <ReportHeader report={r} />
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          <ScoreCard report={r} />
          <ReportActions report={r} onFix={() => setFixOpen(true)} />
        </div>
        <FieldTable rows={r.field_rows} onWhy={openWhy} />
        <FormGroups groups={r.form_groups} onWhy={openWhy} />
        <NotesCard notes={r.notes} unclear={unclear} scanId={r.scan_id} onWhy={openWhy} />
      </Stagger>
      <WhyDrawer
        ruleId={why.ruleId}
        open={why.open}
        onClose={() => setWhy((w) => ({ ...w, open: false }))}
      />
      <FixDialog report={r} open={fixOpen} onClose={() => setFixOpen(false)} />
    </>
  );
}
