import { LayoutGroup, motion } from 'framer-motion';
import { Check, Hand, TriangleAlert } from 'lucide-react';
import type { StepName, StepState } from '../api/types';
import { cn } from '../lib/cn';
import { useMotionAllowed } from '../lib/motion';
import { focusStepIndex, STEP_ORDER } from '../lib/scanSteps';
import { stepLabels, stepStateLabels } from '../strings';
import { Orb } from './Orb';

export interface StepperProps {
  states: Record<StepName, StepState>;
  /** Latest message per step, e.g. "Found 6 fields". */
  messages?: Partial<Record<StepName, string>>;
  label?: string;
  className?: string;
}

const STATE_TEXT: Record<StepState, string> = {
  pending: 'text-ink-label',
  active: 'text-ink-1',
  done: 'text-ok-fg',
  waiting: 'text-flag-fg',
  error: 'text-fail-fg',
};

function StepMarker({ state, index }: { state: StepState; index: number }) {
  const base = 'flex h-11 w-11 items-center justify-center rounded-full';
  if (state === 'done')
    return (
      <span className={cn(base, 'bg-ok-bg text-ok-fg')}>
        <Check className="h-5 w-5" strokeWidth={2} aria-hidden="true" />
      </span>
    );
  if (state === 'error')
    return (
      <span className={cn(base, 'bg-fail-bg text-fail-fg')}>
        <TriangleAlert className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
      </span>
    );
  if (state === 'waiting')
    return (
      <span className={cn(base, 'bg-flag-bg text-flag-fg')}>
        <Hand className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
      </span>
    );
  return (
    <span
      className={cn(
        base,
        'border border-[color:var(--hairline)] bg-white/50 text-[13px] font-medium text-ink-label',
      )}
    >
      {index + 1}
    </span>
  );
}

/** Five steps Scan -> Classify -> Check -> Fix -> Prove; the orb travels to the current step. */
export function Stepper({ states, messages, label = 'Scan progress', className }: StepperProps) {
  const motionAllowed = useMotionAllowed();
  const focus = focusStepIndex(states);

  return (
    <LayoutGroup>
      <ol aria-label={label} className={cn('grid grid-cols-5 gap-2', className)}>
        {STEP_ORDER.map((name, i) => {
          const state = states[name];
          const isFocus = i === focus;
          return (
            <li
              key={name}
              className="relative flex flex-col items-center text-center"
              aria-current={isFocus ? 'step' : undefined}
            >
              {i > 0 && (
                <span
                  className={cn(
                    'absolute top-[21px] h-[2px] rounded-full',
                    states[STEP_ORDER[i - 1]] === 'done'
                      ? 'bg-gradient-to-r from-orb-coral to-orb-pink'
                      : 'bg-[color:var(--hairline)]',
                  )}
                  style={{ left: 'calc(-50% + 20px)', right: 'calc(50% + 28px)' }}
                  aria-hidden="true"
                />
              )}
              <span className="relative z-10 flex h-11 w-11 items-center justify-center">
                {isFocus && state !== 'done' && state !== 'error' ? (
                  motionAllowed ? (
                    <motion.span
                      layoutId="stepper-orb"
                      transition={{ type: 'spring', stiffness: 220, damping: 26 }}
                      className="flex"
                    >
                      <Orb size={40} breathing={state === 'active'} />
                    </motion.span>
                  ) : (
                    <Orb size={40} />
                  )
                ) : (
                  <StepMarker state={state} index={i} />
                )}
              </span>
              <span className="mt-2 text-[14px] font-medium text-ink-1">{stepLabels[name]}</span>
              <span className={cn('text-[12px] leading-4', STATE_TEXT[state])}>
                {stepStateLabels[state]}
              </span>
              {messages?.[name] && (
                <span className="mt-1 line-clamp-2 text-[12px] leading-4 text-ink-2">
                  {messages[name]}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </LayoutGroup>
  );
}
