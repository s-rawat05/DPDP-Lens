import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../client';
import type {
  Fix,
  FixBody,
  MonitorRunResult,
  NoticeSummary,
  PublishResult,
  Report,
  ReportSummary,
} from '../types';
import { enc, invalidate, queryKeys, type QueryOpts } from './keys';

// ---------- reports / fixes / notices ----------
export const useReports = (opts?: QueryOpts<ReportSummary[]>) =>
  useQuery({
    queryKey: queryKeys.reports,
    queryFn: () => api.get<ReportSummary[]>('/api/reports'),
    ...opts,
  });

export const useReport = (id: string | undefined, opts?: QueryOpts<Report>) =>
  useQuery({
    queryKey: queryKeys.report(id ?? ''),
    queryFn: () => api.get<Report>(`/api/reports/${enc(id ?? '')}`),
    enabled: Boolean(id),
    ...opts,
  });

export function useCreateFix(reportId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: FixBody = {}) => api.post<Fix>(`/api/reports/${enc(reportId)}/fix`, body),
    onSuccess: (fix) => {
      qc.setQueryData(queryKeys.fix(fix.id), fix);
      void invalidate(
        qc,
        queryKeys.report(reportId),
        queryKeys.scan(fix.scan_id),
        queryKeys.notices,
      );
    },
  });
}

export const useFix = (id: string | undefined, opts?: QueryOpts<Fix>) =>
  useQuery({
    queryKey: queryKeys.fix(id ?? ''),
    queryFn: () => api.get<Fix>(`/api/fixes/${enc(id ?? '')}`),
    enabled: Boolean(id),
    ...opts,
  });

export function usePublishNotice() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (noticeId: string) =>
      api.post<PublishResult>(`/api/notices/${enc(noticeId)}/publish`),
    onSuccess: () => invalidate(qc, queryKeys.notices, queryKeys.fixesAll),
  });
}

export const useNotices = (opts?: QueryOpts<NoticeSummary[]>) =>
  useQuery({
    queryKey: queryKeys.notices,
    queryFn: () => api.get<NoticeSummary[]>('/api/notices'),
    ...opts,
  });

// ---------- monitors ----------
export function useSetMonitor() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ formId, enabled }: { formId: string; enabled: boolean }) =>
      api.post<{ form_id: string; enabled: boolean }>(`/api/forms/${enc(formId)}/monitor`, {
        enabled,
      }),
    onSuccess: () => invalidate(qc, queryKeys.reports, ['report'], ['scan'], queryKeys.dashboard),
  });
}

export function useRunMonitors() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<MonitorRunResult>('/api/monitors/run'),
    onSuccess: () => invalidate(qc, queryKeys.scansAll, queryKeys.reports, queryKeys.dashboard),
  });
}
