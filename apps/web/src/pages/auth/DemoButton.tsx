import { useNavigate } from 'react-router-dom';
import { FlaskConical } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useDemoLogin, useSystem } from '../../api/hooks';
import { auth as t } from '../../strings';
import { Button } from '../../ui';

/** "Try the sample organisation", shown only when the server runs in demo mode. */
export function DemoButton() {
  const system = useSystem();
  const demo = useDemoLogin();
  const navigate = useNavigate();
  if (!system.data?.demo_mode) return null;

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-3 text-[12px] text-ink-label" aria-hidden="true">
        <span className="h-px flex-1 bg-[color:var(--hairline)]" />
        {t.or}
        <span className="h-px flex-1 bg-[color:var(--hairline)]" />
      </div>
      <Button
        variant="soft"
        size="lg"
        className="w-full"
        loading={demo.isPending}
        icon={
          <FlaskConical className="h-4 w-4 text-info-fg" strokeWidth={1.75} aria-hidden="true" />
        }
        onClick={() =>
          demo.mutate(undefined, { onSuccess: () => navigate('/', { replace: true }) })
        }
      >
        {demo.isPending ? t.tryingSample : t.trySample}
      </Button>
      {demo.isError ? (
        <p role="alert" className="text-[12px] leading-5 text-fail-fg">
          {errorMessage(demo.error)}
        </p>
      ) : (
        <p className="text-center text-[12px] leading-5 text-ink-2">{t.sampleHint}</p>
      )}
    </div>
  );
}
