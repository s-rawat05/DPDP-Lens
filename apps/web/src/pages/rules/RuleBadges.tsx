import { BadgeCheck, BookMarked } from 'lucide-react';
import type { Level, RuleRef } from '../../api/types';
import { levelLabels, rulesText as t } from '../../strings';
import { Badge, UnverifiedRuleBadge, type BadgeTone } from '../../ui';
import { shortInstrument } from './links';

const LEVEL_TONES: Record<Level, BadgeTone> = { must: 'accent', should: 'flag', advisory: 'info' };

/** Must / Should / Advisory, always as a word. */
export function LevelBadge({ level }: { level: Level }) {
  return (
    <Badge tone={LEVEL_TONES[level]} className="font-semibold">
      {levelLabels[level]}
    </Badge>
  );
}

/** "Unverified rule" until a reviewer fills in verified_by. */
export function VerifiedBadge({ verifiedBy }: { verifiedBy: string | null }) {
  if (!verifiedBy) return <UnverifiedRuleBadge />;
  return (
    <Badge
      tone="ok"
      icon={<BadgeCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
    >
      {t.verifiedBy(verifiedBy)}
    </Badge>
  );
}

/** One chip per legal reference, e.g. "Act · Section 6(4)". */
export function ProvisionChips({
  refs,
  label = t.references,
}: {
  refs: RuleRef[];
  label?: string;
}) {
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label={label}>
      {refs.map((r) => (
        <li
          key={`${r.instrument}-${r.provision}`}
          title={[r.instrument, r.provision, r.note].filter(Boolean).join(', ')}
          className="inline-flex h-7 items-center gap-1.5 rounded-pill bg-info-bg px-3 text-[12px] font-medium text-info-fg"
        >
          <BookMarked className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          {shortInstrument(r.instrument)} · {r.provision}
        </li>
      ))}
    </ul>
  );
}
