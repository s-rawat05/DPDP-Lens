"""Split the English part of the DPDP Rules 2025 PDF into Rules, sub-rules and Schedules."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.ask.pdf_extract import Block, open_pdf, ruled_table_rows, text_lines
from app.ask.textnorm import join_lines
from app.schemas.legal import Clause

RULES = "DPDP Rules 2025"
RULES_FILE = "legal/dpdp_rules_2025.pdf"
RULES_URL = "https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf"
ENGLISH_MARKER = "G.S.R. 846(E)"
HEADER_CUTOFF = 55.0

ORDINALS = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH"]
_SCHEDULE = re.compile(r"^(" + "|".join(ORDINALS) + r") SCHEDULE$")
_RULE = re.compile(r"^(\d+)\.\s*(?=[A-Z])")
_SUB = re.compile(r"^\((\d+)\)\s*(?=[A-Z“\"‘])")
_FIRST_SUB = re.compile(r"[—–]\s*(\(1\)\s*(?=[A-Z“\"‘]))")
_END = re.compile(r"^\[F\. No\.")
_PART = re.compile(r"^PART ([A-Z])$")
_ITEM = re.compile(r"^(\d+)\.$")


@dataclass
class _Unit:
    number: str
    start: Block
    first: str
    blocks: list[Block] = field(default_factory=list)

    @property
    def lines(self) -> list[str]:
        return [self.first] + [b.text for b in self.blocks[1:]]


def extract_rules(path: str) -> list[Block]:
    """English body of the Rules in reading order (tables as merged rows), from G.S.R. 846(E)."""
    blocks: list[Block] = []
    started = False
    with open_pdf(path) as pdf:
        for i, page in enumerate(pdf.pages):
            if not started and ENGLISH_MARKER not in (page.extract_text() or ""):
                continue
            rows, boxes = ruled_table_rows(page, i + 1)
            lines = text_lines(page, i + 1, exclude=boxes, header_cutoff=HEADER_CUTOFF)
            if not started:
                lines = [b for b in lines if b.top >= next(x.top for x in lines if x.text.startswith(ENGLISH_MARKER))]
                started = True
            for b in sorted(lines + rows, key=lambda b: b.top):
                prev = blocks[-1] if blocks else None
                if b.kind == "row" and not b.cells[0] and prev is not None and prev.kind == "row":
                    prev.cells = [join_lines([a, c]) for a, c in zip(prev.cells, b.cells, strict=False)]
                    prev.refresh_row_text()
                else:
                    blocks.append(b)
            if any(_END.match(b.text) for b in lines):
                break
    end = next(i for i, b in enumerate(blocks) if _END.match(b.text))
    return blocks[:end]


def rules_full_text(blocks: list[Block]) -> str:
    return join_lines(b.text for b in blocks)


def _heading(unit: _Unit) -> str:
    bold = [unit.start.bold]
    if unit.start.bold == unit.start.text and len(unit.blocks) > 1:
        bold.append(unit.blocks[1].bold)
    text = join_lines(bold)
    text = re.sub(r"^\d+\.\s*", "", text)
    return re.sub(r"[\s—–-]+$", "", text)


def _split_rules(blocks: list[Block]) -> tuple[list[_Unit], int]:
    rules: list[_Unit] = []
    for i, b in enumerate(blocks):
        if _SCHEDULE.match(b.text):
            return rules, i
        m = _RULE.match(b.text)
        if m and b.bold and m.group(1) == str(len(rules) + 1):
            rules.append(_Unit(m.group(1), b, b.text, [b]))
        elif rules:
            rules[-1].blocks.append(b)
    raise ValueError("Could not find the FIRST SCHEDULE in the Rules PDF")


def _split_subrules(rule: _Unit) -> list[_Unit]:
    units: list[_Unit] = []
    for j, b in enumerate(rule.blocks):
        if not units and j < 3:
            m = _FIRST_SUB.search(b.text)
            if m:
                units.append(_Unit("1", b, b.text[m.start(1):], [b]))
                continue
            m = _SUB.match(b.text)
            if j > 0 and m and m.group(1) == "1" and rule.blocks[j - 1].text.endswith(("—", "–")):
                units.append(_Unit("1", b, b.text, [b]))
                continue
        m = _SUB.match(b.text)
        if units and m and m.group(1) == str(len(units) + 1):
            units.append(_Unit(m.group(1), b, b.text, [b]))
        elif units:
            units[-1].blocks.append(b)
    return units


def _schedule_heading(blocks: list[Block]) -> str:
    groups: list[list[str]] = []
    run: list[str] = []
    for b in blocks:
        full_bold = b.kind == "line" and b.bold == b.text and not _PART.match(b.text)
        if full_bold:
            run.append(b.text)
        elif run:
            groups.append(run)
            run = []
    if run:
        groups.append(run)
    return "; ".join(join_lines(g) for g in groups)


def _fourth_schedule_items(blocks: list[Block], parent: str, common: dict[str, str]) -> list[Clause]:
    out: list[Clause] = []
    part = ""
    for b in blocks:
        pm = _PART.match(b.text) if b.kind == "line" else None
        if pm:
            part = pm.group(1)
            continue
        im = _ITEM.match(b.cells[0]) if b.kind == "row" and b.cells else None
        if part and im:
            n = im.group(1)
            out.append(Clause(id=f"{parent}-part-{part.lower()}-item-{n}",
                              provision=f"Fourth Schedule Part {part} item {n}", parent=parent,
                              heading=f"Fourth Schedule, Part {part}", text=b.text, page=b.page, **common))
    return out


def parse_rules(blocks: list[Block]) -> list[Clause]:
    common = {"instrument": RULES, "source_url": RULES_URL, "source_file": RULES_FILE}
    rules, sched_at = _split_rules(blocks)
    clauses: list[Clause] = []
    for rule in rules:
        rid = f"rules:rule-{rule.number}"
        heading = _heading(rule)
        clauses.append(Clause(id=rid, provision=f"Rule {rule.number}", heading=heading,
                              text=join_lines(rule.lines), page=rule.start.page, **common))
        for sub in _split_subrules(rule):
            clauses.append(Clause(id=f"{rid}({sub.number})", provision=f"Rule {rule.number}({sub.number})",
                                  parent=rid, heading=heading, text=join_lines(sub.lines),
                                  page=sub.start.page, **common))
    titles = [i for i in range(sched_at, len(blocks)) if _SCHEDULE.match(blocks[i].text)]
    for k, start in enumerate(titles):
        stop = titles[k + 1] if k + 1 < len(titles) else len(blocks)
        body = blocks[start + 1: stop]
        n = ORDINALS.index(_SCHEDULE.match(blocks[start].text).group(1)) + 1  # type: ignore[union-attr]
        sid = f"rules:schedule-{n}"
        clauses.append(Clause(id=sid, provision=f"{ORDINALS[n - 1].title()} Schedule",
                              heading=_schedule_heading(body), text=join_lines(b.text for b in body),
                              page=blocks[start].page, **common))
        if n == 4:
            clauses.extend(_fourth_schedule_items(body, sid, common))
    return clauses
