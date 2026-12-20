"""Tests for app.fix.exports (Google Form description, HTML snippet, PDF). Sample data only."""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from test_fix_support import (
    DELETION,
    NOTICE_URL,
    REQUEST_URL,
    WITHDRAW_URL,
    fest_form,
    hand_built_report,
    sample_org,
)

from app.fix.exports import (
    DISCLAIMER,
    FONT_FACES,
    FONTS_DIR,
    google_form_description,
    html_snippet,
    notice_pdf,
    pdf_document_html,
)
from app.fix.notice_builder import build_notice_slots, render_notice

DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _notices(org=None, field_purposes=None):
    slots = build_notice_slots(
        fest_form(), hand_built_report(), org or sample_org(), notice_url=NOTICE_URL, withdraw_url=WITHDRAW_URL,
        request_url=REQUEST_URL, deletion_date=DELETION, field_purposes=field_purposes or {},
        purpose="event_registration")
    return render_notice(slots, "en"), render_notice(slots, "hi")


def test_google_form_description():
    en, _ = _notices()
    text = google_form_description(en, NOTICE_URL)
    assert text.startswith("We collect the details below only for this purpose: Event registration")
    for label in ("Full name", "Email address", "Phone number", "Are you 18 or older?", "College / School name"):
        assert f"- {label}" in text
    assert "Aadhaar" not in text and "Date of birth" not in text
    assert WITHDRAW_URL in text and REQUEST_URL in text
    assert "privacy@fest.example.org" in text and "31 March 2027" in text
    assert text.rstrip().endswith(f"Full privacy notice (English and Hindi): {NOTICE_URL}")
    assert DISCLAIMER not in text  # goes on the organisation's own form: no DPDP Lens disclaimer
    assert "<" not in text and "**" not in text and "](" not in text  # plain text only
    assert len(text) < 2500


def test_google_form_description_without_valid_link():
    en, _ = _notices()
    text = google_form_description(en, "javascript:alert(1)")
    assert "javascript" not in text and "Full privacy notice" not in text


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.langs: list[str] = []
        self.attr_names: set[str] = set()

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attr_names |= {k for k, _ in attrs}
        self.langs += [v for k, v in attrs if k == "lang" and v]


def test_html_snippet_self_contained_both_languages():
    injection = "<script>alert(1)</script> Club"
    en, hi = _notices(org=sample_org(name=injection))
    snippet = html_snippet(en, hi, NOTICE_URL)
    parsed = _Tags()
    parsed.feed(snippet)
    assert snippet.startswith("<section") and snippet.endswith("</section>")
    assert parsed.tags[0] == "section" and "script" not in parsed.tags and "style" not in parsed.tags
    assert set(parsed.tags) <= {"section", "div", "hr", "h1", "h2", "h3", "p", "ul", "ol", "li", "strong", "em", "a",
                                "br"}
    assert parsed.langs == ["en", "hi"]
    assert parsed.attr_names <= {"style", "lang", "href", "rel", "aria-label"}
    assert 'style="' in snippet and "font-family" in snippet
    assert "&lt;script&gt;" in snippet
    assert DISCLAIMER in snippet and DEVANAGARI.search(snippet)
    assert f'href="{NOTICE_URL}"' in snippet


def test_fonts_vendored_with_licences():
    assert len(FONT_FACES) == 8
    for _, filename, _, _ in FONT_FACES:
        data = (FONTS_DIR / filename).read_bytes()
        assert data[:4] == b"wOF2", filename
    for licence in ("OFL-Poppins.txt", "OFL-NotoSansDevanagari.txt"):
        assert "SIL Open Font License" in (FONTS_DIR / licence).read_text(encoding="utf-8")
    en, hi = _notices()
    document = pdf_document_html(en, hi, "<b>Title</b>")
    assert document.count("@font-face") == 8 and "data:font/woff2;base64," in document
    assert "<title>&lt;b&gt;Title&lt;/b&gt;</title>" in document
    assert "http://" not in document.split("<body>")[0]  # nothing fetched from the network


@pytest.mark.browser
async def test_notice_pdf_opens_and_has_both_languages():
    pdfium = pytest.importorskip("pypdfium2")
    en, hi = _notices()
    pdf = await notice_pdf(en, hi, title="TechnoFest notice (sample)")
    assert pdf[:5] == b"%PDF-"
    doc = pdfium.PdfDocument(pdf)
    try:
        assert len(doc) >= 1
        texts = [doc[i].get_textpage().get_text_range() for i in range(len(doc))]
    finally:
        doc.close()
    full = "\n".join(texts)
    assert "Privacy notice" in full and "What we collect" in full and "Full name" in full
    devanagari = set(DEVANAGARI.findall(full))
    assert len(devanagari) >= 10  # shaping may reorder glyphs; check characters, not words
    assert {"ह", "म", "क"} <= devanagari
    for page_text in texts:  # footer on every page
        assert "compliance aid, not legal advice" in page_text
