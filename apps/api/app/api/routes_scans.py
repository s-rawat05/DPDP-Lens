"""/api/scans: create (link or paper upload), list, detail, SSE progress, review PATCHes, check, re-scan."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from sse_starlette.sse import EventSourceResponse
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.api.deps import CurrentOrg, Repo
from app.api.models_scan import (
    CreateScanBody,
    CreateScanResult,
    PatchFieldBody,
    PatchScanBody,
    ReportIdOut,
    ScanDetail,
    ScanSummary,
)
from app.db.models import Organisation, Scan
from app.db.repo import TenantRepo
from app.db.session import new_session
from app.jobs.queue import QueueUnavailable, enqueue_scan, stash_upload
from app.schemas.check import Purpose
from app.services import external
from app.services.checks import run_scan_check
from app.services.orgs import audit
from app.services.review import scan_detail
from app.services.review_patch import patch_field, patch_scan
from app.services.scans import (
    TERMINAL,
    add_event,
    event_to_api,
    find_or_create_form,
    latest_reports,
    new_scan,
    scan_events,
    scan_summary,
    set_status,
)

router = APIRouter(prefix="/api/scans", tags=["scans"])
NOT_GOOGLE_FORM = "This doesn't look like a Google Form link. Paste the form's public link (docs.google.com/forms/...)."
SSE_POLL_S = 0.5
SSE_MAX_S = 15 * 60


class _InMemoryMultiPart(MultiPartParser):
    """Keep uploaded files in memory (never spooled to disk); the body-size middleware caps them."""

    spool_max_size = 64 * 1024 * 1024


def _create(repo: TenantRepo, org: Organisation, *, source_type: str, url: str | None, purpose: str | None,
            title: str = "") -> Scan:
    session = repo.session
    form = None if source_type == "website" else find_or_create_form(
        session, org, source_type=source_type, source_url=url, title=title)
    scan = new_scan(session, org, source_type=source_type, source_url=url, purpose=purpose, form=form, title=title)
    add_event(session, scan, "scan", "pending", "Scan queued")
    audit(session, "scan_created", org_id=org.id, target_type="scan", target_id=scan.id)
    session.commit()
    return scan


def _check_url(source_type: str, url: str) -> str:
    try:
        clean = external.validate_url(url.strip())
    except external.unsafe_url_error() as exc:
        raise HTTPException(status_code=400, detail=str(exc) or "That link can't be scanned.") from None
    if source_type == "google_form" and external.is_google_form_url(clean) is False:
        raise HTTPException(status_code=400, detail=NOT_GOOGLE_FORM)
    return clean


async def _paper_upload(request: Request) -> tuple[bytes, str, str | None]:
    try:
        form = await _InMemoryMultiPart(request.headers, request.stream(), max_files=1, max_fields=5).parse()
    except MultiPartException:
        raise HTTPException(status_code=400, detail="We couldn't read that upload. Please try again.") from None
    if form.get("source_type") != "paper":
        raise HTTPException(status_code=400, detail="Uploads are only for paper forms (source_type=paper).")
    file = form.get("file")
    if not isinstance(file, UploadFile):
        raise HTTPException(status_code=400, detail="Please choose a photo or PDF of the paper form.")
    data = await file.read()
    await form.close()
    purpose = form.get("purpose")
    return data, (file.filename or "paper-form")[:200], purpose if isinstance(purpose, str) and purpose else None


def _purpose(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return Purpose(value).value
    except ValueError:
        raise HTTPException(status_code=400, detail="Please choose one of the listed form purposes.") from None


@router.post("", response_model=CreateScanResult, status_code=202)
async def create_scan(request: Request, repo: Repo,
                      org: CurrentOrg) -> dict[str, Any]:
    ctype = request.headers.get("content-type", "").lower()
    if ctype.startswith("multipart/form-data"):
        data, filename, purpose = await _paper_upload(request)
        try:
            await run_in_threadpool(external.sniff_upload, data, filename)
        except external.upload_rejected() as exc:
            raise HTTPException(status_code=400, detail=str(exc) or "That file type isn't supported.") from None
        scan = await run_in_threadpool(_create, repo, org, source_type="paper", url=None,
                                       purpose=_purpose(purpose), title="Paper form")
        try:
            await run_in_threadpool(stash_upload, str(scan.id), data, filename)
        except QueueUnavailable as exc:
            await run_in_threadpool(_mark_failed, repo, scan, exc.user_message)
            raise HTTPException(status_code=503, detail=exc.user_message) from None
        del data
    else:
        try:
            body = CreateScanBody.model_validate(await request.json())
        except (ValidationError, ValueError):
            raise HTTPException(status_code=422, detail="Please paste a link and choose Google Form or Website.") from None
        url = await run_in_threadpool(_check_url, body.source_type, body.url)
        scan = await run_in_threadpool(_create, repo, org, source_type=body.source_type, url=url,
                                       purpose=body.purpose.value if body.purpose else None)
    await run_in_threadpool(_enqueue, repo, scan)
    return {"scan_id": str(scan.id), "status": scan.status}


def _mark_failed(repo: Repo, scan: Scan, message: str) -> None:
    set_status(repo.session, scan, "error", error=message)
    add_event(repo.session, scan, "scan", "error", message)
    repo.session.commit()


def _enqueue(repo: Repo, scan: Scan) -> None:
    try:
        enqueue_scan(str(scan.id))
    except QueueUnavailable as exc:
        _mark_failed(repo, scan, exc.user_message)
        raise HTTPException(status_code=503, detail=exc.user_message) from None


@router.get("", response_model=list[ScanSummary])
def list_scans(repo: Repo, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[dict[str, Any]]:
    scans = repo.all(Scan, Scan.parent_scan_id.is_(None), order_by=Scan.created_at.desc(), limit=limit)
    reports = latest_reports(repo.session, [s.id for s in scans])
    return [scan_summary(s, reports.get(s.id)) for s in scans]


@router.get("/{scan_id}", response_model=ScanDetail)
def get_scan(scan_id: str, repo: Repo) -> dict[str, Any]:
    scan = repo.get_or_404(Scan, scan_id, "scan")
    return scan_detail(repo.session, scan)


def _poll(scan_id: Any, org_id: Any) -> tuple[list[Any], str, str | None]:
    with new_session() as s:
        scan = s.get(Scan, scan_id)
        if scan is None or scan.org_id != org_id:
            return [], "error", None
        report = latest_reports(s, [scan.id]).get(scan.id)
        return scan_events(s, scan.id), scan.status, str(report.id) if report else None


@router.get("/{scan_id}/events")
async def scan_events_sse(scan_id: str, request: Request, repo: Repo) -> EventSourceResponse:
    scan = await run_in_threadpool(repo.get_or_404, Scan, scan_id, "scan")
    sid, org_id = scan.id, repo.org_id
    await run_in_threadpool(repo.session.close)  # do not hold a DB connection for the whole stream

    async def stream() -> AsyncIterator[dict[str, str]]:
        sent: set[Any] = set()
        last_status: str | None = None
        loop = asyncio.get_running_loop()
        deadline = loop.time() + SSE_MAX_S
        while loop.time() < deadline:
            if await request.is_disconnected():
                return
            events, status, report_id = await run_in_threadpool(_poll, sid, org_id)
            for ev in events:
                if ev.id not in sent:
                    sent.add(ev.id)
                    yield {"event": "step", "data": json.dumps(jsonable_encoder(event_to_api(ev)))}
            if status != last_status:
                last_status = status
                payload: dict[str, Any] = {"status": status}
                if report_id:
                    payload["report_id"] = report_id
                yield {"event": "status", "data": json.dumps(payload)}
            if status in TERMINAL:
                return
            await asyncio.sleep(SSE_POLL_S)

    return EventSourceResponse(stream(), ping=15)


@router.patch("/{scan_id}", response_model=ScanDetail)
def update_scan(scan_id: str, body: PatchScanBody, repo: Repo) -> dict[str, Any]:
    scan = repo.get_or_404(Scan, scan_id, "scan")
    patch_scan(scan, body)
    repo.session.commit()
    return scan_detail(repo.session, scan)


@router.patch("/{scan_id}/fields/{field_id}", response_model=ScanDetail)
def update_field(scan_id: str, field_id: str, body: PatchFieldBody,
                 repo: Repo) -> dict[str, Any]:
    scan = repo.get_or_404(Scan, scan_id, "scan")
    patch_field(scan, field_id, body)
    repo.session.commit()
    return scan_detail(repo.session, scan)


@router.post("/{scan_id}/check", response_model=ReportIdOut)
def check_scan(scan_id: str, repo: Repo, org: CurrentOrg) -> dict[str, str]:
    scan = repo.get_or_404(Scan, scan_id, "scan")
    row = run_scan_check(repo.session, org, scan)
    return {"report_id": str(row.id)}


@router.post("/{scan_id}/rescan", response_model=CreateScanResult, status_code=202)
def rescan(scan_id: str, repo: Repo, org: CurrentOrg) -> dict[str, Any]:
    old = repo.get_or_404(Scan, scan_id, "scan")
    if old.source_type == "paper" or not old.source_url:
        raise HTTPException(status_code=400, detail="To re-scan a paper form, upload a new photo or PDF.")
    url = _check_url(old.source_type, old.source_url)
    scan = _create(repo, org, source_type=old.source_type, url=url, purpose=old.purpose, title=old.title)
    _enqueue(repo, scan)
    return {"scan_id": str(scan.id), "status": scan.status}
