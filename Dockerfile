# syntax=docker/dockerfile:1
#
# DPDP Lens hosted demo: ONE container (Render, Hugging Face Spaces or any Docker host; port $PORT,
# default 7860; uid 1000). PostgreSQL 17 + pgvector, Redis, and the API serving the built web app
# (SERVE_WEB=true) with inline jobs, the in-app email outbox and the built-in scheduler (no n8n,
# no Mailpit). The full multi-service stack is docker-compose.yml (apps/api and apps/web images).
#
# Build from the repository root:
#   docker build -t dpdp-lens-demo .
#   docker run --rm -p 7860:7860 dpdp-lens-demo           # then open http://localhost:7860
# scripts/deploy_hf_space.py uploads the repo with this file as the Space's root Dockerfile; the
# upload is text only (no PDFs, no fonts), and this file must build from exactly that set:
#   python scripts/deploy_hf_space.py --stage /tmp/space && docker build /tmp/space
# Behind a TLS-intercepting proxy, pass its CA bundle as an OPTIONAL BuildKit secret:
#   --secret id=extra_ca,src=/path/to/ca-bundle.crt

# ---------------------------------------------------------------- web build
FROM node:22-alpine AS web
WORKDIR /src/apps/web
ENV npm_config_update_notifier=false npm_config_fund=false npm_config_audit=false
COPY apps/web/package.json apps/web/package-lock.json ./
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/extra_ca; fi \
 && npm ci
COPY apps/web/ ./
RUN npm run build

# ---------------------------------------------------------------- runtime
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    PYTHONPATH=/app/apps/api \
    PATH=/usr/lib/postgresql/17/bin:$PATH

COPY scripts/docker/install-extra-ca.sh /usr/local/bin/install-extra-ca
COPY scripts/docker/pyproject_requirements.py /usr/local/lib/dpdp/pyproject_requirements.py

# PostgreSQL 17 + pgvector 0.8 come straight from Debian 13 (trixie), the base image's release, so
# the build needs no third-party apt repository. No default cluster is created at build time.
RUN --mount=type=secret,id=extra_ca,required=false \
    sh /usr/local/bin/install-extra-ca \
 && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends postgresql-common \
 && sed -i 's/^#\?\s*create_main_cluster.*/create_main_cluster = false/' /etc/postgresql-common/createcluster.conf \
 && apt-get install -y --no-install-recommends \
      postgresql-17 postgresql-17-pgvector redis-server \
      tini tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin fonts-noto-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY apps/api/pyproject.toml apps/api/pyproject.toml
RUN --mount=type=secret,id=extra_ca,required=false \
    sh /usr/local/bin/install-extra-ca \
 && export PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
 && python /usr/local/lib/dpdp/pyproject_requirements.py apps/api/pyproject.toml > /tmp/requirements.txt \
 && pip install --upgrade pip \
 && pip install -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

RUN --mount=type=secret,id=extra_ca,required=false \
    sh /usr/local/bin/install-extra-ca \
 && NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/* \
 && chmod -R a+rX "$PLAYWRIGHT_BROWSERS_PATH"

# Hugging Face runs the container as uid 1000.
COPY deploy/hf-space/start.sh /usr/local/bin/start-space
COPY deploy/hf-space/build-template-db.sh /usr/local/bin/build-template-db
RUN chmod 0755 /usr/local/bin/start-space /usr/local/bin/build-template-db \
 && useradd --create-home --uid 1000 --shell /bin/bash user \
 && mkdir -p /opt/dpdp && chown user:user /opt/dpdp

COPY rules /app/rules
COPY fixtures /app/fixtures
# Only the generated clause file: the official PDFs are not needed at run time (Why? links to the
# official source_url), and the Space upload is kept free of binary files.
COPY legal/clauses.json /app/legal/clauses.json
COPY apps/api /app/apps/api
COPY --from=web /src/apps/web/dist /app/apps/web/dist
# PDF fonts for the notice export (app/fix/fonts). They are binary, so the Space upload leaves them
# out; these are the same files from the npm @fontsource packages (licences: the OFL-*.txt files).
COPY --from=web \
  /src/apps/web/node_modules/@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-devanagari-400-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-devanagari-600-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-latin-400-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/noto-sans-devanagari/files/noto-sans-devanagari-latin-600-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/poppins/files/poppins-devanagari-400-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/poppins/files/poppins-devanagari-600-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/poppins/files/poppins-latin-400-normal.woff2 \
  /src/apps/web/node_modules/@fontsource/poppins/files/poppins-latin-600-normal.woff2 \
  /app/apps/api/app/fix/fonts/

# Single-container demo settings. OMP_THREAD_LIMIT=1: OCR runs inside the API process here, and
# Tesseract's OpenMP threads slow it from ~0.6 s to 15+ s per image under load. Secrets (JWT_SECRET, ENCRYPTION_KEY, INTERNAL_API_TOKEN) can be
# set as Space secrets; otherwise start.sh generates them on first boot.
ENV APP_ENV=prod \
    PORT=7860 \
    SERVE_WEB=true \
    JOBS_MODE=inline \
    EMAIL_MODE=outbox \
    INTERNAL_SCHEDULER=true \
    DEMO_MODE=true \
    SEED_DEMO=true \
    LLM_PROVIDER=none \
    EMBED_PROVIDER=hash \
    OCR_ENGINE=tesseract \
    N8N_WEBHOOK_BASE= \
    OMP_THREAD_LIMIT=1 \
    HOME=/home/user

USER user
WORKDIR /app/apps/api
# Ready-made database (migrations + indexed clauses) so a container on a slow free-tier CPU boots
# in seconds instead of minutes; start.sh copies it on first boot and sets a fresh password.
RUN build-template-db
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"7860\")}/api/health', timeout=4)" || exit 1

# -g: forward signals to the whole process group (uvicorn and PostgreSQL shut down cleanly).
ENTRYPOINT ["tini", "-g", "--"]
CMD ["start-space"]
