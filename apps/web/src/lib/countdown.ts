import { dashboard as t } from '../strings';
import { daysUntil, formatLongDate } from './dates';

export interface Countdown {
  /** Whole days left; 0 on the day, negative after; null if the date is unreadable. */
  days: number | null;
  /** The emphasised part, e.g. "144 days" (empty once the date has passed). */
  big: string;
  /** The rest of the sentence, e.g. "until DPDP duties apply (13 May 2027)". */
  line: string;
}

/** Countdown to the DPDP duties date, from the API value and the viewer's local date. */
export function countdownText(effectiveDate: string, today: Date = new Date()): Countdown {
  const days = daysUntil(effectiveDate, today);
  const date = formatLongDate(effectiveDate);
  if (days === null) return { days: null, big: '', line: date };
  if (days > 0) return { days, big: t.countdownDays(days), line: t.countdownUntil(date) };
  if (days === 0) return { days, big: '', line: t.countdownToday(date) };
  return { days, big: '', line: t.countdownPassed(date) };
}
