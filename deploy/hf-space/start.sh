#!/bin/sh
# DPDP Lens hosted demo (Hugging Face Spaces or Render): PostgreSQL 17 + pgvector, Redis and the API in ONE
# container, running as uid 1000.
#
#   1. choose a writable data directory (/data when the Space has persistent storage, else $HOME/data)
#   2. use JWT_SECRET / ENCRYPTION_KEY / INTERNAL_API_TOKEN from Space secrets, or generate them once
#   3. on first boot copy the image's ready-made PostgreSQL cluster (or initdb), then start PostgreSQL
#      and Redis (localhost only)
#   4. migrate in the app's startup; index clauses (if missing) and seed the SAMPLE org in the background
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
TEMPLATE=/opt/dpdp/pgtemplate
from_template=false
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  if [ -s "$TEMPLATE/PG_VERSION" ]; then
    # The image ships a cluster with migrations applied and clauses indexed (build-template-db.sh).
    log "preparing PostgreSQL from the image's ready-made database"
    cp -a "$TEMPLATE" "$PGDATA"
    chmod 700 "$PGDATA"
    from_template=true
  else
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

if [ "$from_template" = true ]; then
  # Replace the template's build-time password with this container's own random one.
  printf "ALTER ROLE dpdp PASSWORD :'pw';\n" | \
    PGPASSWORD=dpdp-build-only psql -h 127.0.0.1 -U dpdp -d postgres -q -v ON_ERROR_STOP=1 -v pw="$GEN_DB_PASSWORD" >/dev/null
fi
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
# Migrations run in the app's startup (a no-op on the ready-made database). Clause indexing (only if
# missing) and seeding the SAMPLE organisation run in a background thread, so the port opens at once
# even on a 0.1-CPU free instance; the demo login waits for the seed.
cd /app/apps/api
export WARMUP_ON_STARTUP=true

# --- 5. serve ---------------------------------------------------------------------------------
log "starting the API and web app on port $PORT"
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "$PORT" \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
  --no-server-header \
  --timeout-graceful-shutdown 10
