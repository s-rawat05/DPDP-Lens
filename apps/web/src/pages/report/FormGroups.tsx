import { Link } from 'react-router-dom';
import { CircleCheck, CircleHelp, Lightbulb, StickyNote } from 'lucide-react';
import type { Finding, FormGroup } from '../../api/types';
import { reportText as t } from '../../strings';
import { buttonClasses, GlassCard, SectionLabel, StatusPill } from '../../ui';
import { FindingItem, ProvisionChips } from './FindingItem';
import { groupViews } from './reportLogic';

/** "Whole form": one card per group (notice, contact, erasure, consent, children). */
export function FormGroups({
  groups,
  onWhy,
}: {
  groups: FormGroup[];
  onWhy: (ruleId: string) => void;
}) {
  if (groups.length === 0) return null;
  return (
    <section aria-labelledby="whole-form-title" className="flex flex-col gap-3">
      <SectionLabel as="h2" id="whole-form-title" className="px-2">
        {t.wholeFormTitle}
      </SectionLabel>
      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
        {groupViews(groups).map(({ group, issues, passed }) => (
          <GlassCard
            key={group.group}
            as="article"
            variant="strong"
            radius="tile"
            className="px-5 py-5"
          >
            <header className="flex flex-wrap items-center gap-2">
              <h3 className="flex-1 text-title font-medium text-ink-1">{group.title_en}</h3>
              <StatusPill size="sm" status={group.status} />
            </header>
            {issues.length > 0 && group.fix_label_en && (
              <p className="mt-1.5 flex items-center gap-1.5 text-[13px] text-ink-2">
                <Lightbulb className="h-4 w-4 text-accent" strokeWidth={1.75} aria-hidden="true" />
                {group.fix_label_en}
              </p>
            )}
            {issues.length > 0 && (
              <ul className="mt-3 flex flex-col divide-y divide-white/80">
                {issues.map((f) => (
                  <li key={`${f.rule_id}-${f.result}`} className="py-3 first:pt-0 last:pb-0">
                    <FindingItem finding={f} onWhy={onWhy} />
                  </li>
                ))}
              </ul>
            )}
            {passed.length > 0 && (
              <ul className="mt-3 flex flex-col gap-1">
                {passed.map((f) => (
                  <li key={f.rule_id} className="flex items-center gap-2 text-[13px] text-ink-2">
                    <CircleCheck
                      className="h-4 w-4 shrink-0 text-ok-fg"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <span className="flex-1">{f.title}</span>
                    <button
                      type="button"
                      onClick={() => onWhy(f.rule_id)}
                      className="rounded-pill px-2 text-[12px] font-medium text-ink-2 underline decoration-[color:var(--hairline)] underline-offset-4 hover:text-ink-1"
                      aria-label={t.whyFor(f.title)}
                    >
                      {t.why}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </GlassCard>
        ))}
      </div>
    </section>
  );
}

/** "May not apply" notes and the items we could not decide. */
export function NotesCard({
  notes,
  unclear,
  scanId,
  onWhy,
}: {
  notes: Finding[];
  unclear: Finding[];
  scanId: string;
  onWhy: (ruleId: string) => void;
}) {
  if (notes.length === 0 && unclear.length === 0) return null;
  return (
    <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
      {unclear.length > 0 && (
        <GlassCard
          as="section"
          variant="strong"
          radius="tile"
          aria-labelledby="unclear-title"
          className="px-5 py-5"
        >
          <h2
            id="unclear-title"
            className="flex items-center gap-2 text-title font-medium text-ink-1"
          >
            <CircleHelp className="h-5 w-5 text-info-fg" strokeWidth={1.5} aria-hidden="true" />
            {t.unclearTitle}
          </h2>
          <p className="mt-1 text-[13px] text-ink-2">{t.unclearHint}</p>
          <ul className="mt-3 flex flex-col gap-3">
            {unclear.map((f) => (
              <li key={`${f.rule_id}-${f.field_id ?? ''}`}>
                <FindingItem finding={f} onWhy={onWhy} hideResult />
              </li>
            ))}
          </ul>
          <Link
            to={`/scans/${encodeURIComponent(scanId)}`}
            className={buttonClasses('soft', 'sm', 'mt-4')}
          >
            {t.unclearAnswer}
          </Link>
        </GlassCard>
      )}
      {notes.length > 0 && (
        <GlassCard
          as="section"
          variant="strong"
          radius="tile"
          aria-labelledby="notes-title"
          className="px-5 py-5"
        >
          <h2
            id="notes-title"
            className="flex items-center gap-2 text-title font-medium text-ink-1"
          >
            <StickyNote className="h-5 w-5 text-info-fg" strokeWidth={1.5} aria-hidden="true" />
            {t.notesTitle}
          </h2>
          <p className="mt-1 text-[13px] text-ink-2">{t.notesHint}</p>
          <ul className="mt-3 flex flex-col gap-3">
            {notes.map((n) => (
              <li key={n.rule_id}>
                <p className="text-[14px] font-medium text-ink-1">{n.title}</p>
                <p className="mt-0.5 text-body text-ink-1/90">{n.message_en}</p>
                <ProvisionChips refs={n.refs} className="mt-2" />
              </li>
            ))}
          </ul>
        </GlassCard>
      )}
    </div>
  );
}
