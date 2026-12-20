import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Download, Search } from 'lucide-react';
import { errorMessage, fileUrls } from '../../api/client';
import { useRules } from '../../api/hooks';
import type { Level } from '../../api/types';
import { admin, levelLabels, rulesText as t } from '../../strings';
import {
  Badge,
  Button,
  buttonClasses,
  ChipGroup,
  EmptyState,
  ErrorState,
  LoadingState,
  PillInput,
  Stagger,
  Toggle,
  type ChipOption,
} from '../../ui';
import { PageHeader } from '../ledger/PageHeader';
import { AskSideCard } from './AskSideCard';
import { RuleCard } from './RuleCard';
import {
  filterRules,
  parseLevel,
  parseScope,
  type LevelFilter,
  type ScopeFilter,
} from './ruleFilter';

const LEVEL_OPTIONS: ChipOption<LevelFilter>[] = [
  { value: 'all', label: t.allLevels },
  ...(['must', 'should', 'advisory'] as Level[]).map((value) => ({
    value,
    label: levelLabels[value],
  })),
];
const SCOPE_OPTIONS: ChipOption<ScopeFilter>[] = [
  { value: 'all', label: t.allScopes },
  { value: 'form', label: t.scopes.form },
  { value: 'field', label: t.scopes.field },
];

/** Rules Library (docs/SPEC.md 15.7): ?q= search, ?level= and ?scope= filters. */
export default function RulesPage() {
  const rules = useRules();
  const [params, setParams] = useSearchParams();
  const [hindi, setHindi] = useState(false);
  const q = params.get('q') ?? '';
  const level = parseLevel(params.get('level'));
  const scope = parseScope(params.get('scope'));

  const setParam = (key: string, value: string) => {
    const p = new URLSearchParams(params);
    if (value && value !== 'all') p.set(key, value);
    else p.delete(key);
    setParams(p, { replace: true });
  };

  const all = rules.data?.rules;
  const shown = useMemo(() => filterRules(all ?? [], { q, level, scope }), [all, q, level, scope]);
  const verified = all?.filter((r) => r.verified_by).length ?? 0;
  const filtering = q !== '' || level !== 'all' || scope !== 'all';

  let list;
  if (rules.isPending) list = <LoadingState />;
  else if (rules.isError)
    list = (
      <ErrorState
        title={t.loadError}
        body={errorMessage(rules.error)}
        onRetry={() => void rules.refetch()}
      />
    );
  else if (shown.length === 0)
    list = (
      <EmptyState
        title={t.noMatch}
        body={t.noMatchBody}
        action={
          <Button
            variant="soft"
            onClick={() => setParams(new URLSearchParams(), { replace: true })}
          >
            {t.clearFilters}
          </Button>
        }
      />
    );
  else
    list = (
      <Stagger className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {shown.map((rule) => (
          <RuleCard key={rule.id} rule={rule} hindi={hindi} />
        ))}
      </Stagger>
    );

  return (
    <div className="flex flex-col gap-5">
      <Stagger>
        <PageHeader
          title={admin.rulesTitle}
          intro={t.intro}
          meta={
            rules.data && (
              <>
                <Badge tone="neutral">{t.version(rules.data.version)}</Badge>
                <Badge tone="neutral">{t.counts(rules.data.rules.length, verified)}</Badge>
              </>
            )
          }
          actions={
            <a
              href={fileUrls.rulesExportMd()}
              download="RULES.md"
              className={buttonClasses('soft')}
            >
              <Download className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              {t.exportMd}
            </a>
          }
        />
      </Stagger>

      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-col gap-3">
            <form role="search" onSubmit={(e) => e.preventDefault()}>
              <PillInput
                label={t.searchLabel}
                placeholder={t.searchPlaceholder}
                value={q}
                onChange={(e) => setParam('q', e.target.value)}
                icon={<Search className="h-4 w-4" strokeWidth={1.5} />}
                type="search"
              />
            </form>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
              <ChipGroup
                label={t.levelFilter}
                options={LEVEL_OPTIONS}
                value={level}
                onChange={(v) => setParam('level', v)}
              />
              <ChipGroup
                label={t.scopeFilter}
                options={SCOPE_OPTIONS}
                value={scope}
                onChange={(v) => setParam('scope', v)}
              />
              <Toggle
                checked={hindi}
                onChange={setHindi}
                label={t.hindiTitles}
                className="ml-auto"
              />
            </div>
            {all && filtering && (
              <p className="text-[13px] text-ink-2" role="status">
                {t.results(shown.length)}
              </p>
            )}
          </div>
          {list}
        </div>
        <AskSideCard className="xl:sticky xl:top-6" />
      </div>
    </div>
  );
}
