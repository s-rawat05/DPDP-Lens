"""End-to-end tests for app.fix.service.build_fix_bundle. Sample data only."""

from __future__ import annotations

from datetime import date

import pytest
from test_fix_support import (
    DELETION,
    NOTICE_URL,
    REQUEST_URL,
    WITHDRAW_URL,
    fest_form,
    hand_built_report,
    load_fixture,
    sample_org,
)

from app.fix import added_fields as A
from app.fix.notice_builder import notice_version_hash
from app.fix.service import build_fix_bundle, default_deletion_date
from app.schemas.fix import FieldChangeKind, FixBundle

KEPT_LABELS = ["Full name", "Email address", "Phone number", "College / School name"]


def _bundle(report=None, org=None, **kw) -> FixBundle:
    args = dict(notice_url=NOTICE_URL, withdraw_url=WITHDRAW_URL, request_url=REQUEST_URL, deletion_date=DELETION,
                purpose="event_registration")
    args.update(kw)
    return build_fix_bundle(fest_form(), report or hand_built_report(), org or sample_org(), **args)


def _assert_golden_bundle(bundle: FixBundle) -> None:
    by_id = {c.field_id: c for c in bundle.corrected_form.changes if c.field_id}
    added = {c.after_label: c for c in bundle.corrected_form.changes if c.kind == FieldChangeKind.add}
    assert by_id["f6"].kind == FieldChangeKind.remove  # Aadhaar
    assert by_id["f4"].kind == FieldChangeKind.replace and by_id["f4"].after_label == "Are you 18 or older?"
    assert {A.GUARDIAN_NAME.label, A.GUARDIAN_CONTACT.label, A.GUARDIAN_CONSENT.label} <= set(added)
    assert added[A.GUARDIAN_CONSENT.label].prechecked is False
    assert "privacy@fest.example.org" in added[A.CONTACT_BLOCK.label].after_help_text
    assert "31 March 2027" in added[A.DELETION_BLOCK.label].after_help_text
    assert NOTICE_URL in added[A.NOTICE_BLOCK.label].after_help_text
    for doc in (bundle.notice_en, bundle.notice_hi):
        for label in KEPT_LABELS:
            assert label in doc.plain_text, (doc.lang, label)
        assert "Aadhaar" not in doc.plain_text
    assert bundle.rule3_coverage.missing == []
    assert bundle.notice_version_hash == notice_version_hash(bundle.notice_en, bundle.notice_hi)
    assert bundle.disclaimer == "DPDP Lens is a compliance aid, not legal advice."
    assert WITHDRAW_URL in bundle.google_form_description
    assert bundle.html_snippet.startswith("<section")


def test_bundle_from_hand_built_report():
    bundle = _bundle()
    _assert_golden_bundle(bundle)
    # Placeholders that have values are filled; the unknown purpose stays visible on purpose.
    text = " ".join(c.after_help_text or "" for c in bundle.corrected_form.changes)
    for placeholder in (A.NOTICE_LINK_PLACEHOLDER, A.CONTACT_PLACEHOLDER, A.DELETION_DATE_PLACEHOLDER,
                        A.RESPONSE_DAYS_PLACEHOLDER):
        assert placeholder not in text
    assert A.PURPOSE_PLACEHOLDER in text
    assert bundle.notice_en.missing_slots == ["data_items.f3.purpose"]


def test_bundle_is_deterministic_and_purpose_text_flows_everywhere():
    assert _bundle().model_dump() == _bundle().model_dump()
    bundle = _bundle(field_purposes={"f3": "To send schedule changes by SMS."})
    phone = next(c for c in bundle.corrected_form.changes if c.field_id == "f3")
    assert phone.after_help_text == "Why we ask: To send schedule changes by SMS."
    assert "To send schedule changes by SMS." in bundle.notice_en.plain_text
    assert bundle.notice_en.missing_slots == []
    assert bundle.notice_hi.review_translation_slots == ["data_items.f3.purpose"]
    assert bundle.notice_version_hash != _bundle().notice_version_hash


def test_bundle_without_contact_email():
    bundle = _bundle(org=sample_org(contact_email="", contact_phone="", contact_name=""))
    assert "contact_email" in bundle.notice_en.missing_slots
    assert "contact_email" in bundle.notice_hi.missing_slots
    contact = next(c for c in bundle.corrected_form.changes if c.after_label == A.CONTACT_BLOCK.label)
    assert A.CONTACT_PLACEHOLDER in contact.after_help_text  # left visible until the org adds it


def test_default_deletion_date_uses_retention():
    org = sample_org(default_retention_days=45)
    assert default_deletion_date(org, today=date(2026, 12, 20)) == date(2027, 2, 3)
    bundle = _bundle(org=org, deletion_date=None)
    assert bundle.notice_en.missing_slots == ["data_items.f3.purpose"]
    assert "When we delete your responses" in bundle.notice_en.plain_text


def test_golden_fixture_end_to_end_with_rules_engine():
    pipeline = pytest.importorskip("app.pipeline")
    pytest.importorskip("app.rules.engine")
    fx = load_fixture()
    _, report = pipeline.check_form_offline(
        fest_form(), fx["purpose"], fx["org_type"], fx["necessity_answers"], fx["context_answers"])
    bundle = build_fix_bundle(fest_form(), report, sample_org(), notice_url=NOTICE_URL, withdraw_url=WITHDRAW_URL,
                              request_url=REQUEST_URL, deletion_date=DELETION, purpose=fx["purpose"])
    _assert_golden_bundle(bundle)
    phone = next(c for c in bundle.corrected_form.changes if c.field_id == "f3")
    assert "R-FIELD-PURPOSE" in phone.rule_ids


def test_golden_fixture_end_to_end_with_ruleset_and_field_purpose():
    pipeline = pytest.importorskip("app.pipeline")
    loader = pytest.importorskip("app.rules.loader")
    fx = load_fixture()
    purposes = {"f3": "To text you about schedule changes on the event day."}
    _, report = pipeline.check_form_offline(
        fest_form(), fx["purpose"], fx["org_type"], fx["necessity_answers"], fx["context_answers"], purposes)
    bundle = build_fix_bundle(fest_form(), report, sample_org(), notice_url=NOTICE_URL, withdraw_url=WITHDRAW_URL,
                              request_url=REQUEST_URL, deletion_date=DELETION, field_purposes=purposes,
                              purpose=fx["purpose"], ruleset=loader.load_ruleset())
    _assert_golden_bundle(bundle)
    assert purposes["f3"] in bundle.notice_en.plain_text and purposes["f3"] in bundle.notice_hi.plain_text
    assert bundle.notice_en.missing_slots == []
