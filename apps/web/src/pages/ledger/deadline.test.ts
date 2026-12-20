import { describe, expect, it } from 'vitest';
import { deadlineView, sortByUrgency } from './deadline';

describe('deadlineView', () => {
  it('is green with days left when the due date is more than a week away', () => {
    expect(deadlineView({ status: 'open', days_left: 12, deadline_state: 'ok' })).toEqual({
      tone: 'ok',
      label: '12 days left',
    });
  });

  it('turns amber within 7 days and says "Due today" on the day', () => {
    expect(deadlineView({ status: 'in_progress', days_left: 7, deadline_state: 'soon' })).toEqual({
      tone: 'soon',
      label: '7 days left',
    });
    expect(deadlineView({ status: 'open', days_left: 1, deadline_state: 'soon' }).label).toBe(
      '1 day left',
    );
    expect(deadlineView({ status: 'open', days_left: 0, deadline_state: 'soon' })).toEqual({
      tone: 'soon',
      label: 'Due today',
    });
  });

  it('turns red once overdue and counts the days', () => {
    expect(deadlineView({ status: 'open', days_left: -3, deadline_state: 'overdue' })).toEqual({
      tone: 'overdue',
      label: 'Overdue by 3 days',
    });
    expect(deadlineView({ status: 'open', days_left: -1, deadline_state: 'overdue' }).label).toBe(
      'Overdue by 1 day',
    );
  });

  it('is grey for closed and rejected requests, even when the date has passed', () => {
    expect(deadlineView({ status: 'closed', days_left: -9, deadline_state: 'closed' })).toEqual({
      tone: 'closed',
      label: 'Closed',
    });
    expect(deadlineView({ status: 'rejected', days_left: 30, deadline_state: 'closed' })).toEqual({
      tone: 'closed',
      label: 'Rejected',
    });
  });

  it('derives the state from days_left when the API state is missing', () => {
    expect(deadlineView({ status: 'open', days_left: 8 }).tone).toBe('ok');
    expect(deadlineView({ status: 'open', days_left: 7 }).tone).toBe('soon');
    expect(deadlineView({ status: 'open', days_left: -1 }).tone).toBe('overdue');
  });

  it('follows the API colour at the edges but keeps honest words', () => {
    // Server already says overdue while the local day count is 0: never "Overdue by 0 days".
    expect(deadlineView({ status: 'open', days_left: 0, deadline_state: 'overdue' }).label).toBe(
      'Overdue by 1 day',
    );
  });
});

describe('sortByUrgency', () => {
  it('puts overdue and soon-due requests first and closed ones last', () => {
    const r = (ref: string, status: 'open' | 'closed', due: string, received = '2026-12-01') => ({
      reference: ref,
      status,
      due_at: `${due}T10:00:00Z`,
      received_at: `${received}T10:00:00Z`,
    });
    const sorted = sortByUrgency([
      r('later', 'open', '2027-03-20'),
      r('closed-old', 'closed', '2026-12-01', '2026-09-01'),
      r('overdue', 'open', '2026-12-17'),
      r('closed-new', 'closed', '2027-03-01', '2026-12-10'),
      r('soon', 'open', '2026-12-24'),
    ]);
    expect(sorted.map((x) => x.reference)).toEqual([
      'overdue',
      'soon',
      'later',
      'closed-new',
      'closed-old',
    ]);
  });
});
