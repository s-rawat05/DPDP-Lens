"""Create .env from .env.example with freshly generated secrets.

    python3 scripts/init_env.py            # writes .env (refuses to overwrite an existing one)
    python3 scripts/init_env.py --force    # overwrite
    python3 scripts/init_env.py --check    # exit 1 if .env still has placeholder secrets

Generates JWT_SECRET, INTERNAL_API_TOKEN (random URL-safe strings) and ENCRYPTION_KEY (a Fernet
key: URL-safe base64 of 32 random bytes). Standard library only, so it runs before any install.
Secrets are written to .env only, never printed.
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import secrets
import sys
from collections.abc import Callable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER = "change-me"

GENERATORS: dict[str, Callable[[], str]] = {
    "JWT_SECRET": lambda: secrets.token_urlsafe(48),
    "INTERNAL_API_TOKEN": lambda: secrets.token_urlsafe(32),
    "ENCRYPTION_KEY": lambda: base64.urlsafe_b64encode(os.urandom(32)).decode(),
}
_LINE = re.compile(r"^(?P<key>[A-Z][A-Z0-9_]*)=(?P<value>.*)$")


def fill_secrets(template: str, generators: dict[str, Callable[[], str]] = GENERATORS) -> str:
    """Replace placeholder values of the secret keys; every other line is kept as is."""
    out: list[str] = []
    for line in template.splitlines():
        m = _LINE.match(line)
        if m and m["key"] in generators and _is_placeholder(m["value"]):
            line = f"{m['key']}={generators[m['key']]()}"
        out.append(line)
    return "\n".join(out) + "\n"


def placeholder_keys(env_text: str) -> list[str]:
    """Secret keys in an .env text that are missing or still placeholders."""
    found: dict[str, str] = {}
    for line in env_text.splitlines():
        m = _LINE.match(line)
        if m:
            found[m["key"]] = m["value"]
    return [k for k in GENERATORS if _is_placeholder(found.get(k, ""))]


def _is_placeholder(value: str) -> bool:
    v = value.strip().strip('"').strip("'")
    return v == "" or v.startswith(PLACEHOLDER)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="overwrite an existing .env")
    parser.add_argument("--check", action="store_true", help="only check .env for placeholder secrets")
    parser.add_argument("--example", type=Path, default=REPO_ROOT / ".env.example")
    parser.add_argument("--output", type=Path, default=REPO_ROOT / ".env")
    args = parser.parse_args(argv)

    if args.check:
        if not args.output.exists():
            print(f"{args.output.name} does not exist. Run: python3 scripts/init_env.py", file=sys.stderr)
            return 1
        missing = placeholder_keys(args.output.read_text(encoding="utf-8"))
        if missing:
            print(f"{args.output.name} still has placeholder values for: {', '.join(missing)}. "
                  "Run: python3 scripts/init_env.py --force", file=sys.stderr)
            return 1
        print(f"{args.output.name}: secrets are set.")
        return 0

    if args.output.exists() and not args.force:
        print(f"{args.output} already exists; leaving it unchanged (use --force to replace it).")
        return 0
    text = fill_secrets(args.example.read_text(encoding="utf-8"))
    args.output.write_text(text, encoding="utf-8")
    try:
        args.output.chmod(0o600)
    except OSError:  # e.g. some Windows filesystems
        pass
    print(f"Wrote {args.output} with new JWT_SECRET, INTERNAL_API_TOKEN and ENCRYPTION_KEY.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
