import { useEffect, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { common } from '../strings';
import { Button } from './Button';
import type { ButtonSize, ButtonVariant } from './classes';

async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* fall through to the legacy path */
  }
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

export interface CopyButtonProps {
  text: string;
  label?: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
}

/** Copies `text`; the label switches to "Copied" for two seconds (announced to screen readers). */
export function CopyButton({
  text,
  label = common.copy,
  variant = 'soft',
  size = 'sm',
  className,
}: CopyButtonProps) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle');

  useEffect(() => {
    if (state === 'idle') return undefined;
    const t = window.setTimeout(() => setState('idle'), 2000);
    return () => window.clearTimeout(t);
  }, [state]);

  return (
    <Button
      variant={variant}
      size={size}
      className={className}
      onClick={async () => setState((await copyText(text)) ? 'copied' : 'failed')}
      icon={
        state === 'copied' ? (
          <Check className="h-4 w-4 text-ok-fg" strokeWidth={2} aria-hidden="true" />
        ) : (
          <Copy className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
        )
      }
    >
      <span aria-live="polite">
        {state === 'copied' ? common.copied : state === 'failed' ? common.copyFailed : label}
      </span>
    </Button>
  );
}
