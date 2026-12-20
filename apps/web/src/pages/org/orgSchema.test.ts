import { describe, expect, it } from 'vitest';
import type { Org } from '../../api/types';
import { changedFields, orgSchema, orgToValues } from './orgSchema';

const org: Org = {
  id: 'o1',
  name: 'Riverside Coaching',
  slug: 'riverside-coaching',
  org_type: 'coaching_centre',
  contact_name: 'Asha',
  contact_email: '',
  contact_phone: '',
  dpo_name: '',
  default_retention_days: 90,
  request_response_days: 90,
  purge_after_days: 30,
  is_sample: false,
};

describe('orgSchema', () => {
  it('accepts a blank contact email and coerces day fields', () => {
    const parsed = orgSchema.parse({ ...orgToValues(org), request_response_days: '45' });
    expect(parsed.request_response_days).toBe(45);
    expect(parsed.contact_email).toBe('');
  });

  it('rejects out-of-range days with a plain message', () => {
    const res = orgSchema.safeParse({ ...orgToValues(org), request_response_days: 400 });
    expect(res.success).toBe(false);
    if (!res.success)
      expect(res.error.issues[0].message).toBe('Enter a whole number from 1 to 365.');
  });

  it('sends only changed fields', () => {
    expect(changedFields({ ...orgToValues(org), dpo_name: 'Ravi' }, org)).toEqual({
      dpo_name: 'Ravi',
    });
  });
});
