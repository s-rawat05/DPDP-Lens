import { useMemo } from 'react';
import { Radio, WifiOff } from 'lucide-react';
import type { ScanDetail, ScanEvent, ScanStatus } from '../../api/types';
import { deriveStepStates } from '../../lib/scanSteps';
import { progressText as t, scanStatusLabels, sourceTypeLabels, stepLabels } from '../../strings';
import { Badge, GlassCard, Orb, SectionLabel, Stepper } from '../../ui';
import { formatLogTime, latestMessages } from './scanView';

export interface ScanProgressProps {
  scan: ScanDetail;
  status: ScanStatus;
  events: ScanEvent[];
  /** The live stream dropped; the page polls instead. */
  lost: boolean;
}

/** 15.2: five-step glass stepper driven by the SSE stream, plus the live log. */
export function ScanProgress({ scan, status, events, lost }: ScanProgressProps) {
  const states = useMemo(() => deriveStepStates(status, events), [status, events]);
  const messages = useMemo(() => latestMessages(events), [events]);
  const subtitle = t.subtitle[status] ?? scanStatusLabels[status];

  return (
    <div className="flex flex-col gap-5">
      <GlassCard
        as="section"
        variant="strong"
        halftone
        aria-labelledby="progress-title"
        className="px-6 pb-9 pt-10 sm:px-10"
      >
        <div className="relative flex flex-col items-center text-center">
          <Orb size={84} breathing />
          <h1 id="progress-title" className="mt-6 text-[26px] font-medium leading-9 text-ink-1">
            {t.title}
          </h1>
          <p className="mt-1 text-body text-ink-2" aria-live="polite">
            {subtitle}
          </p>
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
            <Badge>{sourceTypeLabels[scan.source_type]}</Badge>
            {scan.title && scan.title !== sourceTypeLabels[scan.source_type] && (
              <Badge tone="neutral">{scan.title}</Badge>
            )}
          </div>
        </div>
        <Stepper
          states={states}
          messages={messages}
          label={t.stepperLabel}
          className="relative mx-auto mt-10 max-w-[880px]"
        />
      </GlassCard>

      <GlassCard as="section" variant="strong" aria-labelledby="log-title" className="px-6 py-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SectionLabel as="h2" id="log-title">
            {t.logTitle}
          </SectionLabel>
          {lost ? (
            <Badge
              tone="flag"
              icon={<WifiOff className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
            >
              {t.reconnecting}
            </Badge>
          ) : (
            <Badge
              tone="ok"
              icon={<Radio className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
            >
              {t.live}
            </Badge>
          )}
        </div>
        <ol className="mt-3 flex flex-col gap-1.5 font-mono text-[13px]" aria-live="polite">
          {events.length === 0 && <li className="text-ink-2">{t.logEmpty}</li>}
          {events.map((ev, i) => (
            <li key={`${ev.at}-${i}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
              <time dateTime={ev.at} className="text-ink-label">
                {formatLogTime(ev.at)}
              </time>
              <span className="w-[72px] font-sans text-[12px] font-medium uppercase tracking-[0.06em] text-ink-2">
                {stepLabels[ev.step]}
              </span>
              <span
                className={
                  ev.state === 'error'
                    ? 'font-sans text-fail-fg'
                    : ev.state === 'done'
                      ? 'font-sans text-ink-1'
                      : 'font-sans text-ink-2'
                }
              >
                {ev.message}
              </span>
            </li>
          ))}
        </ol>
        <p className="mt-4 text-[13px] text-ink-2">{t.leaveNote}</p>
      </GlassCard>
    </div>
  );
}
