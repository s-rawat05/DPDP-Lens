"""Build legal/clauses.json from the official PDFs in legal/ (deterministic).

    cd apps/api && .venv/bin/python -m app.ask.ingest

Every clause text is copied from the PDF text layer (whitespace normalised, line-break hyphens
kept). The Removal of Difficulties Order never rewrites Act text: the affected Act clauses get
`amended_by` and an `amendment_note` that quotes the Order verbatim.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.ask.ingest_act import act_full_text, extract_act, parse_act
from app.ask.ingest_rules import extract_rules, parse_rules, rules_full_text
from app.ask.pdf_extract import open_pdf, text_lines
from app.ask.textnorm import join_lines, normalise_for_match
from app.core.config import REPO_ROOT
from app.schemas.legal import Clause

log = logging.getLogger(__name__)

ROD = "DPDP (Removal of Difficulties) Order 2026"
ROD_FILE = "legal/dpdp_removal_of_difficulties_order_2026.pdf"
ROD_URL = "https://egazette.gov.in/WriteReadData/2026/276885.pdf"

_ROD_START = re.compile(r"^S\.O\. \d+\(E\)")
_ROD_END = re.compile(r"^\[F\. No\.")
_ROD_ITEM = re.compile(
    r"\((?P<item>[ivx]+)\)\s*(?P<op>in section (?P<sec>\d+), in sub-section \((?P<sub>\d+)\)"
    r"(?:, in clause \((?P<cl>[a-z])\))?(?:, in sub-clause \((?P<scl>[ivx]+)\))?, "
    r"for the words? “(?P<old>[^”]*)”.*?shall be substituted;)"
)


@dataclass
class IngestResult:
    clauses: list[Clause]
    full_texts: dict[str, str]  # source_file -> full extracted body text (same extractor)


def _rod_text(path: Path) -> tuple[str, int]:
    blocks = []
    with open_pdf(str(path)) as pdf:
        for i, page in enumerate(pdf.pages):
            blocks.extend(text_lines(page, i + 1, header_cutoff=55.0))
    start = next(i for i, b in enumerate(blocks) if _ROD_START.match(b.text))
    end = next(i for i in range(start, len(blocks)) if _ROD_END.match(blocks[i].text))
    return join_lines(b.text for b in blocks[start:end]), blocks[start].page


def _target_segment(text: str, cl: str | None, scl: str | None) -> str:
    seg = text
    for marker in (f"({cl})" if cl else None, f"({scl})" if scl else None):
        if marker:
            if marker not in seg:
                return ""
            seg = seg[seg.index(marker):]
    return re.split(r"[;.]", seg, maxsplit=1)[0] if (cl or scl) else seg


def apply_rod(act_clauses: list[Clause], rod_text: str) -> list[Clause]:
    """Mark the Act clauses the Order modifies. Raises if the Order's words are not found."""
    so_number = _ROD_START.match(rod_text).group(0)  # type: ignore[union-attr]
    title_m = re.search(r"This Order may be called the (.+?\d{4})\.", rod_text)
    title = title_m.group(1) if title_m else ROD
    by_id = {c.id: c for c in act_clauses}
    items = list(_ROD_ITEM.finditer(rod_text))
    if not items:
        raise ValueError("No operative paragraphs found in the Removal of Difficulties Order")
    for m in items:
        sub_id = f"act:section-{m['sec']}({m['sub']})"
        target = by_id.get(sub_id)
        old = normalise_for_match(m["old"]).strip(" ,")
        seg = _target_segment(target.text, m["cl"], m["scl"]) if target else ""
        if not old or old not in normalise_for_match(seg):
            raise ValueError(f"Order paragraph 2({m['item']}) does not match the Act text of {sub_id}")
        note = (f"The text above is as enacted. {so_number}, the {title}, paragraph 2({m['item']}), "
                f"provides: \"{m['op']}\"")
        for cid in (sub_id, f"act:section-{m['sec']}"):
            c = by_id[cid]
            c.amended_by = sorted(set(c.amended_by) | {so_number})
            c.amendment_note = f"{c.amendment_note} {note}".strip()
    return act_clauses


def rod_clause(rod_text: str, page: int) -> Clause:
    so_number = _ROD_START.match(rod_text).group(0)  # type: ignore[union-attr]
    title_m = re.search(r"This Order may be called the (.+?\d{4})\.", rod_text)
    return Clause(id="rod:order", instrument=ROD, provision=so_number,
                  heading=title_m.group(1) if title_m else "", text=rod_text,
                  source_url=ROD_URL, source_file=ROD_FILE, page=page)


def build(repo_root: Path = REPO_ROOT) -> IngestResult:
    act_doc = extract_act(str(repo_root / "legal/dpdp_act_2023.pdf"))
    rules_blocks = extract_rules(str(repo_root / "legal/dpdp_rules_2025.pdf"))
    rod_text, rod_page = _rod_text(repo_root / ROD_FILE)
    clauses = apply_rod(parse_act(act_doc), rod_text) + parse_rules(rules_blocks) + [rod_clause(rod_text, rod_page)]
    ids = Counter(c.id for c in clauses)
    dupes = [i for i, n in ids.items() if n > 1]
    if dupes:
        raise ValueError(f"Duplicate clause ids: {dupes}")
    empty = [c.id for c in clauses if not c.text.strip()]
    if empty:
        raise ValueError(f"Clauses with no text: {empty}")
    full = {"legal/dpdp_act_2023.pdf": act_full_text(act_doc),
            "legal/dpdp_rules_2025.pdf": rules_full_text(rules_blocks), ROD_FILE: rod_text}
    return IngestResult(clauses, full)


def write_clauses(clauses: list[Clause], path: Path) -> None:
    data = [c.model_dump() for c in clauses]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    out = REPO_ROOT / "legal" / "clauses.json"
    result = build()
    write_clauses(result.clauses, out)
    counts = Counter(c.instrument for c in result.clauses)
    for instrument, n in counts.items():
        log.info("%s: %d clauses", instrument, n)
    log.info("Wrote %d clauses to %s", len(result.clauses), out.relative_to(REPO_ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
