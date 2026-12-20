"""Tests for app.classify.evidence.quote_in_form."""

from __future__ import annotations

import unicodedata

import pytest

from app.classify.evidence import normalise_text, quote_in_form
from app.schemas.form import FormField, FormLink, NormalisedForm, SourceType

FORM = NormalisedForm(
    source_type=SourceType.google_form,
    title="Café Fest – Registration",
    description_text="Your data will be deleted\n30 days after the fest.  Questions? Mail riya@example.org",
    fields=[FormField(field_id="f1", label="पिता का नाम", help_text="जानकारी हटा दी जाएगी।", options=["Quiz"])],
    links=[FormLink(text="Privacy Notice", href="https://example.org/privacy")],
)


@pytest.mark.parametrize("quote", [
    "Your data will be deleted 30 days after the fest.",  # newline in the form, space in the quote
    "your DATA will be deleted   30 days",  # case and spacing
    "Café Fest - Registration",  # en dash vs hyphen (punctuation is ignored)
    unicodedata.normalize("NFD", "Café Fest"),  # decomposed accent
    "पिता का नाम",
    "जानकारी हटा दी जाएगी",  # without the danda
    "जानकारी\u200d हटा दी जाएगी",  # zero-width joiner is ignored
    "privacy notice",  # link text is form text
    "Quiz",  # option text, exactly 4 characters
    "Questions? Mail riya@example.org",
])
def test_verbatim_quotes_pass(quote: str) -> None:
    assert quote_in_form(quote, FORM)


@pytest.mark.parametrize("quote", [
    None,
    "",
    "   ",
    "fe",  # too short
    "This form is fully DPDP compliant",  # fabricated
    "rivacy notice",  # must line up with whole words
    "data will be erased 30 days after the fest",  # paraphrase
    "https://example.org/privacy",  # hrefs are not visible form text
])
def test_fabricated_or_partial_quotes_fail(quote: str | None) -> None:
    assert not quote_in_form(quote, FORM)


def test_normalise_text_keeps_devanagari_marks() -> None:
    assert normalise_text("बच्चे, (कक्षा 6-12)!") == "बच्चे कक्षा 6 12"
    assert normalise_text("  Father’s   NAME ") == "father s name"
