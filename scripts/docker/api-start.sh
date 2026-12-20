#!/bin/sh
# Start the DPDP Lens API container (Docker Compose).
#
# 0. refuse placeholder secrets (JWT_SECRET, ENCRYPTION_KEY, INTERNAL_API_TOKEN),
# 1. apply database migrations (retried while the database finishes starting),
# 2. index the legal clauses (embeddings for Why? / Ask Lens),
# 3. seed the sample organisation when SEED_DEMO=true,
# 4. exec uvicorn on 0.0.0.0:${PORT:-8080}.
#
# Migrations must succeed. Indexing and seeding failures are logged and the API still starts,
# so one bad step does not take the whole demo down; `make seed` re-runs seeding later.
set -eu

log() { printf '%s [api-start] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

retry() {
  # retry <attempts> <delay-seconds> <command...>
  attempts=$1; delay=$2; shift 2
  n=1
  until "$@"; do
    if [ "$n" -ge "$attempts" ]; then
      return 1
    fi
    log "'$*' failed (attempt $n of $attempts); retrying in ${delay}s"
    n=$((n + 1))
    sleep "$delay"
  done
}

# Refuse to run with the placeholder secrets from .env.example.
for name in JWT_SECRET ENCRYPTION_KEY INTERNAL_API_TOKEN; do
  eval "value=\${$name:-}"
  case "$value" in
    ""|change-me*)
      log "$name is not set (or still 'change-me'). Run 'make env' (python3 scripts/init_env.py)"
      log "to generate real secrets in .env, then start again."
      exit 1
      ;;
  esac
done

log "Applying database migrations"
if ! retry 10 5 python -m app.cli migrate; then
  log "Database migrations failed. Check DATABASE_URL and the database logs."
  exit 1
fi

log "Indexing legal clauses"
python -m app.cli index-clauses || log "WARNING: clause indexing failed; Why? and Ask Lens may be empty."

if [ "${SEED_DEMO:-false}" = "true" ]; then
  log "Seeding the sample organisation (SEED_DEMO=true)"
  python -m app.cli seed || log "WARNING: seeding failed; run 'make seed' once the API is up."
fi

log "Starting the API on port ${PORT:-8080}"
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8080}" \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
  --no-server-header \
  --timeout-graceful-shutdown 10
