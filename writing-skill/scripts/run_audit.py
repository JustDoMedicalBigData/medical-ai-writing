#!/usr/bin/env python3
"""Run the deterministic LaTeX audit from inside this Skill package.

Resolution order:
  1. scripts/vendor/latex_audit.py   (shipped with the package)
  2. any ancestor's tools/latex_audit.py  (developer checkout)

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


def main() -> int:
    audit = find_audit()
    if audit is None:
        print(
            "latex_audit.py not found. Expected scripts/vendor/latex_audit.py "
            "inside the package, or tools/latex_audit.py in a parent directory.",
            file=sys.stderr,
        )
        return 2
    return subprocess.call([sys.executable, str(audit), *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
