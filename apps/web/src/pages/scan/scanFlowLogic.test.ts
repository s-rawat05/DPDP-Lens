import { describe, expect, it } from 'vitest';
import type { ScanEvent } from '../../api/types';
import { newScanText } from '../../strings';
import { checkScanUrl, MAX_UPLOAD_BYTES, validatePaperFile } from './newScanLogic';
import { parseSourceType } from './options';
import { isRunning, latestMessages, pickEvents, viewForStatus } from './scanView';

describe('checkScanUrl', () => {
  it('accepts Google Form links and adds https://', () => {
    expect(checkScanUrl('google_form', 'forms.gle/abc123')).toEqual({
      ok: true,
      url: 'https://forms.gle/abc123',
      sourceType: 'google_form',
    });
  });

  it('rejects empty, malformed and non-Google links under Google Form', () => {
    expect(checkScanUrl('google_form', '  ')).toEqual({ ok: false, error: newScanText.emptyUrl });
    expect(checkScanUrl('website', 'javascript:alert(1)')).toEqual({
      ok: false,
      error: newScanText.invalidUrl,
    });
    expect(checkScanUrl('google_form', 'https://example.edu/apply')).toEqual({
      ok: false,
      error: newScanText.notGoogleForm,
    });
  });

  it('scans a Google Form link pasted under Website as a Google Form', () => {
    const r = checkScanUrl('website', 'https://docs.google.com/forms/d/e/x/viewform');
    expect(r.ok && r.sourceType).toBe('google_form');
    const site = checkScanUrl('website', 'https://example.edu');
    expect(site.ok && site.sourceType).toBe('website');
  });
});

describe('validatePaperFile', () => {
  it('accepts JPG, PNG and PDF up to 10 MB', () => {
    expect(validatePaperFile({ name: 'a.jpg', type: 'image/jpeg', size: 1000 })).toBeNull();
    expect(
      validatePaperFile({ name: 'a.pdf', type: 'application/pdf', size: MAX_UPLOAD_BYTES }),
    ).toBeNull();
    // Some drag sources give no MIME type: fall back to the extension (the server sniffs anyway).
    expect(validatePaperFile({ name: 'scan.PNG', type: '', size: 10 })).toBeNull();
  });

  it('rejects other types, empty files and files over 10 MB', () => {
    expect(validatePaperFile({ name: 'a.gif', type: 'image/gif', size: 10 })).toBe(
      newScanText.paperWrongType,
    );
    expect(
      validatePaperFile({ name: 'a.png', type: 'image/png', size: MAX_UPLOAD_BYTES + 1 }),
    ).toBe(newScanText.paperTooBig);
    expect(validatePaperFile({ name: 'a.png', type: 'image/png', size: 0 })).toBe(
      newScanText.paperWrongType,
    );
  });
});

describe('scan views', () => {
  it('maps each status to a screen', () => {
    expect(viewForStatus('queued')).toBe('progress');
    expect(viewForStatus('classifying')).toBe('progress');
    expect(viewForStatus('checking')).toBe('progress');
    expect(viewForStatus('awaiting_review')).toBe('review');
    expect(viewForStatus('crawled')).toBe('site');
    expect(viewForStatus('error')).toBe('error');
    expect(viewForStatus('checked')).toBe('done');
    expect(viewForStatus('fixed')).toBe('done');
    expect(isRunning('scanning')).toBe(true);
    expect(isRunning('awaiting_review')).toBe(false);
    expect(isRunning(undefined)).toBe(false);
  });

  it('prefers the live events once any arrive, and keeps the latest message per step', () => {
    const ev = (step: ScanEvent['step'], message: string): ScanEvent => ({
      step,
      state: 'active',
      message,
      at: '2026-12-20T10:00:00Z',
    });
    const stored = [ev('scan', 'Reading the form')];
    expect(pickEvents([], stored)).toEqual(stored);
    const live = [ev('scan', 'Reading the form'), ev('scan', 'Found 6 fields'), ev('classify', '')];
    expect(pickEvents(live, stored)).toHaveLength(3);
    expect(latestMessages(live)).toEqual({ scan: 'Found 6 fields' });
  });

  it('reads the chip type from ?type=, defaulting to Google Form', () => {
    expect(parseSourceType('paper')).toBe('paper');
    expect(parseSourceType('website')).toBe('website');
    expect(parseSourceType('ftp')).toBe('google_form');
    expect(parseSourceType(null)).toBe('google_form');
  });
});
