import { Link } from 'react-router-dom';
import { ArrowUpRight, Globe, Link2, SkipForward } from 'lucide-react';
import type { ScanDetail } from '../../api/types';
import { safeHref } from '../../lib/safeUrl';
import { scanStateText as t, scanStatusLabels } from '../../strings';
import { EmptyState, GlassCard, SectionLabel, Stagger, StatusPill, type Status } from '../../ui';
import { MiniScore } from '../reports/MiniScore';

function childStatus(status: string): Status {
  if (status === 'error') return 'fail';
  if (status === 'checked' || status === 'fixed') return 'ok';
  if (status === 'awaiting_review') return 'flag';
  return 'info';
}

/** Website parent scan (status "crawled"): what the crawler saw, and one card per form found. */
export function SiteView({ scan }: { scan: ScanDetail }) {
  const site = scan.site ?? { pages_visited: 0, privacy_links: [], skipped: [] };
  const url = safeHref(scan.source_url);

  return (
    <Stagger className="flex flex-col gap-5">
      <GlassCard
        as="section"
        variant="strong"
        halftone
        aria-labelledby="site-title"
        className="px-6 py-7 sm:px-8"
      >
        <div className="relative flex flex-wrap items-start gap-4">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-white shadow-pill">
            <Globe className="h-5 w-5 text-accent" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <h1 id="site-title" className="text-[24px] font-medium leading-8 text-ink-1">
              {t.siteTitle(scan.children.length)}
            </h1>
            {url && <p className="truncate text-body text-ink-2">{url}</p>}
          </div>
          <div className="rounded-[20px] bg-white/70 px-5 py-3 text-center">
            <p className="text-[26px] font-semibold leading-8 text-ink-1">{site.pages_visited}</p>
            <p className="section-label">{t.pagesVisited}</p>
          </div>
        </div>
        <div className="relative mt-6 grid grid-cols-1 gap-5 md:grid-cols-2">
          <div>
            <SectionLabel as="h2">{t.privacyLinks}</SectionLabel>
            {site.privacy_links.length === 0 ? (
              <p className="mt-2 text-body text-ink-2">{t.noPrivacyLinks}</p>
            ) : (
              <ul className="mt-2 flex flex-col gap-1.5">
                {site.privacy_links.map((l, i) => {
                  const href = safeHref(l.href);
                  return (
                    <li key={`${l.href}-${i}`} className="flex items-center gap-2 text-body">
                      <Link2
                        className="h-4 w-4 shrink-0 text-ink-label"
                        strokeWidth={1.5}
                        aria-hidden="true"
                      />
                      {href ? (
                        <a
                          href={href}
                          target="_blank"
                          rel="noopener noreferrer nofollow"
                          className="truncate text-[#A8431B] underline underline-offset-2"
                        >
                          {l.text || href}
                        </a>
                      ) : (
                        <span className="truncate">{l.text || l.href}</span>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
          <div>
            <SectionLabel as="h2">{t.skipped}</SectionLabel>
            {site.skipped.length === 0 ? (
              <p className="mt-2 text-body text-ink-2">{t.skippedNone}</p>
            ) : (
              <ul className="mt-2 flex max-h-40 flex-col gap-1 overflow-y-auto pr-2">
                {site.skipped.map((s, i) => (
                  <li
                    key={`${s}-${i}`}
                    className="flex items-start gap-2 text-[13px] leading-5 text-ink-2"
                  >
                    <SkipForward
                      className="mt-0.5 h-3.5 w-3.5 shrink-0"
                      strokeWidth={1.5}
                      aria-hidden="true"
                    />
                    <span className="break-all">{s}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </GlassCard>

      {scan.children.length === 0 ? (
        <EmptyState title={t.siteTitle(0)} body={t.siteNoForms} />
      ) : (
        <ul className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {scan.children.map((c) => (
            <li key={c.id}>
              <GlassCard variant="strong" lift radius="tile" className="h-full">
                <Link
                  to={`/scans/${encodeURIComponent(c.id)}`}
                  aria-label={t.childOpen(c.title || t.untitled)}
                  className="flex h-full items-center gap-4 rounded-tile px-5 py-4"
                >
                  {c.score !== null ? <MiniScore score={c.score} /> : null}
                  <span className="flex min-w-0 flex-1 flex-col gap-1.5">
                    <span className="truncate text-[15px] font-medium text-ink-1">
                      {c.title || t.untitled}
                    </span>
                    <span className="truncate text-[12px] text-ink-2">{c.source_url}</span>
                    <StatusPill
                      size="sm"
                      status={childStatus(c.status)}
                      label={scanStatusLabels[c.status]}
                      className="self-start"
                    />
                  </span>
                  <ArrowUpRight
                    className="h-4 w-4 shrink-0 text-ink-2"
                    strokeWidth={1.5}
                    aria-hidden="true"
                  />
                </Link>
              </GlassCard>
            </li>
          ))}
        </ul>
      )}
    </Stagger>
  );
}
