"""Open questions for the review UI: everything the engine could not decide on its own.

Each item is a plain dict (CheckReport.open_questions):
    {"kind": "signal" | "context" | "necessity", "key": str, "field_id": str | None,
     "question_en": str, "question_hi": str, "hi_status": "draft_needs_review",
     "rule_ids": [str, ...], "note": str}
Answers go back as: signal -> PatchScanBody.signal_overrides[key]; context ->
CheckContext.context_answers[key]; necessity -> CheckContext.necessity_answers[field_id].
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Final

from app.schemas.check import FieldNecessity, Finding, Necessity
from app.schemas.classify import Signal

SIGNAL_QUESTIONS: Final[dict[str, tuple[str, str]]] = {
    "notice_text_present": (
        "Does the form show a privacy notice before people fill it in?",
        "क्या फ़ॉर्म भरने से पहले कोई गोपनीयता सूचना दिखाई जाती है?",
    ),
    "purpose_stated": (
        "Does the form say why it collects this data?",
        "क्या फ़ॉर्म बताता है कि यह डेटा क्यों एकत्र किया जा रहा है?",
    ),
    "withdrawal_means": (
        "Does the form tell people how to withdraw their consent?",
        "क्या फ़ॉर्म बताता है कि लोग अपनी सहमति कैसे वापस ले सकते हैं?",
    ),
    "rights_and_complaint_info": (
        "Does the form explain people's rights and how to complain to the Data Protection Board?",
        "क्या फ़ॉर्म लोगों के अधिकार और डेटा संरक्षण बोर्ड से शिकायत करने का तरीका बताता है?",
    ),
    "contact_person": (
        "Does the form give a person or email to contact with questions about the data?",
        "क्या फ़ॉर्म में डेटा से जुड़े प्रश्नों के लिए किसी व्यक्ति या ईमेल का उल्लेख है?",
    ),
    "retention_or_deletion_date": (
        "Does the form say when the responses will be deleted?",
        "क्या फ़ॉर्म बताता है कि उत्तर कब हटाए जाएँगे?",
    ),
    "audience_may_include_children": (
        "Could anyone under 18 fill in this form?",
        "क्या 18 वर्ष से कम आयु का कोई व्यक्ति यह फ़ॉर्म भर सकता है?",
    ),
    "marketing_or_tracking_optin": (
        "Does the form ask to track people or to send them marketing or targeted ads?",
        "क्या फ़ॉर्म लोगों को ट्रैक करने या उन्हें मार्केटिंग या लक्षित विज्ञापन भेजने की अनुमति माँगता है?",
    ),
    "language_option": (
        "Is the notice offered in another language, such as Hindi?",
        "क्या सूचना किसी अन्य भाषा, जैसे हिंदी, में उपलब्ध है?",
    ),
    "grievance_info": (
        "Does the form say how to raise a grievance and how long a reply will take?",
        "क्या फ़ॉर्म बताता है कि शिकायत कैसे करें और उत्तर में कितना समय लगेगा?",
    ),
}

CONTEXT_QUESTIONS: Final[dict[str, tuple[str, str]]] = {
    "audience_may_include_children": SIGNAL_QUESTIONS["audience_may_include_children"],
    "responses_digitised": (
        "Will you type these paper responses into a computer or spreadsheet?",
        "क्या आप इन काग़ज़ी उत्तरों को कंप्यूटर या स्प्रेडशीट में दर्ज करेंगे?",
    ),
    "upload_safeguards_confirmed": (
        "Are uploaded files kept access-controlled and deleted when no longer needed?",
        "क्या अपलोड की गई फ़ाइलें सीमित पहुँच में रखी जाती हैं और आवश्यकता समाप्त होने पर हटा दी जाती हैं?",
    ),
}

# Signals the user answers through a context question (scan.* prefers the context answer).
SIGNALS_ASKED_AS_CONTEXT: Final = frozenset({"audience_may_include_children"})
# Unknown expression names that really stand for another question.
_ALIASES: Final[dict[str, tuple[str, str]]] = {
    "signals.audience_may_include_children": ("context", "audience_may_include_children"),
    "scan.audience_may_include_children": ("context", "audience_may_include_children"),
    "form.notice_itemises_all_fields": ("signal", "notice_text_present"),
}


class _Collector:
    def __init__(self) -> None:
        self.items: dict[tuple[str, str], dict[str, Any]] = {}

    def add(self, kind: str, key: str, rule_id: str | None, **extra: Any) -> None:
        item = self.items.get((kind, key))
        if item is None:
            if kind == "signal":
                en, hi = SIGNAL_QUESTIONS.get(key, (f"Please confirm: {key.replace('_', ' ')}", ""))
            elif kind == "context":
                en, hi = CONTEXT_QUESTIONS.get(key, (f"Please confirm: {key.replace('_', ' ')}", ""))
            else:
                en, hi = extra.pop("question_en", ""), extra.pop("question_hi", "")
            item = {"kind": kind, "key": key, "field_id": None, "question_en": en, "question_hi": hi,
                    "hi_status": "draft_needs_review", "rule_ids": [], "note": ""}
            self.items[(kind, key)] = item
        for k, v in extra.items():
            if v and not item.get(k):
                item[k] = v
        if rule_id and rule_id not in item["rule_ids"]:
            item["rule_ids"].append(rule_id)


def build_open_questions(
    findings: list[Finding], notes: list[Finding], necessity: list[FieldNecessity], signals: Mapping[str, Signal],
    answered: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """Unclear signals, unanswered necessity questions and context questions behind unclear results.

    `answered`: context keys the user already answered (never asked again).
    """
    done = set(answered)
    c = _Collector()
    for nec in necessity:
        if nec.final_necessity == Necessity.conditional:
            c.add("necessity", nec.field_id, None, field_id=nec.field_id,
                  question_en=nec.question_en or "", question_hi=nec.question_hi or "")
    for name, sig in signals.items():
        if sig.value != "unclear" or name in done:
            continue
        c.add("context" if name in SIGNALS_ASKED_AS_CONTEXT else "signal", name, None, note=sig.note)
    for f in [*findings, *notes]:
        unknowns = f.details.get("unknowns") or []
        if f.result not in ("unclear", "note") or not unknowns:
            continue
        for name in unknowns:
            root, _, key = name.partition(".")
            if name in _ALIASES:
                kind, key = _ALIASES[name]
            elif root in ("signals", "context"):
                kind = "signal" if root == "signals" else "context"
            elif name == "field.final_necessity" and f.field_id:
                kind, key = "necessity", f.field_id
            else:
                continue
            if (kind == "necessity" and ("necessity", key) not in c.items) or (kind == "context" and key in done):
                continue
            note = signals[key].note if key in signals else ""
            c.add(kind, key, f.rule_id, note=note)
    return list(c.items.values())
