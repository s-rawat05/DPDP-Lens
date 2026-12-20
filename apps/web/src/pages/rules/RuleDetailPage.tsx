import type { ReactNode } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { ApiError, errorMessage } from '../../api/client';
import { useWhy } from '../../api/hooks';
import { formatLongDate } from '../../lib/dates';
import { rulesText as t } from '../../strings';
import {
  buttonClasses,
  ErrorState,
  GlassCard,
  LoadingState,
  ReviewTranslationBadge,
  SectionLabel,
  Stagger,
} from '../../ui';
import { monoCls } from '../ledger/format';
import { AskSideCard } from './AskSideCard';
import { ClauseBlock } from './ClauseBlock';
import { RelatedClauses } from './RelatedClauses';
import { LevelBadge, ProvisionChips, VerifiedBadge } from './RuleBadges';

function Section({
  title,
  intro,
  children,
}: {
  title: string;
  intro?: string;
  children: ReactNode;
}) {
  return (
    <GlassCard as="section" variant="strong" className="flex flex-col gap-3 px-6 py-5">
      <div>
        <h2 className="text-title font-medium text-ink-1">{title}</h2>
        {intro && <p className="mt-0.5 text-[13px] leading-5 text-ink-2">{intro}</p>}
      </div>
      {children}
    </GlassCard>
  );
}

function Code({ label, code }: { label: string; code: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <SectionLabel>{label}</SectionLabel>
      <pre className="whitespace-pre-wrap break-words rounded-[16px] bg-[#2B2A33] px-4 py-3 text-[12.5px] leading-5 text-[#F4EFEA]">
        <code>{code}</code>
      </pre>
    </div>
  );
}

const backLink = (
  <Link to="/rules" className={buttonClasses('ghost', 'sm', 'self-start')}>
    <ArrowLeft className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
    {t.back}
  </Link>
);

/** One rule with its Why? data: exact clause text, related clauses, the check and its messages. */
export default function RuleDetailPage() {
  const { ruleId } = useParams();
  const why = useWhy(ruleId);

  if (why.isPending) return <LoadingState />;
  if (why.isError) {
    const missing = why.error instanceof ApiError && why.error.status === 404;
    return (
      <div className="flex flex-col gap-4">
        {backLink}
        <ErrorState
          title={missing ? t.notFound : undefined}
          body={missing ? t.notFoundBody : errorMessage(why.error)}
          onRetry={missing ? undefined : () => void why.refetch()}
        />
      </div>
    );
  }

  const { rule, clauses, related } = why.data;
  return (
    <div className="flex flex-col gap-4">
      {backLink}
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
        <Stagger className="flex min-w-0 flex-col gap-5">
          <GlassCard
            as="section"
            variant="strong"
            halftone
            className="flex flex-col gap-3 px-6 py-6 sm:px-7"
          >
            <div className="relative flex flex-wrap items-center gap-2">
              <span className={`${monoCls} font-semibold text-ink-2`}>{rule.id}</span>
              <LevelBadge level={rule.level} />
              <span className="text-[12px] text-ink-2">{t.scopes[rule.scope]}</span>
            </div>
            <div className="relative">
              <h1 className="text-[26px] font-medium leading-9 text-ink-1">{rule.title}</h1>
              {rule.title_hi && (
                <p lang="hi" className="mt-1 font-deva text-[15px] text-ink-2">
                  {rule.title_hi}
                </p>
              )}
            </div>
            <ProvisionChips refs={rule.refs} />
            <div className="relative flex flex-wrap items-center gap-x-3 gap-y-2 text-[13px] text-ink-2">
              <VerifiedBadge verifiedBy={rule.verified_by} />
              <span>{t.ruleVersion(rule.version)}</span>
              <span>{t.effective(formatLongDate(rule.effective_from))}</span>
            </div>
            {!rule.verified_by && (
              <p className="relative text-[13px] text-flag-fg">{t.unverifiedHint}</p>
            )}
          </GlassCard>

          <Section title={t.lawTitle} intro={t.lawIntro}>
            {clauses.map((c) => (
              <ClauseBlock
                key={`${c.ref.instrument}-${c.ref.provision}`}
                ruleRef={c.ref}
                clause={c.clause}
              />
            ))}
          </Section>

          <Section title={t.relatedTitle} intro={t.relatedIntro}>
            <RelatedClauses hits={related} />
          </Section>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <Section title={t.checkTitle} intro={t.checkIntro}>
              <Code label={t.appliesWhen} code={rule.applies_if} />
              <Code label={t.passesWhen} code={rule.check} />
            </Section>
            <Section title={t.rationaleTitle}>
              <p className="text-body text-ink-1">{rule.rationale}</p>
              <SectionLabel className="mt-2">{t.fixTitle}</SectionLabel>
              <p className="text-body text-ink-1">{rule.fix.label_en}</p>
              {rule.fix.label_hi && (
                <p lang="hi" className="font-deva text-body text-ink-2">
                  {rule.fix.label_hi}
                </p>
              )}
            </Section>
          </div>

          <Section title={t.messagesTitle}>
            <div className="flex flex-col gap-1">
              <SectionLabel>{t.english}</SectionLabel>
              <p className="text-body text-ink-1">{rule.message_en}</p>
            </div>
            <div className="flex flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <SectionLabel>{t.hindi}</SectionLabel>
                {rule.message_hi_status === 'draft_needs_review' && <ReviewTranslationBadge />}
              </div>
              <p lang="hi" className="font-deva text-body text-ink-1">
                {rule.message_hi}
              </p>
            </div>
          </Section>
        </Stagger>
        <AskSideCard
          key={rule.id}
          suggestion={t.askAbout(rule.title)}
          className="xl:sticky xl:top-6"
        />
      </div>
    </div>
  );
}
