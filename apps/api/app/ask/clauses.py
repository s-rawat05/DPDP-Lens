"""Clause store (legal/clauses.json) and deterministic lookup by provision."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.schemas.legal import Clause

_INSTRUMENT_ALIASES = {
    "dpdp act 2023": "DPDP Act 2023",
    "dpdp act": "DPDP Act 2023",
    "act": "DPDP Act 2023",
    "digital personal data protection act, 2023": "DPDP Act 2023",
    "dpdp rules 2025": "DPDP Rules 2025",
    "dpdp rules": "DPDP Rules 2025",
    "rules": "DPDP Rules 2025",
    "digital personal data protection rules, 2025": "DPDP Rules 2025",
    "dpdp (removal of difficulties) order 2026": "DPDP (Removal of Difficulties) Order 2026",
    "removal of difficulties order": "DPDP (Removal of Difficulties) Order 2026",
}
_ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth"]
_ORDINAL_FORMS = {o.lower(): o for o in _ORDINALS}
_ORDINAL_FORMS.update({f"{i + 1}{s}": o for i, (o, s) in enumerate(
    zip(_ORDINALS, ["st", "nd", "rd", "th", "th", "th", "th", "th"], strict=True))})
_ORDINAL_FORMS.update({str(i + 1): o for i, o in enumerate(_ORDINALS)})
_ORDINAL_FORMS.update({r.lower(): o for r, o in zip(["I", "II", "III", "IV", "V", "VI", "VII", "VIII"], _ORDINALS,
                                                       strict=True)})

_PARENS = r"((?:\s*\(\s*[0-9A-Za-z]+\s*\))*)"
_SECTION = re.compile(r"^(?:section|sec\.?|s\.)\s*(\d+[A-Z]?)\s*" + _PARENS + r"$", re.I)
_RULE = re.compile(r"^(?:rule|r\.)\s*(\d+)\s*" + _PARENS + r"$", re.I)
_PART_ITEM = re.compile(r"^,?\s*part\s*([AB])\s*,?\s*(?:item|entry|s\.?\s*no\.?)?\s*(\d+)?\s*$", re.I)
_SCHED_A = re.compile(r"^(?:the\s+)?(\w+)\s+schedule\b(.*)$", re.I)
_SCHED_B = re.compile(r"^schedule\s+(\w+)\b(.*)$", re.I)
_ACT_SCHED = re.compile(r"^(?:the\s+)?schedule\s*(?:,?\s*item\s*(\d+))?$", re.I)


@dataclass(frozen=True)
class ClauseIndex:
    clauses: tuple[Clause, ...]
    by_id: dict[str, Clause]
    by_provision: dict[tuple[str, str], Clause]
    children: dict[str, tuple[str, ...]]


def default_clauses_path() -> Path:
    return get_settings().legal_dir / "clauses.json"


@lru_cache(maxsize=4)
def _load(path_str: str) -> ClauseIndex:
    data = json.loads(Path(path_str).read_text(encoding="utf-8"))
    clauses = tuple(Clause.model_validate(d) for d in data)
    children: dict[str, list[str]] = {}
    for c in clauses:
        if c.parent:
            children.setdefault(c.parent, []).append(c.id)
    return ClauseIndex(
        clauses=clauses,
        by_id={c.id: c for c in clauses},
        by_provision={(c.instrument, c.provision): c for c in clauses},
        children={k: tuple(v) for k, v in children.items()},
    )


def clause_index(path: Path | None = None) -> ClauseIndex:
    return _load(str((path or default_clauses_path()).resolve()))


def load_clauses(path: Path | None = None) -> list[Clause]:
    """All clauses from legal/clauses.json (cached). Returns copies so callers cannot mutate the cache."""
    return [c.model_copy() for c in clause_index(path).clauses]


def get_clause(clause_id: str, path: Path | None = None) -> Clause | None:
    c = clause_index(path).by_id.get(clause_id)
    return c.model_copy() if c else None


def normalise_instrument(instrument: str) -> str:
    key = re.sub(r"\s+", " ", instrument.strip()).lower()
    return _INSTRUMENT_ALIASES.get(key, instrument.strip())


def _parens(raw: str) -> str:
    return "".join(f"({p.lower()})" for p in re.findall(r"\(\s*([0-9A-Za-z]+)\s*\)", raw))


def _schedule(word: str, rest: str) -> str | None:
    ordinal = _ORDINAL_FORMS.get(word.lower())
    if ordinal is None:
        return None
    out = f"{ordinal} Schedule"
    m = _PART_ITEM.match(rest)
    if m and m.group(2):
        out += f" Part {m.group(1).upper()} item {m.group(2)}"
    elif rest.strip(" ,") and not m:
        return None
    return out


def normalise_provision(p: str) -> str:
    """Canonical provision label: "Sec 6(1)" / "section 6 (1)" / "S. 6(1)" -> "Section 6(1)";
    "rule 3(b)(i)" -> "Rule 3(b)(i)"; "Schedule 4" / "4th schedule" -> "Fourth Schedule";
    "Fourth Schedule, Part A, item 1" -> "Fourth Schedule Part A item 1"."""
    s = re.sub(r"\s+", " ", p.strip())
    if m := _SECTION.match(s):
        return f"Section {m.group(1).upper()}{_parens(m.group(2))}"
    if m := _RULE.match(s):
        return f"Rule {m.group(1)}{_parens(m.group(2))}"
    if m := _ACT_SCHED.match(s):
        return f"Schedule item {m.group(1)}" if m.group(1) else "Schedule"
    for rx in (_SCHED_A, _SCHED_B):
        if (m := rx.match(s)) and (out := _schedule(m.group(1), m.group(2))):
            return out
    return s


def _fallbacks(provision: str) -> list[str]:
    """Most specific first: "Section 6(1)(a)" -> [.., "Section 6(1)", "Section 6"]."""
    out = [provision]
    cur = provision
    while (m := re.match(r"^(.*\S)\([0-9A-Za-z]+\)$", cur)):
        cur = m.group(1)
        out.append(cur)
    if (m := re.match(r"^(.*Schedule) Part [AB] item \d+$", cur)) or (m := re.match(r"^(Schedule) item \d+$", cur)):
        out.append(m.group(1))
    return out


def lookup_clause(instrument: str, provision: str, path: Path | None = None) -> Clause | None:
    """Exact match on (instrument, provision), else the nearest parent provision."""
    idx = clause_index(path)
    inst = normalise_instrument(instrument)
    for cand in _fallbacks(normalise_provision(provision)):
        c = idx.by_provision.get((inst, cand))
        if c is not None:
            return c.model_copy()
    return None


def lookup_ref(instrument: str, provision: str, note: str | None = None, path: Path | None = None) -> Clause | None:
    """Like lookup_clause, but uses a rule ref's note to reach a more specific clause when one exists,
    e.g. ("Fourth Schedule", note "Part A, item 1") -> "Fourth Schedule Part A item 1"."""
    if note:
        prov = normalise_provision(provision)
        m = re.search(r"part\s*([AB])\s*,?\s*item\s*(\d+)", note, re.I)
        extra = f" Part {m.group(1).upper()} item {m.group(2)}" if m and prov.endswith("Schedule") else ""
        if not extra and re.match(r"^(Section|Rule) ", prov):
            cm = re.match(r"^\s*(?:clause|sub-section|sub-rule)?\s*((?:\(\s*[0-9A-Za-z]+\s*\))+)\s*$", note, re.I)
            extra = _parens(cm.group(1)) if cm else ""
        if extra:
            c = lookup_clause(instrument, prov + extra, path)
            if c is not None:
                return c
    return lookup_clause(instrument, provision, path)


def family_ids(clause_id: str, path: Path | None = None) -> set[str]:
    """The clause, its parent and its children (used to exclude a rule's own clauses)."""
    idx = clause_index(path)
    out = {clause_id}
    c = idx.by_id.get(clause_id)
    if c is not None and c.parent:
        out.add(c.parent)
    out.update(idx.children.get(clause_id, ()))
    return out
