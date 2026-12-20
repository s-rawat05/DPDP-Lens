import { CalendarClock } from 'lucide-react';
import type { Report } from '../../api/types';
import { formatLongDate } from '../../lib/dates';
import { reportText as t, scanLabels } from '../../strings';
import { GlassCard, ScoreRing } from '../../ui';
import { breakdown, countsLine, ruleTitles } from './reportLogic';

function Breakdown({ report }: { report: Report }) {
  const b = breakdown(report.breakdown);
  const titles = ruleTitles(report.findings);
  return (
    <div className="-m-4 rounded-[20px] bg-white/95 p-4 text-left">
      <p className="text-[13px] font-semibold text-ink-1">{t.breakdownTitle}</p>
      <dl className="mt-2 flex flex-col gap-1.5 text-[12px] leading-4">
        <div className="flex justify-between gap-3 text-ink-2">
          <dt>{t.breakdownStart}</dt>
          <dd className="font-medium text-ink-1">100</dd>
        </div>
        {b.lines.map((l) => (
          <div key={l.rule_id} className="flex justify-between gap-3">
            <dt className="min-w-0 text-ink-2">
              <span className="block text-ink-1">{titles[l.rule_id] ?? l.rule_id}</span>
              <span className="text-ink-label">
                {scanLabels.level[l.level as keyof typeof scanLabels.level] ?? l.level} ·{' '}
                {t.breakdownLine(l.failures, l.counted)}
              </span>
            </dt>
            <dd className="shrink-0 font-medium text-fail-fg">−{l.deduction}</dd>
          </div>
        ))}
        <div className="mt-1 flex justify-between gap-3 border-t border-[color:var(--hairline)] pt-1.5">
          <dt className="text-ink-2">{t.breakdownTotal}</dt>
          <dd className="font-medium text-ink-1">−{b.deducted}</dd>
        </div>
      </dl>
      {b.lines.length === 0 && <p className="mt-2 text-[12px] text-ink-2">{t.breakdownNone}</p>}
      {b.floored && <p className="mt-2 text-[12px] text-ink-2">{t.breakdownFloor}</p>}
    </div>
  );
}

/** Score ring (breakdown on hover/focus), the label, the counts line and the duties date. */
export function ScoreCard({ report }: { report: Report }) {
  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      aria-labelledby="score-title"
      className="z-20 flex flex-col items-center px-6 py-7 text-center"
    >
      <ScoreRing
        score={report.score}
        size={152}
        label={report.score_label || t.scoreLabel}
        className="relative"
      >
        <Breakdown report={report} />
      </ScoreRing>
      <h2 id="score-title" className="relative mt-4 text-[15px] font-medium leading-6 text-ink-1">
        {report.score_label || t.scoreLabel}
      </h2>
      <p className="relative mt-1 text-[12px] leading-5 text-ink-2">{t.scoreNote}</p>
      <p className="relative mt-4 rounded-pill bg-white/80 px-4 py-1.5 text-[14px] font-medium text-ink-1 shadow-pill">
        {countsLine(report.counts)}
      </p>
      <p className="relative mt-4 flex items-center gap-2 text-[13px] text-ink-2">
        <CalendarClock className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
        {t.dutiesNote(formatLongDate(report.duties_effective_from))}
      </p>
    </GlassCard>
  );
}
