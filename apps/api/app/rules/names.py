"""The names rule expressions may use (see docs/ARCHITECTURE.md 3.4, "Expression context")."""

from __future__ import annotations

from typing import Final, Literal

from app.schemas.classify import ALL_SIGNAL_NAMES

FORM_FACT_NAMES: Final = (
    "has_personal_data",
    "notice_itemises_all_fields",
    "has_age_question",
    "has_guardian_consent",
    "has_prechecked_consent",
    "has_bundled_consent",
    "has_tracking_optin",
    "has_file_upload",
    "source_type",
)
# Context questions the user can answer in the review step (CheckContext.context_answers).
CONTEXT_KEYS: Final = ("audience_may_include_children", "responses_digitised", "upload_safeguards_confirmed")
# Prefix of per-field context answers: "purpose_stated:<field_id>" = user confirmed the form states the purpose.
PURPOSE_STATED_PREFIX: Final = "purpose_stated:"
ORG_NAMES: Final = ("type",)
SCAN_NAMES: Final = ("purpose", "audience_may_include_children")
FIELD_NAMES: Final = (
    "field_id",
    "label",
    "data_type",
    "is_personal_data",
    "input_type",
    "required",
    "is_high_risk",
    "matrix_necessity",
    "final_necessity",
    "purpose_stated",
)


def known_names(scope: Literal["form", "field"]) -> frozenset[str]:
    """Dotted names valid in an expression of the given scope."""
    names = {f"form.{n}" for n in FORM_FACT_NAMES}
    names |= {f"signals.{n}" for n in ALL_SIGNAL_NAMES}
    names |= {f"context.{n}" for n in CONTEXT_KEYS}
    names |= {f"org.{n}" for n in ORG_NAMES}
    names |= {f"scan.{n}" for n in SCAN_NAMES}
    if scope == "field":
        names |= {f"field.{n}" for n in FIELD_NAMES}
    return frozenset(names)
