import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  api,
  ApiError,
  errorMessage,
  isPublicPath,
  setUnauthorisedHandler,
  withQuery,
} from './client';

function jsonResponse(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('api client', () => {
  const fetchMock = vi.fn();
  const onUnauthorised = vi.fn();

  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock);
    setUnauthorisedHandler(onUnauthorised);
    window.history.pushState({}, '', '/reports');
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    fetchMock.mockReset();
    onUnauthorised.mockReset();
  });

  it('sends JSON with credentials and parses the reply', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(202, { scan_id: 's1', status: 'queued' }));
    const res = await api.post('/api/scans', {
      source_type: 'google_form',
      url: 'https://forms.gle/x',
    });
    expect(res).toEqual({ scan_id: 's1', status: 'queued' });
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe('/api/scans');
    expect(init.credentials).toBe('include');
    expect(init.headers['Content-Type']).toBe('application/json');
    expect(JSON.parse(init.body)).toEqual({
      source_type: 'google_form',
      url: 'https://forms.gle/x',
    });
  });

  it('throws ApiError with the server detail', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(422, { detail: 'This form needs sign-in.' }));
    const err = await api.get('/api/scans/1').catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(422);
    expect(errorMessage(err)).toBe('This form needs sign-in.');
  });

  it('uses a friendly message when the body is not JSON', async () => {
    fetchMock.mockResolvedValueOnce(new Response('<html>Bad gateway</html>', { status: 502 }));
    const err = await api.get('/api/dashboard').catch((e: unknown) => e);
    expect(errorMessage(err)).toBe('Something went wrong. Please try again.');
    expect(errorMessage(err)).not.toContain('html');
  });

  it('calls the unauthorised handler on 401 in the app', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(401, { detail: 'Please sign in.' }));
    await expect(api.get('/api/reports')).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorised).toHaveBeenCalledTimes(1);
  });

  it('does not redirect on public pages or when asked not to', async () => {
    window.history.pushState({}, '', '/p/fest/n/abc');
    fetchMock.mockResolvedValueOnce(jsonResponse(401, { detail: 'x' }));
    await expect(api.get('/api/me')).rejects.toBeInstanceOf(ApiError);
    window.history.pushState({}, '', '/');
    fetchMock.mockResolvedValueOnce(jsonResponse(401, { detail: 'Wrong email or password.' }));
    await expect(api.post('/api/auth/login', {}, { skipAuthRedirect: true })).rejects.toThrow(
      'Wrong email or password.',
    );
    expect(onUnauthorised).not.toHaveBeenCalled();
  });

  it('sends multipart bodies untouched', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(202, { scan_id: 's2', status: 'queued' }));
    const form = new FormData();
    form.set('source_type', 'paper');
    await api.upload('/api/scans', form);
    const [, init] = fetchMock.mock.calls[0];
    expect(init.body).toBe(form);
    expect(init.headers['Content-Type']).toBeUndefined();
  });

  it('maps network failures to a plain message', () => {
    expect(errorMessage(new TypeError('Failed to fetch'))).toMatch(/couldn't reach/);
  });
});

describe('helpers', () => {
  it('knows the public paths', () => {
    expect(isPublicPath('/login')).toBe(true);
    expect(isPublicPath('/signup')).toBe(true);
    expect(isPublicPath('/p/org/n/1')).toBe(true);
    expect(isPublicPath('/reports')).toBe(false);
  });
  it('builds query strings', () => {
    expect(withQuery('/api/requests', { status: 'open', x: undefined })).toBe(
      '/api/requests?status=open',
    );
    expect(withQuery('/api/scans', {})).toBe('/api/scans');
  });
});
