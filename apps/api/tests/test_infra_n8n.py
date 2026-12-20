"""Infra: n8n workflows (n8n/workflows/*.json) and their import helper (n8n/scripts/prepare-import.cjs).

The workflows were verified by importing them into n8n 3.6.8 and triggering them (see n8n/README.md);
these tests keep them structurally sound and in line with docs/API.md.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
WF_DIR = REPO / "n8n" / "workflows"
API_DOC = (REPO / "docs" / "API.md").read_text(encoding="utf-8")
SMTP_CRED_ID = "dpdpSmtpMailpit1"
TOKEN_CRED_ID = "dpdpInternalTok1"  # noqa: S105 - an n8n credential id, not a secret
DISCLAIMER = "DPDP Lens is a compliance aid, not legal advice."


def _workflows() -> dict[str, dict[str, Any]]:
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(WF_DIR.glob("*.json"))}


WORKFLOWS = _workflows()


def _nodes(wf: dict[str, Any], type_: str) -> list[dict[str, Any]]:
    return [n for n in wf["nodes"] if n["type"] == type_]


def test_expected_workflows_exist() -> None:
    assert set(WORKFLOWS) == {"request-created.json", "daily-reminders.json", "weekly-monitors.json",
                              "daily-purge.json"}
    ids = [wf["id"] for wf in WORKFLOWS.values()]
    assert len(set(ids)) == len(ids)


@pytest.mark.parametrize("name", sorted(WORKFLOWS))
def test_workflow_structure(name: str) -> None:
    wf = WORKFLOWS[name]
    assert wf["active"] is True
    assert wf["settings"]["timezone"] == "Asia/Kolkata"
    node_names = [n["name"] for n in wf["nodes"]]
    assert len(set(node_names)) == len(node_names), "node names must be unique"
    for source, outputs in wf["connections"].items():
        assert source in node_names
        for branch in outputs["main"]:
            for link in branch:
                assert link["node"] in node_names, f"{source} -> missing node {link['node']}"
    for node in wf["nodes"]:
        for cred in (node.get("credentials") or {}).values():
            assert cred["id"] in (SMTP_CRED_ID, TOKEN_CRED_ID)


@pytest.mark.parametrize(("name", "path"), [
    ("daily-reminders.json", "/api/reminders/run"),
    ("weekly-monitors.json", "/api/monitors/run"),
    ("daily-purge.json", "/api/maintenance/purge"),
])
def test_cron_workflows_call_documented_endpoints(name: str, path: str) -> None:
    wf = WORKFLOWS[name]
    assert f"| POST | `{path}` |" in API_DOC
    (http,) = _nodes(wf, "n8n-nodes-base.httpRequest")
    params = http["parameters"]
    assert params["method"] == "POST" and params["url"] == f"http://api:8080{path}"
    assert params["genericAuthType"] == "httpHeaderAuth"
    assert http["credentials"]["httpHeaderAuth"]["id"] == TOKEN_CRED_ID
    (schedule,) = _nodes(wf, "n8n-nodes-base.scheduleTrigger")
    (rule,) = schedule["parameters"]["rule"]["interval"]
    assert rule["field"] == "cronExpression" and len(rule["expression"].split()) == 5
    assert _nodes(wf, "n8n-nodes-base.manualTrigger"), "keep a manual trigger for testing"


def test_request_created_webhook_is_authenticated_and_private() -> None:
    wf = WORKFLOWS["request-created.json"]
    (hook,) = _nodes(wf, "n8n-nodes-base.webhook")
    assert hook["parameters"]["path"] == "request-created"
    assert hook["parameters"]["httpMethod"] == "POST"
    assert hook["parameters"]["authentication"] == "headerAuth"
    assert hook["credentials"]["httpHeaderAuth"]["id"] == TOKEN_CRED_ID
    # the payload holds the requester's contact: successful runs are not stored
    assert wf["settings"]["saveDataSuccessExecution"] == "none"
    assert wf["settings"]["saveManualExecutions"] is False


def test_request_created_emails() -> None:
    wf = WORKFLOWS["request-created.json"]
    emails = {n["name"]: n for n in _nodes(wf, "n8n-nodes-base.emailSend")}
    assert set(emails) == {"Email the organisation", "Acknowledge the requester"}
    for node in emails.values():
        assert node["parameters"]["emailFormat"] == "text"  # never HTML built from form input
        assert node["credentials"]["smtp"]["id"] == SMTP_CRED_ID
    assert DISCLAIMER in emails["Email the organisation"]["parameters"]["text"]
    # accepts the payload keys the API sends today (app/services/public.py)
    normalise = json.dumps(next(n for n in wf["nodes"] if n["name"] == "Normalise request"))
    for key in ("reference", "due_at", "org_contact_email", "requester_email", "type"):
        assert key in normalise
    assert ".slice(0, 2000)" in normalise  # free-text details are truncated


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_prepare_import_builds_credentials_from_env(tmp_path: Path) -> None:
    env = {"PATH": os.environ.get("PATH", ""), "INTERNAL_API_TOKEN": "unit-test-token",
           "SMTP_HOST": "mailpit", "SMTP_PORT": "1025", "MAIL_FROM": "Lens <lens@example.org>",
           "DPDP_API_URL": "http://api.internal:9000/"}
    script = REPO / "n8n" / "scripts" / "prepare-import.cjs"
    out = subprocess.run(["node", str(script), str(WF_DIR), str(tmp_path)], env=env,  # noqa: S603, S607
                         capture_output=True, text=True, timeout=30, check=True)
    assert "unit-test-token" not in out.stdout + out.stderr  # the token is never printed
    creds = {c["id"]: c for c in json.loads((tmp_path / "credentials.json").read_text(encoding="utf-8"))}
    smtp = creds[SMTP_CRED_ID]["data"]
    assert (smtp["host"], smtp["port"], smtp["secure"], smtp["disableStartTls"]) == ("mailpit", 1025, False, True)
    assert creds[TOKEN_CRED_ID]["data"] == {"name": "X-Internal-Token", "value": "unit-test-token"}
    assert (tmp_path / "credentials.json").stat().st_mode & 0o077 == 0
    ids = (tmp_path / "ids.txt").read_text(encoding="utf-8").split()
    assert sorted(ids) == sorted(wf["id"] for wf in WORKFLOWS.values())
    reminders = json.loads((tmp_path / "workflows" / "daily-reminders.json").read_text(encoding="utf-8"))
    (http,) = _nodes(reminders, "n8n-nodes-base.httpRequest")
    assert http["parameters"]["url"] == "http://api.internal:9000/api/reminders/run"
    request_created = json.loads((tmp_path / "workflows" / "request-created.json").read_text(encoding="utf-8"))
    assert {n["parameters"]["fromEmail"] for n in _nodes(request_created, "n8n-nodes-base.emailSend")} == {
        "Lens <lens@example.org>"}
    # the token lives only in the credential file, never in a workflow
    assert "unit-test-token" not in "".join(p.read_text() for p in (tmp_path / "workflows").glob("*.json"))


def test_entrypoint_imports_then_publishes() -> None:
    text = (REPO / "n8n" / "docker-entrypoint.sh").read_text(encoding="utf-8")
    order = [text.index(s) for s in ("import:credentials", "import:workflow --separate",
                                     "publish:workflow", "exec n8n start")]
    assert order == sorted(order)
    assert 'rm -rf "$WORK"' in text  # plain-text credentials are removed before n8n starts
