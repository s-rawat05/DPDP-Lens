import { useState } from 'react';
import { ChevronDown, Mail, Info } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useOutbox, useSystem } from '../../api/hooks';
import type { OutboxEmail } from '../../api/types';
import { cn } from '../../lib/cn';
import { formatDateTime } from '../../lib/dates';
import { ledgerText as t } from '../../strings';
import { Badge, EmptyState, ErrorState, GlassCard, LoadingState, SectionLabel } from '../../ui';

function EmailItem({ email }: { email: OutboxEmail }) {
  const [open, setOpen] = useState(false);
  const bodyId = `email-${email.id}`;
  return (
    <li className="border-t border-[color:var(--hairline)] first:border-t-0">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-start gap-3 px-5 py-4 text-left transition-colors hover:bg-white/45 sm:px-6"
      >
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent-soft text-[#A8431B]">
          <Mail className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[14px] font-medium text-ink-1">{email.subject}</span>
          <span className="mt-0.5 block truncate text-[12px] text-ink-2">
            {t.to}: {email.to}
          </span>
        </span>
        <span className="hidden shrink-0 flex-col items-end gap-1 sm:flex">
          <span className="text-[12px] text-ink-2">{formatDateTime(email.created_at)}</span>
          <Badge tone={email.via === 'outbox' ? 'neutral' : 'info'}>{t.via[email.via]}</Badge>
        </span>
        <ChevronDown
          className={cn(
            'mt-1.5 h-4 w-4 shrink-0 text-ink-2 transition-transform',
            open && 'rotate-180',
          )}
          strokeWidth={1.75}
          aria-hidden="true"
        />
        <span className="sr-only">{open ? t.hideEmail : t.readEmail}</span>
      </button>
      {open && (
        <div id={bodyId} className="px-5 pb-5 sm:pl-[68px] sm:pr-6">
          <p className="mb-2 text-[12px] text-ink-2 sm:hidden">
            {formatDateTime(email.created_at)}
          </p>
          <p className="whitespace-pre-line rounded-[16px] bg-white/75 px-4 py-3 text-body text-ink-1">
            {email.body}
          </p>
        </div>
      )}
    </li>
  );
}

/** Inbox tab: the emails the system sent (demo inbox). */
export function InboxPanel() {
  const outbox = useOutbox();
  const system = useSystem();
  const emails = outbox.data ?? [];

  let body;
  if (outbox.isPending) body = <LoadingState bare />;
  else if (outbox.isError)
    body = (
      <ErrorState
        bare
        title={t.loadError}
        body={errorMessage(outbox.error)}
        onRetry={() => void outbox.refetch()}
      />
    );
  else if (emails.length === 0)
    body = <EmptyState bare title={t.emptyInbox} body={t.emptyInboxBody} />;
  else
    body = (
      <ul aria-label={t.tabs.inbox}>
        {emails.map((e) => (
          <EmailItem key={e.id} email={e} />
        ))}
      </ul>
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="max-w-[760px]">
          <SectionLabel as="h2">{t.tabs.inbox}</SectionLabel>
          <p className="mt-1 text-body text-ink-2">{t.inboxIntro}</p>
        </div>
        {system.data?.email_mode === 'smtp' && (
          <p className="flex items-center gap-1.5 rounded-pill bg-info-bg px-3 py-1.5 text-[12px] font-medium text-info-fg">
            <Info className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
            {t.smtpNote}
          </p>
        )}
      </div>
      <GlassCard variant="strong" rise={false} className="overflow-hidden py-1">
        {body}
      </GlassCard>
    </div>
  );
}
