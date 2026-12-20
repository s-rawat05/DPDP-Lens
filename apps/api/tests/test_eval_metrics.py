"""Metric functions of the evaluation harness (eval/metrics.py) on tiny handmade inputs."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from eval import metrics as M  # noqa: E402


def test_compare_sets_precision_recall_f1() -> None:
    gold = {("f1", "R-NECESSITY"), ("group:notice", "R-NOTICE-PRESENT")}
    pred = {("f1", "R-NECESSITY"), ("f2", "R-FIELD-PURPOSE")}
    c = M.compare_sets(gold, pred)
    assert (c.tp, c.fp, c.fn) == (1, 1, 1)
    assert c.precision == pytest.approx(0.5)
    assert c.recall == pytest.approx(0.5)
    assert c.f1 == pytest.approx(0.5)


def test_undefined_ratios_are_none_and_print_na() -> None:
    c = M.compare_sets(set(), set())
    assert c.precision is None and c.recall is None and c.f1 is None
    assert M.fmt_pct(c.precision) == "n/a"
    only_gold = M.compare_sets({("f1", "R")}, set())
    assert only_gold.precision is None and only_gold.recall == 0.0 and only_gold.f1 is None
    assert M.fmt_frac(0, 0) == "0/0 (n/a)"


def test_micro_counts_never_match_pairs_across_forms() -> None:
    form_a = ({("f1", "R1")}, set())  # missed in form A
    form_b = (set(), {("f1", "R1")})  # same pair, spurious in form B
    c = M.micro_counts([form_a, form_b])
    assert (c.tp, c.fp, c.fn) == (0, 1, 1)


def test_per_rule_counts() -> None:
    forms = [({("f1", "R1"), ("g", "R2")}, {("f1", "R1"), ("f2", "R1")}), ({("g", "R2")}, set())]
    by_rule = M.per_rule_counts(forms)
    assert by_rule["R1"] == M.PRCounts(tp=1, fp=1, fn=0)
    assert by_rule["R2"] == M.PRCounts(tp=0, fp=0, fn=2)
    assert list(by_rule) == ["R1", "R2"]


def test_label_accuracy_per_type_and_missing_prediction() -> None:
    gold = {"f1": "full_name", "f2": "email", "f3": "email", "f4": "phone"}
    pred = {"f1": "full_name", "f2": "email", "f3": "phone"}  # f4 unlabelled
    pairs = M.label_pairs(gold, pred)
    assert pairs[3] == ("phone", "(no label)")
    assert M.accuracy(pairs) == (2, 4)
    assert M.per_type_accuracy(pairs) == {"email": (1, 2), "full_name": (1, 1), "phone": (0, 1)}


def test_confusion_matrix_only_types_that_occur() -> None:
    pairs = [("email", "email"), ("email", "phone"), ("phone", "phone"), ("gender", "non_personal")]
    matrix = M.confusion(pairs)
    assert matrix["email"] == Counter({"email": 1, "phone": 1})
    assert M.confusion_types(matrix) == ["email", "gender", "non_personal", "phone"]
    md = M.confusion_markdown(matrix)
    header = md.splitlines()[0]
    assert "non\\_personal" in header and "aadhaar" not in md  # types that never occur are left out
    email_row = next(line for line in md.splitlines() if line.startswith("| **email**"))
    assert email_row.split("|")[2:-1] == [" 1 ", "  ", "  ", " 1 "]  # email, gender, non_personal, phone
    assert M.confusion_markdown({}) == "_No labelled fields._"


def test_personal_detection() -> None:
    pairs = [("email", "phone"), ("non_personal", "full_name"), ("gender", "non_personal"), ("non_personal", "non_personal")]
    c = M.personal_detection(pairs)
    assert (c.tp, c.fp, c.fn) == (1, 1, 1)


def test_cohen_kappa_known_values() -> None:
    assert M.cohen_kappa([("x", "x"), ("y", "y")]) == pytest.approx(1.0)
    # po = 0.75, pe = 0.5*0.25 + 0.5*0.75 = 0.5 -> kappa = 0.5
    assert M.cohen_kappa([("x", "x"), ("x", "y"), ("y", "y"), ("y", "y")]) == pytest.approx(0.5)
    assert M.cohen_kappa([("x", "x"), ("x", "x")]) is None  # chance agreement is 1: undefined
    assert M.cohen_kappa([]) is None


def test_positive_agreement() -> None:
    a = {("f1", "R1"), ("g", "R2")}
    b = {("f1", "R1")}
    assert M.positive_agreement(a, b) == pytest.approx(2 / 3)
    assert M.positive_agreement(set(), set()) is None


def test_md_escape_and_table_are_safe_for_untrusted_text() -> None:
    s = M.md_escape("a|b\n<script>`x`</script> [link](u)", limit=200)
    assert "|" not in s.replace("\\|", "") and "\n" not in s and "<" not in s and "`" not in s
    assert M.md_escape("x" * 50, limit=10) == "xxxxxxx..."
    table = M.md_table(["A", "B"], [[1, 2]])
    assert table.splitlines() == ["| A | B |", "|---|---|", "| 1 | 2 |"]
