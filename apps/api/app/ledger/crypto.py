"""Crypto helpers for the consent and request ledger.

* principal_ref: HMAC-SHA256(org salt, normalised email) -> 24 hex chars. The email itself is
  never stored for consent records (Section 6(10) proof without keeping the address).
* Requester contact for rights requests is Fernet-encrypted at rest (ENCRYPTION_KEY) and purged
  N days after the request is closed.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import secrets
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

log = logging.getLogger(__name__)
_REF_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0/O/1/I to avoid misreading
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalise_email(email: str) -> str:
    return email.strip().lower()


def looks_like_email(value: str) -> bool:
    return bool(_EMAIL_RE.match(value.strip()))


def principal_ref(org_salt: str, email: str) -> str:
    digest = hmac.new(org_salt.encode(), normalise_email(email).encode(), hashlib.sha256).hexdigest()
    return digest[:24]


def make_reference(prefix: str = "REQ", length: int = 6) -> str:
    return f"{prefix}-" + "".join(secrets.choice(_REF_ALPHABET) for _ in range(length))


def new_org_salt() -> str:
    return secrets.token_hex(16)


@lru_cache(maxsize=4)
def _fernet_for(key: str, jwt_secret: str, app_env: str) -> Fernet:
    if key:
        return Fernet(key.encode())
    derived = base64.urlsafe_b64encode(hashlib.sha256(b"dpdp-lens-contact:" + jwt_secret.encode()).digest())
    if app_env == "prod":
        log.error("ENCRYPTION_KEY is not set: deriving the contact-encryption key from JWT_SECRET. "
                  "Set ENCRYPTION_KEY (Fernet key) in production.")
    else:
        log.warning("ENCRYPTION_KEY is empty: using a development key derived from JWT_SECRET.")
    return Fernet(derived)


def get_fernet() -> Fernet:
    s = get_settings()
    return _fernet_for(s.encryption_key, s.jwt_secret, s.app_env)


def encrypt_contact(contact: str) -> str:
    return get_fernet().encrypt(contact.strip().encode()).decode()


def decrypt_contact(token: str | None) -> str | None:
    if not token:
        return None
    try:
        return get_fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return None


def mask_contact(contact: str | None) -> str:
    """'asha@gmail.com' -> 'a***@gmail.com'; '+91 98765 43210' -> '********3210'."""
    if not contact:
        return "(removed)"
    c = contact.strip()
    if "@" in c:
        local, _, domain = c.partition("@")
        return f"{local[:1]}***@{domain}"
    digits = re.sub(r"\D", "", c)
    if len(digits) >= 6:
        return "*" * (len(digits) - 4) + digits[-4:]
    return c[:1] + "***"
