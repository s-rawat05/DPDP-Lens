import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { RightsRequest, SystemInfo } from '../../api/types';
import { ToastProvider } from '../../ui';
import LedgerPage from './LedgerPage';

const req = (over: Partial<RightsRequest>): RightsRequest => ({
  id: 'r1',
  reference: 'REQ-AAA111',
  notice_id: 'n1',
  form_title: 'Fest Registration (sample)',
  type: 'erasure',
  status: 'open',
  received_at: '2026-12-01T10:00:00Z',
  due_at: '2027-03-01T10:00:00Z',
  closed_at: null,
  purge_after: null,
  days_left: 70,
  deadline_state: 'ok',
  requester_contact_masked: 'a***@example.com',
  details: '',
  ...over,
});
const requests = [
  req({}),
  req({
    id: 'r2',
    reference: 'REQ-BBB222',
    type: 'access',
    due_at: '2026-12-17T10:00:00Z',
    days_left: -3,
    deadline_state: 'overdue',
  }),
];
const system = { n8n_enabled: true, email_mode: 'smtp' } as SystemInfo;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
  const path = String(input);
  if (path === '/api/system') return json(system);
  if (path === '/api/requests') return json(requests);
  if (path === '/api/consents' || path === '/api/outbox') return json([]);
  if (path === '/api/requests/r2' && init?.method === 'PATCH')
    return json({ ...requests[1], status: 'in_progress' });
  return json({ detail: 'Not found' }, 404);
});

function renderPage(url: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <MemoryRouter initialEntries={[url]}>
          <Routes>
            <Route path="/ledger" element={<LedgerPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => vi.stubGlobal('fetch', fetchMock));
afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockClear();
});

describe('LedgerPage', () => {
  it('lists the most urgent request first with worded deadline chips', async () => {
    renderPage('/ledger');
    const list = await screen.findByRole('list', { name: 'Requests' });
    const rows = within(list).getAllByRole('listitem');
    expect(rows[0]).toHaveTextContent('REQ-BBB222');
    expect(rows[0]).toHaveTextContent('Overdue by 3 days');
    expect(rows[1]).toHaveTextContent('70 days left');
    expect(await screen.findByText('Reminders: n8n connected')).toBeInTheDocument();
  });

  it('changes a request status with PATCH /api/requests/{id}', async () => {
    renderPage('/ledger?tab=requests');
    const select = await screen.findByLabelText('Status of request REQ-BBB222');
    fireEvent.change(select, { target: { value: 'in_progress' } });
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
      expect(call?.[0]).toBe('/api/requests/r2');
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({ status: 'in_progress' });
    });
  });

  it('opens the tab named in ?tab= and shows the Mailpit note in SMTP mode', async () => {
    renderPage('/ledger?tab=inbox');
    expect(
      await screen.findByText('Emails also go to Mailpit at http://localhost:8025'),
    ).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Inbox/ })).toHaveAttribute('aria-selected', 'true');
  });
});
