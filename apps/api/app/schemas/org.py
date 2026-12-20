from __future__ import annotations

from pydantic import BaseModel

from app.schemas.check import OrgType


class OrgProfile(BaseModel):
    id: str = ""
    name: str
    slug: str
    org_type: OrgType = OrgType.other
    contact_name: str = ""
    contact_email: str = ""
    contact_phone: str = ""
    dpo_name: str = ""
    default_retention_days: int = 90
    request_response_days: int = 90
    purge_after_days: int = 30
