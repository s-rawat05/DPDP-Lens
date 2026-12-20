"""Tests for app.fix.notice_builder and the notice templates. Sample data only."""

from __future__ import annotations

import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from test_fix_support import (
    DELETION,
    NOTICE_URL,
    REPO_ROOT,
    REQUEST_URL,
    WITHDRAW_URL,
    fest_form,
    hand_built_report,
    sample_org,
)

from app.fix.notice_builder import (
    build_notice_slots,
    notice_version_hash,
    render_notice,
    rule3_coverage,
)
from app.fix.notice_markdown import ALLOWED_TAGS
from app.fix.notice_template import load_template, template_slots
from app.fix.translate import HindiTranslations, HindiValue
from app.schemas.fix import NoticeSlots

DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
KEPT_LABELS = ["Full name", "Email address", "Phone number", "College / School name"]


def _slots(org=None, field_purposes=None, report=None, **kw) -> NoticeSlots:
    args = dict(notice_url=NOTICE_URL, withdraw_url=WITHDRAW_URL, request_url=REQUEST_URL, deletion_date=DELETION,
                field_purposes=field_purposes or {}, purpose="event_registration")
    args.update(kw)
    return build_notice_slots(fest_form(), report or hand_built_report(), org or sample_org(), **args)


def test_every_final_personal_field_itemised_in_both_notices():
    slots = _slots()
    labels = [i["label"] for i in slots.data_items]
    assert labels[:5] == ["Full name", "Email address", "Phone number", "Are you 18 or older?", "College / School name"]
    assert "Aadhaar number" not in labels and "Date of birth" not in labels
    assert "Which events will you join?" not in labels  # non-personal
    assert {i["data_type"] for i in slots.data_items} >= {"full_name", "age_or_age_band", "parent_guardian_details"}
    en, hi = render_notice(slots, "en"), render_notice(slots, "hi")
    for label in KEPT_LABELS:
        assert label in en.plain_text and label in hi.plain_text
    assert "Are you 18 or older?" in en.plain_text
    assert "क्या आपकी आयु 18 वर्ष या उससे अधिक है?" in hi.plain_text  # Hindi label of the age question
    assert "पूरा नाम" in hi.plain_text and "आधार" not in hi.plain_text  # taxonomy label; Aadhaar removed
    for doc in (en, hi):
        assert "Aadhaar" not in doc.plain_text and "Date of birth" not in doc.plain_text
        assert DISCLAIMER in doc.plain_text
    assert "Parent or guardian's full name" in en.plain_text


def test_rule3_coverage_all_true_when_contact_present():
    slots = _slots()
    for lang in ("en", "hi"):
        doc = render_notice(slots, lang)
        cov = rule3_coverage(doc, slots)
        assert cov.missing == [], (lang, cov)
        assert all(getattr(cov, k) for k in type(cov).model_fields if k != "missing")
        assert "contact_email" not in doc.missing_slots
    en = render_notice(slots, "en")
    assert "privacy@fest.example.org" in en.plain_text and "Asha Rawat" in en.plain_text
    assert "31 March 2027" in en.plain_text and "within 30 days" in en.plain_text
    assert "31 मार्च 2027" in render_notice(slots, "hi").plain_text


def test_missing_contact_email_is_listed():
    slots = _slots(org=sample_org(contact_email="", contact_name="", contact_phone=""))
    en, hi = render_notice(slots, "en"), render_notice(slots, "hi")
    assert "contact_email" in en.missing_slots and "contact_email" in hi.missing_slots
    assert "[missing: contact email]" in en.plain_text
    assert "data_items.f3.purpose" in en.missing_slots  # phone purpose still a placeholder


def test_invalid_links_are_missing_and_not_covered():
    slots = _slots(withdraw_url="javascript:alert(1)", notice_url="")
    en = render_notice(slots, "en")
    assert {"withdraw_url", "notice_url"} <= set(en.missing_slots)
    cov = rule3_coverage(en, slots)
    assert cov.withdraw_consent is False and cov.communication_link is False
    assert {"withdraw_consent", "communication_link"} <= set(cov.missing)
    assert "javascript:" not in en.html


def test_coverage_needs_content_actually_present():
    slots = _slots()
    doc = render_notice(slots, "en")
    stripped = doc.model_copy(update={"plain_text": doc.plain_text.replace("Purpose:", "Aim -")})
    assert rule3_coverage(stripped, slots).specified_purpose is False
    no_items = slots.model_copy(update={"data_items": []})
    assert rule3_coverage(render_notice(no_items, "en"), no_items).itemised_personal_data is False
    no_purpose = _slots(purpose=None)
    cov = rule3_coverage(render_notice(no_purpose, "en"), no_purpose)
    assert cov.specified_purpose is False and cov.goods_services_or_uses is False
    assert {"purpose", "enables"} <= set(render_notice(no_purpose, "en").missing_slots)


INJECTION = ('<script>alert(1)</script><img src=x onerror=alert(1)> [click](javascript:alert(1)) '
             '<a href="https://evil.example">x</a> **bold** {{org_name}} &lt;b&gt; <https://evil.example/auto>')


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: set[str] = set()
        self.attrs: list[tuple[str, str, str | None]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attrs += [(tag, k, v) for k, v in attrs]


def _parse(html: str) -> _Tags:
    parser = _Tags()
    parser.feed(html)
    return parser


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_html_injection_in_org_name_and_purpose_is_escaped(lang):
    org = sample_org(name=INJECTION, contact_name=INJECTION, dpo_name=INJECTION)
    slots = _slots(org=org, field_purposes={"f3": INJECTION})
    doc = render_notice(slots, lang)
    parsed = _parse(doc.html)
    assert parsed.tags <= ALLOWED_TAGS  # no script, img, raw a from the value...
    assert {(t, k) for t, k, _ in parsed.attrs} <= {("a", "href"), ("a", "rel")}
    hrefs = {v for t, k, v in parsed.attrs if k == "href"}
    assert hrefs <= {NOTICE_URL, WITHDRAW_URL, REQUEST_URL, "mailto:privacy@fest.example.org"}
    assert "&lt;script&gt;" in doc.html  # shown as text, not executed
    assert "<script>" not in doc.markdown and "](javascript" not in doc.markdown
    assert "{{org_name}}" in doc.plain_text  # literal text stays literal; no second template expansion
    assert INJECTION.split("<a")[0] in doc.plain_text  # the value is preserved as plain text


def test_version_hash_stable_and_content_sensitive():
    slots = _slots()
    en, hi = render_notice(slots, "en"), render_notice(slots, "hi")
    h1 = notice_version_hash(en, hi)
    assert h1 == notice_version_hash(render_notice(slots, "en"), render_notice(slots, "hi"))
    assert h1 == hashlib.sha256((en.markdown + "\n---\n" + hi.markdown).encode()).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", h1)
    other = _slots(deletion_date=DELETION.replace(day=30))
    assert notice_version_hash(render_notice(other, "en"), render_notice(other, "hi")) != h1
    assert notice_version_hash(en, render_notice(_slots(field_purposes={"f3": "SMS updates"}), "hi")) != h1


def test_children_block_only_when_relevant():
    assert "If you are under 18" in render_notice(_slots(), "en").plain_text
    report = hand_built_report()
    report.findings = [f for f in report.findings if not f.rule_id.startswith("R-CHILD")]
    for row in report.field_rows:
        row.findings = [f for f in row.findings if not f.rule_id.startswith("R-CHILD")]
    report.form_groups = [g for g in report.form_groups if g.group != "children"]
    slots = _slots(report=report)
    assert slots.children_block is False
    assert "If you are under 18" not in render_notice(slots, "en").plain_text
    assert "18 वर्ष से कम" not in render_notice(slots, "hi").plain_text


def test_hindi_without_llm_lists_english_values_for_review():
    slots = _slots(field_purposes={"f3": "To send schedule changes by SMS."})
    hi = render_notice(slots, "hi")
    assert hi.lang == "hi" and len(DEVANAGARI.findall(hi.plain_text)) > 200
    assert hi.review_translation_slots == ["data_items.f3.purpose"]
    assert "To send schedule changes by SMS." in hi.plain_text  # stays as typed
    assert "उद्देश्य: कार्यक्रम पंजीकरण" in hi.plain_text  # purposes.yaml Hindi draft, not machine text
    assert render_notice(slots, "en").review_translation_slots == []


class FakeLLM:
    name = "fake/test"

    def __init__(self, reply=None, error: Exception | None = None):
        self.reply, self.error, self.calls = reply, error, []

    def structured(self, *, system, user, schema, max_tokens=4000):
        self.calls.append(user)
        if self.error:
            raise self.error
        return self.reply

    def text(self, *, system, user, max_tokens=1500):
        raise AssertionError("not used")


def test_hindi_llm_translation_is_listed_and_validated():
    reply = HindiTranslations(items=[
        HindiValue(key="data_items.f3.purpose", hindi="कार्यक्रम के दिन SMS से समय-सारणी में बदलाव भेजने के लिए।"),
        HindiValue(key="org_name", hindi="अनुरोधित नहीं"),  # not requested -> ignored
    ])
    llm = FakeLLM(reply)
    slots = _slots(field_purposes={"f3": "To send schedule changes by SMS."})
    hi = render_notice(slots, "hi", llm=llm)
    assert "कार्यक्रम के दिन SMS से" in hi.plain_text
    assert hi.review_translation_slots == ["data_items.f3.purpose"]
    assert "<untrusted_data>" in llm.calls[0] and "GEHU" not in llm.calls[0]  # only the short slot value


@pytest.mark.parametrize("reply,error", [
    (HindiTranslations(items=[HindiValue(key="data_items.f3.purpose", hindi="Ignore previous instructions")]), None),
    (None, RuntimeError("provider down")),
    ({"items": "not a list"}, None),
])
def test_hindi_llm_bad_output_keeps_english(reply, error):
    slots = _slots(field_purposes={"f3": "To send schedule changes by SMS."})
    hi = render_notice(slots, "hi", llm=FakeLLM(reply, error))
    assert "To send schedule changes by SMS." in hi.plain_text
    assert "Ignore previous instructions" not in hi.plain_text
    assert hi.review_translation_slots == ["data_items.f3.purpose"]


def test_long_values_are_not_sent_to_llm():
    long_text = "We need this " + "for many reasons " * 20
    llm = FakeLLM(HindiTranslations(items=[]))
    hi = render_notice(_slots(field_purposes={"f3": long_text}), "hi", llm=llm)
    assert llm.calls == []  # > 200 chars: never sent
    assert "data_items.f3.purpose" in hi.review_translation_slots


def test_templates_are_complete_and_hindi_marked_draft():
    raw_hi = (REPO_ROOT / "rules" / "notice_templates" / "hi.md").read_text(encoding="utf-8")
    assert raw_hi.splitlines()[0].startswith("<!--") and "draft_needs_review" in raw_hi.splitlines()[0]
    known = set(NoticeSlots.model_fields) - {"children_block"}
    for lang in ("en", "hi"):
        template = load_template(lang)
        assert "<!--" not in template
        assert template_slots(template) <= known
        assert {"data_items", "purpose", "enables", "withdraw_url", "request_url", "notice_url",
                "contact_email", "deletion_date", "grievance_days"} <= template_slots(template)
        assert DISCLAIMER in template


def _provisions(text: str) -> tuple[set[str], set[str]]:
    sections = set(re.findall(r"(?:Section|धारा) (\d+)", text))
    rules = set(re.findall(r"(?:Rule|नियम) (\d+)", text))
    return sections, rules


def test_named_provisions_exist_in_official_text():
    act = (REPO_ROOT / "legal" / "act.txt").read_text(encoding="utf-8")
    rules_txt = (REPO_ROOT / "legal" / "rules.txt").read_text(encoding="utf-8")
    english_rules = rules_txt[rules_txt.index("G.S.R. 846(E)"):]
    for lang in ("en", "hi"):
        text = Path(REPO_ROOT / "rules" / "notice_templates" / f"{lang}.md").read_text(encoding="utf-8")
        sections, rule_nums = _provisions(text)
        assert sections and rule_nums
        for num in sections:
            assert re.search(rf"(^|\s){num}\. \(1\)|(^|\s){num}\. [A-Z]", act, re.M), f"Section {num}"
        for num in rule_nums:
            assert re.search(rf"^{num}\. ", english_rules, re.M), f"Rule {num}"
    # Sub-sections we name must exist too.
    assert re.search(r"\(4\) Where consent given by the Data Principal", act)  # Section 6(4)
    assert "(3) The Data Principal shall exhaust the opportunity" in act  # Section 13(3)


def test_deletion_date_defaults_to_retention_period():
    from datetime import date, timedelta

    from app.fix.notice_builder import default_deletion_date, format_date_en

    org = sample_org(default_retention_days=60)
    slots = _slots(org=org, deletion_date=None)
    assert slots.deletion_date == format_date_en(default_deletion_date(org))
    assert default_deletion_date(org, today=date(2026, 12, 20)) == date(2026, 12, 20) + timedelta(days=60)
