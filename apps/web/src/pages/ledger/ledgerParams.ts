import type { RequestStatus } from '../../api/types';
import { ledgerText as t, requestStatusLabels } from '../../strings';
import type { ChipOption } from '../../ui';

export type LedgerTab = 'requests' | 'consents' | 'inbox';
export type StatusFilter = 'all' | RequestStatus;

export const TABS: LedgerTab[] = ['requests', 'consents', 'inbox'];

export const STATUS_FILTERS: ChipOption<StatusFilter>[] = [
  { value: 'all', label: t.filterAll },
  ...(Object.keys(requestStatusLabels) as RequestStatus[]).map((value) => ({
    value,
    label: requestStatusLabels[value],
  })),
];

/** ?tab= value, falling back to the Requests tab. */
export function parseTab(v: string | null): LedgerTab {
  return TABS.find((tab) => tab === v) ?? 'requests';
}

/** ?status= value, falling back to all statuses. */
export function parseStatus(v: string | null): StatusFilter {
  return STATUS_FILTERS.find((f) => f.value === v)?.value ?? 'all';
}
