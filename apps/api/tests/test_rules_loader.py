"""Tests for app.rules.loader: rule data validation, taxonomy, version string, caching."""

from __future__ import annotations

import hashlib
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

from app.core.config import get_settings
from app.rules.expr import referenced_names
from app.rules.loader import RuleLoadError, RuleSet, clear_cache, load_ruleset, load_taxonomy
from app.rules.names import known_names
from app.schemas.check import Exemption, InfoNote, Purpose, Rule
from app.schemas.classify import DataType

RULES_DIR = get_settings().rules_dir


@pytest.fixture()
def rules_copy(tmp_path: Path) -> Iterator[Path]:
    dst = tmp_path / "rules"
    shutil.copytree(RULES_DIR, dst)
    clear_cache()
    yield dst
    clear_cache()


def _edit_yaml(path: Path, **changes: object) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.update(changes)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_loads_every_rule_file() -> None:
    rs = load_ruleset()
    assert isinstance(rs, RuleSet)
    files = sorted(p.stem for p in (RULES_DIR / "rules").glob("*.yaml"))
    assert [r.id for r in rs.rules] == files
    assert all(isinstance(r, Rule) for r in rs.rules)
    assert all(isinstance(e, Exemption) for e in rs.exemptions) and rs.exemptions
    assert all(isinstance(n, InfoNote) for n in rs.notes) and rs.notes
    assert rs.rule("R-NECESSITY").scope == "field"
    with pytest.raises(KeyError):
        rs.rule("R-DOES-NOT-EXIST")


def test_every_expression_uses_only_known_names() -> None:
    rs = load_ruleset()
    for r in rs.rules:
        for expr in (r.applies_if, r.check):
            assert referenced_names(expr) <= known_names(r.scope), (r.id, expr)


def test_version_is_hash_of_yaml_bytes() -> None:
    rs = load_ruleset()
    assert re.fullmatch(r"1\+[0-9a-f]{8}", rs.version)
    digest = hashlib.sha256()
    for p in sorted(RULES_DIR.rglob("*.yaml"), key=lambda p: p.relative_to(RULES_DIR).as_posix()):
        digest.update(p.read_bytes())
    assert rs.version == "1+" + digest.hexdigest()[:8]


def test_version_changes_when_a_rule_file_changes(rules_copy: Path) -> None:
    before = load_ruleset(rules_copy).version
    path = rules_copy / "rules" / "R-CONTACT.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")
    clear_cache()
    assert load_ruleset(rules_copy).version != before


def test_ruleset_is_cached() -> None:
    assert load_ruleset() is load_ruleset()
    assert load_ruleset() is load_ruleset(RULES_DIR)


def test_taxonomy_matches_datatype_enum() -> None:
    tax = load_taxonomy()
    assert set(tax.types) == set(DataType)
    assert tax.info("aadhaar_number").high_risk is True
    assert tax.info(DataType.non_personal).personal is False
    assert "email" in tax.info("email").input_type_hints
    assert load_ruleset().taxonomy is tax


def test_purposes_cover_every_purpose() -> None:
    purposes = load_ruleset().purposes
    assert set(purposes["purposes"]) == {p.value for p in Purpose}
    assert purposes["age_question"]["label_en"]


def test_bad_expression_is_rejected(rules_copy: Path) -> None:
    _edit_yaml(rules_copy / "rules" / "R-CONTACT.yaml", check="__import__('os').system('id')")
    with pytest.raises(RuleLoadError, match="R-CONTACT"):
        load_ruleset(rules_copy)


def test_unknown_name_is_rejected(rules_copy: Path) -> None:
    _edit_yaml(rules_copy / "rules" / "R-CONTACT.yaml", check="signals.contact_persn")
    with pytest.raises(RuleLoadError, match="unknown name"):
        load_ruleset(rules_copy)


def test_field_names_not_allowed_in_form_rules(rules_copy: Path) -> None:
    _edit_yaml(rules_copy / "rules" / "R-CONTACT.yaml", applies_if="field.is_personal_data")
    with pytest.raises(RuleLoadError, match="field.is_personal_data"):
        load_ruleset(rules_copy)


def test_schema_error_and_id_mismatch_are_rejected(rules_copy: Path) -> None:
    _edit_yaml(rules_copy / "rules" / "R-CONTACT.yaml", level="critical")
    with pytest.raises(RuleLoadError, match="schema error"):
        load_ruleset(rules_copy)
    clear_cache()
    _edit_yaml(rules_copy / "rules" / "R-CONTACT.yaml", level="must", id="R-OTHER")
    with pytest.raises(RuleLoadError, match="does not match"):
        load_ruleset(rules_copy)


def test_exemption_must_reference_known_rules(rules_copy: Path) -> None:
    path = rules_copy / "exemptions.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["exemptions"][0]["affects_rules"] = ["R-NOPE"]
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(RuleLoadError, match="R-NOPE"):
        load_ruleset(rules_copy)


def test_note_expression_is_validated(rules_copy: Path) -> None:
    path = rules_copy / "notes.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["notes"][0]["applies_if"] = "form.has_personal_data()"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(RuleLoadError, match="notes.yaml"):
        load_ruleset(rules_copy)


def test_purposes_are_validated(rules_copy: Path) -> None:
    path = rules_copy / "purposes.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    del data["purposes"]["patient_intake"]
    data["purposes"]["event_registration"]["matrix"]["photo"] = {"necessity": "conditional"}
    data["purposes"]["event_registration"]["matrix"]["not_a_type"] = {"necessity": "needed"}
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(RuleLoadError) as err:
        load_ruleset(rules_copy)
    msg = str(err.value)
    assert "patient_intake" in msg and "question_en" in msg and "not_a_type" in msg


def test_taxonomy_must_match_enum(rules_copy: Path) -> None:
    path = rules_copy / "taxonomy.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    del data["types"]["email"]
    data["types"]["shoe_size"] = {"label_en": "Shoe size", "personal": False}
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(RuleLoadError) as err:
        load_taxonomy(rules_copy)
    assert "shoe_size" in str(err.value) and "email" in str(err.value)


def test_missing_folder_or_file_is_a_clear_error(tmp_path: Path) -> None:
    clear_cache()
    with pytest.raises(RuleLoadError, match="not found"):
        load_ruleset(tmp_path / "nowhere")
    (tmp_path / "rules").mkdir()
    with pytest.raises(RuleLoadError, match="no rule files"):
        load_ruleset(tmp_path)
    clear_cache()
