"""Read-only rule data used by the FIX step (taxonomy labels and rules/purposes.yaml).

The fix step works from a RuleSet (app.rules.loader). If none is passed and the rules module
is not importable, the two YAML files are read directly so the fix step never depends on
another module being finished. Hindi strings here are the team's drafts from the YAML files.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.config import get_settings


@dataclass(frozen=True)
class PurposeInfo:
    key: str
    label_en: str
    label_hi: str
    enables_en: str
    enables_hi: str


@dataclass(frozen=True)
class FixData:
    purposes: Mapping[str, Any]  # raw purposes.yaml
    type_labels: Mapping[str, tuple[str, str]]  # data_type -> (label_en, label_hi)
    hindi: Mapping[str, str] = field(default_factory=dict)  # known English string -> Hindi draft

    def type_label(self, data_type: str, lang: str = "en") -> str:
        en, hi = self.type_labels.get(str(data_type), (str(data_type).replace("_", " ").capitalize(), ""))
        return (hi or en) if lang == "hi" else en

    def age_question(self) -> dict[str, Any]:
        raw = self.purposes.get("age_question") or {}
        return {
            "label_en": raw.get("label_en", "Are you 18 or older?"),
            "label_hi": raw.get("label_hi", ""),
            "input_type": raw.get("input_type", "choice"),
            "options_en": list(raw.get("options_en", ["Yes", "No"])),
            "options_hi": list(raw.get("options_hi", [])),
        }

    def purpose_info(self, purpose: str | None) -> PurposeInfo | None:
        if not purpose:
            return None
        raw = (self.purposes.get("purposes") or {}).get(str(purpose))
        if not isinstance(raw, Mapping):
            return None
        return PurposeInfo(
            key=str(purpose),
            label_en=str(raw.get("label_en", "")),
            label_hi=str(raw.get("label_hi", "")),
            enables_en=str(raw.get("enables_en", "")),
            enables_hi=str(raw.get("enables_hi", "")),
        )

    def hindi_for(self, text_en: str) -> str | None:
        """Hindi draft for an English string that appears in the rule data, else None."""
        return self.hindi.get(" ".join(text_en.split()))


def _collect_pairs(node: Any, out: dict[str, str]) -> None:
    """Walk YAML data and record every `<x>_en` / `<x>_hi` string pair."""
    if isinstance(node, Mapping):
        for key, value in node.items():
            if isinstance(key, str) and key.endswith("_en") and isinstance(value, str):
                hi = node.get(key[:-3] + "_hi")
                if isinstance(hi, str) and hi.strip() and "{" not in value:
                    out.setdefault(" ".join(value.split()), hi.strip())
        for value in node.values():
            _collect_pairs(value, out)
    elif isinstance(node, list):
        for value in node:
            _collect_pairs(value, out)


def _build(purposes: Mapping[str, Any], type_labels: Mapping[str, tuple[str, str]]) -> FixData:
    pairs: dict[str, str] = {}
    _collect_pairs(purposes, pairs)
    for en, hi in type_labels.values():
        if en and hi:
            pairs.setdefault(" ".join(en.split()), hi)
    return FixData(purposes=purposes, type_labels=dict(type_labels), hindi=pairs)


@lru_cache(maxsize=4)
def _from_yaml(rules_dir: Path) -> FixData:
    purposes = yaml.safe_load((rules_dir / "purposes.yaml").read_text(encoding="utf-8")) or {}
    taxonomy = yaml.safe_load((rules_dir / "taxonomy.yaml").read_text(encoding="utf-8")) or {}
    labels = {
        str(k): (str(v.get("label_en", "")), str(v.get("label_hi", "")))
        for k, v in (taxonomy.get("types") or {}).items()
        if isinstance(v, Mapping)
    }
    return _build(purposes, labels)


def _from_ruleset(ruleset: Any) -> FixData:
    purposes = getattr(ruleset, "purposes", None) or {}
    types = getattr(getattr(ruleset, "taxonomy", None), "types", None) or {}
    labels = {
        str(k): (str(getattr(v, "label_en", "") or ""), str(getattr(v, "label_hi", "") or ""))
        for k, v in types.items()
    }
    if not purposes or not labels:  # incomplete ruleset object: fall back to the files
        return default_fix_data()
    return _build(purposes, labels)


def default_ruleset() -> Any | None:
    """The shared RuleSet if the rules module is available, else None."""
    try:
        from app.rules.loader import load_ruleset
    except ImportError:
        return None
    return load_ruleset()


def default_fix_data() -> FixData:
    return _from_yaml(Path(get_settings().rules_dir))


def fix_data_from(ruleset: Any | None) -> FixData:
    """FixData from a RuleSet-like object (duck-typed), or from rules/ when None."""
    if ruleset is None:
        return default_fix_data()
    if isinstance(ruleset, FixData):
        return ruleset
    return _from_ruleset(ruleset)
