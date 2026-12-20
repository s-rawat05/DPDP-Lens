"""/api/rules, /api/rules/export.md, /api/why/{rule_id}, /api/clauses/{id}, /api/ask.

Clause text is only ever served from legal/clauses.json (extracted from the official PDFs)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.api.deps import DbSession, get_auth
from app.api.models_scan import AskBody, RulesIndex, WhyResponse
from app.schemas.legal import AskAnswer, Clause
from app.security.ratelimit import rate_limit
from app.services import external
from app.services.clauses_index import clauses_indexed
from app.services.rules_md import rules_markdown

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["rules"])


def _dump(obj: Any) -> Any:
    return obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj


@router.get("/rules", response_model=RulesIndex, dependencies=[Depends(get_auth)])
def rules_index() -> dict[str, Any]:
    rs = external.ruleset()
    return {"version": rs.version, "rules": [_dump(r) for r in rs.rules]}


@router.get("/rules/export.md", dependencies=[Depends(get_auth)])
def rules_export() -> Response:
    return Response(rules_markdown(external.ruleset()), media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="RULES.md"'})


@router.get("/why/{rule_id}", response_model=WhyResponse)
def why(rule_id: str, db: DbSession) -> dict[str, Any]:
    rule = next((r for r in external.ruleset().rules if r.id == rule_id), None)
    if rule is None:
        raise HTTPException(status_code=404, detail="We couldn't find that rule.")
    found: list[dict[str, Any]] = []
    for ref in rule.refs:
        try:
            clause = external.lookup_ref(ref.instrument, ref.provision, ref.note or None)
        except Exception as exc:  # noqa: BLE001 - clause store missing: show the reference only
            log.warning("Clause lookup failed (%s)", type(exc).__name__)
            clause = None
        found.append({"ref": _dump(ref), "clause": _dump(clause) if clause else None})
    own_ids = [c["clause"]["id"] for c in found if c["clause"]]
    related: list[Any] = []
    try:
        session = db if clauses_indexed(db) else None
        query = f"{rule.title}. {rule.rationale}"
        related = [_dump(h) for h in external.related_clauses(own_ids, query, k=3, session=session)][:3]
    except Exception as exc:  # noqa: BLE001 - related clauses are optional
        log.warning("Related clause search failed (%s)", type(exc).__name__)
        db.rollback()
    return {"rule": _dump(rule), "clauses": found, "related": related, "verified": bool(rule.verified_by)}


@router.get("/clauses/{clause_id}", response_model=Clause, dependencies=[Depends(get_auth)])
def clause(clause_id: str) -> Any:
    try:
        clauses = external.load_clauses()
    except (ImportError, FileNotFoundError):
        raise HTTPException(status_code=503, detail="The legal text isn't loaded yet.") from None
    match = next((c for c in clauses if c.id == clause_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="We couldn't find that clause.")
    return _dump(match)


@router.post("/ask", response_model=AskAnswer, dependencies=[Depends(get_auth), Depends(rate_limit("ask"))])
def ask(body: AskBody, db: DbSession) -> Any:
    session = db if clauses_indexed(db) else None
    return _dump(external.answer_question(body.question.strip(), session=session))
