"""Evaluation harness CLI (docs/SPEC.md section 12).

    PYTHONPATH=apps/api apps/api/.venv/bin/python -m eval.run [--forms-dir DIR] [--out FILE] [--no-llm]

Prints the markdown report to stdout and writes it to eval/reports/latest.md (or --out).
The LLM baseline runs only when an LLM is configured in Settings (LLM_PROVIDER); otherwise the report
says "not run: no LLM configured". Never prints form content beyond short evidence snippets, and no
stack traces: problems are reported in plain English.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parent
DEFAULT_FORMS = EVAL_DIR / "forms"
DEFAULT_OUT = EVAL_DIR / "reports" / "latest.md"
NO_LLM = "no LLM configured"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eval.run", description="DPDP Lens evaluation harness")
    p.add_argument("--forms-dir", type=Path, default=DEFAULT_FORMS,
                   help="folder of labelled form JSON files (default: eval/forms, the SAMPLE set)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="where to write the markdown report")
    p.add_argument("--no-llm", action="store_true", help="skip the LLM baseline even if an LLM is configured")
    p.add_argument("--no-notice", action="store_true", help="skip notice generation (faster)")
    p.add_argument("--quiet", action="store_true", help="do not print the report to stdout")
    return p


def _llm(disabled: bool) -> tuple[Any, str]:
    """(LLM client or None, reason it is not run)."""
    if disabled:
        return None, "disabled with --no-llm"
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.llm_enabled:
        return None, NO_LLM
    from app.llm.client import get_llm_client

    client = get_llm_client(settings)
    if client is None:
        return None, f"{NO_LLM} (LLM_PROVIDER={settings.llm_provider} is set but no client could be created)"
    return client, ""


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    try:
        from app.rules.loader import load_ruleset
        from eval.dataset import DatasetError, load_dataset
        from eval.evaluate import evaluate
        from eval.report import render
    except ImportError as exc:
        print(f"The evaluation needs the DPDP Lens API package on PYTHONPATH (missing: {exc.name}). "
              "Run it from the repository root with PYTHONPATH=apps/api.", file=sys.stderr)
        return 2
    try:
        forms = load_dataset(args.forms_dir)
    except DatasetError as exc:
        print(f"Could not load the evaluation forms: {exc}", file=sys.stderr)
        return 2
    llm, llm_status = _llm(args.no_llm)
    result = evaluate(forms, llm=llm, llm_status=llm_status, with_notice=not args.no_notice)
    markdown = render(result, load_ruleset())
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(markdown, encoding="utf-8")
    except OSError as exc:
        print(f"Could not write the report to {args.out} ({type(exc).__name__}).", file=sys.stderr)
        return 1
    if not args.quiet:
        sys.stdout.write(markdown)
    print(f"Report written to {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
