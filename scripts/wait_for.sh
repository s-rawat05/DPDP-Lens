#!/bin/sh
# Wait until an HTTP URL answers 2xx/3xx, or a TCP host:port accepts connections.
#
#   scripts/wait_for.sh http://localhost:5173/healthz [timeout-seconds]
#   scripts/wait_for.sh tcp://localhost:5433 [timeout-seconds]
#
# Exits 0 when ready, 1 on timeout. Uses curl, wget or python3, whichever exists.
set -eu

target="${1:?usage: wait_for.sh URL|tcp://host:port [timeout-seconds]}"
timeout="${2:-300}"

check() {
  case "$target" in
    tcp://*)
      hostport="${target#tcp://}"
      python3 - "$hostport" <<'PY' 2>/dev/null
import socket, sys
host, port = sys.argv[1].rsplit(":", 1)
with socket.create_connection((host, int(port)), timeout=3):
    pass
PY
      ;;
    *)
      if command -v curl >/dev/null 2>&1; then
        curl -fsS -o /dev/null --max-time 5 "$target" 2>/dev/null
      elif command -v wget >/dev/null 2>&1; then
        wget -q -O /dev/null -T 5 "$target" 2>/dev/null
      else
        python3 -c "import sys, urllib.request; urllib.request.urlopen(sys.argv[1], timeout=5)" "$target" 2>/dev/null
      fi
      ;;
  esac
}

start=$(date +%s)
printf 'Waiting for %s ' "$target"
until check; do
  if [ $(( $(date +%s) - start )) -ge "$timeout" ]; then
    printf '\nTimed out after %ss waiting for %s\n' "$timeout" "$target"
    exit 1
  fi
  printf '.'
  sleep 3
done
printf ' ready (%ss)\n' "$(( $(date +%s) - start ))"
