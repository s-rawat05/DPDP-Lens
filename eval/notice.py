"""Notice completeness: does the generated notice cover every Rule 3 item?

Two measures:
* Rule 3 coverage as computed by app.fix (app.fix.service.build_fix_bundle -> rule3_coverage, EN and HI);
* an independent check against the GOLD labels: every gold personal field that the gold labeller
  expects to stay on the form (no gold R-NECESSITY failure) must be listed in the English notice.
  The fix module's own check uses the predicted labels, so it cannot see fields the classifier missed.
The organisation profile is a labelled SAMPLE with contact details (example.org), as the task asks.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.schemas.check import CheckReport, OrgType
from app.schemas.classify import DataType
from app.schemas.fix import Rule3Coverage
from app.schemas.org import OrgProfile
from eval.dataset import LabelledForm

NOTICE_BASE = "https://lens.example.org/p/sample-org"
RULE3_ITEMS: tuple[str, ...] = tuple(k for k in Rule3Coverage.model_fields if k != "missing")
_QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"'})


def sample_org(org_type: OrgType) -> OrgProfile:
    return OrgProfile(
        name="Sample Organisation (sample)", slug="sample-org", org_type=org_type,
        contact_name="Sample Data Contact (sample)", contact_email="privacy@sample-org.example.org",
        dpo_name="", default_retention_days=90, request_response_days=90,
    )


@dataclass
class NoticeResult:
    form_id: str
    covered: dict[str, bool] = field(default_factory=dict)
    expected_items: list[str] = field(default_factory=list)  # gold field ids expected in the notice
    listed_items: list[str] = field(default_factory=list)
    seconds: float = 0.0
    error: str = ""

    @property
    def covered_count(self) -> int:
        return sum(1 for v in self.covered.values() if v)

    @property
    def missing(self) -> list[str]:
        return [k for k, v in self.covered.items() if not v]


def _norm(text: str) -> str:
    return " ".join(text.translate(_QUOTES).casefold().split())


def expected_notice_fields(lf: LabelledForm) -> list[str]:
    """Gold personal fields with no gold R-NECESSITY failure (they stay on the corrected form)."""
    flagged = {i.row for i in lf.gold_failing if i.rule_id == "R-NECESSITY"}
    return [fid for fid, dt in lf.gold_types.items() if dt != DataType.non_personal and fid not in flagged]


def notice_completeness(lf: LabelledForm, report: CheckReport | None) -> NoticeResult:
    result = NoticeResult(form_id=lf.id, expected_items=expected_notice_fields(lf))
    if report is None:
        result.error = "no report"
        return result
    from app.fix.service import build_fix_bundle

    start = time.perf_counter()
    try:
        bundle = build_fix_bundle(
            lf.form, report, sample_org(lf.org_type),
            notice_url=f"{NOTICE_BASE}/n/{lf.id}", withdraw_url=f"{NOTICE_BASE}/n/{lf.id}/withdraw",
            request_url=f"{NOTICE_BASE}/n/{lf.id}/request", field_purposes=dict(lf.field_purposes) or None,
            purpose=lf.purpose.value,
        )
    except Exception as exc:  # report the failure, keep evaluating other forms
        result.error, result.seconds = type(exc).__name__, time.perf_counter() - start
        return result
    result.seconds = time.perf_counter() - start
    result.covered = {k: bool(getattr(bundle.rule3_coverage, k)) for k in RULE3_ITEMS}
    text = _norm(bundle.notice_en.plain_text)
    result.listed_items = [fid for fid in result.expected_items if _norm(lf.field_label(fid)) in text]
    return result
