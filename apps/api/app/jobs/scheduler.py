"""In-process scheduler for the single-container demo (INTERNAL_SCHEDULER=true, no n8n):
reminders and purge daily, monitors weekly. Work runs in worker threads, never on the event loop."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

log = logging.getLogger(__name__)
DAY_S = 24 * 3600
WEEK_S = 7 * DAY_S
TICK_S = 600
FIRST_RUN_DELAY_S = 60


def _job(name: str) -> Callable[[], int]:
    """Same entry points as the RQ worker (app.jobs.tasks), resolved lazily."""

    def run() -> int:
        from app.jobs import tasks

        return int(getattr(tasks, name)())

    run.__name__ = name
    return run


JOBS: list[tuple[str, int, Callable[[], int]]] = [
    ("reminders", DAY_S, _job("run_reminders_job")),
    ("purge", DAY_S, _job("run_purge_job")),
    ("monitors", WEEK_S, _job("run_monitors_job")),
]


async def scheduler_loop(tick_s: float = TICK_S, first_delay_s: float = FIRST_RUN_DELAY_S) -> None:
    last_run: dict[str, float] = {}
    await asyncio.sleep(first_delay_s)
    while True:
        now = time.monotonic()
        for name, every, fn in JOBS:
            if now - last_run.get(name, -float("inf")) >= every:
                last_run[name] = now
                try:
                    count = await asyncio.to_thread(fn)
                    log.info("Scheduler: %s done (%s)", name, count)
                except Exception as exc:  # noqa: BLE001 - keep the loop alive
                    log.warning("Scheduler: %s failed (%s)", name, type(exc).__name__)
        await asyncio.sleep(tick_s)


def start_scheduler() -> asyncio.Task[None]:
    return asyncio.create_task(scheduler_loop(), name="dpdp-scheduler")
