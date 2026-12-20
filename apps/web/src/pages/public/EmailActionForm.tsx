import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { usePublicConsent, usePublicWithdraw } from '../../api/hooks';
import type { PublicActionResult } from '../../api/types';
import type { PublicLang, PublicText } from '../../strings';
import { Button, TextInput } from '../../ui';
import { publicErrorMessage } from './publicFormat';
import { emailSchema, errorText, type EmailValues } from './publicSchemas';

export interface EmailActionFormProps {
  kind: 'consent' | 'withdraw';
  orgSlug: string;
  noticeId: string;
  t: PublicText;
  lang: PublicLang;
  onDone: (result: PublicActionResult) => void;
}

/** Give or withdraw consent with an email address (the API stores only a salted hash of it). */
export function EmailActionForm({
  kind,
  orgSlug,
  noticeId,
  t,
  lang,
  onDone,
}: EmailActionFormProps) {
  const give = usePublicConsent(orgSlug, noticeId);
  const withdraw = usePublicWithdraw(orgSlug, noticeId);
  const mutation = kind === 'consent' ? give : withdraw;
  const { register, handleSubmit, formState } = useForm<EmailValues>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: '' },
  });

  const onSubmit = handleSubmit((values) => mutation.mutate(values, { onSuccess: onDone }));

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <p className="text-body text-ink-2">
        {kind === 'consent' ? t.consentIntro : t.withdrawIntro}
      </p>
      <TextInput
        label={t.emailLabel}
        hint={t.emailHint}
        type="email"
        inputMode="email"
        autoComplete="email"
        error={errorText(t, formState.errors.email?.message)}
        {...register('email')}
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
        {mutation.isPending ? t.sending : kind === 'consent' ? t.consentSubmit : t.withdrawSubmit}
      </Button>
    </form>
  );
}
