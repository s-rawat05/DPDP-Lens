import { CalendarClock, ExternalLink, FileWarning, Lightbulb } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useWhy } from '../../api/hooks';
import type { Clause, RuleRef } from '../../api/types';
import { formatLongDate } from '../../lib/dates';
import { safeHref } from '../../lib/safeUrl';
import { scanLabels, whyText as t } from '../../strings';
import {
  Badge,
  Disclaimer,
  Drawer,
  ErrorState,
  LoadingState,
  SectionLabel,
  UnverifiedRuleBadge,
} from '../../ui';
import { ProvisionChips } from './FindingItem';

function SourceLink({ clause }: { clause: Clause }) {
  const href = safeHref(clause.source_url);
  const text = clause.page
    ? t.source(clause.instrument, clause.page)
    : t.sourceNoPage(clause.instrument);
  if (!href) return <p className="text-[12px] text-ink-2">{text}</p>;
  return (
    <a
      href={clause.page ? `${href}#page=${clause.page}` : href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1.5 text-[12px] font-medium text-[#A8431B] underline decoration-accent/40 underline-offset-2 hover:decoration-accent"
    >
      {text}
      <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
    </a>
  );
}

/** Exact clause text in a quote block, with its heading, source/page link and amendment note. */
function ClauseBlock({ refItem, clause }: { refItem: RuleRef; clause: Clause | null }) {
  if (!clause) {
    return (
      <div className="flex items-start gap-2 rounded-[18px] bg-flag-bg/70 px-4 py-3 text-[13px] text-flag-fg">
        <FileWarning className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
        {t.notFound(`${refItem.instrument}, ${refItem.provision}`)}
      </div>
    );
  }
  return (
    <article className="rounded-[20px] border border-white bg-white/80 px-5 py-4 shadow-pill">
      <h3 className="text-[15px] font-semibold leading-6 text-ink-1">
        {t.clauseHeading(clause.provision, clause.heading)}
      </h3>
      <p className="text-[12px] text-ink-2">{clause.instrument}</p>
      {refItem.note && (
        <p className="mt-1 text-[12px] text-ink-2">
          {t.refNote} {refItem.note}
        </p>
      )}
      <SectionLabel className="mt-3">{t.exactText}</SectionLabel>
      <blockquote className="mt-1.5 whitespace-pre-line border-l-[3px] border-accent/70 pl-4 font-serif text-[15px] leading-7 text-ink-1">
        {clause.text}
      </blockquote>
      {clause.amendment_note && (
        <p className="mt-3 rounded-[14px] bg-info-bg px-3 py-2 text-[13px] leading-5 text-info-fg">
          <span className="font-medium">{t.amended}:</span> {clause.amendment_note}
        </p>
      )}
      <div className="mt-3">
        <SourceLink clause={clause} />
      </div>
    </article>
  );
}

/** Why? drawer (GET /api/why/{rule_id}): rule, provisions, exact clause text, related clauses. */
export function WhyDrawer({
  ruleId,
  open,
  onClose,
}: {
  /** Kept after closing so the slide-out animation still shows the content. */
  ruleId: string | null;
  open: boolean;
  onClose: () => void;
}) {
  const why = useWhy(ruleId ?? undefined);
  const rule = why.data?.rule;

  return (
    <Drawer
      open={open && ruleId !== null}
      onClose={onClose}
      size="lg"
      title={rule?.title ?? ruleId ?? ''}
      subtitle={rule ? <span className="font-mono text-[12px]">{rule.id}</span> : undefined}
      footer={<Disclaimer as="p" />}
    >
      {why.isPending && <LoadingState bare title={t.loading} />}
      {why.isError && (
        <ErrorState
          bare
          title={t.loadError}
          body={errorMessage(why.error)}
          onRetry={() => void why.refetch()}
        />
      )}
      {why.data && rule && (
        <div className="flex flex-col gap-5">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge>{t.level(scanLabels.level[rule.level])}</Badge>
            {!why.data.verified && <UnverifiedRuleBadge />}
            {rule.effective_from && (
              <Badge
                icon={
                  <CalendarClock className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />
                }
              >
                {t.appliesFrom(formatLongDate(rule.effective_from))}
              </Badge>
            )}
          </div>
          {!why.data.verified && <p className="-mt-3 text-[12px] text-ink-2">{t.unverifiedHint}</p>}

          <div>
            <SectionLabel as="h3">{t.provisions}</SectionLabel>
            <ProvisionChips refs={rule.refs} className="mt-2" />
          </div>

          <div className="flex flex-col gap-3">
            {why.data.clauses.map((c, i) => (
              <ClauseBlock key={`${c.ref.provision}-${i}`} refItem={c.ref} clause={c.clause} />
            ))}
          </div>

          {rule.rationale && (
            <div className="rounded-[18px] bg-accent-soft/60 px-4 py-3">
              <p className="flex items-center gap-2 text-[13px] font-medium text-ink-1">
                <Lightbulb className="h-4 w-4 text-accent" strokeWidth={1.75} aria-hidden="true" />
                {t.rationale}
              </p>
              <p className="mt-1 text-body text-ink-1/90">{rule.rationale}</p>
            </div>
          )}

          <div>
            <SectionLabel as="h3">{t.related}</SectionLabel>
            {why.data.related.length === 0 ? (
              <p className="mt-2 text-body text-ink-2">{t.relatedNone}</p>
            ) : (
              <ul className="mt-2 flex flex-col gap-2">
                {why.data.related.map(({ clause }) => (
                  <li key={clause.id}>
                    <details className="group rounded-[16px] bg-white/60 px-4 py-2.5">
                      <summary className="cursor-pointer list-none text-[14px] text-ink-1">
                        <span className="font-medium">{clause.provision}</span>
                        <span className="text-ink-2"> · {clause.instrument}</span>
                        {clause.heading && (
                          <span className="block truncate text-[12px] text-ink-2">
                            {clause.heading}
                          </span>
                        )}
                      </summary>
                      <blockquote className="mt-2 max-h-56 overflow-y-auto whitespace-pre-line border-l-2 border-[color:var(--hairline)] pl-3 font-serif text-[14px] leading-6 text-ink-1">
                        {clause.text}
                      </blockquote>
                      <div className="mt-2">
                        <SourceLink clause={clause} />
                      </div>
                    </details>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </Drawer>
  );
}
