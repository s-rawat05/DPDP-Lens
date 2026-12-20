import { useContext, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { TopbarSlotContext } from './topbarSlot';

/** Renders its children in the left part of the top bar. */
export function TopbarSlot({ children }: { children: ReactNode }) {
  const el = useContext(TopbarSlotContext);
  return el ? createPortal(children, el) : null;
}
