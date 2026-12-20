import { FilePenLine, HandHeart, Undo2, type LucideIcon } from 'lucide-react';
import type { PublicNotice } from '../../api/types';
import { cn } from '../../lib/cn';
import type { PublicLang, PublicText } from '../../strings';
import { Button, GlassCard, Orb, SectionLabel } from '../../ui';
import type { PublicAction } from './noticeText';
import { formatPublicDate } from './publicFormat';

const ACTIONS: {
  id: PublicAction;
  icon: LucideIcon;
  key: 'giveConsent' | 'withdrawConsent' | 'makeRequest';
}[] = [
  { id: 'request', icon: FilePenLine, key: 'makeRequest' },
  { id: 'withdraw', icon: Undo2, key: 'withdrawConsent' },
  { id: 'consent', icon: HandHeart, key: 'giveConsent' },
];

export interface NoticeHeroProps {
  notice: PublicNotice;
  t: PublicText;
  lang: PublicLang;
  action: PublicAction | null;
  /** Opens (or, when already open, closes) an action panel. */
  onChoose: (action: PublicAction | null) => void;
  /** id of the element the buttons open (aria-controls). */
  controls: string;
}

/** Form title, organisation, publish date and the three big action buttons. */
export function NoticeHero({ notice, t, lang, action, onChoose, controls }: NoticeHeroProps) {
  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      rise={false}
      className="px-5 pb-5 pt-6 sm:px-7"
    >
      <div className="relative flex items-center gap-2">
        <Orb size={22} />
        <SectionLabel>{t.heading}</SectionLabel>
      </div>
      <h1 className="relative mt-3 text-[24px] font-semibold leading-8 text-ink-1 sm:text-[28px] sm:leading-9">
        {notice.form_title}
      </h1>
      <p className="relative mt-1 text-[13px] text-ink-2">
        {notice.org_name} · {t.published(formatPublicDate(notice.published_at, lang))}
      </p>
      <nav
        aria-label={t.actionsLabel}
        className="relative mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-3"
      >
        {ACTIONS.map(({ id, icon: Icon, key }) => (
          <Button
            key={id}
            size="lg"
            variant={id === 'request' ? 'primary' : 'soft'}
            aria-expanded={action === id}
            aria-controls={controls}
            onClick={() => onChoose(action === id ? null : id)}
            className={cn(
              'h-14 w-full text-[15px]',
              action === id && id !== 'request' && 'ring-2 ring-accent/60',
            )}
            icon={<Icon className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />}
          >
            {t[key]}
          </Button>
        ))}
      </nav>
    </GlassCard>
  );
}
