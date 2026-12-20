import { Construction } from 'lucide-react';
import { common } from '../strings';
import { GlassCard, SectionLabel } from '../ui';

/** Temporary page body used by placeholder routes until their owners build them. */
export function ComingSoon({ title }: { title: string }) {
  return (
    <GlassCard
      as="section"
      variant="strong"
      rise={false}
      className="flex flex-col items-start gap-3 px-8 py-10"
    >
      <SectionLabel>{common.comingSoon}</SectionLabel>
      <h1 className="text-[24px] font-medium leading-8 text-ink-1">{title}</h1>
      <p className="flex items-center gap-2 text-body text-ink-2">
        <Construction className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
        {common.comingSoonBody}
      </p>
    </GlassCard>
  );
}
