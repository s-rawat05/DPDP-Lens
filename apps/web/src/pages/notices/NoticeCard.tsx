import { Link } from 'react-router-dom';
import { ExternalLink } from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';
import type { NoticeSummary } from '../../api/types';
import { formatDateTime } from '../../lib/dates';
import { safeHref } from '../../lib/safeUrl';
import { noticesText as t } from '../../strings';
import { Badge, buttonClasses, CopyButton, GlassCard, SectionLabel, StatusPill } from '../../ui';
import { monoCls, shortHash } from '../ledger/format';

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex flex-col rounded-[18px] bg-white/70 px-4 py-3">
      <span className="text-[22px] font-semibold leading-7 text-ink-1">{value}</span>
      <span className="text-[12px] text-ink-2">{label}</span>
    </div>
  );
}

/** One notice version: published state, public link with copy and QR, and live counts. */
export function NoticeCard({ notice: n }: { notice: NoticeSummary }) {
  const href = safeHref(n.public_url);
  const published = Boolean(n.published_at && href);
  return (
    <GlassCard as="article" variant="strong" className="flex flex-col gap-4 px-6 py-5">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-title font-medium text-ink-1">{n.form_title}</h2>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] text-ink-2">
            <Badge tone="neutral">{t.version(n.version)}</Badge>
            <span className={monoCls} title={n.version_hash}>
              {t.hash(shortHash(n.version_hash))}
            </span>
            {n.published_at && <span>· {t.published(formatDateTime(n.published_at))}</span>}
          </p>
        </div>
        {published ? (
          <StatusPill status="ok" label={t.publishedState} />
        ) : (
          <StatusPill status="info" label={t.draft} />
        )}
      </div>

      {published && href ? (
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
          <div className="shrink-0 self-start rounded-[18px] bg-white p-2.5 shadow-pill">
            <QRCodeSVG value={href} size={104} level="M" title={t.qr(n.form_title)} />
          </div>
          <div className="flex min-w-0 flex-1 flex-col gap-2">
            <SectionLabel>{t.publicLink}</SectionLabel>
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className={`${monoCls} break-all text-ink-1 underline decoration-accent/40 underline-offset-2 hover:decoration-accent`}
            >
              {href}
            </a>
            <div className="flex flex-wrap gap-2">
              <CopyButton text={href} label={t.copyLink} />
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClasses('soft', 'sm')}
              >
                <ExternalLink className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                {t.openPage}
              </a>
            </div>
          </div>
        </div>
      ) : (
        <p className="text-body text-ink-2">{t.draftHint}</p>
      )}

      <div className="grid grid-cols-3 gap-2.5">
        <Stat label={t.consentsGiven} value={n.consents_given} />
        <Stat label={t.consentsWithdrawn} value={n.consents_withdrawn} />
        <Stat label={t.openRequests} value={n.open_requests} />
      </div>
      <Link to="/ledger?tab=requests" className={buttonClasses('ghost', 'sm', 'self-start')}>
        {t.viewRequests}
      </Link>
    </GlassCard>
  );
}
