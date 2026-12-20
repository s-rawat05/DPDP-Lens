-- DPDP Lens schema v1. Works on YugabyteDB (YSQL) and PostgreSQL.
-- Applied by app/db/migrate.py one statement at a time (autocommit).
-- {{NONCONCURRENTLY}} becomes NONCONCURRENTLY on YugabyteDB and nothing on PostgreSQL.
-- The clauses table (vector dimension depends on the embedder) is created by migrate.py.
-- We NEVER store form responses: only form structure, labels and review answers.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS organisations (
  id UUID PRIMARY KEY,
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  org_type TEXT NOT NULL DEFAULT 'other',
  contact_name TEXT NOT NULL DEFAULT '',
  contact_email TEXT NOT NULL DEFAULT '',
  contact_phone TEXT NOT NULL DEFAULT '',
  dpo_name TEXT NOT NULL DEFAULT '',
  default_retention_days INT NOT NULL DEFAULT 90,
  request_response_days INT NOT NULL DEFAULT 90,
  purge_after_days INT NOT NULL DEFAULT 30,
  is_sample BOOLEAN NOT NULL DEFAULT FALSE,
  salt TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'owner',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS users_org_idx ON users (org_id);

CREATE TABLE IF NOT EXISTS forms (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  source_type TEXT NOT NULL,
  source_url TEXT NULL,
  title TEXT NOT NULL DEFAULT '',
  structure_hash TEXT NOT NULL DEFAULT '',
  monitor_enabled BOOLEAN NOT NULL DEFAULT FALSE,
  last_scan_id UUID NULL,
  last_checked_at TIMESTAMPTZ NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS forms_org_idx ON forms (org_id);

CREATE TABLE IF NOT EXISTS scans (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  form_id UUID NULL REFERENCES forms(id) ON DELETE SET NULL,
  parent_scan_id UUID NULL REFERENCES scans(id) ON DELETE CASCADE,
  source_type TEXT NOT NULL,
  source_url TEXT NULL,
  title TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  purpose TEXT NULL,
  suggested_purpose TEXT NULL,
  org_type TEXT NOT NULL DEFAULT 'other',
  error TEXT NULL,
  form JSONB NULL,
  labels JSONB NOT NULL DEFAULT '[]'::jsonb,
  signals JSONB NOT NULL DEFAULT '{}'::jsonb,
  necessity_answers JSONB NOT NULL DEFAULT '{}'::jsonb,
  context_answers JSONB NOT NULL DEFAULT '{}'::jsonb,
  field_purposes JSONB NOT NULL DEFAULT '{}'::jsonb,
  classifier TEXT NOT NULL DEFAULT '',
  warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
  site JSONB NULL,
  sample BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS scans_org_idx ON scans (org_id, created_at);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS scans_parent_idx ON scans (parent_scan_id);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS scans_form_idx ON scans (form_id);

CREATE TABLE IF NOT EXISTS scan_events (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  scan_id UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  step TEXT NOT NULL,
  state TEXT NOT NULL,
  message TEXT NOT NULL,
  at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS scan_events_scan_idx ON scan_events (scan_id, at);

CREATE TABLE IF NOT EXISTS reports (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  scan_id UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  form_id UUID NULL REFERENCES forms(id) ON DELETE SET NULL,
  purpose TEXT NOT NULL,
  report JSONB NOT NULL,
  score INT NOT NULL,
  rules_version TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS reports_org_idx ON reports (org_id, created_at);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS reports_scan_idx ON reports (scan_id);

CREATE TABLE IF NOT EXISTS fixes (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  report_id UUID NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  scan_id UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  form_id UUID NULL REFERENCES forms(id) ON DELETE SET NULL,
  notice_id UUID NOT NULL,
  bundle JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS fixes_org_idx ON fixes (org_id);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS fixes_report_idx ON fixes (report_id);

CREATE TABLE IF NOT EXISTS notices (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  form_id UUID NULL REFERENCES forms(id) ON DELETE SET NULL,
  fix_id UUID NULL REFERENCES fixes(id) ON DELETE SET NULL,
  version INT NOT NULL,
  version_hash TEXT NOT NULL,
  form_title TEXT NOT NULL DEFAULT '',
  en_markdown TEXT NOT NULL DEFAULT '',
  en_html TEXT NOT NULL DEFAULT '',
  hi_markdown TEXT NOT NULL DEFAULT '',
  hi_html TEXT NOT NULL DEFAULT '',
  published_at TIMESTAMPTZ NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS notices_org_idx ON notices (org_id);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS notices_form_idx ON notices (form_id, version);

CREATE TABLE IF NOT EXISTS consent_records (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  notice_id UUID NOT NULL REFERENCES notices(id) ON DELETE CASCADE,
  principal_ref TEXT NOT NULL,
  action TEXT NOT NULL,
  notice_version_hash TEXT NOT NULL,
  reference TEXT NOT NULL,
  at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS consents_org_idx ON consent_records (org_id, at);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS consents_notice_idx ON consent_records (notice_id);

CREATE TABLE IF NOT EXISTS rights_requests (
  id UUID PRIMARY KEY,
  org_id UUID NOT NULL REFERENCES organisations(id) ON DELETE CASCADE,
  notice_id UUID NOT NULL REFERENCES notices(id) ON DELETE CASCADE,
  reference TEXT NOT NULL UNIQUE,
  type TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  received_at TIMESTAMPTZ NOT NULL,
  due_at TIMESTAMPTZ NOT NULL,
  closed_at TIMESTAMPTZ NULL,
  purge_after TIMESTAMPTZ NULL,
  purged_at TIMESTAMPTZ NULL,
  requester_contact_enc TEXT NULL,
  details TEXT NOT NULL DEFAULT '',
  reminded_t7 BOOLEAN NOT NULL DEFAULT FALSE,
  reminded_t1 BOOLEAN NOT NULL DEFAULT FALSE,
  reminded_overdue BOOLEAN NOT NULL DEFAULT FALSE,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS requests_org_idx ON rights_requests (org_id, received_at);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS requests_notice_idx ON rights_requests (notice_id);

CREATE TABLE IF NOT EXISTS outbox_emails (
  id UUID PRIMARY KEY,
  org_id UUID NULL REFERENCES organisations(id) ON DELETE CASCADE,
  request_id UUID NULL REFERENCES rights_requests(id) ON DELETE SET NULL,
  to_addr TEXT NOT NULL,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  via TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS outbox_org_idx ON outbox_emails (org_id, created_at);

CREATE TABLE IF NOT EXISTS llm_cache (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
  id UUID PRIMARY KEY,
  org_id UUID NULL,
  user_id UUID NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL DEFAULT '',
  target_id TEXT NOT NULL DEFAULT '',
  at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX {{NONCONCURRENTLY}} IF NOT EXISTS audit_org_idx ON audit_log (org_id, at);
