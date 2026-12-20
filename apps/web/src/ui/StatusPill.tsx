import {
  CircleCheck,
  CircleHelp,
  CircleMinus,
  CircleX,
  Info,
  ShieldQuestion,
  StickyNote,
  TriangleAlert,
  type LucideIcon,
} from 'lucide-react';
import { cn } from '../lib/cn';
import { statusWords } from '../strings';

export type Status = keyof typeof statusWords;

type Tone = 'ok' | 'flag' | 'fail' | 'info';

const STATUS: Record<Status, { icon: LucideIcon; tone: Tone }> = {
  ok: { icon: CircleCheck, tone: 'ok' },
  pass: { icon: CircleCheck, tone: 'ok' },
  flag: { icon: TriangleAlert, tone: 'flag' },
  remove: { icon: CircleMinus, tone: 'fail' },
  fail: { icon: CircleX, tone: 'fail' },
  unclear: { icon: CircleHelp, tone: 'info' },
  check_exemption: { icon: ShieldQuestion, tone: 'flag' },
  info: { icon: Info, tone: 'info' },
  note: { icon: StickyNote, tone: 'info' },
};

const TONES: Record<Tone, string> = {
  ok: 'bg-ok-bg text-ok-fg',
  flag: 'bg-flag-bg text-flag-fg',
  fail: 'bg-fail-bg text-fail-fg',
  info: 'bg-info-bg text-info-fg',
};

export interface StatusPillProps {
  status: Status;
  /** Override the word (keep it short); the icon always stays. */
  label?: string;
  size?: 'sm' | 'md';
  className?: string;
}

/** Status is never shown by colour alone: always an icon and a word. */
export function StatusPill({ status, label, size = 'md', className }: StatusPillProps) {
  const { icon: Icon, tone } = STATUS[status];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-pill font-medium whitespace-nowrap',
        size === 'sm' ? 'h-6 px-2.5 text-[12px]' : 'h-7 px-3 text-[13px]',
        TONES[tone],
        className,
      )}
    >
      <Icon
        className={size === 'sm' ? 'h-3.5 w-3.5' : 'h-4 w-4'}
        strokeWidth={1.75}
        aria-hidden="true"
      />
      {label ?? statusWords[status]}
    </span>
  );
}
