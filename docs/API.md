# DPDP Lens HTTP API

JSON shapes are defined in `apps/web/src/api/types.ts` (canonical). This file lists every endpoint.
All `/api/*` endpoints except `system`, `auth/*`, `health` need the session cookie (`dpdp_session`,
HttpOnly, SameSite=Lax, JWT). Every query is scoped to the caller's `org_id`; another org's id returns
404 (never 403, so ids are not confirmed). Errors: non-2xx with `{"detail": "<plain-language message>"}`.

**CSRF rule:** every state-changing request (POST/PATCH/DELETE) must send `Content-Type: application/json`
(send `{}` when there is nothing to send) or `multipart/form-data`, otherwise it gets 415. When an `Origin`
header is present it must be the web origin or `PUBLIC_BASE_URL`. Requests with a valid `X-Internal-Token`
(n8n, schedulers) are exempt from the content-type rule. JSON bodies over 1 MB are rejected.

| Method | Path | Body | Returns | Notes |
|---|---|---|---|---|
| GET | `/api/health` | | `{status:"ok", db:bool, redis:bool\|null}` | no auth |
| GET | `/api/system` | | `SystemInfo` | no auth |
| POST | `/api/auth/signup` | `SignupBody` | `Me` + sets cookie | argon2; creates org (slug from name) + owner user |
| POST | `/api/auth/login` | `LoginBody` | `Me` + sets cookie | rate-limited |
| POST | `/api/auth/demo` | | `Me` + sets cookie | only when `DEMO_MODE=true`: logs into the seeded sample org |
| POST | `/api/auth/logout` | | `{ok:true}` | clears cookie |
| GET | `/api/me` | | `Me` | |
| PATCH | `/api/org` | partial `Org` (name, org_type, contact_*, dpo_name, *_days) | `Org` | owner only |
| GET | `/api/dashboard` | | `Dashboard` | |
| GET | `/api/scans` | `?limit=` | `ScanSummary[]` | newest first, top-level scans only |
| POST | `/api/scans` | `CreateScanBody` JSON, or multipart `source_type=paper`, `file`, `purpose?` | `CreateScanResult` (202) | enqueues the scan job |
| GET | `/api/scans/{id}` | | `ScanDetail` | |
| GET | `/api/scans/{id}/events` | | SSE | `event: step` data=`ScanEvent`; `event: status` data=`{status, report_id?}`; ends at awaiting_review/checked/crawled/error |
| PATCH | `/api/scans/{id}` | `PatchScanBody` | `ScanDetail` | recomputes necessity |
| PATCH | `/api/scans/{id}/fields/{field_id}` | `PatchFieldBody` | `ScanDetail` | sets `label_source=user` when data_type changes |
| POST | `/api/scans/{id}/check` | | `{report_id}` | runs the rule engine on the reviewed labels; status -> checked |
| POST | `/api/scans/{id}/rescan` | | `CreateScanResult` | new scan of the same source |
| GET | `/api/reports` | | `ReportSummary[]` | |
| GET | `/api/reports/{id}` | | `Report` | |
| POST | `/api/reports/{id}/fix` | `FixBody` | `Fix` | builds corrected form + EN/HI notice; creates a draft notice |
| GET | `/api/fixes/{id}` | | `Fix` | |
| GET | `/api/fixes/{id}/notice?lang=en\|hi&format=txt\|html\|pdf` | | file | PDF has both languages when `lang` omitted |
| GET | `/api/fixes/{id}/export.json` | | JSON file | corrected form + notices + coverage |
| POST | `/api/notices/{id}/publish` | | `PublishResult` | |
| GET | `/api/notices` | | `NoticeSummary[]` | |
| POST | `/api/forms/{form_id}/monitor` | `{enabled:bool}` | `{form_id, enabled}` | |
| POST | `/api/monitors/run` | | `MonitorRunResult` | cookie (org scope) or `X-Internal-Token` (all orgs; n8n) |
| GET | `/api/consents` | | `ConsentRecord[]` | |
| GET | `/api/requests` | `?status=` | `RightsRequest[]` | |
| PATCH | `/api/requests/{id}` | `PatchRequestBody` | `RightsRequest` | closing sets `closed_at` and `purge_after` |
| GET | `/api/outbox` | | `OutboxEmail[]` | demo inbox (emails the system sent) |
| POST | `/api/reminders/run` | | `{sent:int}` | T-7 / T-1 / overdue emails; cookie or `X-Internal-Token` (n8n daily cron) |
| POST | `/api/maintenance/purge` | | `{purged:int}` | purges requester contact after `purge_after`; `X-Internal-Token` |
| GET | `/api/rules` | | `RulesIndex` | |
| GET | `/api/rules/export.md` | | `text/markdown` | RULES.md |
| GET | `/api/why/{rule_id}` | | `WhyResponse` | no auth needed (public legal data) |
| GET | `/api/clauses/{clause_id}` | | `Clause` | needs sign-in |
| POST | `/api/ask` | `{question}` | `AskAnswer` | rate-limited |
| GET | `/p/{org_slug}/n/{notice_id}` | `Accept: application/json` | `PublicNotice` | otherwise serves the SPA `index.html` |
| POST | `/p/{org_slug}/n/{notice_id}/consent` | `{email}` | `PublicActionResult` | rate-limited |
| POST | `/p/{org_slug}/n/{notice_id}/withdraw` | `{email}` | `PublicActionResult` | rate-limited |
| POST | `/p/{org_slug}/n/{notice_id}/request` | `{type, contact, details}` | `PublicActionResult` (+`due_at`) | rate-limited; fires `request-created` to n8n |

Rate limits: `PUBLIC_RATE_LIMIT_PER_MIN` per client IP per endpoint (in-memory token bucket; Redis when available).
