import { useCallback, useMemo, useRef, useState, type ReactNode } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { CircleCheck, CircleX, Info, X } from 'lucide-react';
import { cn } from '../lib/cn';
import { useMotionAllowed } from '../lib/motion';
import { common } from '../strings';
import { ToastContext, type ToastTone } from './useToast';

interface ToastItem {
  id: number;
  tone: ToastTone;
  message: string;
}

const ICONS = { info: Info, success: CircleCheck, error: CircleX } as const;
const TONES = { info: 'text-info-fg', success: 'text-ok-fg', error: 'text-fail-fg' } as const;

/** Simple toast stack, announced politely to screen readers. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const motionAllowed = useMotionAllowed();

  const dismiss = useCallback(
    (id: number) => setItems((all) => all.filter((t) => t.id !== id)),
    [],
  );
  const show = useCallback(
    (message: string, tone: ToastTone = 'info') => {
      const id = nextId.current++;
      setItems((all) => [...all.slice(-2), { id, tone, message }]);
      window.setTimeout(() => dismiss(id), tone === 'error' ? 7000 : 4000);
    },
    [dismiss],
  );
  const api = useMemo(() => ({ show }), [show]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        aria-live="polite"
        role="status"
        className="pointer-events-none fixed bottom-5 right-5 z-[60] flex w-[min(380px,calc(100vw-2.5rem))] flex-col gap-2"
      >
        <AnimatePresence initial={false}>
          {items.map((t) => {
            const Icon = ICONS[t.tone];
            return (
              <motion.div
                key={t.id}
                initial={motionAllowed ? { opacity: 0, y: 8 } : false}
                animate={{ opacity: 1, y: 0 }}
                exit={motionAllowed ? { opacity: 0, y: 8 } : { opacity: 0 }}
                className="glass-strong pointer-events-auto flex items-start gap-3 rounded-[20px] px-4 py-3"
              >
                <Icon
                  className={cn('mt-0.5 h-4 w-4 shrink-0', TONES[t.tone])}
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <p className="flex-1 text-body text-ink-1">{t.message}</p>
                <button
                  type="button"
                  onClick={() => dismiss(t.id)}
                  aria-label={common.close}
                  className="rounded-full p-0.5 text-ink-2 hover:text-ink-1"
                >
                  <X className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                </button>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}
