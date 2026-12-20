import { Link } from 'react-router-dom';
import { ArrowUpRight } from 'lucide-react';
import type { Rule } from '../../api/types';
import { formatLongDate } from '../../lib/dates';
import { rulesText as t } from '../../strings';
import { GlassCard } from '../../ui';
import { monoCls } from '../ledger/format';
import { LevelBadge, ProvisionChips, VerifiedBadge } from './RuleBadges';

/** A rule in the library list; the whole card opens the rule. */
export function RuleCard({ rule, hindi }: { rule: Rule; hindi: boolean }) {
  return (
    <GlassCard
      as="article"
      variant="strong"
      radius="tile"
      lift
      className="group flex h-full flex-col gap-3 px-5 py-5"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className={`${monoCls} font-semibold text-ink-2`}>{rule.id}</span>
        <LevelBadge level={rule.level} />
        <span className="text-[12px] text-ink-2">{t.scopes[rule.scope]}</span>
        <span
          className="ml-auto flex h-8 w-8 items-center justify-center rounded-full bg-white shadow-pill transition-transform group-hover:-translate-y-0.5"
          aria-hidden="true"
        >
          <ArrowUpRight className="h-4 w-4 text-accent" strokeWidth={1.75} />
        </span>
      </div>
      <h2
        lang={hindi ? 'hi' : undefined}
        className={`text-[16px] font-medium leading-6 text-ink-1 ${hindi ? 'font-deva' : ''}`}
      >
        <Link
          to={`/rules/${encodeURIComponent(rule.id)}`}
          className="after:absolute after:inset-0 after:rounded-tile after:content-[''] focus-visible:outline-none focus-visible:after:outline focus-visible:after:outline-2 focus-visible:after:outline-accent"
        >
          {hindi && rule.title_hi ? rule.title_hi : rule.title}
        </Link>
      </h2>
      <ProvisionChips refs={rule.refs} />
      <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-2 pt-1 text-[12px] text-ink-2">
        <VerifiedBadge verifiedBy={rule.verified_by} />
        <span>{t.ruleVersion(rule.version)}</span>
        <span>{t.effective(formatLongDate(rule.effective_from))}</span>
      </div>
    </GlassCard>
  );
}
