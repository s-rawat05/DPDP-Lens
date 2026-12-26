# Implementation decisions

This file records where the build differs from the product spec (`docs/SPEC.md`), or fills a gap in it, and why.

## AI providers

- **Default classifier is offline.** With `LLM_PROVIDER=none` (the default), DPDP Lens uses its
  deterministic keyword and regex classifier (English and Hindi). The demo never depends on Wi-Fi or an API key.
- **Claude is the optional LLM** (`LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-opus-5-5`). The spec asks
  for "temperature 0", but current Claude models reject sampling parameters. Determinism comes from
  three other places instead:
  1. structured outputs validated against a Pydantic schema;
  2. low effort (`LLM_EFFORT=low`);
  3. results cached by form structure hash, so the same form always gets the same labels.
- **Server-side refusal fallbacks** are enabled on Claude requests
  (`server-side-fallback-2026-07-01`, `fallbacks: "default"`). If a request is still refused, or fails
  in any other way, the scan falls back to the keyword classifier and shows a warning.
- **OpenAI-compatible endpoints and Ollama** are supported for local or offline use. They use temperature 0.
- **Embeddings:** Anthropic offers no embeddings API, so the default is a deterministic local
  hashing embedder (`EMBED_PROVIDER=hash`, 384 dimensions). It needs no download. Clause search mixes
  it with lexical overlap. Sentence-transformers, Ollama and OpenAI-compatible embedders can be set in `.env`.

## Database

- The Docker Compose stack runs **YugabyteDB 2026.1.3.3** (YSQL) with pgvector and a `ybhnsw` vector index.
- The **hosted demo** (one container, deployable on Render via `render.yaml` or on Hugging Face Spaces) runs
  **PostgreSQL 17 + pgvector** (Debian packages) with an `hnsw` index. Render's free plan (512 MB) is the default target:
  the container peaks around 270 MB under a full scan, fix and PDF export. The same SQL migrations detect which database they run on.

## Jobs, email and scheduling

- `JOBS_MODE=rq` (Compose): crawling, OCR and LLM calls run in the RQ worker.
- `JOBS_MODE=inline` (hosted demo and tests): the same jobs run in a thread pool inside the API process.
- `EMAIL_MODE=smtp` sends mail to Mailpit. `EMAIL_MODE=outbox` keeps emails in an in-app demo inbox.
  The hosted demo cannot run Mailpit, so it uses the outbox.
- Reminders, purges and re-scan monitors run from n8n in Compose. The hosted demo has no n8n, so the API's
  built-in scheduler (`INTERNAL_SCHEDULER=true`) runs them.

## OCR

- **Compose:** the worker image includes PaddleOCR (`WITH_PADDLE=true`).
- **Local dev and hosted demo:** Tesseract (eng + hin).
- Neither engine can reliably tell handwriting from print. DPDP Lens therefore uses transparent
  heuristics: text after a label's colon or on a fill-in line is treated as an answer. Answers are
  discarded and the user is warned to upload blank forms. The original upload is never written to disk.

## Legal text

- Legal sources come from the official PDFs (MeitY copies of the Gazette notifications):
  - DPDP Act 2023;
  - DPDP Rules 2025 (G.S.R. 846(E));
  - the DPDP (Removal of Difficulties) Order 2026 (S.O. 5458(E)).
- `legal/clauses.json` is generated from those PDFs by `python -m app.ask.ingest`. A test checks that
  every clause's text appears in its PDF. Nothing is typed from memory.
- Points where the official text seems to differ from the starter rule table are listed in
  `docs/RULE_REVIEW.md`. Nothing there has been changed silently.

## Evaluation

- The spec asks for 30 real public forms hand-labelled by two team members. Only the team can do that.
  The harness ships with 12 **synthetic** sample forms, and every report it produces says so.
  The protocol for the real set is in `eval/PROTOCOL.md`.
- Manual review time is shown as "not measured" until the team times real reviews.

## Hindi

- The Hindi notice template, the Hindi rule messages and the public page strings are draft translations.
  They carry a **Review translation** badge until a fluent reviewer checks them.
