"""Job entry points (importable by RQ as "app.jobs.tasks.<name>")."""

from __future__ import annotations


def run_scan_job(scan_id: str) -> None:
    from app.services.scan_job import run_scan

    run_scan(scan_id)


def run_reminders_job() -> int:
    from app.services.reminders import run_reminders_all

    return run_reminders_all()


def run_monitors_job() -> int:
    from app.services.monitors import run_monitors_all

    return run_monitors_all().checked


def run_purge_job() -> int:
    from app.db.session import session_scope
    from app.ledger.requests import purge_due

    with session_scope() as s:
        return purge_due(s)
