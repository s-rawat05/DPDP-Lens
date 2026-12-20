"""Render an EvalResult as markdown. Every number printed here is computed from the run."""

from __future__ import annotations

import statistics
from collections.abc import Sequence

from app.rules.loader import RuleSet
from eval import metrics as M
from eval.evaluate import SYSTEM_TITLES, EvalResult, worst_misses
from eval.metrics import fmt_frac, fmt_pct, md_escape, md_table
from eval.notice import RULE3_ITEMS

DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."
PROTOCOL = "eval/PROTOCOL.md"


def header(result: EvalResult) -> list[str]:
    n = len(result.forms)
    n_sample = sum(1 for fr in result.forms if fr.lf.sample)
    if n and n_sample == n:
        line = (f"**SAMPLE (synthetic) evaluation set: {n} forms. These are not the 30 real hand-labelled forms "
                f"required by the spec; see {PROTOCOL}.**")
    elif n_sample:
        line = (f"**Evaluation set: {n} forms, of which {n_sample} are SAMPLE (synthetic) forms. Results mix real "
                f"and synthetic forms; see {PROTOCOL}.**")
    else:
        line = f"Evaluation set: {n} labelled forms (none marked sample). Labelling protocol: {PROTOCOL}."
    llm = "run" if not result.llm_status else f"not run: {result.llm_status}"
    return [
        "# DPDP Lens evaluation report", "", line, "",
        f"- Generated: {result.generated_at}",
        f"- Rules version: `{result.rules_version}`",
        f"- Primary system: {SYSTEM_TITLES[result.primary]}",
        f"- LLM baseline: {llm}",
        "- Issues are compared as (row, rule_id) pairs with result `fail` (see Method).",
        "",
    ]


def _pr_cells(c: M.PRCounts) -> list[str]:
    return [fmt_pct(c.precision), fmt_pct(c.recall), fmt_pct(c.f1), f"{c.tp} / {c.fp} / {c.fn}"]


def baselines(result: EvalResult) -> list[str]:
    rows = []
    for name in ("keyword", "keyword+gold", "llm", "llm+gold"):
        if name not in result.systems:
            rows.append([SYSTEM_TITLES[name], "not run: " + (result.llm_status or "not requested"), *[""] * 6])
            continue
        correct, total = M.accuracy(result.label_pairs(name))
        ex = result.exemption_counts(name)
        rows.append([SYSTEM_TITLES[name], fmt_frac(correct, total), *_pr_cells(result.issue_counts(name)),
                     f"{ex.tp} of {ex.tp + ex.fn} (spurious {ex.fp})", result.unclear_count(name)])
    return ["## 1. Baselines", "",
            md_table(["System", "Field-label accuracy", "Issue precision", "Issue recall", "F1",
                      "TP / FP / FN", "'Check exemption' flags matched", "Unclear results"], rows),
            "", "Rows with gold labels use the gold field labels (as if a reviewer corrected every label) and "
            "the same signals as the system above them, so the gap between the two rows is the cost of labelling "
            "errors; what remains is signal-detection or rule error. 'Unclear results' are rule results the "
            "engine could not decide (no deduction; each becomes a question for the user), summed over all forms.", ""]


def per_form(result: EvalResult) -> list[str]:
    s = result.primary
    rows = []
    for fr in result.forms:
        run = fr.runs[s]
        if run.report is None:
            rows.append([md_escape(fr.lf.id), len(fr.gold), "error: " + md_escape(run.error), "", "", "", ""])
            continue
        c = M.compare_sets(fr.gold, fr.predicted(s))
        rows.append([md_escape(fr.lf.id), len(fr.gold), c.tp, c.fp, c.fn, fmt_pct(c.precision), fmt_pct(c.recall)])
    return ["## 2. Issue detection per form (primary system)", "",
            md_table(["Form", "Gold issues", "TP", "FP (spurious)", "FN (missed)", "Precision", "Recall"], rows), ""]


def per_rule(result: EvalResult, rs: RuleSet) -> list[str]:
    rows = []
    for rule_id, c in result.per_rule(result.primary).items():
        try:
            level = rs.rule(rule_id).level
        except KeyError:
            level = "unknown rule"
        rows.append([rule_id, level, c.tp + c.fn, c.tp, c.fp, c.fn, fmt_pct(c.recall), fmt_pct(c.precision)])
    return ["## 3. Issue detection per rule (primary system)", "",
            md_table(["Rule", "Level", "Gold", "TP", "FP", "FN", "Recall", "Precision"], rows), ""]


def labelling(result: EvalResult) -> list[str]:
    s = "llm" if "llm" in result.systems else "keyword"
    pairs = result.label_pairs(s)
    correct, total = M.accuracy(pairs)
    det = M.personal_detection(pairs)
    rows = [[md_escape(t), n, fmt_frac(c, n)] for t, (c, n) in M.per_type_accuracy(pairs).items()]
    return [f"## 4. Field labelling ({SYSTEM_TITLES[s].split(' + ')[0]})", "",
            f"- Overall accuracy: {fmt_frac(correct, total)}",
            f"- Personal-data detection (any type vs non_personal): precision {fmt_pct(det.precision)}, "
            f"recall {fmt_pct(det.recall)} ({det.tp} TP, {det.fp} FP, {det.fn} FN)", "",
            "### Accuracy per gold data type", "", md_table(["Gold type", "Fields", "Correct"], rows), "",
            "### Confusion matrix (rows: gold, columns: predicted; only types that occur)", "",
            M.confusion_markdown(M.confusion(pairs)), ""]


def _ms(seconds: float) -> str:
    return f"{1000 * seconds:.1f} ms"


def timing(result: EvalResult) -> list[str]:
    s = result.primary
    rows, times = [], []
    for fr in result.forms:
        run = fr.runs[s]
        manual = (f"{fr.lf.manual_review_minutes:g} min" if fr.lf.manual_review_minutes is not None
                  else "not measured")
        fix = _ms(fr.notice.seconds) if fr.notice and not fr.notice.error else "n/a"
        rows.append([md_escape(fr.lf.id), len(fr.lf.form.fields), _ms(run.seconds), fix, manual])
        if run.report is not None:
            times.append(run.seconds)
    timed = [fr.lf.manual_review_minutes for fr in result.forms if fr.lf.manual_review_minutes is not None]
    lines = ["## 5. Time per form vs manual review", "",
             md_table(["Form", "Fields", "Pipeline (classify + check)", "Fix + notice", "Manual review"], rows), ""]
    if times:
        lines.append(f"- Pipeline time: median {_ms(statistics.median(times))}, mean {_ms(statistics.mean(times))}, "
                     f"max {_ms(max(times))} over {len(times)} forms (wall clock on this machine, after one warm-up run).")
    lines.append(f"- Manual review: {len(timed)} of {len(result.forms)} forms have a timed manual review"
                 + (f" (median {statistics.median(timed):g} min)." if timed else
                    "; manual review time is not measured yet (see the protocol)."))
    lines.append("- The human review step of the product (checking labels, answering questions) is not included.")
    return [*lines, ""]


def notice(result: EvalResult) -> list[str]:
    rows, shares, gold_exp, gold_listed = [], [], 0, 0
    for fr in result.forms:
        n = fr.notice
        if n is None or n.error:
            rows.append([md_escape(fr.lf.id), "error: " + md_escape(n.error if n else "not run"), "", ""])
            continue
        shares.append(M.ratio(n.covered_count, len(n.covered)) or 0.0)
        gold_exp += len(n.expected_items)
        gold_listed += len(n.listed_items)
        rows.append([md_escape(fr.lf.id), fmt_frac(n.covered_count, len(n.covered)),
                     ", ".join(n.missing) or "none", fmt_frac(len(n.listed_items), len(n.expected_items))])
    lines = ["## 6. Notice completeness (generated notice, EN and HI)", "",
             f"Rule 3 items checked ({len(RULE3_ITEMS)}): " + ", ".join(RULE3_ITEMS) + ".", "",
             md_table(["Form", "Rule 3 items covered", "Missing", "Gold personal fields listed"], rows), ""]
    if shares:
        lines.append(f"- Mean share of Rule 3 items covered: {fmt_pct(statistics.mean(shares))} over {len(shares)} forms.")
    lines.append(f"- Gold personal fields (kept on the corrected form) listed in the English notice: "
                 f"{fmt_frac(gold_listed, gold_exp)}. This independent check uses the gold labels; the Rule 3 "
                 "coverage above is the fix module's own check, which uses the predicted labels.")
    lines.append("- Notices were generated for a SAMPLE organisation profile with contact details (example.org).")
    return [*lines, ""]


def failures(result: EvalResult, rs: RuleSet) -> list[str]:
    misses = worst_misses(result, rs)
    c = result.issue_counts(result.primary)
    rows = [[n, md_escape(m.form_id), m.kind, md_escape(m.row), m.rule_id, md_escape(m.field_label, 50),
             md_escape(m.diagnosis, 260)] for n, m in enumerate(misses, 1)]
    return ["## 7. Failure analysis: the 5 worst misses (primary system)", "",
            f"{c.fn} missed and {c.fp} spurious (row, rule) pairs in total. Ranked by rule level "
            "(must > should > advisory), then missed before spurious.", "",
            md_table(["#", "Form", "Kind", "Row", "Rule", "Field", "Diagnosis"], rows) if rows
            else "_No misses._", ""]


def method(result: EvalResult) -> list[str]:
    lines = ["## Method", "",
             "- Gold labels: `gold.field_types` and `gold.failing_rules` in each form file, written by hand "
             "from the spec and the rule data (not from engine output). Labeller notes are in the files.",
             "- An issue is a (row, rule_id) pair whose engine result is `fail`. Field rules use the field id. "
             "Form rules use `group:<name>` even when the report shows them on an anchor field "
             "(e.g. R-CHILD-CONSENT next to a date of birth), so a labelling change does not move the issue.",
             "- `unclear`, `not_applicable` and `check_exemption` are not failures. Gold 'Check exemption' "
             "flags (`gold.check_exemption`) are compared separately (last column of the baselines table).",
             "- Necessity answers and context answers are inputs of each form (they stand in for the user's "
             "answers in the review step) and are the same for every system.",
             "- Precision, recall and accuracy are micro-averaged over all forms; `n/a` means nothing to divide by."]
    if result.unknown_rule_ids:
        lines.append("- Gold labels name rule ids that are not in the rule set: "
                     + ", ".join(md_escape(r) for r in result.unknown_rule_ids) + ".")
    errs = result.errors()
    if errs:
        lines.append("- Errors (exception type only): " + "; ".join(md_escape(e) for e in errs) + ".")
    return [*lines, ""]


def render(result: EvalResult, rs: RuleSet) -> str:
    parts: Sequence[list[str]] = (
        header(result), baselines(result), per_form(result), per_rule(result, rs), labelling(result),
        timing(result), notice(result), failures(result, rs), method(result),
    )
    body = [line for part in parts for line in part]
    return "\n".join([*body, "---", "", f"_{DISCLAIMER}_", ""])
