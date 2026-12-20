import { useId } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { usePublicRequest } from '../../api/hooks';
import type { PublicActionResult, RequestType } from '../../api/types';
import { cn } from '../../lib/cn';
import type { PublicLang, PublicText } from '../../strings';
import { Button, Textarea, TextInput } from '../../ui';
import { publicErrorMessage } from './publicFormat';
import { errorText, REQUEST_TYPES, requestSchema, type RequestValues } from './publicSchemas';

export interface RequestFormProps {
  orgSlug: string;
  noticeId: string;
  /** Request types this notice accepts (PublicNotice.request_types). */
  types: RequestType[];
  t: PublicText;
  lang: PublicLang;
  onDone: (result: PublicActionResult) => void;
}

/** Make a request: type (with plain descriptions), how to reach you, optional details. */
export function RequestForm({ orgSlug, noticeId, types, t, lang, onDone }: RequestFormProps) {
  const mutation = usePublicRequest(orgSlug, noticeId);
  const typeErrorId = useId();
  const { register, handleSubmit, formState, watch } = useForm<RequestValues>({
    resolver: zodResolver(requestSchema),
    defaultValues: { contact: '', details: '' },
  });
  const chosen = watch('type');
  const offered = REQUEST_TYPES.filter((type) => types.length === 0 || types.includes(type));
  const typeError = errorText(t, formState.errors.type?.message);

  const onSubmit = handleSubmit((values) =>
    mutation.mutate(
      { type: values.type, contact: values.contact.trim(), details: values.details.trim() },
      { onSuccess: onDone },
    ),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
      <p className="text-body text-ink-2">{t.requestIntro}</p>
      <fieldset aria-describedby={typeError ? typeErrorId : undefined}>
        <legend className="text-[13px] font-medium text-ink-1">{t.typeLabel}</legend>
        <div className="mt-2 grid gap-2">
          {offered.map((type) => (
            <label
              key={type}
              className={cn(
                'flex cursor-pointer items-start gap-3 rounded-[18px] border px-4 py-3 transition-colors',
                'focus-within:outline focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-accent',
                chosen === type
                  ? 'border-accent/70 bg-white shadow-pill'
                  : 'border-[color:var(--hairline)] bg-white/60 hover:bg-white/85',
              )}
            >
              <input
                type="radio"
                value={type}
                className="mt-1 h-4 w-4 shrink-0 accent-[#F26B3A]"
                {...register('type')}
              />
              <span className="min-w-0">
                <span className="block text-[15px] font-medium text-ink-1">
                  {t.types[type].label}
                </span>
                <span className="block text-[13px] leading-5 text-ink-2">
                  {t.types[type].description}
                </span>
              </span>
            </label>
          ))}
        </div>
        {typeError && (
          <p id={typeErrorId} role="alert" className="mt-1.5 text-[12px] leading-5 text-fail-fg">
            {typeError}
          </p>
        )}
      </fieldset>
      <TextInput
        label={t.contactLabel}
        hint={t.contactHint}
        autoComplete="email"
        error={errorText(t, formState.errors.contact?.message)}
        {...register('contact')}
      />
      <Textarea
        label={t.detailsLabel}
        hint={t.detailsHint}
        rows={4}
        maxLength={2000}
        error={errorText(t, formState.errors.details?.message)}
        {...register('details')}
      />
      {mutation.isError && (
        <p
          role="alert"
          className="rounded-[14px] bg-fail-bg px-4 py-2.5 text-[13px] leading-5 text-fail-fg"
        >
          {publicErrorMessage(mutation.error, t, lang)}
        </p>
      )}
      <Button
        type="submit"
        size="lg"
        className="w-full sm:w-auto sm:self-start"
        loading={mutation.isPending}
      >
        {mutation.isPending ? t.sending : t.submitRequest}
      </Button>
    </form>
  );
}
