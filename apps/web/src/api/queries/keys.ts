/** Query keys, shared option types and helpers for the TanStack Query hooks. */
import type { QueryClient, UseQueryOptions } from '@tanstack/react-query';
import type { RequestStatus } from '../types';

export const enc = encodeURIComponent;

export const queryKeys = {
  health: ['health'] as const,
  system: ['system'] as const,
  me: ['me'] as const,
  dashboard: ['dashboard'] as const,
  scans: (limit?: number) => ['scans', { limit: limit ?? null }] as const,
  scansAll: ['scans'] as const,
  scan: (id: string) => ['scan', id] as const,
  reports: ['reports'] as const,
  report: (id: string) => ['report', id] as const,
  fix: (id: string) => ['fix', id] as const,
  fixesAll: ['fix'] as const,
  notices: ['notices'] as const,
  consents: ['consents'] as const,
  requests: (status?: RequestStatus) => ['requests', { status: status ?? null }] as const,
  requestsAll: ['requests'] as const,
  outbox: ['outbox'] as const,
  rules: ['rules'] as const,
  rulesMarkdown: ['rules', 'markdown'] as const,
  why: (ruleId: string) => ['why', ruleId] as const,
  clause: (id: string) => ['clause', id] as const,
  publicNotice: (orgSlug: string, noticeId: string) => ['publicNotice', orgSlug, noticeId] as const,
};

export type QueryOpts<T> = Omit<
  UseQueryOptions<T, Error, T, readonly unknown[]>,
  'queryKey' | 'queryFn'
>;

export function invalidate(qc: QueryClient, ...keys: (readonly unknown[])[]): Promise<void> {
  return Promise.all(keys.map((queryKey) => qc.invalidateQueries({ queryKey }))).then(
    () => undefined,
  );
}
