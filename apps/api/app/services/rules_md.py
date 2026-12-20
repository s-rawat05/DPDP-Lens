"""Generate RULES.md from the loaded rule set (rules/*.yaml). No legal text is written here:
each rule lists its references by provision, and the clause text lives in legal/clauses.json."""

from __future__ import annotations

from typing import Any

DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."


def _cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def _refs(refs: list[Any]) -> str:
    out = []
    for r in refs:
        note = f" ({r.note})" if getattr(r, "note", "") else ""
        out.append(f"{r.instrument}, {r.provision}{note}")
    return "; ".join(out)


def rules_markdown(ruleset: Any) -> str:
    rules = sorted(ruleset.rules, key=lambda r: r.id)
    verified = sum(1 for r in rules if r.verified_by)
    lines = [
        "# DPDP Lens rule list (RULES.md)",
        "",
        f"Rules version: `{ruleset.version}`. Generated from `rules/rules/*.yaml`.",
        "",
        "> **Every rule is unverified until its `verified_by` field is filled in** by a team member or a law",
        "> faculty member who has checked it against the official text in `legal/`. "
        f"Verified so far: {verified} of {len(rules)}.",
        "",
        "Pass or fail is decided only by these rules (the AI only labels form fields). The readiness score starts",
        "at 100 and subtracts 15 per failed `must` rule, 8 per `should` and 3 per `advisory` (field rules count at",
        "most twice each, floor 0). It is a score against this rule list, not a legal verdict.",
        "",
        "| Rule | Level | Scope | References | Effective from | Verified | Version |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rules:
        status = f"verified by {_cell(r.verified_by)}" if r.verified_by else "unverified"
        lines.append(f"| {r.id} | {r.level} | {r.scope} | {_cell(_refs(r.refs))} | {r.effective_from} | "
                     f"{status} | {r.version} |")
    lines.append("")
    for r in rules:
        lines += [
            f"## {r.id}: {r.title}",
            "",
            f"* Level: **{r.level}** ({r.scope} rule)",
            f"* References: {_refs(r.refs)}",
            f"* Applies if: `{r.applies_if}`",
            f"* Check: `{r.check}`",
            f"* Effective from: {r.effective_from}",
            f"* Verified: {'yes, by ' + r.verified_by if r.verified_by else 'no (unverified rule)'}",
            f"* Version: {r.version}",
            f"* Fix: {r.fix.label_en or r.fix.action} (group: {r.fix.group})",
        ]
        if r.rationale:
            lines.append(f"* Why (plain English, not legal text): {r.rationale}")
        lines.append("")
    lines += ["---", "", DISCLAIMER, ""]
    return "\n".join(lines)
