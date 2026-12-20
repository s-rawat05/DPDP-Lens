import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StatusPill, type Status } from './StatusPill';

const EXPECTED: Record<Status, string> = {
  ok: 'OK',
  flag: 'Flag',
  remove: 'Remove',
  unclear: 'Unclear',
  info: 'Info',
  fail: 'Fail',
  pass: 'Pass',
  check_exemption: 'Check exemption',
  note: 'Note',
};

describe('StatusPill', () => {
  it.each(Object.entries(EXPECTED) as [Status, string][])(
    '%s shows an icon and the word "%s"',
    (status, word) => {
      const { container } = render(<StatusPill status={status} />);
      expect(container.textContent).toBe(word);
      const icon = container.querySelector('svg');
      expect(icon).not.toBeNull();
      expect(icon).toHaveAttribute('aria-hidden', 'true');
    },
  );

  it('accepts a custom word but keeps the icon', () => {
    const { container } = render(<StatusPill status="remove" label="Remove field" />);
    expect(container.textContent).toBe('Remove field');
    expect(container.querySelector('svg')).not.toBeNull();
  });
});
