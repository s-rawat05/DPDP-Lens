import { CircleCheck } from 'lucide-react';
import type { FieldRow } from '../../api/types';
import { reportText as t, scanLabels } from '../../strings';
import { GlassCard, SectionLabel, StatusPill } from '../../ui';
import { NecessityChip } from '../scan/review/NecessityChip';
import { FindingItem } from './FindingItem';
import { fieldRowViews } from './reportLogic';

/** Field · Status pill · Finding(s) with a Why? button each (docs/SPEC.md 15.4). */
export function FieldTable({ rows, onWhy }: { rows: FieldRow[]; onWhy: (ruleId: string) => void }) {
  const views = fieldRowViews(rows);
  return (
    <GlassCard
      as="section"
      variant="strong"
      aria-labelledby="fields-title"
      className="px-2 py-5 sm:px-4"
    >
      <SectionLabel as="h2" id="fields-title" className="px-3">
        {t.fieldsTitle}
      </SectionLabel>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-[680px] border-separate border-spacing-y-1.5 text-left">
          <thead>
            <tr className="section-label">
              <th scope="col" className="w-[30%] px-3 py-2 font-medium">
                {t.colField}
              </th>
              <th scope="col" className="w-[120px] px-3 py-2 font-medium">
                {t.colStatus}
              </th>
              <th scope="col" className="px-3 py-2 font-medium">
                {t.colFinding}
              </th>
            </tr>
          </thead>
          <tbody>
            {views.map(({ row, issues, passed }) => (
              <tr key={row.field_id} className="align-top">
                <th scope="row" className="rounded-l-[18px] bg-white/55 px-3 py-3 font-normal">
                  <span className="block text-[14px] font-medium leading-6 text-ink-1">
                    {row.label}
                  </span>
                  <span className="block text-[12px] text-ink-2">
                    {scanLabels.dataType[row.data_type]}
                  </span>
                  {row.is_personal_data && row.necessity && (
                    <NecessityChip value={row.necessity.final_necessity} className="mt-1.5" />
                  )}
                </th>
                <td className="bg-white/55 px-3 py-3">
                  <StatusPill size="sm" status={row.status} />
                </td>
                <td className="rounded-r-[18px] bg-white/55 px-3 py-3">
                  {issues.length > 0 ? (
                    <ul className="flex flex-col gap-3">
                      {issues.map((f) => (
                        <li key={`${f.rule_id}-${f.result}`}>
                          <FindingItem finding={f} onWhy={onWhy} />
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-body text-ink-2">
                      {row.is_personal_data ? t.noFieldFindings : t.notPersonal}
                    </p>
                  )}
                  {passed.length > 0 && (
                    <p className="mt-2 flex items-center gap-1.5 text-[12px] text-ok-fg">
                      <CircleCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                      {t.passedChecks(passed.length)}
                    </p>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </GlassCard>
  );
}
