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
# Plain-language "why": "used only to assess", "we will call you only if", "if you prefer a call
# back", "so the doctor can", "when shortlisting", Hindi "ग्रुप में जोड़ने के लिए" (any "<verb>ने के
# लिए" = "in order to <verb>"). A bare "only if" ("fill only if applicable") or a bare Hindi "के लिए"
# ("18 वर्ष से कम के लिए" = "for under-18s") is a condition, not a purpose, so neither counts alone.
_USE_VERB = r"(?:use|call|text|sms|e-?mail|message|whatsapp|contact|notify|remind|reach|share|send|keep|store|look at|review|check)"
PURPOSE_CUE_RE: Final = re.compile(
    r"\bso that\b|\bso (?:we|you|they|the \w+|our \w+) (?:can|could|may|will)\b|\bin order to\b"
    r"|\bwe(?: will|'ll| shall)? use\b|\bused (?:only |solely |just |strictly )?(?:to|for)\b"
    r"|\b(?:will|shall|would) (?:only )?be used\b"
    r"|\bfor sending\b|\bto (?:send|contact|reach|call|email|e-mail|text|message|notify|inform|remind|verify|confirm"
    r"|issue|deliver|print|identify|receive|get|assess|evaluate|shortlist|select|invite|greet|allot|allocate|refund"
    r"|reimburse|pay)\b|\bto add (?:you|your|them|it)\b"
    r"|\bwill be (?:sent|emailed|mailed|shared|used|delivered)\b"
    r"|\b(?:needed|required|necessary) (?:for|to)\b|\bfor the purpose\b|\bpurpose of\b|\bwe need (?:this|it|your)\b"
    r"|\bonly (?:if|when) you (?:want|prefer|would like|wish|need|ask|choose|opt|request)\b"
    r"|\bif you (?:want|prefer|would like|wish|need|choose)\s+(?:a|an|the|our|us|me|any|to\s+\w+)\b"
    r"|\bwe(?: will|'ll| shall| may| would)? (?:only )?" + _USE_VERB + r"\b[^.!?\n]{0,60}?\bonly (?:if|when|in case)\b"
    r"|\b(?:used|contacted|called|shared|sent|kept|stored)\b[^.!?\n]{0,30}?\bonly (?:if|when|in case)\b"
    r"|\bwe(?: will|'ll| shall| may| would)? (?:only )?(?:call|text|sms|e-?mail|message|whatsapp|contact|notify"
    r"|remind) you\b"
    r"|\bwhen (?:we )?(?:shortlist|review|assess|evaluat|select|process|judg|schedul|allocat|verif|contact)\w*\b"
    r"|ताकि|के लिए उपयोग|उपयोग किया जाएगा|उपयोग करेंगे|इस्तेमाल किया जाएगा|के लिए इस्तेमाल|भेजने के लिए"
    r"|संपर्क करने के लिए|के लिए आवश्यक|के लिए ज़रूरी|के लिए जरूरी|उद्देश्य|हेतु"
    r"|[\u0900-\u0963\u0966-\u097F]ने\s+के\s+लिए"
    r"|(?:पुष्टि|सत्यापन|संपर्क|पहचान|पंजीकरण|प्रमाणपत्र|प्रमाण-पत्र|प्रमाण पत्र|सूचना|भुगतान|चयन|मूल्यांकन|पत्राचार"
    r"|आपात(?:काल)?|आपातकालीन स्थिति|रिफंड|वापसी)\s+(?:के|की)\s+(?:लिए|ख़ातिर|खातिर)"
    r"|(?:कॉल|संपर्क|फ़ोन|फोन|ईमेल|मैसेज|संदेश|उपयोग|इस्तेमाल)[^।\n]{0,30}?(?:केवल|सिर्फ़|सिर्फ)\s+(?:तभी|तब)"
    r"|(?:केवल|सिर्फ़|सिर्फ)\s+(?:तभी|तब)[^।\n]{0,40}?(?:कॉल|संपर्क|फ़ोन|फोन|ईमेल|मैसेज|संदेश|उपयोग|इस्तेमाल)"
    r"|(?:अगर|यदि)\s+आप\s+(?:[^\s।]+\s+){1,3}(?:चाहते|चाहती|चाहें)|(?:अगर|यदि)\s+आप\s+(?:चाहते|चाहती|चाहें)\s+(?:हैं\s+)?कि",
    _I,
)
AGE_QUESTION_RE: Final = re.compile(
    r"\b(?:18|eighteen)\s*(?:\+|years?|yrs?)?(?: of age)?\s*(?:or|and)\s*(?:older|above|over|more)\b"
    r"|\b(?:over|above|under|below|at least|older than|younger than)\s+(?:18|eighteen)\b|\b18\s*\+"
    r"|\bare you (?:an adult|a minor)\b|18 वर्ष|18 साल|१८ वर्ष|नाबालिग|वयस्क",
    _I,
)
GUARDIAN_RE: Final = re.compile(
    r"\b(?:parents?|guardians?|father|mother)\b(?! (?:company|organi[sz]ation|institution|body|group|firm|tongue))"
    r"|\bparental\b|अभिभावक|माता|पिता|संरक्षक",
    _I,
)
# A consent control in a parent's voice: "I consent to my ward's admission", "मेरे बच्चे की भागीदारी".
CHILD_REF_RE: Final = re.compile(
    r"\bmy (?:child|children|ward|son|daughter|kid)s?\b|\bmy (?:child|ward|son|daughter)'s\b"
    r"|(?:मेरे|मेरी|मेरा)\s+(?:बच्चे|बच्चों|बच्चा|बच्ची|पाल्य|पुत्र|पुत्री|बेटे|बेटी|बेटा)",
    _I,
)
SIGNATURE_RE: Final = re.compile(r"\bsignature\b|हस्ताक्षर", _I)
_CONTROL_TYPES: Final = frozenset({InputType.checkbox, InputType.choice, InputType.dropdown})
CONSENT_RE: Final = re.compile(
    r"\b(?:consent\w*|permission|agree\w*|authori[sz]\w*|allow\w*|accept\w*)\b|सहमति|अनुमति|स्वीकृति|स्वीकार", _I
)
# Offers, ads or recommendations tailored to a person (or to their behaviour, performance, activity)
# are tracking/targeted advertising: "personalised course offers based on their mock-test performance".
_TAILORED = r"(?:ads?|advert\w*|offers?|recommendations?|suggestions?|deals|discounts|promotions?|marketing)"
_BEHAVIOUR = (r"(?:performance|behaviou?r|activity|activities|browsing|usage|scores?|results?|marks|progress"
              r"|interests?|history|clicks?|engagement|purchases?|location)")
TRACKING_RE: Final = re.compile(
    r"\btracking\b|\btrack (?:you|your|my|me|the|their|his|her)\b|\bbehaviou?ral\b"
    r"|\bpersonali[sz]ed (?:[\w-]+ ){0,3}?" + _TAILORED + r"\b|\btargeted (?:[\w-]+ ){0,2}?(?:ads|advert\w*|offers?|marketing)\b"
    r"|\b(?:" + _TAILORED + r"|content|messages|e-?mails)\b[^.!?\n]{0,40}?\b(?:based on|according to|using) "
    r"(?:[\w'-]+ ){0,3}?" + _BEHAVIOUR + r"\b"
    r"|\badvertis\w*|\bmarketing\b|\bpromotional\b|\boffers from\b"
    r"|\bsend (?:you|me|us|them|him|her|the \w+|my \w+|your \w+) (?:[\w-]+ ){0,3}?(?:offers|promotions|deals|discounts)\b"
    r"|ट्रैक|विज्ञापन|विपणन|ऑफ़र\s+भेज|ऑफर\s+भेज"
    r"|(?:प्रदर्शन|गतिविधि|व्यवहार|रुचि|अंकों|परिणाम)\s+के\s+आधार\s+पर[^।\n]{0,40}?(?:ऑफ़र|ऑफर|सुझाव|विज्ञापन|प्रस्ताव)"
    r"|(?:ऑफ़र|ऑफर|सुझाव|विज्ञापन|प्रस्ताव)[^।\n]{0,40}?(?:प्रदर्शन|गतिविधि|व्यवहार|रुचि|अंकों|परिणाम)\s+के\s+आधार\s+पर"
    r"|व्यक्तिगत\s+(?:ऑफ़र|ऑफर|सुझाव|विज्ञापन)",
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


# Phrases that refer to a data type without naming it ("we will call you" is about the phone number).
_IMPLIED_TERMS: Final[dict[DataType, tuple[str, ...]]] = {
    DataType.phone: ("call you", "call back", "call-back", "callback", "text you", "sms", "कॉल कर"),
    DataType.email: ("email you", "e-mail you", "mail you"),
}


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


def _is_guardian_consent_control(f: FormField) -> bool:
    """A tick box / choice / signature line by which a parent or guardian consents.

    Only the control's own label and options count, never help text or the form description:
    "We need a parent or guardian to agree" explains a requirement, it is not the consent itself.
    """
    if not (f.is_consent_control or f.input_type in _CONTROL_TYPES or SIGNATURE_RE.search(_scan(f.label))):
        return False
    text = _scan(" ".join([f.label, *f.options]))
    return bool(CONSENT_RE.search(text) and (GUARDIAN_RE.search(text) or CHILD_REF_RE.search(text)))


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
    guardian = any(_is_guardian_consent_control(f) for f in fields)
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
    terms = [*_type_terms(label.data_type, tax), *_IMPLIED_TERMS.get(label.data_type, ())] \
        if label and label.is_personal_data else []
    for sentence in sentences(notice_text(form)[:MAX_SCAN_CHARS]):
        sentence = _scan(sentence)
        if not PURPOSE_CUE_RE.search(sentence):
            continue
        if (name and contains_term(sentence, name)) or contains_any(sentence, terms):
            return True
    return False
