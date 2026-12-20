/** Shared class-name and id helpers for the UI primitives (kept apart for fast refresh). */
import { cn } from '../lib/cn';

export type ButtonVariant = 'primary' | 'ghost' | 'soft' | 'round';
export type ButtonSize = 'sm' | 'md' | 'lg';

const BASE =
  'inline-flex items-center justify-center gap-2 font-medium whitespace-nowrap select-none ' +
  'transition-[background-color,box-shadow,transform,opacity] duration-150 active:translate-y-px ' +
  'disabled:opacity-55 disabled:active:translate-y-0';

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    'bg-accent-strong text-white font-semibold shadow-[0_6px_18px_rgba(201,74,23,0.30)] ' +
    'hover:bg-[#B8410F] hover:shadow-[0_8px_22px_rgba(201,74,23,0.36)]',
  ghost: 'bg-transparent text-ink-1 border border-[color:var(--hairline)] hover:bg-white/55',
  soft: 'bg-white/80 text-ink-1 shadow-pill hover:bg-white',
  round:
    'bg-accent text-white rounded-full shadow-[0_6px_16px_rgba(242,107,58,0.35)] hover:bg-[#E85F2D]',
};

const SIZES: Record<ButtonSize, string> = {
  sm: 'h-8 px-3.5 text-[13px] rounded-pill',
  md: 'h-10 px-5 text-sm rounded-pill',
  lg: 'h-12 px-6 text-[15px] rounded-pill',
};

const ROUND_SIZES: Record<ButtonSize, string> = { sm: 'h-8 w-8', md: 'h-10 w-10', lg: 'h-12 w-12' };

/** Class names for links that should look like buttons. */
export function buttonClasses(
  variant: ButtonVariant = 'primary',
  size: ButtonSize = 'md',
  className?: string,
) {
  return cn(
    BASE,
    VARIANTS[variant],
    variant === 'round' ? ROUND_SIZES[size] : SIZES[size],
    className,
  );
}

export function iconButtonClasses(tone: 'glass' | 'white' = 'glass') {
  return cn(
    'relative inline-flex h-icon w-icon shrink-0 items-center justify-center rounded-full text-ink-1',
    'transition-[background-color,box-shadow] duration-150',
    tone === 'glass' ? 'glass-strong hover:bg-white' : 'bg-white shadow-pill hover:shadow-lift',
  );
}

export function pillClasses(active: boolean, className?: string, multiline = false) {
  return cn(
    'inline-flex items-center gap-2 rounded-pill px-4 text-[13px] font-medium',
    multiline
      ? 'min-h-pill py-1.5 text-left leading-4 whitespace-normal'
      : 'h-pill whitespace-nowrap',
    'transition-[background-color,box-shadow,border-color] duration-150',
    active
      ? 'bg-white text-ink-1 shadow-pill border border-white'
      : 'bg-transparent text-ink-1/85 border border-[color:var(--hairline)] hover:bg-white/45',
    className,
  );
}

export const hintId = (id: string) => `${id}-hint`;
export const errorId = (id: string) => `${id}-error`;

export const controlClasses = (invalid: boolean, extra?: string) =>
  cn(
    'w-full rounded-[16px] border bg-white/80 px-4 text-body text-ink-1 placeholder:text-ink-label',
    'transition-[border-color,box-shadow] duration-150',
    'focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent',
    invalid
      ? 'border-[color:var(--fail-fg)]'
      : 'border-[rgba(43,42,51,0.14)] hover:border-[rgba(43,42,51,0.28)]',
    extra,
  );

export const tabId = (idBase: string, id: string) => `${idBase}-tab-${id}`;
export const panelId = (idBase: string, id: string) => `${idBase}-panel-${id}`;
