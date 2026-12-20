import { BookMarked } from 'lucide-react';
import type { AskCitation } from '../../api/types';
import { safeHref } from '../../lib/safeUrl';
import { ask as t } from '../../strings';

function chipLabel(c: AskCitation): string {
  const short = /rules/i.test(c.instrument)
    ? 'Rules'
    : /act/i.test(c.instrument)
      ? 'Act'
      : c.instrument;
  return `${short} · ${c.provision}`;
}

function sourceLink(c: AskCitation): string | null {
  const href = safeHref(c.source_url);
  if (!href) return null;
  return c.page ? `${href.split('#')[0]}#page=${c.page}` : href;
}

/** One chip per cited provision; opens the official PDF at the cited page when a source URL exists. */
export function ClauseChips({ citations }: { citations: AskCitation[] }) {
  return (
    <ul className="mt-1 flex flex-wrap gap-1.5" aria-label={t.sources}>
      {citations.map((c, i) => {
        const href = sourceLink(c);
        const title = [c.instrument, c.provision, c.heading, c.page ? `page ${c.page}` : null]
          .filter(Boolean)
          .join(', ');
        const cls =
          'inline-flex h-7 items-center gap-1.5 rounded-pill bg-info-bg px-3 text-[12px] font-medium text-info-fg';
        return (
          <li key={`${c.instrument}-${c.provision}-${i}`}>
            {href ? (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                title={title}
                aria-label={t.openSource(`${c.instrument} ${c.provision}`)}
                className={`${cls} hover:bg-[#E1D9FA]`}
              >
                <BookMarked className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                {chipLabel(c)}
              </a>
            ) : (
              <span title={title} className={cls}>
                <BookMarked className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                {chipLabel(c)}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
