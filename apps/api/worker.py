"""RQ worker for DPDP Lens (JOBS_MODE=rq): python worker.py

Runs crawling, OCR and LLM labelling outside the API process. Listens on the "dpdp" queue.
"""

from __future__ import annotations

import logging

from redis import Redis
from rq import Queue, Worker

from app.core.config import get_settings
from app.jobs.queue import QUEUE_NAME


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    conn = Redis.from_url(get_settings().redis_url)
    Worker([Queue(QUEUE_NAME, connection=conn)], connection=conn).work()


if __name__ == "__main__":
    main()
