import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, isUnauthorised } from '../client';
import type { LoginBody, Me, Org, SignupBody, SystemInfo } from '../types';
import { invalidate, queryKeys, type QueryOpts } from './keys';

// ---------- system / auth ----------
export interface Health {
  status: 'ok';
  db: boolean;
  redis: boolean | null;
}

export const useHealth = (opts?: QueryOpts<Health>) =>
  useQuery({
    queryKey: queryKeys.health,
    queryFn: () => api.get<Health>('/api/health', { skipAuthRedirect: true }),
    ...opts,
  });

export const useSystem = (opts?: QueryOpts<SystemInfo>) =>
  useQuery({
    queryKey: queryKeys.system,
    queryFn: () => api.get<SystemInfo>('/api/system', { skipAuthRedirect: true }),
    staleTime: 5 * 60_000,
    ...opts,
  });

/** Current user + org. A 401 resolves to `null` (signed out) instead of an error. */
export const useMe = (opts?: QueryOpts<Me | null>) =>
  useQuery({
    queryKey: queryKeys.me,
    queryFn: async () => {
      try {
        return await api.get<Me>('/api/me', { skipAuthRedirect: true });
      } catch (err) {
        if (isUnauthorised(err)) return null;
        throw err;
      }
    },
    staleTime: 60_000,
    retry: false,
    ...opts,
  });

function useAuthMutation<B>(path: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: B) => api.post<Me>(path, body, { skipAuthRedirect: true }),
    onSuccess: (me) => {
      qc.removeQueries({ predicate: (q) => q.queryKey[0] !== 'system' });
      qc.setQueryData(queryKeys.me, me);
    },
  });
}

export const useSignup = () => useAuthMutation<SignupBody>('/api/auth/signup');
export const useLogin = () => useAuthMutation<LoginBody>('/api/auth/login');
export const useDemoLogin = () => useAuthMutation<void>('/api/auth/demo');

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api.post<{ ok: true }>('/api/auth/logout', undefined, { skipAuthRedirect: true }),
    onSettled: () => {
      qc.clear();
      qc.setQueryData(queryKeys.me, null);
    },
  });
}

export type OrgPatch = Partial<
  Pick<
    Org,
    | 'name'
    | 'org_type'
    | 'contact_name'
    | 'contact_email'
    | 'contact_phone'
    | 'dpo_name'
    | 'default_retention_days'
    | 'request_response_days'
    | 'purge_after_days'
  >
>;

export function useUpdateOrg() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (patch: OrgPatch) => api.patch<Org>('/api/org', patch),
    onSuccess: (org) => {
      qc.setQueryData<Me | null>(queryKeys.me, (me) => (me ? { ...me, org } : me));
      void invalidate(qc, queryKeys.dashboard);
    },
  });
}
