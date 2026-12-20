import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { PublicNotice } from '../../api/types';
import PublicNoticePage from './PublicNoticePage';

const BASE = '/p/sample-org/n/n1';
const notice: PublicNotice = {
  org_name: 'Sample Org',
  org_slug: 'sample-org',
  notice_id: 'n1',
  form_title: 'Fest Registration (sample)',
  notice_en: {
    html: '',
    markdown:
      '# Privacy notice\n\nWe collect your **name** \\(sample\\).\n\n[Withdraw here](<http://x.test/p/sample-org/n/n1#withdraw>)',
  },
  notice_hi: { html: '', markdown: '# गोपनीयता सूचना\n\nहम आपका **नाम** लेते हैं।' },
  version_hash: 'abcdef0123456789',
  published_at: '2026-12-20T08:00:00Z',
  request_types: ['access', 'correction', 'erasure', 'grievance', 'nomination'],
  contact: { name: 'Desk', email: 'desk@example.edu', phone: '', dpo_name: '' },
  response_days: 90,
  disclaimer: 'DPDP Lens is a compliance aid, not legal advice.',
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
  const path = String(input);
  if (path === BASE && !init?.method?.match(/POST/)) return json(notice);
  if (path === `${BASE}/request`)
    return json({ reference: 'REQ-ABC123', message: 'sent', due_at: '2027-03-20T10:00:00Z' });
  if (path === `${BASE}/withdraw`)
    return json({ detail: 'Too many requests from your connection.' }, 429);
  return json({ detail: 'Not found' }, 404);
});

function renderPage(url = BASE) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <Routes>
          <Route path="/p/:orgSlug/n/:noticeId" element={<PublicNoticePage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock);
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockClear();
});

describe('PublicNoticePage', () => {
  it('switches the notice and the page chrome between English and Hindi', async () => {
    renderPage();
    expect(await screen.findByText('Fest Registration (sample)')).toBeInTheDocument();
    expect(screen.getByText(/We collect your/)).toHaveTextContent('We collect your name (sample).');
    expect(screen.getByRole('button', { name: 'Make a request' })).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('en');

    fireEvent.click(screen.getByRole('radio', { name: 'हिंदी' }));
    expect(await screen.findByText(/हम आपका/)).toBeInTheDocument();
    expect(screen.queryByText(/We collect your/)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'अनुरोध करें' })).toBeInTheDocument();
    expect(
      screen.getByText('DPDP Lens अनुपालन में मदद करने वाला एक साधन है, कानूनी सलाह नहीं।'),
    ).toBeInTheDocument();
    // The English disclaimer stays on every notice page.
    expect(
      screen.getByText('DPDP Lens is a compliance aid, not legal advice.'),
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('hi');

    fireEvent.click(screen.getByRole('radio', { name: 'EN' }));
    expect(await screen.findByText(/We collect your/)).toBeInTheDocument();
  });

  it('validates the request form, then shows the reference and due date', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: 'Make a request' }));
    const panel = await screen.findByRole('region', { name: 'Make a request' });
    fireEvent.click(within(panel).getByRole('button', { name: 'Send request' }));
    expect(await within(panel).findByText('Choose what you need.')).toBeInTheDocument();
    expect(
      within(panel).getByText('Enter an email or phone number we can use to reach you.'),
    ).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith('/request'))).toBe(false);

    fireEvent.click(within(panel).getByRole('radio', { name: /Delete my data/ }));
    fireEvent.change(within(panel).getByLabelText('How should they contact you?'), {
      target: { value: 'asha@example.com' },
    });
    fireEvent.click(within(panel).getByRole('button', { name: 'Send request' }));
    expect(await screen.findByText('REQ-ABC123')).toBeInTheDocument();
    expect(screen.getByText('20 March 2027')).toBeInTheDocument();
    expect(screen.getByText('Response time: up to 90 days')).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([u]) => String(u).endsWith('/request'));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      type: 'erasure',
      contact: 'asha@example.com',
      details: '',
    });
  });

  it('opens Withdraw from the #withdraw link and explains rate limiting in Hindi', async () => {
    renderPage(`${BASE}?lang=hi#withdraw`);
    const panel = await screen.findByRole('region', { name: 'सहमति वापस लें' });
    fireEvent.change(within(panel).getByLabelText('आपका ईमेल'), {
      target: { value: 'asha@example.com' },
    });
    fireEvent.click(within(panel).getByRole('button', { name: 'मेरी सहमति वापस लें' }));
    await waitFor(() =>
      expect(within(panel).getByRole('alert')).toHaveTextContent('कृपया एक मिनट रुककर फिर कोशिश करें'),
    );
  });

  it('shows a friendly message when the notice is not published', async () => {
    renderPage('/p/sample-org/n/missing');
    expect(await screen.findByText('We couldn’t find this notice')).toBeInTheDocument();
  });
});
