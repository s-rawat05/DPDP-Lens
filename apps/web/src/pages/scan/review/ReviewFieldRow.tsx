import type { Dispatch } from 'react';
import { ShieldAlert, Trash2 } from 'lucide-react';
import type { DataType, ReviewField, SourceType } from '../../../api/types';
import { cn } from '../../../lib/cn';
import { reviewText as t, scanFlow } from '../../../strings';
import { Badge, GlassCard, IconButton, Select, Toggle } from '../../../ui';
import { dataTypeOptions, inputTypeLabel } from '../options';
import { FieldFollowUps } from './FieldFollowUps';
import { NecessityChip } from './NecessityChip';
import { confidenceLevel, shownLabel, type ReviewAction, type ReviewState } from './reviewState';
import { useFieldPatch } from './useFieldPatch';

const DOT = { high: 'bg-ok-fg', medium: 'bg-flag-fg', low: 'bg-fail-fg' } as const;

export interface ReviewFieldRowProps {
  scanId: string;
  sourceType: SourceType;
  field: ReviewField;
  index: number;
  state: ReviewState;
  dispatch: Dispatch<ReviewAction>;
  onRemove?: (field: ReviewField) => void;
  disabled?: boolean;
}

/** One glass row per field: label, input type, data type (+ confidence), personal, necessity. */
export function ReviewFieldRow(props: ReviewFieldRowProps) {
  const { scanId, sourceType, field, index, state, dispatch, onRemove, disabled } = props;
  const { send, pending, pendingValue } = useFieldPatch(scanId);
  const paper = sourceType === 'paper';
  const label = shownLabel(state, field);
  const pct = Math.round(field.confidence * 100);
  const level = confidenceLevel(field.confidence);
  const dataType =
    (pendingValue(field.field_id, 'data_type') as DataType | undefined) ?? field.data_type;
  const n = field.necessity;
  const save = (body: Parameters<typeof send>[1], done?: () => void) =>
    send(field.field_id, body, done);

  const commitLabel = () => {
    const draft = state.labelDrafts[field.field_id];
    if (draft === undefined || !draft.trim()) return;
    if (draft.trim() === field.label) {
      dispatch({ type: 'clearDraft', kind: 'label', fieldId: field.field_id });
      return;
    }
    save({ label: draft.trim() }, () =>
      dispatch({ type: 'clearDraft', kind: 'label', fieldId: field.field_id }),
    );
  };

  return (
    <GlassCard
      variant="strong"
      radius="tile"
      className="px-5 py-4"
      aria-busy={pending || undefined}
    >
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1.15fr)]">
        <div className="flex min-w-0 gap-3">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-white text-[12px] font-semibold text-ink-2 shadow-pill">
            {index + 1}
          </span>
          <div className="min-w-0 flex-1">
            {paper ? (
              <input
                aria-label={t.labelInput(index + 1)}
                value={label}
                disabled={disabled}
                maxLength={300}
                onChange={(e) =>
                  dispatch({
                    type: 'draft',
                    kind: 'label',
                    fieldId: field.field_id,
                    value: e.target.value,
                  })
                }
                onBlur={commitLabel}
                aria-invalid={!label.trim() || undefined}
                className={cn(
                  'h-10 w-full rounded-[14px] border bg-white/85 px-3 text-[15px] font-medium text-ink-1',
                  label.trim() ? 'border-[rgba(43,42,51,0.14)]' : 'border-[color:var(--fail-fg)]',
                )}
              />
            ) : (
              <p className="break-words text-[15px] font-medium leading-6 text-ink-1">
                {field.label}
              </p>
            )}
            <p className="mt-1 flex flex-wrap items-center gap-x-2 text-[12px] text-ink-2">
              <span>{inputTypeLabel(field.input_type)}</span>
              {field.required && <span>· {t.requiredMark}</span>}
              {pending && <span className="text-ink-label">· {scanFlow.saving}</span>}
            </p>
            {field.help_text && (
              <p className="mt-1 line-clamp-2 text-[12px] leading-5 text-ink-label">
                {field.help_text}
              </p>
            )}
          </div>
        </div>

        <div className="flex min-w-0 flex-col gap-2.5">
          <Select
            aria-label={t.dataTypeLabel(field.label)}
            options={dataTypeOptions}
            value={dataType}
            disabled={disabled}
            onChange={(e) => save({ data_type: e.target.value as DataType })}
          />
          <p
            className="flex items-center gap-2 px-1 text-[12px] text-ink-2"
            title={t.confidence(pct)}
          >
            {field.label_source === 'user' ? (
              <span>{t.setByYou}</span>
            ) : (
              <>
                <span className={cn('h-2 w-2 rounded-full', DOT[level])} aria-hidden="true" />
                <span>
                  {t.confidenceWord(pct)} · {t.confidence(pct)} · {t.source[field.label_source]}
                </span>
              </>
            )}
          </p>
          <Toggle
            checked={field.is_personal_data}
            disabled={disabled}
            onChange={(v) => save({ is_personal_data: v })}
            label={t.personal}
          />
        </div>

        <div className="flex min-w-0 items-start gap-3">
          <div className="min-w-0 flex-1">
            {field.is_personal_data && n ? (
              <>
                <div className="flex flex-wrap items-center gap-1.5">
                  <NecessityChip value={n.final_necessity} />
                  {n.is_high_risk && (
                    <Badge
                      tone="fail"
                      icon={
                        <ShieldAlert
                          className="h-3.5 w-3.5"
                          strokeWidth={1.75}
                          aria-hidden="true"
                        />
                      }
                    >
                      {t.highRisk}
                    </Badge>
                  )}
                </div>
                <p className="mt-1.5 text-[13px] leading-5 text-ink-2">{n.reason_en}</p>
              </>
            ) : (
              <NecessityChip value="not_applicable" />
            )}
          </div>
          {paper && onRemove && (
            <IconButton
              label={t.removeField(field.label)}
              tone="white"
              disabled={disabled}
              icon={<Trash2 className="h-4 w-4 text-fail-fg" strokeWidth={1.75} />}
              onClick={() => onRemove(field)}
            />
          )}
        </div>
      </div>

      {field.is_personal_data && (
        <FieldFollowUps
          field={field}
          state={state}
          dispatch={dispatch}
          disabled={disabled}
          send={(body, done) => save(body, done)}
        />
      )}
    </GlassCard>
  );
}
