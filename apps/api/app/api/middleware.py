"""Pure-ASGI middleware: security headers, CSRF defence and request-body size limits."""

from __future__ import annotations

import hmac
import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any
from urllib.parse import urlsplit

from app.core.config import Settings

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; media-src 'self' blob:; "
       "worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
DOCS_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https:; "
            "frame-ancestors 'none'")
STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
JSON_LIMIT = 1024 * 1024


async def _json_error(send: Send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


def _headers(scope: Scope) -> dict[str, str]:
    return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope.get("path", "")
        csp = DOCS_CSP if path.startswith("/api/docs") else CSP

        async def _send(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {k.lower() for k, _ in headers}
                for k, v in ((b"x-content-type-options", b"nosniff"),
                             (b"referrer-policy", b"strict-origin-when-cross-origin"),
                             (b"x-frame-options", b"DENY"),
                             (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                             (b"content-security-policy", csp.encode())):
                    if k not in existing:
                        headers.append((k, v))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, _send)


class CSRFMiddleware:
    """State-changing /api and /p requests must be JSON or multipart (a cross-site HTML form cannot
    send JSON without a CORS preflight) and, when an Origin header is present, come from a trusted
    origin. Calls carrying a valid X-Internal-Token (n8n, schedulers) skip the content-type rule."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings
        allowed = set(settings.web_origins)
        if origin_of(settings.public_base_url):
            allowed.add(origin_of(settings.public_base_url))
        self.allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("method") in STATE_CHANGING:
            path: str = scope.get("path", "")
            if path.startswith("/api/") or path.startswith("/p/"):
                headers = _headers(scope)
                if not self._internal(headers.get("x-internal-token")):
                    ctype = headers.get("content-type", "").lower()
                    if not (ctype.startswith("application/json") or ctype.startswith("multipart/form-data")):
                        await _json_error(send, 415, "Please send this request as JSON.")
                        return
                origin = headers.get("origin")
                if origin and origin != "null" and origin.rstrip("/") not in self.allowed:
                    await _json_error(send, 403, "This request came from a site we don't trust.")
                    return
                if origin == "null":
                    await _json_error(send, 403, "This request came from a site we don't trust.")
                    return
        await self.app(scope, receive, send)

    def _internal(self, sent: str | None) -> bool:
        expected = self.settings.internal_api_token
        if not sent or not expected:
            return False
        return hmac.compare_digest(sent.encode(), expected.encode())


class BodySizeLimitMiddleware:
    """Reject bodies over the limit: uploads (multipart) get UPLOAD_MAX_BYTES + 64 KB, others 1 MB."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.upload_limit = settings.upload_max_bytes + 64 * 1024

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in STATE_CHANGING:
            await self.app(scope, receive, send)
            return
        headers = _headers(scope)
        multipart = headers.get("content-type", "").lower().startswith("multipart/form-data")
        limit = self.upload_limit if multipart else JSON_LIMIT
        too_big = "That upload is too large." if multipart else "That request is too large."
        declared = headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > limit:
            await _json_error(send, 413, too_big)
            return
        received = 0

        async def _receive() -> Message:
            # Chunked bodies without Content-Length: stop reading once over the limit.
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    return {"type": "http.disconnect"}
            return message

        await self.app(scope, _receive, send)
