"""SSRF-safe URL validation and fetching.

Every URL a user gives us (Google Form links, websites, robots.txt, redirects) goes through
``validate_url`` + ``resolve_and_check`` before any connection is made. ``safe_fetch`` follows
redirects by hand so each hop is re-validated, caps size and time, and (when we are not behind
the trusted dev proxy) pins the TCP connection to the exact IP addresses we checked, so a DNS
answer that changes between the check and the connect (DNS rebinding) cannot reach a private host.
"""

from __future__ import annotations

import asyncio
import ipaddress
import os
import re
import socket
import ssl
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import certifi
import httpcore
import httpx
import idna

from app.core.config import get_settings

USER_AGENT = "DPDP-Lens/1.0 (+form structure checker)"
ALLOWED_PORTS = {80, 443}
REDIRECT_CODES = {301, 302, 303, 307, 308}
_MAX_URL_LENGTH = 2048
_BLOCKED_NAMES = ("localhost", "localdomain", "local", "internal", "home.arpa", "lan", "intranet")

_BLOCKED_NETS = [
    ipaddress.ip_network(n)
    for n in (
        "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
        "192.0.0.0/24", "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16", "198.18.0.0/15",
        "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4", "255.255.255.255/32",
        "::/128", "::1/128", "64:ff9b:1::/48", "100::/64", "2001::/23", "2001:db8::/32",
        "fc00::/7", "fe80::/10", "fec0::/10", "ff00::/8", "fd00:ec2::254/128",
    )
]
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


class FetchError(Exception):
    """A fetch failed. ``str(err)`` is a plain-English message that is safe to show users."""


class UnsafeURLError(FetchError, ValueError):
    """The URL (or an address it resolves to) is not allowed. Message is user-friendly."""


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    headers: dict[str, str]
    content: bytes
    text: str
    redirects: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- IP checks
def is_ip_allowed(ip: str) -> bool:
    """True only for globally routable unicast addresses (embedded IPv4 forms are checked too)."""
    try:
        addr = ipaddress.ip_address(ip.strip().strip("[]").split("%", 1)[0])
    except ValueError:
        return False
    embedded: list[ipaddress.IPv4Address] = []
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            return is_ip_allowed(str(addr.ipv4_mapped))
        if addr in _NAT64:
            embedded.append(ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF))
        if addr.sixtofour is not None:
            embedded.append(addr.sixtofour)
        if addr.teredo is not None:
            embedded.extend(addr.teredo)
        # IPv4-compatible (deprecated) ::a.b.c.d
        if int(addr) >> 32 == 0:
            embedded.append(ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF))
    if any(addr in net for net in _BLOCKED_NETS if net.version == addr.version):
        return False
    if (addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast
            or addr.is_reserved or addr.is_unspecified or not addr.is_global):
        return False
    return all(is_ip_allowed(str(e)) for e in embedded)


def _parse_loose_ipv4(host: str) -> ipaddress.IPv4Address | None:
    """Parse inet_aton-style hosts (2130706433, 0x7f.1, 0177.0.0.1, 127.1) like browsers do."""
    parts = host.split(".")
    if not 1 <= len(parts) <= 4 or not all(parts):
        return None
    nums: list[int] = []
    for p in parts:
        try:
            if p.lower().startswith("0x"):
                nums.append(int(p[2:] or "0", 16))
            elif len(p) > 1 and p.startswith("0"):
                nums.append(int(p, 8))
            else:
                nums.append(int(p, 10))
        except ValueError:
            return None
    *head, last = nums
    if any(n > 255 for n in head) or last >= 256 ** (5 - len(nums)):
        return None
    value = last
    for i, n in enumerate(head):
        value += n << (8 * (3 - i))
    return ipaddress.IPv4Address(value)


def _normalise_host(raw: str) -> str:
    host = raw.strip().rstrip(".").lower()
    if not host:
        raise UnsafeURLError("This link has no website address in it.")
    if host.startswith("["):
        host = host.strip("[]")
    if ":" in host:  # IPv6 literal
        if not is_ip_allowed(host):
            raise UnsafeURLError("This link points to a private or internal address, which we can't scan.")
        return f"[{ipaddress.IPv6Address(host.split('%', 1)[0]).compressed}]"
    v4 = _parse_loose_ipv4(host)
    if v4 is not None:
        if not is_ip_allowed(str(v4)):
            raise UnsafeURLError("This link points to a private or internal address, which we can't scan.")
        return str(v4)
    if re.fullmatch(r"\d+|0x[0-9a-f]*", host.rsplit(".", 1)[-1]):  # WHATWG "ends in a number"
        raise UnsafeURLError("This doesn't look like a valid web address.")
    try:
        ascii_host = idna.encode(host, uts46=True).decode("ascii")
    except (idna.IDNAError, UnicodeError) as exc:
        raise UnsafeURLError("This doesn't look like a valid web address.") from exc
    if any(ascii_host == n or ascii_host.endswith("." + n) for n in _BLOCKED_NAMES):
        raise UnsafeURLError("This link points to a private or internal address, which we can't scan.")
    if len(ascii_host) > 253 or "." not in ascii_host or not re.fullmatch(r"[a-z0-9.-]+", ascii_host):
        raise UnsafeURLError("This doesn't look like a valid web address.")
    return ascii_host


def validate_url(url: str) -> str:
    """Check scheme/port/credentials/host and return a normalised URL (fragment dropped)."""
    url = (url or "").strip()
    if not url or len(url) > _MAX_URL_LENGTH or re.search(r"[\x00-\x20\\]", url):
        raise UnsafeURLError("This doesn't look like a valid web address.")
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise UnsafeURLError("Only http:// and https:// links can be scanned.")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise UnsafeURLError("Links with a username or password in them can't be scanned.")
    try:
        port = parts.port
    except ValueError as exc:
        raise UnsafeURLError("This doesn't look like a valid web address.") from exc
    if port is not None and port not in ALLOWED_PORTS:
        raise UnsafeURLError("Only websites on the standard web ports (80 and 443) can be scanned.")
    host = _normalise_host(parts.hostname or "")
    default = 80 if scheme == "http" else 443
    netloc = host if port in (None, default) else f"{host}:{port}"
    return urlunsplit((scheme, netloc, parts.path or "/", parts.query, ""))


def _url_host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


async def _getaddrinfo(host: str) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]


async def resolve_and_check(host: str) -> list[str]:
    """Resolve ``host``; every returned address must be allowed. Returns the unique addresses."""
    host = host.strip("[]").lower()
    try:
        ipaddress.ip_address(host)
        literal = True
    except ValueError:
        literal = False
    if literal:
        if not is_ip_allowed(host):
            raise UnsafeURLError("This link points to a private or internal address, which we can't scan.")
        return [host]
    try:
        addrs = await asyncio.wait_for(_getaddrinfo(host), timeout=10)
    except (OSError, UnicodeError, TimeoutError) as exc:
        raise FetchError("We couldn't find that website. Check the address and try again.") from exc
    unique = list(dict.fromkeys(a.split("%", 1)[0] for a in addrs))
    if not unique:
        raise FetchError("We couldn't find that website. Check the address and try again.")
    if not all(is_ip_allowed(a) for a in unique):
        raise UnsafeURLError("This link points to a private or internal address, which we can't scan.")
    return unique


# --------------------------------------------------------------------------- pinned transport
class PinnedBackend(httpcore.AsyncNetworkBackend):
    """Connects only to pre-validated IPs for each host and re-checks the connected peer address."""

    def __init__(self) -> None:
        self._inner = httpcore.AnyIOBackend()
        self.pins: dict[str, list[str]] = {}

    async def connect_tcp(self, host: str, port: int, timeout: float | None = None,
                          local_address: str | None = None, socket_options: Any = None) -> Any:
        ips = self.pins.get(host.lower().strip("[]"))
        if not ips:
            raise httpcore.ConnectError("Refusing to connect to a host that was not validated.")
        last: Exception = httpcore.ConnectError("No address to connect to.")
        for ip in ips:
            try:
                stream = await self._inner.connect_tcp(ip, port, timeout=timeout, local_address=local_address,
                                                       socket_options=socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last = exc
                continue
            peer = stream.get_extra_info("server_addr")
            if peer and not is_ip_allowed(str(peer[0])):
                await stream.aclose()
                raise httpcore.ConnectError("Connected peer address is not allowed.")
            return stream
        raise last

    async def connect_unix_socket(self, path: str, timeout: float | None = None,
                                  socket_options: Any = None) -> Any:
        raise httpcore.ConnectError("Unix sockets are not allowed.")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


def pinned_transport(backend: PinnedBackend) -> httpx.AsyncHTTPTransport:
    """An httpx transport whose connection pool uses ``backend`` (SNI and Host stay the hostname)."""
    transport = httpx.AsyncHTTPTransport(trust_env=False, retries=0)
    if not hasattr(transport, "_pool"):  # pragma: no cover - guards against httpx internals changing
        raise RuntimeError("httpx transport layout changed; cannot pin connections")
    transport._pool = httpcore.AsyncConnectionPool(  # noqa: SLF001 - httpx has no public hook for this
        ssl_context=ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or certifi.where()),
        network_backend=backend,
        http1=True, http2=False, retries=0, max_connections=4)
    return transport


# --------------------------------------------------------------------------- fetching
def _decode(content: bytes, content_type: str) -> str:
    enc = ""
    m = re.search(r"charset=[\"']?([\w.:-]+)", content_type, re.I)
    if m:
        enc = m.group(1)
    else:
        mb = re.search(rb"<meta[^>]+charset=[\"']?([\w.:-]+)", content[:4096], re.I)
        enc = mb.group(1).decode("ascii", "ignore") if mb else ""
    if enc:
        try:
            return content.decode(enc)
        except (LookupError, UnicodeDecodeError):
            pass
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        pass
    from charset_normalizer import from_bytes

    best = from_bytes(content).best()
    return str(best) if best is not None else content.decode("utf-8", errors="replace")


async def _read_capped(resp: httpx.Response, max_bytes: int) -> bytes:
    declared = resp.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes:
        raise FetchError("That page is too large to scan (over the size limit).")
    chunks: list[bytes] = []
    total = 0
    async for chunk in resp.aiter_bytes():
        total += len(chunk)
        if total > max_bytes:
            raise FetchError("That page is too large to scan (over the size limit).")
        chunks.append(chunk)
    return b"".join(chunks)


async def safe_fetch(url: str, *, max_bytes: int | None = None, timeout: float | None = None,
                     max_redirects: int | None = None,
                     stop_redirect: Callable[[str], bool] | None = None) -> FetchResult:
    """GET ``url`` with SSRF checks on every hop. Raises UnsafeURLError / FetchError (friendly text).

    ``stop_redirect(next_url)``: return True to get the redirect response itself back (status 3xx,
    ``headers["location"]``) instead of following it, e.g. to detect a sign-in redirect.
    """
    s = get_settings()
    max_bytes = s.fetch_max_bytes if max_bytes is None else max_bytes
    timeout = s.fetch_timeout_s if timeout is None else timeout
    max_redirects = s.fetch_max_redirects if max_redirects is None else max_redirects
    try:
        async with asyncio.timeout(timeout):
            return await _fetch_loop(validate_url(url), max_bytes, timeout, max_redirects, s.ssrf_trust_proxy,
                                     stop_redirect)
    except TimeoutError as exc:
        raise FetchError("The website took too long to respond.") from exc


async def _fetch_loop(start: str, max_bytes: int, timeout: float, max_redirects: int, trust_proxy: bool,
                      stop_redirect: Callable[[str], bool] | None) -> FetchResult:
    backend = PinnedBackend()
    client_kwargs: dict[str, Any] = {
        "follow_redirects": False, "timeout": httpx.Timeout(timeout),
        "headers": {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
    }
    if trust_proxy:  # dev/sandbox: the environment proxy resolves names; DNS is still pre-checked
        client_kwargs["trust_env"] = True
    else:
        client_kwargs.update(trust_env=False, transport=pinned_transport(backend))
    current, hops = start, list[str]()
    async with httpx.AsyncClient(**client_kwargs) as client:
        for _ in range(max_redirects + 1):
            host = _url_host(current)
            backend.pins[host.strip("[]")] = await resolve_and_check(host)
            try:
                async with client.stream("GET", current) as resp:
                    location = resp.headers.get("location")
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    if resp.status_code in REDIRECT_CODES and location:
                        target = urljoin(current, location)
                        if stop_redirect is not None and stop_redirect(target):
                            headers["location"] = target
                            return FetchResult(url=start, final_url=current, status=resp.status_code,
                                               headers=headers, content=b"", text="", redirects=hops)
                        hops.append(current)
                        current = validate_url(target)
                        continue
                    content = await _read_capped(resp, max_bytes)
                    return FetchResult(url=start, final_url=current, status=resp.status_code, headers=headers,
                                       content=content, text=_decode(content, headers.get("content-type", "")),
                                       redirects=hops)
            except httpx.TimeoutException as exc:
                raise FetchError("The website took too long to respond.") from exc
            except httpx.HTTPError as exc:
                raise FetchError("We couldn't connect to that website.") from exc
    raise FetchError("That link redirects too many times.")


# --------------------------------------------------------------------------- browser guard
_SUBRESOURCE_TYPES = {"script", "stylesheet", "xhr", "fetch", "eventsource", "manifest", "texttrack", "other"}


def _origin_of(url: str) -> tuple[str, str, int]:
    p = urlsplit(url)
    scheme = p.scheme.lower()
    return scheme, (p.hostname or "").lower(), p.port or (443 if scheme == "https" else 80)


def playwright_request_allowed(url: str, origin: str, *, resource_type: str = "document",
                               is_navigation: bool = False) -> bool:
    """Route guard for the crawler: same-origin anything; cross-origin only harmless subresources.

    Hosts are checked syntactically here (scheme, port, credentials, IP literals); the crawler also
    resolves each host with ``resolve_and_check`` before letting a request through.
    """
    try:
        normalised = validate_url(url)
    except UnsafeURLError:
        return False
    if _origin_of(normalised) == _origin_of(origin):
        return True
    if is_navigation or resource_type in ("document", "iframe"):
        return False
    return resource_type in _SUBRESOURCE_TYPES
