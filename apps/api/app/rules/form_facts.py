"""Deterministic facts about a form, used as `form.*` in rule expressions.

All detectors are keyword/regex based (English + Hindi) and only look at the form's
structure (labels, help text, options, description) - never at responses.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

from app.rules.expr import UNKNOWN
from app.rules.loader import Taxonomy, load_taxonomy
from app.rules.names import FORM_FACT_NAMES
from app.rules.text import clean_label, contains_any, contains_term, norm, sentences
from app.schemas.classify import DataType, FieldLabel, Signal
from app.schemas.form import FormField, InputType, NormalisedForm

__all__ = ["FORM_FACT_NAMES", "compute_form_facts", "field_purpose_stated", "notice_text"]

_I = re.IGNORECASE
PURPOSE_CUE_RE: Final = re.compile(
    r"\bso that\b|\bso we can\b|\bin order to\b|\bwe(?: will|'ll| shall)? use\b|\bused (?:to|for)\b"
    r"|\bfor sending\b|\bto (?:send|contact|reach|call|email|notify|inform|verify|confirm|issue|deliver"
    r"|print|identify|receive|get)\b|\bwill be (?:sent|emailed|mailed|shared|used|delivered)\b"
    r"|\b(?:needed|required|necessary) (?:for|to)\b|\bfor the purpose\b|\bpurpose of\b|\bwe need (?:this|it|your)\b"
    r"|ताकि|के लिए उपयोग|उपयोग किया जाएगा|उपयोग करेंगे|इस्तेमाल किया जाएगा|भेजने के लिए|संपर्क करने के लिए"
    r"|के लिए आवश्यक|के लिए ज़रूरी|के लिए जरूरी|उद्देश्य",
    _I,
)
AGE_QUESTION_RE: Final = re.compile(
    r"\b(?:18|eighteen)\s*(?:\+|years?|yrs?)?(?: of age)?\s*(?:or|and)\s*(?:older|above|over|more)\b"
    r"|\b(?:over|above|under|below|at least|older than|younger than)\s+(?:18|eighteen)\b|\b18\s*\+"
    r"|\bare you (?:an adult|a minor)\b|18 वर्ष|18 साल|१८ वर्ष|नाबालिग|वयस्क",
    _I,
)
GUARDIAN_RE: Final = re.compile(r"\b(?:parents?|guardians?|father|mother)\b|अभिभावक|माता|पिता|संरक्षक", _I)
CONSENT_RE: Final = re.compile(
    r"\b(?:consent\w*|permission|agree\w*|authori[sz]\w*|allow\w*|accept\w*)\b|सहमति|अनुमति|स्वीकृति|स्वीकार", _I
)
TRACKING_RE: Final = re.compile(
    r"\btracking\b|\btrack (?:you|your|my|me)\b|\bbehaviou?ral\b|\bpersonali[sz]ed (?:ads|advert\w*|offers|recommendations)\b"
    r"|\btargeted (?:ads|advert\w*)\b|\badvertis\w*|\bmarketing\b|\bpromotional\b|\boffers from\b"
    r"|ट्रैक|विज्ञापन|विपणन",
    _I,
)
# Purposes that must not share one consent tick (Section 6(1): specific consent per purpose).
CONSENT_PURPOSE_RES: Final = {
    "terms": re.compile(r"\bterms\b|\bt ?& ?c\b|\bconditions\b|\brules\b|\bcode of conduct\b|नियम|शर्त", _I),
    "marketing": re.compile(
        r"\bmarketing\b|\bpromotion\w*|\bnewsletters?\b|\boffers?\b|\badvertis\w*|विपणन|प्रचार|विज्ञापन", _I
    ),
    "sharing": re.compile(
        r"\bthird[- ]part(?:y|ies)\b|\bsponsors?\b|\bpartners?\b|\bshar(?:e|ing) (?:my|your|the)? ?(?:data|details|information)\b|साझा",
        _I,
    ),
    "publicity": re.compile(r"\bphoto\w*|\bvideos?\b|\bpublicity\b|\bsocial media\b|फ़ोटो|फोटो", _I),
}


MAX_SCAN_CHARS: Final = 20_000  # form text is untrusted: bound the work done per text


def _scan(text: str) -> str:
    """Whitespace-collapsed, length-capped text for regex scanning (keeps every `\\s*` match short)."""
    return norm(text[: MAX_SCAN_CHARS * 2])[:MAX_SCAN_CHARS]


def _field_text(f: FormField) -> str:
    return _scan(" ".join([f.label, f.help_text, *f.options]))


def _signal_value(signals: Mapping[str, Signal], name: str) -> Any:
    sig = signals.get(name)
    if sig is None or sig.value == "unclear":
        return UNKNOWN
    return sig.value == "true"


def _personal_fields(form: NormalisedForm, labels: list[FieldLabel]) -> list[tuple[FormField, FieldLabel]]:
    by_id = {lab.field_id: lab for lab in labels}
    return [(f, by_id[f.field_id]) for f in form.fields if f.field_id in by_id and by_id[f.field_id].is_personal_data]


def _type_terms(dt: DataType, taxonomy: Taxonomy) -> list[str]:
    info = taxonomy.types.get(dt)
    if info is None:
        return []
    return [info.label_en, *info.keywords_en, *info.keywords_hi]


def notice_text(form: NormalisedForm) -> str:
    """The text a notice would live in: description and section text."""
    parts = [form.description_text]
    for s in form.sections:
        parts += [s.title, s.text]
    return "\n".join(p for p in parts if p)


def _notice_itemises(form: NormalisedForm, labels: list[FieldLabel], signals: Mapping[str, Signal],
                     taxonomy: Taxonomy) -> Any:
    present = _signal_value(signals, "notice_text_present")
    if present is UNKNOWN:
        return UNKNOWN
    text = norm(notice_text(form)[: MAX_SCAN_CHARS * 5])
    if not present or not text:
        return False
    for f, lab in _personal_fields(form, labels):
        label = clean_label(f.label)
        if label and contains_term(text, label):
            continue
        if contains_any(text, _type_terms(lab.data_type, taxonomy)):
            continue
        return False
    return True


def _is_consent_like(f: FormField) -> bool:
    return f.is_consent_control or bool(CONSENT_RE.search(_scan(f.label)))


def _bundled(f: FormField) -> bool:
    base = f"{f.label} {f.help_text}"
    chunks = [f"{base} {o}" for o in f.options] if len(f.options) > 1 else [_field_text(f)]
    for chunk in chunks:
        cats = {name for name, rx in CONSENT_PURPOSE_RES.items() if rx.search(_scan(chunk))}
        if len(cats) >= 2:
            return True
    return False


def compute_form_facts(form: NormalisedForm, labels: list[FieldLabel], signals: Mapping[str, Signal],
                       *, taxonomy: Taxonomy | None = None) -> dict[str, Any]:
    """Facts for `form.*`. Values are True / False, UNKNOWN, or a string (source_type)."""
    tax = taxonomy or load_taxonomy()
    by_id = {lab.field_id: lab for lab in labels}
    fields = sorted(form.fields, key=lambda x: x.position)

    def dtype(f: FormField) -> DataType | None:
        lab = by_id.get(f.field_id)
        return lab.data_type if lab else None

    has_age = any(dtype(f) == DataType.age_or_age_band or AGE_QUESTION_RE.search(_field_text(f)) for f in fields)
    guardian = any(GUARDIAN_RE.search(_field_text(f)) and CONSENT_RE.search(_field_text(f)) for f in fields)
    prechecked = any(
        f.prechecked and (_is_consent_like(f) or TRACKING_RE.search(_field_text(f))) for f in fields
    )
    field_ids = {f.field_id for f in fields}
    return {
        "has_personal_data": any(lab.is_personal_data for lab in labels if lab.field_id in field_ids),
        "notice_itemises_all_fields": _notice_itemises(form, labels, signals, tax),
        "has_age_question": bool(has_age),
        "has_guardian_consent": bool(guardian),
        "has_prechecked_consent": bool(prechecked),
        "has_bundled_consent": any(_is_consent_like(f) and _bundled(f) for f in fields),
        "has_tracking_optin": any(TRACKING_RE.search(_field_text(f)) for f in fields),
        "has_file_upload": any(f.input_type == InputType.file_upload for f in fields),
        "source_type": form.source_type.value,
    }


def field_purpose_stated(form: NormalisedForm, field: FormField, label: FieldLabel | None,
                         *, taxonomy: Taxonomy | None = None) -> bool:
    """True if the field's own text, or a sentence of the form text about it, says why it is collected."""
    if PURPOSE_CUE_RE.search(_scan(f"{field.label} {field.help_text}")):
        return True
    tax = taxonomy or load_taxonomy()
    name = clean_label(field.label)
    terms = _type_terms(label.data_type, tax) if label and label.is_personal_data else []
    for sentence in sentences(notice_text(form)[:MAX_SCAN_CHARS]):
        sentence = _scan(sentence)
        if not PURPOSE_CUE_RE.search(sentence):
            continue
        if (name and contains_term(sentence, name)) or contains_any(sentence, terms):
            return True
    return False
