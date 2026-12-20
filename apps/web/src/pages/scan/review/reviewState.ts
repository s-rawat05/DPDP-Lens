/**
 * Local state and pure rules for the review step (docs/SPEC.md 15.3).
 * Server data (labels, answers, signals) lives in the scan query; this reducer only holds what
 * the user has not saved yet (drafts) and the two confirmations the check needs.
 */
import type { Purpose, ReviewField, ScanDetail, Signal } from '../../../api/types';
import { reviewText, scanLabels } from '../../../strings';

export interface ReviewState {
  purpose: Purpose | '';
  /** The purpose was chosen or confirmed by the user (a suggestion alone is not enough). */
  purposeConfirmed: boolean;
  /** Paper forms: the user compared every question with the paper copy. */
  paperConfirmed: boolean;
  labelDrafts: Record<string, string>;
  purposeDrafts: Record<string, string>;
}

export type ReviewAction =
  | { type: 'selectPurpose'; purpose: Purpose }
  | { type: 'confirmPurpose' }
  | { type: 'purposeFailed' }
  | { type: 'paperConfirmed'; value: boolean }
  | { type: 'draft'; kind: 'label' | 'purpose'; fieldId: string; value: string }
  | { type: 'clearDraft'; kind: 'label' | 'purpose'; fieldId: string };

export function initReviewState(
  scan: Pick<ScanDetail, 'purpose' | 'suggested_purpose'>,
): ReviewState {
  return {
    purpose: scan.purpose ?? scan.suggested_purpose ?? '',
    purposeConfirmed: scan.purpose !== null,
    paperConfirmed: false,
    labelDrafts: {},
    purposeDrafts: {},
  };
}

function without(map: Record<string, string>, key: string): Record<string, string> {
  if (!(key in map)) return map;
  const next = { ...map };
  delete next[key];
  return next;
}

export function reviewReducer(state: ReviewState, action: ReviewAction): ReviewState {
  switch (action.type) {
    case 'selectPurpose':
      // Picking a purpose from the list is an explicit choice, so it counts as confirmed.
      return { ...state, purpose: action.purpose, purposeConfirmed: true };
    case 'confirmPurpose':
      return state.purpose ? { ...state, purposeConfirmed: true } : state;
    case 'purposeFailed':
      return { ...state, purposeConfirmed: false };
    case 'paperConfirmed':
      return { ...state, paperConfirmed: action.value };
    case 'draft': {
      const key = action.kind === 'label' ? 'labelDrafts' : 'purposeDrafts';
      return { ...state, [key]: { ...state[key], [action.fieldId]: action.value } };
    }
    case 'clearDraft': {
      const key = action.kind === 'label' ? 'labelDrafts' : 'purposeDrafts';
      return { ...state, [key]: without(state[key], action.fieldId) };
    }
  }
}

/** The label to show: the unsaved draft if any, else the saved one. */
export function shownLabel(state: ReviewState, field: Pick<ReviewField, 'field_id' | 'label'>) {
  return state.labelDrafts[field.field_id] ?? field.label;
}

export function shownPurposeText(
  state: ReviewState,
  field: Pick<ReviewField, 'field_id' | 'purpose_text'>,
) {
  return state.purposeDrafts[field.field_id] ?? field.purpose_text;
}

/** Reasons the "Run check" button is disabled (plain language, in display order). */
export function checkBlockers(
  scan: Pick<ScanDetail, 'source_type' | 'fields'>,
  state: ReviewState,
): string[] {
  const out: string[] = [];
  if (!state.purpose || !state.purposeConfirmed) out.push(reviewText.blockPurpose);
  if (scan.source_type === 'paper') {
    if (scan.fields.length === 0) out.push(reviewText.noFieldsPaper);
    if (scan.fields.some((f) => !shownLabel(state, f).trim())) out.push(reviewText.blockEmptyLabel);
    if (!state.paperConfirmed) out.push(reviewText.blockPaper);
  }
  return out;
}

/** A conditional field whose yes/no question has not been answered yet. */
export function needsAnswer(field: ReviewField): boolean {
  const n = field.necessity;
  return Boolean(
    field.is_personal_data &&
    n &&
    n.matrix_necessity === 'conditional' &&
    n.question_en &&
    n.answer === null,
  );
}

/** Show the "Why do you need this?" input: kept conditional fields and high-risk fields. */
export function wantsPurposeText(field: ReviewField): boolean {
  if (field.purpose_text.trim()) return true;
  const n = field.necessity;
  if (!field.is_personal_data || !n || n.final_necessity === 'excessive') return false;
  return n.is_high_risk || (n.matrix_necessity === 'conditional' && n.final_necessity === 'needed');
}

export function unclearSignals(signals: Record<string, Signal>): Signal[] {
  return Object.values(signals).filter((s) => s.value === 'unclear');
}

/** Signals in a stable, readable order: known names first (in label order), then the rest. */
export function orderedSignals(signals: Record<string, Signal>): Signal[] {
  const known = Object.keys(scanLabels.signal);
  const rank = (name: string) => (known.includes(name) ? known.indexOf(name) : known.length);
  return Object.values(signals).sort(
    (a, b) => rank(a.name) - rank(b.name) || a.name.localeCompare(b.name),
  );
}

/** Questions the user has not answered yet; each shows as "Unclear" in the report if left. */
export function openItemCount(
  scan: Pick<ScanDetail, 'fields' | 'signals' | 'context_questions'>,
): number {
  const fields = scan.fields.filter(needsAnswer).length;
  const signals = unclearSignals(scan.signals).length;
  const context = scan.context_questions.filter(
    (q) => q.answer === null && q.suggested === null,
  ).length;
  return fields + signals + context;
}

export type ConfidenceLevel = 'high' | 'medium' | 'low';

export function confidenceLevel(confidence: number): ConfidenceLevel {
  const pct = Math.round(confidence * 100);
  return pct >= 80 ? 'high' : pct >= 50 ? 'medium' : 'low';
}
