import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { errorMessage } from '../../api/client';
import { useMe, useSignup } from '../../api/hooks';
import { auth as t, orgTypeLabels } from '../../strings';
import { Button, Select, TextInput } from '../../ui';
import { AuthShell } from './AuthShell';
import { ORG_TYPES, signupSchema, type SignupValues } from './authSchemas';
import { DemoButton } from './DemoButton';

const ORG_OPTIONS = ORG_TYPES.map((value) => ({ value, label: orgTypeLabels[value] }));

export default function SignupPage() {
  const me = useMe();
  const signup = useSignup();
  const navigate = useNavigate();
  const { register, handleSubmit, formState } = useForm<SignupValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: { org_type: 'educational_institution' },
  });

  if (me.data) return <Navigate to="/" replace />;

  const onSubmit = handleSubmit((values) =>
    signup.mutate(values, { onSuccess: () => navigate('/', { replace: true }) }),
  );
  const e = formState.errors;

  return (
    <AuthShell>
      <h1 className="text-[24px] font-medium leading-8 text-ink-1">{t.signupTitle}</h1>
      <p className="mt-1 text-body text-ink-2">{t.signupSubtitle}</p>
      <form onSubmit={onSubmit} noValidate className="mt-7 flex flex-col gap-4">
        <TextInput
          label={t.orgName}
          placeholder={t.orgNamePlaceholder}
          autoComplete="organization"
          error={e.org_name?.message}
          {...register('org_name')}
        />
        <Select
          label={t.orgType}
          options={ORG_OPTIONS}
          error={e.org_type?.message}
          {...register('org_type')}
        />
        <TextInput
          label={t.email}
          type="email"
          autoComplete="email"
          error={e.email?.message}
          {...register('email')}
        />
        <TextInput
          label={t.password}
          type="password"
          autoComplete="new-password"
          hint={t.passwordHint}
          error={e.password?.message}
          {...register('password')}
        />
        {signup.isError && (
          <p
            role="alert"
            className="rounded-[14px] bg-fail-bg px-4 py-2.5 text-[13px] leading-5 text-fail-fg"
          >
            {errorMessage(signup.error)}
          </p>
        )}
        <Button type="submit" size="lg" className="mt-1 w-full" loading={signup.isPending}>
          {signup.isPending ? t.creating : t.createAccount}
        </Button>
      </form>
      <div className="mt-4">
        <DemoButton />
      </div>
      <p className="mt-6 text-center text-[13px] text-ink-2">
        {t.haveAccount}{' '}
        <Link
          to="/login"
          className="font-medium text-ink-1 underline decoration-accent/50 underline-offset-4 hover:decoration-accent"
        >
          {t.toLogin}
        </Link>
      </p>
    </AuthShell>
  );
}
