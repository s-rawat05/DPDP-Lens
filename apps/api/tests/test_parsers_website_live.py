"""LIVE crawl of public pages with forms (read-only; never submits a form).

Run explicitly:  SSRF_TRUST_PROXY=true .venv/bin/python -m pytest tests/test_parsers_website_live.py -m network
(SSRF_TRUST_PROXY=true only in the dev sandbox, where the internet is reached through HTTPS_PROXY.)
"""

from __future__ import annotations

import os

import pytest

from app.parsers.website import crawl_site
from app.schemas.form import InputType

pytestmark = [pytest.mark.network, pytest.mark.browser]


@pytest.fixture(autouse=True)
def _only_when_selected(request: pytest.FixtureRequest) -> None:
    expr = request.config.getoption("markexpr") or ""
    if "network" not in expr.replace("not network", "") and os.environ.get("RUN_NETWORK_TESTS") != "1":
        pytest.skip("live network test: run with -m network")


async def test_live_contact_style_form() -> None:
    # httpbin's sample order form: name, telephone, email, radio + checkbox groups, time, textarea.
    result = await crawl_site("https://httpbin.org/forms/post", max_depth=0, max_pages=1)
    assert result.pages_visited == 1
    [form] = result.forms
    types = {f.input_type for f in form.fields}
    assert {InputType.phone, InputType.email, InputType.choice, InputType.checkbox, InputType.long_text} <= types
    assert any("name" in f.label.lower() for f in form.fields)


async def test_live_small_crawl_finds_login_form() -> None:
    result = await crawl_site("https://quotes.toscrape.com/", max_depth=1, max_pages=4)
    assert 1 <= result.pages_visited <= 4
    labels = {f.label for form in result.forms for f in form.fields}
    assert {"Username", "Password"} <= labels
