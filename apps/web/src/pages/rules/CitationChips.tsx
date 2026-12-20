import { BookMarked } from 'lucide-react';
import type { AskCitation } from '../../api/types';
import { rulesText as t } from '../../strings';
import { pdfLink, shortInstrument } from './links';

const chip =
  'inline-flex h-7 items-center gap-1.5 rounded-pill bg-info-bg px-3 text-[12px] font-medium text-info-fg';

/** Ask Lens sources: one chip per cited provision, opening the official PDF at its page. */
export function CitationChips({ citations }: { citations: AskCitation[] }) {
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label={t.askSources}>
      {citations.map((c, i) => {
        const href = pdfLink(c.source_url, c.page);
        const label = `${shortInstrument(c.instrument)} · ${c.provision}`;
        const title = [c.instrument, c.provision, c.heading].filter(Boolean).join(', ');
        const icon = <BookMarked className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />;
        return (
          <li key={`${c.provision}-${i}`}>
            {href ? (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                title={title}
                aria-label={t.openSource(`${c.instrument} ${c.provision}`)}
                className={`${chip} hover:bg-[#E1D9FA]`}
              >
                {icon}
                {label}
              </a>
            ) : (
              <span title={title} className={chip}>
                {icon}
                {label}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
