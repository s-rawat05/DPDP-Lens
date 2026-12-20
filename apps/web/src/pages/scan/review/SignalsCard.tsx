import { CircleCheck, CircleHelp, CircleMinus, Quote } from 'lucide-react';
import type { ScanDetail, Signal } from '../../../api/types';
import { reviewText as t, scanLabels } from '../../../strings';
import { Badge, GlassCard, SectionLabel } from '../../../ui';
import { orderedSignals } from './reviewState';
import { useScanPatch } from './useFieldPatch';
import { YesNo } from './YesNo';

const ICON = { true: CircleCheck, false: CircleMinus, unclear: CircleHelp } as const;

function signalLabel(name: string): string {
  return scanLabels.signal[name] ?? name.replace(/_/g, ' ');
}

/** Form-level signals as chips; "unclear" ones (and ones the user set) get a Yes/No answer. */
export function SignalsCard({ scan }: { scan: ScanDetail }) {
  const patch = useScanPatch(scan.id);
  const signals = orderedSignals(scan.signals);
  const askable = signals.filter((s) => s.value === 'unclear' || s.source === 'user');
  const answer = (s: Signal, value: boolean) =>
    patch.send({ signal_overrides: { [s.name]: value ? 'true' : 'false' } });

  return (
    <GlassCard as="section" variant="strong" aria-labelledby="signals-title" className="px-6 py-5">
      <SectionLabel as="h2" id="signals-title">
        {t.signalsTitle}
      </SectionLabel>
      <p className="mt-1 text-[13px] text-ink-2">{t.signalsHint}</p>
      <ul className="mt-3 flex flex-wrap gap-2">
        {signals.map((s) => {
          const Icon = ICON[s.value];
          return (
            <li key={s.name}>
              <Badge
                tone={s.value === 'unclear' ? 'flag' : s.value === 'true' ? 'info' : 'neutral'}
                title={s.evidence ? `${t.signalEvidence} “${s.evidence}”` : undefined}
                icon={
                  <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                }
              >
                {signalLabel(s.name)}: {t.signalValue[s.value]}
                {s.source === 'user' && <span className="text-ink-label"> ({t.setByYou})</span>}
              </Badge>
            </li>
          );
        })}
      </ul>
      {signals.some((s) => s.value === 'true' && s.evidence) && (
        <ul className="mt-3 flex flex-col gap-1">
          {signals
            .filter((s) => s.value === 'true' && s.evidence)
            .map((s) => (
              <li key={s.name} className="flex items-start gap-2 text-[12px] leading-5 text-ink-2">
                <Quote
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-label"
                  strokeWidth={1.5}
                  aria-hidden="true"
                />
                <span>
                  {signalLabel(s.name)}. {t.signalEvidence} “{s.evidence}”
                </span>
              </li>
            ))}
        </ul>
      )}
      {askable.length > 0 && (
        <ul className="mt-4 flex flex-col gap-2">
          {askable.map((s) => (
            <li
              key={s.name}
              className="flex flex-col gap-2 rounded-[16px] bg-white/60 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <span className="text-body text-ink-1">
                {signalLabel(s.name)}?
                {s.value === 'unclear' && (
                  <span className="block text-[12px] text-ink-2">{s.note || t.signalNote}</span>
                )}
              </span>
              <YesNo
                label={signalLabel(s.name)}
                value={s.value === 'unclear' ? null : s.value === 'true'}
                disabled={patch.pending}
                onChange={(v) => answer(s, v)}
              />
            </li>
          ))}
        </ul>
      )}
    </GlassCard>
  );
}
