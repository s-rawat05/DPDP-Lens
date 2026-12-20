"""Tenant-scoped repository: every query for tenant data goes through here so the org_id
filter cannot be forgotten. Another org's id behaves exactly like a missing id (404, never 403).
"""

from __future__ import annotations

import uuid
from typing import Any, TypeVar

from fastapi import HTTPException
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

T = TypeVar("T")


def parse_uuid(value: str | uuid.UUID | None) -> uuid.UUID | None:
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None


class TenantRepo:
    """Wraps a Session and an org_id. Use .select(Model) / .get(Model, id) for tenant tables."""

    def __init__(self, session: Session, org_id: uuid.UUID) -> None:
        self.session = session
        self.org_id = org_id

    def select(self, model: type[T], *extra: Any) -> Select[T]:
        stmt = select(model).where(model.org_id == self.org_id)  # type: ignore[attr-defined]
        for cond in extra:
            stmt = stmt.where(cond)
        return stmt

    def get(self, model: type[T], obj_id: str | uuid.UUID | None) -> T | None:
        oid = parse_uuid(obj_id)
        if oid is None:
            return None
        stmt = select(model).where(model.id == oid, model.org_id == self.org_id)  # type: ignore[attr-defined]
        return self.session.execute(stmt).scalar_one_or_none()

    def get_or_404(self, model: type[T], obj_id: str | uuid.UUID | None, what: str = "item") -> T:
        obj = self.get(model, obj_id)
        if obj is None:
            raise HTTPException(status_code=404, detail=f"We couldn't find that {what}.")
        return obj

    def all(self, model: type[T], *extra: Any, order_by: Any = None, limit: int | None = None) -> list[T]:
        stmt = self.select(model, *extra)
        if order_by is not None:
            stmt = stmt.order_by(order_by)
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(self.session.execute(stmt).scalars().all())

    def add(self, obj: T) -> T:
        if getattr(obj, "org_id", None) is None:
            obj.org_id = self.org_id  # type: ignore[attr-defined]
        elif obj.org_id != self.org_id:  # type: ignore[attr-defined]
            raise ValueError("Refusing to add a row for another organisation")
        self.session.add(obj)
        return obj
