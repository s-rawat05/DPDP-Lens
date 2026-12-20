import { Link } from 'react-router-dom';
import { CircleCheck, Undo2 } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useConsents } from '../../api/hooks';
import type { ConsentRecord } from '../../api/types';
import { cn } from '../../lib/cn';
import { formatDateTime } from '../../lib/dates';
import { ledgerText as t } from '../../strings';
import {
  Badge,
  buttonClasses,
  EmptyState,
  ErrorState,
  GlassCard,
  LoadingState,
  SectionLabel,
} from '../../ui';
import { monoCls, shortHash } from './format';

function ActionBadge({ action }: { action: ConsentRecord['action'] }) {
  return action === 'given' ? (
    <Badge
      tone="ok"
      icon={<CircleCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
    >
      {t.given}
    </Badge>
  ) : (
    <Badge
      tone="neutral"
      icon={<Undo2 className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />}
    >
      {t.withdrawn}
    </Badge>
  );
}

const th = 'section-label px-4 pb-2 pt-1 text-left font-medium first:pl-6 last:pr-6';
const td = 'px-4 py-3 align-middle first:pl-6 last:pr-6';

/** Consents tab: the consent ledger (who, what, which notice version, when). */
export function ConsentsPanel() {
  const consents = useConsents();
  const rows = consents.data ?? [];

  let body;
  if (consents.isPending) body = <LoadingState bare />;
  else if (consents.isError)
    body = (
      <ErrorState
        bare
        title={t.loadError}
        body={errorMessage(consents.error)}
        onRetry={() => void consents.refetch()}
      />
    );
  else if (rows.length === 0)
    body = (
      <EmptyState
        bare
        title={t.emptyConsents}
        body={t.emptyConsentsBody}
        action={
          <Link to="/notices" className={buttonClasses('soft')}>
            {t.toNotices}
          </Link>
        }
      />
    );
  else
    body = (
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-body">
          <caption className="sr-only">{t.consentsLabel}</caption>
          <thead>
            <tr>
              <th scope="col" className={th}>
                {t.consentColumns.principal}
              </th>
              <th scope="col" className={th}>
                {t.consentColumns.action}
              </th>
              <th scope="col" className={th}>
                {t.consentColumns.notice}
              </th>
              <th scope="col" className={th}>
                {t.consentColumns.version}
              </th>
              <th scope="col" className={th}>
                {t.consentColumns.at}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id} className="border-t border-[color:var(--hairline)]">
                <td className={cn(td, monoCls, 'text-ink-1')} title={c.principal_ref}>
                  {shortHash(c.principal_ref, 14)}
                </td>
                <td className={td}>
                  <ActionBadge action={c.action} />
                </td>
                <td className={cn(td, 'text-ink-1')}>{c.form_title}</td>
                <td className={cn(td, monoCls, 'text-ink-2')} title={c.notice_version_hash}>
                  {shortHash(c.notice_version_hash)}
                </td>
                <td className={cn(td, 'whitespace-nowrap text-ink-2')}>{formatDateTime(c.at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="max-w-[760px]">
        <SectionLabel as="h2">{t.consentsLabel}</SectionLabel>
        <p className="mt-1 text-body text-ink-2">{t.consentsIntro}</p>
      </div>
      <GlassCard variant="strong" rise={false} className="overflow-hidden py-3">
        {body}
      </GlassCard>
    </div>
  );
}
