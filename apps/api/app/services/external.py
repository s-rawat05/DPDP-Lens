"""The ONE place the API calls other modules (parsers, classify, rules, fix, ask, llm).

Imports are lazy so the API starts even while a module is missing, and tests can monkeypatch
these thin wrappers (e.g. `fetch_google_form`) without touching other engineers' code.
Interfaces follow docs/ARCHITECTURE.md section 3.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from datetime import date
from typing import TYPE_CHECKING, Any

from app.core.config import get_settings

if TYPE_CHECKING:
    from app.schemas.check import CheckContext, CheckReport, FieldNecessity, Purpose
    from app.schemas.classify import ClassificationResult, FieldLabel
    from app.schemas.fix import FixBundle, NoticeDocument
    from app.schemas.form import FormField, NormalisedForm
    from app.schemas.org import OrgProfile

log = logging.getLogger(__name__)


def _run(coro: Any) -> Any:
    """Run a coroutine from sync code (job threads / threadpool handlers have no running loop)."""
    return asyncio.run(coro)


# ---- security ----------------------------------------------------------------------------------


def validate_url(url: str) -> str:
    from app.security.ssrf import validate_url as _v

    return _v(url)


def unsafe_url_error() -> type[Exception]:
    from app.security.ssrf import UnsafeURLError

    return UnsafeURLError


def sniff_upload(data: bytes, filename: str) -> Any:
    from app.security.uploads import sniff_upload as _s

    return _s(data, filename, get_settings().upload_max_bytes)


def upload_rejected() -> type[Exception]:
    from app.security.uploads import UploadRejected

    return UploadRejected


def parser_error() -> type[Exception]:
    try:
        from app.parsers.errors import ParserError
    except ImportError:  # parsers not installed yet: nothing can raise it
        class ParserError(Exception):  # type: ignore[no-redef]
            user_message = "We couldn't read this form."
    return ParserError


# ---- parsers -----------------------------------------------------------------------------------


def is_google_form_url(url: str) -> bool | None:
    try:
        from app.parsers.google_form import is_google_form_url as _g
    except ImportError:
        return None
    return bool(_g(url))


def fetch_google_form(url: str) -> NormalisedForm:
    from app.parsers.google_form import fetch_google_form as _f

    return _run(_f(url))


def crawl_site(url: str) -> Any:
    from app.parsers.website import crawl_site as _c

    return _run(_c(url))


def fetch_page_forms(url: str) -> list[NormalisedForm]:
    """Re-fetch one page (SSRF-safe) and extract its forms (used by monitors for website forms)."""
    from app.parsers.website import extract_forms_from_html
    from app.security.ssrf import safe_fetch

    result = _run(safe_fetch(url))
    return list(extract_forms_from_html(result.text, result.final_url or url))


def ocr_paper(data: bytes, filename: str, *, title: str, llm: Any) -> tuple[NormalisedForm, list[str]]:
    from app.parsers.paper import lines_to_form, ocr_upload

    ocr = ocr_upload(data, filename)
    form = lines_to_form(ocr, title=title, llm=llm)
    warnings = list(getattr(ocr, "warnings", []) or [])
    if getattr(ocr, "had_handwriting", False):
        warnings.append("We found handwriting and ignored it. Please upload blank forms only.")
    return form, warnings


# ---- llm + classify ------------------------------------------------------------------------------


def _accepts(fn: Any, name: str) -> bool:
    try:
        return name in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def llm_client() -> Any:
    """Configured LLM client, or None (offline keyword classifier)."""
    settings = get_settings()
    if not settings.llm_enabled:
        return None
    try:
        from app.llm.client import get_llm_client
    except ImportError:
        return None
    try:
        # The DB-backed cache is passed to classify_form (see classify below), not to the client.
        return get_llm_client(settings)
    except Exception as exc:  # noqa: BLE001 - a broken provider config must not stop scans
        log.warning("LLM client unavailable (%s); using the offline classifier", type(exc).__name__)
        return None


def classify(form: NormalisedForm, llm: Any) -> ClassificationResult:
    from app.classify.service import classify_form

    kwargs: dict[str, Any] = {"llm": llm, "settings": get_settings()}
    if llm is not None and _accepts(classify_form, "cache"):
        from app.db.llm_cache import DbLLMCache

        kwargs["cache"] = DbLLMCache()
    return classify_form(form, **kwargs)


def suggest_purpose(form: NormalisedForm) -> Purpose | None:
    from app.classify.service import suggest_purpose as _s

    return _s(form)


def classify_one_field(field: FormField) -> FieldLabel:
    from app.classify.keyword_fallback import classify_field
    from app.rules.loader import load_taxonomy

    return classify_field(field, load_taxonomy())


# ---- rules -----------------------------------------------------------------------------------------


def ruleset() -> Any:
    from app.rules.loader import load_ruleset

    return load_ruleset()


def taxonomy() -> Any:
    from app.rules.loader import load_taxonomy

    return load_taxonomy()


def necessity(form: NormalisedForm, labels: list[FieldLabel], purpose: Purpose,
              answers: dict[str, bool]) -> list[FieldNecessity]:
    from app.rules.necessity import compute_necessity

    return compute_necessity(form, labels, purpose, answers, ruleset())


def field_purpose_stated(form: NormalisedForm, field: FormField, label: FieldLabel) -> bool:
    from app.rules.form_facts import field_purpose_stated as _f

    return bool(_f(form, field, label))


def run_check(ctx: CheckContext) -> CheckReport:
    from app.rules.engine import run_check as _r

    return _r(ctx)


# ---- fix ---------------------------------------------------------------------------------------------


def build_fix_bundle(form: NormalisedForm, report: CheckReport, org: OrgProfile, *, notice_url: str,
                     withdraw_url: str, request_url: str, deletion_date: date | None,
                     field_purposes: dict[str, str], llm: Any, purpose: str | None) -> FixBundle:
    from app.fix.service import build_fix_bundle as _b

    return _b(form, report, org, notice_url=notice_url, withdraw_url=withdraw_url, request_url=request_url,
              deletion_date=deletion_date, field_purposes=field_purposes, llm=llm, purpose=purpose,
              ruleset=ruleset())


async def notice_pdf(en: NoticeDocument, hi: NoticeDocument, *, title: str) -> bytes:
    from app.fix.exports import notice_pdf as _p

    return await _p(en, hi, title=title)


# ---- legal + ask -------------------------------------------------------------------------------------


def embedder() -> Any:
    from app.llm.embeddings import get_embedder

    return get_embedder(get_settings())


def load_clauses() -> list[Any]:
    from app.ask.clauses import load_clauses as _l

    return list(_l())


def lookup_ref(instrument: str, provision: str, note: str | None = None) -> Any:
    """Deterministic clause lookup for a rule reference (the note can select a Schedule item)."""
    from app.ask import clauses as _c

    if hasattr(_c, "lookup_ref"):
        return _c.lookup_ref(instrument, provision, note)
    return _c.lookup_clause(instrument, provision)


def related_clauses(own_ids: list[str], text: str, *, k: int, session: Any) -> list[Any]:
    """Nearest clauses to `text`, excluding the rule's own clauses (and their families)."""
    from app.ask import search as _s

    if hasattr(_s, "related_clauses"):
        return list(_s.related_clauses(own_ids, text, k=k, session=session, embedder=embedder()))
    return list(_s.search_clauses(text, k=k, session=session, embedder=embedder(), exclude_ids=own_ids))


def index_clauses(session: Any) -> int:
    from app.ask.search import index_clauses as _i

    return int(_i(session, embedder()))


def answer_question(question: str, *, session: Any) -> Any:
    from app.ask.answer import answer_question as _a

    return _a(question, session=session, llm=llm_client(), embedder=embedder())
