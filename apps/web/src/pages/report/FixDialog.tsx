import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { Wand2 } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useCreateFix, useScan } from '../../api/hooks';
import type { FixBody, Report } from '../../api/types';
import { formatLongDate } from '../../lib/dates';
import { useCurrentMe } from '../../layout/meContext';
import { fixDialogText as t } from '../../strings';
import { Button, Drawer, SectionLabel, TextInput } from '../../ui';
import { addDays, fieldsNeedingPurpose, isoDate } from './reportLogic';

function FixForm({ report, onCancel }: { report: Report; onCancel: () => void }) {
  const navigate = useNavigate();
  const me = useCurrentMe();
  const scan = useScan(report.scan_id);
  const createFix = useCreateFix(report.id);
  const [date, setDate] = useState('');
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const fields = fieldsNeedingPurpose(report.field_rows);
  const saved = Object.fromEntries(
    (scan.data?.fields ?? []).map((f) => [f.field_id, f.purpose_text]),
  );
  const retention = me.org.default_retention_days;
  const tomorrow = isoDate(addDays(1));
  const value = (id: string) => drafts[id] ?? saved[id] ?? '';

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (date && date < tomorrow) return setError(t.deletionPast);
    setError(null);
    const purposes: Record<string, string> = {};
    for (const f of fields) {
      const text = value(f.field_id).trim();
      if (text) purposes[f.field_id] = text;
    }
    const body: FixBody = { field_purposes: purposes };
    if (date) body.deletion_date = date;
    createFix.mutate(body, {
      onSuccess: (fix) => navigate(`/fixes/${encodeURIComponent(fix.id)}`),
      onError: (err) => setError(errorMessage(err)),
    });
  };

  return (
    <form id="fix-form" onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
      <TextInput
        type="date"
        label={t.deletionLabel}
        hint={t.deletionHint(formatLongDate(isoDate(addDays(retention))), retention)}
        min={tomorrow}
        value={date}
        onChange={(e) => setDate(e.target.value)}
        className="max-w-[240px]"
      />
      <div>
        <SectionLabel as="h3">{t.purposesTitle}</SectionLabel>
        <p className="mt-1 text-[13px] text-ink-2">
          {fields.length === 0 ? t.none : t.purposesHint}
        </p>
        <div className="mt-3 flex flex-col gap-3">
          {fields.map((f) => (
            <TextInput
              key={f.field_id}
              label={f.label}
              placeholder={t.purposePlaceholder}
              maxLength={300}
              value={value(f.field_id)}
              onChange={(e) => setDrafts((d) => ({ ...d, [f.field_id]: e.target.value }))}
            />
          ))}
        </div>
      </div>
      {error && (
        <p role="alert" className="text-[13px] text-fail-fg">
          {error}
        </p>
      )}
      <div className="flex flex-wrap justify-end gap-2 border-t border-white/70 pt-4">
        <Button variant="ghost" onClick={onCancel} disabled={createFix.isPending}>
          {t.cancel}
        </Button>
        <Button
          type="submit"
          loading={createFix.isPending}
          icon={<Wand2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />}
        >
          {createFix.isPending ? t.submitting : t.submit}
        </Button>
      </div>
    </form>
  );
}

/** Fix form dialog: optional deletion date and per-field reasons, then POST /api/reports/{id}/fix. */
export function FixDialog({
  report,
  open,
  onClose,
}: {
  report: Report;
  open: boolean;
  onClose: () => void;
}) {
  return (
    <Drawer open={open} onClose={onClose} title={t.title} subtitle={t.subtitle}>
      <FixForm report={report} onCancel={onClose} />
    </Drawer>
  );
}
