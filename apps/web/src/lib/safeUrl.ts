const ALLOWED_PROTOCOLS = new Set(['http:', 'https:', 'mailto:']);

/**
 * Returns a normalised href when `raw` is an absolute http, https or mailto URL, otherwise null.
 * Uses the WHATWG URL parser, so tricks like "java\tscript:", "JAVASCRIPT:" or leading
 * control characters are normalised before the protocol check. Relative URLs are rejected.
 */
export function safeHref(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  let url: URL;
  try {
    url = new URL(trimmed);
  } catch {
    return null;
  }
  if (!ALLOWED_PROTOCOLS.has(url.protocol)) return null;
  return url.href;
}

/** True for links that leave the app (opened in a new tab with rel="noopener noreferrer"). */
export function isExternalHref(href: string): boolean {
  return href.startsWith('http://') || href.startsWith('https://');
}
