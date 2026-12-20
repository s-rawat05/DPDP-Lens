import { forwardRef, useId, type InputHTMLAttributes, type ReactNode } from 'react';
import { cn } from '../lib/cn';

export interface PillInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'size'> {
  /** Accessible label (visually hidden). */
  label: string;
  icon?: ReactNode;
  /** Content inside the pill on the right, e.g. a submit button. */
  trailing?: ReactNode;
  /** sm = 36px (top bar search), md = 44px, lg = 56px (hero). */
  size?: 'sm' | 'md' | 'lg';
  tone?: 'glass' | 'white';
  invalid?: boolean;
  containerClassName?: string;
}

/** Pill-shaped input for search, links and questions. */
export const PillInput = forwardRef<HTMLInputElement, PillInputProps>(function PillInput(
  {
    label,
    icon,
    trailing,
    size = 'md',
    tone = 'glass',
    invalid,
    containerClassName,
    className,
    id,
    ...rest
  },
  ref,
) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <div
      className={cn(
        'flex w-full items-center gap-2.5 rounded-pill',
        size === 'lg'
          ? 'h-14 pl-5 pr-1.5'
          : size === 'md'
            ? 'h-11 pl-4 pr-1.5'
            : 'h-icon pl-3.5 pr-1',
        tone === 'glass' ? 'glass-strong' : 'bg-white shadow-pill border border-white',
        'focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent',
        invalid && 'outline outline-2 outline-offset-2 outline-[color:var(--fail-fg)]',
        containerClassName,
      )}
    >
      <label htmlFor={inputId} className="sr-only">
        {label}
      </label>
      {icon && (
        <span className="flex shrink-0 text-ink-2" aria-hidden="true">
          {icon}
        </span>
      )}
      <input
        ref={ref}
        id={inputId}
        aria-invalid={invalid || undefined}
        className={cn(
          'min-w-0 flex-1 text-ellipsis bg-transparent text-ink-1 placeholder:text-ink-label focus-visible:outline-none',
          size === 'lg' ? 'text-[15px]' : size === 'md' ? 'text-sm' : 'text-[13px]',
          !trailing && 'pr-3',
          className,
        )}
        {...rest}
      />
      {trailing}
    </div>
  );
});
