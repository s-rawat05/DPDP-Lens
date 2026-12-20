"""legal/clauses.json: verbatim official text, structure, amendments, determinism."""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from app.ask.ingest import build
from app.ask.textnorm import join_lines, normalise_for_match, word_tokens
from app.core.config import REPO_ROOT
from app.schemas.legal import Clause

CLAUSES_JSON = REPO_ROOT / "legal" / "clauses.json"
PDFTOTEXT = {
    "legal/dpdp_act_2023.pdf": "legal/act.txt",
    "legal/dpdp_rules_2025.pdf": "legal/rules.txt",
    "legal/dpdp_removal_of_difficulties_order_2026.pdf": "legal/rod.txt",
}


@pytest.fixture(scope="module")
def built():
    return build()


@pytest.fixture(scope="module")
def on_disk() -> list[Clause]:
    return [Clause.model_validate(d) for d in json.loads(CLAUSES_JSON.read_text(encoding="utf-8"))]


@pytest.fixture(scope="module")
def by_id(on_disk) -> dict[str, Clause]:
    return {c.id: c for c in on_disk}


def test_clauses_json_is_current_and_deterministic(built, on_disk):
    assert [c.model_dump() for c in built.clauses] == [c.model_dump() for c in on_disk]
    raw = CLAUSES_JSON.read_text(encoding="utf-8")
    assert raw == json.dumps([c.model_dump() for c in built.clauses], ensure_ascii=False, indent=2) + "\n"


def test_every_clause_text_occurs_verbatim_in_its_pdf(built, on_disk):
    full = {f: normalise_for_match(t) for f, t in built.full_texts.items()}
    missing = [c.id for c in on_disk if normalise_for_match(c.text) not in full[c.source_file]]
    assert missing == []


def test_every_word_exists_in_independent_pdftotext_extraction(on_disk):
    """Second, independent extractor (pdftotext -layout): no clause may contain a word it lacks."""
    vocab = {f: set(word_tokens((REPO_ROOT / t).read_text(encoding="utf-8"))) for f, t in PDFTOTEXT.items()}
    unknown = {c.id: sorted(set(word_tokens(c.text)) - vocab[c.source_file]) for c in on_disk}
    assert {k: v for k, v in unknown.items() if v} == {}


def test_counts_and_structure(on_disk, by_id):
    counts = Counter(c.instrument for c in on_disk)
    assert set(counts) == {"DPDP Act 2023", "DPDP Rules 2025", "DPDP (Removal of Difficulties) Order 2026"}
    assert counts["DPDP (Removal of Difficulties) Order 2026"] == 1
    sections = [c for c in on_disk if re.fullmatch(r"act:section-\d+", c.id)]
    rules = [c for c in on_disk if re.fullmatch(r"rules:rule-\d+", c.id)]
    schedules = [c for c in on_disk if re.fullmatch(r"rules:schedule-\d", c.id)]
    assert [c.provision for c in sections] == [f"Section {i}" for i in range(1, 45)]
    assert [c.provision for c in rules] == [f"Rule {i}" for i in range(1, 24)]
    assert [c.provision for c in schedules] == [
        "First Schedule", "Second Schedule", "Third Schedule", "Fourth Schedule",
        "Fifth Schedule", "Sixth Schedule", "Seventh Schedule"]
    defs = [c for c in on_disk if re.fullmatch(r"act:section-2\([a-z]+\)", c.id)]
    assert len(defs) == 28 and defs[-1].provision == "Section 2(zb)"
    for cid in ["act:section-6(4)", "act:section-6(10)", "act:section-8(11)", "act:section-9(5)",
                "act:section-44(3)", "act:schedule", "act:schedule-item-7", "rules:rule-14(3)",
                "rules:rule-1(4)", "rules:rule-19(1)", "rod:order"]:
        assert cid in by_id, cid
    part_a = [c for c in on_disk if c.id.startswith("rules:schedule-4-part-a-item-")]
    part_b = [c for c in on_disk if c.id.startswith("rules:schedule-4-part-b-item-")]
    assert [c.provision for c in part_a] == [f"Fourth Schedule Part A item {i}" for i in range(1, 6)]
    assert [c.provision for c in part_b] == [f"Fourth Schedule Part B item {i}" for i in range(1, 7)]
    assert len(by_id) == len(on_disk)


def test_parents_exist_and_children_follow_parent_text(on_disk, by_id):
    for c in on_disk:
        assert c.text.strip() and c.page >= 1
        if c.parent:
            parent = by_id[c.parent]
            assert c.provision.startswith(parent.provision)
            if not c.id.startswith(("rules:schedule-4-", "act:schedule-item")):
                assert normalise_for_match(c.text) in normalise_for_match(parent.text)


def test_known_text_headings_and_pages(by_id):
    s64 = by_id["act:section-6(4)"]
    assert s64.text.startswith("(4) Where consent given by the Data Principal is the basis of processing")
    assert s64.heading == "Consent." and s64.parent == "act:section-6" and s64.page == 5
    assert by_id["act:section-2(f)"].text.startswith("(f) “child” means an individual who has not completed")
    assert by_id["act:section-9"].heading == "Processing of personal data of children."
    assert all(by_id[f"act:section-{i}"].heading for i in range(1, 45))
    r3 = by_id["rules:rule-3"]
    assert r3.heading == "Notice given by Data Fiduciary to Data Principal." and r3.page == 24
    assert "not exceeding ninety days" in by_id["rules:rule-14(3)"].text
    assert by_id["rules:schedule-4"].page == 36
    assert by_id["rules:schedule-4-part-b-item-6"].text.endswith("such confirmation or observance.")
    assert by_id["act:schedule-item-2"].text.endswith("May extend to two hundred crore rupees.")


def test_rules_clauses_are_english_only(on_disk):
    devanagari = re.compile(r"[\u0900-\u097F]")
    assert [c.id for c in on_disk if c.instrument == "DPDP Rules 2025" and devanagari.search(c.text)] == []


def test_removal_of_difficulties_order_is_noted_not_rewritten(on_disk, by_id, built):
    rod_text = normalise_for_match(built.full_texts["legal/dpdp_removal_of_difficulties_order_2026.pdf"])
    amended = {c.id for c in on_disk if c.amended_by}
    assert amended == {"act:section-9", "act:section-9(1)", "act:section-10", "act:section-10(2)"}
    for cid in amended:
        c = by_id[cid]
        assert c.amended_by == ["S.O. 5458(E)"]
        quoted = re.search(r'provides: "(.+?)"(?: |$)', c.amendment_note)
        assert quoted and normalise_for_match(quoted.group(1)) in rod_text
    # the Act text itself is unchanged (as enacted)
    assert "child or a person with disability who has a lawful guardian" in by_id["act:section-9(1)"].text
    assert "(ii) periodic audit;" in by_id["act:section-10(2)"].text
    rod = by_id["rod:order"]
    assert rod.provision == "S.O. 5458(E)" and rod.page == 2
    assert rod.heading == "Digital Personal Data Protection (Removal of Difficulties) Order, 2026"
    assert rod.text.endswith("the words “data audit” shall be substituted;")


def test_join_lines_keeps_compound_hyphens():
    assert join_lines(["clause (p) of sub-", "section (1)"]) == "clause (p) of sub-section (1)"
    assert join_lines(["non\ufffe", "adherence"]) == "non-adherence"
    assert join_lines(["requires,—", "(a) “Act”"]) == "requires,— (a) “Act”"
