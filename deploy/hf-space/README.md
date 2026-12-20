---
title: DPDP Lens
emoji: 🔍
colorFrom: pink
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
short_description: DPDP Act 2023 compliance checker for forms (demo)
---

# DPDP Lens (hosted demo)

DPDP Lens checks a form (a Google Form link, a website, or a photo/PDF of a paper form) against a
fixed rule list written from the Digital Personal Data Protection Act 2023 and the DPDP Rules 2025.
Every flag cites the Section or Rule it comes from, and **Why?** shows the official text. One click
gives a corrected form and a plain-language privacy notice in English and Hindi.

**This Space is a demo with sample data.** Click **Try the sample organisation** to explore the
seeded "GEHU Fest Committee" (sample). Anything you add may be wiped when the Space restarts.

How this demo differs from the full stack:

* The hosted demo runs in **one container** with **PostgreSQL 16 + pgvector**. The full Docker
  Compose stack uses **YugabyteDB** (YSQL with pgvector), a separate RQ worker, n8n and Mailpit.
* Emails are not sent. They appear in the app's demo inbox (email "outbox").
* Reminders, re-scan monitors and contact purges run on the app's built-in scheduler instead of n8n.
* Field labelling uses the offline keyword classifier (no LLM, no API key). OCR uses Tesseract.

Secrets (`JWT_SECRET`, `ENCRYPTION_KEY`, `INTERNAL_API_TOKEN`) can be set as Space secrets. If they are
not set, the container generates them on first boot.

Source code, the rule data and the full setup are in the project repository (see its README).

*DPDP Lens is a compliance aid, not legal advice.*
