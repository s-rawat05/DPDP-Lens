import { Download, FileJson, FileText } from 'lucide-react';
import { fileUrls } from '../../api/client';
import type { Fix } from '../../api/types';
import { fixText as t } from '../../strings';
import { buttonClasses, CopyButton, GlassCard, SectionLabel } from '../../ui';

function CopyBlock({
  id,
  title,
  hint,
  text,
  copyLabel,
  mono,
}: {
  id: string;
  title: string;
  hint: string;
  text: string;
  copyLabel: string;
  mono?: boolean;
}) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 id={id} className="text-[15px] font-medium text-ink-1">
            {title}
          </h3>
          <p className="text-[12px] text-ink-2">{hint}</p>
        </div>
        <CopyButton text={text} label={copyLabel} />
      </div>
      {/* Shown as text only: the snippet is never rendered as HTML here. */}
      <pre
        aria-labelledby={id}
        tabIndex={0}
        className={
          'max-h-52 overflow-auto whitespace-pre-wrap break-words rounded-[16px] border border-white bg-white/80 px-4 py-3 text-[12px] leading-5 text-ink-1 ' +
          (mono ? 'font-mono' : 'font-sans')
        }
      >
        {text}
      </pre>
    </div>
  );
}

const DL = (href: string, label: string, Icon: typeof Download) => (
  <a key={href} href={href} download className={buttonClasses('soft', 'sm')}>
    <Icon className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
    {label}
  </a>
);

/** Copy-ready Google Form description and HTML snippet, plus every download. */
export function ExportsCard({ fix }: { fix: Fix }) {
  const n = (lang: 'en' | 'hi', format: 'txt' | 'html') =>
    fileUrls.notice(fix.id, { lang, format });
  return (
    <GlassCard
      as="section"
      variant="strong"
      aria-labelledby="exports-title"
      className="flex flex-col gap-5 px-6 py-6"
    >
      <SectionLabel as="h2" id="exports-title">
        {t.exportsTitle}
      </SectionLabel>
      <CopyBlock
        id="gform-title"
        title={t.gformTitle}
        hint={t.gformHint}
        text={fix.google_form_description}
        copyLabel={t.copyText}
      />
      <CopyBlock
        id="html-title"
        title={t.htmlTitle}
        hint={t.htmlHint}
        text={fix.html_snippet}
        copyLabel={t.copyHtml}
        mono
      />
      <div>
        <h3 className="text-[15px] font-medium text-ink-1">{t.downloadsTitle}</h3>
        <div className="mt-2 flex flex-wrap gap-2">
          {DL(fileUrls.notice(fix.id, { format: 'pdf' }), t.pdf, Download)}
          {DL(n('en', 'txt'), t.txt(t.english), FileText)}
          {DL(n('hi', 'txt'), t.txt(t.hindi), FileText)}
          {DL(n('en', 'html'), t.html(t.english), FileText)}
          {DL(n('hi', 'html'), t.html(t.hindi), FileText)}
          {DL(fileUrls.fixExportJson(fix.id), t.json, FileJson)}
        </div>
      </div>
    </GlassCard>
  );
}
