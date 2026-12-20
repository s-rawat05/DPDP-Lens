/** Pure helpers for the report screen (docs/SPEC.md 15.4): counts line, row grouping, ordering. */
import type {
  FieldRow,
  Finding,
  FindingResult,
  FormGroup,
  Report,
  ReportCounts,
  ScoreLine,
} from '../../api/types';
import { reportText as t } from '../../strings';

/** "6 issues · 3 in fields, 3 in the whole form" (+ " · 1 to confirm" etc.), from the counts. */
export function countsLine(c: ReportCounts): string {
  const where = [
    c.field_issues > 0 ? t.countsFields(c.field_issues) : null,
    c.form_issues > 0 ? t.countsForm(c.form_issues) : null,
  ].filter(Boolean);
  const head =
    c.issues === 0
      ? t.countsNone
      : where.length > 0
        ? `${t.countsIssues(c.issues)} · ${where.join(', ')}`
        : t.countsIssues(c.issues);
  const extra = [
    c.unclear > 0 ? t.countsUnclear(c.unclear) : null,
    c.check_exemption > 0 ? t.countsExemption(c.check_exemption) : null,
  ].filter(Boolean);
  return [head, ...extra].join(' · ');
}

const ISSUE_RESULTS: ReadonlySet<FindingResult> = new Set(['fail', 'check_exemption', 'unclear']);
const RESULT_RANK: Record<FindingResult, number> = {
  fail: 0,
  check_exemption: 1,
  unclear: 2,
  note: 3,
  pass: 4,
  not_applicable: 5,
};
const LEVEL_RANK: Record<string, number> = { must: 0, should: 1, advisory: 2, info: 3 };

export function isIssue(f: Pick<Finding, 'result'>): boolean {
  return ISSUE_RESULTS.has(f.result);
}

function byImportance(a: Finding, b: Finding): number {
  return (
    RESULT_RANK[a.result] - RESULT_RANK[b.result] ||
    (LEVEL_RANK[a.level] ?? 9) - (LEVEL_RANK[b.level] ?? 9) ||
    a.rule_id.localeCompare(b.rule_id)
  );
}

export interface SplitFindings {
  /** fail / check_exemption / unclear, most important first. */
  issues: Finding[];
  passed: Finding[];
}

/** Issues first by importance; passes kept for the "N checks passed" line; not_applicable dropped. */
export function splitFindings(findings: readonly Finding[]): SplitFindings {
  return {
    issues: findings.filter(isIssue).sort(byImportance),
    passed: findings.filter((f) => f.result === 'pass').sort(byImportance),
  };
}

export interface FieldRowView extends SplitFindings {
  row: FieldRow;
}

/** One table row per field, in form order. */
export function fieldRowViews(rows: readonly FieldRow[]): FieldRowView[] {
  return [...rows]
    .sort((a, b) => a.position - b.position)
    .map((row) => ({ row, ...splitFindings(row.findings) }));
}

export interface GroupView extends SplitFindings {
  group: FormGroup;
}

/** "Whole form" groups; groups that need attention come first, otherwise the API order is kept. */
export function groupViews(groups: readonly FormGroup[]): GroupView[] {
  const views = groups.map((group) => ({ group, ...splitFindings(group.findings) }));
  const needsWork = (v: GroupView) => (v.issues.length > 0 ? 0 : 1);
  return views
    .map((v, i) => ({ v, i }))
    .sort((a, b) => needsWork(a.v) - needsWork(b.v) || a.i - b.i)
    .map(({ v }) => v);
}

/** Every finding the engine could not decide, once per rule and field. */
export function unclearFindings(report: Pick<Report, 'findings'>): Finding[] {
  const seen = new Set<string>();
  return report.findings.filter((f) => {
    if (f.result !== 'unclear') return false;
    const key = `${f.rule_id}|${f.field_id ?? ''}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

/** Only real rules have a Why? page (notes such as NOTE-SEC7A do not). */
export function hasWhy(ruleId: string): boolean {
  return ruleId.startsWith('R-');
}

/** rule_id -> rule title, for the score breakdown. */
export function ruleTitles(findings: readonly Finding[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const f of findings) if (!out[f.rule_id]) out[f.rule_id] = f.title;
  return out;
}

export interface Breakdown {
  lines: ScoreLine[];
  deducted: number;
  /** True when the deductions add up to more than 100 (the score is floored at 0). */
  floored: boolean;
}

export function breakdown(lines: readonly ScoreLine[]): Breakdown {
  const sorted = [...lines]
    .filter((l) => l.deduction > 0)
    .sort((a, b) => b.deduction - a.deduction || a.rule_id.localeCompare(b.rule_id));
  const deducted = sorted.reduce((sum, l) => sum + l.deduction, 0);
  return { lines: sorted, deducted, floored: deducted > 100 };
}

/** Fields whose reason the fix dialog asks for: a failed or undecided purpose / high-risk check, not removed. */
export function fieldsNeedingPurpose(rows: readonly FieldRow[]): FieldRow[] {
  const wanted = new Set(['R-FIELD-PURPOSE', 'R-HIGH-RISK-FIELD']);
  return [...rows]
    .sort((a, b) => a.position - b.position)
    .filter(
      (r) =>
        r.status !== 'remove' &&
        r.findings.some(
          (f) => wanted.has(f.rule_id) && (f.result === 'fail' || f.result === 'unclear'),
        ),
    );
}

/** "YYYY-MM-DD" for a local date. */
export function isoDate(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function addDays(days: number, from = new Date()): Date {
  return new Date(from.getFullYear(), from.getMonth(), from.getDate() + days);
}
