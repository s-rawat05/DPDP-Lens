import { forwardRef, useId, type ReactNode, type SelectHTMLAttributes } from 'react';
import { ChevronDown } from 'lucide-react';
import { cn } from '../lib/cn';
import { controlClasses, errorId, hintId } from './classes';
import { Field } from './Field';

export interface SelectOption<T extends string = string> {
  value: T;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'children'> {
  options: SelectOption[];
  /** Visible label; omit only when the control is labelled elsewhere (then pass aria-label). */
  label?: ReactNode;
  hint?: ReactNode;
  error?: string;
  placeholder?: string;
  fieldClassName?: string;
}

/** Native select (fully keyboard and screen-reader friendly) in the glass style. */
export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { options, label, hint, error, placeholder, id, className, fieldClassName, ...rest },
  ref,
) {
  const autoId = useId();
  const selectId = id ?? autoId;
  const control = (
    <div className="relative">
      <select
        ref={ref}
        id={selectId}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId(selectId) : hint ? hintId(selectId) : undefined}
        className={controlClasses(Boolean(error), cn('h-11 appearance-none pr-10', className))}
        {...rest}
      >
        {placeholder && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {options.map((o) => (
          <option key={o.value} value={o.value} disabled={o.disabled}>
            {o.label}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-2"
        strokeWidth={1.75}
        aria-hidden="true"
      />
    </div>
  );
  if (!label) return control;
  return (
    <Field id={selectId} label={label} hint={hint} error={error} className={fieldClassName}>
      {control}
    </Field>
  );
});
