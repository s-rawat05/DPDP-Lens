"""Evaluation harness: the SAMPLE label files, dataset validation and a smoke run on 2 forms.

No network: the LLM path is exercised with a fake client that returns the gold labels.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

FORMS_DIR = REPO_ROOT / "eval" / "forms"
SMOKE_FORMS = ("01_coaching_enquiry.json", "12_prompt_injection.json")
HEADER_2 = ("SAMPLE (synthetic) evaluation set: 2 forms. These are not the 30 real hand-labelled forms "
            "required by the spec; see eval/PROTOCOL.md.")


def _app_modules() -> None:
    for mod in ("app.classify.service", "app.rules.engine", "app.rules.loader", "app.pipeline", "app.fix.service"):
        pytest.importorskip(mod)


def _two_forms(tmp_path: Path) -> Path:
    d = tmp_path / "forms"
    d.mkdir()
    for name in SMOKE_FORMS:
        shutil.copy(FORMS_DIR / name, d / name)
    return d


# ---- The bundled SAMPLE set ------------------------------------------------------------------


def test_sample_forms_are_labelled_synthetic_and_valid() -> None:
    from eval.dataset import load_dataset

    forms = load_dataset(FORMS_DIR)
    assert len(forms) == len(list(FORMS_DIR.glob("*.json"))) == 12
    for lf in forms:
        raw = json.loads(lf.path.read_text(encoding="utf-8"))
        assert raw["sample"] is True and raw["_comment"].startswith("SAMPLE (synthetic)"), lf.id
        assert "manual_review_minutes" not in raw["gold"], "manual reviews have not been timed"
        assert lf.form.structure_hash
        # only invented example.org / example.edu addresses, no other emails or URLs
        text = lf.path.read_text(encoding="utf-8")
        for email in re.findall(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", text):
            assert email.endswith(("example.org", "example.edu")), (lf.id, email)
        for host in re.findall(r"https?://([^/\"\s]+)", text):
            assert host.endswith(("example.org", "example.edu")), (lf.id, host)
    assert any(lf.form.source_type.value == "paper" for lf in forms)
    assert any(re.search(r"[\u0900-\u097F]", lf.form.title) for lf in forms)  # a Hindi form


def test_gold_rule_ids_exist_in_the_rule_set() -> None:
    pytest.importorskip("app.rules.loader")
    from eval.dataset import load_dataset

    from app.rules.loader import load_ruleset

    known = {r.id for r in load_ruleset().rules}
    for lf in load_dataset(FORMS_DIR):
        for issue in lf.gold_failing + lf.gold_exemptions:
            assert issue.rule_id in known, (lf.id, issue)


def test_dataset_rejects_malformed_labels(tmp_path: Path) -> None:
    from eval.dataset import DatasetError, load_dataset, parse_labelled_form

    good: dict[str, Any] = json.loads((FORMS_DIR / SMOKE_FORMS[1]).read_text(encoding="utf-8"))
    bad = json.loads(json.dumps(good))
    del bad["gold"]["field_types"]["f1"]
    with pytest.raises(DatasetError, match="every field"):
        parse_labelled_form(bad, tmp_path / "x.json")
    bad = json.loads(json.dumps(good))
    bad["gold"]["failing_rules"].append({"row": "f99", "rule_id": "R-NECESSITY"})
    with pytest.raises(DatasetError, match="f99"):
        parse_labelled_form(bad, tmp_path / "x.json")
    bad = json.loads(json.dumps(good))
    bad["gold"]["field_types"]["f1"] = "shoe_size"
    with pytest.raises(DatasetError, match="unknown data type"):
        parse_labelled_form(bad, tmp_path / "x.json")
    with pytest.raises(DatasetError, match="No labelled forms"):
        load_dataset(tmp_path)


def test_form_rules_are_compared_at_their_group() -> None:
    pytest.importorskip("app.rules.loader")
    from eval.systems import canonical_row

    from app.rules.loader import load_ruleset

    rs = load_ruleset()
    assert canonical_row("R-CHILD-CONSENT", "f4", rs) == "group:children"  # anchored on the DOB row
    assert canonical_row("R-NOTICE-PRESENT", "group:notice", rs) == "group:notice"
    assert canonical_row("R-NECESSITY", "f6", rs) == "f6"


# ---- Smoke runs ------------------------------------------------------------------------------


def test_harness_runs_on_two_forms(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _app_modules()
    from eval.dataset import load_dataset
    from eval.evaluate import evaluate
    from eval.metrics import fmt_pct
    from eval.run import main

    forms_dir, out = _two_forms(tmp_path), tmp_path / "report.md"
    assert main(["--forms-dir", str(forms_dir), "--out", str(out), "--no-llm"]) == 0
    report = out.read_text(encoding="utf-8")
    assert capsys.readouterr().out == report
    assert HEADER_2 in report
    for heading in ("## 1. Baselines", "Confusion matrix", "## 5. Time per form", "## 6. Notice completeness",
                    "## 7. Failure analysis"):
        assert heading in report
    assert "not run: disabled with --no-llm" in report
    assert report.count("not measured") >= 2  # no manual review times in the sample files
    assert report.rstrip().endswith("_DPDP Lens is a compliance aid, not legal advice._")
    # numbers come from the run, not from the code: recompute and look for them
    result = evaluate(load_dataset(forms_dir), with_notice=False)
    counts = result.issue_counts("keyword")
    assert counts.tp + counts.fn == sum(len(fr.gold) for fr in result.forms)
    assert f"| {fmt_pct(counts.precision)} | {fmt_pct(counts.recall)} |" in report


def test_harness_reports_a_bad_forms_dir_plainly(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pytest.importorskip("app.rules.loader")
    from eval.run import main

    assert main(["--forms-dir", str(tmp_path / "missing"), "--quiet", "--no-llm"]) == 2
    err = capsys.readouterr().err
    assert "does not exist" in err and "Traceback" not in err


class _GoldLLM:
    """Fake LLM client: returns the gold labels of one form and no signals (exercises the LLM path offline)."""

    name = "fake/gold-labels"

    def __init__(self, types: dict[str, str]) -> None:
        self.types = types
        self.calls = 0

    def structured(self, *, system: str, user: str, schema: type[Any], max_tokens: int = 4000) -> Any:
        from app.schemas.classify import LLM_SIGNAL_NAMES

        self.calls += 1
        fields = [{"field_id": fid, "data_type": dt, "is_personal_data": dt != "non_personal", "confidence": 0.9}
                  for fid, dt in self.types.items()]
        signals = {n: {"value": False, "evidence": None} for n in LLM_SIGNAL_NAMES}
        return schema.model_validate({"fields": fields, "form_signals": signals})

    def text(self, *, system: str, user: str, max_tokens: int = 1500) -> str:
        return ""


def test_llm_baseline_runs_with_a_configured_client(tmp_path: Path) -> None:
    _app_modules()
    from eval.dataset import load_dataset
    from eval.evaluate import evaluate
    from eval.report import render

    forms = load_dataset(_two_forms(tmp_path))[:1]
    llm = _GoldLLM({k: v.value for k, v in forms[0].gold_types.items()})
    result = evaluate(forms, llm=llm, with_notice=False)
    assert llm.calls == 1 and result.primary == "llm" and result.systems[-2:] == ["llm", "llm+gold"]
    run = result.forms[0].runs["llm"]
    assert run.error == "" and run.labels == {k: v.value for k, v in forms[0].gold_types.items()}
    from app.rules.loader import load_ruleset

    md = render(result, load_ruleset())
    assert "not run" not in md.split("## 2.")[0]
    assert "LLM labeller + keyword detectors + rule engine" in md
