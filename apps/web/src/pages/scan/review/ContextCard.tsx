import { TriangleAlert } from 'lucide-react';
import type { ScanDetail } from '../../../api/types';
import { reviewText as t } from '../../../strings';
import { GlassCard, SectionLabel } from '../../../ui';
import { useScanPatch } from './useFieldPatch';
import { YesNo } from './YesNo';

/** Context questions (yes/no) and any warnings from the scan. Renders nothing when both are empty. */
export function ContextCard({ scan }: { scan: ScanDetail }) {
  const patch = useScanPatch(scan.id);
  const questions = scan.context_questions;
  if (questions.length === 0 && scan.warnings.length === 0) return null;

  return (
    <GlassCard as="section" variant="strong" aria-labelledby="context-title" className="px-6 py-5">
      {questions.length > 0 && (
        <>
          <SectionLabel as="h2" id="context-title">
            {t.contextTitle}
          </SectionLabel>
          <ul className="mt-3 flex flex-col gap-2">
            {questions.map((q) => (
              <li
                key={q.key}
                className="flex flex-col gap-2 rounded-[16px] bg-white/60 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <span className="text-body text-ink-1">
                  {q.question_en}
                  {q.answer === null && q.suggested !== null && (
                    <span className="block text-[12px] text-ink-2">
                      {t.suggestedAnswer(q.suggested)}
                    </span>
                  )}
                </span>
                <YesNo
                  label={q.question_en}
                  value={q.answer}
                  disabled={patch.pending}
                  onChange={(v) => patch.send({ context_answers: { [q.key]: v } })}
                />
              </li>
            ))}
          </ul>
        </>
      )}
      {scan.warnings.length > 0 && (
        <div className={questions.length > 0 ? 'mt-5' : undefined}>
          <SectionLabel as="h2" id={questions.length > 0 ? undefined : 'context-title'}>
            {t.warningsTitle}
          </SectionLabel>
          <ul className="mt-2 flex flex-col gap-1.5">
            {scan.warnings.map((w, i) => (
              <li key={i} className="flex items-start gap-2 text-body text-ink-1">
                <TriangleAlert
                  className="mt-1 h-4 w-4 shrink-0 text-flag-fg"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                {w}
              </li>
            ))}
          </ul>
        </div>
      )}
    </GlassCard>
  );
}
