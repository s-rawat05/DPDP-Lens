import { useMemo, useState } from 'react';
import { TriangleAlert } from 'lucide-react';
import type { NoticeDocument } from '../../api/types';
import { fixText as t } from '../../strings';
import {
  GlassCard,
  NoticeMarkdown,
  ReviewTranslationBadge,
  SectionLabel,
  TabPanel,
  Tabs,
} from '../../ui';
// Shared with the public notice page (web-admin); see requests_to_lead about moving it to lib/.
import { normaliseNoticeMarkdown } from '../public/noticeText';
import { slotLabel } from './fixLogic';

type Lang = 'en' | 'hi';

/** Notice preview with an EN | हिंदी toggle, "Review translation" and missing-slot warnings. */
export function NoticePreview({
  en,
  hi,
  fieldLabels,
}: {
  en: NoticeDocument;
  hi: NoticeDocument;
  fieldLabels: Record<string, string>;
}) {
  const [lang, setLang] = useState<Lang>('en');
  const doc = lang === 'en' ? en : hi;
  // The API escapes slot values CommonMark-style and wraps link targets in <...>.
  const markdown = useMemo(
    () => ({ en: normaliseNoticeMarkdown(en.markdown), hi: normaliseNoticeMarkdown(hi.markdown) }),
    [en.markdown, hi.markdown],
  );

  return (
    <GlassCard
      as="section"
      variant="strong"
      aria-labelledby="notice-title"
      className="flex flex-col px-6 py-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SectionLabel as="h2" id="notice-title">
          {t.noticeTitle}
        </SectionLabel>
        <Tabs<Lang>
          idBase="notice-lang"
          label={t.langTabs}
          value={lang}
          onChange={setLang}
          items={[
            { id: 'en', label: t.langEn },
            { id: 'hi', label: t.langHi },
          ]}
        />
      </div>

      {doc.review_translation_slots.length > 0 && (
        <div className="mt-4 rounded-[18px] bg-accent-soft/70 px-4 py-3">
          <div className="flex flex-wrap items-center gap-2">
            <ReviewTranslationBadge />
            <p className="text-[13px] text-ink-1">{t.reviewTranslation}</p>
          </div>
          <ul className="mt-2 flex flex-wrap gap-1.5">
            {doc.review_translation_slots.map((s) => (
              <li key={s} className="rounded-pill bg-white/80 px-2.5 py-0.5 text-[12px] text-ink-1">
                {slotLabel(s, fieldLabels)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {doc.missing_slots.length > 0 && (
        <div role="note" className="mt-4 rounded-[18px] bg-flag-bg px-4 py-3 text-flag-fg">
          <p className="flex items-center gap-2 text-[14px] font-medium">
            <TriangleAlert className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            {t.missingTitle}
          </p>
          <p className="mt-0.5 text-[13px]">{t.missingHint}</p>
          <ul className="mt-2 list-disc pl-5 text-[13px] leading-5">
            {doc.missing_slots.map((s) => (
              <li key={s}>{slotLabel(s, fieldLabels)}</li>
            ))}
          </ul>
        </div>
      )}

      {(['en', 'hi'] as const).map((l) => (
        <TabPanel
          key={l}
          idBase="notice-lang"
          id={l}
          value={lang}
          className="mt-4 rounded-[20px] focus-visible:outline-2"
        >
          <div className="max-h-[680px] overflow-y-auto rounded-[20px] border border-white bg-white/85 px-6 py-5 shadow-pill">
            <NoticeMarkdown markdown={markdown[l]} lang={l} headingOffset={2} />
          </div>
        </TabPanel>
      ))}
    </GlassCard>
  );
}
