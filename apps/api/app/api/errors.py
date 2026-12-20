"""Error handlers: every error is {"detail": "<plain-language message>"}; never a stack trace.

Unexpected exceptions are logged with the exception type, route and traceback frames only
(no exception message, request body or personal data).
"""

from __future__ import annotations

import logging
import traceback

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("app.errors")
GENERIC = "Something went wrong on our side. Please try again."
_STATUS_TEXT = {
    400: "That request wasn't valid.",
    401: "Please sign in to continue.",
    403: "You don't have access to this.",
    404: "We couldn't find that.",
    405: "That action isn't allowed here.",
    409: "That conflicts with the current state. Please refresh and try again.",
    413: "That upload or request is too large.",
    415: "Please send this request as JSON.",
    429: "Too many requests. Please wait a minute and try again.",
}


def _field_name(loc: tuple[object, ...]) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return ".".join(parts) or "request"


def validation_message(exc: RequestValidationError) -> str:
    names = sorted({_field_name(tuple(e.get("loc", ()))) for e in exc.errors()})
    if not names:
        return "Some details are missing or invalid."
    return "Please check these details: " + ", ".join(names[:6]) + "."


async def _http_exc(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) and exc.detail else _STATUS_TEXT.get(exc.status_code, GENERIC)
    if exc.status_code == 404 and detail == "Not Found":
        detail = _STATUS_TEXT[404]
    if exc.status_code == 405 and detail == "Method Not Allowed":
        detail = _STATUS_TEXT[405]
    return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


async def _validation_exc(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": validation_message(exc)}, status_code=422)


async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    frames = "".join(traceback.format_tb(exc.__traceback__)[-8:])
    log.error("Unhandled %s on %s %s\n%s", type(exc).__name__, request.method, request.url.path, frames)
    return JSONResponse({"detail": GENERIC}, status_code=500)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_exc)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, _http_exc)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_exc)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _unhandled)
