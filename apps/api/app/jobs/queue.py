"""Job queue: RQ queue "dpdp" when JOBS_MODE=rq (worker.py runs the worker), otherwise an
in-process thread pool (single-container demo and tests).

Paper uploads are never written to disk: in rq mode the bytes go to Redis with a short TTL and the
job deletes them as soon as it has read them; in inline mode they stay in this process's memory.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from app.core.config import get_settings

log = logging.getLogger(__name__)
QUEUE_NAME = "dpdp"
UPLOAD_TTL_S = 15 * 60
JOB_TIMEOUT_S = 15 * 60

_lock = threading.Lock()
_executor: ThreadPoolExecutor | None = None
_uploads: dict[str, tuple[bytes, str]] = {}
_futures: list[Future[Any]] = []


class QueueUnavailable(RuntimeError):
    """Redis (JOBS_MODE=rq) is unreachable."""

    user_message = "The background worker isn't available right now. Please try again in a minute."


def redis_conn() -> Any:
    import redis

    return redis.Redis.from_url(get_settings().redis_url)


def _pool() -> ThreadPoolExecutor:
    global _executor
    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="dpdp-job")
        return _executor


def _safe(fn: Callable[..., Any], *args: Any) -> None:
    try:
        fn(*args)
    except Exception as exc:  # noqa: BLE001 - jobs record their own errors; never crash the pool
        log.error("Background job %s failed (%s)", getattr(fn, "__name__", "job"), type(exc).__name__)


def enqueue(func_path: str, *args: Any) -> None:
    """Run app function `module:attr` or dotted path in the background."""
    if get_settings().jobs_mode == "rq":
        from redis.exceptions import RedisError
        from rq import Queue

        try:
            Queue(QUEUE_NAME, connection=redis_conn()).enqueue(func_path, *args, job_timeout=JOB_TIMEOUT_S)
        except RedisError as exc:
            log.error("Could not enqueue %s (%s)", func_path, type(exc).__name__)
            raise QueueUnavailable() from None
        return
    module_name, _, attr = func_path.rpartition(".")
    import importlib

    fn = getattr(importlib.import_module(module_name), attr)
    future = _pool().submit(_safe, fn, *args)
    with _lock:
        _futures[:] = [f for f in _futures if not f.done()] + [future]


def enqueue_scan(scan_id: str) -> None:
    enqueue("app.jobs.tasks.run_scan_job", scan_id)


def stash_upload(scan_id: str, data: bytes, filename: str) -> None:
    if get_settings().jobs_mode == "rq":
        from redis.exceptions import RedisError

        try:
            pipe = redis_conn().pipeline()
            pipe.setex(f"dpdp:upload:{scan_id}", UPLOAD_TTL_S, data)
            pipe.setex(f"dpdp:upload-name:{scan_id}", UPLOAD_TTL_S, filename.encode()[:200])
            pipe.execute()
        except RedisError as exc:
            log.error("Could not stash an upload (%s)", type(exc).__name__)
            raise QueueUnavailable() from None
        return
    with _lock:
        _uploads[scan_id] = (data, filename)


def take_upload(scan_id: str) -> tuple[bytes, str] | None:
    """Return and delete the stashed upload (None when it expired or was already taken)."""
    if get_settings().jobs_mode == "rq":
        r = redis_conn()
        pipe = r.pipeline()
        pipe.get(f"dpdp:upload:{scan_id}")
        pipe.get(f"dpdp:upload-name:{scan_id}")
        pipe.delete(f"dpdp:upload:{scan_id}", f"dpdp:upload-name:{scan_id}")
        data, name, _ = pipe.execute()
        if data is None:
            return None
        return bytes(data), (name or b"upload").decode(errors="ignore")
    with _lock:
        return _uploads.pop(scan_id, None)


def wait_for_inline_jobs(timeout: float = 60.0) -> None:
    """Tests/CLI: block until queued inline jobs finish."""
    with _lock:
        pending = list(_futures)
    for f in pending:
        f.result(timeout=timeout)
