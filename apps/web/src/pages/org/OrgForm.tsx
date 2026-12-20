import { useEffect, type ReactNode } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Save } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useUpdateOrg } from '../../api/hooks';
import type { Org, OrgType } from '../../api/types';
import { orgText as t, orgTypeLabels } from '../../strings';
import { Button, GlassCard, Select, TextInput, useToast } from '../../ui';
import { changedFields, DAY_LIMITS, orgSchema, orgToValues, type OrgValues } from './orgSchema';

const ORG_TYPE_OPTIONS = (Object.keys(orgTypeLabels) as OrgType[]).map((value) => ({
  value,
  label: orgTypeLabels[value],
}));

function Section({
  title,
  children,
  className,
}: {
  title: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <GlassCard
      as="section"
      variant="strong"
      className={`flex flex-col gap-4 px-6 py-5 ${className ?? ''}`}
    >
      <h2 className="text-title font-medium text-ink-1">{title}</h2>
      {children}
    </GlassCard>
  );
}

/** PATCH /api/org with only the changed fields; owner only. */
export function OrgForm({ org, canEdit }: { org: Org; canEdit: boolean }) {
  const update = useUpdateOrg();
  const toast = useToast();
  const { register, handleSubmit, formState, reset } = useForm<OrgValues>({
    resolver: zodResolver(orgSchema),
    defaultValues: orgToValues(org),
  });
  const errors = formState.errors;

  useEffect(() => reset(orgToValues(org)), [org, reset]);

  const onSubmit = handleSubmit((values) => {
    const patch = changedFields(values, org);
    if (Object.keys(patch).length === 0) {
      toast.show(t.unchanged, 'info');
      return;
    }
    update.mutate(patch, { onSuccess: () => toast.show(t.saved, 'success') });
  });

  const dayInput = (name: keyof typeof DAY_LIMITS, label: string, hint: string) => (
    <TextInput
      label={label}
      hint={hint}
      type="number"
      inputMode="numeric"
      min={DAY_LIMITS[name][0]}
      max={DAY_LIMITS[name][1]}
      step={1}
      error={errors[name]?.message}
      {...register(name)}
    />
  );

  return (
    <form onSubmit={onSubmit} noValidate>
      <fieldset disabled={!canEdit || update.isPending} className="flex flex-col gap-5">
        <legend className="sr-only">{t.aboutTitle}</legend>
        {!canEdit && (
          <p role="note" className="rounded-[18px] bg-flag-bg px-4 py-3 text-[13px] text-flag-fg">
            {t.ownerOnly}
          </p>
        )}
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <Section title={t.aboutTitle}>
            <TextInput
              label={t.name}
              hint={t.nameHint}
              autoComplete="organization"
              error={errors.name?.message}
              {...register('name')}
            />
            <Select
              label={t.orgType}
              hint={t.orgTypeHint}
              options={ORG_TYPE_OPTIONS}
              error={errors.org_type?.message}
              {...register('org_type')}
            />
            <TextInput
              label={t.slug}
              hint={t.slugHint}
              value={`/p/${org.slug}/n/…`}
              readOnly
              disabled
            />
          </Section>
          <Section title={t.contactTitle}>
            <TextInput
              label={t.contactName}
              hint={t.contactNameHint}
              error={errors.contact_name?.message}
              {...register('contact_name')}
            />
            <TextInput
              label={t.contactEmail}
              hint={t.contactEmailHint}
              type="email"
              autoComplete="email"
              error={errors.contact_email?.message}
              {...register('contact_email')}
            />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <TextInput
                label={t.contactPhone}
                type="tel"
                autoComplete="tel"
                error={errors.contact_phone?.message}
                {...register('contact_phone')}
              />
              <TextInput
                label={t.dpoName}
                hint={t.dpoNameHint}
                error={errors.dpo_name?.message}
                {...register('dpo_name')}
              />
            </div>
          </Section>
        </div>
        <Section title={t.limitsTitle}>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {dayInput('request_response_days', t.responseDays, t.responseDaysHint)}
            {dayInput('purge_after_days', t.purgeDays, t.purgeDaysHint)}
            {dayInput('default_retention_days', t.retention, t.retentionHint)}
          </div>
        </Section>
        {update.isError && (
          <p
            role="alert"
            className="rounded-[14px] bg-fail-bg px-4 py-2.5 text-[13px] text-fail-fg"
          >
            {errorMessage(update.error)}
          </p>
        )}
        {canEdit && (
          <div className="flex justify-end">
            <Button
              type="submit"
              size="lg"
              loading={update.isPending}
              icon={<Save className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
            >
              {t.save}
            </Button>
          </div>
        )}
      </fieldset>
    </form>
  );
}
