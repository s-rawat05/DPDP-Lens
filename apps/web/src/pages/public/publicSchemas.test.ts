import { describe, expect, it } from 'vitest';
import { publicText } from '../../strings';
import { emailSchema, errorText, looksLikeContact, requestSchema } from './publicSchemas';

describe('public form validation', () => {
  it('accepts an email or a phone number as the contact', () => {
    expect(looksLikeContact('asha@example.com')).toBe(true);
    expect(looksLikeContact('+91 98765 43210')).toBe(true);
    expect(looksLikeContact('(0135) 245-1234')).toBe(true);
    expect(looksLikeContact('asha@')).toBe(false);
    expect(looksLikeContact('12345')).toBe(false);
    expect(looksLikeContact('call me maybe')).toBe(false);
  });

  it('requires a request type and a usable contact; details are optional but capped', () => {
    const ok = requestSchema.safeParse({
      type: 'erasure',
      contact: ' asha@example.com ',
      details: '',
    });
    expect(ok.success && ok.data.contact).toBe('asha@example.com');

    const bad = requestSchema.safeParse({
      type: undefined,
      contact: 'x',
      details: 'a'.repeat(2001),
    });
    expect(bad.success).toBe(false);
    if (!bad.success) {
      const byField = Object.fromEntries(bad.error.issues.map((i) => [i.path[0], i.message]));
      expect(byField).toEqual({ type: 'type', contact: 'contact', details: 'details' });
    }
    expect(
      requestSchema.safeParse({ type: 'refund', contact: 'a@b.co', details: '' }).success,
    ).toBe(false);
  });

  it('validates the consent email', () => {
    expect(emailSchema.safeParse({ email: 'a@b.co' }).success).toBe(true);
    expect(emailSchema.safeParse({ email: 'not-an-email' }).success).toBe(false);
  });

  it('turns error keys into the visitor’s language', () => {
    expect(errorText(publicText.en, 'contact')).toBe(publicText.en.errors.contact);
    expect(errorText(publicText.hi, 'contact')).toBe(publicText.hi.errors.contact);
    expect(errorText(publicText.hi, 'something else')).toBe(publicText.hi.errors.generic);
  });
});

describe('public strings', () => {
  it('has every English string in Hindi too', () => {
    const keys = (o: object): string[] =>
      Object.entries(o).flatMap(([k, v]) =>
        v && typeof v === 'object' ? keys(v).map((s) => `${k}.${s}`) : [k],
      );
    expect(keys(publicText.hi).sort()).toEqual(keys(publicText.en).sort());
  });
});
