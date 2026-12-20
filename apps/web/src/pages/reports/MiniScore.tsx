import { useId } from 'react';
import { cn } from '../../lib/cn';

/** Small score ring for list rows (the shared ScoreRing's number is sized for hero cards). */
export function MiniScore({
  score,
  size = 52,
  className,
}: {
  score: number;
  size?: number;
  className?: string;
}) {
  const gradientId = `${useId()}-arc`;
  const value = Math.max(0, Math.min(100, Math.round(score)));
  const stroke = 5;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  return (
    <span
      role="img"
      aria-label={`${value} out of 100`}
      className={cn('relative inline-flex shrink-0 items-center justify-center', className)}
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
          fill="rgba(255,255,255,0.7)"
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
        />
      </svg>
      <span className="absolute text-[15px] font-semibold text-ink-1" aria-hidden="true">
        {value}
      </span>
    </span>
  );
}
