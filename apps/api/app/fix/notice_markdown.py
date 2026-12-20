"""Safe Markdown helpers for notices: escaping, links, rendering, sanitising and plain text.

Every slot value (org name, purpose text, LLM output...) is untrusted. Values are collapsed to
one line and backslash-escaped so they cannot form Markdown links, emphasis, headings or HTML.
Links are only built here, from validated http/https URLs or a validated email address.
The HTML is rendered by markdown-it-py (raw HTML disabled) and then cleaned by nh3.
"""

from __future__ import annotations

import html as html_lib
import re
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit

import nh3
from markdown_it import MarkdownIt

ALLOWED_TAGS = {"p", "h1", "h2", "h3", "ul", "ol", "li", "strong", "em", "a", "br"}
ALLOWED_ATTRIBUTES = {"a": {"href"}}
URL_SCHEMES = {"http", "https", "mailto"}

_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-!|<>&~=\"])")
_LEADING_ORDERED = re.compile(r"^(\d+)([.)])")
_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

_md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False}).disable(
    ["image", "html_inline", "html_block"]
)


def one_line(value: object) -> str:
    return " ".join(str(value or "").split())


def escape_md(value: object) -> str:
    """Escape a value for inline Markdown. The result renders as the literal text."""
    text = _MD_SPECIAL.sub(r"\\\1", one_line(value))
    return _LEADING_ORDERED.sub(r"\1\\\2", text)


def safe_url(url: str | None) -> str | None:
    """Return the URL if it is an absolute http(s) URL without spaces or control chars, else None."""
    url = (url or "").strip()
    if not url or len(url) > 2000 or any(c.isspace() or ord(c) < 32 for c in url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or "@" in parts.netloc:
        return None
    return url


def safe_email(email: str | None) -> str | None:
    email = (email or "").strip()
    return email if len(email) <= 254 and _EMAIL.match(email) else None


def _destination(url: str) -> str:
    # Percent-encode anything that could end or confuse an angle-bracket link destination.
    return quote(url, safe=":/?#[]@!$&'*+,;=%-._~")


def md_link(url: str, text: str | None = None) -> str:
    """Markdown link to a URL that has already passed safe_url()."""
    return f"[{escape_md(text if text is not None else url)}](<{_destination(url)}>)"


def md_mailto(email: str) -> str:
    """Markdown mailto link to an email that has already passed safe_email()."""
    return f"[{escape_md(email)}](<mailto:{_destination(email)}>)"


def normalised_href(url: str) -> str:
    """The href markdown-it produces for a destination (used to look links up in HTML)."""
    return html_lib.unescape(_md.normalizeLink(_destination(url)))


def render_html(markdown: str) -> str:
    raw = _md.render(markdown)
    return nh3.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, url_schemes=URL_SCHEMES)


def sanitise(html: str, styles: dict[str, str] | None = None) -> str:
    """Re-clean HTML with the notice allow-list, optionally adding fixed inline styles per tag."""
    extra = {tag: {"style": css} for tag, css in (styles or {}).items() if tag in ALLOWED_TAGS}
    return nh3.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, url_schemes=URL_SCHEMES,
                     set_tag_attribute_values=extra)


class _Collector(HTMLParser):
    """Turns sanitised notice HTML into blocks: (tag, text, hrefs)."""

    BLOCKS = {"p", "h1", "h2", "h3", "li"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str, list[str]]] = []
        self._tag: str | None = None
        self._buf: list[str] = []
        self._hrefs: list[str] = []
        self._href: str | None = None
        self._link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.BLOCKS:
            self._flush()
            self._tag = tag
        elif tag == "a":
            self._href = dict(attrs).get("href") or ""
            self._link_text = []
        elif tag == "br":
            self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            text = "".join(self._link_text).strip()
            href = self._href.removeprefix("mailto:")
            if href and href != text:
                self._buf.append(f" ({href})")
            self._hrefs.append(self._href)
            self._href = None
        elif tag in self.BLOCKS:
            self._flush()

    def handle_data(self, data: str) -> None:
        self._buf.append(data.replace("\n", " "))  # soft breaks; <br> adds a real newline
        if self._href is not None:
            self._link_text.append(data)

    def _flush(self) -> None:
        lines = ("".join(self._buf)).split("\n")
        text = "\n".join(" ".join(line.split()) for line in lines).strip()
        if text:
            self.blocks.append((self._tag or "p", text, list(self._hrefs)))
        self._buf, self._hrefs, self._tag = [], [], None

    def close(self) -> None:
        super().close()
        self._flush()


def html_blocks(html: str) -> list[tuple[str, str, list[str]]]:
    c = _Collector()
    c.feed(html)
    c.close()
    return c.blocks


def html_hrefs(html: str) -> list[str]:
    return [h for _, _, hrefs in html_blocks(html) for h in hrefs]


def html_to_text(html: str) -> str:
    lines: list[str] = []
    for tag, text, _ in html_blocks(html):
        if tag == "li":
            lines.append(f"- {text}")
            continue
        if lines and lines[-1] != "":
            lines.append("")
        lines.append(text)
        lines.append("")
    return "\n".join(lines).strip() + "\n"
