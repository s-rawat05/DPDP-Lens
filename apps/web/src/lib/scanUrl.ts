import type { SourceType } from '../api/types';

const GOOGLE_FORM_HOSTS = ['docs.google.com', 'forms.gle', 'forms.google.com'];

/** Adds https:// when the user pasted a bare host, and returns null for anything unusable. */
export function normaliseScanUrl(input: string): string | null {
  const value = input.trim();
  if (!value) return null;
  const withScheme = /^[a-z][a-z0-9+.-]*:/i.test(value) ? value : `https://${value}`;
  let url: URL;
  try {
    url = new URL(withScheme);
  } catch {
    return null;
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
  if (!url.hostname.includes('.')) return null;
  return url.href;
}

export function isGoogleFormUrl(url: string): boolean {
  try {
    const u = new URL(url);
    if (!GOOGLE_FORM_HOSTS.includes(u.hostname)) return false;
    return u.hostname !== 'docs.google.com' || u.pathname.startsWith('/forms/');
  } catch {
    return false;
  }
}

/** Picks the scan type for a link: Google Forms are parsed directly, anything else is crawled. */
export function detectSourceType(url: string): Exclude<SourceType, 'paper'> {
  return isGoogleFormUrl(url) ? 'google_form' : 'website';
}
