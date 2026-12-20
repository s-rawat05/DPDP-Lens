/** Select options for the scan flow (labels in plain English from strings/scanFlow). */
import type { DataType, InputType, Purpose, SourceType } from '../../api/types';
import { scanLabels } from '../../strings';
import type { SelectOption } from '../../ui';

export const PURPOSES = Object.keys(scanLabels.purpose) as Purpose[];

export const purposeOptions: SelectOption<Purpose>[] = PURPOSES.map((value) => ({
  value,
  label: scanLabels.purpose[value],
}));

const DATA_TYPES = Object.keys(scanLabels.dataType) as DataType[];

/** Alphabetical, with "Not personal data" and "Other personal data" at the end. */
export const dataTypeOptions: SelectOption<DataType>[] = [
  ...DATA_TYPES.filter((t) => t !== 'non_personal' && t !== 'other_personal')
    .map((value): SelectOption<DataType> => ({ value, label: scanLabels.dataType[value] }))
    .sort((a, b) => a.label.localeCompare(b.label)),
  ...(['other_personal', 'non_personal'] as const).map((value): SelectOption<DataType> => ({
    value,
    label: scanLabels.dataType[value],
  })),
];

/** Answer types a user can pick when adding a missing question to a paper form. */
const ADDABLE: InputType[] = [
  'short_text',
  'long_text',
  'email',
  'phone',
  'number',
  'date',
  'choice',
  'checkbox',
  'dropdown',
  'file_upload',
  'other',
];

export const inputTypeOptions: SelectOption<InputType>[] = ADDABLE.map((value) => ({
  value,
  label: scanLabels.inputType[value],
}));

export function inputTypeLabel(value: string): string {
  return (scanLabels.inputType as Record<string, string>)[value] ?? value;
}

export const SOURCE_TYPES: SourceType[] = ['google_form', 'website', 'paper'];

export function parseSourceType(value: string | null): SourceType {
  return SOURCE_TYPES.includes(value as SourceType) ? (value as SourceType) : 'google_form';
}
