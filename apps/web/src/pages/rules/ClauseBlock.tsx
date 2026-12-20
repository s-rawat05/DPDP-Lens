import { ExternalLink } from 'lucide-react';
import type { Clause, RuleRef } from '../../api/types';
import { rulesText as t } from '../../strings';
import { ExpandableText } from './ExpandableText';
import { pdfLink } from './links';

function SourceLink({ clause }: { clause: Clause }) {
  const href = pdfLink(clause.source_url, clause.page);
  const label = t.officialPdf(clause.page);
  if (!href) return <span className="text-[12px] text-ink-2">{label}</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1 text-[12px] font-medium text-[#A8431B] underline decoration-accent/40 underline-offset-2 hover:decoration-accent"
    >
      {label}
      <ExternalLink className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
    </a>
  );
}

/** Exact clause text from the official PDF, with its source and page. */
export function ClauseBlock({ ruleRef: r, clause }: { ruleRef: RuleRef; clause: Clause | null }) {
  return (
    <section className="flex flex-col gap-2.5 rounded-tile bg-white/70 px-5 py-4">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <h3 className="text-[15px] font-semibold text-ink-1">{r.provision}</h3>
        <span className="text-[12px] text-ink-2">{r.instrument}</span>
        {clause && (
          <span className="ml-auto">
            <SourceLink clause={clause} />
          </span>
        )}
      </div>
      {r.note && <p className="text-[12px] text-ink-2">{r.note}</p>}
      {clause ? (
        <>
          {clause.heading && <p className="text-[13px] font-medium text-ink-1">{clause.heading}</p>}
          <blockquote className="border-l-2 border-accent/60 pl-4">
            <ExpandableText text={clause.text} className="text-body text-ink-1" />
          </blockquote>
          {clause.amendment_note && (
            <div className="rounded-[16px] bg-info-bg px-4 py-3 text-[13px] leading-5 text-info-fg">
              <p className="section-label !text-info-fg">{t.amendment}</p>
              <p className="mt-1 whitespace-pre-line">{clause.amendment_note}</p>
            </div>
          )}
        </>
      ) : (
        <p className="text-body text-flag-fg">{t.clauseMissing(r.provision)}</p>
      )}
    </section>
  );
}
