"""Live check against the real Anthropic API. Runs only with -m network and ANTHROPIC_API_KEY set."""

from __future__ import annotations

import json
import os

import pytest

from app.classify.service import classify_form
from app.core.config import REPO_ROOT, Settings
from app.llm.client import AnthropicClient
from app.schemas.classify import ALL_SIGNAL_NAMES, DataType
from app.schemas.form import NormalisedForm

pytestmark = pytest.mark.network


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="ANTHROPIC_API_KEY not set")
def test_live_anthropic_labels_golden_fixture() -> None:
    data = json.loads((REPO_ROOT / "fixtures" / "fest_registration_form.json").read_text(encoding="utf-8"))
    form = NormalisedForm.model_validate(data["form"]).with_hash()
    llm = AnthropicClient(Settings(_env_file=None, llm_provider="anthropic"))
    result = classify_form(form, llm=llm)
    assert result.warnings == [], result.warnings
    assert result.classifier == f"llm:{llm.name}"
    assert [f.field_id for f in result.fields] == [f"f{i}" for i in range(1, 9)]
    by_id = {f.field_id: f for f in result.fields}
    assert by_id["f6"].data_type == DataType.aadhaar_number
    assert set(result.signals) == set(ALL_SIGNAL_NAMES)
    assert result.signals["notice_text_present"].value == "false"
