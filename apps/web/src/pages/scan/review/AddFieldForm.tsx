import { useState, type FormEvent } from 'react';
import { Plus } from 'lucide-react';
import type { InputType } from '../../../api/types';
import { reviewText as t } from '../../../strings';
import { Button, GlassCard, Select, TextInput } from '../../../ui';
import { inputTypeOptions } from '../options';
import { useScanPatch } from './useFieldPatch';

/** Paper edit step: add a question the OCR missed. */
export function AddFieldForm({ scanId, disabled }: { scanId: string; disabled?: boolean }) {
  const patch = useScanPatch(scanId);
  const [label, setLabel] = useState('');
  const [inputType, setInputType] = useState<InputType>('short_text');
  const [error, setError] = useState<string | null>(null);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const text = label.trim();
    if (!text) return setError(t.addEmpty);
    setError(null);
    patch.send(
      { add_field: { label: text, input_type: inputType } },
      { onSuccess: () => setLabel('') },
    );
  };

  return (
    <GlassCard
      as="section"
      variant="normal"
      radius="tile"
      aria-labelledby="add-field-title"
      className="border-dashed px-5 py-4"
    >
      <h3 id="add-field-title" className="text-[15px] font-medium text-ink-1">
        {t.addTitle}
      </h3>
      <form
        onSubmit={onSubmit}
        noValidate
        className="mt-3 flex flex-col gap-3 md:flex-row md:items-end"
      >
        <TextInput
          label={t.addLabel}
          placeholder={t.addPlaceholder}
          value={label}
          maxLength={300}
          error={error ?? undefined}
          disabled={disabled}
          onChange={(e) => setLabel(e.target.value)}
          fieldClassName="flex-1"
        />
        <Select
          label={t.addType}
          options={inputTypeOptions}
          value={inputType}
          disabled={disabled}
          onChange={(e) => setInputType(e.target.value as InputType)}
          fieldClassName="md:w-[200px]"
        />
        <Button
          type="submit"
          variant="soft"
          size="lg"
          loading={patch.pending}
          disabled={disabled}
          icon={<Plus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />}
        >
          {t.addButton}
        </Button>
      </form>
    </GlassCard>
  );
}
