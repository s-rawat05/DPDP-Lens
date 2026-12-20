"""Layout-aware text extraction from the official PDFs (pdfplumber, pure Python).

Why pdfplumber: it gives per-character coordinates and font names, so we can
  * drop the running Gazette header,
  * separate the Act's marginal headings / citations from the main text column,
  * read bordered tables (Rules schedules) cell by cell instead of row-interleaved,
  * read the borderless penalty table of the Act by text columns,
  * detect bold headings in the Rules.
pdftotext -layout (legal/act.txt) interleaves margins and table columns into each line, and
pypdfium2 puts margin notes at the end of each page and marks line-break hyphens with U+FFFE.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import pdfplumber

from app.ask.textnorm import clean_chars, join_lines, squash

BBox = tuple[float, float, float, float]


@dataclass
class Block:
    """One line of running text, or one table row (cells read column by column)."""

    page: int  # 1-based
    top: float
    x0: float
    text: str
    bold: str = ""  # leading bold run of the line ("" if none)
    kind: str = "line"  # "line" | "row"
    cells: list[str] = field(default_factory=list)

    def refresh_row_text(self) -> None:
        self.text = " ".join(c for c in self.cells if c)


@dataclass
class MarginLine:
    page: int
    top: float
    side: str  # "left" | "right"
    text: str


def _is_bold(ch: dict[str, Any]) -> bool:
    return "Bold" in str(ch.get("fontname", ""))


def _bold_prefix(text: str, chars: Sequence[dict[str, Any]]) -> str:
    """Leading bold part of a line (pdfplumber lines carry their chars; spaces are implicit)."""
    n_bold = 0
    for ch in chars:
        if ch["text"].isspace():
            continue
        if not _is_bold(ch):
            break
        n_bold += 1
    if n_bold == 0:
        return ""
    seen = 0
    for i, c in enumerate(text):
        if not c.isspace():
            seen += 1
        if seen == n_bold:
            return text[: i + 1]
    return text


def _centre_in(obj: dict[str, Any], box: BBox) -> bool:
    cx = (obj["x0"] + obj["x1"]) / 2
    cy = (obj["top"] + obj["bottom"]) / 2
    return box[0] <= cx <= box[2] and box[1] <= cy <= box[3]


def _lines(page: Any, keep: Callable[[dict[str, Any]], bool]) -> list[dict[str, Any]]:
    filtered = page.filter(lambda o: o.get("object_type") != "char" or keep(o))
    return filtered.extract_text_lines(return_chars=True, x_tolerance=1.5, y_tolerance=3)


def text_lines(page: Any, page_no: int, *, x_range: tuple[float, float] | None = None,
               exclude: Sequence[BBox] = (), header_cutoff: float = 0.0) -> list[Block]:
    """Running-text lines of a page, optionally limited to a column and skipping table areas."""

    def keep(ch: dict[str, Any]) -> bool:
        if ch["top"] < header_cutoff:
            return False
        cx = (ch["x0"] + ch["x1"]) / 2
        if x_range is not None and not (x_range[0] <= cx <= x_range[1]):
            return False
        return not any(_centre_in(ch, b) for b in exclude)

    out: list[Block] = []
    for ln in _lines(page, keep):
        text = squash(clean_chars(ln["text"]))
        if text:
            out.append(Block(page_no, float(ln["top"]), float(ln["x0"]), text,
                             bold=_bold_prefix(text, ln["chars"])))
    return out


def margin_lines(page: Any, page_no: int, *, left_max: float, right_min: float,
                 header_cutoff: float) -> list[MarginLine]:
    """Lines printed in the left (x < left_max) or right (x > right_min) margin."""
    out: list[MarginLine] = []
    sides: tuple[tuple[str, Callable[[float], bool]], ...] = (
        ("left", lambda cx: cx < left_max), ("right", lambda cx: cx > right_min))
    for side, test in sides:
        def keep(ch: dict[str, Any], t: Callable[[float], bool] = test) -> bool:
            return bool(ch["top"] >= header_cutoff and t((ch["x0"] + ch["x1"]) / 2))
        for ln in _lines(page, keep):
            text = squash(clean_chars(ln["text"]))
            if text:
                out.append(MarginLine(page_no, float(ln["top"]), side, text))
    return out


def _cell_text(page: Any, box: BBox) -> str:
    return join_lines(ln["text"] for ln in _lines(page, lambda ch: _centre_in(ch, box)))


def ruled_table_rows(page: Any, page_no: int) -> tuple[list[Block], list[BBox]]:
    """Rows of bordered tables (pdfplumber 'lines' strategy), each cell read on its own."""
    rows: list[Block] = []
    boxes: list[BBox] = []
    for table in page.find_tables():
        boxes.append(tuple(table.bbox))  # type: ignore[arg-type]
        for row in table.rows:
            cells = [(_cell_text(page, tuple(c)) if c is not None else "") for c in row.cells]
            if not any(cells):
                continue
            blk = Block(page_no, float(row.bbox[1]), float(row.bbox[0]), "", kind="row", cells=cells)
            blk.refresh_row_text()
            rows.append(blk)
    return rows, boxes


_ROW_NUMBER = re.compile(r"^\d+\.$")


def text_table_rows(page: Any, page_no: int, top: float, bottom: float, min_gap: float = 8.0) -> list[Block]:
    """Rows of a borderless table between `top` and `bottom`: columns are found from vertical
    whitespace gaps, rows start where the first column holds a serial number ("1.")."""
    words = [w for w in page.extract_words(x_tolerance=1.5, keep_blank_chars=False)
             if top <= w["top"] < bottom]
    if not words:
        return []
    lo, hi = int(min(w["x0"] for w in words)), int(max(w["x1"] for w in words)) + 1
    covered = [False] * (hi - lo + 1)
    for w in words:
        for x in range(int(w["x0"]) - lo, int(w["x1"]) - lo + 1):
            covered[x] = True
    edges: list[float] = [float(lo)]
    gap_start: int | None = None
    for i, c in enumerate(covered):
        if not c and gap_start is None:
            gap_start = i
        elif c and gap_start is not None:
            if i - gap_start >= min_gap:
                edges.append(lo + (gap_start + i) / 2)
            gap_start = None
    edges.append(float(hi))
    starts = sorted({round(w["top"], 1) for w in words
                     if _ROW_NUMBER.match(w["text"]) and w["x0"] < edges[1]})
    rows: list[Block] = []
    for i, row_top in enumerate(starts):
        row_bottom = starts[i + 1] - 2 if i + 1 < len(starts) else bottom
        cells = []
        for col in range(len(edges) - 1):
            box = (edges[col], row_top - 2, edges[col + 1], row_bottom)
            cells.append(_cell_text(page, box))
        blk = Block(page_no, row_top, edges[0], "", kind="row", cells=cells)
        blk.refresh_row_text()
        rows.append(blk)
    return rows


def open_pdf(path: str) -> Any:
    return pdfplumber.open(path)
