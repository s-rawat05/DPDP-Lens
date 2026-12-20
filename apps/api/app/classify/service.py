"""CLASSIFY step: keyword classifier + detectors always run; the LLM (if any) adds labels.

Merging rules (the LLM is a labeller, never a judge):
* Field labels: the AI label wins when its confidence >= 0.5, else the keyword label.
* Signals: an AI "true" without a verbatim quote from the form becomes false. If the AI and the
  keyword detector agree, that value is used (source "both"); if they disagree the value is
  "unclear" and the user is asked. language_option and grievance_info come from detectors only.
* Any LLM failure -> the keyword result plus a plain-English warning.
"""

from __future__ import annotations

import logging
import re

from pydantic import ValidationError

from app.classify.evidence import quote_in_form
from app.classify.keyword_fallback import classify_keywords
from app.classify.llm_labeller import PROMPT_VERSION, check_against_form, classify_with_llm
from app.core.config import Settings
from app.llm.cache import LLMCache, make_cache_key
from app.llm.client import LLMClient, LLMError
from app.schemas.check import Purpose
from app.schemas.classify import (
    DETERMINISTIC_SIGNAL_NAMES,
    LLM_SIGNAL_NAMES,
    ClassificationResult,
    DataType,
    FieldLabel,
    LabelSource,
    LLMClassification,
    LLMFieldLabel,
    Signal,
)
from app.schemas.form import NormalisedForm

log = logging.getLogger(__name__)

AI_MIN_CONFIDENCE = 0.5
FALLBACK_WARNING = "The AI labeller was unavailable, so DPDP Lens used its offline keyword classifier."
DISAGREE_NOTE = "The AI and the keyword check disagree. Please confirm."
NO_QUOTE_NOTE = "The AI could not quote the form for this, so its answer was ignored."
_UNSAFE_CHARS = re.compile(r"[<>\x00-\x1f\x7f]")


def _ai_label(ai: LLMFieldLabel) -> FieldLabel:
    reason = " ".join(_UNSAFE_CHARS.sub(" ", ai.reason).split()[:20]) or "Labelled by the AI."
    return FieldLabel(
        field_id=ai.field_id, data_type=ai.data_type,
        # Derived from the enum so a label and its personal-data flag can never contradict.
        is_personal_data=ai.data_type != DataType.non_personal,
        confidence=round(ai.confidence, 2), reason=reason, label_source=LabelSource.ai,
    )


def _merge_signal(name: str, llm: LLMClassification, form: NormalisedForm,
                  detected: tuple[bool, str | None]) -> Signal:
    claim = getattr(llm.form_signals, name)
    quoted = claim.value and quote_in_form(claim.evidence, form)
    llm_value = bool(quoted)
    llm_evidence = claim.evidence if quoted else None
    kw_value, kw_evidence = detected
    note = NO_QUOTE_NOTE if claim.value and not quoted else ""
    if llm_value == kw_value:
        return Signal(
            name=name, value="true" if llm_value else "false",
            evidence=(llm_evidence or kw_evidence) if llm_value else None,
            source="both", llm_value=llm_value, keyword_value=kw_value, note=note,
        )
    return Signal(
        name=name, value="unclear", evidence=llm_evidence or kw_evidence,
        source="both", llm_value=llm_value, keyword_value=kw_value, note=DISAGREE_NOTE,
    )


def merge_results(form: NormalisedForm, keyword: ClassificationResult, llm_result: LLMClassification,
                  llm_name: str) -> ClassificationResult:
    ai_by_id = {f.field_id: f for f in llm_result.fields}
    fields = []
    for kw in keyword.fields:
        ai = ai_by_id.get(kw.field_id)
        fields.append(_ai_label(ai) if ai is not None and ai.confidence >= AI_MIN_CONFIDENCE else kw)
    detected = {name: (sig.value == "true", sig.evidence) for name, sig in keyword.signals.items()}
    signals = {name: _merge_signal(name, llm_result, form, detected[name]) for name in LLM_SIGNAL_NAMES}
    for name in DETERMINISTIC_SIGNAL_NAMES:
        signals[name] = keyword.signals[name]
    return ClassificationResult(fields=fields, signals=signals, classifier=f"llm:{llm_name}",
                                warnings=list(keyword.warnings))


def _cached_llm_classification(form: NormalisedForm, llm: LLMClient, cache: LLMCache | None) -> LLMClassification:
    key = None
    if cache is not None:
        key = make_cache_key(llm_name=llm.name, prompt_version=PROMPT_VERSION,
                             schema_name=LLMClassification.__name__,
                             structure_hash=form.structure_hash or form.compute_structure_hash())
        try:
            hit = cache.get(key)
            if hit is not None:
                return check_against_form(LLMClassification.model_validate_json(hit), form)
        except (ValidationError, LLMError):
            log.info("llm cache entry did not fit this form; asking the model again")
        except Exception as exc:  # a broken DB cache must not break classification
            log.warning("llm cache read failed (%s)", type(exc).__name__)
    result = classify_with_llm(form, llm)
    if cache is not None and key is not None:
        try:
            cache.set(key, result.model_dump_json())
        except Exception as exc:
            log.warning("llm cache write failed (%s)", type(exc).__name__)
    return result


def classify_form(form: NormalisedForm, *, llm: LLMClient | None = None, settings: Settings | None = None,
                  cache: LLMCache | None = None) -> ClassificationResult:
    """Classify every field and compute all signals. Never raises because of the LLM.

    `settings` is accepted for interface compatibility; the LLM client is chosen by the caller
    (see app.llm.client.get_llm_client) so this function never creates network clients itself.
    """
    keyword = classify_keywords(form)
    if llm is None:
        return keyword
    try:
        llm_result = _cached_llm_classification(form, llm, cache)
    except Exception as exc:  # LLMError, schema errors, or anything unexpected from a provider
        log.warning("llm labeller failed (%s); using keyword classifier", type(exc).__name__)
        return keyword.model_copy(update={"warnings": [*keyword.warnings, FALLBACK_WARNING]})
    return merge_results(form, keyword, llm_result, llm.name)


# ---- Purpose suggestion (keyword heuristic; the user always confirms) ------------------------

_PURPOSE_KEYWORDS: tuple[tuple[Purpose, str], ...] = (
    (Purpose.competition_or_hackathon, r"hackathon|competition|contest|olympiad|quiz\s+competition|प्रतियोगिता"),
    (Purpose.admission_application, r"admissions?|apply\s+for\s+admission|प्रवेश|दाखिला"),
    (Purpose.job_or_internship_application, r"jobs?|internships?|careers?|vacanc(?:y|ies)|hiring|recruitment|नौकरी|इंटर्नशिप"),
    (Purpose.appointment_booking, r"appointments?|book\s+a\s+(?:slot|consultation)|अपॉइंटमेंट"),
    (Purpose.patient_intake, r"patients?|clinic|hospital|medical\s+history|intake|मरीज़|मरीज|रोगी"),
    (Purpose.coaching_enquiry, r"coaching|tuition|demo\s+class|कोचिंग|ट्यूशन"),
    (Purpose.course_enrolment, r"course\s+(?:registration|enrol(?:l)?ment)|enrol(?:l)?\s+in|enrol(?:l)?ment"),
    (Purpose.volunteer_signup, r"volunteers?|volunteering|स्वयंसेवक"),
    (Purpose.club_membership, r"club|membership|join\s+(?:the\s+|our\s+)?society|सदस्यता"),
    (Purpose.newsletter_signup, r"newsletter|subscribe|subscription"),
    (Purpose.feedback_survey, r"feedback|survey|questionnaire|प्रतिक्रिया|सर्वेक्षण"),
    (Purpose.event_registration, r"fest|festival|events?|registration|register|workshop|seminar|webinar|"
                                 r"conference|meetup|पंजीकरण|कार्यक्रम|उत्सव"),
    (Purpose.contact_enquiry, r"contact\s+us|get\s+in\s+touch|enquiry|inquiry|संपर्क\s+करें"),
)
_W = r"[\w\u0900-\u0963\u0966-\u097F]"
_PURPOSE_PATTERNS = tuple(
    (purpose, re.compile(rf"(?<!{_W})(?:{rx})(?!{_W})", re.IGNORECASE)) for purpose, rx in _PURPOSE_KEYWORDS
)


def suggest_purpose(form: NormalisedForm) -> Purpose | None:
    """Best-guess purpose from the title, then the description. None when nothing matches."""
    for text in (form.title, form.description_text):
        for purpose, pattern in _PURPOSE_PATTERNS:
            if text and pattern.search(text):
                return purpose
    return None
