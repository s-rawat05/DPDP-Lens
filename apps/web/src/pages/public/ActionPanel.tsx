import { useState } from 'react';
import type { PublicActionResult, PublicNotice } from '../../api/types';
import type { PublicLang, PublicText } from '../../strings';
import { GlassCard } from '../../ui';
import { Confirmation } from './Confirmation';
import { EmailActionForm } from './EmailActionForm';
import type { PublicAction } from './noticeText';
import { RequestForm } from './RequestForm';

export interface ActionPanelProps {
  action: PublicAction;
  notice: PublicNotice;
  t: PublicText;
  lang: PublicLang;
  onClose: () => void;
}

/** The chosen action (#consent, #withdraw or #request): its form, then the confirmation. */
export function ActionPanel({ action, notice, t, lang, onClose }: ActionPanelProps) {
  const [result, setResult] = useState<PublicActionResult | null>(null);
  const title =
    action === 'consent'
      ? t.consentTitle
      : action === 'withdraw'
        ? t.withdrawTitle
        : t.requestTitle;
  const titleId = `${action}-title`;

  return (
    <GlassCard
      as="section"
      id={action}
      variant="strong"
      rise={false}
      aria-labelledby={titleId}
      className="scroll-mt-4 px-5 py-5 sm:px-6"
    >
      {result ? (
        <Confirmation
          action={action}
          result={result}
          orgName={notice.org_name}
          responseDays={notice.response_days}
          t={t}
          lang={lang}
          onDone={onClose}
        />
      ) : (
        <>
          <h2 id={titleId} className="mb-2 text-[20px] font-semibold leading-7 text-ink-1">
            {title}
          </h2>
          {action === 'request' ? (
            <RequestForm
              orgSlug={notice.org_slug}
              noticeId={notice.notice_id}
              types={notice.request_types}
              t={t}
              lang={lang}
              onDone={setResult}
            />
          ) : (
            <EmailActionForm
              kind={action}
              orgSlug={notice.org_slug}
              noticeId={notice.notice_id}
              t={t}
              lang={lang}
              onDone={setResult}
            />
          )}
        </>
      )}
    </GlassCard>
  );
}
