import { BookOpenText, ShieldQuestion } from 'lucide-react';
import type { Finding, RuleRef } from '../../api/types';
import { cn } from '../../lib/cn';
import { reportText as t, scanLabels } from '../../strings';
import { Badge, Button, StatusPill, UnverifiedRuleBadge, type Status } from '../../ui';
import { hasWhy } from './reportLogic';

/** One chip per cited provision, e.g. "Section 6(1)"; the instrument is in the tooltip and name. */
export function ProvisionChips({ refs, className }: { refs: RuleRef[]; className?: string }) {
  if (refs.length === 0) return null;
  return (
    <ul className={cn('flex flex-wrap gap-1.5', className)}>
      {refs.map((r, i) => (
        <li key={`${r.instrument}-${r.provision}-${i}`}>
          <Badge
            tone="info"
            title={`${r.instrument}, ${r.provision}${r.note ? ` (${r.note})` : ''}`}
            icon={<BookOpenText className="h-3.5 w-3.5" strokeWidth={1.5} aria-hidden="true" />}
          >
            <span className="sr-only">{r.instrument}, </span>
            {r.provision}
          </Badge>
        </li>
      ))}
    </ul>
  );
}

const RESULT_STATUS: Record<Finding['result'], Status> = {
  fail: 'fail',
  unclear: 'unclear',
  check_exemption: 'check_exemption',
  note: 'note',
  pass: 'pass',
  not_applicable: 'info',
};

export interface FindingItemProps {
  finding: Finding;
  onWhy: (ruleId: string) => void;
  /** Hide the result pill (e.g. when the row already shows a status). */
  hideResult?: boolean;
  className?: string;
}

/** Message, provisions, level, "Unverified rule", exemption note and the Why? button. */
export function FindingItem({ finding: f, onWhy, hideResult, className }: FindingItemProps) {
  return (
    <div className={cn('flex flex-col gap-2 sm:flex-row sm:items-start', className)}>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          {!hideResult && <StatusPill size="sm" status={RESULT_STATUS[f.result]} />}
          <span className="text-[14px] font-medium leading-6 text-ink-1">{f.title}</span>
        </div>
        <p className="mt-0.5 text-body text-ink-1/90">{f.message_en}</p>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <ProvisionChips refs={f.refs} />
          {f.level !== 'info' && <Badge>{scanLabels.level[f.level]}</Badge>}
          {!f.verified && <UnverifiedRuleBadge />}
        </div>
        {f.result === 'check_exemption' && f.exemption_note && (
          <p className="mt-2 flex items-start gap-2 rounded-[14px] bg-flag-bg/70 px-3 py-2 text-[13px] leading-5 text-flag-fg">
            <ShieldQuestion
              className="mt-0.5 h-4 w-4 shrink-0"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span>
              <span className="font-medium">{t.exemption}</span> {f.exemption_note}
            </span>
          </p>
        )}
      </div>
      {hasWhy(f.rule_id) && (
        <Button
          variant="soft"
          size="sm"
          onClick={() => onWhy(f.rule_id)}
          aria-label={t.whyFor(f.title)}
          className="self-start"
        >
          {t.why}
        </Button>
      )}
    </div>
  );
}
