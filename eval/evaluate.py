"""Run every system on every labelled form and compute the metrics (no formatting here)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.rules.loader import RuleSet, load_ruleset
from app.rules.scoring import POINTS
from eval import metrics as M
from eval.dataset import GROUP_PREFIX, LabelledForm
from eval.notice import NoticeResult, notice_completeness
from eval.systems import (
    EXEMPT,
    FLAG,
    SystemRun,
    describe_finding,
    finding_at,
    gold_pairs,
    pairs_with_result,
    run_keyword,
    run_llm,
    run_with_gold_labels,
)

if TYPE_CHECKING:
    from app.llm.client import LLMClient

SYSTEM_TITLES: dict[str, str] = {
    "keyword": "Keyword classifier + rule engine (offline pipeline)",
    "keyword+gold": "Engine with gold labels (keyword signals, labels corrected)",
    "llm": "LLM labeller + keyword detectors + rule engine",
    "llm+gold": "Engine with gold labels (LLM signals, labels corrected)",
}
GOLD_OF = {"keyword": "keyword+gold", "llm": "llm+gold"}


@dataclass
class FormResult:
    lf: LabelledForm
    gold: set[M.Pair]
    gold_exempt: set[M.Pair]
    runs: dict[str, SystemRun] = field(default_factory=dict)
    notice: NoticeResult | None = None

    def predicted(self, system: str) -> set[M.Pair]:
        return pairs_with_result(self.runs[system].report, FLAG)

    def predicted_exempt(self, system: str) -> set[M.Pair]:
        return pairs_with_result(self.runs[system].report, EXEMPT)


@dataclass
class Miss:
    form_id: str
    row: str
    rule_id: str
    kind: str  # "missed" | "spurious"
    weight: int
    field_label: str
    gold_type: str
    predicted_type: str
    diagnosis: str
    fixed_by_gold_labels: bool


@dataclass
class EvalResult:
    forms: list[FormResult]
    systems: list[str]
    primary: str
    llm_status: str  # "" when the LLM systems ran, else a plain reason
    rules_version: str
    unknown_rule_ids: list[str]
    generated_at: str

    def issue_counts(self, system: str) -> M.PRCounts:
        return M.micro_counts((fr.gold, fr.predicted(system)) for fr in self.forms)

    def exemption_counts(self, system: str) -> M.PRCounts:
        return M.micro_counts((fr.gold_exempt, fr.predicted_exempt(system)) for fr in self.forms)

    def unclear_count(self, system: str) -> int:
        """Rule results the engine could not decide (each becomes a question for the user)."""
        return sum(len(pairs_with_result(fr.runs[system].report, "unclear")) for fr in self.forms)

    def per_rule(self, system: str) -> dict[str, M.PRCounts]:
        return M.per_rule_counts((fr.gold, fr.predicted(system)) for fr in self.forms)

    def label_pairs(self, system: str) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for fr in self.forms:
            gold = {k: v.value for k, v in fr.lf.gold_types.items()}
            out += M.label_pairs(gold, fr.runs[system].labels)
        return out

    def errors(self) -> list[str]:
        return [f"{fr.lf.id} / {name}: {run.error}" for fr in self.forms for name, run in fr.runs.items() if run.error]


def _weight(rs: RuleSet, rule_id: str) -> int:
    try:
        return POINTS.get(rs.rule(rule_id).level, 0)
    except KeyError:
        return 0


def _diagnosis(fr: FormResult, row: str, rule_id: str, kind: str, system: str) -> tuple[str, bool]:
    run, gold_run = fr.runs[system], fr.runs[GOLD_OF[system]]
    in_gold_run = (row, rule_id) in pairs_with_result(gold_run.report, FLAG)
    fixed = in_gold_run == (kind == "missed")
    text = describe_finding(finding_at(run.report, row, rule_id))
    if not row.startswith(GROUP_PREFIX):
        g, p = fr.lf.gold_types[row].value, run.labels.get(row, "(no label)")
        if g != p:
            text = f"labelled {p}, gold {g}; " + text
    cause = "labelling error (correct with gold labels)" if fixed else "signal or rule error (also wrong with gold labels)"
    return f"{cause}: {text}", fixed


def worst_misses(result: EvalResult, rs: RuleSet, k: int = 5) -> list[Miss]:
    """Missed and spurious (row, rule) pairs of the primary system, worst first.

    Order: rule level weight (must > should > advisory, the scoring points), then missed before
    spurious (a missed issue is worse for a compliance aid), then form and row order.
    """
    system = result.primary
    out: list[Miss] = []
    for fr in result.forms:
        if fr.runs[system].report is None:
            continue
        pred = fr.predicted(system)
        for kind, pairs in (("missed", fr.gold - pred), ("spurious", pred - fr.gold)):
            for row, rule_id in sorted(pairs):
                diag, fixed = _diagnosis(fr, row, rule_id, kind, system)
                is_field = not row.startswith(GROUP_PREFIX)
                out.append(Miss(
                    form_id=fr.lf.id, row=row, rule_id=rule_id, kind=kind, weight=_weight(rs, rule_id),
                    field_label=fr.lf.field_label(row) if is_field else f"Whole form ({row.removeprefix(GROUP_PREFIX)})",
                    gold_type=fr.lf.gold_types[row].value if is_field else "",
                    predicted_type=fr.runs[system].labels.get(row, "") if is_field else "",
                    diagnosis=diag, fixed_by_gold_labels=fixed,
                ))
    order = {fr.lf.id: n for n, fr in enumerate(result.forms)}
    out.sort(key=lambda m: (-m.weight, m.kind != "missed", order[m.form_id], m.row, m.rule_id))
    return out[:k]


def evaluate(forms: list[LabelledForm], *, llm: LLMClient | None = None, llm_status: str = "",
             with_notice: bool = True) -> EvalResult:
    rs = load_ruleset()
    known = {r.id for r in rs.rules}
    unknown = sorted({i.rule_id for lf in forms for i in lf.gold_failing + lf.gold_exemptions} - known)
    if forms:  # warm-up (rule, taxonomy and template loading); not timed
        warm_run, _ = run_keyword(forms[0])
        if with_notice:
            notice_completeness(forms[0], warm_run.report)
    systems = ["keyword", "keyword+gold"] + (["llm", "llm+gold"] if llm is not None else [])
    primary = "llm" if llm is not None else "keyword"
    results: list[FormResult] = []
    for lf in forms:
        fr = FormResult(lf=lf, gold=gold_pairs(lf.gold_failing, rs), gold_exempt=gold_pairs(lf.gold_exemptions, rs))
        kw_run, kw_cls = run_keyword(lf)
        fr.runs["keyword"] = kw_run
        fr.runs["keyword+gold"] = run_with_gold_labels(lf, kw_cls, "keyword+gold", rs)
        if llm is not None:
            llm_run_, llm_cls = run_llm(lf, llm)
            fr.runs["llm"] = llm_run_
            fr.runs["llm+gold"] = run_with_gold_labels(lf, llm_cls, "llm+gold", rs)
        if with_notice:
            fr.notice = notice_completeness(lf, fr.runs[primary].report)
        results.append(fr)
    return EvalResult(
        forms=results, systems=systems, primary=primary, llm_status=llm_status, rules_version=rs.version,
        unknown_rule_ids=unknown, generated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
    )
