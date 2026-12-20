import { cn } from '../lib/cn';

const SIZES = { xs: 14, sm: 22, md: 36, lg: 64, xl: 96 } as const;

export interface OrbProps {
  size?: keyof typeof SIZES | number;
  /** Slow 6s gradient shift while something is running (stops under reduced motion). */
  breathing?: boolean;
  className?: string;
  /** Accessible name; omit for a decorative orb. */
  label?: string;
}

/** The Lens orb: glossy coral-to-pink sphere with a top-left highlight and a soft glow. */
export function Orb({ size = 'md', breathing = false, className, label }: OrbProps) {
  const px = typeof size === 'number' ? size : SIZES[size];
  return (
    <span
      className={cn('lens-orb', breathing && 'lens-orb--breathing', className)}
      style={{ width: px, height: px }}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    />
  );
}
