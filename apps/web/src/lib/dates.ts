const MS_PER_DAY = 86_400_000;

/** Parses "YYYY-MM-DD" (or the date part of an ISO timestamp) as a LOCAL calendar date. */
export function parseCalendarDate(value: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(value.trim());
  if (!m) return null;
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const date = new Date(y, mo - 1, d);
  if (date.getFullYear() !== y || date.getMonth() !== mo - 1 || date.getDate() !== d) return null;
  return date;
}

function startOfLocalDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

/**
 * Whole calendar days from `today` (local) until `target` ("YYYY-MM-DD").
 * 0 on the day itself, negative once it has passed. Null when the date is unreadable.
 */
export function daysUntil(target: string, today: Date = new Date()): number | null {
  const t = parseCalendarDate(target);
  if (!t) return null;
  // Math.round absorbs the 23/25-hour days around daylight-saving changes.
  return Math.round((t.getTime() - startOfLocalDay(today).getTime()) / MS_PER_DAY);
}

/** "2027-05-13" -> "13 May 2027" (formatted from the value; never hard-coded). */
export function formatLongDate(value: string): string {
  const d = parseCalendarDate(value);
  if (!d) return value;
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(d);
}

/** ISO timestamp -> "20 Dec 2026, 6:42 pm" in the viewer's time zone. */
export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(d);
}

/** ISO timestamp -> "20 Dec 2026". */
export function formatShortDate(iso: string): string {
  const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? parseCalendarDate(iso) : new Date(iso);
  if (!d || Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(d);
}
