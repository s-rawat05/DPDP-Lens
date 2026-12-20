"""Load and validate the rule data in `rules/` (taxonomy, purposes, rules, exemptions, notes).

Everything is validated at load time so a typo in a YAML file fails loudly at start-up
instead of silently changing a compliance result.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from app.core.config import get_settings
from app.rules.expr import ExprError, parse, validate_names
from app.rules.names import known_names
from app.rules.purposes_check import purposes_errors
from app.schemas.check import Exemption, InfoNote, Rule
from app.schemas.classify import DataType

RULESET_SCHEMA_VERSION = "1"


class RuleLoadError(ValueError):
    """A rule data file is missing or invalid. The message names the file and the problem."""


@dataclass
class TypeInfo:
    label_en: str
    label_hi: str
    personal: bool
    high_risk: bool
    priority: int
    keywords_en: list[str] = field(default_factory=list)
    keywords_hi: list[str] = field(default_factory=list)
    input_type_hints: list[str] = field(default_factory=list)


@dataclass
class Taxonomy:
    types: dict[DataType, TypeInfo]

    def info(self, data_type: DataType | str) -> TypeInfo:
        return self.types[DataType(data_type)]


@dataclass
class RuleSet:
    rules: list[Rule]
    taxonomy: Taxonomy
    purposes: dict[str, Any]  # raw purposes.yaml
    exemptions: list[Exemption]
    notes: list[InfoNote]
    version: str  # "1+<first 8 hex of sha256 over the YAML files>"

    def rule(self, rule_id: str) -> Rule:
        for r in self.rules:
            if r.id == rule_id:
                return r
        raise KeyError(rule_id)


def _rules_dir(rules_dir: Path | None) -> Path:
    return Path(rules_dir or get_settings().rules_dir).resolve()


def _read_yaml(path: Path) -> Any:
    if not path.is_file():
        raise RuleLoadError(f"{path.name}: file not found in {path.parent}")
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise RuleLoadError(f"{path.name}: not valid YAML ({exc.__class__.__name__})") from exc


def _check_expr(where: str, expr: str, scope: str, errors: list[str]) -> None:
    try:
        parse(expr)
        unknown = validate_names(expr, known_names("field" if scope == "field" else "form"))
    except ExprError as exc:
        errors.append(f"{where}: {exc}")
        return
    if unknown:
        errors.append(f"{where}: unknown name(s) {', '.join(unknown)}")


# ---------------------------------------------------------------- taxonomy


def _parse_taxonomy(data: Any) -> Taxonomy:
    if not isinstance(data, dict) or not isinstance(data.get("types"), dict):
        raise RuleLoadError("taxonomy.yaml: missing 'types' mapping")
    types: dict[DataType, TypeInfo] = {}
    errors: list[str] = []
    for key, raw in data["types"].items():
        try:
            dt = DataType(key)
        except ValueError:
            errors.append(f"unknown data type '{key}'")
            continue
        try:
            types[dt] = TypeInfo(
                label_en=str(raw["label_en"]),
                label_hi=str(raw.get("label_hi", "")),
                personal=bool(raw["personal"]),
                high_risk=bool(raw.get("high_risk", False)),
                priority=int(raw.get("priority", 0)),
                keywords_en=[str(k) for k in raw.get("keywords_en") or []],
                keywords_hi=[str(k) for k in raw.get("keywords_hi") or []],
                input_type_hints=[str(k) for k in raw.get("input_type_hints") or []],
            )
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"type '{key}' is incomplete ({exc})")
    missing = [d.value for d in DataType if d not in types]
    if missing:
        errors.append(f"missing data types: {', '.join(missing)}")
    if errors:
        raise RuleLoadError("taxonomy.yaml: " + "; ".join(errors))
    return Taxonomy(types=types)


@lru_cache(maxsize=8)
def _load_taxonomy_cached(path: str) -> Taxonomy:
    return _parse_taxonomy(_read_yaml(Path(path) / "taxonomy.yaml"))


def load_taxonomy(rules_dir: Path | None = None) -> Taxonomy:
    """rules/taxonomy.yaml -> Taxonomy (cached)."""
    return _load_taxonomy_cached(str(_rules_dir(rules_dir)))


# ---------------------------------------------------------------- rules, exemptions, notes


def _load_rules(rules_dir: Path) -> list[Rule]:
    folder = rules_dir / "rules"
    files = sorted(folder.glob("*.yaml"))
    if not files:
        raise RuleLoadError(f"no rule files found in {folder}")
    rules: list[Rule] = []
    errors: list[str] = []
    for path in files:
        try:
            rule = Rule.model_validate(_read_yaml(path))
        except ValidationError as exc:
            errors.append(f"{path.name}: {exc.error_count()} schema error(s): {exc.errors()[0]['loc']}")
            continue
        if rule.id != path.stem:
            errors.append(f"{path.name}: id '{rule.id}' does not match the file name")
        if rule.anchor_data_types and rule.scope != "form":
            errors.append(f"{path.name}: anchor_data_types only make sense for form rules")
        _check_expr(f"{path.name} applies_if", rule.applies_if, rule.scope, errors)
        _check_expr(f"{path.name} check", rule.check, rule.scope, errors)
        rules.append(rule)
    ids = [r.id for r in rules]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        errors.append(f"duplicate rule ids: {', '.join(dupes)}")
    if errors:
        raise RuleLoadError("rules: " + "; ".join(errors))
    return rules


def _load_exemptions(rules_dir: Path, rules: list[Rule]) -> list[Exemption]:
    data = _read_yaml(rules_dir / "exemptions.yaml") or {}
    by_id = {r.id: r for r in rules}
    out: list[Exemption] = []
    errors: list[str] = []
    for raw in data.get("exemptions") or []:
        try:
            ex = Exemption.model_validate(raw)
        except ValidationError as exc:
            errors.append(f"{exc.error_count()} schema error(s) at {exc.errors()[0]['loc']}")
            continue
        unknown = [r for r in ex.affects_rules if r not in by_id]
        if unknown:
            errors.append(f"{ex.id}: affects unknown rules {', '.join(unknown)}")
        scopes = {by_id[r].scope for r in ex.affects_rules if r in by_id}
        _check_expr(f"{ex.id} applies_if", ex.applies_if, "field" if scopes == {"field"} else "form", errors)
        out.append(ex)
    if errors:
        raise RuleLoadError("exemptions.yaml: " + "; ".join(errors))
    return out


def _load_notes(rules_dir: Path) -> list[InfoNote]:
    data = _read_yaml(rules_dir / "notes.yaml") or {}
    out: list[InfoNote] = []
    errors: list[str] = []
    for raw in data.get("notes") or []:
        try:
            note = InfoNote.model_validate(raw)
        except ValidationError as exc:
            errors.append(f"{exc.error_count()} schema error(s) at {exc.errors()[0]['loc']}")
            continue
        _check_expr(f"{note.id} applies_if", note.applies_if, "form", errors)
        out.append(note)
    if errors:
        raise RuleLoadError("notes.yaml: " + "; ".join(errors))
    return out


def _load_purposes(rules_dir: Path) -> dict[str, Any]:
    data = _read_yaml(rules_dir / "purposes.yaml")
    errors = purposes_errors(data)
    if errors:
        raise RuleLoadError("purposes.yaml: " + "; ".join(errors[:20]))
    return dict(data)


def ruleset_version(rules_dir: Path) -> str:
    """'1+<8 hex>': sha256 over the bytes of every YAML file under rules/, in sorted path order."""
    digest = hashlib.sha256()
    for path in sorted(rules_dir.rglob("*.yaml"), key=lambda p: p.relative_to(rules_dir).as_posix()):
        digest.update(path.read_bytes())
    return f"{RULESET_SCHEMA_VERSION}+{digest.hexdigest()[:8]}"


@lru_cache(maxsize=8)
def _load_ruleset_cached(path: str) -> RuleSet:
    rules_dir = Path(path)
    if not rules_dir.is_dir():
        raise RuleLoadError(f"rules folder not found: {rules_dir}")
    rules = _load_rules(rules_dir)
    return RuleSet(
        rules=rules,
        taxonomy=_load_taxonomy_cached(path),
        purposes=_load_purposes(rules_dir),
        exemptions=_load_exemptions(rules_dir, rules),
        notes=_load_notes(rules_dir),
        version=ruleset_version(rules_dir),
    )


def load_ruleset(rules_dir: Path | None = None) -> RuleSet:
    """Load and validate everything in rules/ (cached per folder). Raises RuleLoadError."""
    return _load_ruleset_cached(str(_rules_dir(rules_dir)))


def clear_cache() -> None:
    """Forget cached rule data (tests, or after editing YAML in a running process)."""
    _load_ruleset_cached.cache_clear()
    _load_taxonomy_cached.cache_clear()
