import { useId, useState, type FormEvent } from 'react';
import { ArrowUp } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useAsk } from '../../api/hooks';
import { cn } from '../../lib/cn';
import { ask as askWords, common, rulesText as t } from '../../strings';
import { Button, GlassCard, Orb, Pill, PillInput } from '../../ui';
import { CitationChips } from './CitationChips';

/** Ask Lens beside the rules: one question at a time, answered only from retrieved clauses. */
export function AskSideCard({
  suggestion,
  className,
}: {
  suggestion?: string;
  className?: string;
}) {
  const titleId = useId();
  const ask = useAsk();
  const [question, setQuestion] = useState('');
  const [asked, setAsked] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);

  const send = (text: string) => {
    const q = text.trim();
    if (!q) {
      setHint(t.askEmpty);
      return;
    }
    setHint(null);
    setAsked(q);
    setQuestion('');
    ask.mutate(q);
  };
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    send(question);
  };

  return (
    <GlassCard
      as="aside"
      variant="strong"
      halftone
      aria-labelledby={titleId}
      className={cn('flex flex-col gap-4 px-5 py-5', className)}
    >
      <div className="relative flex items-start gap-2.5">
        <Orb size={28} />
        <div className="min-w-0">
          <h2 id={titleId} className="text-title font-medium text-ink-1">
            {t.askTitle}
          </h2>
          <p className="mt-0.5 text-[13px] leading-5 text-ink-2">{t.askIntro}</p>
        </div>
      </div>

      <div
        className="relative flex max-h-[min(460px,60vh)] flex-col gap-3 overflow-y-auto pr-1"
        aria-live="polite"
      >
        {!asked && suggestion && (
          <div className="flex flex-col items-start gap-2">
            <span className="section-label">{t.askSuggestion}</span>
            <Pill multiline onClick={() => send(suggestion)}>
              {suggestion}
            </Pill>
          </div>
        )}
        {asked && (
          <p className="self-end rounded-[18px] rounded-br-md bg-white px-4 py-2.5 text-body text-ink-1 shadow-pill">
            {asked}
          </p>
        )}
        {ask.isPending && (
          <p className="flex items-center gap-2 text-body text-ink-2" role="status">
            <Orb size={18} breathing />
            {t.askThinking}
          </p>
        )}
        {ask.isError && (
          <p role="alert" className="text-body text-fail-fg">
            {errorMessage(ask.error)}
          </p>
        )}
        {ask.data && !ask.isPending && (
          <div className="flex flex-col gap-2.5 border-t border-[color:var(--hairline)] pt-3">
            <span className="flex items-center gap-2 text-[13px] font-semibold text-ink-1">
              <Orb size={16} />
              {askWords.lens}
            </span>
            <p className="whitespace-pre-line text-body text-ink-1">{ask.data.answer}</p>
            {ask.data.citations.length > 0 && <CitationChips citations={ask.data.citations} />}
            <p className="text-[12px] text-ink-2">{ask.data.disclaimer || common.disclaimer}</p>
          </div>
        )}
      </div>

      <form onSubmit={onSubmit} className="relative">
        <PillInput
          label={t.askLabel}
          placeholder={t.askPlaceholder}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={500}
          tone="white"
          trailing={
            <Button
              type="submit"
              variant="round"
              size="sm"
              loading={ask.isPending}
              aria-label={t.ask}
              icon={
                ask.isPending ? undefined : (
                  <ArrowUp className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                )
              }
            />
          }
        />
        {hint && (
          <p role="alert" className="mt-2 text-[12px] text-fail-fg">
            {hint}
          </p>
        )}
      </form>
    </GlassCard>
  );
}
