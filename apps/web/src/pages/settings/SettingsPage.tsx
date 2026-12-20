import type { ReactNode } from 'react';
import { CircleSlash, ShieldCheck } from 'lucide-react';
import { useRules, useSystem } from '../../api/hooks';
import type { SystemInfo } from '../../api/types';
import { formatLongDate } from '../../lib/dates';
import { useCurrentMe } from '../../layout/meContext';
import { admin, settingsText as t } from '../../strings';
import { ErrorState, GlassCard, Skeleton, Stagger } from '../../ui';
import { PageHeader } from '../ledger/PageHeader';

function llmLabel(s: SystemInfo): string {
  if (s.llm_provider === 'none') return t.offlineClassifier;
  return t.llmValue(t.llmProviders[s.llm_provider], s.llm_model);
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <GlassCard as="section" variant="strong" className="flex flex-col gap-4 px-6 py-5">
      <h2 className="text-title font-medium text-ink-1">{title}</h2>
      {children}
    </GlassCard>
  );
}

/** Settings: how this copy of DPDP Lens is set up, how it handles data, and what it does not check. */
export default function SettingsPage() {
  const system = useSystem();
  const rules = useRules();
  const me = useCurrentMe();
  const s = system.data;

  const rows: [string, ReactNode][] = s
    ? [
        [t.rows.llm, llmLabel(s)],
        [t.rows.embeddings, t.embeddings[s.embed_provider] ?? s.embed_provider],
        [t.rows.ocr, t.ocr[s.ocr_engine] ?? s.ocr_engine],
        [t.rows.email, t.email[s.email_mode]],
        [t.rows.reminders, s.n8n_enabled ? t.n8n : t.builtIn],
        [t.rows.offline, s.offline_mode ? t.on : t.off],
        [t.rows.rules, rules.data?.version ?? (rules.isPending ? t.loading : t.unavailable)],
        [t.rows.duties, formatLongDate(s.duties_effective_date)],
        [t.rows.version, s.version],
      ]
    : [];

  return (
    <Stagger className="flex flex-col gap-5">
      <PageHeader title={admin.settingsTitle} intro={t.intro} />
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-2">
        <Card title={t.systemTitle}>
          {system.isError ? (
            <ErrorState bare onRetry={() => void system.refetch()} />
          ) : (
            <dl className="divide-y divide-[color:var(--hairline)]">
              {(s ? rows : Array.from({ length: 6 }, () => null)).map((row, i) => (
                <div
                  key={i}
                  className="grid grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] gap-4 py-3"
                >
                  {row ? (
                    <>
                      <dt className="text-[13px] text-ink-2">{row[0]}</dt>
                      <dd className="text-[14px] font-medium text-ink-1">{row[1]}</dd>
                    </>
                  ) : (
                    <>
                      <Skeleton className="w-32" />
                      <Skeleton className="w-40" />
                    </>
                  )}
                </div>
              ))}
            </dl>
          )}
        </Card>
        <div className="flex flex-col gap-5">
          <Card title={t.dataTitle}>
            <ul className="flex flex-col gap-3">
              {t.dataPoints(me.org.purge_after_days).map((point) => (
                <li key={point} className="flex items-start gap-3 text-body text-ink-1">
                  <ShieldCheck
                    className="mt-0.5 h-4 w-4 shrink-0 text-ok-fg"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  {point}
                </li>
              ))}
            </ul>
          </Card>
          <Card title={t.scopeTitle}>
            <p className="-mt-2 text-body text-ink-2">{t.scopeIntro}</p>
            <ul className="flex flex-col gap-2">
              {t.scopePoints.map((point) => (
                <li key={point} className="flex items-center gap-3 text-body text-ink-1">
                  <CircleSlash
                    className="h-4 w-4 shrink-0 text-ink-label"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  {point}
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </Stagger>
  );
}
