import { z } from 'zod';
import type { OrgType } from '../../api/types';
import { auth as t, orgTypeLabels } from '../../strings';

export const ORG_TYPES = Object.keys(orgTypeLabels) as [OrgType, ...OrgType[]];

export const loginSchema = z.object({
  email: z.string().trim().email(t.errors.email),
  password: z.string().min(1, t.errors.password),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const signupSchema = z.object({
  org_name: z.string().trim().min(2, t.errors.orgName).max(120),
  org_type: z.enum(ORG_TYPES),
  email: z.string().trim().email(t.errors.email),
  password: z.string().min(8, t.errors.passwordShort).max(200),
});
export type SignupValues = z.infer<typeof signupSchema>;

/** Where to go after signing in: the page that sent us to /login, if it is an in-app path. */
export function afterLoginPath(state: unknown): string {
  const from = (state as { from?: unknown } | null)?.from;
  if (
    typeof from === 'string' &&
    from.startsWith('/') &&
    !from.startsWith('//') &&
    !from.startsWith('/login')
  ) {
    return from;
  }
  return '/';
}
