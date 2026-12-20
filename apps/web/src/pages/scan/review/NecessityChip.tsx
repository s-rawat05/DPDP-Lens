import { CircleCheck, CircleHelp, CircleMinus, CircleSlash } from 'lucide-react';
import type { Necessity } from '../../../api/types';
import { scanLabels } from '../../../strings';
import { Badge, type BadgeTone } from '../../../ui';

const LOOK: Record<Necessity, { tone: BadgeTone; Icon: typeof CircleCheck }> = {
  needed: { tone: 'ok', Icon: CircleCheck },
  conditional: { tone: 'flag', Icon: CircleHelp },
  excessive: { tone: 'fail', Icon: CircleMinus },
  not_applicable: { tone: 'neutral', Icon: CircleSlash },
};

/** needed / conditional / excessive as an icon + word chip (never colour alone). */
export function NecessityChip({ value, className }: { value: Necessity; className?: string }) {
  const { tone, Icon } = LOOK[value];
  return (
    <Badge
      tone={tone}
      className={className}
      icon={<Icon className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
    >
      {scanLabels.necessity[value]}
    </Badge>
  );
}
