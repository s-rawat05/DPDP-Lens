/** Which screen a scan shows, and helpers for the live progress log. */
import type { ScanEvent, ScanStatus, StepName } from '../../api/types';

export type ScanView = 'progress' | 'review' | 'done' | 'site' | 'error';

const RUNNING: ReadonlySet<ScanStatus> = new Set(['queued', 'scanning', 'classifying', 'checking']);

export function isRunning(status: ScanStatus | null | undefined): boolean {
  return status ? RUNNING.has(status) : false;
}

export function viewForStatus(status: ScanStatus): ScanView {
  if (RUNNING.has(status)) return 'progress';
  if (status === 'awaiting_review') return 'review';
  if (status === 'crawled') return 'site';
  if (status === 'error') return 'error';
  return 'done';
}

/**
 * The live stream replays every event from the start, so once it has sent anything it is the
 * complete list; before that the events stored on the scan are shown.
 */
export function pickEvents(live: readonly ScanEvent[], stored: readonly ScanEvent[]): ScanEvent[] {
  return [...(live.length > 0 ? live : stored)];
}

/** Latest message per step, for the captions under the stepper. */
export function latestMessages(events: readonly ScanEvent[]): Partial<Record<StepName, string>> {
  const out: Partial<Record<StepName, string>> = {};
  for (const ev of events) if (ev.message) out[ev.step] = ev.message;
  return out;
}

/** "14:25:39" in the viewer's time zone (log lines). */
export function formatLogTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(d);
}
