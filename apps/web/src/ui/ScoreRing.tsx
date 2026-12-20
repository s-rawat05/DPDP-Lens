import { useId, type ReactNode } from 'react';
import { cn } from '../lib/cn';

export interface ScoreRingProps {
  /** 0-100; values outside are clamped. */
  score: number;
  size?: number;
  stroke?: number;
  /** Accessible name prefix, e.g. "Readiness score". */
  label?: string;
  /** Hover / focus popover content (e.g. the score breakdown). */
  children?: ReactNode;
  className?: string;
}

/** SVG ring with a coral-to-lavender arc and the number in the centre. */
export function ScoreRing({
  score,
  size = 136,
  stroke = 12,
  label = 'Readiness score',
  children,
  className,
}: ScoreRingProps) {
  const id = useId();
  const value = Math.max(0, Math.min(100, Math.round(score)));
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const gradientId = `${id}-arc`;
  const popoverId = `${id}-breakdown`;
  const hasPopover = Boolean(children);

  return (
    <div
      className={cn('group relative inline-flex rounded-full', className)}
      tabIndex={hasPopover ? 0 : undefined}
      aria-describedby={hasPopover ? popoverId : undefined}
    >
      <div
        role="img"
        aria-label={`${label}: ${value} out of 100`}
        className="relative"
        style={{ width: size, height: size }}
      >
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#F0785A" />
              <stop offset="55%" stopColor="#F3A6B5" />
              <stop offset="100%" stopColor="#B49AE8" />
            </linearGradient>
          </defs>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke="rgba(43,42,51,0.08)"
            strokeWidth={stroke}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke={`url(#${gradientId})`}
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={`${(value / 100) * c} ${c}`}
            transform={`rotate(-90 ${size / 2} ${size / 2})`}
            className="transition-[stroke-dasharray] duration-700 ease-out"
          />
        </svg>
        <span
          className="absolute inset-0 flex flex-col items-center justify-center"
          aria-hidden="true"
        >
          <span className="text-[34px] font-semibold leading-none text-ink-1">{value}</span>
          <span className="mt-1 text-[12px] text-ink-2">/100</span>
        </span>
      </div>
      {hasPopover && (
        <div
          id={popoverId}
          role="tooltip"
          className={cn(
            'glass-strong pointer-events-none absolute left-1/2 top-full z-30 mt-3 w-72 -translate-x-1/2 rounded-[20px] p-4',
            'opacity-0 transition-opacity duration-150',
            'group-hover:pointer-events-auto group-hover:opacity-100 group-focus-within:pointer-events-auto group-focus-within:opacity-100',
          )}
        >
          {children}
        </div>
      )}
    </div>
  );
}
