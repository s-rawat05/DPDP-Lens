import { describe, expect, it } from 'vitest';
import type { FieldRow, Finding, FormGroup, ReportCounts } from '../../api/types';
import {
  addDays,
  breakdown,
  countsLine,
  fieldRowViews,
  fieldsNeedingPurpose,
  groupViews,
  hasWhy,
  isoDate,
  splitFindings,
  unclearFindings,
} from './reportLogic';

const counts = (c: Partial<ReportCounts>): ReportCounts => ({
  issues: 0,
  field_issues: 0,
  form_issues: 0,
  unclear: 0,
  check_exemption: 0,
  notes: 0,
  failed_rules: 0,
  ...c,
});

function finding(f: Partial<Finding> & Pick<Finding, 'rule_id' | 'result'>): Finding {
  return {
    title: f.rule_id,
    scope: 'field',
    field_id: null,
    level: 'must',
    refs: [],
    message_en: '',
    message_hi: '',
    message_hi_status: 'draft_needs_review',
    fix: null,
    deduction: 0,
    exemption_id: null,
    exemption_note: null,
    verified: false,
    effective_from: '2027-05-13',
    group: 'field',
    details: {},
    ...f,
  };
}

function row(r: Partial<FieldRow> & Pick<FieldRow, 'field_id' | 'position'>): FieldRow {
  return {
    label: r.field_id,
    input_type: 'short_text',
    data_type: 'full_name',
    is_personal_data: true,
    label_source: 'keyword',
    necessity: null,
    status: 'ok',
    findings: [],
    ...r,
  };
}

describe('countsLine', () => {
  it('matches the spec example', () => {
    expect(countsLine(counts({ issues: 6, field_issues: 3, form_issues: 3 }))).toBe(
      '6 issues · 3 in fields, 3 in the whole form',
    );
  });

  it('uses the singular and drops empty parts', () => {
    expect(countsLine(counts({ issues: 1, field_issues: 1 }))).toBe('1 issue · 1 in a field');
    expect(countsLine(counts({ issues: 2, form_issues: 2 }))).toBe(
      '2 issues · 2 in the whole form',
    );
  });

  it('appends items to confirm and exemptions to check', () => {
    expect(
      countsLine(
        counts({ issues: 3, field_issues: 1, form_issues: 2, unclear: 1, check_exemption: 2 }),
      ),
    ).toBe('3 issues · 1 in a field, 2 in the whole form · 1 to confirm · 2 exemptions to check');
  });

  it('says so when nothing was found', () => {
    expect(countsLine(counts({}))).toBe('No issues found');
    expect(countsLine(counts({ unclear: 2 }))).toBe('No issues found · 2 to confirm');
  });
});

describe('splitFindings', () => {
  it('puts failures first, then exemptions, then unclear, ordered by level; drops not_applicable', () => {
    const { issues, passed } = splitFindings([
      finding({ rule_id: 'R-B', result: 'unclear' }),
      finding({ rule_id: 'R-C', result: 'pass' }),
      finding({ rule_id: 'R-D', result: 'fail', level: 'advisory' }),
      finding({ rule_id: 'R-E', result: 'not_applicable' }),
      finding({ rule_id: 'R-F', result: 'fail', level: 'must' }),
      finding({ rule_id: 'R-G', result: 'check_exemption' }),
    ]);
    expect(issues.map((f) => f.rule_id)).toEqual(['R-F', 'R-D', 'R-G', 'R-B']);
    expect(passed.map((f) => f.rule_id)).toEqual(['R-C']);
  });
});

describe('fieldRowViews', () => {
  it('keeps form order and splits each row', () => {
    const views = fieldRowViews([
      row({
        field_id: 'f2',
        position: 1,
        findings: [finding({ rule_id: 'R-NECESSITY', result: 'pass' })],
      }),
      row({
        field_id: 'f1',
        position: 0,
        status: 'remove',
        findings: [finding({ rule_id: 'R-NECESSITY', result: 'fail', field_id: 'f1' })],
      }),
    ]);
    expect(views.map((v) => v.row.field_id)).toEqual(['f1', 'f2']);
    expect(views[0].issues).toHaveLength(1);
    expect(views[1].issues).toHaveLength(0);
    expect(views[1].passed).toHaveLength(1);
  });
});

describe('groupViews', () => {
  const group = (g: string, findings: Finding[]): FormGroup => ({
    group: g,
    title_en: g,
    title_hi: g,
    status: findings.some((f) => f.result === 'fail') ? 'flag' : 'ok',
    fix_label_en: '',
    findings,
  });

  it('moves groups that need work to the front, keeping API order otherwise', () => {
    const views = groupViews([
      group('consent', [finding({ rule_id: 'R-CONSENT-AFFIRMATIVE', result: 'pass' })]),
      group('notice', [finding({ rule_id: 'R-NOTICE-PRESENT', result: 'fail' })]),
      group('children', []),
      group('erasure', [finding({ rule_id: 'R-ERASURE-PLAN', result: 'unclear' })]),
    ]);
    expect(views.map((v) => v.group.group)).toEqual(['notice', 'erasure', 'consent', 'children']);
  });
});

describe('unclearFindings', () => {
  it('returns each undecided rule once per field', () => {
    const list = unclearFindings({
      findings: [
        finding({ rule_id: 'R-CHILD-CONSENT', result: 'unclear', field_id: null }),
        finding({ rule_id: 'R-CHILD-CONSENT', result: 'unclear', field_id: null }),
        finding({ rule_id: 'R-FIELD-PURPOSE', result: 'unclear', field_id: 'f3' }),
        finding({ rule_id: 'R-FIELD-PURPOSE', result: 'fail', field_id: 'f4' }),
      ],
    });
    expect(list.map((f) => `${f.rule_id}|${f.field_id}`)).toEqual([
      'R-CHILD-CONSENT|null',
      'R-FIELD-PURPOSE|f3',
    ]);
  });
});

describe('breakdown', () => {
  it('sorts by deduction, totals it and notes the floor at 0', () => {
    const b = breakdown([
      { rule_id: 'R-A', level: 'advisory', failures: 1, counted: 1, deduction: 3 },
      { rule_id: 'R-B', level: 'must', failures: 3, counted: 2, deduction: 30 },
      { rule_id: 'R-C', level: 'must', failures: 0, counted: 0, deduction: 0 },
    ]);
    expect(b.lines.map((l) => l.rule_id)).toEqual(['R-B', 'R-A']);
    expect(b.deducted).toBe(33);
    expect(b.floored).toBe(false);
    const big = breakdown(
      Array.from({ length: 8 }, (_, i) => ({
        rule_id: `R-${i}`,
        level: 'must',
        failures: 1,
        counted: 1,
        deduction: 15,
      })),
    );
    expect(big.deducted).toBe(120);
    expect(big.floored).toBe(true);
  });
});

describe('fieldsNeedingPurpose', () => {
  it('lists kept fields with a failed or undecided purpose or high-risk check', () => {
    const rows = [
      row({
        field_id: 'f3',
        position: 2,
        findings: [finding({ rule_id: 'R-FIELD-PURPOSE', result: 'fail' })],
      }),
      row({
        field_id: 'f6',
        position: 5,
        status: 'remove',
        findings: [finding({ rule_id: 'R-HIGH-RISK-FIELD', result: 'fail' })],
      }),
      row({
        field_id: 'f1',
        position: 0,
        findings: [finding({ rule_id: 'R-FIELD-PURPOSE', result: 'pass' })],
      }),
      row({
        field_id: 'f4',
        position: 3,
        findings: [finding({ rule_id: 'R-FIELD-PURPOSE', result: 'unclear' })],
      }),
      row({
        field_id: 'f5',
        position: 4,
        findings: [finding({ rule_id: 'R-HIGH-RISK-FIELD', result: 'fail' })],
      }),
    ];
    expect(fieldsNeedingPurpose(rows).map((r) => r.field_id)).toEqual(['f3', 'f4', 'f5']);
  });
});

describe('small helpers', () => {
  it('only real rules have a Why? page', () => {
    expect(hasWhy('R-NECESSITY')).toBe(true);
    expect(hasWhy('NOTE-SEC7A')).toBe(false);
  });

  it('formats local dates and adds days across a month end', () => {
    expect(isoDate(new Date(2027, 0, 5))).toBe('2027-01-05');
    expect(isoDate(addDays(90, new Date(2026, 11, 20)))).toBe('2027-03-20');
  });
});
