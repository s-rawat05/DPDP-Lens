import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, subscribeScanEvents, withQuery, type ScanStatusEvent } from '../client';
import type {
  CreateScanBody,
  CreateScanResult,
  Dashboard,
  PatchFieldBody,
  PatchScanBody,
  Purpose,
  ScanDetail,
  ScanEvent,
  ScanStatus,
  ScanSummary,
} from '../types';
import { enc, invalidate, queryKeys, type QueryOpts } from './keys';

// ---------- dashboard / scans ----------
export const useDashboard = (opts?: QueryOpts<Dashboard>) =>
  useQuery({
    queryKey: queryKeys.dashboard,
    queryFn: () => api.get<Dashboard>('/api/dashboard'),
    ...opts,
  });

export const useScans = (limit?: number, opts?: QueryOpts<ScanSummary[]>) =>
  useQuery({
    queryKey: queryKeys.scans(limit),
    queryFn: () => api.get<ScanSummary[]>(withQuery('/api/scans', { limit })),
    ...opts,
  });

export const useScan = (id: string | undefined, opts?: QueryOpts<ScanDetail>) =>
  useQuery({
    queryKey: queryKeys.scan(id ?? ''),
    queryFn: () => api.get<ScanDetail>(`/api/scans/${enc(id ?? '')}`),
    enabled: Boolean(id),
    ...opts,
  });

export function useCreateScan() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateScanBody) => api.post<CreateScanResult>('/api/scans', body),
    onSuccess: () => invalidate(qc, queryKeys.scansAll, queryKeys.dashboard),
  });
}

export function useUploadPaperScan() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ file, purpose }: { file: File; purpose?: Purpose }) => {
      const form = new FormData();
      form.set('source_type', 'paper');
      form.set('file', file, file.name);
      if (purpose) form.set('purpose', purpose);
      return api.upload<CreateScanResult>('/api/scans', form);
    },
    onSuccess: () => invalidate(qc, queryKeys.scansAll, queryKeys.dashboard),
  });
}

export function usePatchScan(scanId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: PatchScanBody) => api.patch<ScanDetail>(`/api/scans/${enc(scanId)}`, body),
    onSuccess: (scan) => qc.setQueryData(queryKeys.scan(scanId), scan),
  });
}

export function usePatchField(scanId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ fieldId, body }: { fieldId: string; body: PatchFieldBody }) =>
      api.patch<ScanDetail>(`/api/scans/${enc(scanId)}/fields/${enc(fieldId)}`, body),
    onSuccess: (scan) => qc.setQueryData(queryKeys.scan(scanId), scan),
  });
}

export function useRunCheck(scanId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<{ report_id: string }>(`/api/scans/${enc(scanId)}/check`),
    onSuccess: () =>
      invalidate(
        qc,
        queryKeys.scan(scanId),
        queryKeys.scansAll,
        queryKeys.reports,
        queryKeys.dashboard,
      ),
  });
}

export function useRescan() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (scanId: string) => api.post<CreateScanResult>(`/api/scans/${enc(scanId)}/rescan`),
    onSuccess: () => invalidate(qc, queryKeys.scansAll, queryKeys.dashboard),
  });
}

export interface ScanEventsState {
  events: ScanEvent[];
  status: ScanStatus | null;
  reportId: string | null;
  connected: boolean;
  /** True when the live stream dropped before the scan finished (the page can fall back to polling). */
  lost: boolean;
}

/** Live progress for a scan over SSE. Refreshes the scan query whenever the status changes. */
export function useScanEvents(scanId: string | undefined, enabled = true): ScanEventsState {
  const qc = useQueryClient();
  const [state, setState] = useState<ScanEventsState>({
    events: [],
    status: null,
    reportId: null,
    connected: false,
    lost: false,
  });
  const qcRef = useRef(qc);
  qcRef.current = qc;

  useEffect(() => {
    if (!scanId || !enabled) return undefined;
    setState({ events: [], status: null, reportId: null, connected: true, lost: false });
    const unsubscribe = subscribeScanEvents(scanId, {
      onStep: (ev) => setState((s) => ({ ...s, events: [...s.events, ev] })),
      onStatus: (ev: ScanStatusEvent) => {
        setState((s) => ({ ...s, status: ev.status, reportId: ev.report_id ?? s.reportId }));
        void invalidate(qcRef.current, queryKeys.scan(scanId), queryKeys.dashboard);
      },
      onError: () => setState((s) => ({ ...s, connected: false, lost: true })),
    });
    return () => {
      unsubscribe();
      setState((s) => ({ ...s, connected: false }));
    };
  }, [scanId, enabled]);

  return state;
}
