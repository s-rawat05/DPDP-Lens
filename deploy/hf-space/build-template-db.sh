#!/bin/sh
# Build-time step of the single-container demo image: create a PostgreSQL cluster with every
# migration applied and the legal clauses indexed (hash embedder), so a container boots from a
# copy of it instead of running initdb, migrations and indexing on a slow free-tier CPU.
#
# The cluster holds no organisations, users or secrets. Its password is a build-time placeholder
# that start.sh replaces with a fresh random one on first boot (PostgreSQL only listens on
# 127.0.0.1 inside the container either way).
set -eu

TEMPLATE=/opt/dpdp/pgtemplate
BUILD_PASSWORD=dpdp-build-only
pwfile="$(mktemp)"
printf '%s\n' "$BUILD_PASSWORD" > "$pwfile"
initdb -D "$TEMPLATE" -U dpdp --pwfile="$pwfile" --auth=scram-sha-256 -E UTF8 --locale=C.UTF-8 >/dev/null
rm -f "$pwfile"
cat >> "$TEMPLATE/postgresql.conf" <<'CONF'
# DPDP Lens single-container demo
listen_addresses = '127.0.0.1'
port = 5432
unix_socket_directories = '/tmp'
include_dir = 'conf.d'
CONF
mkdir -p "$TEMPLATE/conf.d"

pg_ctl -D "$TEMPLATE" -l /tmp/pg-template.log -w -t 120 start >/dev/null
export PGPASSWORD="$BUILD_PASSWORD"
createdb -h 127.0.0.1 -U dpdp dpdp_lens
psql -h 127.0.0.1 -U dpdp -d dpdp_lens -qc "CREATE EXTENSION IF NOT EXISTS vector" >/dev/null
unset PGPASSWORD

export DATABASE_URL="postgresql+psycopg://dpdp:${BUILD_PASSWORD}@127.0.0.1:5432/dpdp_lens"
cd /app/apps/api
python -m app.cli migrate
python -m app.cli index-clauses

pg_ctl -D "$TEMPLATE" -w -t 120 stop >/dev/null
rm -f /tmp/pg-template.log
echo "template database ready in $TEMPLATE"
