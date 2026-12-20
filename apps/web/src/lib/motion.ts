import { useReducedMotion, type Variants } from 'framer-motion';

const EASE = [0.22, 1, 0.36, 1] as const;

/** Cards fade in and rise 8px, staggered 40ms (docs/SPEC.md section 14). */
export const staggerContainer: Variants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.04 } },
};

export const riseItem: Variants = {
  hidden: { opacity: 0, y: 8 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.42, ease: EASE } },
};

/** Hover lift of 2px; null when the user asked for reduced motion. */
export const hoverLift = { y: -2, transition: { duration: 0.18, ease: EASE } };

/** True when animations should run (the user has not asked for reduced motion). */
export function useMotionAllowed(): boolean {
  return !useReducedMotion();
}
