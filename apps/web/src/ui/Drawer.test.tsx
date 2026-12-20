import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Drawer } from './Drawer';

describe('Drawer', () => {
  it('is a labelled modal dialog that closes on Escape', async () => {
    const onClose = vi.fn();
    render(
      <Drawer open onClose={onClose} title="Why this flag?">
        <button type="button">Inside</button>
      </Drawer>,
    );
    const dialog = screen.getByRole('dialog', { name: 'Why this flag?' });
    expect(dialog).toHaveAttribute('aria-modal', 'true');
    fireEvent.keyDown(dialog, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('keeps Tab focus inside the panel', () => {
    render(
      <Drawer open onClose={() => undefined} title="T">
        <button type="button">Last</button>
      </Drawer>,
    );
    const close = screen.getByRole('button', { name: 'Close' });
    const last = screen.getByRole('button', { name: 'Last' });
    last.focus();
    fireEvent.keyDown(last, { key: 'Tab' });
    expect(document.activeElement).toBe(close);
    fireEvent.keyDown(close, { key: 'Tab', shiftKey: true });
    expect(document.activeElement).toBe(last);
  });

  it('renders nothing when closed', () => {
    render(
      <Drawer open={false} onClose={() => undefined} title="Hidden">
        x
      </Drawer>,
    );
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});
