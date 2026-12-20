"""Split the DPDP Act 2023 PDF into Sections, sub-sections, Section 2 definitions and the Schedule."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from app.ask.pdf_extract import Block, MarginLine, margin_lines, open_pdf, text_lines, text_table_rows
from app.ask.textnorm import join_lines
from app.schemas.legal import Clause

ACT = "DPDP Act 2023"
ACT_FILE = "legal/dpdp_act_2023.pdf"
ACT_URL = "https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf"

MAIN_X = (110.0, 482.0)  # main text column; marginal notes lie outside it
HEADER_CUTOFF = 80.0  # running Gazette header sits above this
INDENT = 12.0  # first-line indent of a Section / sub-section start

_SECTION = re.compile(r"^(\d+)\.\s*(?=\S)")
_SUB = re.compile(r"\((\d+)\)\s*(?=[A-Z“\"‘])")
_DEF = re.compile(r"^\(([a-z]{1,2})\)\s*(?=“)")
_CHAPTER = re.compile(r"^CHAPTER [IVXL]+$")
_CITATION = re.compile(r"^\d+ of \d{4}\.?$")
_ROW_START = re.compile(r"^1\.\s")
_RULE_LINE = re.compile(r"^[—–-]{2,}$")


@dataclass
class ActDocument:
    blocks: list[Block]  # body text in reading order (main column + Schedule rows)
    margins: list[MarginLine]
    schedule_start: int  # index in blocks of the first Schedule block (after "THE SCHEDULE")


@dataclass
class _Unit:
    number: str
    start: Block
    first: str  # text of the first line (may start part-way into the start block)
    blocks: list[Block] = field(default_factory=list)

    @property
    def lines(self) -> list[str]:
        return [self.first] + [b.text for b in self.blocks[1:]]


def extract_act(path: str) -> ActDocument:
    blocks: list[Block] = []
    margins: list[MarginLine] = []
    schedule_start = -1
    with open_pdf(path) as pdf:
        for i, page in enumerate(pdf.pages):
            pno = i + 1
            lines = text_lines(page, pno, x_range=MAIN_X, header_cutoff=HEADER_CUTOFF)
            title = next((b for b in lines if b.text == "THE SCHEDULE"), None)
            if title is None:
                blocks.extend(lines)
                margins.extend(margin_lines(page, pno, left_max=MAIN_X[0], right_min=MAIN_X[1],
                                            header_cutoff=HEADER_CUTOFF))
                continue
            blocks.extend(b for b in lines if b.top < title.top)
            full = text_lines(page, pno, header_cutoff=HEADER_CUTOFF)
            first_row = next(b for b in full if b.top > title.top and _ROW_START.match(b.text))
            end = next(b for b in full if b.top > first_row.top and _RULE_LINE.match(b.text))
            schedule_start = len(blocks)
            blocks.extend(b for b in full if title.top < b.top < first_row.top)
            blocks.extend(text_table_rows(page, pno, first_row.top - 2, end.top - 1))
            break
    if schedule_start < 0:
        raise ValueError("Could not find THE SCHEDULE in the Act PDF")
    return ActDocument(blocks, margins, schedule_start)


def act_full_text(doc: ActDocument) -> str:
    return join_lines(b.text for b in doc.blocks)


def _body_left(blocks: list[Block]) -> float:
    """Left edge of running text: the most common line start (continuation lines)."""
    counts = Counter(round(b.x0) for b in blocks)
    return float(max(counts.items(), key=lambda kv: (kv[1], -kv[0]))[0])


def _letters() -> list[str]:
    single = [chr(c) for c in range(ord("a"), ord("z") + 1)]
    return single + ["z" + c for c in single]


def _heading(start: Block, margins: list[MarginLine], next_top: float) -> str:
    same_page = [m for m in margins if m.page == start.page and not _CITATION.match(m.text)]
    cands = [m for m in same_page if abs(m.top - start.top) <= 6]
    if not cands:
        return ""
    first = min(cands, key=lambda m: abs(m.top - start.top))
    group = [first]
    for m in sorted((m for m in same_page if m.side == first.side and m.top > first.top), key=lambda m: m.top):
        if m.top - group[-1].top > 13 or m.top >= next_top - 4:
            break
        group.append(m)
    return join_lines(m.text for m in group)


def _split_sections(blocks: list[Block]) -> list[_Unit]:
    base = _body_left(blocks)
    sections: list[_Unit] = []
    in_chapter_title = False
    for b in blocks:
        if _CHAPTER.match(b.text):
            in_chapter_title = True
            continue
        if in_chapter_title and b.text.upper() == b.text and not _SECTION.match(b.text):
            continue
        in_chapter_title = False
        m = _SECTION.match(b.text)
        expected = str(len(sections) + 1)
        if m and m.group(1) == expected and b.x0 - base >= INDENT:
            sections.append(_Unit(expected, b, b.text, [b]))
        elif sections:
            sections[-1].blocks.append(b)
    return sections


def _split_children(sec: _Unit, base: float) -> list[_Unit]:
    """Numbered sub-sections, or the lettered definitions for Section 2."""
    units: list[_Unit] = []
    letters = _letters()
    for b in sec.blocks:
        if sec.number == "2":
            m = _DEF.match(b.text)
            expected = letters[len(units)]
            if m and m.group(1) == expected:
                units.append(_Unit(expected, b, b.text, [b]))
                continue
        else:
            expected = str(len(units) + 1)
            if b is sec.start:
                lead = _SECTION.match(b.text)
                rest = b.text[lead.end():] if lead else ""
                m = _SUB.match(rest)
                if m and m.group(1) == "1":
                    units.append(_Unit("1", b, rest, [b]))
                continue
            m = _SUB.match(b.text)
            if m and m.group(1) == expected and b.x0 - base >= INDENT:
                units.append(_Unit(expected, b, b.text, [b]))
                continue
        if units:
            units[-1].blocks.append(b)
    return units


def parse_act(doc: ActDocument) -> list[Clause]:
    body = doc.blocks[: doc.schedule_start]
    base = _body_left(body)
    sections = _split_sections(body)
    clauses: list[Clause] = []
    common = {"instrument": ACT, "source_url": ACT_URL, "source_file": ACT_FILE}
    for idx, sec in enumerate(sections):
        nxt = sections[idx + 1].start if idx + 1 < len(sections) else None
        next_top = nxt.top if nxt is not None and nxt.page == sec.start.page else 1e9
        heading = _heading(sec.start, doc.margins, next_top)
        sid = f"act:section-{sec.number}"
        clauses.append(Clause(id=sid, provision=f"Section {sec.number}", heading=heading,
                              text=join_lines(sec.lines), page=sec.start.page, **common))
        for child in _split_children(sec, base):
            clauses.append(Clause(id=f"{sid}({child.number})", provision=f"Section {sec.number}({child.number})",
                                  parent=sid, heading=heading, text=join_lines(child.lines),
                                  page=child.start.page, **common))
    clauses.extend(_schedule(doc, common))
    return clauses


def _schedule(doc: ActDocument, common: dict[str, str]) -> list[Clause]:
    blocks = doc.blocks[doc.schedule_start:]
    page = blocks[0].page
    out = [Clause(id="act:schedule", provision="Schedule", heading="THE SCHEDULE",
                  text=join_lines(b.text for b in blocks), page=page, **common)]
    for b in blocks:
        if b.kind == "row" and re.match(r"^\d+\.$", b.cells[0]):
            n = b.cells[0].rstrip(".")
            out.append(Clause(id=f"act:schedule-item-{n}", provision=f"Schedule item {n}", parent="act:schedule",
                              heading="THE SCHEDULE", text=b.text, page=b.page, **common))
    return out
