import type { ReactNode } from 'react';
import { FlaskConical, Languages, ShieldAlert } from 'lucide-react';
import { cn } from '../lib/cn';
import { common } from '../strings';

export type BadgeTone = 'neutral' | 'info' | 'flag' | 'ok' | 'fail' | 'accent';

const TONES: Record<BadgeTone, string> = {
  neutral: 'bg-white/75 text-ink-2 border border-[color:var(--hairline)]',
  info: 'bg-info-bg text-info-fg',
  flag: 'bg-flag-bg text-flag-fg',
  ok: 'bg-ok-bg text-ok-fg',
  fail: 'bg-fail-bg text-fail-fg',
  accent: 'bg-accent-soft text-[#A8431B]',
};

export interface BadgeProps {
  tone?: BadgeTone;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
  title?: string;
}

export function Badge({ tone = 'neutral', icon, children, className, title }: BadgeProps) {
  return (
    <span
      title={title}
      className={cn(
        'inline-flex h-6 items-center gap-1 rounded-pill px-2.5 text-[12px] font-medium whitespace-nowrap',
        TONES[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  );
}

const iconCls = 'h-3.5 w-3.5';

export function UnverifiedRuleBadge({ className }: { className?: string }) {
  return (
    <Badge
      tone="flag"
      className={className}
      icon={<ShieldAlert className={iconCls} strokeWidth={1.75} aria-hidden="true" />}
    >
      {common.unverifiedRule}
    </Badge>
  );
}

export function SampleBadge({ className }: { className?: string }) {
  return (
    <Badge
      tone="info"
      className={className}
      icon={<FlaskConical className={iconCls} strokeWidth={1.75} aria-hidden="true" />}
    >
      {common.sample}
    </Badge>
  );
}

export function ReviewTranslationBadge({ className }: { className?: string }) {
  return (
    <Badge
      tone="accent"
      className={className}
      icon={<Languages className={iconCls} strokeWidth={1.75} aria-hidden="true" />}
    >
      {common.reviewTranslation}
    </Badge>
  );
}
