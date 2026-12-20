"""Organisations and users: signup, slugs, API shapes and the OrgProfile used by the fix step."""

from __future__ import annotations

import re
import secrets
import unicodedata
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import AuditLog, Organisation, User
from app.ledger.crypto import new_org_salt
from app.schemas.org import OrgProfile
from app.security.auth import hash_password


class EmailTaken(Exception):
    pass


def slugify(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:48].strip("-")
    return slug or f"org-{secrets.token_hex(3)}"


def unique_slug(session: Session, name: str) -> str:
    base = slugify(name)
    slug, n = base, 1
    while session.execute(select(Organisation.id).where(Organisation.slug == slug)).first() is not None:
        n += 1
        slug = f"{base}-{n}"
    return slug


def find_user_by_email(session: Session, email: str) -> User | None:
    return session.execute(select(User).where(func.lower(User.email) == email.strip().lower())).scalar_one_or_none()


def create_org(session: Session, *, name: str, org_type: str, is_sample: bool = False,
               slug: str | None = None, **contact: Any) -> Organisation:
    s = get_settings()
    org = Organisation(
        id=uuid.uuid4(),
        name=name.strip(),
        slug=slug or unique_slug(session, name),
        org_type=org_type,
        request_response_days=s.default_request_response_days,
        purge_after_days=s.default_purge_after_days,
        default_retention_days=90,
        is_sample=is_sample,
        salt=new_org_salt(),
        contact_name=contact.get("contact_name", ""),
        contact_email=contact.get("contact_email", ""),
        contact_phone=contact.get("contact_phone", ""),
        dpo_name=contact.get("dpo_name", ""),
    )
    session.add(org)
    session.flush()
    return org


def create_user(session: Session, org: Organisation, email: str, password: str, role: str = "owner") -> User:
    email = email.strip().lower()
    if find_user_by_email(session, email) is not None:
        raise EmailTaken()
    user = User(id=uuid.uuid4(), org_id=org.id, email=email, password_hash=hash_password(password), role=role)
    session.add(user)
    session.flush()
    return user


def audit(session: Session, action: str, *, org_id: uuid.UUID | None = None, user_id: uuid.UUID | None = None,
          target_type: str = "", target_id: object = "") -> None:
    session.add(AuditLog(org_id=org_id, user_id=user_id, action=action, target_type=target_type,
                         target_id=str(target_id or "")))


def org_to_api(org: Organisation) -> dict[str, Any]:
    return {
        "id": str(org.id),
        "name": org.name,
        "slug": org.slug,
        "org_type": org.org_type,
        "contact_name": org.contact_name,
        "contact_email": org.contact_email,
        "contact_phone": org.contact_phone,
        "dpo_name": org.dpo_name,
        "default_retention_days": org.default_retention_days,
        "request_response_days": org.request_response_days,
        "purge_after_days": org.purge_after_days,
        "is_sample": org.is_sample,
    }


def me_to_api(user: User, org: Organisation) -> dict[str, Any]:
    return {"user": {"id": str(user.id), "email": user.email, "role": user.role}, "org": org_to_api(org)}


def org_profile(org: Organisation) -> OrgProfile:
    data = org_to_api(org)
    data.pop("is_sample")
    return OrgProfile(**data)


def notification_address(session: Session, org: Organisation) -> str:
    """Org contact email, else the owner's login email (for deadline and change notifications)."""
    if org.contact_email:
        return org.contact_email
    owner = session.execute(
        select(User.email).where(User.org_id == org.id, User.role == "owner").order_by(User.created_at)
    ).first()
    return owner[0] if owner else ""
