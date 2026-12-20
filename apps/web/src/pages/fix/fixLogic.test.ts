import { describe, expect, it } from 'vitest';
import type { FieldChange } from '../../api/types';
import { coverageItems, fieldLabelMap, shortHash, slotLabel, splitChanges } from './fixLogic';

const change = (c: Partial<FieldChange> & Pick<FieldChange, 'kind' | 'position'>): FieldChange => ({
  field_id: null,
  before_label: null,
  after_label: null,
  after_label_hi: null,
  after_input_type: null,
  after_required: null,
  after_options: [],
  after_help_text: null,
  prechecked: false,
  reason_en: '',
  rule_ids: [],
  ...c,
});

describe('fix helpers', () => {
  it('splits changed and unchanged questions in form order', () => {
    const { changed, unchanged } = splitChanges([
      change({ kind: 'keep', position: 0, field_id: 'f1' }),
      change({ kind: 'remove', position: 5, field_id: 'f6' }),
      change({ kind: 'replace', position: 3, field_id: 'f4' }),
      change({ kind: 'add', position: 8 }),
    ]);
    expect(changed.map((c) => c.kind)).toEqual(['replace', 'remove', 'add']);
    expect(unchanged).toHaveLength(1);
  });

  it('names notice slots in plain English', () => {
    const labels = fieldLabelMap([
      change({ kind: 'edit', position: 2, field_id: 'f3', before_label: 'Phone number' }),
    ]);
    expect(slotLabel('purpose', labels)).toBe('The purpose of the form');
    expect(slotLabel('data_items.f3.purpose', labels)).toBe('Why you need “Phone number”');
    expect(slotLabel('data_items.f9.purpose', labels)).toBe('Why you need “f9”');
    expect(slotLabel('grievance_period', labels)).toBe('Grievance period');
  });

  it('lists every Rule 3 item with its state', () => {
    const items = coverageItems({
      itemised_personal_data: true,
      specified_purpose: false,
      goods_services_or_uses: false,
      communication_link: true,
      withdraw_consent: true,
      exercise_rights: true,
      complaint_to_board: true,
      missing: ['specified_purpose', 'goods_services_or_uses'],
    });
    expect(items).toHaveLength(7);
    expect(items.filter((i) => !i.ok).map((i) => i.key)).toEqual([
      'specified_purpose',
      'goods_services_or_uses',
    ]);
  });

  it('shortens version hashes for display', () => {
    expect(shortHash('38ec74e53eae98f4028c746edcf2')).toBe('38ec74e53eae');
  });
});
