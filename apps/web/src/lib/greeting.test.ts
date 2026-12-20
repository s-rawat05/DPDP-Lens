import { describe, expect, it } from 'vitest';
import type { Me } from '../api/types';
import { dayPart, displayName, greetingForHour } from './greeting';

const me = (contact: string, email: string): Me => ({
  user: { id: 'u1', email, role: 'owner' },
  org: {
    id: 'o1',
    name: 'Org',
    slug: 'org',
    org_type: 'other',
    contact_name: contact,
    contact_email: '',
    contact_phone: '',
    dpo_name: '',
    default_retention_days: 90,
    request_response_days: 90,
    purge_after_days: 30,
    is_sample: false,
  },
});

describe('greeting by local hour', () => {
  it.each([
    [0, 'evening'],
    [4, 'evening'],
    [5, 'morning'],
    [11, 'morning'],
    [12, 'afternoon'],
    [16, 'afternoon'],
    [17, 'evening'],
    [23, 'evening'],
  ] as const)('hour %i is %s', (hour, part) => {
    expect(dayPart(hour)).toBe(part);
  });

  it('builds the words', () => {
    expect(greetingForHour(9)).toBe('Good morning');
    expect(greetingForHour(14)).toBe('Good afternoon');
    expect(greetingForHour(20)).toBe('Good evening');
  });
});

describe('displayName', () => {
  it('prefers the contact name (first name)', () => {
    expect(displayName(me('Asha Verma', 'x@y.in'))).toBe('Asha');
  });
  it('falls back to the email local part', () => {
    expect(displayName(me('', 'priya.sharma@college.edu'))).toBe('Priya');
    expect(displayName(me('  ', 'demo@dpdplens.local'))).toBe('Demo');
  });
  it('is empty without a user', () => {
    expect(displayName(null)).toBe('');
  });
});
