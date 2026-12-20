"""Offline helper: deterministic keyword classification + rule engine, no LLM and no database.

Used by the golden test, the evaluation harness and anywhere a quick check is needed.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.core.config import get_settings
from app.rules.engine import run_check
from app.schemas.check import CheckContext, CheckReport, OrgType, Purpose
from app.schemas.classify import ClassificationResult
from app.schemas.form import NormalisedForm


def check_form_offline(
    form: NormalisedForm,
    purpose: Purpose | str,
    org_type: OrgType | str = "other",
    necessity_answers: Mapping[str, bool] | None = None,
    context_answers: Mapping[str, bool] | None = None,
    field_purposes: Mapping[str, str] | None = None,
) -> tuple[ClassificationResult, CheckReport]:
    """Classify `form` with the keyword classifier only, then run the rule engine on the result."""
    from app.classify.service import classify_form  # imported lazily: optional at import time

    settings = get_settings().model_copy(update={"llm_provider": "none"})
    classification = classify_form(form, llm=None, settings=settings)
    ctx = CheckContext(
        form=form,
        labels=classification.fields,
        signals=classification.signals,
        purpose=Purpose(purpose),
        org_type=OrgType(org_type),
        necessity_answers=dict(necessity_answers or {}),
        context_answers=dict(context_answers or {}),
        field_purposes=dict(field_purposes or {}),
    )
    return classification, run_check(ctx)
