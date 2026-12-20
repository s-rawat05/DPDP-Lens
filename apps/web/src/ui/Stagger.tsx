import type { ReactNode } from 'react';
import { motion, type HTMLMotionProps } from 'framer-motion';
import { riseItem, staggerContainer, useMotionAllowed } from '../lib/motion';

export interface StaggerProps extends Omit<HTMLMotionProps<'div'>, 'children'> {
  children?: ReactNode;
}

/** Orchestrates the entrance of its <GlassCard rise> / <Rise> children (40ms stagger). */
export function Stagger({ children, ...rest }: StaggerProps) {
  const motionAllowed = useMotionAllowed();
  return (
    <motion.div
      variants={staggerContainer}
      initial={motionAllowed ? 'hidden' : false}
      animate="visible"
      {...rest}
    >
      {children}
    </motion.div>
  );
}

/** A plain element that joins a parent <Stagger> entrance. */
export function Rise({ children, ...rest }: StaggerProps) {
  return (
    <motion.div variants={riseItem} {...rest}>
      {children}
    </motion.div>
  );
}
