"""Background warm-up for the single-container demo (WARMUP_ON_STARTUP=true).

On a small host (Render free: 0.1 CPU) indexing the legal clauses and seeding the SAMPLE organisation
takes tens of seconds. Running them before the server starts keeps the port closed that long, and the
platform's proxy then times requests out. Instead the server starts at once and this thread:

1. indexes legal/clauses.json when the clauses table has no rows for the configured embedder
   (the hosted image ships with them already indexed), and
2. runs the idempotent seed.

The demo login waits for the warm-up (``wait_until_ready``) rather than failing while it runs.
"""

from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger(__name__)

_ready = threading.Event()
_started = False
_lock = threading.Lock()


def _clauses_missing() -> bool:
    from app.db.session import new_session
    from app.services.clauses_index import clauses_indexed

    db = new_session()
    try:
        return not clauses_indexed(db, ttl_s=0)
    finally:
        db.close()


def _run(seed_demo: bool) -> None:
    started = time.monotonic()
    try:
        if _clauses_missing():
            from app.services.clauses_index import index_clauses

            log.info("Warm-up: indexed %s legal clauses", index_clauses())
        if seed_demo:
            from app.services.seed import seed

            result = seed()
            log.info("Warm-up: sample organisation %s", "created" if result["created"] else "already present")
    except Exception as exc:  # noqa: BLE001 - the app keeps serving; the demo login reports it
        log.error("Warm-up failed (%s)", type(exc).__name__)
    finally:
        _ready.set()
        log.info("Warm-up finished in %.1f s", time.monotonic() - started)


def start_warmup(*, seed_demo: bool) -> None:
    """Start the warm-up thread once per process."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_run, args=(seed_demo,), name="dpdp-warmup", daemon=True).start()


def wait_until_ready(timeout: float) -> bool:
    """True when no warm-up runs in this process or it has finished within ``timeout`` seconds."""
    if not _started:
        return True
    return _ready.wait(timeout)


def warming_up() -> bool:
    return _started and not _ready.is_set()
