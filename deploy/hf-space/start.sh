#!/bin/sh
# DPDP Lens hosted demo (Hugging Face Spaces or Render): PostgreSQL 16 + pgvector, Redis and the API in ONE
# container, running as uid 1000.
#
#   1. choose a writable data directory (/data when the Space has persistent storage, else $HOME/data)
#   2. use JWT_SECRET / ENCRYPTION_KEY / INTERNAL_API_TOKEN from Space secrets, or generate them once
#   3. initialise PostgreSQL on first boot, then start PostgreSQL and Redis (localhost only)
#   4. migrate, index the legal clauses, seed the SAMPLE organisation
#   5. exec uvicorn on 0.0.0.0:${PORT:-7860}
#
# Secrets and the database password are never printed.
set -eu

log() { printf '%s [start-space] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

PORT="${PORT:-7860}"
if [ -z "${DATA_DIR:-}" ]; then
  if [ -d /data ] && [ -w /data ]; then DATA_DIR=/data/dpdp-lens; else DATA_DIR="${HOME:-/tmp}/data"; fi
fi
umask 077
mkdir -p "$DATA_DIR"
PGDATA="$DATA_DIR/postgres"
SECRETS_FILE="$DATA_DIR/generated-secrets.env"
log "data directory: $DATA_DIR"

# --- 2. secrets ------------------------------------------------------------------------------
if [ ! -s "$SECRETS_FILE" ]; then
  log "generating secrets (first boot)"
  python - > "$SECRETS_FILE" <<'PY'
import base64, os, secrets
print(f"GEN_JWT_SECRET={secrets.token_urlsafe(48)}")
print(f"GEN_INTERNAL_API_TOKEN={secrets.token_urlsafe(32)}")
print(f"GEN_ENCRYPTION_KEY={base64.urlsafe_b64encode(os.urandom(32)).decode()}")
print(f"GEN_DB_PASSWORD={secrets.token_urlsafe(24)}")
PY
fi
# shellcheck disable=SC1090
. "$SECRETS_FILE"

use_secret() {
  # use_secret NAME GENERATED: keep a real value from the environment (Space secret), else generated.
  eval "current=\${$1:-}"
  case "$current" in
    ""|change-me*) eval "export $1=\"\$2\"" ;;
    *) export "$1" ;;
  esac
}
use_secret JWT_SECRET "$GEN_JWT_SECRET"
use_secret INTERNAL_API_TOKEN "$GEN_INTERNAL_API_TOKEN"
use_secret ENCRYPTION_KEY "$GEN_ENCRYPTION_KEY"

# --- 3. PostgreSQL + Redis ---------------------------------------------------------------------
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  log "initialising PostgreSQL"
  pwfile="$(mktemp)"
  printf '%s\n' "$GEN_DB_PASSWORD" > "$pwfile"
  initdb -D "$PGDATA" -U dpdp --pwfile="$pwfile" --auth=scram-sha-256 -E UTF8 --locale=C.UTF-8 >/dev/null
  rm -f "$pwfile"
  cat >> "$PGDATA/postgresql.conf" <<'CONF'
# DPDP Lens single-container demo
listen_addresses = '127.0.0.1'
port = 5432
unix_socket_directories = '/tmp'
CONF
fi
# Memory settings are rewritten on every boot so small hosts (Render free: 512 MB) can lower them.
conf="$PGDATA/conf.d"
mkdir -p "$conf"
grep -q "include_dir = 'conf.d'" "$PGDATA/postgresql.conf" || echo "include_dir = 'conf.d'" >> "$PGDATA/postgresql.conf"
cat > "$conf/memory.conf" <<CONF
max_connections = ${PG_MAX_CONNECTIONS:-50}
shared_buffers = ${PG_SHARED_BUFFERS:-128MB}
work_mem = ${PG_WORK_MEM:-4MB}
maintenance_work_mem = ${PG_MAINTENANCE_WORK_MEM:-64MB}
CONF

log "starting PostgreSQL"
# A fresh container never has PostgreSQL running yet: a leftover pid file is from an unclean stop.
rm -f "$PGDATA/postmaster.pid"
pg_ctl -D "$PGDATA" -l "$DATA_DIR/postgres.log" -w -t 60 start >/dev/null

export PGPASSWORD="$GEN_DB_PASSWORD"
if ! psql -h 127.0.0.1 -U dpdp -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'dpdp_lens'" | grep -q 1; then
  createdb -h 127.0.0.1 -U dpdp dpdp_lens
fi
psql -h 127.0.0.1 -U dpdp -d dpdp_lens -qc "CREATE EXTENSION IF NOT EXISTS vector" >/dev/null
unset PGPASSWORD

log "starting Redis"
redis-server --bind 127.0.0.1 --port 6379 --save "" --appendonly no --daemonize yes \
  --dir "$DATA_DIR" --logfile "$DATA_DIR/redis.log"

export DATABASE_URL="postgresql+psycopg://dpdp:${GEN_DB_PASSWORD}@127.0.0.1:5432/dpdp_lens"
export REDIS_URL="redis://127.0.0.1:6379/0"

# --- public URL ------------------------------------------------------------------------------
# Hugging Face sets SPACE_HOST (e.g. "user-dpdp-lens.hf.space"); Render sets RENDER_EXTERNAL_URL
# (e.g. "https://dpdp-lens.onrender.com"). Both serve the app over HTTPS.
if [ -n "${SPACE_HOST:-}" ]; then
  export PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-https://${SPACE_HOST}}"
  export COOKIE_SECURE="${COOKIE_SECURE:-true}"
elif [ -n "${RENDER_EXTERNAL_URL:-}" ]; then
  export PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-${RENDER_EXTERNAL_URL%/}}"
  export COOKIE_SECURE="${COOKIE_SECURE:-true}"
else
  export PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-http://localhost:${PORT}}"
fi
export WEB_ORIGIN="${WEB_ORIGIN:-$PUBLIC_BASE_URL}"
log "public URL: $PUBLIC_BASE_URL"

# --- 4. database setup -----------------------------------------------------------------------
cd /app/apps/api
log "applying migrations"
python -m app.cli migrate
log "indexing legal clauses"
python -m app.cli index-clauses || log "WARNING: clause indexing failed; Why? and Ask Lens may be empty."
if [ "${SEED_DEMO:-true}" = "true" ]; then
  log "seeding the sample organisation"
  python -m app.cli seed || log "WARNING: seeding the sample organisation failed."
fi

# --- 5. serve ---------------------------------------------------------------------------------
log "starting the API and web app on port $PORT"
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "$PORT" \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
  --no-server-header \
  --timeout-graceful-shutdown 10
