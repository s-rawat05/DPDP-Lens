import { z } from 'zod';
import type { OrgPatch } from '../../api/hooks';
import type { Org, OrgType } from '../../api/types';
import { orgText as t, orgTypeLabels } from '../../strings';

const ORG_TYPES = Object.keys(orgTypeLabels) as [OrgType, ...OrgType[]];

// Same limits as the API (OrgPatch in apps/api/app/api/models_core.py).
export const DAY_LIMITS = {
  default_retention_days: [1, 3650],
  request_response_days: [1, 365],
  purge_after_days: [1, 3650],
} as const;

const days = ([min, max]: readonly [number, number]) =>
  z.coerce
    .number({ invalid_type_error: t.errors.days(min, max) })
    .int(t.errors.days(min, max))
    .min(min, t.errors.days(min, max))
    .max(max, t.errors.days(min, max));

const text = (max: number) => z.string().trim().max(max, t.errors.tooLong(max));

export const orgSchema = z.object({
  name: z.string().trim().min(2, t.errors.name).max(120, t.errors.tooLong(120)),
  org_type: z.enum(ORG_TYPES),
  contact_name: text(120),
  contact_email: z.union([z.literal(''), z.string().trim().email(t.errors.email).max(320)]),
  contact_phone: text(40),
  dpo_name: text(120),
  default_retention_days: days(DAY_LIMITS.default_retention_days),
  request_response_days: days(DAY_LIMITS.request_response_days),
  purge_after_days: days(DAY_LIMITS.purge_after_days),
});
export type OrgValues = z.infer<typeof orgSchema>;
export type OrgField = keyof OrgValues;

export function orgToValues(org: Org): OrgValues {
  return {
    name: org.name,
    org_type: org.org_type,
    contact_name: org.contact_name,
    contact_email: org.contact_email,
    contact_phone: org.contact_phone,
    dpo_name: org.dpo_name,
    default_retention_days: org.default_retention_days,
    request_response_days: org.request_response_days,
    purge_after_days: org.purge_after_days,
  };
}

/** Only the fields that differ from the saved organisation. */
export function changedFields(values: OrgValues, org: Org): OrgPatch {
  const saved = orgToValues(org);
  const patch: Record<string, unknown> = {};
  for (const key of Object.keys(values) as OrgField[]) {
    if (values[key] !== saved[key]) patch[key] = values[key];
  }
  return patch as OrgPatch;
}
