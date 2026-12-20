import { forwardRef, type ReactNode } from 'react';
import { motion, type HTMLMotionProps } from 'framer-motion';
import { cn } from '../lib/cn';
import { hoverLift, riseItem, useMotionAllowed } from '../lib/motion';

const TAGS = {
  div: motion.div,
  section: motion.section,
  article: motion.article,
  aside: motion.aside,
  nav: motion.nav,
} as const;

export interface GlassCardProps extends Omit<HTMLMotionProps<'div'>, 'children'> {
  as?: keyof typeof TAGS;
  /** normal = 50% white (decorative); strong = 72% white (use under body text). */
  variant?: 'normal' | 'strong';
  /** 1px halftone dots fading from the top centre (hero and chat cards). */
  halftone?: boolean;
  /** Join a parent <Stagger> entrance (fade in, rise 8px). */
  rise?: boolean;
  /** Lift 2px on hover (for clickable cards). */
  lift?: boolean;
  /** card = 28px (default), tile = 24px, pill = fully rounded. */
  radius?: 'card' | 'tile' | 'pill';
  children?: ReactNode;
}

/** Frosted-glass card, radius 28px. Falls back to 90% white where backdrop-filter is missing. */
export const GlassCard = forwardRef<HTMLDivElement, GlassCardProps>(function GlassCard(
  {
    as = 'div',
    variant = 'normal',
    halftone,
    rise = true,
    lift,
    radius = 'card',
    className,
    children,
    ...rest
  },
  ref,
) {
  const motionAllowed = useMotionAllowed();
  const Comp = TAGS[as] as typeof motion.div;
  return (
    <Comp
      ref={ref}
      variants={rise ? riseItem : undefined}
      whileHover={lift && motionAllowed ? hoverLift : undefined}
      className={cn(
        'relative',
        radius === 'card' ? 'rounded-card' : radius === 'tile' ? 'rounded-tile' : 'rounded-pill',
        variant === 'strong' ? 'glass-strong' : 'glass',
        lift && 'transition-shadow hover:shadow-lift',
        className,
      )}
      {...rest}
    >
      {halftone && <span className="halftone-layer" aria-hidden="true" />}
      {children}
    </Comp>
  );
});
