import { ExternalLink, FileSearch, Globe, ImageIcon } from 'lucide-react';
import type { Report } from '../../api/types';
import { formatDateTime } from '../../lib/dates';
import { safeHref } from '../../lib/safeUrl';
import { reportText as t, scanLabels, sourceTypeLabels } from '../../strings';
import { Badge, GlassCard, SampleBadge } from '../../ui';

const SOURCE_ICON = { google_form: FileSearch, website: Globe, paper: ImageIcon } as const;

/** Header pill: form name, source badge, scan time, rules version, purpose, Sample badge. */
export function ReportHeader({ report }: { report: Report }) {
  const Icon = SOURCE_ICON[report.source_type];
  const url = safeHref(report.source_url);
  return (
    <GlassCard
      as="section"
      variant="strong"
      radius="pill"
      className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5 pl-2.5 pr-6"
    >
      <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-orb-coral to-orb-pink text-white shadow-pill">
        <Icon className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-[18px] font-medium leading-7 text-ink-1">
          {report.form_title}
        </h1>
        <p className="flex flex-wrap items-center gap-x-2 text-[12px] text-ink-2">
          <time dateTime={report.created_at}>{t.scannedAt(formatDateTime(report.created_at))}</time>
          <span aria-hidden="true">·</span>
          <span>{t.purpose(scanLabels.purpose[report.purpose] ?? report.purpose)}</span>
          {url && (
            <>
              <span aria-hidden="true">·</span>
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer nofollow"
                className="inline-flex items-center gap-1 underline decoration-[color:var(--hairline)] underline-offset-2 hover:text-ink-1"
              >
                {t.sourceLink}
                <ExternalLink className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
              </a>
            </>
          )}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge>{sourceTypeLabels[report.source_type]}</Badge>
        <Badge title={report.rules_version}>{t.rulesVersion(report.rules_version)}</Badge>
        {report.sample && <SampleBadge />}
      </div>
    </GlassCard>
  );
}
