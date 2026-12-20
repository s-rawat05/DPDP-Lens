# n8n workflows for DPDP Lens

The Docker Compose `n8n` service (n8n 3.6.8) runs four workflows. They are imported, given their
credentials and published (activated) **automatically every time the container starts**. You do not
need to click anything in the n8n editor.

| File | Workflow | Trigger | What it does |
|---|---|---|---|
| `workflows/request-created.json` | DPDP Lens - request created emails | `POST http://n8n:5678/webhook/request-created` (header `X-Internal-Token`) | Emails the organisation's contact about a new rights request and sends the requester an acknowledgement (only when the requester gave an email address). Answers `{"ok": true, "reference": ...}`. |
| `workflows/daily-reminders.json` | DPDP Lens - daily deadline reminders | every day 08:00 | `POST http://api:8080/api/reminders/run` (T-7, T-1 and overdue reminders) |
| `workflows/weekly-monitors.json` | DPDP Lens - weekly form re-scan | Mondays 09:00 | `POST http://api:8080/api/monitors/run` (re-scans monitored forms) |
| `workflows/daily-purge.json` | DPDP Lens - daily contact purge | every day 02:30 | `POST http://api:8080/api/maintenance/purge` (deletes requester contacts after `purge_after`) |

Times use `GENERIC_TIMEZONE` (default `Asia/Kolkata`). Each cron workflow also has a
**Run now (manual)** trigger for testing.

## How the automatic set-up works

`docker-entrypoint.sh` (mounted into the container as its entrypoint) runs on every start:

1. `scripts/prepare-import.cjs` builds two credentials from the environment:
   * **DPDP Lens SMTP** (`smtp`): `SMTP_HOST`, `SMTP_PORT` (Mailpit: `mailpit:1025`, no TLS, no login);
   * **DPDP Lens internal API token** (`httpHeaderAuth`): header `X-Internal-Token` = `INTERNAL_API_TOKEN`.
   It also sets the sender (`MAIL_FROM`) and the API base URL (`DPDP_API_URL`, default `http://api:8080`)
   in a temporary copy of the workflows.
2. `n8n import:credentials` and `n8n import:workflow --separate`. The workflows and credentials have
   fixed ids, so re-importing updates them in place.
3. `n8n publish:workflow --id=...` for each workflow, then `exec n8n start`.

On a brand-new n8n database the CLI cannot encrypt credentials until n8n has created its encryption
keys, which only `n8n start` does. The entrypoint then starts n8n once in the background, waits for
`/healthz/readiness`, stops it and imports again. This adds about 30 seconds to the very first start.
The Compose health check only passes after the import has finished.

The temporary files (which hold the token in plain text) are deleted before `n8n start`. Inside n8n,
credentials are stored encrypted.

## Security and privacy

* The `request-created` webhook only accepts requests that carry the right `X-Internal-Token`; others get 403.
* The webhook payload contains the requester's contact, so the workflow **does not save successful
  executions** (`saveDataSuccessExecution: none`). Failed executions are kept for debugging and pruned
  after 72 hours (`EXECUTIONS_DATA_MAX_AGE` in `docker-compose.yml`).
* The `details` field is truncated to 2,000 characters and emails are sent as plain text, never HTML.
* Every email to the organisation ends with "DPDP Lens is a compliance aid, not legal advice."

## Payload accepted by `request-created`

The workflow accepts the payload the API sends today (`app/notify/n8n.py`, `app/services/public.py`):

```json
{"request_id": "...", "reference": "REQ-AB12CD", "type": "erasure", "due_at": "2027-03-20T14:30:03+00:00",
 "org_contact_email": "contact@example.org", "requester_email": "person@example.com"}
```

and these optional fields, which make the emails more helpful when present:
`received_at`, `form_title`, `details`, `org: {name, contact_name, contact_email}`,
`requester: {contact}`, `notice_url`, `dashboard_url`.

## The n8n editor

Open <http://localhost:5678> (`N8N_PORT`). On first visit n8n asks you to create an owner account;
this is local to your laptop and only needed to look at the workflows. The workflows run without it.

## Checking it by hand

```sh
# workflows imported and active
docker compose exec n8n n8n list:workflow --active=true

# trigger the webhook from inside the Compose network (uses the API container's token)
docker compose exec api python -c "import os, httpx; print(httpx.post('http://n8n:5678/webhook/request-created', \
  json={'reference': 'REQ-TEST01', 'type': 'erasure', 'due_at': '2027-03-20', \
        'org_contact_email': 'org@example.org', 'requester_email': 'someone@example.com'}, \
  headers={'X-Internal-Token': os.environ['INTERNAL_API_TOKEN']}).text)"

# then open Mailpit: http://localhost:8025 (two emails)
```

To run a cron workflow now: open it in the editor and click **Run now (manual)**, or

```sh
docker compose exec -e N8N_RUNNERS_BROKER_PORT=5699 n8n n8n execute --id=dpdpReminders001
```

(`N8N_RUNNERS_BROKER_PORT` avoids a port clash with the running n8n.)

## Editing the workflows

Edit them in the n8n editor, then export over the files here so the changes survive a restart:

```sh
docker compose exec n8n n8n export:workflow --id=dpdpReqCreated01 --output=/tmp/wf.json
docker compose cp n8n:/tmp/wf.json n8n/workflows/request-created.json
```

Keep the `id`, the credential ids (`dpdpSmtpMailpit1`, `dpdpInternalTok1`) and `"active": true`.
Never export credentials into this folder.

DPDP Lens is a compliance aid, not legal advice.
