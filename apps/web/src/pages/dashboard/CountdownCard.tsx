import { Link } from 'react-router-dom';
import { CalendarClock } from 'lucide-react';
import { countdownText } from '../../lib/countdown';
import { dashboard as t } from '../../strings';
import { GlassCard, SectionLabel, Skeleton } from '../../ui';

export function CountdownCard({ effectiveDate }: { effectiveDate: string | undefined }) {
  const c = effectiveDate ? countdownText(effectiveDate) : null;
  return (
    <GlassCard
      as="section"
      variant="strong"
      aria-labelledby="countdown-title"
      className="flex items-center gap-5 px-6 py-5"
    >
      <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent">
        <CalendarClock className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1">
        <SectionLabel as="h2" id="countdown-title">
          {t.countdownTitle}
        </SectionLabel>
        {!c ? (
          <div className="mt-2 flex flex-col gap-2" aria-busy="true">
            <Skeleton shape="block" className="h-7 w-28" />
            <Skeleton className="w-3/4" />
          </div>
        ) : (
          <p className="mt-1 flex flex-col text-body text-ink-2">
            {c.big && (
              <span className="text-[28px] font-semibold leading-9 tracking-[-0.01em] text-ink-1">
                {c.big}
              </span>
            )}
            <span>{c.line}</span>
          </p>
        )}
      </div>
      <Link
        to="/rules"
        className="hidden shrink-0 rounded-pill px-3 py-1.5 text-[13px] font-medium text-ink-2 hover:bg-white/60 hover:text-ink-1 sm:inline-block"
      >
        {t.countdownLink}
      </Link>
    </GlassCard>
  );
}
