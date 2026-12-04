#!/usr/bin/env python3
"""Run the deterministic LaTeX audit from inside this Skill package.

Resolution order:
  1. scripts/vendor/latex_audit.py   (shipped with the package)
  2. any ancestor's tools/latex_audit.py  (developer checkout)

Hidden directories below ``--root`` are still skipped, but a root that itself
lives inside a dot-directory (for example ``.material/paper``) is audited
normally. A missing root or a directory with no ``.tex`` file is an error
(exit 2), so a typo cannot masquerade as "0 findings".

Usage:
  python scripts/run_audit.py --root <file-or-dir> [--json] [--report out.md] [--fail-on error]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def find_audit() -> Path | None:
    here = Path(__file__).resolve()
    candidates = [here.parent / "vendor" / "latex_audit.py"]
    for parent in here.parents:
        candidates.append(parent / "tools" / "latex_audit.py")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _root_arg(argv: list[str]) -> str | None:
    for index, item in enumerate(argv):
        if item == "--root" and index + 1 < len(argv):
            return argv[index + 1]
        if item.startswith("--root="):
            return item.split("=", 1)[1]
    return None


def main() -> int:
    audit = find_audit()
    if audit is None:
        print(
            "latex_audit.py not found. Expected scripts/vendor/latex_audit.py "
            "inside the package, or tools/latex_audit.py in a parent directory.",
            file=sys.stderr,
        )
        return 2
    argv = sys.argv[1:]
    root = _root_arg(argv)
    if root:
        path = Path(root)
        if not path.exists():
            print(f"root not found: {path}", file=sys.stderr)
            return 2
        if path.is_dir() and not any(path.rglob("*.tex")):
            print(
                f"no .tex files under {path} (hidden directories are included); "
                "check --root",
                file=sys.stderr,
            )
            return 2
    return subprocess.call([sys.executable, str(audit), *argv])


if __name__ == "__main__":
    raise SystemExit(main())
