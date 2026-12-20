import { ApiError } from '../../api/client';
import type { PublicLang, PublicText } from '../../strings';

/**
 * "13 May 2027" / "13 मई 2027". Shown in India time, the same calendar the API uses for due dates
 * and for the confirmation email, so the page and the email always agree.
 */
export function formatPublicDate(iso: string, lang: PublicLang): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat(lang === 'hi' ? 'hi-IN' : 'en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'Asia/Kolkata',
  }).format(d);
}

/** Friendly message for a failed public action, in the visitor's language. */
export function publicErrorMessage(err: unknown, t: PublicText, lang: PublicLang): string {
  if (err instanceof ApiError) {
    if (err.status === 429) return t.errors.rateLimited;
    if (err.status === 404) return t.errors.notFound;
    // The API's plain-language detail is English; Hindi visitors get the Hindi generic message.
    if (lang === 'en' && err.status < 500 && err.detail) return err.detail;
    return t.errors.generic;
  }
  if (err instanceof TypeError) return t.errors.network;
  return t.errors.generic;
}
