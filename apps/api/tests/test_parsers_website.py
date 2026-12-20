"""Website form extraction (saved SYNTHETIC pages) and the Playwright crawler (local http.server)."""

from __future__ import annotations

import shutil
import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
import pytest

from app.core.config import Settings
from app.parsers import website
from app.parsers.errors import FetchFailed, NoFormsFound
from app.parsers.html_forms import extract_forms_from_html, privacy_links
from app.parsers.website import crawl_site
from app.schemas.form import InputType, SourceType
from app.security.ssrf import FetchResult, UnsafeURLError

FIX = Path(__file__).parent / "fixtures" / "parsers"
PAGE = "https://sample.example/contact"


def _forms(name: str) -> list:
    return extract_forms_from_html((FIX / name).read_text(encoding="utf-8"), PAGE)


def test_contact_form_labels_types_and_noise() -> None:
    [form] = _forms("site_contact_en.html")
    assert form.source_type == SourceType.website and form.source_url == PAGE
    assert form.title == "Book a free demo class"
    got = {f.label: f for f in form.fields}
    assert list(got) == [
        "Full name", "Email address", "Mobile number", "City", "School / college name", "Parent name", "Birthday",
        "Course", "Preferred batch", "How did you hear about us?", "Message",
        "I agree to the privacy policy and to be contacted by phone.", "Send me offers and updates"]
    # label precedence: <label for> (star stripped -> required), wrapping label, aria-label,
    # aria-labelledby, placeholder, name
    assert got["Full name"].required and got["Full name"].input_type == InputType.short_text
    assert got["Email address"].input_type == InputType.email
    assert got["Email address"].help_text == "We will send the class link here."
    assert got["Mobile number"].input_type == InputType.phone and got["Mobile number"].help_text == "10-digit mobile"
    assert got["Birthday"].input_type == InputType.date  # autocomplete="bday"
    assert got["Course"].input_type == InputType.dropdown
    assert got["Course"].options == ["JEE Main", "NEET", "Foundation (Class 8-10)"]  # placeholder option dropped
    assert got["Preferred batch"].input_type == InputType.choice
    assert got["Preferred batch"].options == ["Morning", "Evening", "Weekend"]
    assert got["How did you hear about us?"].options == ["A friend", "Social media", "Newspaper advert"]
    assert got["Message"].input_type == InputType.long_text
    consent = got["I agree to the privacy policy and to be contacted by phone."]
    assert consent.is_consent_control and consent.prechecked and consent.input_type == InputType.checkbox
    assert not got["Send me offers and updates"].is_consent_control
    assert "Website" not in got and not any("csrf" in f.label.lower() for f in form.fields)  # honeypot/CSRF
    assert form.description_text == ("Fill in this form and our counsellor will call you within two working days.\n"
                                     "We use your details only to arrange the demo class. Read our privacy policy.")
    hrefs = [link.href for link in form.links]
    assert "https://sample.example/privacy-policy" in hrefs and "https://sample.example/grievance" in hrefs
    assert "mailto:dpo@sample-coaching.example" in hrefs and "https://sample.example/careers" not in hrefs
    assert [f.field_id for f in form.fields] == [f"f{i}" for i in range(1, 14)]


def test_hindi_form() -> None:
    [form] = _forms("site_admission_hi.html")
    assert form.title == "प्रवेश पंजीकरण फ़ॉर्म (नमूना)"
    assert "केवल प्रवेश प्रक्रिया के लिए" in form.description_text
    got = {f.label: f for f in form.fields}
    assert got["मोबाइल नंबर"].input_type == InputType.phone
    assert got["जन्म तिथि"].input_type == InputType.date
    assert got["लिंग"].options == ["पुरुष", "महिला", "अन्य"]  # role=radiogroup aria-label
    assert got["फ़ोटो अपलोड करें"].input_type == InputType.file_upload
    consent = got["मैं गोपनीयता सूचना पढ़कर अपनी सहमति देता/देती हूँ।"]
    assert consent.is_consent_control and not consent.prechecked and consent.required
    assert {link.text for link in form.links} >= {"गोपनीयता नीति", "शिकायत अधिकारी", "संपर्क करें"}


def test_multiple_forms_search_skipped_radio_group_by_name() -> None:
    forms = _forms("site_multi_forms.html")
    assert [f.title for f in forms] == ["Hackathon registration", "Stay in touch"]  # search + empty form skipped
    reg = {f.label: f for f in forms[0].fields}
    assert reg["Year of study"].options == ["1st year", "2nd year", "3rd year"]  # one field per radio name
    assert reg["Year of study"].input_type == InputType.choice
    terms = reg["I accept the terms and conditions"]
    assert terms.is_consent_control and terms.prechecked
    assert "Leave this blank" not in reg  # honeypot (tabindex=-1 + autocomplete=off / bot_field)
    assert forms[1].fields[0].input_type == InputType.email
    assert "https://sample-fest.example/contact-us" in [link.href for link in forms[0].links]


def test_loose_controls_without_form_tag() -> None:
    [form] = _forms("site_loose_controls.html")
    assert form.title == "Request an appointment"
    assert [f.label for f in form.fields] == ["Patient name", "Phone", "Symptoms"]
    assert form.description_text == "Your details are shared only with the doctor."


def test_no_user_facing_fields_means_no_form() -> None:
    html = "<form><input type=hidden name=csrf value=1><input type=submit value=Go></form>"
    assert extract_forms_from_html(html, PAGE) == []
    assert extract_forms_from_html("", PAGE) == []


def test_privacy_links_helper() -> None:
    links = privacy_links((FIX / "site_admission_hi.html").read_text(encoding="utf-8"), "https://s.example/hi/")
    assert [link.href for link in links] == ["https://s.example/hi/gopniyata", "https://s.example/hi/shikayat",
                                             "https://s.example/hi/sampark"]


# --------------------------------------------------------------------------- route guard
async def test_guard_blocks_heavy_and_private(monkeypatch: pytest.MonkeyPatch) -> None:
    async def dns(host: str) -> list[str]:
        if host == "rebind.example":
            raise UnsafeURLError("private")
        return ["93.184.215.14"]

    monkeypatch.setattr(website, "resolve_and_check", dns)
    guard = website._Guard("https://site.example")
    assert await guard.allowed("https://site.example/page", "document", True)
    assert not await guard.allowed("https://site.example/logo.png", "image", False)
    assert not await guard.allowed("https://site.example/font.woff2", "font", False)
    assert not await guard.allowed("https://other.example/", "document", True)
    assert not await guard.allowed("http://127.0.0.1/x.js", "script", False)
    assert not await guard.allowed("https://rebind.example/x.js", "script", False)
    assert await guard.allowed("https://cdn.example/x.js", "script", False)


# --------------------------------------------------------------------------- crawler (local server)
class _Recorder(SimpleHTTPRequestHandler):
    requested: list[str] = []

    def log_message(self, fmt: str, *args: object) -> None:
        self.requested.append(self.path)


SITE = {
    "index.html": """<html><head><title>Sample Club (sample)</title></head><body><h1>Sample Club</h1>
        <img src="/logo.png"><a href="/contact.html">Contact</a> <a href="/about.html">About</a>
        <a href="/private/secret.html">Members</a> <a href="https://external.example/">Partner</a>
        <a href="/files/brochure.pdf">Brochure</a> <a href="/deep1.html">Archive</a> <a href="/logout">Log out</a>
        <h3>Newsletter</h3><form><input type=email name=nl placeholder="Your email"></form>
        <a href="/privacy.html">Privacy notice</a></body></html>""",
    "about.html": """<html><body><a href="/contact.html">Contact</a><h3>Newsletter</h3>
        <form><input type=email name=nl placeholder="Your email"></form><a href="/privacy.html">Privacy notice</a>
        </body></html>""",
    "privacy.html": "<html><body><h1>Privacy notice (sample)</h1></body></html>",
    "deep1.html": '<html><body><a href="/deep2.html">older</a></body></html>',
    "deep2.html": '<html><body><a href="/deep3.html">oldest</a></body></html>',
    "deep3.html": '<html><body><h2>Deep form</h2><form><input name="too_deep" aria-label="Too deep"></form></body></html>',
    "private/secret.html": '<html><body><form><input name="secret" aria-label="Secret"></form></body></html>',
    "noform.html": "<html><body><p>Nothing to fill in here.</p></body></html>",
    "robots.txt": "User-agent: *\nDisallow: /private/\n",
}


@pytest.fixture
def local_site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, list[str]]]:
    for name, body in SITE.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(body, encoding="utf-8")
    shutil.copy(FIX / "site_contact_en.html", tmp_path / "contact.html")
    _Recorder.requested = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Recorder, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    real_validate = website.validate_url

    # TEST-ONLY relaxations so the crawler may reach 127.0.0.1:<random port>. Production code has no flag.
    def validate(url: str) -> str:
        p = urlsplit(url)
        if p.scheme == "http" and p.hostname == "127.0.0.1":
            return urlunsplit((p.scheme, p.netloc, p.path or "/", p.query, ""))
        return real_validate(url)

    async def resolve(host: str) -> list[str]:
        if host == "127.0.0.1":
            return [host]
        raise UnsafeURLError("no network in tests")

    async def fetch(url: str, **kwargs: object) -> FetchResult:
        async with httpx.AsyncClient(trust_env=False) as client:
            r = await client.get(url)
        return FetchResult(url=url, final_url=url, status=r.status_code, headers=dict(r.headers),
                           content=r.content, text=r.text)

    s = Settings(ssrf_trust_proxy=False)
    monkeypatch.setattr(website, "get_settings", lambda: s)
    monkeypatch.setattr(website, "validate_url", validate)
    monkeypatch.setattr(website, "resolve_and_check", resolve)
    monkeypatch.setattr(website, "safe_fetch", fetch)
    monkeypatch.setattr(website, "playwright_request_allowed",
                        lambda url, origin_, **kw: url.startswith(origin_ + "/") or url == origin_)
    yield origin, _Recorder.requested
    server.shutdown()


@pytest.mark.browser
async def test_crawl_same_origin_bfs(local_site: tuple[str, list[str]]) -> None:
    origin, requested = local_site
    result = await crawl_site(origin + "/index.html", max_depth=2, max_pages=25)
    titles = sorted(f.title for f in result.forms)
    assert titles == ["Book a free demo class", "Newsletter"]  # newsletter on 2 pages -> deduped
    assert 6 <= result.pages_visited <= 25
    assert any("private/secret.html" in s and "robots.txt" in s for s in result.skipped)
    hrefs = {link.href for link in result.privacy_links}
    assert origin + "/privacy-policy" in hrefs and origin + "/privacy.html" in hrefs
    paths = set(requested)
    assert {"/robots.txt", "/contact.html", "/about.html", "/deep1.html", "/deep2.html"} <= paths
    for never in ("/private/secret.html", "/deep3.html", "/logo.png", "/files/brochure.pdf", "/logout"):
        assert not any(p.startswith(never) for p in paths), never
    contact = next(f for f in result.forms if f.title == "Book a free demo class")
    assert contact.source_url == origin + "/contact.html" and len(contact.fields) == 13


@pytest.mark.browser
async def test_crawl_page_cap_and_no_forms(local_site: tuple[str, list[str]]) -> None:
    origin, _ = local_site
    capped = await crawl_site(origin + "/index.html", max_depth=2, max_pages=2)
    assert capped.pages_visited == 2
    with pytest.raises(NoFormsFound) as err:
        await crawl_site(origin + "/noform.html", max_depth=0)
    assert "couldn't find any forms" in err.value.user_message


async def test_crawl_rejects_unsafe_start_url() -> None:
    for url in ("http://127.0.0.1/", "file:///etc/passwd", "http://localhost:8080/"):
        with pytest.raises(FetchFailed):
            await crawl_site(url)
