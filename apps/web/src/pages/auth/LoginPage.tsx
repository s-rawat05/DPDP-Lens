import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { errorMessage } from '../../api/client';
import { useLogin, useMe } from '../../api/hooks';
import { auth as t } from '../../strings';
import { Button, TextInput } from '../../ui';
import { AuthShell } from './AuthShell';
import { afterLoginPath, loginSchema, type LoginValues } from './authSchemas';
import { DemoButton } from './DemoButton';

export default function LoginPage() {
  const me = useMe();
  const login = useLogin();
  const navigate = useNavigate();
  const location = useLocation();
  const { register, handleSubmit, formState } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
  });

  if (me.data) return <Navigate to={afterLoginPath(location.state)} replace />;

  const onSubmit = handleSubmit((values) =>
    login.mutate(values, {
      onSuccess: () => navigate(afterLoginPath(location.state), { replace: true }),
    }),
  );

  return (
    <AuthShell>
      <h1 className="text-[24px] font-medium leading-8 text-ink-1">{t.loginTitle}</h1>
      <p className="mt-1 text-body text-ink-2">{t.loginSubtitle}</p>
      <form onSubmit={onSubmit} noValidate className="mt-7 flex flex-col gap-4">
        <TextInput
          label={t.email}
          type="email"
          autoComplete="email"
          error={formState.errors.email?.message}
          {...register('email')}
        />
        <TextInput
          label={t.password}
          type="password"
          autoComplete="current-password"
          error={formState.errors.password?.message}
          {...register('password')}
        />
        {login.isError && (
          <p
            role="alert"
            className="rounded-[14px] bg-fail-bg px-4 py-2.5 text-[13px] leading-5 text-fail-fg"
          >
            {errorMessage(login.error)}
          </p>
        )}
        <Button type="submit" size="lg" className="mt-1 w-full" loading={login.isPending}>
          {login.isPending ? t.signingIn : t.signIn}
        </Button>
      </form>
      <div className="mt-4">
        <DemoButton />
      </div>
      <p className="mt-6 text-center text-[13px] text-ink-2">
        {t.noAccount}{' '}
        <Link
          to="/signup"
          state={location.state}
          className="font-medium text-ink-1 underline decoration-accent/50 underline-offset-4 hover:decoration-accent"
        >
          {t.toSignup}
        </Link>
      </p>
    </AuthShell>
  );
}
