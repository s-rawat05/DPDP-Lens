import type { Me } from '../api/types';
import { dashboard } from '../strings';

export type DayPart = 'morning' | 'afternoon' | 'evening';

/** 05:00-11:59 morning, 12:00-16:59 afternoon, otherwise evening (local time). */
export function dayPart(hour: number): DayPart {
  if (hour >= 5 && hour < 12) return 'morning';
  if (hour >= 12 && hour < 17) return 'afternoon';
  return 'evening';
}

export function greetingForHour(hour: number): string {
  return dashboard.greeting[dayPart(hour)];
}

/**
 * Name to greet: the organisation's contact person (first name), otherwise the first part of
 * the email's local part ("asha.verma@x.in" -> "Asha").
 */
export function displayName(me: Pick<Me, 'user' | 'org'> | null | undefined): string {
  if (!me) return '';
  const contact = me.org.contact_name.trim();
  if (contact) return contact.split(/\s+/)[0];
  const local = me.user.email.split('@')[0] ?? '';
  const first = local.split(/[._+-]+/).find((p) => p.length > 0) ?? local;
  if (!first) return '';
  return first.charAt(0).toUpperCase() + first.slice(1);
}
