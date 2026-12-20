import type { ReactNode } from 'react';
import { cn } from '../lib/cn';
import { common, states } from '../strings';
import { Button } from './Button';
import { GlassCard } from './GlassCard';
import { Orb } from './Orb';

interface StateProps {
  title?: ReactNode;
  body?: ReactNode;
  action?: ReactNode;
  className?: string;
  /** Render without the glass card (when already inside one). */
  bare?: boolean;
}

function Frame({
  bare,
  className,
  children,
  role,
  live,
}: {
  bare?: boolean;
  className?: string;
  children: ReactNode;
  role?: string;
  live?: 'polite' | 'assertive';
}) {
  const inner = (
    <div className="flex flex-col items-center gap-3 px-6 py-10 text-center">{children}</div>
  );
  if (bare) {
    return (
      <div role={role} aria-live={live} className={className}>
        {inner}
      </div>
    );
  }
  return (
    <GlassCard variant="strong" role={role} aria-live={live} className={cn('w-full', className)}>
      {inner}
    </GlassCard>
  );
}

/** Friendly "nothing here yet" with the orb and one clear next action. */
export function EmptyState({
  title = states.emptyTitle,
  body,
  action,
  className,
  bare,
}: StateProps) {
  return (
    <Frame bare={bare} className={className}>
      <Orb size="lg" />
      <h2 className="mt-2 text-title font-medium text-ink-1">{title}</h2>
      {body && <p className="max-w-md text-body text-ink-2">{body}</p>}
      {action && <div className="mt-2">{action}</div>}
    </Frame>
  );
}

/** Plain-language error with an optional retry. Never shows a stack trace. */
export function ErrorState({
  title = states.errorTitle,
  body = common.genericError,
  action,
  onRetry,
  className,
  bare,
}: StateProps & { onRetry?: () => void }) {
  return (
    <Frame bare={bare} className={className} role="alert">
      <span className="relative">
        <Orb size="lg" className="opacity-70 grayscale-[35%]" />
      </span>
      <h2 className="mt-2 text-title font-medium text-ink-1">{title}</h2>
      {body && <p className="max-w-md text-body text-ink-2">{body}</p>}
      <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
        {onRetry && (
          <Button variant="soft" onClick={onRetry}>
            {common.retry}
          </Button>
        )}
        {action}
      </div>
    </Frame>
  );
}

/** Loading with the breathing orb (static under reduced motion). */
export function LoadingState({ title = common.loading, body, className, bare }: StateProps) {
  return (
    <Frame bare={bare} className={className} role="status" live="polite">
      <Orb size="lg" breathing />
      <p className="mt-2 text-[15px] font-medium text-ink-1">{title}</p>
      {body && <p className="max-w-md text-body text-ink-2">{body}</p>}
    </Frame>
  );
}
