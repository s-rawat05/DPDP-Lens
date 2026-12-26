# DPDP Lens

**An automatic DPDP compliance checker for the forms small Indian organisations use.**
Paste a Google Form link or a website URL, or upload a photo/PDF of a paper form. DPDP Lens lists
the personal data the form collects, checks it against a fixed rule list written from the
**Digital Personal Data Protection Act 2023** and the **DPDP Rules 2025**, and gives you a corrected
form plus a plain-language privacy notice in **English and Hindi**. Every flag cites the exact
Section or Rule, and **Why?** shows the official text.

> DPDP Lens is a compliance aid, not legal advice.

Built by **Team PRIME ERA**, Graphic Era Hill University, Bhimtal, for CodeBuild 2.0.

**Live demo: https://dpdp-lens.onrender.com** (sample data; click **Try the sample organisation**).
It runs on Render's free plan: after 15 idle minutes it sleeps, so the first visit can take about a minute,
and every restart starts again from a freshly seeded sample organisation.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/s-rawat05/DPDP-Lens)

---

## What it does

| Step | What happens |
|---|---|
| **Scan** | Reads only the form's *structure* (questions, field types, help text), never responses. Sources: Google Forms (public link), websites (same-origin crawl, every `<form>`), photos/PDFs of paper forms (OCR; filled-in answers are discarded). |
| **Classify** | Labels each field with a data type (name, phone, Aadhaar, health, …) and detects form-level signals (notice, withdrawal, contact, deletion date, children). Works offline with an English + Hindi keyword classifier. An LLM (Claude, an OpenAI-compatible endpoint, or Ollama) is optional and is only a labeller. You review every label before any check runs. |
| **Check** | A deterministic rule engine. Rules are YAML in `rules/`, and each rule cites its provision. Necessity comes from a purpose × data-type matrix. Exemptions downgrade a flag to "Check exemption" and are never silently passed. The readiness score is computed by a fixed formula. |
| **Fix** | One click gives a corrected form (remove, make optional, replace DOB with "18 or older?", add guardian consent, contact, deletion date) and an EN + HI notice that covers every Rule 3 item. Export as Google Form description text, an HTML snippet, PDF (Noto Sans Devanagari embedded) or JSON. |
| **Prove** | A hosted, mobile-first notice page with **Withdraw consent** and **Make a request**. A consent and rights-request ledger with deadlines (90 days by default), reminder emails (n8n → Mailpit), and re-scan monitoring. |

**Core principle:** the AI only reads and labels fields. Pass or fail is decided by fixed rules
stored as data, so every flag can be traced to an official clause in `legal/`.

## Quick start (Docker, one laptop)

You need Docker (with Compose), `make` and Python 3.

```bash
git clone https://github.com/s-rawat05/DPDP-Lens.git
```
```bash
cd DPDP-Lens
```
```bash
make up
```

`make up` does three things:
- creates `.env` from `.env.example` with fresh random secrets;
- builds and starts every service: web, API, worker, YugabyteDB, Redis, n8n and Mailpit;
- seeds a **sample** organisation and waits until everything is healthy.

| Service | URL |
|---|---|
| DPDP Lens | http://localhost:5173 |
| Mailpit (every email the demo sends) | http://localhost:8025 |
| n8n (reminder and re-scan workflows) | http://localhost:5678 |

Open http://localhost:5173 and click **Try the sample organisation**, or sign up.
`make down` stops the stack and `make clean` also deletes its data.

No `make`? Run `python3 scripts/init_env.py`, then `docker compose up --build -d`.

### Optional: use an LLM labeller

DPDP Lens works fully offline. To use Claude as the field labeller, set these in `.env`:

```
LLM_PROVIDER=anthropic
LLM_MODEL=claude-opus-5-5
ANTHROPIC_API_KEY=...        # keep it in .env only; never commit it
```

`openai_compat` and `ollama` providers are also supported (see `.env.example`). Every LLM output is
checked against a fixed schema. An evidence quote must appear word for word in the form, or the
signal is dropped. If the LLM fails, DPDP Lens falls back to the keyword classifier and says so.

## Demo script (5 minutes)

1. Paste a public Google Form link on the dashboard and click **Scan**. The five-step progress view
   streams live.
2. **Review** the AI labels, confirm the form's purpose, answer the yes/no questions, then click **Run check**.
3. **Report:** each flag cites its provision. Click **Why?** to see the exact clause text, its page in the
   official PDF, and related clauses.
4. Click **Fix form** to get the before/after diff and the English and Hindi notice, then
   **Publish notice page** (you get a QR code).
5. Open the notice page on a phone. Use **Make a request → Erasure**. The request gets a reference
   number and a 90-day deadline, it appears under **Consent & Requests**, and the emails arrive in Mailpit.

## Hosted demo (Render or Hugging Face Spaces)

The hosted demo is one Docker container (the root `Dockerfile`). It holds PostgreSQL 17 + pgvector,
Redis, the API and the built web app. Jobs run inline, emails go to an in-app inbox, and reminders run
on a built-in scheduler. The sample organisation is seeded on every boot.

**Render (one click).**
1. Click **Deploy to Render** above.
2. Sign in with GitHub and approve the Blueprint (`render.yaml`: a free Docker web service in Singapore).
3. Wait for the first build, which takes about 10–15 minutes. The app is then at
   `https://dpdp-lens.onrender.com`, or a similar name if that one is taken.

A manual **New → Web Service** from this repository also works with Render's defaults: runtime Docker,
Dockerfile `./Dockerfile` and instance type Free. Optionally add `PG_SHARED_BUFFERS=32MB`.
The image ships a ready-made database. On a 0.1-CPU free instance it answers health checks about 30 s
after starting, and the sample organisation is ready a few seconds later.

On the free plan:
- the service has 512 MB of RAM; the demo peaks around 270 MB, PDF export included;
- it sleeps after 15 idle minutes, so the first visit after that takes about a minute;
- it has no disk, so every restart starts again from the freshly seeded sample organisation.

**Hugging Face Spaces, from GitHub.**
1. In the repository, open Settings → Secrets and variables → Actions.
2. Add a secret `HF_TOKEN`: a Hugging Face access token with **write** permission.
3. Optionally, add a variable `HF_SPACE` such as `your-hf-username/dpdp-lens`.

The **Deploy demo to Hugging Face** workflow then publishes the Space after every green CI run on `main`.
You can also start it by hand from the Actions tab.

**Hugging Face Spaces, from your machine.**

```bash
pip install huggingface_hub
```
```bash
HF_TOKEN=hf_... python scripts/deploy_hf_space.py            # -> <your-hf-user>/dpdp-lens
```

`--dry-run` lists the files without uploading anything. The upload is text-only, about 350 files.
Hugging Face then builds the image, which takes about 10 minutes. The app appears at
`https://<your-hf-user>-dpdp-lens.hf.space`.

To test the same image locally, run `make hf-build`, then `make hf-run`, then open http://localhost:7860.

## Repository layout

```
apps/api/      FastAPI backend (Python 3.11): parsers, classify, rules engine, fix, ledger, jobs
apps/web/      React 18 + Vite + TypeScript + Tailwind frontend
rules/         Rule data: rules/*.yaml, taxonomy, purposes (necessity matrix), exemptions, notes, notice templates
legal/         Official PDFs (Act, Rules, Removal of Difficulties Order) and clauses.json generated from them
fixtures/      Golden test fixture (sample fest registration form)
eval/          Evaluation harness and synthetic sample forms
n8n/           n8n workflows (request-created, daily reminders, daily purge, weekly re-scan)
deploy/        Single-container Hugging Face Spaces image
docs/          SPEC, ARCHITECTURE, API, DECISIONS, RULE_REVIEW
```

## Development

```bash
make setup      # Python venv for apps/api + npm ci for apps/web
make infra      # YugabyteDB, Redis and Mailpit only
make dev-api    # API on :8080 with reload
make dev-web    # Vite dev server on :5173
```

Tests and checks:

```bash
make test       # pytest (no live network) + TypeScript typecheck + vitest
make lint       # ruff + eslint
make eval       # evaluation report -> eval/reports/latest.md
```

- **DB tests:** set `TEST_DATABASE_URL` to a PostgreSQL or YugabyteDB URL (a comma-separated list runs
  both). They are skipped without it.
- **Live tests** (real Google Forms and websites) are marked `network`. Run them with
  `pytest -m network`.
- **Regenerate the clause store** from the PDFs with
  `cd apps/api && .venv/bin/python -m app.ask.ingest`. It is deterministic, and a test checks that every
  clause appears word for word in its PDF.

## Evaluation (sample set only)

`make eval` runs the harness in `eval/` and writes `eval/reports/latest.md`. The current set is
**12 synthetic sample forms**, not real ones. Here are the latest results for the offline pipeline (keyword
classifier + rule engine):

| Measure | Result |
|---|---|
| Issue precision / recall / F1, at the (row, rule) level | 96.7% / 98.3% / 97.5% (118 correct, 4 spurious, 2 missed) |
| Field-label accuracy | 102 / 106 (96.2%) |
| Rule 3 coverage of the generated notices | all 7 items on all 12 forms |
| Time per form (classify + check) | a few milliseconds; manual review: not measured |

**Read these numbers with care:**
- The forms and their "gold" labels were written by one AI agent from the spec, not by two human labellers.
- The detectors were improved after seeing this set's failures, so the numbers are optimistic.
- The real test is the 30 public forms, hand-labelled by two team members, described in `eval/PROTOCOL.md`.
  `eval/agreement.py` computes inter-labeller agreement and writes the disagreement log.

## Legal sources

| Instrument | File | Source |
|---|---|---|
| Digital Personal Data Protection Act, 2023 | `legal/dpdp_act_2023.pdf` | MeitY copy of the Gazette |
| Digital Personal Data Protection Rules, 2025 (G.S.R. 846(E)) | `legal/dpdp_rules_2025.pdf` | MeitY copy of the Gazette |
| DPDP (Removal of Difficulties) Order, 2026 (S.O. 5458(E)) | `legal/dpdp_removal_of_difficulties_order_2026.pdf` | eGazette |

Most duties apply from **13 May 2027**, when Rules 3, 5–16, 22 and 23 commence (Rule 1(4)). The date lives
in config (`DPDP_DUTIES_EFFECTIVE_DATE`). Each rule has `verified_by: null` and shows an
**Unverified rule** badge until the team or a law faculty member checks it. Points where the official text
seems to differ from the starter rule table are listed in `docs/RULE_REVIEW.md`. None of them has been
silently changed.

## Security and privacy

- **SSRF guard on every fetch:**
  - http/https only, on ports 80 and 443;
  - DNS is resolved and private, loopback, link-local and metadata ranges are blocked;
  - each redirect is re-checked (3 at most);
  - 5 MB cap and 15 s timeout;
  - the crawler uses a browser route guard and pins DNS.
- **Uploads:** checked by magic bytes, EXIF stripped, never written to disk, discarded after OCR.
- **Accounts and requests:**
  - passwords are hashed with Argon2, and sessions use an HttpOnly cookie;
  - CSRF checks and CORS are locked to the web origin;
  - public endpoints are rate-limited;
  - every query is scoped to the organisation, with a tenant-isolation test;
  - requester contact details are encrypted at rest and purged after closure.
- **LLM safety:** form text is wrapped as data, outputs are schema-checked, and evidence must be quoted
  word for word. Prompts and personal data are never logged.

## Known limitations

- **Rules are unverified.** Every rule needs review by the team or a law faculty member
  (`docs/RULE_REVIEW.md`). The Hindi notice template and the Hindi messages are draft translations,
  marked **Review translation**.
- **Readiness score:** with the specified weights, a form with no notice at all usually scores 0. The score is
  computed, never tuned or hard-coded.
- **Evaluation set:** the harness ships with 12 **synthetic** sample forms. The 30 real forms hand-labelled by
  two team members still have to be collected (see `eval/PROTOCOL.md`), and manual review time is "not measured".
- **Detection is heuristic:** the keyword classifier and the signal detectors are regex heuristics in English
  and Hindi. Inflected Hindi words and unusual phrasing can be missed, which is why every label goes
  through human review.
- **Handwriting:** neither OCR engine can reliably tell handwriting from print. Text in fill-in areas is
  treated as an answer and discarded, and the user is told to upload blank forms.
- **Google Forms:** forms that need sign-in cannot be read, and the app says so; upload a screenshot or PDF instead.
- **Not checked:** server or security audits, legal sign-off, languages other than English and Hindi (the other 21 Eighth Schedule languages),
  submitted responses, or editing your Google Form for you.

## Licence and credits

The legal PDFs are official Government of India publications. The Poppins and Noto Sans Devanagari fonts are
under the SIL Open Font License (`apps/api/app/fix/fonts/`). Sample organisations and forms in this
repository are fictional.
