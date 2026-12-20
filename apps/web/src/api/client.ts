/**
 * Fetch wrapper for the DPDP Lens API.
 * - Sends the session cookie (credentials: 'include') and JSON by default.
 * - Non-2xx responses throw ApiError carrying the server's plain-language `detail`.
 * - A 401 outside the public pages calls the unauthorised handler (redirect to /login).
 */
import type { ApiError as ApiErrorBody, ScanEvent, ScanStatus } from './types';
import { common } from '../strings';

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/** A friendly message for any thrown value (never a stack trace). */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.detail;
  if (err instanceof TypeError) return common.networkError;
  return common.genericError;
}

export function isUnauthorised(err: unknown): boolean {
  return err instanceof ApiError && err.status === 401;
}

// ---------- 401 handling ----------
const PUBLIC_PATHS = [/^\/login\/?$/, /^\/signup\/?$/, /^\/p\//];

export function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((re) => re.test(pathname));
}

type UnauthorisedHandler = () => void;
let onUnauthorised: UnauthorisedHandler = () => {
  window.location.assign('/login');
};

/** The router registers a handler that navigates without a full page reload. */
export function setUnauthorisedHandler(handler: UnauthorisedHandler): void {
  onUnauthorised = handler;
}

// ---------- requests ----------
export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  /** Multipart body; sent as-is so the browser sets the boundary. */
  form?: FormData;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  /** Do not redirect to /login on 401 (auth calls and the /api/me probe handle it themselves). */
  skipAuthRedirect?: boolean;
}

async function readDetail(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as Partial<ApiErrorBody> | null;
    if (data && typeof data.detail === 'string' && data.detail.trim()) return data.detail;
  } catch {
    /* not JSON */
  }
  if (res.status === 429) return 'Too many requests. Please wait a minute and try again.';
  if (res.status >= 500) return common.genericError;
  return common.genericError;
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json', ...opts.headers };
  let body: BodyInit | undefined;
  if (opts.form) {
    body = opts.form;
  } else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.body);
  }

  const res = await fetch(path, {
    method: opts.method ?? (body ? 'POST' : 'GET'),
    credentials: 'include',
    headers,
    body,
    signal: opts.signal,
  });

  if (!res.ok) {
    const detail = await readDetail(res);
    if (res.status === 401 && !opts.skipAuthRedirect && !isPublicPath(window.location.pathname)) {
      onUnauthorised();
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  const type = res.headers.get('content-type') ?? '';
  if (type.includes('application/json')) return (await res.json()) as T;
  return (await res.text()) as unknown as T;
}

export const api = {
  get: <T>(path: string, opts?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...opts, method: 'GET' }),
  post: <T>(path: string, body?: unknown, opts?: Omit<RequestOptions, 'method' | 'body'>) =>
    // Always send a JSON body: the API's CSRF guard requires JSON or multipart on every
    // state-changing request, including ones with nothing to send.
    request<T>(path, { ...opts, method: 'POST', body: body ?? {} }),
  patch: <T>(path: string, body: unknown, opts?: Omit<RequestOptions, 'method' | 'body'>) =>
    request<T>(path, { ...opts, method: 'PATCH', body }),
  /** Multipart upload (e.g. paper forms). */
  upload: <T>(path: string, form: FormData, opts?: Omit<RequestOptions, 'method' | 'form'>) =>
    request<T>(path, { ...opts, method: 'POST', form }),
};

/** Builds a query string, skipping undefined/null values. */
export function withQuery(
  path: string,
  params: Record<string, string | number | boolean | null | undefined>,
): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
  }
  const s = qs.toString();
  return s ? `${path}?${s}` : path;
}

// ---------- Server-Sent Events: /api/scans/{id}/events ----------
export interface ScanStatusEvent {
  status: ScanStatus;
  report_id?: string | null;
}

export interface ScanEventHandlers {
  onStep?: (event: ScanEvent) => void;
  onStatus?: (event: ScanStatusEvent) => void;
  /** Called when the connection drops for good (not on the normal end of the stream). */
  onError?: () => void;
}

const STREAM_END: ReadonlySet<ScanStatus> = new Set([
  'awaiting_review',
  'checked',
  'crawled',
  'error',
]);

function parseJson<T>(raw: string): T | null {
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

/**
 * Subscribes to a scan's progress. Returns an unsubscribe function.
 * The stream is closed automatically after a terminal status so EventSource does not reconnect.
 */
export function subscribeScanEvents(scanId: string, handlers: ScanEventHandlers): () => void {
  const source = new EventSource(`/api/scans/${encodeURIComponent(scanId)}/events`, {
    withCredentials: true,
  });
  let finished = false;

  source.addEventListener('step', (e) => {
    const data = parseJson<ScanEvent>((e as MessageEvent<string>).data);
    if (data) handlers.onStep?.(data);
  });
  source.addEventListener('status', (e) => {
    const data = parseJson<ScanStatusEvent>((e as MessageEvent<string>).data);
    if (!data) return;
    if (STREAM_END.has(data.status)) {
      finished = true;
      source.close();
    }
    handlers.onStatus?.(data);
  });
  source.onerror = () => {
    // EventSource retries by itself while CONNECTING; report only a closed, unfinished stream.
    if (!finished && source.readyState === EventSource.CLOSED) handlers.onError?.();
  };

  return () => {
    finished = true;
    source.close();
  };
}

// ---------- file URLs (opened or downloaded by the browser, cookie sent automatically) ----------
export const fileUrls = {
  notice: (fixId: string, opts: { lang?: 'en' | 'hi'; format: 'txt' | 'html' | 'pdf' }) =>
    withQuery(`/api/fixes/${encodeURIComponent(fixId)}/notice`, {
      lang: opts.lang,
      format: opts.format,
    }),
  fixExportJson: (fixId: string) => `/api/fixes/${encodeURIComponent(fixId)}/export.json`,
  rulesExportMd: () => '/api/rules/export.md',
};
