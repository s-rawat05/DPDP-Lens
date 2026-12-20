"""Exports of a generated notice: Google Form description text, HTML snippet and PDF.

All three are built from the already-sanitised notice HTML (re-sanitised here as a safety net).
The PDF is printed by headless Chromium (Playwright) with Poppins and Noto Sans Devanagari
embedded as data: URLs from app/fix/fonts (SIL Open Font License 1.1, licence files alongside).
"""

from __future__ import annotations

import base64
import html as html_lib
from functools import lru_cache
from pathlib import Path

from app.fix import notice_markdown as M
from app.fix.notice_template import HEADINGS, MARKERS
from app.schemas.fix import NoticeDocument

DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."
FONTS_DIR = Path(__file__).resolve().parent / "fonts"
_DEVANAGARI_RANGE = ("U+0900-097F,U+1CD0-1CF9,U+200C-200D,U+20A8,U+20B9,U+20F0,U+25CC,U+A830-A839,"
                     "U+A8E0-A8FF,U+11B00-11B0A")
_LATIN_RANGE = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,"
                "U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")
FONT_FACES: tuple[tuple[str, str, int, str], ...] = tuple(
    (family, f"{prefix}-{subset}-{weight}-normal.woff2", weight, rng)
    for family, prefix in (("Poppins", "poppins"), ("Noto Sans Devanagari", "noto-sans-devanagari"))
    for subset, rng in (("latin", _LATIN_RANGE), ("devanagari", _DEVANAGARI_RANGE))
    for weight in (400, 600)
)
FONT_EN = "'Poppins', 'Noto Sans Devanagari', Arial, sans-serif"
FONT_HI = "'Noto Sans Devanagari', 'Poppins', Arial, sans-serif"

SNIPPET_STYLES = {
    "h1": "font-size:20px;line-height:28px;font-weight:600;margin:0 0 12px",
    "h2": "font-size:16px;line-height:24px;font-weight:600;margin:18px 0 6px",
    "h3": "font-size:15px;line-height:22px;font-weight:600;margin:14px 0 6px",
    "p": "margin:0 0 10px",
    "ul": "margin:0 0 10px;padding-left:22px",
    "ol": "margin:0 0 10px;padding-left:22px",
    "li": "margin:0 0 4px",
    "a": "color:#B8372C;text-decoration:underline;word-break:break-all",
    "strong": "font-weight:600",
}


def _sections(notice: NoticeDocument) -> tuple[list[tuple[str, str, list[str]]], dict[str, list[tuple[str, str, list[str]]]]]:
    preamble: list[tuple[str, str, list[str]]] = []
    sections: dict[str, list[tuple[str, str, list[str]]]] = {}
    current: list[tuple[str, str, list[str]]] | None = None
    for block in M.html_blocks(notice.html):
        if block[0] == "h2":
            current = sections.setdefault(block[1], [])
        elif current is None:
            preamble.append(block)
        else:
            current.append(block)
    return preamble, sections


def _first_href(blocks: list[tuple[str, str, list[str]]]) -> str | None:
    for _, _, hrefs in blocks:
        for href in hrefs:
            if M.safe_url(href):
                return href
    return None


def google_form_description(notice_en: NoticeDocument, notice_url: str) -> str:
    """Short plain text for the Google Form description box (no disclaimer, full-notice link)."""
    _, sections = _sections(notice_en)
    heads, marks = HEADINGS["en"], MARKERS["en"]
    why = {text.split(":", 1)[0] + ":": text.split(":", 1)[1].strip()
           for _, text, _ in sections.get(heads["why"], []) if ":" in text}
    purpose, enables = why.get(marks["purpose"], ""), why.get(marks["enables"], "")
    summary = "We collect the details below only for this purpose"
    summary += f": {purpose}" if purpose else ""
    summary += f" ({enables})." if enables else "."
    url = M.safe_url(notice_url)
    summary += " Please read our full privacy notice before you submit." if url else ""
    lines = [summary, "", "What we collect:"]
    lines += [f"- {text}" for tag, text, _ in sections.get(heads["collect"], []) if tag == "li"]
    lines.append("")
    withdraw = _first_href(sections.get(heads["withdraw"], []))
    if withdraw:
        lines.append(f"Withdraw your consent at any time, as easily as you gave it: {withdraw}")
    rights = _first_href(sections.get(heads["rights"], []))
    if rights:
        lines.append(f"Ask for a summary, correction or erasure of your data, raise a grievance or nominate someone: {rights}")
    for key in ("contact", "delete"):
        blocks = sections.get(heads[key], [])
        if blocks:
            lines.append(blocks[0][1])
    if url:
        lines += ["", f"Full privacy notice (English and Hindi): {url}"]
    return "\n".join(lines).strip() + "\n"


def _disclaimer_unless_present(*fragments: str) -> str:
    if all(DISCLAIMER in f for f in fragments):
        return ""
    return f'<p style="font-size:12px;color:#6E6A78;margin:12px 0 0">{DISCLAIMER}</p>'


def html_snippet(notice_en: NoticeDocument, notice_hi: NoticeDocument, notice_url: str) -> str:
    """Self-contained <section> (inline styles, no scripts) with both languages."""
    en = M.sanitise(notice_en.html, SNIPPET_STYLES)
    hi = M.sanitise(notice_hi.html, SNIPPET_STYLES)
    url = M.safe_url(notice_url)
    link = ""
    if url:
        safe = html_lib.escape(url, quote=True)
        link = (f'<p style="font-size:13px;margin:16px 0 0">Full notice / पूरी सूचना: '
                f'<a href="{safe}" rel="noopener noreferrer" style="{SNIPPET_STYLES["a"]}">{safe}</a></p>')
    wrapper = ("max-width:720px;margin:0 auto;padding:20px 22px;border:1px solid #E2E0E6;border-radius:16px;"
               "background:#FFFFFF;color:#2B2A33;font-size:15px;line-height:1.55")
    return (
        f'<section style="{wrapper}" aria-label="Privacy notice">'
        f'<div lang="en" style="font-family:{FONT_EN}">{en}</div>'
        '<hr style="border:0;border-top:1px solid #E2E0E6;margin:22px 0">'
        f'<div lang="hi" style="font-family:{FONT_HI}">{hi}</div>'
        f"{link}{_disclaimer_unless_present(en, hi)}</section>"
    )


@lru_cache(maxsize=1)
def font_face_css() -> str:
    rules = []
    for family, filename, weight, rng in FONT_FACES:
        data = base64.b64encode((FONTS_DIR / filename).read_bytes()).decode("ascii")
        rules.append(
            f"@font-face{{font-family:'{family}';font-style:normal;font-weight:{weight};font-display:block;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2');unicode-range:{rng};}}"
        )
    return "\n".join(rules)


_PDF_CSS = f"""
body{{font-family:{FONT_EN};color:#2B2A33;font-size:11pt;line-height:1.5;margin:0}}
article[lang=hi]{{font-family:{FONT_HI};break-before:page}}
h1{{font-size:17pt;font-weight:600;margin:0 0 10pt}} h2{{font-size:12.5pt;font-weight:600;margin:14pt 0 4pt}}
h3{{font-size:11.5pt;font-weight:600}} strong{{font-weight:600}} a{{color:#B8372C;word-break:break-all}}
ul,ol{{padding-left:18pt}} li{{margin:0 0 3pt}} p{{margin:0 0 7pt}}
"""
PDF_FOOTER = (
    '<div style="width:100%;font-size:8px;color:#6E6A78;text-align:center;font-family:Arial,sans-serif;">'
    f'{DISCLAIMER} &middot; Page <span class="pageNumber"></span> of <span class="totalPages"></span></div>'
)


def pdf_document_html(notice_en: NoticeDocument, notice_hi: NoticeDocument, title: str) -> str:
    safe_title = html_lib.escape(M.one_line(title) or "Privacy notice")
    return (
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{safe_title}</title>'
        f"<style>{font_face_css()}{_PDF_CSS}</style></head><body>"
        f'<article lang="en">{M.sanitise(notice_en.html)}</article>'
        f'<article lang="hi">{M.sanitise(notice_hi.html)}</article></body></html>'
    )


async def notice_pdf(notice_en: NoticeDocument, notice_hi: NoticeDocument, *, title: str) -> bytes:
    """A4 PDF with the English then the Hindi notice; disclaimer footer on every page."""
    from playwright.async_api import async_playwright

    document = pdf_document_html(notice_en, notice_hi, title)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            context = await browser.new_context()
            context.set_default_timeout(30_000)
            page = await context.new_page()
            await page.route("**/*", lambda route: route.abort())  # nothing may be fetched
            await page.set_content(document, wait_until="load")
            await page.evaluate("document.fonts.ready.then(() => true)")
            return await page.pdf(
                format="A4", print_background=True, display_header_footer=True,
                header_template="<span></span>", footer_template=PDF_FOOTER,
                margin={"top": "16mm", "bottom": "18mm", "left": "16mm", "right": "16mm"},
            )
        finally:
            await browser.close()
