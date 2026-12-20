"""/api/reports, /api/fixes (+ exports), /api/notices."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, PlainTextResponse, Response

from app.api.deps import CurrentOrg, Repo
from app.api.models_scan import FixBody, FixOut, NoticeSummary, PublishResult, ReportOut, ReportSummary
from app.db.models import FixRow, Notice, ReportRow
from app.services.checks import report_summaries, report_to_api
from app.services.fixes import (
    create_fix,
    export_filename,
    export_json,
    fix_to_api,
    notice_html,
    notice_pdf_bytes,
    notice_summaries,
    notice_text,
    publish_notice,
)
from app.services.orgs import audit

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/reports", response_model=list[ReportSummary])
def list_reports(repo: Repo) -> list[dict[str, Any]]:
    return report_summaries(repo.session, repo.org_id)


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: str, repo: Repo) -> dict[str, Any]:
    row = repo.get_or_404(ReportRow, report_id, "report")
    return report_to_api(repo.session, row)


@router.post("/reports/{report_id}/fix", response_model=FixOut)
def fix_report(report_id: str, repo: Repo, org: CurrentOrg, body: Annotated[FixBody | None, Body()] = None) -> dict[str, Any]:
    row = repo.get_or_404(ReportRow, report_id, "report")
    fix = create_fix(repo.session, org, row, body or FixBody())
    return fix_to_api(repo.session, fix)


@router.get("/fixes/{fix_id}", response_model=FixOut)
def get_fix(fix_id: str, repo: Repo) -> dict[str, Any]:
    fix = repo.get_or_404(FixRow, fix_id, "fix")
    return fix_to_api(repo.session, fix)


def _attachment(filename: str) -> dict[str, str]:
    return {"Content-Disposition": f'attachment; filename="{filename}"'}


@router.get("/fixes/{fix_id}/notice")
async def export_notice(fix_id: str, repo: Repo, lang: Annotated[Literal["en", "hi"] | None, Query()] = None,
                        format: Annotated[Literal["txt", "html", "pdf"], Query()] = "pdf") -> Response:
    fix = await run_in_threadpool(repo.get_or_404, FixRow, fix_id, "fix")
    api = await run_in_threadpool(fix_to_api, repo.session, fix)
    title = api["form_title"]
    suffix = f"notice-{lang or 'en-hi'}"
    if format == "txt":
        return PlainTextResponse(notice_text(fix, lang), headers=_attachment(export_filename(title, suffix + ".txt")))
    if format == "html":
        return Response(notice_html(fix, lang, title), media_type="text/html; charset=utf-8",
                        headers=_attachment(export_filename(title, suffix + ".html")))
    try:
        pdf = await notice_pdf_bytes(fix, title)
    except ImportError:
        raise HTTPException(status_code=503, detail="PDF export isn't available right now. Try the HTML export.") from None
    return Response(pdf, media_type="application/pdf",
                    headers=_attachment(export_filename(title, "notice-en-hi.pdf")))


@router.get("/fixes/{fix_id}/export.json")
def export_fix_json(fix_id: str, repo: Repo) -> JSONResponse:
    fix = repo.get_or_404(FixRow, fix_id, "fix")
    api = fix_to_api(repo.session, fix)
    return JSONResponse(export_json(api), headers=_attachment(export_filename(api["form_title"], "fix.json")))


@router.post("/notices/{notice_id}/publish", response_model=PublishResult)
def publish(notice_id: str, repo: Repo, org: CurrentOrg) -> dict[str, Any]:
    notice = repo.get_or_404(Notice, notice_id, "notice")
    audit(repo.session, "notice_published", org_id=org.id, target_type="notice", target_id=notice.id)
    return publish_notice(repo.session, org, notice)


@router.get("/notices", response_model=list[NoticeSummary])
def list_notices(repo: Repo, org: CurrentOrg) -> list[dict[str, Any]]:
    return notice_summaries(repo.session, org)
