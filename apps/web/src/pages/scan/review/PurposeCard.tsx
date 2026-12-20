import type { Dispatch } from 'react';
import { CircleCheck, Target } from 'lucide-react';
import type { Purpose, ScanDetail } from '../../../api/types';
import { reviewText as t, scanLabels } from '../../../strings';
import { Badge, Button, GlassCard, Select } from '../../../ui';
import { purposeOptions } from '../options';
import type { ReviewAction, ReviewState } from './reviewState';
import { useScanPatch } from './useFieldPatch';

/** Purpose select: pre-filled with the suggestion; it must be confirmed (or chosen) by the user. */
export function PurposeCard({
  scan,
  state,
  dispatch,
}: {
  scan: ScanDetail;
  state: ReviewState;
  dispatch: Dispatch<ReviewAction>;
}) {
  const patch = useScanPatch(scan.id);
  const save = (purpose: Purpose) =>
    patch.send({ purpose }, { onError: () => dispatch({ type: 'purposeFailed' }) });

  const onSelect = (purpose: Purpose) => {
    dispatch({ type: 'selectPurpose', purpose });
    save(purpose);
  };
  const onConfirm = () => {
    if (!state.purpose) return;
    dispatch({ type: 'confirmPurpose' });
    save(state.purpose);
  };
  const suggestion =
    !state.purposeConfirmed && scan.suggested_purpose && state.purpose === scan.suggested_purpose;

  return (
    <GlassCard as="section" variant="strong" aria-labelledby="purpose-title" className="px-6 py-5">
      <div className="flex flex-col gap-4 md:flex-row md:items-end">
        <div className="flex min-w-0 flex-1 items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white shadow-pill">
            <Target
              className="h-[18px] w-[18px] text-accent"
              strokeWidth={1.5}
              aria-hidden="true"
            />
          </span>
          <div className="min-w-0">
            <h2 id="purpose-title" className="text-title font-medium text-ink-1">
              {t.purposeTitle}
            </h2>
            <p className="text-[13px] leading-5 text-ink-2">
              {suggestion
                ? t.purposeSuggested(scanLabels.purpose[scan.suggested_purpose as Purpose])
                : t.purposeHint}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="w-full sm:w-[280px]">
            <Select
              aria-label={t.purposeLabel}
              options={purposeOptions}
              placeholder={t.purposeLabel}
              value={state.purpose}
              disabled={patch.pending}
              onChange={(e) => onSelect(e.target.value as Purpose)}
            />
          </div>
          {state.purposeConfirmed ? (
            <Badge
              tone="ok"
              icon={<CircleCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
            >
              {t.purposeConfirmed}
            </Badge>
          ) : (
            <Button
              size="md"
              variant="soft"
              onClick={onConfirm}
              disabled={!state.purpose}
              loading={patch.pending}
            >
              {t.purposeConfirm}
            </Button>
          )}
        </div>
      </div>
    </GlassCard>
  );
}
