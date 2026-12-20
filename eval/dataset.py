"""Load and validate labelled evaluation forms (the JSON format in eval/PROTOCOL.md).

Form content is untrusted: it is only parsed into the NormalisedForm schema, never executed.
Every problem is reported as a plain-English DatasetError naming the file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.schemas.check import OrgType, Purpose
from app.schemas.classify import DataType
from app.schemas.form import NormalisedForm

GROUP_PREFIX = "group:"


class DatasetError(ValueError):
    """A labelled form is missing or malformed. The message is safe to show to the user."""


@dataclass(frozen=True)
class GoldIssue:
    row: str  # field_id or "group:<name>"
    rule_id: str
    note: str = ""


@dataclass
class LabelledForm:
    id: str
    path: Path
    sample: bool
    purpose: Purpose
    org_type: OrgType
    form: NormalisedForm
    gold_types: dict[str, DataType]
    gold_failing: list[GoldIssue]
    gold_exemptions: list[GoldIssue] = field(default_factory=list)
    necessity_answers: dict[str, bool] = field(default_factory=dict)
    context_answers: dict[str, bool] = field(default_factory=dict)
    field_purposes: dict[str, str] = field(default_factory=dict)
    manual_review_minutes: float | None = None
    notes: list[str] = field(default_factory=list)

    def field_label(self, field_id: str) -> str:
        f = next((x for x in self.form.fields if x.field_id == field_id), None)
        return " ".join(f.label.split()) if f else ""


def _bool_map(value: Any, what: str, name: str) -> dict[str, bool]:
    if value is None:
        return {}
    if not isinstance(value, dict) or not all(isinstance(v, bool) for v in value.values()):
        raise DatasetError(f"{name}: '{what}' must map names to true/false.")
    return {str(k): v for k, v in value.items()}


def _issues(raw: Any, what: str, name: str, field_ids: set[str]) -> list[GoldIssue]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise DatasetError(f"{name}: 'gold.{what}' must be a list of {{row, rule_id}} items.")
    out: list[GoldIssue] = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("row"), str) or not isinstance(item.get("rule_id"), str):
            raise DatasetError(f"{name}: every 'gold.{what}' item needs a 'row' and a 'rule_id'.")
        row = item["row"]
        if not row.startswith(GROUP_PREFIX) and row not in field_ids:
            raise DatasetError(f"{name}: gold row '{row}' is neither a field id of this form nor 'group:<name>'.")
        out.append(GoldIssue(row=row, rule_id=item["rule_id"], note=str(item.get("note", ""))))
    if len({(i.row, i.rule_id) for i in out}) != len(out):
        raise DatasetError(f"{name}: 'gold.{what}' lists the same (row, rule_id) twice.")
    return out


def _minutes(value: Any, name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
        raise DatasetError(f"{name}: 'gold.manual_review_minutes' must be a non-negative number (or left out).")
    return float(value)


def parse_labelled_form(data: Any, path: Path) -> LabelledForm:
    name = path.name
    if not isinstance(data, dict):
        raise DatasetError(f"{name}: the file must contain one JSON object.")
    try:
        purpose = Purpose(data.get("purpose"))
        org_type = OrgType(data.get("org_type", "other"))
    except ValueError as exc:
        raise DatasetError(f"{name}: unknown purpose or org_type ({exc}).") from None
    try:
        form = NormalisedForm.model_validate(data.get("form")).with_hash()
    except ValidationError as exc:
        raise DatasetError(f"{name}: 'form' is not a valid NormalisedForm ({exc.error_count()} problems).") from None
    gold = data.get("gold")
    if not isinstance(gold, dict):
        raise DatasetError(f"{name}: missing the 'gold' object.")
    field_ids = [f.field_id for f in form.fields]
    if len(set(field_ids)) != len(field_ids):
        raise DatasetError(f"{name}: field ids must be unique.")
    raw_types = gold.get("field_types")
    if not isinstance(raw_types, dict) or set(raw_types) != set(field_ids):
        raise DatasetError(f"{name}: 'gold.field_types' must give exactly one data type for every field.")
    try:
        gold_types = {fid: DataType(raw_types[fid]) for fid in field_ids}
    except ValueError as exc:
        raise DatasetError(f"{name}: unknown data type in 'gold.field_types' ({exc}).") from None
    purposes = data.get("field_purposes") or {}
    if not isinstance(purposes, dict) or not all(isinstance(v, str) for v in purposes.values()):
        raise DatasetError(f"{name}: 'field_purposes' must map field ids to text.")
    notes = gold.get("notes") or []
    return LabelledForm(
        id=str(data.get("id") or path.stem), path=path, sample=data.get("sample") is True,
        purpose=purpose, org_type=org_type, form=form, gold_types=gold_types,
        gold_failing=_issues(gold.get("failing_rules"), "failing_rules", name, set(field_ids)),
        gold_exemptions=_issues(gold.get("check_exemption"), "check_exemption", name, set(field_ids)),
        necessity_answers=_bool_map(data.get("necessity_answers"), "necessity_answers", name),
        context_answers=_bool_map(data.get("context_answers"), "context_answers", name),
        field_purposes={str(k): v for k, v in purposes.items()},
        manual_review_minutes=_minutes(gold.get("manual_review_minutes"), name),
        notes=[str(n) for n in notes] if isinstance(notes, list) else [str(notes)],
    )


def load_labelled_form(path: Path) -> LabelledForm:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise DatasetError(f"{path.name}: could not be read ({type(exc).__name__}).") from None
    except json.JSONDecodeError as exc:
        raise DatasetError(f"{path.name}: not valid JSON (line {exc.lineno}).") from None
    return parse_labelled_form(data, path)


def load_dataset(forms_dir: Path) -> list[LabelledForm]:
    """Every *.json in `forms_dir` (sorted by name). Raises DatasetError if there are none."""
    if not forms_dir.is_dir():
        raise DatasetError(f"The forms folder '{forms_dir}' does not exist.")
    paths = sorted(p for p in forms_dir.glob("*.json") if p.is_file())
    if not paths:
        raise DatasetError(f"No labelled forms (*.json) found in '{forms_dir}'.")
    forms = [load_labelled_form(p) for p in paths]
    ids = [f.id for f in forms]
    if len(set(ids)) != len(ids):
        raise DatasetError("Two labelled forms have the same 'id'.")
    return forms
