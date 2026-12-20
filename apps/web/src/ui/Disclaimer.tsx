import { Scale } from 'lucide-react';
import { cn } from '../lib/cn';
import { common } from '../strings';

/** "DPDP Lens is a compliance aid, not legal advice." Shown on every report, notice and export. */
export function Disclaimer({
  className,
  as: Tag = 'footer',
}: {
  className?: string;
  as?: 'footer' | 'p' | 'div';
}) {
  return (
    <Tag className={cn('flex items-center gap-2 text-[12px] leading-5 text-ink-2', className)}>
      <Scale className="h-3.5 w-3.5 shrink-0" strokeWidth={1.5} aria-hidden="true" />
      <span>{common.disclaimer}</span>
    </Tag>
  );
}
