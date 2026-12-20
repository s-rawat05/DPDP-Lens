"""Notice builder: slots from the corrected form + org profile, EN/HI rendering, Rule 3 coverage.

Every slot value is untrusted and escaped (app.fix.notice_markdown). The HTML is rendered from
Markdown with raw HTML disabled, then sanitised with nh3; LLM output is never rendered as HTML.
In the Hindi notice, short organisation-typed prose (purpose, what it enables, item purposes) stays
in English unless an LLM translates it; either way the slot is listed in review_translation_slots.
Names (organisation, contact, DPO), the form title and form labels are quoted as typed.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal
from zoneinfo import ZoneInfo

from app.fix import notice_markdown as M
from app.fix.fix_data import fix_data_from
from app.fix.form_fixer import build_corrected_form
from app.fix.notice_items import final_data_items, item_slot
from app.fix.notice_template import (
    HEADINGS,
    HINDI_MONTHS,
    MARKERS,
    MISSING,
    MISSING_NAMES,
    fill,
    load_template,
)
from app.fix.report_view import view_report
from app.fix.translate import translate_to_hindi
from app.schemas.check import CheckReport
from app.schemas.fix import CorrectedForm, NoticeDocument, NoticeSlots, Rule3Coverage
from app.schemas.form import NormalisedForm
from app.schemas.org import OrgProfile

if TYPE_CHECKING:
    from app.llm.client import LLMClient

EN_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
             "October", "November", "December")
LANGUAGE_NOTE_EN = "This notice is available in English and Hindi. Use the language switch on the notice page."
BOARD_TEXT_EN = (
    "If you are not satisfied with our reply to your grievance, you can complain to the Data Protection "
    "Board of India. Please use our grievance process first (Section 13(3) of the Act)."
)
CHILD_RULES = ("R-CHILD-CONSENT", "R-CHILD-TRACKING")
IST = ZoneInfo("Asia/Kolkata")
_LATIN = re.compile(r"[A-Za-z]")


def default_deletion_date(org: OrgProfile, today: date | None = None) -> date:
    """Today (India time) plus the organisation's default retention period."""
    start = today or datetime.now(IST).date()
    return start + timedelta(days=max(0, int(org.default_retention_days)))


def format_date_en(d: date) -> str:
    return f"{d.day} {EN_MONTHS[d.month - 1]} {d.year}"


def _date_hi(text: str) -> str:
    m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]+) (\d{4})", text.strip())
    if m and m.group(2) in EN_MONTHS:
        return f"{int(m.group(1))} {HINDI_MONTHS[EN_MONTHS.index(m.group(2))]} {m.group(3)}"
    return text


def build_notice_slots(
    form: NormalisedForm,
    report: CheckReport,
    org: OrgProfile,
    *,
    notice_url: str,
    withdraw_url: str,
    request_url: str,
    deletion_date: date | None = None,
    field_purposes: dict[str, str] | None = None,
    purpose: str | None = None,
    corrected_form: CorrectedForm | None = None,
    ruleset: Any | None = None,
) -> NoticeSlots:
    """Slots from the corrected form's FINAL personal fields, the org profile and the links."""
    data = fix_data_from(ruleset)
    view = view_report(report)
    purposes = dict(field_purposes or {})
    corrected = corrected_form or build_corrected_form(form, report, data, field_purposes=purposes)
    info = data.purpose_info(str(purpose)) if purpose else None
    known = info is not None and info.key != "other"
    items = final_data_items(form, view, corrected, data, purposes, info)
    children = any(view.rule_result(r) in ("fail", "pass", "check_exemption") for r in CHILD_RULES)
    children = children or any(i["data_type"] == "parent_guardian_details" and not i["field_id"] for i in items)
    return NoticeSlots(
        org_name=M.one_line(org.name),
        form_title=M.one_line(form.title),
        data_items=items,
        purpose=info.label_en if known and info else "",
        enables=info.enables_en if known and info else "",
        notice_url=notice_url.strip(),
        withdraw_url=withdraw_url.strip(),
        request_url=request_url.strip(),
        contact_name=M.one_line(org.contact_name),
        contact_email=org.contact_email.strip(),
        contact_phone=M.one_line(org.contact_phone),
        dpo_name=M.one_line(org.dpo_name),
        grievance_days=int(org.request_response_days),
        deletion_date=format_date_en(deletion_date or default_deletion_date(org)),
        language_note=LANGUAGE_NOTE_EN,
        board_complaint_text=BOARD_TEXT_EN,
        children_block=children,
    )


def missing_slots(slots: NoticeSlots) -> list[str]:
    """Required slots that are empty or invalid, plus item purposes still showing a placeholder."""
    missing = [name for name in ("org_name", "form_title") if not M.one_line(getattr(slots, name))]
    if not slots.data_items:
        missing.append("data_items")
    missing += [name for name in ("purpose", "enables") if not M.one_line(getattr(slots, name))]
    missing += [n for n in ("notice_url", "withdraw_url", "request_url") if not M.safe_url(getattr(slots, n))]
    if not M.safe_email(slots.contact_email):
        missing.append("contact_email")
    if not M.one_line(slots.deletion_date):
        missing.append("deletion_date")
    missing += [item_slot(i, n) for n, i in enumerate(slots.data_items) if i.get("purpose_source") == "placeholder"]
    return missing


def _placeholder(name: str, lang: str) -> str:
    return M.escape_md(MISSING[lang].format(name=MISSING_NAMES[lang].get(name, name)))


def _hindi_prose(slots: NoticeSlots, llm: LLMClient | None) -> tuple[dict[str, str], list[str]]:
    """Hindi values for prose slots: known Hindi drafts, else LLM translation, else English."""
    data = fix_data_from(None)
    chosen: dict[str, str] = {}
    english: dict[str, str] = {}
    for name in ("purpose", "enables"):
        en = M.one_line(getattr(slots, name))
        hi = M.one_line(getattr(slots, f"{name}_hi", ""))  # used if the schema gains *_hi slots
        if not hi and en:
            hi = data.hindi_for(en) or ""
        if hi and not _LATIN.search(hi):
            chosen[name] = hi
        elif en:
            english[name] = en
    for n, item in enumerate(slots.data_items):
        key = item_slot(item, n)
        hi = M.one_line(item.get("purpose_hi", ""))
        en = M.one_line(item.get("purpose", ""))
        if hi and not _LATIN.search(hi):
            chosen[key] = hi
        elif hi or en:
            english[key] = hi or en
    english = {k: v for k, v in english.items() if _LATIN.search(v)}  # e.g. Hindi typed by the org
    translated = translate_to_hindi(english, llm)
    for key, en in english.items():
        chosen[key] = translated.get(key, en)
    return chosen, list(english)


def _items_md(slots: NoticeSlots, lang: str, prose: dict[str, str]) -> str:
    lines = []
    for n, item in enumerate(slots.data_items):
        label, purpose = item.get("label", ""), prose.get(item_slot(item, n), item.get("purpose", ""))
        if lang == "hi":
            if item.get("label_hi"):
                head = f"**{M.escape_md(item['label_hi'])}** ({M.escape_md(item.get('type_hi', ''))})"
            else:
                head = f"**{M.escape_md(item.get('type_hi', ''))}** (फ़ॉर्म पर: “{M.escape_md(label)}”)"
        elif label.casefold() == item.get("type_en", "").casefold():
            head = f"**{M.escape_md(label)}**"
        else:
            head = f"**{M.escape_md(label)}** ({M.escape_md(item.get('type_en', ''))})"
        lines.append(f"- {head}: {M.escape_md(purpose)}")
    return "\n".join(lines)


def render_notice(slots: NoticeSlots, lang: Literal["en", "hi"], *, llm: LLMClient | None = None) -> NoticeDocument:
    if lang not in ("en", "hi"):
        raise ValueError(f"Unsupported notice language: {lang}")
    review: list[str] = []
    if lang == "hi":
        prose, review = _hindi_prose(slots, llm)
    else:
        prose = {"purpose": slots.purpose, "enables": slots.enables}
        prose.update({item_slot(i, n): i.get("purpose", "") for n, i in enumerate(slots.data_items)})

    def text(value: str, name: str) -> str:
        return M.escape_md(value) if M.one_line(value) else _placeholder(name, lang)

    def link(name: str) -> str:
        url = M.safe_url(getattr(slots, name))
        return M.md_link(url) if url else _placeholder(name, lang)

    email = M.safe_email(slots.contact_email)
    deletion = _date_hi(slots.deletion_date) if lang == "hi" else slots.deletion_date
    values = {
        "org_name": text(slots.org_name, "org_name"),
        "form_title": text(slots.form_title, "form_title"),
        "purpose": text(prose.get("purpose", ""), "purpose"),
        "enables": text(prose.get("enables", ""), "enables"),
        "notice_url": link("notice_url"),
        "withdraw_url": link("withdraw_url"),
        "request_url": link("request_url"),
        "contact_email": M.md_mailto(email) if email else _placeholder("contact_email", lang),
        "contact_phone": M.escape_md(slots.contact_phone),
        "contact_name": M.escape_md(slots.contact_name),
        "dpo_name": M.escape_md(slots.dpo_name),
        "grievance_days": str(int(slots.grievance_days)),
        "deletion_date": text(deletion, "deletion_date"),
        "language_note": M.escape_md(slots.language_note or LANGUAGE_NOTE_EN),
        "board_complaint_text": M.escape_md(slots.board_complaint_text or BOARD_TEXT_EN),
        "data_items": _items_md(slots, lang, prose) or _placeholder("data_items", lang),
    }
    flags = {
        "children_block": bool(slots.children_block),
        "contact_phone": bool(M.one_line(slots.contact_phone)),
        "contact_name": bool(M.one_line(slots.contact_name)),
        "dpo_name": bool(M.one_line(slots.dpo_name)),
    }
    markdown = fill(load_template(lang), values, flags)
    html = M.render_html(markdown)
    return NoticeDocument(lang=lang, markdown=markdown, html=html, plain_text=M.html_to_text(html),
                          review_translation_slots=review, missing_slots=missing_slots(slots))


def _marker_value(text: str, marker: str) -> str:
    for line in text.splitlines():
        if marker in line:
            return line.split(marker, 1)[1].strip()
    return ""


def rule3_coverage(notice: NoticeDocument, slots: NoticeSlots) -> Rule3Coverage:
    """Each item is true only if its content is actually present in the rendered notice."""
    lang = notice.lang if notice.lang in HEADINGS else "en"
    text, heads, marks = notice.plain_text, HEADINGS[lang], MARKERS[lang]
    hrefs = set(M.html_hrefs(notice.html))

    def linked(url: str) -> bool:
        safe = M.safe_url(url)
        return bool(safe) and M.normalised_href(safe or "") in hrefs

    def stated(marker: str) -> bool:
        value = _marker_value(text, marker)
        return bool(value) and not value.startswith("[")

    def item_shown(item: dict[str, str]) -> bool:
        label = (item.get("label_hi") if lang == "hi" else "") or item.get("label") or ""
        return bool(label) and label in text

    result = {
        "itemised_personal_data": heads["collect"] in text and bool(slots.data_items)
        and all(item_shown(i) for i in slots.data_items),
        "specified_purpose": heads["why"] in text and stated(marks["purpose"]),
        "goods_services_or_uses": heads["why"] in text and stated(marks["enables"]),
        "communication_link": linked(slots.notice_url),
        "withdraw_consent": heads["withdraw"] in text and linked(slots.withdraw_url),
        "exercise_rights": heads["rights"] in text and linked(slots.request_url),
        "complaint_to_board": heads["board"] in text and marks["board"] in text,
    }
    return Rule3Coverage(**result, missing=[k for k, ok in result.items() if not ok])


def combine_coverage(*coverages: Rule3Coverage) -> Rule3Coverage:
    """An item is covered only if every given notice (e.g. EN and HI) covers it."""
    keys = [k for k in Rule3Coverage.model_fields if k != "missing"]
    result = {k: all(getattr(c, k) for c in coverages) for k in keys}
    return Rule3Coverage(**result, missing=[k for k in keys if not result[k]])


def notice_version_hash(en: NoticeDocument, hi: NoticeDocument) -> str:
    return hashlib.sha256((en.markdown + "\n---\n" + hi.markdown).encode("utf-8")).hexdigest()
