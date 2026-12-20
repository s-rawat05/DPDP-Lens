import { BellRing, Timer, Workflow } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useRunReminders, useSystem } from '../../api/hooks';
import { ledgerText as t } from '../../strings';
import { Button, Skeleton, useToast } from '../../ui';

/** n8n status indicator plus "Run reminders now" (POST /api/reminders/run). */
export function RemindersControl() {
  const system = useSystem();
  const run = useRunReminders();
  const toast = useToast();
  const n8n = system.data?.n8n_enabled === true;
  const Icon = n8n ? Workflow : Timer;

  return (
    <>
      <span
        title={t.remindersHint}
        className="inline-flex h-pill items-center gap-2 rounded-pill border border-white bg-white/80 px-3.5 text-[13px] font-medium text-ink-1 shadow-pill"
      >
        <span
          className={`h-2 w-2 rounded-full ${n8n ? 'bg-ok-fg' : 'bg-info-fg'}`}
          aria-hidden="true"
        />
        <Icon className="h-4 w-4 text-ink-2" strokeWidth={1.5} aria-hidden="true" />
        {system.isPending ? (
          <Skeleton className="w-40" />
        ) : n8n ? (
          t.remindersN8n
        ) : (
          t.remindersBuiltIn
        )}
      </span>
      <Button
        variant="primary"
        icon={<BellRing className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
        loading={run.isPending}
        onClick={() =>
          run.mutate(undefined, {
            onSuccess: (res) => toast.show(t.remindersSent(res.sent), 'success'),
            onError: (err) => toast.show(errorMessage(err), 'error'),
          })
        }
      >
        {t.runReminders}
      </Button>
    </>
  );
}
