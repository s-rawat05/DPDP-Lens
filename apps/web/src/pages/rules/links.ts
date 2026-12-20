import { safeHref } from '../../lib/safeUrl';

/** Link to the official PDF, opened at the cited page. Null when the URL is not http(s). */
export function pdfLink(sourceUrl: string, page: number | null | undefined): string | null {
  const href = safeHref(sourceUrl);
  if (!href || href.startsWith('mailto:')) return null;
  return page ? `${href.split('#')[0]}#page=${page}` : href;
}

/** "DPDP Rules 2025" -> "Rules", "DPDP Act 2023" -> "Act" (short label for chips). */
export function shortInstrument(instrument: string): string {
  if (/removal of difficulties/i.test(instrument)) return 'Order';
  if (/rules/i.test(instrument)) return 'Rules';
  if (/act/i.test(instrument)) return 'Act';
  return instrument;
}
