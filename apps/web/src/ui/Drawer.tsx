import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { X } from 'lucide-react';
import { cn } from '../lib/cn';
import { useMotionAllowed } from '../lib/motion';
import { common } from '../strings';
import { IconButton } from './IconButton';

const FOCUSABLE =
  'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';

export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  /** Small line under the title. */
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  side?: 'right' | 'left';
  /** Panel width: sm 320px (navigation), md 520px (default), lg 680px. */
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

/** Modal side panel: slides in, traps focus, closes on Esc or backdrop click, restores focus. */
export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
  footer,
  side = 'right',
  size = 'md',
  className,
}: DrawerProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);
  const motionAllowed = useMotionAllowed();
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return undefined;
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const { overflow } = document.body.style;
    document.body.style.overflow = 'hidden';
    const t = window.setTimeout(() => {
      const first = panelRef.current?.querySelector<HTMLElement>(FOCUSABLE);
      (first ?? panelRef.current)?.focus();
    }, 0);
    return () => {
      window.clearTimeout(t);
      document.body.style.overflow = overflow;
      previouslyFocused?.focus?.();
    };
  }, [open]);

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      onCloseRef.current();
      return;
    }
    if (e.key !== 'Tab' || !panelRef.current) return;
    const items = Array.from(panelRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
    if (items.length === 0) {
      e.preventDefault();
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  const offscreen = side === 'right' ? '100%' : '-100%';
  const transition = motionAllowed
    ? { type: 'tween' as const, duration: 0.28, ease: [0.22, 1, 0.36, 1] }
    : { duration: 0 };

  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50" onKeyDown={onKeyDown}>
          <motion.div
            className="absolute inset-0 bg-[rgba(43,42,51,0.18)] backdrop-blur-[2px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={transition}
            onClick={() => onCloseRef.current()}
            aria-hidden="true"
          />
          <motion.div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            tabIndex={-1}
            initial={{ x: offscreen }}
            animate={{ x: 0 }}
            exit={{ x: offscreen }}
            transition={transition}
            className={cn(
              'glass-strong absolute top-0 flex h-full w-full flex-col',
              size === 'sm' ? 'max-w-[320px]' : size === 'md' ? 'max-w-[520px]' : 'max-w-[680px]',
              side === 'right' ? 'right-0 rounded-l-card' : 'left-0 rounded-r-card',
              className,
            )}
          >
            <header className="flex items-start gap-3 px-6 pb-4 pt-6">
              <div className="min-w-0 flex-1">
                <h2 id={titleId} className="text-title font-medium text-ink-1">
                  {title}
                </h2>
                {subtitle && <div className="mt-1 text-body text-ink-2">{subtitle}</div>}
              </div>
              <IconButton
                label={common.close}
                icon={<X className="h-4 w-4" strokeWidth={1.75} />}
                onClick={() => onCloseRef.current()}
                tone="white"
              />
            </header>
            <div className="min-h-0 flex-1 overflow-y-auto px-6 pb-6">{children}</div>
            {footer && <footer className="border-t border-white/70 px-6 py-4">{footer}</footer>}
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
