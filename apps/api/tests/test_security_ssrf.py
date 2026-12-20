"""SSRF guard tests: blocklist, URL validation, DNS checks, redirect/size/time limits, pinning."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
import respx

from app.core.config import Settings
from app.security import ssrf
from app.security.ssrf import (
    USER_AGENT,
    FetchError,
    UnsafeURLError,
    is_ip_allowed,
    playwright_request_allowed,
    resolve_and_check,
    safe_fetch,
    validate_url,
)

BLOCKED_IPS = [
    "127.0.0.1", "127.255.255.254", "10.0.0.1", "10.255.255.255", "172.16.0.1", "172.31.255.255",
    "192.168.0.1", "192.168.255.255", "169.254.169.254", "169.254.0.1", "100.64.0.1", "100.127.255.254",
    "0.0.0.0",  # noqa: S104 - a blocklist entry, not a bind address
    "0.1.2.3", "224.0.0.1", "239.255.255.250", "240.0.0.1", "255.255.255.255", "192.0.0.8",
    "192.0.2.10", "198.18.0.1", "198.51.100.7", "203.0.113.9",
    "::", "::1", "fe80::1", "fe80::1%eth0", "fc00::1", "fd12:3456::1", "fd00:ec2::254", "fec0::1", "ff02::1",
    "::ffff:127.0.0.1", "::ffff:10.0.0.1", "::ffff:169.254.169.254", "::ffff:7f00:1", "::127.0.0.1",
    "64:ff9b::7f00:1", "64:ff9b::a00:1", "2002:7f00:1::1", "2002:c0a8:101::1", "2001::1", "2001:db8::1",
    "100::1", "not-an-ip", "", "1.2.3", "300.1.1.1",
]
ALLOWED_IPS = ["8.8.8.8", "1.1.1.1", "142.250.183.14", "104.16.0.1", "2606:4700:4700::1111",
               "2001:4860:4860::8888", "::ffff:8.8.8.8", "[2001:4860:4860::8888]"]


@pytest.mark.parametrize("ip", BLOCKED_IPS)
def test_blocked_ips(ip: str) -> None:
    assert is_ip_allowed(ip) is False


@pytest.mark.parametrize("ip", ALLOWED_IPS)
def test_public_ips_allowed(ip: str) -> None:
    assert is_ip_allowed(ip) is True


BLOCKED_URLS = [
    "file:///etc/passwd", "gopher://example.com/_x", "ftp://example.com/a", "javascript:alert(1)",
    "data:text/html,<b>x</b>", "ws://example.com/", "//example.com/", "example.com",
    "https://example.com:8080/", "http://example.com:22/", "https://example.com:0/", "http://example.com:99999/",
    "http://user:pass@example.com/", "http://user@example.com/", "https://example.com\\@evil.com/",
    "http://127.0.0.1/", "http://127.1/", "http://2130706433/", "http://0x7f000001/", "http://0x7f.0.0.1/",
    "http://0177.0.0.1/", "http://017700000001/", "http://0/", "http://10.1/", "http://169.254.169.254/latest",
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://[::ffff:a9fe:a9fe]/", "http://[fd00:ec2::254]/",
    "http://[fe80::1%25eth0]/", "http://100.64.0.1/", "http://localhost/", "http://LOCALHOST./",
    "http://foo.localhost/", "http://metadata.google.internal/", "http://printer.local/", "http://1.2.3.4.5/",
    "http://example.123/", "http://intranet/", "", "   ", "http://exa mple.com/", "http:///path",
    "https://" + "a" * 2100 + ".com/",
]


@pytest.mark.parametrize("url", BLOCKED_URLS)
def test_validate_url_rejects(url: str) -> None:
    with pytest.raises(UnsafeURLError) as err:
        validate_url(url)
    assert str(err.value) and "Traceback" not in str(err.value)


@pytest.mark.parametrize(("url", "expected"), [
    ("https://docs.google.com/forms/d/e/abc/viewform", "https://docs.google.com/forms/d/e/abc/viewform"),
    ("HTTPS://Example.COM:443/a?b=1#frag", "https://example.com/a?b=1"),
    ("http://example.com:80", "http://example.com/"),
    ("http://example.com:443/", "http://example.com:443/"),
    ("https://bücher.de/x", "https://xn--bcher-kva.de/x"),
    ("https://example.com./", "https://example.com/"),
    ("http://8.8.8.8/", "http://8.8.8.8/"),
    ("http://134744072/", "http://8.8.8.8/"),
    ("http://[2001:4860:4860::8888]/", "http://[2001:4860:4860::8888]/"),
])
def test_validate_url_normalises(url: str, expected: str) -> None:
    assert validate_url(url) == expected


# --------------------------------------------------------------------------- DNS
@pytest.fixture
def dns(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[str]]:
    table: dict[str, list[str]] = {}

    async def fake(host: str) -> list[str]:
        if host not in table:
            raise OSError("NXDOMAIN")
        return table[host]

    monkeypatch.setattr(ssrf, "_getaddrinfo", fake)
    return table


async def test_resolve_all_public(dns: dict[str, list[str]]) -> None:
    dns["ok.example"] = ["93.184.215.14", "93.184.215.14", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"]
    assert await resolve_and_check("ok.example") == ["93.184.215.14", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"]


async def test_resolve_any_private_blocks(dns: dict[str, list[str]]) -> None:
    dns["mixed.example"] = ["93.184.215.14", "10.0.0.7"]
    with pytest.raises(UnsafeURLError):
        await resolve_and_check("mixed.example")


async def test_resolve_failure_is_friendly(dns: dict[str, list[str]]) -> None:
    with pytest.raises(FetchError) as err:
        await resolve_and_check("missing.example")
    assert not isinstance(err.value, UnsafeURLError)
    assert "couldn't find" in str(err.value)


async def test_resolve_ip_literal() -> None:
    assert await resolve_and_check("8.8.8.8") == ["8.8.8.8"]
    with pytest.raises(UnsafeURLError):
        await resolve_and_check("[::1]")


# --------------------------------------------------------------------------- safe_fetch (mocked transport)
@pytest.fixture(params=[False, True], ids=["pinned", "trust-proxy"])
def settings(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, dns: dict[str, list[str]]) -> Settings:
    s = Settings(ssrf_trust_proxy=request.param, fetch_max_bytes=10_000, fetch_timeout_s=5, fetch_max_redirects=3)
    monkeypatch.setattr(ssrf, "get_settings", lambda: s)
    for host in ("site.example", "a.example", "b.example", "c.example", "d.example", "e.example"):
        dns[host] = ["93.184.215.14"]
    dns["internal.example"] = ["10.0.0.5"]
    return s


async def test_fetch_ok_sends_neutral_user_agent(settings: Settings) -> None:
    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(return_value=httpx.Response(
            200, content="नमस्ते फ़ॉर्म".encode(), headers={"content-type": "text/html; charset=utf-8"}))
        res = await safe_fetch("http://site.example/")
        assert m.calls.last.request.headers["user-agent"] == USER_AGENT
    assert res.status == 200 and res.text == "नमस्ते फ़ॉर्म" and res.final_url == "http://site.example/"


@pytest.mark.parametrize("location", [
    "http://127.0.0.1/admin", "http://169.254.169.254/latest/meta-data/", "http://[::1]/",
    "http://internal.example/", "file:///etc/passwd", "gopher://site.example/", "http://site.example:8080/",
    "http://0x7f000001/",
])
async def test_redirect_to_unsafe_target_is_blocked(settings: Settings, location: str) -> None:
    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(return_value=httpx.Response(302, headers={"location": location}))
        bad = m.route().mock(return_value=httpx.Response(200, text="secret"))  # anything else
        with pytest.raises(UnsafeURLError):
            await safe_fetch("http://site.example/")
        assert not bad.called


async def test_redirect_cap(settings: Settings) -> None:
    hosts = ["a", "b", "c", "d", "e"]
    with respx.mock(assert_all_called=False) as m:
        for cur, nxt in zip(hosts, hosts[1:], strict=False):
            m.get(f"http://{cur}.example/").mock(return_value=httpx.Response(
                301, headers={"location": f"http://{nxt}.example/"}))
        m.get("http://e.example/").mock(return_value=httpx.Response(200, text="end"))
        with pytest.raises(FetchError, match="redirects too many"):
            await safe_fetch("http://a.example/")  # 4 redirects > 3
        res = await safe_fetch("http://b.example/")  # exactly 3 redirects
    assert res.text == "end" and res.redirects == ["http://b.example/", "http://c.example/", "http://d.example/"]


async def test_stop_redirect_returns_redirect_response(settings: Settings) -> None:
    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(return_value=httpx.Response(302, headers={"location": "/login"}))
        res = await safe_fetch("http://site.example/", stop_redirect=lambda u: u.endswith("/login"))
    assert res.status == 302 and res.headers["location"] == "http://site.example/login"


async def test_size_cap_declared_length(settings: Settings) -> None:
    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(return_value=httpx.Response(200, content=b"x" * 20_000))
        with pytest.raises(FetchError, match="too large"):
            await safe_fetch("http://site.example/")


async def test_size_cap_streamed_without_length(settings: Settings) -> None:
    async def chunks():  # no content-length: we must count while streaming
        for _ in range(50):
            yield b"y" * 1000

    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(return_value=httpx.Response(200, content=chunks()))
        with pytest.raises(FetchError, match="too large"):
            await safe_fetch("http://site.example/")


async def test_read_timeout_is_friendly(settings: Settings) -> None:
    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(side_effect=httpx.ReadTimeout("slow"))
        with pytest.raises(FetchError, match="too long"):
            await safe_fetch("http://site.example/")


async def test_overall_timeout(settings: Settings) -> None:
    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(2)
        return httpx.Response(200, text="late")

    with respx.mock(assert_all_called=False) as m:
        m.get("http://site.example/").mock(side_effect=slow)
        with pytest.raises(FetchError, match="too long"):
            await safe_fetch("http://site.example/", timeout=0.3)


async def test_charset_detection(settings: Settings) -> None:
    with respx.mock(assert_all_called=False) as m:
        m.get("http://a.example/").mock(return_value=httpx.Response(
            200, content='<meta charset="windows-1252"><p>caf\xe9</p>'.encode("cp1252")))
        m.get("http://b.example/").mock(return_value=httpx.Response(
            200, content="Café".encode("latin-1"), headers={"content-type": "text/html; charset=iso-8859-1"}))
        assert "café" in (await safe_fetch("http://a.example/")).text
        assert (await safe_fetch("http://b.example/")).text == "Café"


async def test_unsafe_start_url_never_connects(settings: Settings) -> None:
    with respx.mock(assert_all_called=False) as m:
        route = m.route().mock(return_value=httpx.Response(200))
        for url in ("http://localhost/", "http://10.0.0.1/", "ftp://site.example/", "http://internal.example/"):
            with pytest.raises(UnsafeURLError):
                await safe_fetch(url)
        assert not route.called


# --------------------------------------------------------------------------- pinning (real sockets)
class _Echo(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 - http.server API
        body = f"host={self.headers.get('Host')}".encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def local_server() -> Iterator[int]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Echo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()


async def test_pinned_backend_connects_to_checked_ip_only(local_server: int,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    backend = ssrf.PinnedBackend()
    backend.pins["pinned.test"] = ["127.0.0.1"]  # "pinned.test" has no DNS: the pin must be used
    monkeypatch.setattr(ssrf, "is_ip_allowed", lambda ip: True)  # test-only: allow the loopback peer
    async with httpx.AsyncClient(transport=ssrf.pinned_transport(backend), trust_env=False) as client:
        res = await client.get(f"http://pinned.test:{local_server}/")
        assert res.text == f"host=pinned.test:{local_server}"  # Host header keeps the hostname
        with pytest.raises(httpx.ConnectError):
            await client.get(f"http://not-pinned.test:{local_server}/")


async def test_pinned_backend_rechecks_peer_address(local_server: int) -> None:
    backend = ssrf.PinnedBackend()
    backend.pins["pinned.test"] = ["127.0.0.1"]  # even if a pin were wrong, a private peer is refused
    async with httpx.AsyncClient(transport=ssrf.pinned_transport(backend), trust_env=False) as client:
        with pytest.raises(httpx.ConnectError):
            await client.get(f"http://pinned.test:{local_server}/")


# --------------------------------------------------------------------------- browser route guard
@pytest.mark.parametrize(("url", "rtype", "nav", "ok"), [
    ("https://site.example/contact", "document", True, True),
    ("https://site.example/app.js", "script", False, True),
    ("https://cdn.example/lib.js", "script", False, True),
    ("https://fonts.example/a.css", "stylesheet", False, True),
    ("https://other.example/", "document", True, False),
    ("https://other.example/frame", "document", False, False),
    ("https://other.example/x", "other", True, False),
    ("http://site.example/contact", "document", True, False),  # different scheme = different origin
    ("https://site.example:8443/", "document", True, False),
    ("http://127.0.0.1/x.js", "script", False, False),
    ("http://169.254.169.254/latest", "xhr", False, False),
    ("http://[::1]/", "fetch", False, False),
    ("file:///etc/passwd", "document", True, False),
    ("data:text/html,hi", "document", True, False),
    ("https://user:pw@cdn.example/x.js", "script", False, False),
])
def test_playwright_guard(url: str, rtype: str, nav: bool, ok: bool) -> None:
    assert playwright_request_allowed(url, "https://site.example", resource_type=rtype, is_navigation=nav) is ok


def test_playwright_guard_default_is_strict() -> None:
    assert playwright_request_allowed("https://site.example/a", "https://site.example/") is True
    assert playwright_request_allowed("https://cdn.example/a", "https://site.example/") is False
