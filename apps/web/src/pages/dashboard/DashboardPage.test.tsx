import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Dashboard, Me, SystemInfo } from '../../api/types';
import { MeContext } from '../../layout/meContext';
import { ToastProvider } from '../../ui';
import DashboardPage from './DashboardPage';

const system: SystemInfo = {
  version: '0.1.0',
  llm_provider: 'none',
  llm_model: null,
  embed_provider: 'hash',
  offline_mode: false,
  ocr_engine: 'tesseract',
  email_mode: 'outbox',
  n8n_enabled: false,
  demo_mode: true,
  duties_effective_date: '2027-05-13',
};
const me: Me = {
  user: { id: 'u1', email: 'owner@example.edu', role: 'owner' },
  org: {
    id: 'o1',
    name: 'Sample Org',
    slug: 'sample-org',
    org_type: 'student_club',
    contact_name: 'Asha Verma',
    contact_email: '',
    contact_phone: '',
    dpo_name: '',
    default_retention_days: 90,
    request_response_days: 90,
    purge_after_days: 30,
    is_sample: true,
  },
};
const dashboard: Dashboard = {
  last_scan: {
    scan_id: 's1',
    report_id: 'r1',
    form_title: 'Fest Registration Form',
    source_type: 'google_form',
    status: 'checked',
    score: 38,
    at: '2026-12-20T08:00:00Z',
  },
  requests_due_this_week: 2,
  open_requests: 3,
  overdue_requests: 1,
  consents_given: 14,
  consents_withdrawn: 1,
  reports_count: 3,
  monitored_forms: 1,
  duties_effective_date: '2027-05-13',
  days_until_duties: 144,
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <MeContext.Provider value={me}>
          <MemoryRouter initialEntries={['/']}>
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/scans/:id" element={<p>Scan page</p>} />
            </Routes>
          </MemoryRouter>
        </MeContext.Provider>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe('DashboardPage', () => {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === '/api/system') return json(system);
    if (path === '/api/dashboard') return json(dashboard);
    if (path === '/api/scans' && init?.method === 'POST')
      return json({ scan_id: 's9', status: 'queued' }, 202);
    return json({ detail: 'Not found' }, 404);
  });

  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 11, 20, 9, 15));
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    fetchMock.mockClear();
  });

  it('greets by local time and shows live numbers', async () => {
    renderPage();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Good morning, Asha. Which form should we check today?',
    );
    expect(await screen.findByText('Fest Registration Form')).toBeInTheDocument();
    expect(screen.getByText('38/100')).toBeInTheDocument();
    expect(screen.getByText('2 due this week, 1 overdue')).toBeInTheDocument();
    expect(screen.getByText('14 given, 1 withdrawn')).toBeInTheDocument();
    expect(await screen.findByText('144 days')).toBeInTheDocument();
    expect(screen.getByText('until DPDP duties apply (13 May 2027)')).toBeInTheDocument();
  });

  it('starts a Google Form scan and opens it', async () => {
    renderPage();
    fireEvent.change(screen.getByLabelText('Form or website link'), {
      target: { value: 'forms.gle/abc123' },
    });
    fireEvent.click(screen.getAllByRole('button', { name: 'Scan' })[0]);
    expect(await screen.findByText('Scan page')).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      source_type: 'google_form',
      url: 'https://forms.gle/abc123',
    });
  });

  it('explains an unusable link instead of sending it', async () => {
    renderPage();
    fireEvent.change(screen.getByLabelText('Form or website link'), {
      target: { value: 'not a link' },
    });
    fireEvent.click(screen.getAllByRole('button', { name: 'Scan' })[0]);
    expect(await screen.findByRole('alert')).toHaveTextContent("doesn't look like a web link");
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false),
    );
  });
});
