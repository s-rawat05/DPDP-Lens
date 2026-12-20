import { useId, type Dispatch } from 'react';
import { Lightbulb, MessageCircleQuestion } from 'lucide-react';
import type { PatchFieldBody, ReviewField } from '../../../api/types';
import { reviewText as t } from '../../../strings';
import { TextInput } from '../../../ui';
import {
  shownPurposeText,
  wantsPurposeText,
  type ReviewAction,
  type ReviewState,
} from './reviewState';
import { YesNo } from './YesNo';

export interface FieldFollowUpsProps {
  field: ReviewField;
  state: ReviewState;
  dispatch: Dispatch<ReviewAction>;
  send: (body: PatchFieldBody, onSuccess?: () => void) => void;
  disabled?: boolean;
}

/** Under a personal-data row: the conditional yes/no, "Why do you need this?" and "already says why". */
export function FieldFollowUps({ field, state, dispatch, send, disabled }: FieldFollowUpsProps) {
  const checkboxId = useId();
  const n = field.necessity;
  const question = n?.matrix_necessity === 'conditional' ? n.question_en : null;
  const purposeText = shownPurposeText(state, field);
  const showWhy = wantsPurposeText(field);
  const suggestion = n && n.fix.action !== 'keep' && n.fix.note_en ? n.fix.note_en : null;
  // "Already says why" only matters where a purpose statement is checked: conditional and
  // high-risk fields, or when the form already states one.
  const showStated = showWhy || question !== null || field.purpose_stated;

  const commitPurpose = () => {
    const draft = state.purposeDrafts[field.field_id];
    if (draft === undefined) return;
    if (draft.trim() === field.purpose_text.trim()) {
      dispatch({ type: 'clearDraft', kind: 'purpose', fieldId: field.field_id });
      return;
    }
    send({ purpose_text: draft.trim() }, () =>
      dispatch({ type: 'clearDraft', kind: 'purpose', fieldId: field.field_id }),
    );
  };

  if (!question && !showWhy && !showStated && !suggestion) return null;

  return (
    <div className="mt-3 flex flex-col gap-3 border-t border-white/80 pt-3">
      {question && (
        <div className="flex flex-col gap-2 rounded-[16px] bg-flag-bg/60 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-start gap-2 text-body text-ink-1">
            <MessageCircleQuestion
              className="mt-0.5 h-4 w-4 shrink-0 text-flag-fg"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            {question}
          </p>
          <YesNo
            label={question}
            value={n?.answer ?? null}
            disabled={disabled}
            onChange={(answer) => send({ answer })}
          />
        </div>
      )}

      {(showWhy || showStated) && (
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
          {showWhy && (
            <TextInput
              label={t.whyOptional}
              placeholder={t.whyPlaceholder}
              value={purposeText}
              maxLength={300}
              disabled={disabled}
              onChange={(e) =>
                dispatch({
                  type: 'draft',
                  kind: 'purpose',
                  fieldId: field.field_id,
                  value: e.target.value,
                })
              }
              onBlur={commitPurpose}
              fieldClassName="flex-1"
            />
          )}
          {showStated && (
            <label
              htmlFor={checkboxId}
              className="inline-flex h-11 cursor-pointer items-center gap-2.5 rounded-pill px-1 text-[13px] text-ink-1"
            >
              <input
                id={checkboxId}
                type="checkbox"
                checked={field.purpose_stated}
                disabled={disabled}
                onChange={(e) => send({ purpose_stated: e.target.checked })}
                className="h-4 w-4 rounded accent-[color:var(--accent)]"
              />
              {t.purposeStated}
            </label>
          )}
        </div>
      )}

      {suggestion && (
        <p className="flex items-start gap-2 text-[13px] leading-5 text-ink-2">
          <Lightbulb
            className="mt-0.5 h-4 w-4 shrink-0 text-accent"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <span>
            <span className="font-medium text-ink-1">{t.suggestion}</span> {suggestion}
          </span>
        </p>
      )}
    </div>
  );
}
