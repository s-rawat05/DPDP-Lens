import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Download, FileCheck2, RotateCw, Wand2 } from 'lucide-react';
import { errorMessage, fileUrls } from '../../api/client';
import { useRescan, useSetMonitor } from '../../api/hooks';
import type { Report } from '../../api/types';
import { reportText as t } from '../../strings';
import { Button, buttonClasses, GlassCard, SectionLabel, Toggle, useToast } from '../../ui';

const enc = encodeURIComponent;

/** Fix form, Download notice, Re-scan and the Monitor toggle. */
export function ReportActions({ report, onFix }: { report: Report; onFix: () => void }) {
  const navigate = useNavigate();
  const toast = useToast();
  const rescan = useRescan();
  const monitor = useSetMonitor();
  const [monitorOn, setMonitorOn] = useState(report.monitor_enabled);
  const paper = report.source_type === 'paper';

  const onMonitor = (enabled: boolean) => {
    setMonitorOn(enabled);
    monitor.mutate(
      { formId: report.form_id, enabled },
      {
        onSuccess: (r) => {
          setMonitorOn(r.enabled);
          toast.show(r.enabled ? t.monitorOn : t.monitorOff, 'success');
        },
        onError: (err) => {
          setMonitorOn(!enabled);
          toast.show(errorMessage(err), 'error');
        },
      },
    );
  };

  const onRescan = () =>
    rescan.mutate(report.scan_id, {
      onSuccess: (r) => navigate(`/scans/${enc(r.scan_id)}`),
      onError: (err) => toast.show(errorMessage(err), 'error'),
    });

  return (
    <GlassCard
      as="section"
      variant="strong"
      aria-labelledby="actions-title"
      className="flex flex-col gap-3 px-6 py-6"
    >
      <SectionLabel as="h2" id="actions-title">
        {t.actionsTitle}
      </SectionLabel>
      <Button
        size="lg"
        onClick={onFix}
        icon={<Wand2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
      >
        {t.fixForm}
      </Button>
      {report.fix_id && (
        <Link to={`/fixes/${enc(report.fix_id)}`} className={buttonClasses('soft', 'md')}>
          <FileCheck2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          {t.openFix}
        </Link>
      )}
      {report.fix_id ? (
        <a
          href={fileUrls.notice(report.fix_id, { format: 'pdf' })}
          download
          className={buttonClasses('soft', 'md')}
        >
          <Download className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          {t.downloadNotice}
        </a>
      ) : (
        <div>
          <Button
            variant="soft"
            disabled
            className="w-full"
            aria-describedby="download-hint"
            icon={<Download className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
          >
            {t.downloadNotice}
          </Button>
          <p id="download-hint" className="mt-1 text-center text-[12px] text-ink-2">
            {t.downloadNoticeHint}
          </p>
        </div>
      )}
      <div>
        <Button
          variant="ghost"
          className="w-full"
          onClick={onRescan}
          loading={rescan.isPending}
          disabled={paper}
          aria-describedby={paper ? 'rescan-hint' : undefined}
          icon={<RotateCw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
        >
          {t.rescan}
        </Button>
        {paper && (
          <p id="rescan-hint" className="mt-1 text-center text-[12px] text-ink-2">
            {t.rescanPaper}
          </p>
        )}
      </div>
      <div className="mt-1 border-t border-white/70 pt-4">
        <Toggle
          checked={monitorOn}
          onChange={onMonitor}
          disabled={monitor.isPending || paper}
          label={t.monitor}
          description={paper ? t.monitorPaper : t.monitorHint}
        />
      </div>
    </GlassCard>
  );
}
