import { useRef, type KeyboardEvent, type ReactNode } from 'react';
import { cn } from '../lib/cn';
import { panelId, tabId } from './classes';

export interface TabItem<T extends string> {
  id: T;
  label: string;
  /** Optional count shown after the label. */
  count?: number;
}

export interface TabsProps<T extends string> {
  idBase: string;
  items: TabItem<T>[];
  value: T;
  onChange: (id: T) => void;
  label: string;
  className?: string;
}

/** Pill tabs (WAI-ARIA tabs pattern; arrow keys, Home, End). Pair with <TabPanel>. */
export function Tabs<T extends string>({
  idBase,
  items,
  value,
  onChange,
  label,
  className,
}: TabsProps<T>) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKeyDown = (e: KeyboardEvent, i: number) => {
    const last = items.length - 1;
    const next =
      e.key === 'ArrowRight'
        ? i === last
          ? 0
          : i + 1
        : e.key === 'ArrowLeft'
          ? i === 0
            ? last
            : i - 1
          : e.key === 'Home'
            ? 0
            : e.key === 'End'
              ? last
              : -1;
    if (next < 0) return;
    e.preventDefault();
    onChange(items[next].id);
    refs.current[next]?.focus();
  };

  return (
    <div
      role="tablist"
      aria-label={label}
      className={cn('glass inline-flex gap-1 rounded-pill p-1', className)}
    >
      {items.map((item, i) => {
        const selected = item.id === value;
        return (
          <button
            key={item.id}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="tab"
            id={tabId(idBase, item.id)}
            aria-selected={selected}
            aria-controls={panelId(idBase, item.id)}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(item.id)}
            onKeyDown={(e) => onKeyDown(e, i)}
            className={cn(
              'inline-flex h-[30px] items-center gap-1.5 rounded-pill px-4 text-[13px] font-medium transition-colors',
              selected ? 'bg-white text-ink-1 shadow-pill' : 'text-ink-2 hover:text-ink-1',
            )}
          >
            {item.label}
            {item.count !== undefined && (
              <span
                className={cn(
                  'rounded-pill px-1.5 text-[11px]',
                  selected ? 'bg-accent-soft text-[#A8431B]' : 'bg-white/60',
                )}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function TabPanel({
  idBase,
  id,
  value,
  children,
  className,
}: {
  idBase: string;
  id: string;
  value: string;
  children: ReactNode;
  className?: string;
}) {
  if (id !== value) return null;
  return (
    <div
      role="tabpanel"
      id={panelId(idBase, id)}
      aria-labelledby={tabId(idBase, id)}
      tabIndex={0}
      className={className}
    >
      {children}
    </div>
  );
}
