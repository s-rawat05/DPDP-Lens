import { Link } from 'react-router-dom';
import { ExternalLink, Globe, ScrollText } from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';
import { errorMessage } from '../../api/client';
import { usePublishNotice } from '../../api/hooks';
import type { Fix, Rule3Coverage } from '../../api/types';
import { formatDateTime } from '../../lib/dates';
import { safeHref } from '../../lib/safeUrl';
import { fixText as t } from '../../strings';
import {
  Button,
  buttonClasses,
  CopyButton,
  GlassCard,
  SectionLabel,
  StatusPill,
  useToast,
} from '../../ui';
import { coverageItems, shortHash } from './fixLogic';

/** Rule 3 coverage checklist: icon + word per item (never colour alone). */
export function CoverageCard({ coverage }: { coverage: Rule3Coverage }) {
  return (
    <GlassCard as="section" variant="strong" aria-labelledby="coverage-title" className="px-6 py-6">
      <SectionLabel as="h2" id="coverage-title">
        {t.coverageTitle}
      </SectionLabel>
      <p className="mt-1 text-[13px] text-ink-2">{t.coverageHint}</p>
      <ul className="mt-3 flex flex-col gap-2">
        {coverageItems(coverage).map((c) => (
          <li
            key={c.key}
            className="flex items-center justify-between gap-3 text-[14px] text-ink-1"
          >
            <span>{c.label}</span>
            <StatusPill
              size="sm"
              status={c.ok ? 'ok' : 'fail'}
              label={c.ok ? t.covered : t.notCovered}
            />
          </li>
        ))}
      </ul>
    </GlassCard>
  );
}

/** Publish notice page -> public URL, QR code, copy link; version hash shown small. */
export function PublishCard({ fix }: { fix: Fix }) {
  const publish = usePublishNotice();
  const toast = useToast();
  const result = publish.data;
  const url = safeHref(result?.public_url ?? (fix.notice_published ? fix.public_url : null));
  const hash = result?.version_hash ?? fix.notice_version_hash;

  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      aria-labelledby="publish-title"
      className="px-6 py-6"
    >
      <div className="relative flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white shadow-pill">
          <Globe className="h-[18px] w-[18px] text-accent" strokeWidth={1.5} aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <h2 id="publish-title" className="text-title font-medium text-ink-1">
            {t.publishTitle}
          </h2>
          <p className="text-[13px] leading-5 text-ink-2">{t.publishBody}</p>
        </div>
      </div>

      {url ? (
        <div className="relative mt-5 flex flex-col items-center gap-4 sm:flex-row sm:items-start">
          <div className="rounded-[18px] bg-white p-3 shadow-pill">
            <QRCodeSVG value={url} size={136} level="M" title={t.qrLabel} marginSize={0} />
          </div>
          <div className="flex min-w-0 flex-1 flex-col gap-2.5">
            <StatusPill status="ok" label={t.published} />
            {result?.published_at && (
              <p className="text-[12px] text-ink-2">
                {t.publishedAt(formatDateTime(result.published_at))}
              </p>
            )}
            <a
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="break-all text-[13px] font-medium text-[#A8431B] underline underline-offset-2"
            >
              {url}
            </a>
            <div className="flex flex-wrap gap-2">
              <CopyButton text={url} label={t.copyLink} />
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClasses('soft', 'sm')}
              >
                <ExternalLink className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                {t.openPage}
              </a>
            </div>
            <Link
              to="/ledger"
              className="inline-flex items-center gap-1.5 text-[13px] text-ink-2 underline decoration-[color:var(--hairline)] underline-offset-4 hover:text-ink-1"
            >
              <ScrollText className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
              {t.proveNext}
            </Link>
          </div>
        </div>
      ) : (
        <Button
          size="lg"
          className="relative mt-5"
          loading={publish.isPending}
          onClick={() =>
            publish.mutate(fix.notice_id, {
              onError: (err) => toast.show(errorMessage(err), 'error'),
            })
          }
        >
          {publish.isPending ? t.publishing : t.publish}
        </Button>
      )}
      <p className="relative mt-5 break-all font-mono text-[11px] text-ink-label" title={hash}>
        {t.version(shortHash(hash))}
      </p>
    </GlassCard>
  );
}
