import { useReducer } from 'react';
import { useNavigate } from 'react-router-dom';
import { useIsMutating } from '@tanstack/react-query';
import { ClipboardCheck, Cpu, Info, Play } from 'lucide-react';
import { errorMessage } from '../../../api/client';
import { useRunCheck } from '../../../api/hooks';
import type { ReviewField, ScanDetail } from '../../../api/types';
import { reviewText as t, sourceTypeLabels } from '../../../strings';
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  Orb,
  SampleBadge,
  SectionLabel,
  Stagger,
  useToast,
} from '../../../ui';
import { AddFieldForm } from './AddFieldForm';
import { ContextCard } from './ContextCard';
import { PurposeCard } from './PurposeCard';
import { ReviewFieldRow } from './ReviewFieldRow';
import { checkBlockers, initReviewState, openItemCount, reviewReducer } from './reviewState';
import { SignalsCard } from './SignalsCard';
import { useScanPatch } from './useFieldPatch';

/** 15.3 Review: the user checks every AI/keyword label before any rule runs. */
export function ReviewView({ scan }: { scan: ScanDetail }) {
  const navigate = useNavigate();
  const toast = useToast();
  const [state, dispatch] = useReducer(reviewReducer, scan, initReviewState);
  const runCheck = useRunCheck(scan.id);
  const scanPatch = useScanPatch(scan.id);
  const saving = useIsMutating() > 0;
  const paper = scan.source_type === 'paper';
  const fields = [...scan.fields].sort((a, b) => a.position - b.position);
  const blockers = checkBlockers(scan, state);
  const open = openItemCount(scan);
  const keyword = scan.classifier === 'keyword';
  const rechecking = scan.status === 'checked' || scan.status === 'fixed';

  const onRemove = (field: ReviewField) =>
    scanPatch.send(
      { remove_field_id: field.field_id },
      { onSuccess: () => toast.show(t.removed, 'success') },
    );

  // mutateAsync, not mutate callbacks: the hook refetches the scan, its status becomes "checked"
  // and this view unmounts before per-call callbacks would run.
  const onRun = async () => {
    try {
      const r = await runCheck.mutateAsync();
      navigate(`/reports/${encodeURIComponent(r.report_id)}`);
    } catch (err) {
      toast.show(errorMessage(err), 'error');
    }
  };

  return (
    <Stagger className="flex flex-col gap-5">
      <GlassCard
        as="section"
        variant="strong"
        halftone
        aria-labelledby="review-title"
        className="px-6 py-6 sm:px-8"
      >
        <div className="relative flex flex-wrap items-center gap-4">
          <Orb size={48} />
          <div className="min-w-0 flex-1">
            <h1 id="review-title" className="truncate text-[24px] font-medium leading-8 text-ink-1">
              {scan.title}
            </h1>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <Badge>{sourceTypeLabels[scan.source_type]}</Badge>
              <Badge>{t.fieldsCount(scan.fields.length)}</Badge>
              {scan.sample && <SampleBadge />}
            </div>
          </div>
        </div>
        <div className="relative mt-5 flex items-start gap-3 rounded-[18px] bg-info-bg/80 px-4 py-3 text-info-fg">
          {keyword ? (
            <Cpu className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          )}
          <p className="text-body">
            <span className="font-medium">{keyword ? t.bannerKeyword : t.bannerAi}</span>
            {keyword && <span className="block text-[13px]">{t.bannerKeywordHint}</span>}
            {rechecking && <span className="block text-[13px]">{t.bannerRechecked}</span>}
          </p>
        </div>
      </GlassCard>

      <PurposeCard scan={scan} state={state} dispatch={dispatch} />

      <section aria-labelledby="fields-title" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2 px-2">
          <SectionLabel as="h2" id="fields-title">
            {t.fieldsTitle}
          </SectionLabel>
          {paper && <p className="max-w-[720px] text-[13px] text-ink-2">{t.paperIntro}</p>}
        </div>
        {fields.length === 0 && (
          <EmptyState title={t.noFields} body={paper ? t.noFieldsPaper : undefined} />
        )}
        {fields.map((f, i) => (
          <ReviewFieldRow
            key={f.field_id}
            scanId={scan.id}
            sourceType={scan.source_type}
            field={f}
            index={i}
            state={state}
            dispatch={dispatch}
            onRemove={paper ? onRemove : undefined}
            disabled={runCheck.isPending}
          />
        ))}
        {paper && <AddFieldForm scanId={scan.id} disabled={runCheck.isPending} />}
      </section>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <SignalsCard scan={scan} />
        <ContextCard scan={scan} />
      </div>

      <GlassCard
        variant="strong"
        radius="tile"
        rise={false}
        className="sticky bottom-4 z-20 flex flex-col gap-3 px-5 py-4 shadow-lift md:flex-row md:items-center"
      >
        <div className="min-w-0 flex-1">
          {paper && (
            <label className="mb-1.5 flex cursor-pointer items-center gap-2.5 text-[14px] font-medium text-ink-1">
              <input
                type="checkbox"
                checked={state.paperConfirmed}
                onChange={(e) => dispatch({ type: 'paperConfirmed', value: e.target.checked })}
                className="h-4 w-4 accent-[color:var(--accent)]"
              />
              <ClipboardCheck className="h-4 w-4 text-ink-2" strokeWidth={1.5} aria-hidden="true" />
              {t.paperConfirm}
            </label>
          )}
          <p className="text-[13px] leading-5 text-ink-2" aria-live="polite">
            {blockers.length > 0 ? blockers.join(' ') : t.openItems(open)}
          </p>
        </div>
        <Button
          size="lg"
          onClick={() => void onRun()}
          loading={runCheck.isPending}
          disabled={blockers.length > 0 || saving}
          icon={<Play className="h-4 w-4" strokeWidth={2} aria-hidden="true" />}
          className="min-w-[150px]"
        >
          {runCheck.isPending ? t.running : t.runCheck}
        </Button>
      </GlassCard>
    </Stagger>
  );
}
