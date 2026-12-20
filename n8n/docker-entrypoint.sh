#!/bin/sh
# DPDP Lens n8n entrypoint (Docker Compose "n8n" service).
#
# On every start:
#   1. import the SMTP and internal-token credentials, built from the environment;
#   2. import the workflows in /opt/dpdp/workflows (fixed ids, so re-imports update in place);
#   3. publish (activate) them;
#   4. exec `n8n start`.
# Nothing needs to be clicked in the n8n UI.
set -eu

SRC="${DPDP_WORKFLOWS_DIR:-/opt/dpdp/workflows}"
PORT="${N8N_PORT:-5678}"
WORK="$(mktemp -d)"
# The Compose health check also requires this marker, so n8n only counts as healthy once the
# workflows are imported and the final `n8n start` is running.
READY_MARKER=/tmp/dpdp-n8n-imported
rm -f "$READY_MARKER"

log() { printf '[dpdp-n8n] %s\n' "$*"; }

# n8n only creates its encryption keys in `n8n start`, so on a brand-new database the CLI cannot
# encrypt imported credentials yet. Start n8n once in the background, wait until it is ready,
# then stop it.
initialise_n8n_once() {
  log "first start: letting n8n initialise its database and encryption keys"
  n8n start > "$WORK/first-start.log" 2>&1 &
  pid=$!
  i=0
  until wget -q -O /dev/null "http://127.0.0.1:${PORT}/healthz/readiness" 2>/dev/null; do
    if ! kill -0 "$pid" 2>/dev/null; then
      log "n8n stopped during first-start initialisation:"
      tail -n 20 "$WORK/first-start.log"
      return 1
    fi
    i=$((i + 1))
    if [ "$i" -gt 300 ]; then
      log "n8n did not become ready within 300 s"
      kill "$pid" 2>/dev/null || true
      return 1
    fi
    sleep 1
  done
  sleep 3
  kill -TERM "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
}

node /opt/dpdp/scripts/prepare-import.cjs "$SRC" "$WORK"

log "importing credentials"
if ! n8n import:credentials --input="$WORK/credentials.json"; then
  initialise_n8n_once
  n8n import:credentials --input="$WORK/credentials.json"
fi

log "importing workflows from $SRC"
n8n import:workflow --separate --input="$WORK/workflows"

while read -r id; do
  [ -n "$id" ] || continue
  log "publishing workflow $id"
  n8n publish:workflow --id="$id"
done < "$WORK/ids.txt"

rm -rf "$WORK"
touch "$READY_MARKER"
log "starting n8n"
exec n8n start
