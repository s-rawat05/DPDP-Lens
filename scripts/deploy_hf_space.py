"""Create or update the DPDP Lens demo on Hugging Face Spaces (Docker SDK).

    pip install huggingface_hub          # once, in any virtualenv (not an app dependency)
    export HF_TOKEN=hf_...               # a token with write access (never commit it)
    python scripts/deploy_hf_space.py                       # -> <your user>/dpdp-lens
    python scripts/deploy_hf_space.py --space my-org/dpdp-lens --private
    python scripts/deploy_hf_space.py --dry-run             # list the files, upload nothing
    python scripts/deploy_hf_space.py --stage /tmp/space    # copy the upload set to a folder
    docker build /tmp/space                                 # ...and build exactly what is uploaded

Uploads the files the Space needs (respecting .gitignore; never node_modules, .venv, dist, .env or
the legal/*.txt extractions), with the root Dockerfile and deploy/hf-space/README.md placed
at the Space root as Dockerfile and README.md. Files in the Space that are no longer part of the
upload are deleted in the same commit. The token is read from HF_TOKEN and never printed.

The upload is text only, so it needs no Git LFS/Xet storage: the official PDFs are left out (the app
reads legal/clauses.json; Why? links to the official source_url) and the PDF fonts (*.woff2) are
copied from the npm @fontsource packages inside the image (the root Dockerfile). Every run
refuses binary files (a NUL byte) and files over 10 MB.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import shutil
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPACE_NAME = "dpdp-lens"

# Top-level paths the Space image needs (see the root Dockerfile).
INCLUDE_ROOTS = (
    ".dockerignore",
    "apps/api",
    "apps/web",
    "deploy/hf-space/start.sh",
    "deploy/hf-space/build-template-db.sh",
    "fixtures",
    "legal",
    "rules",
    "scripts/docker",
)
# Placed at the Space root: (repo path, path in the Space).
ROOT_FILES = (
    ("Dockerfile", "Dockerfile"),
    ("deploy/hf-space/README.md", "README.md"),
)
# Never uploaded, whatever .gitignore says.
ALWAYS_EXCLUDE = (
    "**/node_modules/**",
    "**/.venv/**",
    "**/__pycache__/**",
    "**/*.py[cod]",
    "**/*.egg-info/**",
    "**/.pytest_cache/**",
    "**/.ruff_cache/**",
    "**/.mypy_cache/**",
    "apps/web/dist/**",
    "apps/api/tests/**",
    "legal/*.txt",
    # Binary files would need Git LFS/Xet: the image does not need the PDFs, and it takes the
    # fonts from npm (@fontsource) instead. The OFL licence .txt files are kept.
    "legal/*.pdf",
    "apps/api/app/fix/fonts/*.woff2",
    "**/.env",
    "**/.env.*",
    "**/*.log",
    "**/.DS_Store",
)
# Files in the Space that the upload must never delete.
KEEP_REMOTE = (".gitattributes",)
MAX_FILE_BYTES = 10 * 1024 * 1024  # larger files would need Git LFS / Xet


@dataclass(frozen=True)
class IgnoreRule:
    pattern: str
    negate: bool
    dir_only: bool
    anchored: bool


def parse_gitignore(text: str) -> list[IgnoreRule]:
    """Parse the subset of .gitignore syntax this repository uses (globs, !, trailing /, leading /)."""
    rules: list[IgnoreRule] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        negate = line.startswith("!")
        if negate:
            line = line[1:]
        dir_only = line.endswith("/")
        line = line.rstrip("/")
        anchored = "/" in line
        rules.append(IgnoreRule(line.lstrip("/"), negate, dir_only, anchored))
    return rules


def _rule_matches(rule: IgnoreRule, rel: PurePosixPath) -> bool:
    parts = rel.parts
    # A directory rule matches any parent directory of the file; a file rule also the file itself.
    candidates = [PurePosixPath(*parts[: i + 1]) for i in range(len(parts) - 1)]
    if not rule.dir_only:
        candidates.append(rel)
    for cand in candidates:
        target = str(cand) if rule.anchored else cand.name
        if fnmatch.fnmatchcase(target, rule.pattern):
            return True
    return False


def is_ignored(rel: str, rules: list[IgnoreRule]) -> bool:
    """Last matching rule wins, as in git."""
    path = PurePosixPath(rel)
    ignored = False
    for rule in rules:
        if _rule_matches(rule, path):
            ignored = not rule.negate
    return ignored


def _glob_match(rel: str, pattern: str) -> bool:
    if pattern.startswith("**/"):
        # "**/x" matches "x" at the root as well as at any depth.
        return fnmatch.fnmatchcase(rel, pattern) or fnmatch.fnmatchcase(rel, pattern[3:])
    return fnmatch.fnmatchcase(rel, pattern)


def always_excluded(rel: str) -> bool:
    return any(_glob_match(rel, p) for p in ALWAYS_EXCLUDE)


def collect_files(root: Path = REPO_ROOT) -> dict[str, Path]:
    """Map of path-in-Space -> local file."""
    gitignore = root / ".gitignore"
    rules = parse_gitignore(gitignore.read_text(encoding="utf-8")) if gitignore.exists() else []
    files: dict[str, Path] = {}
    for include in INCLUDE_ROOTS:
        base = root / include
        if not base.exists():
            continue
        candidates: Iterable[Path] = [base] if base.is_file() else sorted(base.rglob("*"))
        for path in candidates:
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(root).as_posix()
            if always_excluded(rel) or is_ignored(rel, rules):
                continue
            files[rel] = path
    for src, dest in ROOT_FILES:
        files[dest] = root / src
    return files


def is_binary(path: Path) -> bool:
    """A file is binary when it contains a NUL byte (the same test git uses)."""
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            if b"\0" in chunk:
                return True
    return False


def check_files(files: dict[str, Path]) -> list[str]:
    """Problems that should stop an upload (or a staged build)."""
    problems = [f"missing: {dest}" for dest, path in files.items() if not path.is_file()]
    for name in ("Dockerfile", "README.md", "legal/clauses.json", "apps/web/package-lock.json"):
        if name not in files:
            problems.append(f"required file not found: {name}")
    for dest, path in sorted(files.items()):
        if not path.is_file():
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            problems.append(f"too large (> {MAX_FILE_BYTES // 1_048_576} MB): {dest}")
        if is_binary(path):
            problems.append(f"binary file (would need Git LFS/Xet): {dest}")
    return problems


def stage(files: dict[str, Path], target: Path) -> None:
    """Copy the upload set into an empty folder, laid out as in the Space."""
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"{target} is not empty; give a new or empty folder.")
    for dest, path in sorted(files.items()):
        out = target / dest
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out)


def resolve_space_id(api: object, space: str | None) -> str:
    if space and "/" in space:
        return space
    user = api.whoami()["name"]  # type: ignore[attr-defined]
    return f"{user}/{space or DEFAULT_SPACE_NAME}"


def deploy(space: str | None, *, private: bool, files: dict[str, Path], message: str) -> str:
    try:
        from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi
    except ImportError:
        raise SystemExit("huggingface_hub is not installed. Run: pip install huggingface_hub") from None
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        raise SystemExit("Set HF_TOKEN to a Hugging Face token with write access.")
    api = HfApi(token=token)
    space_id = resolve_space_id(api, space)
    api.create_repo(space_id, repo_type="space", space_sdk="docker", private=private, exist_ok=True)
    remote = set(api.list_repo_files(space_id, repo_type="space"))
    ops: list[object] = [CommitOperationAdd(path_in_repo=dest, path_or_fileobj=str(path))
                         for dest, path in sorted(files.items())]
    ops += [CommitOperationDelete(path_in_repo=stale)
            for stale in sorted(remote - set(files) - set(KEEP_REMOTE))]
    api.create_commit(space_id, ops, repo_type="space", commit_message=message)  # type: ignore[arg-type]
    return space_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create or update the DPDP Lens Hugging Face Space.")
    parser.add_argument("--space", default=None,
                        help=f"Space id 'owner/name' or just a name (default: <your user>/{DEFAULT_SPACE_NAME})")
    parser.add_argument("--private", action="store_true", help="create the Space as private")
    parser.add_argument("--message", default="Deploy DPDP Lens demo", help="commit message")
    parser.add_argument("--dry-run", action="store_true", help="list the files and exit (no token needed)")
    parser.add_argument("--stage", type=Path, metavar="DIR",
                        help="copy the upload set into DIR (for a local `docker build DIR`) and exit")
    args = parser.parse_args(argv)

    files = collect_files()
    total = sum(p.stat().st_size for p in files.values() if p.is_file())
    problems = check_files(files)
    if args.dry_run:
        for dest in sorted(files):
            print(dest)
        print(f"{len(files)} files, {total / 1_048_576:.1f} MB", file=sys.stderr)
    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        print(f"Refusing to continue: {len(problems)} problem(s) above.", file=sys.stderr)
        return 1
    if args.dry_run:
        return 0
    if args.stage:
        stage(files, args.stage)
        print(f"Staged {len(files)} files ({total / 1_048_576:.1f} MB) in {args.stage}")
        return 0
    space_id = deploy(args.space, private=args.private, files=files, message=args.message)
    print(f"Uploaded {len(files)} files ({total / 1_048_576:.1f} MB) to https://huggingface.co/spaces/{space_id}")
    print("The Space builds the image now; watch the build logs on that page.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
