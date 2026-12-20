import type { ScanEvent, ScanStatus, StepName, StepState } from '../api/types';

export const STEP_ORDER: StepName[] = ['scan', 'classify', 'check', 'fix', 'prove'];

export const TERMINAL_STATUSES: ReadonlySet<ScanStatus> = new Set([
  'awaiting_review',
  'checked',
  'crawled',
  'error',
]);

/** Fallback step states when no events have arrived yet, from the scan status alone. */
export function stepsFromStatus(status: ScanStatus): Record<StepName, StepState> {
  const s: Record<StepName, StepState> = {
    scan: 'pending',
    classify: 'pending',
    check: 'pending',
    fix: 'pending',
    prove: 'pending',
  };
  switch (status) {
    case 'queued':
      break;
    case 'scanning':
      s.scan = 'active';
      break;
    case 'classifying':
      s.scan = 'done';
      s.classify = 'active';
      break;
    case 'awaiting_review':
      s.scan = 'done';
      s.classify = 'waiting';
      break;
    case 'crawled':
      s.scan = 'done';
      break;
    case 'checking':
      s.scan = s.classify = 'done';
      s.check = 'active';
      break;
    case 'checked':
      s.scan = s.classify = s.check = 'done';
      s.fix = 'waiting';
      break;
    case 'fixed':
      s.scan = s.classify = s.check = s.fix = 'done';
      s.prove = 'waiting';
      break;
    case 'error':
      s.scan = 'error';
      break;
  }
  return s;
}

/** Step states from the status, overridden by the latest event per step (events in time order). */
export function deriveStepStates(
  status: ScanStatus,
  events: readonly ScanEvent[] = [],
): Record<StepName, StepState> {
  const states = stepsFromStatus(status);
  for (const ev of events) {
    if (STEP_ORDER.includes(ev.step)) states[ev.step] = ev.state;
  }
  return states;
}

/** Index of the step the orb should sit on: first active/waiting/error step, else the last done. */
export function focusStepIndex(states: Record<StepName, StepState>): number {
  const live = STEP_ORDER.findIndex((n) => ['active', 'waiting', 'error'].includes(states[n]));
  if (live >= 0) return live;
  let lastDone = 0;
  STEP_ORDER.forEach((n, i) => {
    if (states[n] === 'done') lastDone = i;
  });
  return lastDone;
}
