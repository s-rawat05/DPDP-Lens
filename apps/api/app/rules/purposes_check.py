"""Structure checks for rules/purposes.yaml (see its header comments for the semantics)."""

from __future__ import annotations

from typing import Any

from app.schemas.check import Purpose
from app.schemas.classify import DataType

NECESSITY_VALUES = ("needed", "conditional", "excessive")
FIX_ACTIONS = ("remove", "make_optional", "replace")


def _check_fix_spec(where: str, spec: Any, purposes: dict[str, Any], errors: list[str]) -> None:
    if not isinstance(spec, dict):
        errors.append(f"{where}: must be a mapping")
        return
    action = spec.get("action")
    if action not in FIX_ACTIONS:
        errors.append(f"{where}: action must be one of {', '.join(FIX_ACTIONS)}")
    if not spec.get("reason_en"):
        errors.append(f"{where}: reason_en is required")
    if action == "replace":
        rep = spec.get("replacement")
        if isinstance(rep, str):
            if not isinstance(purposes.get(rep), dict) or not purposes[rep].get("label_en"):
                errors.append(f"{where}: replacement '{rep}' is not defined at the top level")
        elif not (isinstance(rep, dict) and rep.get("label_en")):
            errors.append(f"{where}: replace needs a replacement with label_en")


def _check_entry(where: str, entry: Any, data: dict[str, Any], errors: list[str], nested: bool = False) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{where}: must be a mapping")
        return
    nec = entry.get("necessity")
    if nec not in NECESSITY_VALUES:
        errors.append(f"{where}: necessity must be needed, conditional or excessive")
    elif nec == "conditional":
        if not entry.get("question_en"):
            errors.append(f"{where}: conditional entries need question_en")
        _check_fix_spec(f"{where}.if_no", entry.get("if_no"), data, errors)
    elif nec == "excessive":
        _check_fix_spec(where, entry, data, errors)
    group = entry.get("group")
    if group is not None and group not in (data.get("groups") or {}):
        errors.append(f"{where}: unknown group '{group}'")
    if "when_group_satisfied" in entry:
        if nested or group is None:
            errors.append(f"{where}: when_group_satisfied needs a group (and cannot be nested)")
        else:
            _check_entry(f"{where}.when_group_satisfied", entry["when_group_satisfied"], data, errors, nested=True)


def purposes_errors(data: Any) -> list[str]:
    """Every problem found in purposes.yaml (empty list = valid)."""
    if not isinstance(data, dict) or not isinstance(data.get("purposes"), dict):
        return ["missing 'purposes' mapping"]
    errors: list[str] = []
    for gname, members in (data.get("groups") or {}).items():
        if not isinstance(members, list) or any(m not in DataType.__members__ for m in members):
            errors.append(f"groups.{gname}: members must be data types")
    defaults = data.get("defaults") or {}
    if (defaults.get("personal") or {}).get("necessity") != "conditional":
        errors.append("defaults.personal must be conditional")
    _check_entry("defaults.personal", defaults.get("personal"), data, errors)
    _check_entry("defaults.high_risk", defaults.get("high_risk"), data, errors)
    for p in Purpose:
        if p.value not in data["purposes"]:
            errors.append(f"purposes.{p.value}: missing")
    for pname, pdata in data["purposes"].items():
        if pname not in Purpose.__members__:
            errors.append(f"purposes.{pname}: not a known purpose")
            continue
        if not isinstance(pdata, dict) or not pdata.get("label_en"):
            errors.append(f"purposes.{pname}: needs label_en")
            continue
        for dt, entry in (pdata.get("matrix") or {}).items():
            if dt not in DataType.__members__:
                errors.append(f"purposes.{pname}.matrix.{dt}: unknown data type")
                continue
            _check_entry(f"purposes.{pname}.matrix.{dt}", entry, data, errors)
    return errors
