import type { ReactNode } from 'react';
import { GlassCard } from '../../ui';

export interface PageHeaderProps {
  title: ReactNode;
  intro?: ReactNode;
  /** Small line or badges under the intro. */
  meta?: ReactNode;
  /** Buttons on the right (wrap below on narrow screens). */
  actions?: ReactNode;
  className?: string;
}

/** Page title card used by the admin screens (ledger, rules, org, notices, settings). */
export function PageHeader({ title, intro, meta, actions, className }: PageHeaderProps) {
  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      className={`flex flex-wrap items-end gap-x-6 gap-y-4 px-6 py-6 sm:px-7 ${className ?? ''}`}
    >
      <div className="relative min-w-0 flex-1 basis-[320px]">
        <h1 className="text-[26px] font-medium leading-9 text-ink-1">{title}</h1>
        {intro && <p className="mt-1.5 max-w-[640px] text-body text-ink-2">{intro}</p>}
        {meta && <div className="mt-3 flex flex-wrap items-center gap-2">{meta}</div>}
      </div>
      {actions && <div className="relative flex flex-wrap items-center gap-2.5">{actions}</div>}
    </GlassCard>
  );
}
