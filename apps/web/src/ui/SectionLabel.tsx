import type { ReactNode } from 'react';
import { cn } from '../lib/cn';

export interface SectionLabelProps {
  as?: 'p' | 'span' | 'h2' | 'h3' | 'div';
  id?: string;
  children: ReactNode;
  className?: string;
}

/** 11px uppercase label, letter-spacing 0.08em, --text-label. */
export function SectionLabel({ as: Tag = 'p', id, children, className }: SectionLabelProps) {
  return (
    <Tag id={id} className={cn('section-label', className)}>
      {children}
    </Tag>
  );
}
