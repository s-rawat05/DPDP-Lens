import { useEffect, useRef } from 'react';
import { CircleCheck } from 'lucide-react';
import type { PublicActionResult } from '../../api/types';
import type { PublicLang, PublicText } from '../../strings';
import { useMotionAllowed } from '../../lib/motion';
import { Button } from '../../ui';
import type { PublicAction } from './noticeText';
import { formatPublicDate } from './publicFormat';

export interface ConfirmationProps {
  action: PublicAction;
  result: PublicActionResult;
  orgName: string;
  responseDays: number;
  t: PublicText;
  lang: PublicLang;
  onDone: () => void;
}

/** Success card: reference number, and for requests the due date and response time. */
export function Confirmation({
  action,
  result,
  orgName,
  responseDays,
  t,
  lang,
  onDone,
}: ConfirmationProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const smooth = useMotionAllowed();
  // The form is replaced by this shorter card: bring it into view and move focus to it.
  useEffect(() => {
    const el = rootRef.current;
    if (!el) return;
    el.focus({ preventScroll: true });
    el.scrollIntoView?.({ behavior: smooth ? 'smooth' : 'auto', block: 'start' });
  }, [smooth]);
  const title =
    action === 'consent' ? t.doneConsent : action === 'withdraw' ? t.doneWithdraw : t.doneRequest;
  const body =
    action === 'consent'
      ? t.doneConsentBody
      : action === 'withdraw'
        ? t.doneWithdrawBody
        : t.doneRequestBody(orgName);
  return (
    <div
      ref={rootRef}
      tabIndex={-1}
      role="status"
      className="flex scroll-mt-4 flex-col gap-4 focus-visible:outline-none"
    >
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ok-bg text-ok-fg">
          <CircleCheck className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
        </span>
        <div>
          <h3 className="text-[18px] font-semibold leading-7 text-ink-1">{title}</h3>
          <p className="mt-0.5 text-body text-ink-2">{body}</p>
        </div>
      </div>
      <dl className="grid gap-3 rounded-tile bg-white/80 px-4 py-4">
        <div>
          <dt className="section-label">{t.referenceLabel}</dt>
          <dd className="mt-1 select-all font-mono text-[22px] font-semibold tracking-wide text-ink-1">
            {result.reference}
          </dd>
        </div>
        {action === 'request' && result.due_at && (
          <div>
            <dt className="section-label">{t.dueLabel}</dt>
            <dd className="mt-1 text-[16px] font-medium text-ink-1">
              {formatPublicDate(result.due_at, lang)}
            </dd>
            <dd className="text-[13px] text-ink-2">{t.responseWithin(responseDays)}</dd>
          </div>
        )}
      </dl>
      <p className="text-[13px] text-ink-2">{t.keepReference}</p>
      <Button variant="soft" size="lg" className="w-full sm:w-auto sm:self-start" onClick={onDone}>
        {t.startOver}
      </Button>
    </div>
  );
}
