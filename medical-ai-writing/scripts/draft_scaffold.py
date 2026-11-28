#!/usr/bin/env python3
"""Generate a drafting skeleton from a structured brief (Skill mode A).

The scaffold is deliberately *not* a paper generator. It turns a brief into
three auditable artifacts so that prose can then be written against evidence
instead of memory:

  1. ``<out>.tex``      - section skeleton with one TODO block per claim
  2. ``evidence.md``    - claim -> evidence table (every number must trace here)
  3. stdout checklist   - what is still missing before drafting can finish

Every claim must name its evidence. A claim whose evidence is ``MISSING`` is
emitted as a visible ``[UNCONFIRMED: ...]`` marker, so it cannot be silently
shipped as if it were supported.

Usage:
    python scripts/draft_scaffold.py --brief tests/briefs/demo-brief.json \
        --out tests/draft/demo-skeleton.tex --evidence-out tests/draft/evidence.md

Brief schema (JSON):
    {
      "title": "...",                 # required
      "language": "en" | "zh",        # default en
      "documentclass": "article",     # default article
      "packages": ["amsmath", ...],   # optional
      "sections": [
        {"name": "Method", "short": "method",
         "claims": [
           {"id": "C1", "text": "...",
            "evidence": "path/to/artifact or MISSING",
            "strength": "descriptive|comparative|causal|clinical"}
         ]}
      ],
      "notes": "..."                  # optional, goes into the tex header
    }
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TEX_SPECIALS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

STRENGTHS = ("descriptive", "comparative", "causal", "clinical")


def tex_escape(text: str) -> str:
    return "".join(TEX_SPECIALS.get(char, char) for char in text)


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "section"


def load_brief(path: Path) -> dict:
    brief = json.loads(path.read_text(encoding="utf-8"))
    if not brief.get("title"):
        raise SystemExit("brief has no 'title'")
    if not isinstance(brief.get("sections"), list) or not brief["sections"]:
        raise SystemExit("brief has no 'sections'")
    for section in brief["sections"]:
        if not section.get("name"):
            raise SystemExit("a section has no 'name'")
        for claim in section.get("claims", []):
            if not claim.get("id") or not claim.get("text"):
                raise SystemExit(f"section {section['name']}: claim needs 'id' and 'text'")
            strength = claim.get("strength", "descriptive")
            if strength not in STRENGTHS:
                raise SystemExit(
                    f"claim {claim['id']}: strength must be one of {', '.join(STRENGTHS)}"
                )
    return brief


def render_tex(brief: dict) -> str:
    head = [
        f"\\documentclass{{{brief.get('documentclass', 'article')}}}",
    ]
    packages = brief.get("packages") or ["amsmath", "amssymb", "graphicx"]
    head += [f"\\usepackage{{{name}}}" for name in packages]
    head += [
        "",
        f"\\title{{{tex_escape(brief['title'])}}}",
        "% TODO: 补作者与单位；留空可编译，但不得直接投稿。",
        "\\author{}",
        "",
        "\\begin{document}",
        "\\maketitle",
        "",
        "% ============================================================",
        "% 由 scripts/draft_scaffold.py 生成，是写作脚手架，不是成稿。",
        "% TODO 注释必须逐条替换为有证据支撑的正文。",
        "% [UNCONFIRMED: ...] 表示证据缺失，不得原样投稿。",
        "% ============================================================",
    ]
    if brief.get("notes"):
        head.append("% NOTE: " + str(brief["notes"]).replace("\n", " "))

    body: list[str] = []
    for section in brief["sections"]:
        body += ["", f"\\section{{{tex_escape(section['name'])}}}"]
        slug = section.get("short") or slugify(section["name"])
        body.append(f"\\label{{sec:{slug}}}")
        claims = section.get("claims") or []
        if not claims:
            body += [
                "",
                "% TODO: 该节还没有登记任何 claim。先写 claim-evidence 映射，再动笔。",
            ]
            continue
        for claim in claims:
            strength = claim.get("strength", "descriptive")
            evidence = claim.get("evidence", "MISSING")
            body.append("")
            body.append(
                f"% CLAIM {claim['id']} | strength={strength} | evidence={evidence}"
            )
            body.append(
                f"% TODO({claim['id']}): 写 1-3 句支撑该 claim 的正文；"
                "数字只能来自上面这份证据。"
            )
            if evidence == "MISSING":
                body.append(
                    f"[UNCONFIRMED: {claim['id'].lower()} --- {tex_escape(claim['text'])}]"
                )

    tail = ["", "\\end{document}", ""]
    return "\n".join(head + body + tail)


def render_evidence(brief: dict) -> str:
    lines = [
        f"# 证据表 — {brief['title']}",
        "",
        "规则：正文里每个数字、每个比较、每个结论都必须能在本表找到来源。",
        "`MISSING` 的行在正文里以 `[UNCONFIRMED: ...]` 出现，交付前必须补或删。",
        "",
        "| Claim | 章节 | 主张 | 强度 | 证据 | 状态 |",
        "|---|---|---|---|---|---|",
    ]
    unconfirmed = 0
    for section in brief["sections"]:
        for claim in section.get("claims", []):
            evidence = claim.get("evidence", "MISSING")
            ok = evidence != "MISSING"
            if not ok:
                unconfirmed += 1
            lines.append(
                "| {id} | {sec} | {text} | {strength} | `{ev}` | {status} |".format(
                    id=claim["id"],
                    sec=section["name"],
                    text=claim["text"].replace("|", r"\|"),
                    strength=claim.get("strength", "descriptive"),
                    ev=evidence,
                    status="ok" if ok else "**MISSING**",
                )
            )
    lines += [
        "",
        f"合计：{sum(len(s.get('claims', [])) for s in brief['sections'])} 条 claim，"
        f"其中 {unconfirmed} 条缺证据。",
        "",
    ]
    return "\n".join(lines)


def checklist(brief: dict) -> list[str]:
    problems: list[str] = []
    for section in brief["sections"]:
        claims = section.get("claims") or []
        if not claims:
            problems.append(f"{section['name']}: 没有登记 claim（写完也说不清要证明什么）")
            continue
        for claim in claims:
            if claim.get("evidence", "MISSING") == "MISSING":
                problems.append(f"{claim['id']} ({section['name']}): 缺证据")
        if not any(c.get("strength") == "clinical" for c in claims) and section[
            "name"
        ].lower().startswith(("conclusion", "discussion")):
            problems.append(
                f"{section['name']}: 没有 clinical 强度的 claim，正文不得出现 "
                "`clinically` / `diagnostic utility` 之类表述"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a drafting skeleton from a brief.")
    parser.add_argument("--brief", required=True, help="brief JSON path")
    parser.add_argument("--out", required=True, help="output .tex path")
    parser.add_argument("--evidence-out", help="output evidence markdown path")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    args = parser.parse_args(argv)

    brief_path = Path(args.brief)
    if not brief_path.exists():
        print(f"brief not found: {brief_path}", file=sys.stderr)
        return 2
    brief = load_brief(brief_path)

    out = Path(args.out)
    if out.exists() and not args.force:
        print(f"refusing to overwrite {out} (use --force)", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_tex(brief), encoding="utf-8")

    if args.evidence_out:
        path = Path(args.evidence_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_evidence(brief), encoding="utf-8")

    problems = checklist(brief)
    total = sum(len(s.get("claims", [])) for s in brief["sections"])
    print(f"skeleton : {out}")
    if args.evidence_out:
        print(f"evidence : {args.evidence_out}")
    print(f"claims   : {total} in {len(brief['sections'])} sections")
    if problems:
        print(f"blocking : {len(problems)}")
        for item in problems:
            print(f"  - {item}")
    else:
        print("blocking : 0（仍需补正文与引用，脚手架不代写句子）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
