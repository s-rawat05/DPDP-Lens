import { describe, expect, it } from 'vitest';
import type { FieldNecessity, ReviewField, ScanDetail, Signal } from '../../../api/types';
import { reviewText } from '../../../strings';
import {
  checkBlockers,
  confidenceLevel,
  initReviewState,
  needsAnswer,
  openItemCount,
  orderedSignals,
  reviewReducer,
  shownLabel,
  wantsPurposeText,
  type ReviewState,
} from './reviewState';

function necessity(n: Partial<FieldNecessity>): FieldNecessity {
  return {
    field_id: 'f1',
    data_type: 'phone',
    matrix_necessity: 'needed',
    final_necessity: 'needed',
    reason_en: '',
    reason_hi: '',
    question_en: null,
    question_hi: null,
    answer: null,
    is_high_risk: false,
    fix: {
      action: 'keep',
      replacement_label: null,
      replacement_label_hi: null,
      replacement_input_type: null,
      replacement_options: [],
      note_en: '',
    },
    ...n,
  };
}

function field(f: Partial<ReviewField> & Pick<ReviewField, 'field_id'>): ReviewField {
  return {
    position: 0,
    label: 'Phone number',
    help_text: '',
    input_type: 'phone',
    required: true,
    options: [],
    is_consent_control: false,
    prechecked: false,
    data_type: 'phone',
    is_personal_data: true,
    confidence: 0.9,
    reason: '',
    label_source: 'keyword',
    necessity: null,
    purpose_text: '',
    purpose_stated: false,
    ...f,
  };
}

const signal = (name: string, value: Signal['value']): Signal => ({
  name,
  value,
  evidence: null,
  source: 'keyword',
  llm_value: null,
  keyword_value: null,
  note: '',
});

const base = (s: ReviewState): ReviewState => s;

describe('initReviewState', () => {
  it('pre-fills the suggested purpose but does not count it as confirmed', () => {
    const s = initReviewState({ purpose: null, suggested_purpose: 'event_registration' });
    expect(s.purpose).toBe('event_registration');
    expect(s.purposeConfirmed).toBe(false);
  });

  it('treats a purpose already saved on the scan as confirmed', () => {
    const s = initReviewState({
      purpose: 'patient_intake',
      suggested_purpose: 'event_registration',
    });
    expect(s).toMatchObject({ purpose: 'patient_intake', purposeConfirmed: true });
  });
});

describe('reviewReducer', () => {
  const start = initReviewState({ purpose: null, suggested_purpose: null });

  it('selecting a purpose confirms it; a failed save un-confirms it', () => {
    const s1 = reviewReducer(start, { type: 'selectPurpose', purpose: 'club_membership' });
    expect(s1).toMatchObject({ purpose: 'club_membership', purposeConfirmed: true });
    expect(reviewReducer(s1, { type: 'purposeFailed' }).purposeConfirmed).toBe(false);
  });

  it('cannot confirm an empty purpose', () => {
    expect(reviewReducer(start, { type: 'confirmPurpose' })).toBe(start);
    const withSuggestion = { ...start, purpose: 'other' as const };
    expect(reviewReducer(withSuggestion, { type: 'confirmPurpose' }).purposeConfirmed).toBe(true);
  });

  it('keeps label and purpose drafts apart and clears them one by one', () => {
    let s = reviewReducer(start, { type: 'draft', kind: 'label', fieldId: 'p1', value: 'Name' });
    s = reviewReducer(s, { type: 'draft', kind: 'purpose', fieldId: 'p1', value: 'To call' });
    expect(s.labelDrafts).toEqual({ p1: 'Name' });
    expect(s.purposeDrafts).toEqual({ p1: 'To call' });
    s = reviewReducer(s, { type: 'clearDraft', kind: 'label', fieldId: 'p1' });
    expect(s.labelDrafts).toEqual({});
    expect(s.purposeDrafts).toEqual({ p1: 'To call' });
    expect(shownLabel(s, { field_id: 'p1', label: 'Nmae' })).toBe('Nmae');
  });

  it('tracks the paper confirmation', () => {
    expect(reviewReducer(start, { type: 'paperConfirmed', value: true }).paperConfirmed).toBe(true);
  });
});

describe('checkBlockers', () => {
  const confirmed = base({
    purpose: 'event_registration',
    purposeConfirmed: true,
    paperConfirmed: false,
    labelDrafts: {},
    purposeDrafts: {},
  });

  it('needs a confirmed purpose', () => {
    const fields = [field({ field_id: 'f1' })];
    expect(checkBlockers({ source_type: 'google_form', fields }, confirmed)).toEqual([]);
    expect(
      checkBlockers(
        { source_type: 'google_form', fields },
        { ...confirmed, purposeConfirmed: false },
      ),
    ).toEqual([reviewText.blockPurpose]);
  });

  it('paper forms need the edit step: no empty labels, at least one field, and the confirmation', () => {
    const fields = [field({ field_id: 'p1', label: 'Name' })];
    expect(checkBlockers({ source_type: 'paper', fields }, confirmed)).toEqual([
      reviewText.blockPaper,
    ]);
    const emptyDraft = { ...confirmed, paperConfirmed: true, labelDrafts: { p1: '  ' } };
    expect(checkBlockers({ source_type: 'paper', fields }, emptyDraft)).toEqual([
      reviewText.blockEmptyLabel,
    ]);
    expect(
      checkBlockers({ source_type: 'paper', fields: [] }, { ...confirmed, paperConfirmed: true }),
    ).toEqual([reviewText.noFieldsPaper]);
  });
});

describe('open items and follow-up rules', () => {
  const conditional = field({
    field_id: 'f3',
    necessity: necessity({ matrix_necessity: 'conditional', question_en: 'Will you call?' }),
  });
  const answered = field({
    field_id: 'f4',
    necessity: necessity({ matrix_necessity: 'conditional', question_en: 'Q?', answer: true }),
  });

  it('counts unanswered conditionals, unclear signals and unguessed context questions', () => {
    const scan: Pick<ScanDetail, 'fields' | 'signals' | 'context_questions'> = {
      fields: [conditional, answered, field({ field_id: 'f5', is_personal_data: false })],
      signals: { a: signal('a', 'unclear'), b: signal('b', 'true') },
      context_questions: [
        {
          key: 'responses_digitised',
          question_en: '',
          question_hi: '',
          answer: null,
          suggested: null,
        },
        {
          key: 'audience_may_include_children',
          question_en: '',
          question_hi: '',
          answer: null,
          suggested: true,
        },
      ],
    };
    expect(needsAnswer(conditional)).toBe(true);
    expect(needsAnswer(answered)).toBe(false);
    expect(openItemCount(scan)).toBe(3);
  });

  it('asks "Why do you need this?" for kept conditional and high-risk fields only', () => {
    const kept = field({
      field_id: 'a',
      necessity: necessity({ matrix_necessity: 'conditional', final_necessity: 'needed' }),
    });
    const risky = field({ field_id: 'b', necessity: necessity({ is_high_risk: true }) });
    const excessive = field({
      field_id: 'c',
      necessity: necessity({ is_high_risk: true, final_necessity: 'excessive' }),
    });
    const plain = field({ field_id: 'd', necessity: necessity({}) });
    expect([kept, risky, excessive, plain].map(wantsPurposeText)).toEqual([
      true,
      true,
      false,
      false,
    ]);
    expect(wantsPurposeText({ ...plain, purpose_text: 'Already written' })).toBe(true);
  });

  it('orders known signals by their label order', () => {
    const ordered = orderedSignals({
      zeta: signal('zeta', 'false'),
      contact_person: signal('contact_person', 'false'),
      notice_text_present: signal('notice_text_present', 'true'),
    });
    expect(ordered.map((s) => s.name)).toEqual(['notice_text_present', 'contact_person', 'zeta']);
  });

  it('maps confidence to a word level', () => {
    expect([0.95, 0.8, 0.79, 0.5, 0.2].map(confidenceLevel)).toEqual([
      'high',
      'high',
      'medium',
      'medium',
      'low',
    ]);
  });
});
