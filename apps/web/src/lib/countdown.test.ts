import { describe, expect, it } from 'vitest';
import { countdownText } from './countdown';
import { daysUntil, formatLongDate, parseCalendarDate } from './dates';

describe('daysUntil', () => {
  it('counts whole local calendar days', () => {
    expect(daysUntil('2027-05-13', new Date(2026, 11, 20, 9, 30))).toBe(144);
    expect(daysUntil('2027-05-13', new Date(2026, 11, 20, 23, 59))).toBe(144);
    expect(daysUntil('2027-05-13', new Date(2027, 4, 12, 0, 1))).toBe(1);
  });
  it('is 0 on the day and negative afterwards', () => {
    expect(daysUntil('2027-05-13', new Date(2027, 4, 13, 18))).toBe(0);
    expect(daysUntil('2027-05-13', new Date(2027, 4, 20))).toBe(-7);
  });
  it('handles leap years', () => {
    expect(daysUntil('2028-03-01', new Date(2028, 1, 28))).toBe(2);
  });
  it('returns null for unreadable dates', () => {
    expect(daysUntil('soon', new Date())).toBeNull();
    expect(parseCalendarDate('2027-02-30')).toBeNull();
  });
});

describe('countdownText', () => {
  it('formats the date from the API value', () => {
    expect(formatLongDate('2027-05-13')).toBe('13 May 2027');
    expect(formatLongDate('2030-01-02')).toBe('2 January 2030');
  });
  it('builds the sentence before, on and after the date', () => {
    expect(countdownText('2027-05-13', new Date(2026, 11, 20))).toEqual({
      days: 144,
      big: '144 days',
      line: 'until DPDP duties apply (13 May 2027)',
    });
    expect(countdownText('2027-05-13', new Date(2027, 4, 12)).big).toBe('1 day');
    expect(countdownText('2027-05-13', new Date(2027, 4, 13)).line).toBe(
      'DPDP duties apply from today (13 May 2027)',
    );
    expect(countdownText('2027-05-13', new Date(2027, 5, 1))).toMatchObject({
      big: '',
      line: 'DPDP duties have applied since 13 May 2027',
    });
  });
});
