import { useRef, type KeyboardEvent } from 'react';
import { Check, X } from 'lucide-react';
import { cn } from '../../../lib/cn';
import { scanFlow } from '../../../strings';
import { pillClasses } from '../../../ui';

export interface YesNoProps {
  /** null = not answered yet. */
  value: boolean | null;
  onChange: (value: boolean) => void;
  /** Accessible name of the question. */
  label: string;
  disabled?: boolean;
  className?: string;
}

/**
 * Two-pill yes/no radio group that can be unanswered (the shared ChipGroup always has a value).
 * Arrow keys move between the two answers.
 */
export function YesNo({ value, onChange, label, disabled, className }: YesNoProps) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const options = [
    { v: true, text: scanFlow.yes, Icon: Check },
    { v: false, text: scanFlow.no, Icon: X },
  ];
  const onKeyDown = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) return;
    e.preventDefault();
    const next = i === 0 ? 1 : 0;
    onChange(options[next].v);
    refs.current[next]?.focus();
  };

  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn('inline-flex shrink-0 gap-1.5', className)}
    >
      {options.map((o, i) => {
        const checked = value === o.v;
        const tabbable = value === null ? i === 0 : checked;
        return (
          <button
            key={o.text}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={checked}
            tabIndex={tabbable ? 0 : -1}
            disabled={disabled}
            onClick={() => onChange(o.v)}
            onKeyDown={(e) => onKeyDown(e, i)}
            className={pillClasses(checked)}
          >
            {checked && (
              <o.Icon
                className={cn('h-3.5 w-3.5', o.v ? 'text-ok-fg' : 'text-fail-fg')}
                strokeWidth={2.25}
                aria-hidden="true"
              />
            )}
            {o.text}
          </button>
        );
      })}
    </div>
  );
}
