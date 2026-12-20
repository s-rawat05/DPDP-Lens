import { useId, type ReactNode } from 'react';
import { cn } from '../lib/cn';

export interface ToggleProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: ReactNode;
  description?: ReactNode;
  disabled?: boolean;
  className?: string;
}

/** On/off switch (role="switch"). The label is always visible. */
export function Toggle({
  checked,
  onChange,
  label,
  description,
  disabled,
  className,
}: ToggleProps) {
  const id = useId();
  return (
    <div className={cn('flex items-center gap-3', className)}>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-describedby={description ? `${id}-desc` : undefined}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          'relative inline-flex h-[26px] w-[46px] shrink-0 items-center rounded-pill border transition-colors duration-200',
          checked ? 'border-accent bg-accent' : 'border-[color:var(--hairline)] bg-white/70',
          disabled && 'opacity-55',
        )}
      >
        <span
          className={cn(
            'inline-block h-5 w-5 rounded-full bg-white shadow-pill transition-transform duration-200',
            checked ? 'translate-x-[22px]' : 'translate-x-[3px]',
          )}
          aria-hidden="true"
        />
      </button>
      <span className="flex flex-col">
        <label htmlFor={id} className="text-[14px] font-medium text-ink-1">
          {label}
        </label>
        {description && (
          <span id={`${id}-desc`} className="text-[12px] leading-5 text-ink-2">
            {description}
          </span>
        )}
      </span>
    </div>
  );
}
