"""Infra: the single-container demo (root Dockerfile, deploy/hf-space/) and scripts/deploy_hf_space.py (no network, no upload)."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SPACE_DIR = REPO / "deploy" / "hf-space"
FONTS_DIR = REPO / "apps" / "api" / "app" / "fix" / "fonts"


def _load_deploy() -> ModuleType:
    spec = importlib.util.spec_from_file_location("infra_deploy_hf_space", REPO / "scripts" / "deploy_hf_space.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


deploy = _load_deploy()


@pytest.fixture(scope="module")
def upload() -> dict[str, Path]:
    return deploy.collect_files(REPO)


def test_space_readme_front_matter() -> None:
    text = (SPACE_DIR / "README.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.S)
    assert match, "README.md must start with YAML front matter"
    meta = yaml.safe_load(match.group(1))
    assert meta["title"] == "DPDP Lens" and meta["sdk"] == "docker" and meta["app_port"] == 7860
    assert meta["pinned"] is False and meta["emoji"]
    colours = {"red", "yellow", "green", "blue", "indigo", "purple", "pink", "gray"}
    assert meta["colorFrom"] in colours and meta["colorTo"] in colours
    assert 0 < len(meta["short_description"]) <= 60
    body = text[match.end():]
    assert "sample data" in body and "PostgreSQL 17 + pgvector" in body and "YugabyteDB" in body
    assert "compliance aid, not legal advice" in body


def test_upload_has_space_root_files_and_runtime_data(upload: dict[str, Path]) -> None:
    assert upload["Dockerfile"] == REPO / "Dockerfile"
    assert upload["README.md"] == SPACE_DIR / "README.md"
    for needed in ("legal/clauses.json", "deploy/hf-space/start.sh", "deploy/hf-space/build-template-db.sh", "apps/web/package-lock.json",
                   "apps/api/pyproject.toml", "rules/taxonomy.yaml", "fixtures/fest_registration_form.json",
                   "scripts/docker/install-extra-ca.sh", "apps/api/app/fix/fonts/OFL-Poppins.txt"):
        assert needed in upload, needed


def test_upload_excludes_heavy_secret_and_binary_files(upload: dict[str, Path]) -> None:
    for dest in upload:
        assert not re.search(r"(^|/)(node_modules|\.venv|__pycache__|\.pytest_cache)/", dest), dest
        assert not dest.startswith(("apps/web/dist/", "apps/api/tests/", "docs/", "n8n/", ".git/")), dest
        assert not re.fullmatch(r"legal/.*\.(txt|pdf)", dest), dest
        assert not dest.endswith((".woff2", ".env")) and "/.env" not in dest, dest
    assert deploy.check_files(upload) == []  # text only, nothing over 10 MB


def test_check_files_rejects_binary_and_large_files(tmp_path: Path, upload: dict[str, Path]) -> None:
    binary = tmp_path / "font.woff2"
    binary.write_bytes(b"wOF2\x00\x01")
    big = tmp_path / "big.txt"
    with big.open("wb") as fh:
        fh.truncate(deploy.MAX_FILE_BYTES + 1)
    files = dict(upload) | {"x/font.woff2": binary, "x/big.txt": big}
    problems = deploy.check_files(files)
    assert any("binary" in p and "x/font.woff2" in p for p in problems)
    assert any("too large" in p and "x/big.txt" in p for p in problems)


def test_gitignore_parser() -> None:
    rules = deploy.parse_gitignore("# comment\n.venv/\n*.log\n.env\n.env.*\n!.env.example\nlegal/*.txt\napps/web/dist/\n")
    assert deploy.is_ignored("apps/api/.venv/lib/x.py", rules)
    assert deploy.is_ignored("apps/api/server.log", rules)
    assert deploy.is_ignored(".env.local", rules) and not deploy.is_ignored(".env.example", rules)
    assert deploy.is_ignored("legal/act.txt", rules) and not deploy.is_ignored("legal/clauses.json", rules)
    assert deploy.is_ignored("apps/web/dist/index.html", rules)
    assert not deploy.is_ignored("apps/web/src/main.tsx", rules)


def test_stage_copies_exactly_the_upload(tmp_path: Path) -> None:
    files = {"Dockerfile": REPO / "Dockerfile", "legal/clauses.json": REPO / "legal" / "clauses.json"}
    deploy.stage(files, tmp_path / "space")
    staged = sorted(p.relative_to(tmp_path / "space").as_posix() for p in (tmp_path / "space").rglob("*") if p.is_file())
    assert staged == ["Dockerfile", "legal/clauses.json"]
    with pytest.raises(SystemExit):
        deploy.stage(files, tmp_path / "space")  # refuses a non-empty folder


def test_dry_run_needs_no_token(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert deploy.main(["--dry-run"]) == 0
    out = capsys.readouterr()
    assert "Dockerfile" in out.out.split() and "files," in out.err


def test_space_dockerfile_builds_from_text_only_upload() -> None:
    text = (REPO / "Dockerfile").read_text(encoding="utf-8")
    copies = " ".join(re.findall(r"^COPY .*$", text, flags=re.M))
    assert "COPY legal/clauses.json /app/legal/clauses.json" in text
    assert "COPY legal " not in copies and ".pdf" not in copies
    # every vendored PDF font is copied from the npm @fontsource packages of the web stage
    for font in sorted(p.name for p in FONTS_DIR.glob("*.woff2")):
        package = "noto-sans-devanagari" if font.startswith("noto") else "poppins"
        assert f"/src/apps/web/node_modules/@fontsource/{package}/files/{font}" in text, font
    for setting in ("SERVE_WEB=true", "JOBS_MODE=inline", "EMAIL_MODE=outbox", "INTERNAL_SCHEDULER=true",
                    "DEMO_MODE=true", "LLM_PROVIDER=none", "EMBED_PROVIDER=hash", "OMP_THREAD_LIMIT=1",
                    "PORT=7860"):
        assert setting in text, setting
    assert "postgresql-17-pgvector" in text and "redis-server" in text and "tesseract-ocr-hin" in text
    assert "apt.postgresql.org" not in text  # Debian packages only: no third-party apt repository
    assert "RUN build-template-db" in text  # ready-made database for fast cold starts
    assert "useradd --create-home --uid 1000" in text and "\nUSER user\n" in text
    assert "playwright install --with-deps chromium" in text
