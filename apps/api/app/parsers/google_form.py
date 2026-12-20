"""Google Forms parser.

A public ``viewform`` page embeds the whole form structure as ``var FB_PUBLIC_LOAD_DATA_ = [...]``.
Layout (verified against real public forms, Dec 2026):

* ``data[1][0]`` description, ``data[1][1]`` items, ``data[1][8]`` title, ``data[3]`` file name,
  ``data[1][10][6]`` email collection (1 = off, 2 = verified, 3 = responder input),
  ``data[1][24][1]`` description as HTML.
* item = ``[item_id, title, help_text, type, entries, ..., [None, title_html], [None, help_html]]``;
  entry = ``[entry_id, options, required(0/1), grid_row_or_scale_labels, validation, ...]``;
  option = ``[text, ..., is_other(0/1)]``; validation ``[[2, 102]]`` = email, ``[[1, ..]]`` = number.
* item types seen: 0 short answer, 1 paragraph, 2 multiple choice, 3 dropdown, 4 checkboxes,
  5 linear scale, 6 title + description, 7 grid, 8 section, 9 date, 10 time, 11 image,
  13 file upload, 18 rating. 12 (video) is from public documentation, not seen live.

We only read the structure; we never submit or read responses.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app.parsers._text import (
    clean,
    dedupe_links,
    looks_like_consent,
    one_line,
    refine_text_type,
    urls_in,
)
from app.parsers.errors import FetchFailed, FormClosed, FormNeedsSignIn, NotAGoogleForm
from app.schemas.form import FormField, FormLink, FormSection, InputType, NormalisedForm, SourceType
from app.security.ssrf import FetchError, safe_fetch

GOOGLE_TYPES: dict[int, InputType] = {
    0: InputType.short_text, 1: InputType.long_text, 2: InputType.choice, 3: InputType.dropdown,
    4: InputType.checkbox, 5: InputType.scale, 7: InputType.grid, 9: InputType.date,
    10: InputType.other, 13: InputType.file_upload, 18: InputType.scale,
}
SECTION_TYPES = {6, 8}
IGNORED_TYPES = {11, 12}  # image, video
EMAIL_FIELD_LABEL = "Email address (collected by Google Forms)"

_FORM_PATH = re.compile(r"^/(?:a/[^/]+/)?forms/d/(e/)?([A-Za-z0-9_-]{10,})(?:/[A-Za-z]*)?/?$")
_SHORT_PATH = re.compile(r"^/[A-Za-z0-9_-]{4,}/?$")


def _host(url: str) -> str:
    try:
        return (urlsplit(url.strip()).hostname or "").lower()
    except ValueError:
        return ""


def is_google_form_url(url: str) -> bool:
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    if parts.scheme.lower() not in ("http", "https"):
        return False
    host = (parts.hostname or "").lower()
    if host == "forms.gle":
        return bool(_SHORT_PATH.match(parts.path))
    return host == "docs.google.com" and bool(_FORM_PATH.match(parts.path))


def viewform_url(url: str) -> str:
    """Canonical URL to fetch: ``/edit`` and friends -> ``/viewform``; query (e.g. prefills) dropped."""
    parts = urlsplit(url.strip())
    if (parts.hostname or "").lower() == "forms.gle":
        return f"https://forms.gle/{parts.path.strip('/')}"
    m = _FORM_PATH.match(parts.path)
    if not m:
        raise NotAGoogleForm()
    prefix = "e/" if m.group(1) else ""
    return f"https://docs.google.com/forms/d/{prefix}{m.group(2)}/viewform"


# --------------------------------------------------------------------------- JSON helpers
def _at(seq: Any, idx: int) -> Any:
    return seq[idx] if isinstance(seq, list) and -len(seq) <= idx < len(seq) else None


def _s(value: Any) -> str:
    return clean(value) if isinstance(value, str) else ""


def extract_fb_data(html: str) -> list[Any] | None:
    idx = html.find("FB_PUBLIC_LOAD_DATA_")
    if idx < 0:
        return None
    start = html.find("[", idx)
    if start < 0 or "=" not in html[idx:start]:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(html, start)
    except ValueError:
        return None
    return data if isinstance(data, list) and isinstance(_at(data, 1), list) else None


def _raise_for_page(html: str, url: str | None) -> None:
    low = html.lower()
    path = urlsplit(url).path if url else ""
    if path.endswith("/closedform") or "no longer accepting responses" in low:
        raise FormClosed()
    if (_host(url or "") == "accounts.google.com" or "servicelogin" in low
            or "you must sign in" in low or "accounts.google.com/v3/signin" in low):
        raise FormNeedsSignIn()
    raise NotAGoogleForm()


def _links_from_html(snippet: Any) -> list[FormLink]:
    if not isinstance(snippet, str) or "<a" not in snippet:
        return []
    soup = BeautifulSoup(snippet, "lxml")
    out = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.lower().startswith(("http://", "https://", "mailto:")):
            out.append(FormLink(text=one_line(a.get_text(" ")) or href, href=href))
    return out


def _options(entry: Any) -> list[str]:
    out: list[str] = []
    for opt in _at(entry, 1) or []:
        text = _s(_at(opt, 0))
        if not text and _at(opt, 4) == 1:
            text = "Other"
        if text:
            out.append(text)
    return out


def _field_from_item(item: list[Any], gtype: int) -> FormField:
    label = _s(_at(item, 1)) or "Untitled question"
    help_text = _s(_at(item, 2))
    entries = [e for e in (_at(item, 4) or []) if isinstance(e, list)]
    first = entries[0] if entries else []
    required = any(_at(e, 2) == 1 for e in entries)
    input_type = GOOGLE_TYPES.get(gtype, InputType.other)
    options: list[str] = []
    if gtype in (2, 3, 4, 5, 18, 7):
        options = _options(first)
    if gtype == 7:
        rows = [_s(_at(_at(e, 3), 0)) for e in entries]
        rows = [r for r in rows if r]
        if rows:
            help_text = clean(f"{help_text}\nRows: {'; '.join(rows)}")
    if gtype == 0:
        rule = _at(_at(first, 4), 0)
        if _at(rule, 0) == 2 and _at(rule, 1) == 102:
            input_type = InputType.email
        elif _at(rule, 0) == 1:
            input_type = InputType.number
        input_type = refine_text_type(label, input_type)
    consent = False
    if gtype == 4:
        consent = looks_like_consent(label, help_text, *options)
    elif gtype == 2:
        consent = looks_like_consent(*options) or (len(options) <= 2 and looks_like_consent(label))
    return FormField(field_id="", label=label, help_text=help_text, input_type=input_type,
                     required=required, options=options, is_consent_control=consent, prechecked=False)


def _collects_email(root: list[Any], html: str) -> bool:
    if _at(_at(root, 10), 6) in (2, 3):
        return True
    return 'aria-label="Your email"' in html or "Record my email address with my response" in html


def parse_google_form_html(html: str, url: str | None = None) -> NormalisedForm:
    """Build a NormalisedForm from a viewform page. Raises FormClosed / FormNeedsSignIn / NotAGoogleForm."""
    data = extract_fb_data(html or "")
    if data is None:
        _raise_for_page(html or "", url)
        raise NotAGoogleForm()  # pragma: no cover - _raise_for_page always raises
    root: list[Any] = data[1]
    title = _s(_at(root, 8)) or _s(_at(data, 3)) or "Untitled form"
    description = _s(_at(root, 0))
    fields: list[FormField] = []
    sections: list[FormSection] = []
    links: list[FormLink] = _links_from_html(_at(_at(root, 24), 1))
    texts: list[str] = [description]
    if _collects_email(root, html):
        fields.append(FormField(field_id="", label=EMAIL_FIELD_LABEL, input_type=InputType.email, required=True))
    for item in _at(root, 1) or []:
        if not isinstance(item, list) or not isinstance(_at(item, 3), int):
            continue
        gtype: int = item[3]
        links += _links_from_html(_at(_at(item, 11), 1)) + _links_from_html(_at(_at(item, 12), 1))
        if gtype in SECTION_TYPES:
            sec = FormSection(title=_s(_at(item, 1)), text=_s(_at(item, 2)))
            if sec.title or sec.text:
                sections.append(sec)
                texts += [sec.title, sec.text]
            continue
        if gtype in IGNORED_TYPES or not _at(item, 4):
            continue  # images/videos, or unknown items with nothing to answer
        field = _field_from_item(item, gtype)
        fields.append(field)
        texts += [field.label, field.help_text]
    for i, f in enumerate(fields):
        f.field_id, f.position = f"f{i + 1}", i
    for text in texts:
        links += [FormLink(text=u, href=u) for u in urls_in(text)]
    source_url = viewform_url(url) if url and is_google_form_url(url) else url
    return NormalisedForm(source_type=SourceType.google_form, source_url=source_url, title=title,
                          description_text=description, sections=sections, fields=fields,
                          links=dedupe_links(links)).with_hash()


async def fetch_google_form(url: str) -> NormalisedForm:
    """Fetch a public Google Form (viewform, /edit or forms.gle link) through safe_fetch and parse it."""
    if not is_google_form_url(url):
        raise NotAGoogleForm()
    try:
        res = await safe_fetch(viewform_url(url), stop_redirect=lambda u: _host(u) == "accounts.google.com")
    except FetchError as exc:
        raise FetchFailed(str(exc)) from exc
    if res.status in (301, 302, 303, 307, 308) or res.status in (401, 403):
        raise FormNeedsSignIn()
    final_host = _host(res.final_url)
    if final_host not in ("docs.google.com", "forms.gle"):
        raise NotAGoogleForm()
    if res.status == 404:
        raise NotAGoogleForm("We couldn't find a Google Form at this link. Check that the link is complete "
                             "and the form is published.")
    if res.status >= 400:
        raise FetchFailed(f"Google Forms didn't return this form right now (error {res.status}). "
                          "Please try again in a minute.")
    return parse_google_form_html(res.text, res.final_url)
