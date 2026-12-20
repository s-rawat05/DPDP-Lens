"""Infra: .env.example, scripts/init_env.py, docker-compose.yml, Dockerfiles, nginx and CI.

Static checks only (no Docker, no network). The stack itself was verified by bringing it up;
these tests keep the files consistent with Settings and with each other.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml
from cryptography.fernet import Fernet

from app.core.config import Settings

REPO = Path(__file__).resolve().parents[3]


def _load_script(name: str) -> ModuleType:
    path = REPO / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location("infra_" + name.replace("/", "_"), path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


init_env = _load_script("init_env")
ENV_EXAMPLE = (REPO / ".env.example").read_text(encoding="utf-8")
COMPOSE = yaml.safe_load((REPO / "docker-compose.yml").read_text(encoding="utf-8"))


def _env_keys(text: str, *, include_commented: bool) -> dict[str, str]:
    pattern = r"^(?:# )?([A-Z][A-Z0-9_]*)=(.*)$" if include_commented else r"^([A-Z][A-Z0-9_]*)=(.*)$"
    return {m[1]: m[2] for m in re.finditer(pattern, text, flags=re.M)}


# --- .env.example ---------------------------------------------------------------------------

def test_env_example_documents_every_setting() -> None:
    documented = _env_keys(ENV_EXAMPLE, include_commented=True)
    missing = [name.upper() for name in Settings.model_fields if name.upper() not in documented]
    assert missing == [], f".env.example does not mention: {missing}"


def test_env_example_has_no_real_secrets() -> None:
    keys = _env_keys(ENV_EXAMPLE, include_commented=False)
    for name in ("JWT_SECRET", "ENCRYPTION_KEY", "INTERNAL_API_TOKEN"):
        assert keys[name] == "change-me", name
    for name in ("ANTHROPIC_API_KEY", "OPENAI_COMPAT_API_KEY"):
        assert keys[name] == "", name
    assert "python3 -c" in ENV_EXAMPLE  # documents how to generate the secrets by hand


def test_env_example_compose_wiring() -> None:
    keys = _env_keys(ENV_EXAMPLE, include_commented=False)
    assert keys["DATABASE_URL"].startswith("postgresql+psycopg://") and "@yugabytedb:5433/" in keys["DATABASE_URL"]
    assert keys["REDIS_URL"] == "redis://redis:6379/0"
    assert keys["N8N_WEBHOOK_BASE"] == "http://n8n:5678/webhook"
    assert keys["EMAIL_MODE"] == "smtp" and keys["SMTP_HOST"] == "mailpit" and keys["SMTP_PORT"] == "1025"
    assert keys["JOBS_MODE"] == "rq" and keys["INTERNAL_SCHEDULER"] == "false"


def test_env_example_values_parse_as_settings() -> None:
    keys = _env_keys(ENV_EXAMPLE, include_commented=False)
    known = {k.lower(): v.strip('"') for k, v in keys.items() if k.lower() in Settings.model_fields}
    settings = Settings(_env_file=None, **known)  # type: ignore[arg-type]
    assert settings.database_url.endswith("@yugabytedb:5433/yugabyte")
    assert str(settings.dpdp_duties_effective_date) == "2027-05-13"


# --- scripts/init_env.py ------------------------------------------------------------------------

def test_init_env_fills_only_placeholder_secrets() -> None:
    out = init_env.fill_secrets(ENV_EXAMPLE)
    keys = _env_keys(out, include_commented=False)
    assert "change-me" not in "".join(keys[k] for k in ("JWT_SECRET", "ENCRYPTION_KEY", "INTERNAL_API_TOKEN"))
    assert len(keys["JWT_SECRET"]) >= 40 and len(keys["INTERNAL_API_TOKEN"]) >= 30
    Fernet(keys["ENCRYPTION_KEY"].encode())  # a valid Fernet key
    assert init_env.placeholder_keys(out) == []
    # everything else is unchanged
    assert {k: v for k, v in keys.items() if k not in init_env.GENERATORS} == {
        k: v for k, v in _env_keys(ENV_EXAMPLE, include_commented=False).items() if k not in init_env.GENERATORS}


def test_init_env_keeps_real_values_and_detects_placeholders() -> None:
    text = "JWT_SECRET=already-real\nENCRYPTION_KEY=change-me\nINTERNAL_API_TOKEN=\n"
    out = init_env.fill_secrets(text)
    assert "JWT_SECRET=already-real" in out
    assert init_env.placeholder_keys(text) == ["INTERNAL_API_TOKEN", "ENCRYPTION_KEY"]


def test_init_env_cli_refuses_to_overwrite(tmp_path: Path) -> None:
    target = tmp_path / ".env"
    assert init_env.main(["--output", str(target)]) == 0
    first = target.read_text(encoding="utf-8")
    assert init_env.main(["--output", str(target)]) == 0
    assert target.read_text(encoding="utf-8") == first
    assert init_env.main(["--check", "--output", str(target)]) == 0
    assert target.stat().st_mode & 0o077 == 0  # not readable by others


# --- docker-compose.yml ---------------------------------------------------------------------------

LONG_RUNNING = ("yugabytedb", "redis", "mailpit", "n8n", "api", "worker", "web")


def test_compose_services_and_health_checks() -> None:
    services = COMPOSE["services"]
    assert set(LONG_RUNNING) <= set(services)
    for name in LONG_RUNNING:
        assert "test" in services[name].get("healthcheck", {}), f"{name} has no health check"
    assert services["api"]["depends_on"]["yugabytedb"]["condition"] == "service_healthy"
    assert services["api"]["depends_on"]["redis"]["condition"] == "service_healthy"
    assert services["yugabytedb"]["image"] == "yugabytedb/yugabyte:2026.1.3.3-b3"
    assert "--background=false" in services["yugabytedb"]["command"]


def test_compose_host_ports_are_configurable() -> None:
    for name, svc in COMPOSE["services"].items():
        for port in svc.get("ports", []):
            host_part = str(port).rsplit(":", 1)[0]
            assert "${" in host_part, f"{name}: host port in {port!r} is hard-coded"


def test_compose_worker_settings() -> None:
    worker = COMPOSE["services"]["worker"]
    assert worker["command"] == ["python", "worker.py"]
    assert str(worker["build"]["args"]["WITH_PADDLE"]).startswith("${WITH_PADDLE")
    assert worker["environment"]["OMP_THREAD_LIMIT"] == "1"
    assert COMPOSE["services"]["api"]["command"] == ["api-start"]


def test_compose_n8n_mounts_workflows_and_entrypoint() -> None:
    n8n = COMPOSE["services"]["n8n"]
    mounts = " ".join(n8n["volumes"])
    assert "./n8n/workflows:/opt/dpdp/workflows:ro" in mounts
    assert "/opt/dpdp/docker-entrypoint.sh" in " ".join(n8n["entrypoint"])
    assert n8n["environment"]["N8N_WEBHOOK_URL"] == "http://n8n:5678/"
    assert n8n["environment"]["INTERNAL_API_TOKEN"].startswith("${INTERNAL_API_TOKEN")


# --- Dockerfiles, nginx, start scripts, CI ----------------------------------------------------------

@pytest.mark.parametrize("dockerfile", ["apps/api/Dockerfile", "apps/web/Dockerfile", "deploy/hf-space/Dockerfile"])
def test_dockerfiles_use_optional_ca_secret_and_non_root_user(dockerfile: str) -> None:
    text = (REPO / dockerfile).read_text(encoding="utf-8")
    assert "--mount=type=secret,id=extra_ca,required=false" in text
    users = re.findall(r"^USER (\S+)", text, flags=re.M)
    assert users and users[-1] != "root"
    assert "verify=False" not in text and "--trusted-host" not in text and "NODE_TLS_REJECT_UNAUTHORIZED" not in text


def test_api_dockerfile_bakes_paddle_models_and_disables_onednn() -> None:
    text = (REPO / "apps/api/Dockerfile").read_text(encoding="utf-8")
    assert "ARG WITH_PADDLE=false" in text
    assert "PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT=False" in text
    assert "PaddleOCR(use_angle_cls=True, lang='hi')" in text  # same call as app/parsers/paper.py
    paper = (REPO / "apps/api/app/parsers/paper.py").read_text(encoding="utf-8")
    assert 'PaddleOCR(use_angle_cls=True, lang="hi")' in paper, "update the model warm-up in apps/api/Dockerfile"


def test_nginx_is_sse_safe_and_splits_public_pages() -> None:
    conf = (REPO / "apps/web/nginx.conf").read_text(encoding="utf-8")
    assert conf.count("proxy_buffering off;") >= 2
    assert "proxy_read_timeout 1h;" in conf
    assert "location /api/" in conf and "location /p/" in conf
    assert "try_files $uri $uri/ /index.html;" in conf
    assert '"~^(GET|HEAD) .*text/html" 1;' in conf


def test_start_scripts_refuse_or_generate_secrets() -> None:
    api_start = (REPO / "scripts/docker/api-start.sh").read_text(encoding="utf-8")
    assert "JWT_SECRET ENCRYPTION_KEY INTERNAL_API_TOKEN" in api_start
    for step in ("app.cli migrate", "app.cli index-clauses", "app.cli seed", "exec uvicorn app.main:app"):
        assert step in api_start
    space = (REPO / "deploy/hf-space/start.sh").read_text(encoding="utf-8")
    for step in ("initdb", "CREATE EXTENSION IF NOT EXISTS vector", "SPACE_HOST", "--port \"$PORT\""):
        assert step in space


def test_ci_workflow_jobs() -> None:
    ci = yaml.safe_load((REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    api_steps = " ".join(str(s.get("run", "")) for s in ci["jobs"]["api"]["steps"])
    assert ci["jobs"]["api"]["services"]["postgres"]["image"] == "pgvector/pgvector:pg16"
    assert "TEST_DATABASE_URL" in ci["jobs"]["api"]["env"]
    assert 'pytest -q -m "not network"' in api_steps and "ruff check" in api_steps
    assert "pdftotext -layout" in api_steps  # legal/*.txt are not committed
    web_steps = " ".join(str(s.get("run", "")) for s in ci["jobs"]["web"]["steps"])
    for cmd in ("npm ci", "tsc -b --noEmit", "eslint", "vitest run", "vite build"):
        assert cmd in web_steps


def test_pyproject_requirements_helper() -> None:
    helper = _load_script("docker/pyproject_requirements")
    pyproject = REPO / "apps/api/pyproject.toml"
    base = helper.requirements(pyproject, [])
    assert any(r.startswith("fastapi") for r in base) and not any(r.startswith("paddleocr") for r in base)
    assert all(r.startswith("paddle") for r in helper.requirements(pyproject, ["paddle"], only_extras=True))
    with pytest.raises(SystemExit):
        helper.requirements(pyproject, ["no-such-extra"])
