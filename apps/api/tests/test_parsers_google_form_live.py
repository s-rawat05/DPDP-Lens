"""LIVE checks against real public Google Forms (read-only GET of the viewform page; never submits).

Run explicitly:  SSRF_TRUST_PROXY=true .venv/bin/python -m pytest tests/test_parsers_google_form_live.py -m network
(SSRF_TRUST_PROXY=true only inside the dev sandbox, whose internet access goes through HTTPS_PROXY.)
Third-party forms can change or disappear; a removed form is skipped, not failed.
"""

from __future__ import annotations

import os

import pytest

from app.parsers.errors import FormClosed, FormNeedsSignIn, NotAGoogleForm
from app.parsers.google_form import fetch_google_form
from app.schemas.form import InputType

pytestmark = pytest.mark.network


@pytest.fixture(autouse=True)
def _only_when_selected(request: pytest.FixtureRequest) -> None:
    expr = request.config.getoption("markexpr") or ""
    if "network" not in expr.replace("not network", "") and os.environ.get("RUN_NETWORK_TESTS") != "1":
        pytest.skip("live network test: run with -m network")


# Public forms found via web search (Dec 2026); type codes observed on them are listed in google_form.py.
LIVE_FORMS = [
    # student induction registration: responder-input email (mode 3), dropdowns, paragraph
    ("https://docs.google.com/forms/d/e/1FAIpQLSctEVXfoEZyVm7q6_m_FnrzifGtUhIpb5nR2NM6fjhTfKRBsg/viewform",
     {InputType.email, InputType.dropdown, InputType.long_text}),
    # webinar registration: multiple choice + checkboxes
    ("https://docs.google.com/forms/d/e/1FAIpQLSe5Jsl76w77kOdnsbexSBpynM4jsG7atPfHojo9-aHHD-iMxQ/viewform",
     {InputType.choice, InputType.checkbox}),
    # workshop feedback: grids
    ("https://docs.google.com/forms/d/e/1FAIpQLSdtdIF5CLnO2erAc41yLRoEvUMXyt3ZWUOVJ5LSqpwZEYF03A/viewform",
     {InputType.grid, InputType.long_text}),
    # workshop feedback: linear scale + rating (type 18) + grid
    ("https://docs.google.com/forms/d/e/1FAIpQLSe9o7HPouo-2G9h252kDVydR-6Yi7DUQ5RyNmNDt-45BqvPkw/viewform",
     {InputType.scale, InputType.grid}),
    # forms.gle short link -> internship registration (verified email, sections)
    ("https://forms.gle/nCYh6cgE1LXwv69R8", {InputType.email, InputType.choice}),
]


@pytest.mark.parametrize(("url", "types"), LIVE_FORMS)
async def test_live_public_form(url: str, types: set[InputType]) -> None:
    try:
        form = await fetch_google_form(url)
    except NotAGoogleForm as exc:
        pytest.skip(f"form no longer published: {exc.user_message}")
    except FormClosed:
        pytest.skip("form was closed by its owner")
    assert form.title and len(form.fields) >= 3
    assert all(f.label for f in form.fields)
    assert form.source_url and "/viewform" in form.source_url
    assert types <= {f.input_type for f in form.fields}
    assert form.structure_hash == form.compute_structure_hash()


async def test_live_closed_form() -> None:
    url = "https://docs.google.com/forms/d/e/1FAIpQLSc0AMwiR0eT5hl95eU5KQRhWCot5K2jRQdd0eXAvVdcOg0S1g/viewform"
    try:
        await fetch_google_form(url)
    except FormClosed:
        return
    pytest.skip("the owner re-opened this form")


async def test_live_form_needing_sign_in() -> None:
    # Has a file-upload question, so Google requires respondents to sign in.
    url = "https://docs.google.com/forms/d/1jyyNLShNexnB-0soq6P7gwMoQILV5ovVJQ6NqqM3QWA/edit"
    with pytest.raises(FormNeedsSignIn):
        await fetch_google_form(url)
