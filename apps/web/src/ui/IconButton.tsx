import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { cn } from '../lib/cn';
import { iconButtonClasses } from './classes';

export interface IconButtonProps extends Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  'aria-label'
> {
  /** Required accessible name (the button only shows an icon). */
  label: string;
  icon: ReactNode;
  /** Small orange dot, e.g. unread notifications. */
  dot?: boolean;
  tone?: 'glass' | 'white';
}

/** 36px round glass icon button. */
export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { label, icon, dot, tone = 'glass', className, type = 'button', ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      aria-label={label}
      title={label}
      className={cn(iconButtonClasses(tone), className)}
      {...rest}
    >
      {icon}
      {dot && (
        <span
          className="absolute right-[7px] top-[7px] h-2 w-2 rounded-full bg-accent ring-2 ring-white"
          aria-hidden="true"
        />
      )}
    </button>
  );
});
