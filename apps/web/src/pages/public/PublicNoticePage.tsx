import { useEffect, useMemo, useRef, useState, type MouseEvent } from 'react';
import { useLocation, useParams, useSearchParams } from 'react-router-dom';
import { ApiError } from '../../api/client';
import { usePublicNotice } from '../../api/hooks';
import { cn } from '../../lib/cn';
import { useMotionAllowed } from '../../lib/motion';
import { publicText, type PublicLang } from '../../strings';
import { Button, ErrorState, GlassCard, LoadingState, NoticeMarkdown, Orb } from '../../ui';
import { shortHash } from '../ledger/format';
import { ActionPanel } from './ActionPanel';
import { ContactCard } from './ContactCard';
import { LangToggle } from './LangToggle';
import { NoticeHero } from './NoticeHero';
import { actionFromHash, normaliseNoticeMarkdown, type PublicAction } from './noticeText';
import { useDocumentMeta } from './useDocumentMeta';

/** Public notice page /p/:orgSlug/n/:noticeId (docs/SPEC.md 15.8): mobile-first, no sign-in, EN | हिंदी. */
export default function PublicNoticePage() {
  const { orgSlug, noticeId } = useParams();
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const lang: PublicLang = params.get('lang') === 'hi' ? 'hi' : 'en';
  const t = publicText[lang];
  const notice = usePublicNotice(orgSlug, noticeId);
  const [action, setAction] = useState<PublicAction | null>(() => actionFromHash(location.hash));
  const panelRef = useRef<HTMLDivElement>(null);
  const smooth = useMotionAllowed();
  const data = notice.data;

  useEffect(() => {
    const fromHash = actionFromHash(location.hash);
    if (fromHash) setAction(fromHash);
  }, [location.hash]);

  useEffect(() => {
    if (action && data)
      panelRef.current?.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'nearest' });
  }, [action, data, smooth]);

  useDocumentMeta(lang, data ? `${t.heading} · ${data.org_name}` : null);

  const markdown = useMemo(() => {
    if (!data) return '';
    const source =
      lang === 'hi' && data.notice_hi.markdown.trim() ? data.notice_hi : data.notice_en;
    return normaliseNoticeMarkdown(source.markdown);
  }, [data, lang]);

  const choose = (next: PublicAction | null) => {
    setAction(next);
    window.history.replaceState(
      window.history.state,
      '',
      next ? `#${next}` : window.location.pathname + window.location.search,
    );
  };

  const setLang = (next: PublicLang) => {
    const p = new URLSearchParams(params);
    if (next === 'hi') p.set('lang', 'hi');
    else p.delete('lang');
    setParams(p, { replace: true });
  };

  // Links inside the notice to this page's #withdraw / #request open the form here.
  const onNoticeClick = (e: MouseEvent<HTMLDivElement>) => {
    const anchor = (e.target as HTMLElement).closest('a');
    if (!anchor) return;
    try {
      const url = new URL(anchor.href);
      const target = actionFromHash(url.hash);
      if (target && url.pathname === window.location.pathname) {
        e.preventDefault();
        choose(target);
      }
    } catch {
      /* not a URL: let the browser handle it */
    }
  };

  let content;
  if (notice.isPending) content = <LoadingState title={t.loading} />;
  else if (notice.isError) {
    const missing = notice.error instanceof ApiError && notice.error.status === 404;
    content = missing ? (
      <ErrorState title={t.notFoundTitle} body={t.notFoundBody} />
    ) : (
      <ErrorState
        title={t.errorTitle}
        body={notice.error instanceof TypeError ? t.errors.network : t.errors.generic}
        action={
          <Button variant="soft" onClick={() => void notice.refetch()}>
            {t.retry}
          </Button>
        }
      />
    );
  } else {
    const d = notice.data;
    content = (
      <>
        <NoticeHero
          notice={d}
          t={t}
          lang={lang}
          action={action}
          onChoose={choose}
          controls="public-action"
        />

        <div id="public-action" ref={panelRef} className="scroll-mt-4">
          {action && (
            <ActionPanel
              key={action}
              action={action}
              notice={d}
              t={t}
              lang={lang}
              onClose={() => choose(null)}
            />
          )}
        </div>

        <GlassCard
          as="article"
          variant="strong"
          rise={false}
          className="px-5 py-6 sm:px-7"
          onClick={onNoticeClick}
        >
          <NoticeMarkdown
            markdown={markdown}
            lang={lang}
            className="break-words text-[15px] leading-6"
          />
        </GlassCard>

        <ContactCard notice={d} t={t} />
      </>
    );
  }

  return (
    <div lang={lang} className={cn('min-h-screen', lang === 'hi' && 'font-deva')}>
      <main className="mx-auto flex w-full max-w-[720px] flex-col gap-4 px-3.5 pb-10 pt-4 sm:px-6 sm:pt-8">
        <header className="flex items-center gap-3 px-1">
          <p className="min-w-0 flex-1 truncate text-[15px] font-semibold text-ink-1">
            {data?.org_name ?? ''}
          </p>
          <LangToggle value={lang} onChange={setLang} label={t.langLabel} />
        </header>
        {content}
        <footer className="flex flex-col items-center gap-1 px-2 pt-2 text-center text-[12px] leading-5 text-ink-2">
          <p>{t.disclaimer}</p>
          {lang === 'hi' && <p lang="en">{publicText.en.disclaimer}</p>}
          <p className="flex items-center justify-center gap-1.5">
            <Orb size={12} />
            {t.madeWith}
          </p>
          {data && (
            <p>
              {t.versionLabel}:{' '}
              <span className="font-mono">{shortHash(data.version_hash, 10)}</span>
            </p>
          )}
        </footer>
      </main>
    </div>
  );
}
