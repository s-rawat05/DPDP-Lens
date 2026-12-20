import type { ClauseHit } from '../../api/types';
import { rulesText as t } from '../../strings';
import { ExpandableText } from './ExpandableText';
import { pdfLink } from './links';

/** 2-3 nearest clauses from the vector search, each with its source link. */
export function RelatedClauses({ hits }: { hits: ClauseHit[] }) {
  if (hits.length === 0) return <p className="text-body text-ink-2">{t.noRelated}</p>;
  return (
    <ul className="flex flex-col gap-3">
      {hits.map(({ clause }) => {
        const href = pdfLink(clause.source_url, clause.page);
        return (
          <li key={clause.id} className="flex flex-col gap-1.5 rounded-tile bg-white/60 px-5 py-4">
            <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
              <span className="text-[14px] font-semibold text-ink-1">{clause.provision}</span>
              <span className="text-[12px] text-ink-2">{clause.instrument}</span>
              {href && (
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="ml-auto text-[12px] font-medium text-[#A8431B] underline decoration-accent/40 underline-offset-2"
                >
                  {t.officialPdf(clause.page)}
                </a>
              )}
            </div>
            {clause.heading && (
              <p className="text-[13px] font-medium text-ink-1">{clause.heading}</p>
            )}
            <ExpandableText
              text={clause.text}
              limit={240}
              className="text-[13px] leading-5 text-ink-2"
            />
          </li>
        );
      })}
    </ul>
  );
}
