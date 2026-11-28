#!/usr/bin/env python3
"""Apply safe, minimal fixes identified by latex_audit.

This is the deterministic "edit" layer that complements the read-only audit:
it only applies fixes whose correctness is mechanical (escape a percent sign,
replace dimension `x` with `\\times`, change an `\\eqref` to a `\\ref` for a
non-equation label). Everything semantic is left in the report for an agent or
human to resolve.

Usage:
    python tools/latex_edit.py --root paper/
    python tools/latex_edit.py --root paper/ --audit-json audit.json
    python tools/latex_edit.py --root paper/ --in-place --yes
    python tools/latex_edit.py --root paper/ --dry-run
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional

try:
    from tools.latex_audit import _filter_reachable, _is_escaped, audit, load_docs
except ImportError:
    from latex_audit import _filter_reachable, _is_escaped, audit, load_docs


@dataclass
class AppliedEdit:
    code: str
    file: str
    line: int
    old: str
    new: str


PERCENT_RE = re.compile(r"(?<=\d)(\s*)%")
DIMENSION_RE = re.compile(r"(\\mathbb\{R\}\s*\^\s*\{)([^}]*)(\})")
DIMENSION_SEP_RE = re.compile(r"(?<=[A-Za-z0-9])\s*x\s*(?=[A-Za-z0-9])")


def _line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def _fix_percent(text: str, rel: str) -> tuple[str, list[AppliedEdit]]:
    edits: list[AppliedEdit] = []
    lines = text.splitlines(keepends=True)

    for index, line in enumerate(lines):
        if "\\url" in line or "\\href" in line:
            continue

        first_percent = next(
            (position for position, char in enumerate(line)
             if char == "%" and not _is_escaped(line, position)),
            None,
        )
        if first_percent is None:
            continue

        def replace(match: re.Match[str]) -> str:
            percent_index = line.find("%", match.start())
            if percent_index != first_percent:
                return match.group(0)
            edits.append(AppliedEdit(
                code="UNIT001",
                file=rel,
                line=index + 1,
                old=match.group(0),
                new=f"{match.group(1)}\\%",
            ))
            return f"{match.group(1)}\\%"

        lines[index] = PERCENT_RE.sub(replace, line)

    return "".join(lines), edits


def _fix_dimensions(text: str, rel: str) -> tuple[str, list[AppliedEdit]]:
    edits: list[AppliedEdit] = []

    def replace(match: re.Match[str]) -> str:
        inner = match.group(2)
        fixed = DIMENSION_SEP_RE.sub(r" \\times ", inner)
        if fixed != inner:
            edits.append(AppliedEdit(
                code="MATH001",
                file=rel,
                line=_line_of(text, match.start()),
                old=match.group(0),
                new=f"{match.group(1)}{fixed}{match.group(3)}",
            ))
        return f"{match.group(1)}{fixed}{match.group(3)}"

    return DIMENSION_RE.sub(replace, text), edits


def _fix_eqref(text: str, keys: Iterable[str], rel: str) -> tuple[str, list[AppliedEdit]]:
    keys = sorted({key for key in keys if key})
    if not keys:
        return text, []
    pattern = re.compile(r"\\eqref\s*\{(" + "|".join(re.escape(key) for key in keys) + r")\}")
    edits: list[AppliedEdit] = []
    for match in pattern.finditer(text):
        edits.append(AppliedEdit(
            code="REF002",
            file=rel,
            line=_line_of(text, match.start()),
            old=match.group(0),
            new=f"\\ref{{{match.group(1)}}}",
        ))
    return pattern.sub(lambda match: f"\\ref{{{match.group(1)}}}", text), edits


def _eqref_keys_from_audit(findings: list[dict]) -> set[str]:
    keys: set[str] = set()
    for finding in findings:
        if finding.get("code") != "REF002":
            continue
        match = re.search(r"\\eqref\{([^}]*)\}", finding.get("message", ""))
        if match:
            keys.add(match.group(1))
    return keys


def _load_audit(args: argparse.Namespace, root: Path) -> dict:
    if args.audit_json:
        return json.loads(Path(args.audit_json).read_text(encoding="utf-8"))
    return audit(
        root,
        ignore=args.ignore,
        main_file=Path(args.main) if args.main else None,
    )


def _copy_project(source: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    if source.is_file():
        shutil.copy2(source, destination / source.name)
        return
    ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", destination.name)
    for child in source.iterdir():
        target = destination / child.name
        if child.is_dir():
            shutil.copytree(child, target, dirs_exist_ok=True, ignore=ignore)
        else:
            shutil.copy2(child, target)


def _diff(old: str, new: str, rel: str) -> str:
    return "".join(difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"a/{rel}",
        tofile=f"b/{rel}",
    ))


def _write_report(
    applied: list[AppliedEdit],
    remaining: dict,
    input_root: Path,
    output_root: Path,
    in_place: bool,
    dry_run: bool = False,
) -> str:
    lines = [
        "# LaTeX Edit Report",
        "",
        f"- Input: `{input_root}`",
        f"- Output: `{output_root}`" if not in_place else "- Output: in-place",
        f"- Safe fixes applied: **{len(applied)}**",
        "",
    ]
    if applied:
        lines.append("## Applied")
        lines.append("")
        for edit in applied:
            lines.append(
                f"- **[{edit.code}]** `{edit.file}:{edit.line}` — "
                f"`{edit.old}` → `{edit.new}`"
            )
        lines.append("")
    else:
        lines.extend(["No safe fixes were applied.", ""])

    summary = remaining.get("summary", {})
    heading = "## Findings (dry-run, before edit)" if dry_run else "## Remaining findings after edit"
    lines.extend([
        heading,
        "",
        f"- Errors: {summary.get('errors', 0)}",
        f"- Warnings: {summary.get('warnings', 0)}",
        f"- Info: {summary.get('infos', 0)}",
        "",
    ])
    by_code: dict[str, list[dict]] = {}
    for finding in remaining.get("findings", []):
        by_code.setdefault(finding["code"], []).append(finding)
    if by_code:
        lines.append("| Code | Count | Example |")
        lines.append("|---|---|---|")
        for code, items in sorted(by_code.items()):
            example = items[0]
            lines.append(
                f"| `{code}` | {len(items)} | `{example['file']}:{example['line']}` "
                f"{example['message']} |"
            )
        lines.append("")
        lines.append(
            "These require an agent/human decision; `latex-edit` intentionally does not rewrite them."
        )
    return "\n".join(lines).rstrip() + "\n"


def run_edit(args: argparse.Namespace) -> int:
    source = Path(args.root).resolve()
    if not source.exists():
        print(f"error: root not found: {source}", file=sys.stderr)
        return 2
    if args.in_place and not args.yes and not args.dry_run:
        print("error: --in-place requires --yes; use --dry-run to preview", file=sys.stderr)
        return 2

    audit_result = _load_audit(args, source)
    eqref_keys = _eqref_keys_from_audit(audit_result.get("findings", []))
    docs = load_docs(source, args.ignore)
    if args.main:
        docs = _filter_reachable(docs, Path(args.main), source)

    changed: list[tuple[str, str, str]] = []
    applied: list[AppliedEdit] = []
    new_texts: dict[str, str] = {}
    for doc in docs:
        original = doc.raw
        updated = original
        updated, percent_edits = _fix_percent(updated, doc.rel)
        updated, dimension_edits = _fix_dimensions(updated, doc.rel)
        updated, eqref_edits = _fix_eqref(updated, eqref_keys, doc.rel)
        applied.extend(percent_edits + dimension_edits + eqref_edits)
        if updated != original:
            changed.append((doc.rel, original, updated))
            new_texts[doc.rel] = updated

    if args.in_place:
        output_root = source
    else:
        default_out = source.parent / f"{source.stem if source.is_file() else source.name}-edited"
        output_root = Path(args.out).resolve() if args.out else default_out
        if not args.dry_run:
            _copy_project(source, output_root)
    report_path = (
        Path(args.report)
        if args.report
        else (output_root / "report.md" if not args.in_place else Path("latex-edit-report.md"))
    )
    patch_path = (
        Path(args.patch)
        if args.patch
        else (output_root / "patch.diff" if not args.in_place else Path("latex-edit.patch"))
    )

    if args.dry_run:
        print(_write_report(applied, audit_result, source, output_root, args.in_place, dry_run=True), end="")
        for rel, old, new in changed:
            print(_diff(old, new, rel), end="")
        return 0

    if args.in_place:
        for rel, _, updated in changed:
            target = output_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(updated, encoding="utf-8")
    else:
        for rel, _, updated in changed:
            target = output_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(updated, encoding="utf-8")

    remaining = audit(
        output_root,
        ignore=args.ignore,
        main_file=Path(args.main) if args.main else None,
    )
    patch = "\n".join(_diff(old, new, rel) for rel, old, new in changed)
    patch_path.parent.mkdir(parents=True, exist_ok=True)
    patch_path.write_text(patch if patch else "# No changes\n", encoding="utf-8")
    report = _write_report(applied, remaining, source, output_root, args.in_place)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")

    print(report, end="")
    if args.fail_on_unresolved and remaining.get("summary", {}).get("errors", 0):
        return 1
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Apply safe, minimal LaTeX fixes identified by latex_audit."
    )
    parser.add_argument("--root", default="paper", help="LaTeX file or directory (default: paper/)")
    parser.add_argument("--out", help="Output directory for the revised copy")
    parser.add_argument("--in-place", action="store_true", help="Edit the original tree (requires --yes)")
    parser.add_argument("--yes", action="store_true", help="Confirm in-place edits")
    parser.add_argument("--dry-run", action="store_true", help="Print the plan and diff without writing")
    parser.add_argument("--audit-json", help="Reuse an existing latex_audit JSON result")
    parser.add_argument("--main", help="Entry .tex file; only edit reachable files")
    parser.add_argument("--ignore", action="append", default=[], help="Glob pattern to ignore; repeatable")
    parser.add_argument("--report", help="Report path (default: <out>/report.md)")
    parser.add_argument("--patch", help="Patch path (default: <out>/patch.diff)")
    parser.add_argument(
        "--fail-on-unresolved", action="store_true",
        help="Return 1 if errors remain after safe fixes",
    )
    args = parser.parse_args(argv)
    return run_edit(args)


if __name__ == "__main__":
    sys.exit(main())
