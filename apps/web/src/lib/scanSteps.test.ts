import { describe, expect, it } from 'vitest';
import { deriveStepStates, focusStepIndex, stepsFromStatus } from './scanSteps';

describe('scan steps', () => {
  it('maps statuses to step states', () => {
    expect(stepsFromStatus('classifying')).toMatchObject({
      scan: 'done',
      classify: 'active',
      check: 'pending',
    });
    expect(stepsFromStatus('awaiting_review').classify).toBe('waiting');
    expect(stepsFromStatus('checked')).toMatchObject({ check: 'done', fix: 'waiting' });
  });
  it('lets events override the status', () => {
    const s = deriveStepStates('scanning', [
      { step: 'scan', state: 'done', message: 'Found 6 fields', at: '2026-12-20T10:00:00Z' },
      { step: 'classify', state: 'active', message: '', at: '2026-12-20T10:00:01Z' },
    ]);
    expect(s).toMatchObject({ scan: 'done', classify: 'active' });
  });
  it('puts the orb on the live step', () => {
    expect(focusStepIndex(stepsFromStatus('checking'))).toBe(2);
    expect(focusStepIndex(stepsFromStatus('fixed'))).toBe(4);
    expect(focusStepIndex(stepsFromStatus('queued'))).toBe(0);
  });
});
