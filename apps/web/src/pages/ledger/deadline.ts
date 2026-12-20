import type { RightsRequest } from '../../api/types';
import { ledgerText as t } from '../../strings';

export type DeadlineTone = 'ok' | 'soon' | 'overdue' | 'closed';

export interface DeadlineView {
  tone: DeadlineTone;
  /** Words shown next to the icon, e.g. "12 days left", "Overdue by 3 days". */
  label: string;
}

/** Same thresholds as the API: soon = due within 7 days (today included). */
export const SOON_DAYS = 7;

type DeadlineInput = Pick<RightsRequest, 'status' | 'days_left'> &
  Partial<Pick<RightsRequest, 'deadline_state'>>;

/**
 * Chip state for a rights request. The API's `deadline_state` decides the colour when present;
 * otherwise it is derived from `days_left` with the same thresholds. Words always come from
 * `days_left`, so the chip never relies on colour alone.
 */
export function deadlineView(req: DeadlineInput): DeadlineView {
  if (req.status === 'closed' || req.status === 'rejected' || req.deadline_state === 'closed') {
    return {
      tone: 'closed',
      label: req.status === 'rejected' ? t.deadline.rejected : t.deadline.closed,
    };
  }
  const days = req.days_left;
  const tone: DeadlineTone =
    req.deadline_state ?? (days < 0 ? 'overdue' : days <= SOON_DAYS ? 'soon' : 'ok');
  if (tone === 'overdue') return { tone, label: t.deadline.overdueBy(Math.max(1, -days)) };
  if (days <= 0) return { tone, label: t.deadline.dueToday };
  return { tone, label: t.deadline.daysLeft(days) };
}

type SortInput = Pick<RightsRequest, 'status' | 'due_at' | 'received_at'>;
const isClosed = (r: SortInput) => r.status === 'closed' || r.status === 'rejected';

/** Most urgent first: open requests by due date (overdue on top), then closed ones, newest first. */
export function sortByUrgency<T extends SortInput>(list: readonly T[]): T[] {
  return [...list].sort((a, b) => {
    const ca = isClosed(a);
    const cb = isClosed(b);
    if (ca !== cb) return ca ? 1 : -1;
    if (!ca) return Date.parse(a.due_at) - Date.parse(b.due_at);
    return Date.parse(b.received_at) - Date.parse(a.received_at);
  });
}
