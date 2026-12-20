"""Pure metric functions for the evaluation harness (no app imports, easy to unit test).

An "issue" is a (row, rule_id) pair: row is a field_id or "group:<name>" (see eval/PROTOCOL.md).
Undefined ratios (nothing to divide by) are None and print as "n/a", never as a made-up number.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

Pair = tuple[str, str]  # (row, rule_id)


def ratio(num: int, den: int) -> float | None:
    return num / den if den else None


@dataclass(frozen=True)
class PRCounts:
    """True positives, false positives (spurious) and false negatives (missed)."""

    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float | None:
        return ratio(self.tp, self.tp + self.fp)

    @property
    def recall(self) -> float | None:
        return ratio(self.tp, self.tp + self.fn)

    @property
    def f1(self) -> float | None:
        p, r = self.precision, self.recall
        if p is None or r is None or p + r == 0:
            return None
        return 2 * p * r / (p + r)

    def __add__(self, other: PRCounts) -> PRCounts:
        return PRCounts(self.tp + other.tp, self.fp + other.fp, self.fn + other.fn)


def compare_sets(gold: Iterable[Pair], predicted: Iterable[Pair]) -> PRCounts:
    g, p = set(gold), set(predicted)
    return PRCounts(tp=len(g & p), fp=len(p - g), fn=len(g - p))


def micro_counts(per_form: Iterable[tuple[Iterable[Pair], Iterable[Pair]]]) -> PRCounts:
    """Sum of per-form counts (pairs are only compared within the same form)."""
    total = PRCounts()
    for gold, pred in per_form:
        total = total + compare_sets(gold, pred)
    return total


def per_rule_counts(per_form: Iterable[tuple[Iterable[Pair], Iterable[Pair]]]) -> dict[str, PRCounts]:
    """PRCounts per rule_id, summed over forms."""
    out: dict[str, PRCounts] = {}
    for gold, pred in per_form:
        g, p = set(gold), set(pred)
        for rule in {r for _, r in g | p}:
            gr = {x for x in g if x[1] == rule}
            pr = {x for x in p if x[1] == rule}
            out[rule] = out.get(rule, PRCounts()) + compare_sets(gr, pr)
    return dict(sorted(out.items()))


# ---- Field labelling ---------------------------------------------------------------------


def label_pairs(gold: Mapping[str, str], predicted: Mapping[str, str], missing: str = "(no label)") -> list[tuple[str, str]]:
    """(gold type, predicted type) for every gold field; a field the system did not label gets `missing`."""
    return [(g, predicted.get(fid, missing)) for fid, g in gold.items()]


def accuracy(pairs: Sequence[tuple[str, str]]) -> tuple[int, int]:
    """(correct, total)."""
    return sum(1 for g, p in pairs if g == p), len(pairs)


def per_type_accuracy(pairs: Iterable[tuple[str, str]]) -> dict[str, tuple[int, int]]:
    """Gold type -> (correct, total). This is per-type recall of the labeller."""
    out: dict[str, list[int]] = {}
    for g, p in pairs:
        c = out.setdefault(g, [0, 0])
        c[0] += int(g == p)
        c[1] += 1
    return {k: (v[0], v[1]) for k, v in sorted(out.items())}


def confusion(pairs: Iterable[tuple[str, str]]) -> dict[str, Counter[str]]:
    """gold type -> Counter(predicted type)."""
    out: dict[str, Counter[str]] = {}
    for g, p in pairs:
        out.setdefault(g, Counter())[p] += 1
    return out


def confusion_types(matrix: Mapping[str, Counter[str]]) -> list[str]:
    """Every type that occurs as gold or predicted, sorted."""
    types = set(matrix)
    for row in matrix.values():
        types |= {t for t, n in row.items() if n}
    return sorted(types)


def personal_detection(pairs: Iterable[tuple[str, str]], non_personal: str = "non_personal") -> PRCounts:
    """Personal-data detection as a yes/no task: any type other than `non_personal` counts as personal."""
    tp = fp = fn = 0
    for g, p in pairs:
        g_pos, p_pos = g != non_personal, p != non_personal
        tp += int(g_pos and p_pos)
        fp += int(p_pos and not g_pos)
        fn += int(g_pos and not p_pos)
    return PRCounts(tp, fp, fn)


# ---- Inter-labeller agreement ------------------------------------------------------------


def cohen_kappa(pairs: Sequence[tuple[str, str]]) -> float | None:
    """Cohen's kappa for two labellers' categorical labels; None if undefined (no items, or chance = 1)."""
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(1 for a, b in pairs if a == b) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in ca) / (n * n)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def positive_agreement(a: Iterable[Pair], b: Iterable[Pair]) -> float | None:
    """2|A and B| / (|A| + |B|): agreement on flagged issues when there is no fixed list of negatives."""
    sa, sb = set(a), set(b)
    return ratio(2 * len(sa & sb), len(sa) + len(sb))


# ---- Formatting --------------------------------------------------------------------------


def fmt_pct(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None else f"{100 * x:.{digits}f}%"


def fmt_frac(num: int, den: int) -> str:
    return f"{num}/{den} ({fmt_pct(ratio(num, den))})"


def md_escape(text: object, limit: int | None = None) -> str:
    """Make untrusted text safe inside a markdown table cell (no pipes, newlines, HTML or code spans)."""
    s = " ".join(str(text).split())
    if limit is not None and len(s) > limit:
        s = s[: max(0, limit - 3)].rstrip() + "..."
    for ch, rep in (("\\", "\\\\"), ("|", "\\|"), ("`", "'"), ("<", "&lt;"), (">", "&gt;"), ("*", "\\*"),
                    ("_", "\\_"), ("[", "\\["), ("]", "\\]")):
        s = s.replace(ch, rep)
    return s


def md_table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def confusion_markdown(matrix: Mapping[str, Counter[str]]) -> str:
    """Rows = gold type, columns = predicted type; only types that occur. Empty cells are blank."""
    types = confusion_types(matrix)
    if not types:
        return "_No labelled fields._"
    rows = []
    for g in types:
        counts = matrix.get(g, Counter())
        rows.append([f"**{md_escape(g)}**", *[str(counts[p]) if counts[p] else "" for p in types]])
    return md_table(["gold \\ predicted", *[md_escape(t) for t in types]], rows)
