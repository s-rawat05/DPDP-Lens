import { useState } from 'react';
import { ArrowRight, ChevronDown } from 'lucide-react';
import type { FieldChange } from '../../api/types';
import { cn } from '../../lib/cn';
import { fixText as t, scanLabels } from '../../strings';
import { Badge, GlassCard, SectionLabel } from '../../ui';
import { inputTypeLabel } from '../scan/options';
import { KIND_TONE, splitChanges } from './fixLogic';

function After({ c }: { c: FieldChange }) {
  if (c.kind === 'remove' || !c.after_label) return null;
  const meta = [
    c.after_input_type ? inputTypeLabel(c.after_input_type) : null,
    c.after_required === null ? null : c.after_required ? t.required : t.optional,
  ].filter(Boolean);
  return (
    <div className="min-w-0">
      <p className="text-[14px] font-medium text-ink-1">{c.after_label}</p>
      {c.after_label_hi && (
        <p lang="hi" className="font-deva text-[13px] text-ink-2">
          {c.after_label_hi}
        </p>
      )}
      {meta.length > 0 && <p className="text-[12px] text-ink-2">{meta.join(' · ')}</p>}
      {c.after_options.length > 0 && (
        <ul className="mt-1 flex flex-wrap gap-1">
          {c.after_options.map((o, i) => (
            <li key={`${o}-${i}`}>
              <span className="inline-flex h-5 items-center rounded-pill border border-[color:var(--hairline)] bg-white/70 px-2 text-[11px] text-ink-2">
                {o}
              </span>
            </li>
          ))}
        </ul>
      )}
      {c.after_help_text && (
        <p className="mt-1 text-[12px] italic leading-5 text-ink-2">{c.after_help_text}</p>
      )}
    </div>
  );
}

function ChangeRow({ c }: { c: FieldChange }) {
  const removed = c.kind === 'remove';
  return (
    <li className="rounded-[18px] bg-white/60 px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={KIND_TONE[c.kind]}>{scanLabels.changeKind[c.kind]}</Badge>
        {c.rule_ids.map((r) => (
          <span
            key={r}
            className="rounded-pill bg-white/80 px-2 py-0.5 font-mono text-[11px] text-ink-2"
            title={t.rules}
          >
            {r}
          </span>
        ))}
      </div>
      <div className="mt-2 grid grid-cols-1 items-start gap-2 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
        <div className="min-w-0">
          <p className="section-label">{t.before}</p>
          <p className={cn('text-[14px]', removed ? 'text-fail-fg line-through' : 'text-ink-2')}>
            {c.before_label ?? '—'}
          </p>
        </div>
        <ArrowRight
          className="mt-5 hidden h-4 w-4 text-ink-label sm:block"
          strokeWidth={1.5}
          aria-hidden="true"
        />
        <div className="min-w-0">
          <p className="section-label">{t.after}</p>
          {removed ? <p className="text-[14px] text-ink-label">—</p> : <After c={c} />}
        </div>
      </div>
      {c.reason_en && <p className="mt-2 text-[13px] leading-5 text-ink-1/90">{c.reason_en}</p>}
    </li>
  );
}

/** Before/after diff of the corrected form; unchanged questions are folded away. */
export function FormDiff({ changes, summary }: { changes: FieldChange[]; summary: string }) {
  const [showAll, setShowAll] = useState(false);
  const { changed, unchanged } = splitChanges(changes);
  return (
    <GlassCard as="section" variant="strong" aria-labelledby="diff-title" className="px-6 py-6">
      <SectionLabel as="h2" id="diff-title">
        {t.diffTitle}
      </SectionLabel>
      {summary && <p className="mt-2 text-body text-ink-1">{summary}</p>}
      {changed.length === 0 && <p className="mt-3 text-body text-ink-2">{t.noChanges}</p>}
      <ul className="mt-4 flex flex-col gap-2.5">
        {changed.map((c, i) => (
          <ChangeRow key={`${c.field_id ?? 'new'}-${c.kind}-${i}`} c={c} />
        ))}
      </ul>
      {unchanged.length > 0 && (
        <div className="mt-4">
          <button
            type="button"
            aria-expanded={showAll}
            onClick={() => setShowAll((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-pill px-2 py-1 text-[13px] font-medium text-ink-2 hover:text-ink-1"
          >
            <ChevronDown
              className={cn('h-4 w-4 transition-transform', showAll && 'rotate-180')}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            {showAll ? t.hideUnchanged : `${t.showUnchanged} (${t.unchanged(unchanged.length)})`}
          </button>
          {showAll && (
            <ul className="mt-2 flex flex-col gap-1.5">
              {unchanged.map((c) => (
                <li
                  key={c.field_id ?? c.position}
                  className="flex items-center gap-2 rounded-[14px] bg-white/45 px-4 py-2 text-[14px] text-ink-1"
                >
                  <Badge>{scanLabels.changeKind.keep}</Badge>
                  {c.after_label ?? c.before_label}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </GlassCard>
  );
}
