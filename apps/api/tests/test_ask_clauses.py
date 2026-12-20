"""Deterministic clause lookup + every legal reference in rules/ resolves to official text."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.ask.clauses import (
    family_ids,
    get_clause,
    load_clauses,
    lookup_clause,
    lookup_ref,
    normalise_instrument,
    normalise_provision,
)
from app.core.config import REPO_ROOT

RULES_DIR = REPO_ROOT / "rules"


@pytest.mark.parametrize(("raw", "expected"), [
    ("Sec 6(1)", "Section 6(1)"),
    ("section 6 (1)", "Section 6(1)"),
    ("S. 6(1)", "Section 6(1)"),
    ("s.6(1)", "Section 6(1)"),
    ("Section 6", "Section 6"),
    ("Section 2 (za)", "Section 2(za)"),
    ("Rule 3(b)(i)", "Rule 3(b)(i)"),
    ("rule 14 (3)", "Rule 14(3)"),
    ("Fourth Schedule", "Fourth Schedule"),
    ("Schedule 4", "Fourth Schedule"),
    ("4th schedule", "Fourth Schedule"),
    ("Schedule IV", "Fourth Schedule"),
    ("Fourth Schedule, Part A, item 1", "Fourth Schedule Part A item 1"),
    ("The Schedule", "Schedule"),
    ("Schedule item 2", "Schedule item 2"),
    ("S.O. 5458(E)", "S.O. 5458(E)"),
])
def test_normalise_provision(raw, expected):
    assert normalise_provision(raw) == expected


def test_normalise_instrument_aliases():
    assert normalise_instrument("DPDP Act 2023") == "DPDP Act 2023"
    assert normalise_instrument("  dpdp rules ") == "DPDP Rules 2025"


def test_lookup_exact_and_parent_fallback():
    assert lookup_clause("DPDP Act 2023", "Section 6(4)").id == "act:section-6(4)"
    assert lookup_clause("DPDP Act 2023", "Sec 6(1)").id == "act:section-6(1)"
    assert lookup_clause("DPDP Act 2023", "Section 6(1)(a)").id == "act:section-6(1)"
    assert lookup_clause("DPDP Act 2023", "Section 7(a)").id == "act:section-7"
    assert lookup_clause("DPDP Rules 2025", "Rule 3(c)(i)").id == "rules:rule-3"
    assert lookup_clause("DPDP Rules 2025", "Fourth Schedule").id == "rules:schedule-4"
    assert lookup_clause("DPDP Rules 2025", "Fourth Schedule Part A item 3").id == "rules:schedule-4-part-a-item-3"
    assert lookup_clause("DPDP Rules 2025", "Fourth Schedule Part A item 99").id == "rules:schedule-4"
    assert lookup_clause("DPDP Act 2023", "Schedule item 9").id == "act:schedule"
    assert lookup_clause("DPDP (Removal of Difficulties) Order 2026", "S.O. 5458(E)").id == "rod:order"
    assert lookup_clause("DPDP Act 2023", "Section 99") is None
    assert lookup_clause("DPDP Rules 2025", "Section 6") is None  # wrong instrument


def test_lookup_ref_uses_note_for_more_specific_clause():
    assert lookup_ref("DPDP Rules 2025", "Fourth Schedule", "Part A, item 1").id == "rules:schedule-4-part-a-item-1"
    assert lookup_ref("DPDP Rules 2025", "Fourth Schedule", "Part B, item 6").id == "rules:schedule-4-part-b-item-6"
    assert lookup_ref("DPDP Rules 2025", "Rule 3", "clause (c)(i)").id == "rules:rule-3"
    assert lookup_ref("DPDP Act 2023", "Section 6", "(4)").id == "act:section-6(4)"
    assert lookup_ref("DPDP Act 2023", "Section 6(1)", None).id == "act:section-6(1)"


def test_get_clause_and_copies():
    c = get_clause("act:section-6(4)")
    assert c is not None and c.provision == "Section 6(4)"
    assert get_clause("act:section-999") is None
    first = load_clauses()
    first[0].text = "tampered"
    assert load_clauses()[0].text != "tampered"


def test_family_ids():
    assert family_ids("act:section-6(4)") == {"act:section-6(4)", "act:section-6"}
    fam = family_ids("act:section-6")
    assert "act:section-6(1)" in fam and "act:section-6(10)" in fam and "act:section-7" not in fam


def _all_refs() -> list[tuple[str, dict]]:
    files = sorted((RULES_DIR / "rules").glob("*.yaml")) + [RULES_DIR / "exemptions.yaml", RULES_DIR / "notes.yaml"]
    out: list[tuple[str, dict]] = []

    def walk(node, where: str) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("refs"), list):
                out.extend((f"{where}:{node.get('id', '?')}", r) for r in node["refs"])
            for v in node.values():
                walk(v, where)
        elif isinstance(node, list):
            for v in node:
                walk(v, where)

    for f in files:
        walk(yaml.safe_load(Path(f).read_text(encoding="utf-8")), f.name)
    return out


def test_rule_data_has_refs():
    assert len(_all_refs()) >= 30


@pytest.mark.parametrize(("where", "ref"), _all_refs(), ids=lambda v: v if isinstance(v, str) else v["provision"])
def test_every_rule_ref_resolves_to_official_text(where, ref):
    clause = lookup_clause(ref["instrument"], ref["provision"])
    assert clause is not None, f"{where} cites {ref['instrument']} {ref['provision']}, not in legal/clauses.json"
    assert clause.text.strip()
    # exact provision exists (no parent fallback needed) for every ref in the rule data
    assert clause.provision == normalise_provision(ref["provision"])
    specific = lookup_ref(ref["instrument"], ref["provision"], ref.get("note"))
    assert specific is not None and specific.text.strip()
