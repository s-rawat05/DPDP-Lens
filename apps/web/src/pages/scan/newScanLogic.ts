/** Client-side checks for the New scan form (the server re-checks everything). */
import type { SourceType } from '../../api/types';
import { isGoogleFormUrl, normaliseScanUrl } from '../../lib/scanUrl';
import { newScanText as t } from '../../strings';

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_MIME = ['image/jpeg', 'image/png', 'application/pdf'];
export const ACCEPT_ATTR = `${ACCEPTED_MIME.join(',')},.jpg,.jpeg,.png,.pdf`;
const ACCEPTED_EXT = /\.(jpe?g|png|pdf)$/i;

/** A user-facing error for a paper upload, or null when the file looks acceptable. */
export function validatePaperFile(file: Pick<File, 'name' | 'type' | 'size'>): string | null {
  const typeOk = file.type ? ACCEPTED_MIME.includes(file.type) : ACCEPTED_EXT.test(file.name);
  if (!typeOk) return t.paperWrongType;
  if (file.size > MAX_UPLOAD_BYTES) return t.paperTooBig;
  if (file.size === 0) return t.paperWrongType;
  return null;
}

export type UrlCheck =
  | { ok: true; url: string; sourceType: Exclude<SourceType, 'paper'> }
  | { ok: false; error: string };

/**
 * Validates a pasted link for the chosen type. A Google Form link typed under "Website" is
 * scanned as a Google Form (more accurate); a non-Google link under "Google Form" is an error.
 */
export function checkScanUrl(type: Exclude<SourceType, 'paper'>, input: string): UrlCheck {
  if (!input.trim()) return { ok: false, error: t.emptyUrl };
  const url = normaliseScanUrl(input);
  if (!url) return { ok: false, error: t.invalidUrl };
  const isForm = isGoogleFormUrl(url);
  if (type === 'google_form' && !isForm) return { ok: false, error: t.notGoogleForm };
  return { ok: true, url, sourceType: isForm ? 'google_form' : 'website' };
}
