"""FIX step entry point: corrected form + EN/HI notices + coverage + copy-ready exports.

`default_deletion_date` is re-exported here for callers (today in India + org retention days).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

from app.fix import added_fields as A
from app.fix import notice_markdown as M
from app.fix.exports import google_form_description, html_snippet
from app.fix.fix_data import default_ruleset, fix_data_from
from app.fix.form_fixer import build_corrected_form
from app.fix.notice_builder import (
    build_notice_slots,
    combine_coverage,
    default_deletion_date,
    notice_version_hash,
    render_notice,
    rule3_coverage,
)
from app.schemas.check import CheckReport
from app.schemas.fix import CorrectedForm, FixBundle, NoticeSlots
from app.schemas.form import NormalisedForm
from app.schemas.org import OrgProfile

__all__ = ["build_fix_bundle", "default_deletion_date", "fill_placeholders"]

if TYPE_CHECKING:
    from app.llm.client import LLMClient


def _contact_text(slots: NoticeSlots) -> str | None:
    email = M.safe_email(slots.contact_email)
    reach = ", ".join(x for x in (email, M.one_line(slots.contact_phone)) if x)
    if not reach:
        return None
    name = M.one_line(slots.contact_name) or M.one_line(slots.dpo_name)
    return f"{name} ({reach})" if name else reach


def fill_placeholders(corrected: CorrectedForm, slots: NoticeSlots) -> CorrectedForm:
    """Replace the link/contact/date placeholders in added text blocks with real values.

    Placeholders whose value is unknown (e.g. no contact email yet) are left visible on purpose.
    """
    values = {
        A.NOTICE_LINK_PLACEHOLDER: M.safe_url(slots.notice_url),
        A.CONTACT_PLACEHOLDER: _contact_text(slots),
        A.DELETION_DATE_PLACEHOLDER: M.one_line(slots.deletion_date) or None,
        A.RESPONSE_DAYS_PLACEHOLDER: str(int(slots.grievance_days)),
    }
    changes = []
    for change in corrected.changes:
        text = change.after_help_text
        if text:
            for placeholder, value in values.items():
                if value:
                    text = text.replace(placeholder, value)
        changes.append(change.model_copy(update={"after_help_text": text}))
    return corrected.model_copy(update={"changes": changes})


def build_fix_bundle(
    form: NormalisedForm,
    report: CheckReport,
    org: OrgProfile,
    *,
    notice_url: str,
    withdraw_url: str,
    request_url: str,
    deletion_date: date | None = None,
    field_purposes: dict[str, str] | None = None,
    llm: LLMClient | None = None,
    purpose: str | None = None,
    ruleset: Any | None = None,
) -> FixBundle:
    """Corrected form, EN/HI notices, version hash, Rule 3 coverage (both languages) and exports."""
    data = fix_data_from(ruleset if ruleset is not None else default_ruleset())
    purposes = dict(field_purposes or {})
    corrected = build_corrected_form(form, report, data, field_purposes=purposes)
    slots = build_notice_slots(
        form, report, org, notice_url=notice_url, withdraw_url=withdraw_url, request_url=request_url,
        deletion_date=deletion_date, field_purposes=purposes,
        purpose=purpose, corrected_form=corrected, ruleset=data,
    )
    corrected = fill_placeholders(corrected, slots)
    notice_en = render_notice(slots, "en")
    notice_hi = render_notice(slots, "hi", llm=llm)
    coverage = combine_coverage(rule3_coverage(notice_en, slots), rule3_coverage(notice_hi, slots))
    return FixBundle(
        corrected_form=corrected,
        notice_en=notice_en,
        notice_hi=notice_hi,
        notice_version_hash=notice_version_hash(notice_en, notice_hi),
        rule3_coverage=coverage,
        google_form_description=google_form_description(notice_en, notice_url),
        html_snippet=html_snippet(notice_en, notice_hi, notice_url),
    )
