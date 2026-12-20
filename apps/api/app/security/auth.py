"""Password hashing (argon2) and the JWT session cookie.

The session is a short-lived HS256 JWT in an HttpOnly, SameSite=Lax cookie named "dpdp_session"
(Secure when COOKIE_SECURE=true). The token carries ids and the role only - no personal data.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Response

from app.core.config import Settings, get_settings

log = logging.getLogger(__name__)

COOKIE_NAME = "dpdp_session"
ALGORITHM = "HS256"
_hasher = PasswordHasher()
_DEFAULT_SECRET = "change-me-in-env"  # noqa: S105 - the documented placeholder we warn about
_warned = False


@dataclass(frozen=True)
class AuthContext:
    user_id: uuid.UUID
    org_id: uuid.UUID
    role: str
    email: str = ""

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _secret(settings: Settings) -> bytes:
    global _warned
    weak = settings.jwt_secret == _DEFAULT_SECRET or len(settings.jwt_secret) < 16
    if settings.app_env == "prod" and weak:
        # Never sign sessions with a guessable key in production.
        raise RuntimeError("Set JWT_SECRET to a long random value (at least 16 characters) in production.")
    if settings.jwt_secret == _DEFAULT_SECRET and not _warned:
        _warned = True
        log.warning("JWT_SECRET is the default value. Set a long random JWT_SECRET outside local development.")
    # Derive a fixed 32-byte HS256 key from the configured secret (adds no entropy: use a long secret).
    return hashlib.sha256(b"dpdp-lens-session:" + settings.jwt_secret.encode()).digest()


def create_session_token(user_id: uuid.UUID, org_id: uuid.UUID, role: str,
                         settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "org": str(org_id),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.jwt_ttl_hours)).timestamp()),
    }
    return jwt.encode(payload, _secret(settings), algorithm=ALGORITHM)


def decode_session_token(token: str, settings: Settings | None = None) -> dict[str, Any] | None:
    settings = settings or get_settings()
    try:
        claims = jwt.decode(token, _secret(settings), algorithms=[ALGORITHM],
                            options={"require": ["sub", "org", "exp"]})
    except jwt.PyJWTError:
        return None
    return claims


def set_session_cookie(response: Response, token: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.jwt_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=settings.cookie_secure)
