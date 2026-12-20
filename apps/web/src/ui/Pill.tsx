import {
  forwardRef,
  useRef,
  type ButtonHTMLAttributes,
  type KeyboardEvent,
  type ReactNode,
} from 'react';
import { cn } from '../lib/cn';
import { pillClasses } from './classes';

export interface PillProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  active?: boolean;
  icon?: ReactNode;
  /** Let long text wrap onto several lines (the pill grows taller). */
  multiline?: boolean;
}

/** 34px chip. Active = solid white with a soft shadow; inactive = transparent with a hairline. */
export const Pill = forwardRef<HTMLButtonElement, PillProps>(function Pill(
  { active = false, icon, multiline = false, className, children, type = 'button', ...rest },
  ref,
) {
  return (
    <button ref={ref} type={type} className={pillClasses(active, className, multiline)} {...rest}>
      {icon}
      {children}
    </button>
  );
});

export interface ChipOption<T extends string> {
  value: T;
  label: string;
  icon?: ReactNode;
}

export interface ChipGroupProps<T extends string> {
  options: ChipOption<T>[];
  value: T;
  onChange: (value: T) => void;
  /** Accessible name of the group. */
  label: string;
  className?: string;
}

/** A single-choice row of pills (radio group with arrow-key navigation). */
export function ChipGroup<T extends string>({
  options,
  value,
  onChange,
  label,
  className,
}: ChipGroupProps<T>) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (e: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const last = options.length - 1;
    const next =
      e.key === 'ArrowRight' || e.key === 'ArrowDown'
        ? index === last
          ? 0
          : index + 1
        : e.key === 'ArrowLeft' || e.key === 'ArrowUp'
          ? index === 0
            ? last
            : index - 1
          : e.key === 'Home'
            ? 0
            : e.key === 'End'
              ? last
              : -1;
    if (next < 0) return;
    e.preventDefault();
    onChange(options[next].value);
    refs.current[next]?.focus();
  };

  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn('flex flex-wrap items-center gap-2', className)}
    >
      {options.map((opt, i) => {
        const checked = opt.value === value;
        return (
          <Pill
            key={opt.value}
            ref={(el) => {
              refs.current[i] = el;
            }}
            role="radio"
            aria-checked={checked}
            tabIndex={checked ? 0 : -1}
            active={checked}
            icon={opt.icon}
            onClick={() => onChange(opt.value)}
            onKeyDown={(e) => onKeyDown(e, i)}
          >
            {opt.label}
          </Pill>
        );
      })}
    </div>
  );
}
