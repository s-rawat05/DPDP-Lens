"""Compare two labellers' independent label files and write the disagreement log (eval/PROTOCOL.md).

    PYTHONPATH=apps/api apps/api/.venv/bin/python -m eval.agreement --a DIR_A --b DIR_B [--out FILE]

Both folders hold the same forms (same `id`, same form structure, same inputs) in the labelled-form
JSON format. Prints field-type agreement (Cohen's kappa) and issue agreement, and writes one CSV row
per disagreement with empty resolution columns for the team to fill in.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from eval import metrics as M
from eval.dataset import DatasetError, LabelledForm, load_dataset

CSV_COLUMNS = ("form_id", "item_kind", "item", "labeller_a", "labeller_b", "discussion", "resolution",
               "resolved_by", "resolved_on")
INPUT_KEYS = ("purpose", "org_type", "necessity_answers", "context_answers", "field_purposes")


def _inputs(lf: LabelledForm) -> dict[str, object]:
    return {"purpose": lf.purpose.value, "org_type": lf.org_type.value, "necessity_answers": lf.necessity_answers,
            "context_answers": lf.context_answers, "field_purposes": lf.field_purposes}


Canon = Callable[[str, str], str]  # (rule_id, row) -> canonical row


def compare(a: list[LabelledForm], b: list[LabelledForm],
            canon: Canon | None = None) -> tuple[list[dict[str, str]], dict[str, object]]:
    """(disagreement rows, summary). `canon` canonicalises form-rule rows (see eval/systems.py)."""

    def fix_row(rule_id: str, row: str) -> str:
        return canon(rule_id, row) if canon is not None else row

    by_b = {lf.id: lf for lf in b}
    rows: list[dict[str, str]] = []
    type_pairs: list[tuple[str, str]] = []
    issues_a: set[tuple[str, str, str]] = set()
    issues_b: set[tuple[str, str, str]] = set()
    missing = sorted({lf.id for lf in a} ^ set(by_b))

    def add(form_id: str, kind: str, item: str, va: object, vb: object) -> None:
        rows.append({"form_id": form_id, "item_kind": kind, "item": item, "labeller_a": str(va),
                     "labeller_b": str(vb), **{c: "" for c in CSV_COLUMNS[5:]}})

    for la in a:
        lb = by_b.get(la.id)
        if lb is None:
            continue
        if la.form.structure_hash != lb.form.structure_hash:
            add(la.id, "form_structure", "structure_hash", la.form.structure_hash[:12], lb.form.structure_hash[:12])
        ia, ib = _inputs(la), _inputs(lb)
        for key in INPUT_KEYS:
            if ia[key] != ib[key]:
                add(la.id, "input", key, ia[key], ib[key])
        for fid, ta in la.gold_types.items():
            tb = lb.gold_types.get(fid)
            type_pairs.append((ta.value, tb.value if tb else "(missing)"))
            if tb is None or ta != tb:
                add(la.id, "field_type", fid, ta.value, tb.value if tb else "(missing)")
        for kind, ga, gb in (("issue", la.gold_failing, lb.gold_failing),
                             ("check_exemption", la.gold_exemptions, lb.gold_exemptions)):
            pa = {(fix_row(i.rule_id, i.row), i.rule_id) for i in ga}
            pb = {(fix_row(i.rule_id, i.row), i.rule_id) for i in gb}
            if kind == "issue":
                issues_a |= {(la.id, *p) for p in pa}
                issues_b |= {(la.id, *p) for p in pb}
            for row, rule_id in sorted(pa ^ pb):
                add(la.id, kind, f"{row} {rule_id}", "fail" if (row, rule_id) in pa else "not listed",
                    "fail" if (row, rule_id) in pb else "not listed")
    correct, total = M.accuracy(type_pairs)
    summary: dict[str, object] = {
        "forms_compared": len([lf for lf in a if lf.id in by_b]), "forms_only_in_one_folder": missing,
        "field_type_agreement": M.fmt_frac(correct, total), "field_type_kappa": M.cohen_kappa(type_pairs),
        "issue_positive_agreement": M.positive_agreement(issues_a, issues_b), "disagreements": len(rows),
    }
    return rows, summary


def write_csv(rows: list[dict[str, str]], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(CSV_COLUMNS))
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.agreement", description="Inter-labeller agreement")
    p.add_argument("--a", type=Path, required=True, help="labeller A's folder")
    p.add_argument("--b", type=Path, required=True, help="labeller B's folder")
    p.add_argument("--out", type=Path, default=Path("eval/disagreements.csv"))
    p.add_argument("--force", action="store_true", help="overwrite an existing CSV (it may hold resolutions)")
    args = p.parse_args(argv)
    if args.out.exists() and not args.force:
        print(f"{args.out} already exists and may hold resolutions. Use --out or --force.", file=sys.stderr)
        return 1
    try:
        a, b = load_dataset(args.a), load_dataset(args.b)
    except DatasetError as exc:
        print(f"Could not load the label files: {exc}", file=sys.stderr)
        return 2
    from app.rules.loader import load_ruleset
    from eval.systems import canonical_row

    rs = load_ruleset()
    rows, summary = compare(a, b, lambda rule_id, row: canonical_row(rule_id, row, rs))
    write_csv(rows, args.out)
    kappa, positive = summary["field_type_kappa"], summary["issue_positive_agreement"]
    print(f"Forms compared: {summary['forms_compared']} (only in one folder: {summary['forms_only_in_one_folder']})")
    print(f"Field types: agreement {summary['field_type_agreement']}, Cohen's kappa "
          + ("n/a" if not isinstance(kappa, float) else f"{kappa:.3f}"))
    print("Failing (row, rule) pairs: positive agreement "
          + M.fmt_pct(positive if isinstance(positive, float) else None))
    print(f"Disagreements logged: {summary['disagreements']}")
    print(f"Disagreement log written to {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
