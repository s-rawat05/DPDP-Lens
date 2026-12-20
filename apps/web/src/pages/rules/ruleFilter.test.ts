import { describe, expect, it } from 'vitest';
import type { Rule } from '../../api/types';
import { filterRules, normaliseTerm, searchTerms } from './ruleFilter';

const base: Omit<Rule, 'id' | 'title' | 'level' | 'scope' | 'refs'> = {
  title_hi: '',
  applies_if: 'true',
  check: 'true',
  message_en: '',
  message_hi: '',
  message_hi_status: 'draft_needs_review',
  fix: { action: 'x', slot: null, group: 'notice', label_en: '', label_hi: '' },
  effective_from: '2027-05-13',
  verified_by: null,
  version: 1,
  anchor_data_types: [],
  rationale: '',
};
const rules: Rule[] = [
  {
    ...base,
    id: 'R-WITHDRAWAL',
    title: 'Withdrawal as easy as giving consent',
    level: 'must',
    scope: 'form',
    refs: [{ instrument: 'DPDP Act 2023', provision: 'Section 6(4)', note: '' }],
  },
  {
    ...base,
    id: 'R-ERASURE-PLAN',
    title: 'Deletion date stated',
    level: 'advisory',
    scope: 'form',
    refs: [{ instrument: 'DPDP Act 2023', provision: 'Section 8(7)', note: '' }],
  },
  {
    ...base,
    id: 'R-NECESSITY',
    title: 'Each field is necessary',
    level: 'must',
    scope: 'field',
    refs: [{ instrument: 'DPDP Act 2023', provision: 'Section 6(1)', note: '' }],
  },
];
const all = { q: '', level: 'all', scope: 'all' } as const;
const ids = (r: Rule[]) => r.map((x) => x.id);

describe('filterRules', () => {
  it('matches words anywhere and expands "sec" to "section"', () => {
    expect(normaliseTerm('Sec 6(4)')).toBe('section 6(4)');
    expect(ids(filterRules(rules, { ...all, q: 'sec 6(4)' }))).toEqual(['R-WITHDRAWAL']);
    expect(ids(filterRules(rules, { ...all, q: 'deletion' }))).toEqual(['R-ERASURE-PLAN']);
  });

  it('keeps a provision reference together as one search term', () => {
    expect(searchTerms('consent sec 6(4)')).toEqual(['consent', 'section 6(4)']);
    expect(ids(filterRules(rules, { ...all, q: 'sec 8' }))).toEqual(['R-ERASURE-PLAN']);
    expect(ids(filterRules(rules, { ...all, q: 'section 6' }))).toEqual([
      'R-WITHDRAWAL',
      'R-NECESSITY',
    ]);
  });

  it('filters by level and scope', () => {
    expect(ids(filterRules(rules, { ...all, level: 'must' }))).toEqual([
      'R-WITHDRAWAL',
      'R-NECESSITY',
    ]);
    expect(ids(filterRules(rules, { ...all, level: 'must', scope: 'field' }))).toEqual([
      'R-NECESSITY',
    ]);
  });
});
