import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowUp, ThumbsDown, ThumbsUp } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useAsk } from '../../api/hooks';
import type { AskAnswer } from '../../api/types';
import { cn } from '../../lib/cn';
import { ask as t, common } from '../../strings';
import { Button, GlassCard, Orb, Pill, PillInput } from '../../ui';
import { ClauseChips } from './ClauseChips';

type Vote = 'up' | 'down' | null;
type Message =
  | { id: number; role: 'user'; text: string }
  | { id: number; role: 'lens'; text: string; answer?: AskAnswer; failed?: boolean; vote: Vote };

function Paragraphs({ text }: { text: string }) {
  return (
    <>
      {text.split(/\n{2,}/).map((p, i) => (
        <p key={i} className="whitespace-pre-line">
          {p}
        </p>
      ))}
    </>
  );
}

function Speaker({ who, align }: { who: string; align: 'left' | 'right' }) {
  return (
    <span
      className={cn(
        'flex items-center gap-2 text-[13px] font-semibold text-ink-1',
        align === 'right' && 'flex-row-reverse',
      )}
    >
      <Orb size={18} />
      {who}
    </span>
  );
}

/** Ask Lens: questions answered only from the Act and Rules, with clause chips for every source. */
export function AskLensCard({ className }: { className?: string }) {
  const askMutation = useAsk();
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState('');
  const [hint, setHint] = useState<string | null>(null);
  const nextId = useRef(1);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const list = listRef.current;
    if (list) list.scrollTop = list.scrollHeight;
  }, [messages, askMutation.isPending]);

  const send = (text: string) => {
    const q = text.trim();
    if (!q) return setHint(t.tooShort);
    setHint(null);
    setQuestion('');
    setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: q }]);
    askMutation.mutate(q, {
      onSuccess: (answer) =>
        setMessages((m) => [
          ...m,
          { id: nextId.current++, role: 'lens', text: answer.answer, answer, vote: null },
        ]),
      onError: (err) =>
        setMessages((m) => [
          ...m,
          { id: nextId.current++, role: 'lens', text: errorMessage(err), failed: true, vote: null },
        ]),
    });
  };

  const vote = (id: number, v: Vote) =>
    setMessages((all) =>
      all.map((m) =>
        m.id === id && m.role === 'lens' ? { ...m, vote: m.vote === v ? null : v } : m,
      ),
    );

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    send(question);
  };

  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      aria-labelledby="ask-title"
      className={cn('flex flex-col px-5 pb-5 pt-5', className)}
    >
      <div className="relative flex items-start gap-2.5">
        <Orb size={24} className="mt-0.5" />
        <div className="min-w-0">
          <h2 id="ask-title" className="text-title font-medium text-ink-1">
            {t.title}
          </h2>
          <p className="mt-0.5 text-[13px] leading-5 text-ink-2">{t.intro}</p>
        </div>
      </div>

      <div
        ref={listRef}
        aria-live="polite"
        className="relative mt-4 flex max-h-[340px] min-h-[150px] flex-1 flex-col gap-4 overflow-y-auto pr-1"
      >
        {/* Spacer keeps the conversation anchored next to the input, like a chat. */}
        <span className="mt-auto" aria-hidden="true" />
        {messages.length === 0 && (
          <div className="flex flex-col gap-2">
            <p className="text-[13px] font-medium text-ink-1">{t.suggestionsLabel}</p>
            <div className="flex flex-wrap gap-2" role="group" aria-label={t.suggestionsLabel}>
              {t.suggestions.map((s) => (
                <Pill key={s} multiline onClick={() => send(s)}>
                  {s}
                </Pill>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) =>
          m.role === 'user' ? (
            <div key={m.id} className="flex flex-col items-end gap-1.5 text-right">
              <Speaker who={t.you} align="right" />
              <div className="max-w-[88%] text-body text-ink-1">
                <Paragraphs text={m.text} />
              </div>
            </div>
          ) : (
            <div
              key={m.id}
              className="flex flex-col gap-1.5 border-t border-[color:var(--hairline)] pt-3"
            >
              <Speaker who={t.lens} align="left" />
              <div
                className={cn(
                  'flex flex-col gap-2 text-body',
                  m.failed ? 'text-fail-fg' : 'text-ink-1',
                )}
              >
                <Paragraphs text={m.text} />
              </div>
              {m.answer && m.answer.citations.length > 0 && (
                <ClauseChips citations={m.answer.citations} />
              )}
              {!m.failed && (
                <div className="mt-1 flex items-center gap-3">
                  {(['up', 'down'] as const).map((v) => {
                    const Icon = v === 'up' ? ThumbsUp : ThumbsDown;
                    return (
                      <button
                        key={v}
                        type="button"
                        aria-pressed={m.vote === v}
                        aria-label={v === 'up' ? t.helpful : t.notHelpful}
                        title={v === 'up' ? t.helpful : t.notHelpful}
                        onClick={() => vote(m.id, v)}
                        className={cn(
                          'rounded-full p-1 transition-colors',
                          m.vote === v ? 'text-accent' : 'text-ink-label hover:text-ink-1',
                        )}
                      >
                        <Icon className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                      </button>
                    );
                  })}
                  <span className="text-[12px] text-ink-2">
                    {m.answer?.disclaimer || common.disclaimer}
                  </span>
                </div>
              )}
            </div>
          ),
        )}
        {askMutation.isPending && (
          <div
            className="flex items-center gap-2 border-t border-[color:var(--hairline)] pt-3 text-body text-ink-2"
            role="status"
          >
            <Orb size={18} breathing />
            {t.thinking}
          </div>
        )}
      </div>

      <form onSubmit={onSubmit} className="relative mt-auto pt-4">
        <PillInput
          label={t.inputLabel}
          placeholder={t.placeholder}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={500}
          tone="white"
          trailing={
            <Button
              type="submit"
              variant="round"
              size="sm"
              loading={askMutation.isPending}
              aria-label={t.send}
              icon={
                askMutation.isPending ? undefined : (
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
