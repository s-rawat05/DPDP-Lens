import { z } from 'zod';
import type { RequestType } from '../../api/types';
import type { PublicText } from '../../strings';

/**
 * Validation for the public forms. Messages are keys of PublicText['errors'], so the page can show
 * them in the language the visitor picked (and switch language without re-validating).
 */
export type PublicErrorKey = keyof PublicText['errors'];

export const REQUEST_TYPES = [
  'access',
  'correction',
  'erasure',
  'grievance',
  'nomination',
] as const satisfies readonly RequestType[];

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** An email address, or a phone number with at least 7 digits. */
export function looksLikeContact(value: string): boolean {
  const v = value.trim();
  if (v.includes('@')) return EMAIL_RE.test(v);
  const digits = v.replace(/\D/g, '');
  return /^[+\d\s().-]+$/.test(v) && digits.length >= 7 && digits.length <= 15;
}

export const emailSchema = z.object({
  email: z.string().trim().min(1, 'email').max(320, 'email').email('email'),
});
export type EmailValues = z.infer<typeof emailSchema>;

export const requestSchema = z.object({
  type: z.enum(REQUEST_TYPES, { errorMap: () => ({ message: 'type' }) }),
  contact: z
    .string()
    .trim()
    .min(3, 'contact')
    .max(200, 'contact')
    .refine(looksLikeContact, 'contact'),
  details: z.string().max(2000, 'details'),
});
export type RequestValues = z.infer<typeof requestSchema>;

/** Translates a schema message (an error key) for the current language. */
export function errorText(t: PublicText, message: string | undefined): string | undefined {
  if (!message) return undefined;
  return message in t.errors ? t.errors[message as PublicErrorKey] : t.errors.generic;
}
