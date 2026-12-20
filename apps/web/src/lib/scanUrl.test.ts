import { describe, expect, it } from 'vitest';
import { detectSourceType, isGoogleFormUrl, normaliseScanUrl } from './scanUrl';

describe('scan links', () => {
  it('adds https:// to bare hosts', () => {
    expect(normaliseScanUrl('forms.gle/abc')).toBe('https://forms.gle/abc');
    expect(normaliseScanUrl('  example.org ')).toBe('https://example.org/');
  });
  it('rejects non-web links', () => {
    expect(normaliseScanUrl('javascript:alert(1)')).toBeNull();
    expect(normaliseScanUrl('ftp://example.org')).toBeNull();
    expect(normaliseScanUrl('hello')).toBeNull();
    expect(normaliseScanUrl('')).toBeNull();
  });
  it('detects Google Forms', () => {
    expect(isGoogleFormUrl('https://docs.google.com/forms/d/e/x/viewform')).toBe(true);
    expect(isGoogleFormUrl('https://forms.gle/abc')).toBe(true);
    expect(isGoogleFormUrl('https://docs.google.com/document/d/x')).toBe(false);
    expect(detectSourceType('https://college.example.in/admissions')).toBe('website');
  });
});
