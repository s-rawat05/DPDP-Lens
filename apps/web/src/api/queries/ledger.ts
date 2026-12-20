import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, withQuery } from '../client';
import type {
  AskAnswer,
  Clause,
  ConsentRecord,
  OutboxEmail,
  PatchRequestBody,
  PublicActionResult,
  PublicNotice,
  RequestStatus,
  RequestType,
  RightsRequest,
  RulesIndex,
  WhyResponse,
} from '../types';
import { enc, invalidate, queryKeys, type QueryOpts } from './keys';

// ---------- ledger ----------
export const useConsents = (opts?: QueryOpts<ConsentRecord[]>) =>
  useQuery({
    queryKey: queryKeys.consents,
    queryFn: () => api.get<ConsentRecord[]>('/api/consents'),
    ...opts,
  });

export const useRequests = (status?: RequestStatus, opts?: QueryOpts<RightsRequest[]>) =>
  useQuery({
    queryKey: queryKeys.requests(status),
    queryFn: () => api.get<RightsRequest[]>(withQuery('/api/requests', { status })),
    ...opts,
  });

export function usePatchRequest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: PatchRequestBody }) =>
      api.patch<RightsRequest>(`/api/requests/${enc(id)}`, body),
    onSuccess: () => invalidate(qc, queryKeys.requestsAll, queryKeys.dashboard, queryKeys.outbox),
  });
}

export const useOutbox = (opts?: QueryOpts<OutboxEmail[]>) =>
  useQuery({
    queryKey: queryKeys.outbox,
    queryFn: () => api.get<OutboxEmail[]>('/api/outbox'),
    ...opts,
  });

export function useRunReminders() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<{ sent: number }>('/api/reminders/run'),
    onSuccess: () => invalidate(qc, queryKeys.outbox, queryKeys.requestsAll),
  });
}

// ---------- rules / clauses / ask ----------
export const useRules = (opts?: QueryOpts<RulesIndex>) =>
  useQuery({
    queryKey: queryKeys.rules,
    queryFn: () => api.get<RulesIndex>('/api/rules'),
    staleTime: 10 * 60_000,
    ...opts,
  });

/** RULES.md text (GET /api/rules/export.md). For a download link use fileUrls.rulesExportMd(). */
export const useRulesMarkdown = (opts?: QueryOpts<string>) =>
  useQuery({
    queryKey: queryKeys.rulesMarkdown,
    queryFn: () =>
      api.get<string>('/api/rules/export.md', { headers: { Accept: 'text/markdown' } }),
    staleTime: 10 * 60_000,
    ...opts,
  });

export const useWhy = (ruleId: string | undefined, opts?: QueryOpts<WhyResponse>) =>
  useQuery({
    queryKey: queryKeys.why(ruleId ?? ''),
    queryFn: () => api.get<WhyResponse>(`/api/why/${enc(ruleId ?? '')}`),
    enabled: Boolean(ruleId),
    staleTime: 10 * 60_000,
    ...opts,
  });

export const useClause = (id: string | undefined, opts?: QueryOpts<Clause>) =>
  useQuery({
    queryKey: queryKeys.clause(id ?? ''),
    queryFn: () => api.get<Clause>(`/api/clauses/${enc(id ?? '')}`),
    enabled: Boolean(id),
    staleTime: 10 * 60_000,
    ...opts,
  });

export const useAsk = () =>
  useMutation({ mutationFn: (question: string) => api.post<AskAnswer>('/api/ask', { question }) });

// ---------- public notice pages (no auth) ----------
const publicBase = (orgSlug: string, noticeId: string) => `/p/${enc(orgSlug)}/n/${enc(noticeId)}`;

export const usePublicNotice = (
  orgSlug: string | undefined,
  noticeId: string | undefined,
  opts?: QueryOpts<PublicNotice>,
) =>
  useQuery({
    queryKey: queryKeys.publicNotice(orgSlug ?? '', noticeId ?? ''),
    queryFn: () =>
      api.get<PublicNotice>(publicBase(orgSlug ?? '', noticeId ?? ''), { skipAuthRedirect: true }),
    enabled: Boolean(orgSlug && noticeId),
    ...opts,
  });

export function usePublicConsent(orgSlug: string, noticeId: string) {
  return useMutation({
    mutationFn: (body: { email: string }) =>
      api.post<PublicActionResult>(`${publicBase(orgSlug, noticeId)}/consent`, body, {
        skipAuthRedirect: true,
      }),
  });
}

export function usePublicWithdraw(orgSlug: string, noticeId: string) {
  return useMutation({
    mutationFn: (body: { email: string }) =>
      api.post<PublicActionResult>(`${publicBase(orgSlug, noticeId)}/withdraw`, body, {
        skipAuthRedirect: true,
      }),
  });
}

export function usePublicRequest(orgSlug: string, noticeId: string) {
  return useMutation({
    mutationFn: (body: { type: RequestType; contact: string; details: string }) =>
      api.post<PublicActionResult>(`${publicBase(orgSlug, noticeId)}/request`, body, {
        skipAuthRedirect: true,
      }),
  });
}
