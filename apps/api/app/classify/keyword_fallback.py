"""Deterministic EN + HI keyword classifier (works offline, also the fallback when the LLM fails).

Matching: keywords from rules/taxonomy.yaml on the field label (help text only if the label gives
nothing), whole words only. When several types match, a match inside a longer match is dropped
("school name" beats "name"), then the highest taxonomy priority wins ("father's name" beats
"name"). An email/phone input type beats generic words but not specific contexts like "parent's".
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.classify.detectors import detect_signals
from app.core.config import get_settings
from app.schemas.classify import ClassificationResult, DataType, FieldLabel, LabelSource, Signal
from app.schemas.form import FormField, InputType, NormalisedForm

log = logging.getLogger(__name__)

# Types at or above this priority are specific contexts (parent/guardian, emergency, IDs, health...)
# that beat an email/phone input type: "Parent's phone number" is parent_guardian_details.
_CONTEXT_PRIORITY = 80

# Common compound phrases, so "Email address" is email (not postal_address) and "Team name" is not a
# person's name. Proposed for rules/taxonomy.yaml; kept here so the classifier works either way.
_EXTRA_KEYWORDS: dict[DataType, tuple[str, ...]] = {
    DataType.email: ("email address", "e-mail address", "email id", "e-mail id", "mail address",
                     "ईमेल पता", "ई-मेल पता", "ईमेल आईडी"),
    DataType.phone: ("phone number", "mobile number", "mobile no", "phone no", "whatsapp number"),
    DataType.parent_guardian_details: ("father", "mother", "father's", "mother's"),
    DataType.non_personal: ("team name", "event name", "project title", "project name", "idea title"),
}
_CHOICE_TYPES = {InputType.choice, InputType.checkbox, InputType.dropdown, InputType.scale,
                 InputType.grid, InputType.date}
_WORD = r"[\w\u0900-\u0963\u0966-\u097F]"  # not the danda


# ---- Taxonomy (rules owner's loader, with a local fallback of the same shape) ---------------


@dataclass
class LocalTypeInfo:
    label_en: str
    label_hi: str
    personal: bool
    high_risk: bool
    priority: int
    keywords_en: list[str] = field(default_factory=list)
    keywords_hi: list[str] = field(default_factory=list)
    input_type_hints: list[str] = field(default_factory=list)


@dataclass
class LocalTaxonomy:
    types: dict[DataType, LocalTypeInfo]


@lru_cache(maxsize=4)
def load_local_taxonomy(path: str | None = None) -> LocalTaxonomy:
    """Minimal reader of rules/taxonomy.yaml (used only if app.rules.loader is unavailable)."""
    p = Path(path) if path else get_settings().rules_dir / "taxonomy.yaml"
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    types: dict[DataType, LocalTypeInfo] = {}
    for key, spec in (raw.get("types") or {}).items():
        types[DataType(key)] = LocalTypeInfo(
            label_en=str(spec.get("label_en", key)), label_hi=str(spec.get("label_hi", "")),
            personal=bool(spec.get("personal", True)), high_risk=bool(spec.get("high_risk", False)),
            priority=int(spec.get("priority", 0)),
            keywords_en=list(spec.get("keywords_en") or []), keywords_hi=list(spec.get("keywords_hi") or []),
            input_type_hints=list(spec.get("input_type_hints") or []),
        )
    return LocalTaxonomy(types=types)


def default_taxonomy() -> Any:
    try:
        from app.rules.loader import load_taxonomy
    except ImportError:
        return load_local_taxonomy()
    try:
        return load_taxonomy()
    except Exception as exc:  # the rules loader validates strictly; never block classification
        log.warning("rules taxonomy loader failed (%s); using the local taxonomy reader", type(exc).__name__)
        return load_local_taxonomy()


# ---- Matching -------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Spec:
    data_type: DataType
    personal: bool
    priority: int
    hints: frozenset[str]
    patterns: tuple[tuple[str, re.Pattern[str]], ...]


@dataclass(frozen=True)
class _Match:
    spec: _Spec
    keyword: str
    start: int
    end: int


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold()
    return " ".join(text.replace("’", "'").replace("‘", "'").replace("`", "'").split())


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    kw = _norm(keyword)
    body = r"\s+".join(re.escape(part).replace("'", "'?") for part in kw.split())
    if kw and kw[-1].isascii() and kw[-1].isalpha():  # plurals and simple inflections
        body += r"[a-z]{0,3}" if len(kw) >= 6 else r"(?:s|es)?"
    return re.compile(rf"(?<!{_WORD}){body}(?!{_WORD})")


_SPEC_CACHE: dict[int, tuple[Any, list[_Spec]]] = {}


def _specs(taxonomy: Any) -> list[_Spec]:
    cached = _SPEC_CACHE.get(id(taxonomy))
    if cached is not None and cached[0] is taxonomy:
        return cached[1]
    specs: list[_Spec] = []
    for key, info in taxonomy.types.items():
        dt = DataType(key)
        words = [*getattr(info, "keywords_en", []), *getattr(info, "keywords_hi", []), *_EXTRA_KEYWORDS.get(dt, ())]
        specs.append(_Spec(
            data_type=dt, personal=bool(getattr(info, "personal", dt != DataType.non_personal)),
            priority=int(getattr(info, "priority", 0)),
            hints=frozenset(getattr(info, "input_type_hints", []) or []),
            patterns=tuple((w, _keyword_pattern(w)) for w in dict.fromkeys(words) if w and w.strip()),
        ))
    _SPEC_CACHE[id(taxonomy)] = (taxonomy, specs)
    return specs


def _matches(text: str, specs: list[_Spec]) -> list[_Match]:
    norm = _norm(text)
    found = [
        _Match(spec, kw, m.start(), m.end())
        for spec in specs
        for kw, pat in spec.patterns
        for m in pat.finditer(norm)
    ]
    # Drop a match that sits strictly inside a longer one ("name" inside "school name").
    return [
        a for a in found
        if not any(b.start <= a.start and a.end <= b.end and (b.end - b.start) > (a.end - a.start) for b in found)
    ]


def _reason(text: str) -> str:
    return " ".join(text.split()[:20])


def _label(f: FormField, spec: _Spec, confidence: float, reason: str) -> FieldLabel:
    return FieldLabel(
        field_id=f.field_id, data_type=spec.data_type, is_personal_data=spec.personal,
        confidence=round(min(max(confidence, 0.0), 0.95), 2), reason=_reason(reason),
        label_source=LabelSource.keyword,
    )


def _unmatched(f: FormField, by_type: dict[DataType, _Spec]) -> FieldLabel:
    if f.input_type in _CHOICE_TYPES:
        dt, why = DataType.non_personal, "No personal-data keyword found in this choice question."
    elif f.input_type == InputType.long_text:
        dt, why = DataType.free_text_personal, "Free-text answer may contain personal details. Please check."
    else:
        dt, why = DataType.other_personal, "No keyword matched. It may be personal data, so please check."
    spec = by_type.get(dt) or _Spec(dt, dt != DataType.non_personal, 0, frozenset(), ())
    return _label(f, spec, 0.3, why)


def classify_field(field: FormField, taxonomy: Any) -> FieldLabel:
    specs = _specs(taxonomy)
    by_type = {s.data_type: s for s in specs}
    if field.is_consent_control:
        spec = by_type.get(DataType.non_personal) or _Spec(DataType.non_personal, False, 0, frozenset(), ())
        return _label(field, spec, 0.9, "Consent checkbox, not a question about the person.")
    hint = next((s for s in specs if field.input_type.value in s.hints), None)
    label_matches = _matches(field.label, specs)
    if label_matches:
        best = max(label_matches, key=lambda m: (m.spec.priority, m.end - m.start))
        if hint and best.spec is not hint and best.spec.priority < _CONTEXT_PRIORITY:
            return _label(field, hint, 0.8, f"The answer box is an {field.input_type.value} input.")
        rivals = {m.spec.data_type for m in label_matches} - {best.spec.data_type}
        coverage = (best.end - best.start) / max(len(_norm(field.label)), 1)
        confidence = 0.8 + (0.1 if coverage >= 0.5 else 0.0) - (0.1 if rivals else 0.0)
        confidence += 0.05 if hint is best.spec else 0.0
        if rivals:
            other = max((m for m in label_matches if m.spec.data_type in rivals), key=lambda m: m.spec.priority)
            why = f'Label mentions "{best.keyword}", which is more specific than "{other.keyword}".'
        else:
            why = f'Label mentions "{best.keyword}".'
        return _label(field, best.spec, confidence, why)
    help_matches = _matches(field.help_text, specs) if field.help_text else []
    if help_matches:
        best = max(help_matches, key=lambda m: (m.spec.priority, m.end - m.start))
        if hint and best.spec is not hint and best.spec.priority < _CONTEXT_PRIORITY:
            return _label(field, hint, 0.75, f"The answer box is an {field.input_type.value} input.")
        return _label(field, best.spec, 0.6, f'Help text mentions "{best.keyword}".')
    if hint:
        return _label(field, hint, 0.75, f"The answer box is an {field.input_type.value} input.")
    return _unmatched(field, by_type)


def keyword_signals(form: NormalisedForm) -> dict[str, Signal]:
    return {
        name: Signal(name=name, value="true" if value else "false", evidence=evidence,
                     source="keyword", keyword_value=value)
        for name, (value, evidence) in detect_signals(form).items()
    }


def classify_keywords(form: NormalisedForm, taxonomy: Any | None = None) -> ClassificationResult:
    tax = taxonomy if taxonomy is not None else default_taxonomy()
    fields = [classify_field(f, tax) for f in sorted(form.fields, key=lambda x: x.position)]
    return ClassificationResult(fields=fields, signals=keyword_signals(form), classifier="keyword")
