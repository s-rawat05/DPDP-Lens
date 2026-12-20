import { useId, useState } from 'react';
import { cn } from '../../lib/cn';
import { rulesText as t } from '../../strings';

/** Verbatim text that is cut at `limit` characters with a "Read full text" toggle. */
export function ExpandableText({
  text,
  limit = 900,
  className,
}: {
  text: string;
  limit?: number;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const long = text.length > limit;
  const shown = long && !open ? `${text.slice(0, limit).trimEnd()}…` : text;
  return (
    <div className="flex flex-col items-start gap-1.5">
      <p id={id} className={cn('whitespace-pre-line', className)}>
        {shown}
      </p>
      {long && (
        <button
          type="button"
          aria-expanded={open}
          aria-controls={id}
          onClick={() => setOpen((v) => !v)}
          className="text-[13px] font-medium text-[#A8431B] underline decoration-accent/40 underline-offset-2 hover:decoration-accent"
        >
          {open ? t.readLess : t.readFull}
        </button>
      )}
    </div>
  );
}
