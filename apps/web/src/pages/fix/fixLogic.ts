/** Pure helpers for the fix screen (docs/SPEC.md 15.5). */
import type { FieldChange, Rule3Coverage } from '../../api/types';
import { scanLabels } from '../../strings';
import type { BadgeTone } from '../../ui';

export function splitChanges(changes: readonly FieldChange[]): {
  changed: FieldChange[];
  unchanged: FieldChange[];
} {
  const sorted = [...changes].sort((a, b) => a.position - b.position);
  return {
    changed: sorted.filter((c) => c.kind !== 'keep'),
    unchanged: sorted.filter((c) => c.kind === 'keep'),
  };
}

export const KIND_TONE: Record<FieldChange['kind'], BadgeTone> = {
  keep: 'neutral',
  remove: 'fail',
  make_optional: 'info',
  replace: 'flag',
  add: 'ok',
  edit: 'accent',
};

const COVERAGE_KEYS = Object.keys(scanLabels.rule3) as (keyof typeof scanLabels.rule3)[];

export function coverageItems(c: Rule3Coverage): { key: string; label: string; ok: boolean }[] {
  return COVERAGE_KEYS.map((key) => ({ key, label: scanLabels.rule3[key], ok: Boolean(c[key]) }));
}

/**
 * Plain-English name for a notice slot id, e.g. "purpose" -> "The purpose of the form",
 * "data_items.f3.purpose" -> "Why you need “Phone number”".
 */
export function slotLabel(slot: string, fieldLabels: Record<string, string>): string {
  const known = scanLabels.slot[slot];
  if (known) return known;
  const m = /^data_items\.([^.]+)\.purpose$/.exec(slot);
  if (m) return scanLabels.slotFieldPurpose(fieldLabels[m[1]] ?? m[1]);
  const words = slot.replace(/[._]+/g, ' ').trim();
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : slot;
}

/** field_id -> label, from the "before" side of the diff (falls back to the new label). */
export function fieldLabelMap(changes: readonly FieldChange[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const c of changes) {
    const label = c.before_label ?? c.after_label;
    if (c.field_id && label) out[c.field_id] = label;
  }
  return out;
}

/** First 12 characters of a version hash, for display. */
export function shortHash(hash: string): string {
  return hash.slice(0, 12);
}
