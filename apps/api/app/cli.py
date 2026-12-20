"""DPDP Lens command line: python -m app.cli <command>

  migrate         apply database migrations (and create/resize the clauses table)
  seed            create the SAMPLE demo organisation (idempotent)
  index-clauses   embed legal/clauses.json into the clauses table (pgvector)
  reminders       send T-7 / T-1 / overdue reminders for open rights requests
  monitors        re-check monitored forms for changes
  purge           wipe requester contact details after purge_after
  create-user     create a user (and organisation); asks for the password if not given
"""

from __future__ import annotations

import argparse
import getpass
import logging
import sys

from sqlalchemy import select


def _migrate(_: argparse.Namespace) -> str:
    from app.db.migrate import apply_migrations

    applied = apply_migrations()
    return f"Applied: {', '.join(applied)}" if applied else "Database is up to date."


def _seed(_: argparse.Namespace) -> str:
    from app.services.seed import seed

    result = seed()
    if not result["created"]:
        return f"Sample organisation '{result['org_slug']}' already seeded."
    return f"Seeded sample organisation '{result['org_slug']}' (score {result['score']}). Notice: {result['notice_url']}"


def _index(_: argparse.Namespace) -> str:
    from app.services.clauses_index import index_clauses

    return f"Indexed {index_clauses()} clauses."


def _reminders(_: argparse.Namespace) -> str:
    from app.services.reminders import run_reminders_all

    return f"Sent {run_reminders_all()} reminder(s)."


def _monitors(_: argparse.Namespace) -> str:
    from app.services.monitors import run_monitors_all

    result = run_monitors_all()
    return f"Checked {result.checked} monitored form(s); {len(result.changed)} changed."


def _purge(_: argparse.Namespace) -> str:
    from app.jobs.tasks import run_purge_job

    return f"Purged contact details from {run_purge_job()} closed request(s)."


def _create_user(args: argparse.Namespace) -> str:
    from app.db.models import Organisation
    from app.db.session import session_scope
    from app.services.orgs import EmailTaken, create_org, create_user

    password = args.password or getpass.getpass("Password (min 8 characters): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")
    with session_scope() as db:
        if args.org_slug:
            org = db.execute(select(Organisation).where(Organisation.slug == args.org_slug)).scalar_one_or_none()
            if org is None:
                raise SystemExit(f"No organisation with slug '{args.org_slug}'.")
        else:
            if not args.org_name:
                raise SystemExit("Give --org-name (new organisation) or --org-slug (existing one).")
            org = create_org(db, name=args.org_name, org_type=args.org_type)
        try:
            create_user(db, org, args.email, password, role=args.role)
        except EmailTaken:
            raise SystemExit("An account with this email already exists.") from None
        return f"Created {args.role} user in organisation '{org.slug}'."


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="DPDP Lens administration commands")
    sub = p.add_subparsers(dest="command", required=True)
    for name, fn, help_text in (("migrate", _migrate, "apply database migrations"),
                                ("seed", _seed, "create the sample demo organisation"),
                                ("index-clauses", _index, "index legal clauses for search"),
                                ("reminders", _reminders, "send deadline reminders"),
                                ("monitors", _monitors, "re-check monitored forms"),
                                ("purge", _purge, "purge closed requests' contact details")):
        sub.add_parser(name, help=help_text).set_defaults(func=fn)
    cu = sub.add_parser("create-user", help="create a user")
    cu.add_argument("--email", required=True)
    cu.add_argument("--password", help="omit to be prompted (keeps it out of shell history)")
    cu.add_argument("--org-name")
    cu.add_argument("--org-slug")
    cu.add_argument("--org-type", default="other")
    cu.add_argument("--role", choices=["owner", "member"], default="owner")
    cu.set_defaults(func=_create_user)
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = build_parser().parse_args(argv)
    print(args.func(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
