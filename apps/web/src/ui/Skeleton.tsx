import { cn } from '../lib/cn';

export interface SkeletonProps {
  className?: string;
  /** Rounded shape preset. */
  /** line = 14px text line; block = no preset height (size it with className). */
  shape?: 'line' | 'block' | 'pill' | 'card' | 'circle';
}

const SHAPES = {
  line: 'h-3.5 rounded-full',
  block: 'rounded-xl',
  pill: 'h-pill rounded-pill',
  card: 'rounded-card',
  circle: 'rounded-full',
} as const;

/** Placeholder block while data loads (shimmer stops under reduced motion). */
export function Skeleton({ className, shape = 'line' }: SkeletonProps) {
  return <span className={cn('skeleton block', SHAPES[shape], className)} aria-hidden="true" />;
}
