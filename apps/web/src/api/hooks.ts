/**
 * TanStack Query hooks for every endpoint in docs/API.md, typed with ./types.
 * Import from here; the hooks live in ./queries/* by area.
 *
 * Internal-token endpoints (/api/maintenance/purge) are called by n8n, never by the browser,
 * so they have no hook. File downloads (notice txt/html/pdf, export.json, RULES.md) use
 * `fileUrls` from ./client.
 */
export { queryKeys, type QueryOpts } from './queries/keys';
export * from './queries/auth';
export * from './queries/scans';
export * from './queries/reports';
export * from './queries/ledger';
