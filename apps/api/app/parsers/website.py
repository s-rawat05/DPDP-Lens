"""Website scanning: crawl same-origin pages with headless Chromium and extract every form.

Safety: every browser request passes a route guard (``playwright_request_allowed`` plus a DNS check
that refuses private addresses); images/media/fonts are blocked; robots.txt is respected; depth,
page count and per-page time are capped. We read page structure only and never submit forms.
"""

from __future__ import annotations

import asyncio
import os
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.parsers._text import dedupe_links
from app.parsers.errors import FetchFailed, NoFormsFound
from app.parsers.html_forms import extract_forms_from_html, privacy_links
from app.schemas.form import FormLink, NormalisedForm
from app.security.ssrf import (
    USER_AGENT,
    FetchError,
    playwright_request_allowed,
    resolve_and_check,
    safe_fetch,
    validate_url,
)

__all__ = ["SiteCrawlResult", "crawl_site", "extract_forms_from_html"]

PAGE_TIMEOUT_MS = 15_000
BLOCKED_RESOURCES = {"image", "media", "font"}
_SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|webp|svg|ico|zip|rar|7z|gz|tar|mp3|mp4|avi|mov|webm|docx?|xlsx?|"
                       r"pptx?|exe|dmg|apk|css|js|json|xml|rss|woff2?|ttf|csv)$", re.I)
_SKIP_PATH = re.compile(r"log-?out|sign-?out|wp-admin|/cart|add-to-cart|delete|unsubscribe", re.I)
_PRIORITY = re.compile(r"contact|regist|apply|admission|enquir|inquir|form|sign-?up|join|book|appointment|"
                       r"feedback|career|privacy|grievance|संपर्क|पंजीकरण|प्रवेश|आवेदन", re.I)
# Tag off-screen text inputs (a common honeypot trick) so the extractor skips them. Inputs hidden with
# display:none are NOT tagged: those are usually later steps of a multi-step form.
_TAG_OFFSCREEN_JS = """() => { for (const el of document.querySelectorAll('input,select,textarea')) {
  const t = (el.type || '').toLowerCase(); if (t === 'checkbox' || t === 'radio' || t === 'hidden') continue;
  const r = el.getBoundingClientRect();
  if ((r.width > 0 || r.height > 0) && (r.right <= 0 || r.bottom <= 0)) el.setAttribute('data-dpdp-hidden', '1');
} }"""


@dataclass
class SiteCrawlResult:
    forms: list[NormalisedForm]
    pages_visited: int
    privacy_links: list[FormLink]
    skipped: list[str] = field(default_factory=list)


def _origin(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, "", "", ""))


def _key(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path.rstrip("/") or "/", p.query, ""))


class _Guard:
    """Playwright route handler: same-origin pages, harmless subresources, never private addresses."""

    def __init__(self, origin: str) -> None:
        self.origin = origin
        self._hosts: dict[str, bool] = {}

    async def allowed(self, url: str, resource_type: str, is_navigation: bool) -> bool:
        if resource_type in BLOCKED_RESOURCES:
            return False
        if not playwright_request_allowed(url, self.origin, resource_type=resource_type,
                                          is_navigation=is_navigation):
            return False
        host = (urlsplit(url).hostname or "").lower()
        if host not in self._hosts:
            try:
                await resolve_and_check(host)
                self._hosts[host] = True
            except FetchError:
                self._hosts[host] = False
        return self._hosts[host]

    async def handle(self, route: Any, request: Any) -> None:
        try:
            ok = await self.allowed(request.url, request.resource_type, request.is_navigation_request())
        except Exception:  # noqa: BLE001 - a guard failure must fail closed
            ok = False
        if ok:
            await route.continue_()
        else:
            await route.abort("blockedbyclient")


async def _load_robots(origin: str) -> tuple[RobotFileParser | None, str | None]:
    """Parsed robots.txt, or (None, reason) when it could not be read (then only the start page is scanned)."""
    try:
        res = await safe_fetch(origin + "/robots.txt", max_bytes=500_000)
    except FetchError:
        return None, f"{origin}/robots.txt (could not be read, so only the first page was scanned)"
    rp = RobotFileParser()
    if res.status >= 500:
        return None, f"{origin}/robots.txt (server error, so only the first page was scanned)"
    rp.parse([] if res.status >= 400 else res.text.splitlines())
    return rp, None


def _links(html: str, base: str, origin: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    found: list[tuple[bool, str]] = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        try:
            url = validate_url(urljoin(base, href))
        except FetchError:
            continue
        path = urlsplit(url).path
        if _origin(url) != origin or _SKIP_EXT.search(path) or _SKIP_PATH.search(url):
            continue
        text = " ".join(a.get_text(" ").split())
        found.append((not (_PRIORITY.search(path) or _PRIORITY.search(text)), url))
    found.sort(key=lambda t: t[0])  # stable: priority links first, page order otherwise
    return [u for _, u in found]


def _launch_options(host: str, ips: list[str]) -> dict[str, Any]:
    opts: dict[str, Any] = {"headless": True}
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if get_settings().ssrf_trust_proxy and proxy:
        opts["proxy"] = {"server": proxy}
    elif ips and not re.fullmatch(r"[\d.]+|\[?[0-9a-f:]+\]?", host):
        # Pin the site's own hostname to the address we checked (DNS-rebinding defence for page loads).
        ip = f"[{ips[0]}]" if ":" in ips[0] else ips[0]
        opts["args"] = [f"--host-resolver-rules=MAP {host} {ip}"]
    return opts


async def crawl_site(url: str, *, max_depth: int | None = None, max_pages: int | None = None) -> SiteCrawlResult:
    """BFS over same-origin pages (depth/page caps from Settings); raises NoFormsFound / FetchFailed."""
    from playwright.async_api import Error as PlaywrightError
    from playwright.async_api import async_playwright

    s = get_settings()
    max_depth = s.crawl_max_depth if max_depth is None else max_depth
    max_pages = s.crawl_max_pages if max_pages is None else max_pages
    try:
        start = validate_url(url)
        host = urlsplit(start).hostname or ""
        ips = await resolve_and_check(host)
    except FetchError as exc:
        raise FetchFailed(str(exc)) from exc
    origin = _origin(start)
    robots, robots_note = await _load_robots(origin)
    skipped: list[str] = [robots_note] if robots_note else []
    if robots is None:
        max_depth = 0
    delay = min(float(robots.crawl_delay(USER_AGENT) or 0), 2.0) if robots else 0.0

    forms: dict[str, NormalisedForm] = {}
    links: list[FormLink] = []
    queue: deque[tuple[str, int]] = deque([(start, 0)])
    seen = {_key(start)}
    visited = 0
    robots_blocked = 0
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(**_launch_options(host, ips))
        try:
            context = await browser.new_context(user_agent=USER_AGENT, service_workers="block",
                                                accept_downloads=False)
            await context.route("**/*", _Guard(origin).handle)
            page = await context.new_page()
            page.set_default_timeout(PAGE_TIMEOUT_MS)
            while queue and visited < max_pages:
                current, depth = queue.popleft()
                if robots is not None and not robots.can_fetch(USER_AGENT, current):
                    skipped.append(f"{current} (blocked by robots.txt)")
                    robots_blocked += 1
                    continue
                if visited and delay:
                    await asyncio.sleep(delay)
                try:
                    resp = await page.goto(current, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                except PlaywrightError:
                    skipped.append(f"{current} (could not be loaded in time)")
                    continue
                visited += 1
                final = page.url
                if resp is None or resp.status >= 400 or "html" not in resp.headers.get("content-type", "html"):
                    skipped.append(f"{current} (not a readable web page)")
                    continue
                if _origin(final) != origin:
                    skipped.append(f"{current} (redirected to another website)")
                    continue
                try:
                    await page.wait_for_load_state("networkidle", timeout=3000)
                except PlaywrightError:
                    pass  # pages with long-polling never go idle; what we have is enough
                try:
                    await page.evaluate(_TAG_OFFSCREEN_JS)
                    html = await page.content()
                except PlaywrightError:
                    skipped.append(f"{current} (could not be read)")
                    continue
                for form in extract_forms_from_html(html, final):
                    forms.setdefault(form.structure_hash, form)
                links += privacy_links(html, final)
                if depth < max_depth:
                    for link in _links(html, final, origin):
                        if _key(link) not in seen:
                            seen.add(_key(link))
                            queue.append((link, depth + 1))
        finally:
            await browser.close()
    if not forms:
        if visited == 0 and robots_blocked:
            raise NoFormsFound("This website's robots.txt asks crawlers not to visit these pages, so we didn't "
                               "scan it. Upload a screenshot/PDF of the form instead.")
        raise NoFormsFound(f"We visited {visited} page(s) on this website but couldn't find any forms. If the "
                           "form is behind a login, upload a screenshot/PDF of it instead.")
    return SiteCrawlResult(forms=list(forms.values()), pages_visited=visited, privacy_links=dedupe_links(links),
                           skipped=skipped)
