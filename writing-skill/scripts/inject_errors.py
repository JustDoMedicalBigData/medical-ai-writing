#!/usr/bin/env python3
"""Controlled error injection for evaluation cases (Skill mode C).

Given a clean manuscript and a JSON spec, apply exact-anchor replacements and
emit (a) the injected manuscript and (b) an answer file listing every injected
issue. The answer file is the ground truth used by ``eval_local.py`` and by the
course's correction-rate statistics.

Design rules
------------
* Every anchor must match exactly once. A missing or ambiguous anchor is a hard
  error, never a silent skip.
* No official evaluation material may be used as a source. Seed cases are
  authored locally (see ``rules/consistency.md`` for the code list).
* ``semantic: true`` marks issues that no deterministic tool can catch
  (report completeness, argument strength). They are recorded in the answer
  file but excluded from mechanical recall.

Usage
-----
    python scripts/inject_errors.py \
        --src tests/clean/clean-001.tex \
        --spec tests/specs/consistency-001.json \
        --out tests/cases/inj-consistency-001.tex \
        --answer tests/expected/inj-consistency-001.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_spec(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if "injections" not in payload or not isinstance(payload["injections"], list):
        raise SystemExit(f"spec has no 'injections' list: {path}")
    return payload


def apply_injections(text: str, injections: list[dict]) -> tuple[str, list[dict]]:
    issues: list[dict] = []
    for index, item in enumerate(injections, start=1):
        ident = item.get("id") or f"E{index}"
        code = item.get("code")
        anchor = item.get("anchor")
        replace = item.get("replace", "")
        if not code or not anchor:
            raise SystemExit(f"injection {ident}: 'code' and 'anchor' are required")

        hits = text.count(anchor)
        expected_hits = int(item.get("occurrences", 1))
        if hits != expected_hits:
            raise SystemExit(
                f"injection {ident} ({code}): anchor matched {hits}x, expected "
                f"{expected_hits}x. Anchor: {anchor!r}"
            )
        text = text.replace(anchor, replace)
        issues.append(
            {
                "id": ident,
                "code": code,
                "anchor": item.get("where") or anchor.strip().splitlines()[0][:80],
                "before": anchor,
                "after": replace,
                "fix": item.get("fix", ""),
                "locations": int(item.get("occurrences", 1)),
                "semantic": bool(item.get("semantic", False)),
                "severity": item.get("severity", "error"),
            }
        )
    return text, issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inject controlled errors into a LaTeX case.")
    parser.add_argument("--src", required=True, help="clean .tex file")
    parser.add_argument("--spec", required=True, help="injection spec JSON")
    parser.add_argument("--out", required=True, help="injected .tex path")
    parser.add_argument("--answer", required=True, help="answer JSON path")
    parser.add_argument("--dry-run", action="store_true", help="validate only, write nothing")
    args = parser.parse_args(argv)

    src = Path(args.src)
    if not src.exists():
        print(f"source not found: {src}", file=sys.stderr)
        return 2

    spec = load_spec(Path(args.spec))
    text, issues = apply_injections(src.read_text(encoding="utf-8"), spec["injections"])

    codes = sorted({issue["code"] for issue in issues})
    mechanical = sorted({issue["code"] for issue in issues if not issue["semantic"]})
    answer = {
        "case_id": spec.get("case_id") or Path(args.out).stem,
        "category": spec.get("category", "uncategorized"),
        "source": str(src).replace("\\", "/"),
        "source_sha256": sha256(src),
        "codes": codes,
        "mechanical_codes": mechanical,
        "issues": issues,
        "note": spec.get("note", ""),
    }

    if args.dry_run:
        print(json.dumps({"status": "ok", "codes": codes, "issues": len(issues)}, indent=2))
        return 0

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    answer_path = Path(args.answer)
    answer_path.parent.mkdir(parents=True, exist_ok=True)
    answer_path.write_text(json.dumps(answer, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "status": "ok",
                "case": str(out).replace("\\", "/"),
                "answer": str(answer_path).replace("\\", "/"),
                "issues": len(issues),
                "codes": codes,
                "mechanical_codes": mechanical,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
