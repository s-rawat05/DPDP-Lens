"""Print the pip requirements of a pyproject.toml, one per line.

Used by the Dockerfiles to install dependencies in a cached layer before the source is copied:

    python pyproject_requirements.py apps/api/pyproject.toml [extra ...] > requirements.txt
    python pyproject_requirements.py apps/api/pyproject.toml --only-extras paddle   # extras only

Only the standard library is used (tomllib, Python 3.11+).
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path


def requirements(pyproject: Path, extras: list[str], *, only_extras: bool = False) -> list[str]:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data["project"]
    reqs: list[str] = [] if only_extras else list(project.get("dependencies", []))
    optional = project.get("optional-dependencies", {})
    for extra in extras:
        if extra not in optional:
            raise SystemExit(f"Unknown extra {extra!r}; available: {', '.join(sorted(optional))}")
        reqs.extend(optional[extra])
    return reqs


def main(argv: list[str]) -> int:
    only_extras = "--only-extras" in argv
    args = [a for a in argv if a != "--only-extras"]
    if not args:
        print("usage: pyproject_requirements.py PYPROJECT [--only-extras] [EXTRA ...]", file=sys.stderr)
        return 2
    extras = [e for e in args[1:] if e]
    for line in requirements(Path(args[0]), extras, only_extras=only_extras):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
