"""Consent & request ledger, outbox, reminders, purge and monitors.

Internal endpoints (reminders, purge, monitors run) accept X-Internal-Token (all organisations,
used by n8n) or the session cookie (the caller's organisation only).
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import Auth, CallerScope, CurrentOrg, DbSession, Repo
from app.api.models_core import (
    ConsentRecordOut,
    MonitorRunResult,
    MonitorToggleBody,
    MonitorToggleOut,
    OutboxEmailOut,
    PatchRequestBody,
    PurgedOut,
    RequestStatus,
    RightsRequestOut,
    SentOut,
)
from app.db.models import Form, Notice, OutboxEmailRow, RightsRequestRow
from app.ledger.consents import list_consents
from app.ledger.requests import list_requests, purge_due, request_to_api, set_status
from app.notify.email import outbox_to_api
from app.services.monitors import run_monitors
from app.services.orgs import audit
from app.services.reminders import run_reminders

router = APIRouter(prefix="/api", tags=["ledger"])


@router.get("/consents", response_model=list[ConsentRecordOut])
def consents(repo: Repo) -> list[dict[str, Any]]:
    return list_consents(repo)


@router.get("/requests", response_model=list[RightsRequestOut])
def requests(repo: Repo, status: Annotated[RequestStatus | None, Query()] = None) -> list[dict[str, Any]]:
    return list_requests(repo, status)


@router.patch("/requests/{request_id}", response_model=RightsRequestOut)
def patch_request(request_id: str, body: PatchRequestBody, repo: Repo,
                  org: CurrentOrg, auth: Auth) -> dict[str, Any]:
    row = repo.get_or_404(RightsRequestRow, request_id, "request")
    set_status(row, body.status, org)
    audit(repo.session, f"request_{body.status}", org_id=org.id, user_id=auth.user_id, target_type="request",
          target_id=row.id)
    repo.session.commit()
    notice = repo.get(Notice, row.notice_id)
    return request_to_api(row, notice.form_title if notice else "")


@router.get("/outbox", response_model=list[OutboxEmailOut])
def outbox(repo: Repo) -> list[dict[str, Any]]:
    rows = repo.all(OutboxEmailRow, order_by=OutboxEmailRow.created_at.desc(), limit=200)
    return [outbox_to_api(r) for r in rows]


@router.post("/reminders/run", response_model=SentOut)
def reminders(scope: CallerScope, db: DbSession) -> dict[str, int]:
    return {"sent": run_reminders(db, org_id=scope.org_id)}


@router.post("/maintenance/purge", response_model=PurgedOut)
def purge(scope: CallerScope, db: DbSession) -> dict[str, int]:
    count = purge_due(db, org_id=scope.org_id)
    audit(db, "purge_run", org_id=scope.org_id, target_type="requests", target_id=count)
    db.commit()
    return {"purged": count}


@router.post("/monitors/run", response_model=MonitorRunResult)
def monitors(scope: CallerScope, db: DbSession) -> dict[str, Any]:
    result = run_monitors(db, org_id=scope.org_id)
    return {"checked": result.checked, "changed": result.changed}


@router.post("/forms/{form_id}/monitor", response_model=MonitorToggleOut)
def toggle_monitor(form_id: str, body: MonitorToggleBody, repo: Repo) -> dict[str, Any]:
    form = repo.get_or_404(Form, form_id, "form")
    if body.enabled and not form.source_url:
        raise HTTPException(status_code=400, detail="Only forms with a link can be monitored. Upload a new photo instead.")
    form.monitor_enabled = body.enabled
    repo.session.commit()
    return {"form_id": str(form.id), "enabled": form.monitor_enabled}
