# syntax=docker/dockerfile:1
#
# DPDP Lens API and worker image: FastAPI + RQ worker, Playwright Chromium (crawler, PDF export),
# Tesseract OCR (eng + hin) and, optionally, PaddleOCR.
#
# Build context is the REPOSITORY ROOT: the API reads rules/, legal/ and fixtures/ at run time.
#   docker build -f apps/api/Dockerfile -t dpdp-lens-api .
#   docker build -f apps/api/Dockerfile --build-arg WITH_PADDLE=true -t dpdp-lens-worker .
# The api and worker images share every heavy layer; only the PaddleOCR layer differs.
#
# Behind a TLS-intercepting proxy, pass its CA bundle as an OPTIONAL BuildKit secret
# (a no-op when absent):  --secret id=extra_ca,src=/path/to/ca-bundle.crt

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    PYTHONPATH=/app/apps/api \
    APP_ENV=prod \
    PORT=8080

COPY scripts/docker/install-extra-ca.sh /usr/local/bin/install-extra-ca
COPY scripts/docker/pyproject_requirements.py /usr/local/lib/dpdp/pyproject_requirements.py

# System packages. apt sources are switched to HTTPS (works everywhere, and HTTPS-only proxies
# reject plain-HTTP requests). tini reaps Chromium child processes. Noto fonts cover Devanagari
# for any page Chromium renders without embedded fonts.
RUN --mount=type=secret,id=extra_ca,required=false \
    sh /usr/local/bin/install-extra-ca \
 && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      tini tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin fonts-noto-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python dependencies from pyproject.toml, in their own layer (rebuilt only when it changes).
# pip verifies TLS against the system trust store (which includes the optional extra CA).
COPY apps/api/pyproject.toml apps/api/pyproject.toml
RUN --mount=type=secret,id=extra_ca,required=false \
    sh /usr/local/bin/install-extra-ca \
 && export PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
 && python /usr/local/lib/dpdp/pyproject_requirements.py apps/api/pyproject.toml > /tmp/requirements.txt \
 && pip install --upgrade pip \
 && pip install -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

# Chromium for the crawler and PDF export, plus its system libraries.
RUN --mount=type=secret,id=extra_ca,required=false \
    sh /usr/local/bin/install-extra-ca \
 && NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/* \
 && chmod -R a+rX "$PLAYWRIGHT_BROWSERS_PATH"

# Optional PaddleOCR (worker image). Declared late so the layers above are shared with the API image.
ARG WITH_PADDLE=false
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ "$WITH_PADDLE" = "true" ]; then \
      sh /usr/local/bin/install-extra-ca \
      && export PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
      && apt-get update \
      && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
      && rm -rf /var/lib/apt/lists/* \
      && python /usr/local/lib/dpdp/pyproject_requirements.py apps/api/pyproject.toml --only-extras paddle > /tmp/requirements.txt \
      && pip install -r /tmp/requirements.txt \
      && rm /tmp/requirements.txt; \
    fi

# Download the PaddleOCR models at build time, so OCR works without internet at run time (e.g. a venue
# without Wi-Fi). Same constructor as app/parsers/paper.py::_paddle_model. Models come from Hugging
# Face (PaddleX's default source); TLS is verified against the system trust store.
# oneDNN is off: with paddlepaddle 3.3 its CPU kernels fail under the PIR executor
# ("ConvertPirAttribute2RuntimeAttribute not support"), which made every PaddleOCR call fall back
# to Tesseract. Ignored when PaddleOCR is not installed.
ENV PADDLE_PDX_CACHE_HOME=/opt/paddlex \
    PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ "$WITH_PADDLE" = "true" ]; then \
      sh /usr/local/bin/install-extra-ca \
      && export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
      && python -c "from paddleocr import PaddleOCR; PaddleOCR(use_angle_cls=True, lang='hi')" \
      && chmod -R a+rX "$PADDLE_PDX_CACHE_HOME" \
      && du -sh "$PADDLE_PDX_CACHE_HOME"; \
    fi

# Unprivileged runtime user and the start script.
COPY scripts/docker/api-start.sh /usr/local/bin/api-start
RUN chmod 0755 /usr/local/bin/api-start \
 && groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --create-home --home-dir /home/app --shell /usr/sbin/nologin app

# Application code and data. The code runs in place (PYTHONPATH), so app.core.config.REPO_ROOT
# resolves to /app and finds /app/rules, /app/legal and /app/fixtures. legal/ is writable so
# `python -m app.ask.ingest` can regenerate legal/clauses.json if it is missing.
COPY rules /app/rules
COPY fixtures /app/fixtures
COPY --chown=app:app legal /app/legal
COPY apps/api /app/apps/api

USER app
WORKDIR /app/apps/api
EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=120s --retries=5 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8080'), timeout=4)" || exit 1

ENTRYPOINT ["tini", "--"]
CMD ["api-start"]
