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

Skeleton labels use the ``sec:todo-<slug>`` prefix so that a scaffold written
next to a manuscript cannot collide with the manuscript's own ``sec:*`` labels.

When ``template`` points to a ``.tex`` file, its preamble (everything before
``\\begin{document}``) is copied verbatim, so IEEEtran or journal classes are
preserved. ``author`` fills ``\\author{}``; ``target.sections`` controls the
section order (extra sections are appended).

Usage:
    python scripts/draft_scaffold.py --brief tests/briefs/demo-brief.json \
        --root . --out tests/draft/demo-skeleton.tex \
        --evidence-out tests/draft/evidence.md

Brief schema (JSON):
    {
      "title": "...",                 # required
      "author": "...",                # optional, string or list
      "language": "en" | "zh",        # default en
      "documentclass": "article",     # default article
      "packages": ["amsmath", ...],   # optional
      "template": "path/to/layout.tex",  # optional, preamble is copied
      "target": {"sections": ["Method", "Experiments"]},  # optional, order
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
CLINICAL_WORDS = (
    "clinically",
    "diagnostic utility",
    "clinical utility",
    "generalizable",
    "state-of-the-art",
)
CONCLUDING = ("conclusion", "discussion", "结论", "讨论")


def tex_escape(text: str) -> str:
    return "".join(TEX_SPECIALS.get(char, char) for char in text)


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "section"


def _norm(name: str) -> str:
    return re.sub(r"\s+", "", str(name)).lower()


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


def ordered_sections(brief: dict) -> list[dict]:
    """Order sections by ``target.sections``; append sections outside the target."""
    sections = brief["sections"]
    target = brief.get("target")
    names = target.get("sections") if isinstance(target, dict) else None
    if not isinstance(names, list) or not names:
        return sections
    index = {_norm(name): rank for rank, name in enumerate(names) if str(name).strip()}
    inside = [section for section in sections if _norm(section["name"]) in index]
    inside.sort(key=lambda section: index[_norm(section["name"])])
    outside = [section for section in sections if _norm(section["name"]) not in index]
    return inside + outside


def template_head(brief: dict, root: Path) -> tuple[str | None, str | None]:
    """Return (head, path) where head ends at ``\\maketitle``.

    Using the head up to ``\\maketitle`` preserves a template's own title,
    author block and document-level setup, including templates that place
    ``\\title``/``\\author`` after ``\\begin{document}``.
    """
    raw = brief.get("template")
    if not raw:
        return None, None
    path = Path(str(raw))
    if not path.is_absolute():
        path = root / path
    if path.suffix.lower() != ".tex" or not path.is_file():
        return None, str(raw)
    text = path.read_text(encoding="utf-8")
    if "\\documentclass" not in text or "\\begin{document}" not in text:
        return None, str(raw)
    if "\\maketitle" in text:
        head = text.split("\\maketitle", 1)[0] + "\\maketitle"
    else:
        head = text.split("\\begin{document}", 1)[0].rstrip()
        head += "\n\n\\begin{document}\n\\maketitle"
    return head.rstrip(), str(raw)


def _insert_before(lines: list[str], marker: str, new_lines: list[str]) -> list[str]:
    for index, line in enumerate(lines):
        if marker in line:
            return lines[:index] + new_lines + lines[index:]
    return lines + new_lines


def author_block(brief: dict) -> list[str]:
    author = brief.get("author")
    if isinstance(author, list):
        author = ", ".join(str(item) for item in author)
    author = str(author).strip() if author else ""
    if author:
        return [f"\\author{{{tex_escape(author)}}}"]
    return ["% TODO: 补作者与单位；留空可编译，但不得直接投稿。", "\\author{}"]


def render_tex(brief: dict, root: Path) -> str:
    sections = ordered_sections(brief)
    head_text, template_path = template_head(brief, root)

    if head_text:
        head = [f"% SCAFFOLD: head copied from {template_path}; body is generated below."]
        head += head_text.splitlines()
        if not re.search(r"\\title\s*\{", head_text):
            head = _insert_before(
                head,
                "\\begin{document}",
                [f"\\title{{{tex_escape(brief['title'])}}}"],
            )
        if not re.search(r"\\author\s*\{", head_text):
            head = _insert_before(head, "\\begin{document}", author_block(brief))
    else:
        head = [f"\\documentclass{{{brief.get('documentclass', 'article')}}}"]
        packages = brief.get("packages") or ["amsmath", "amssymb", "graphicx"]
        head += [f"\\usepackage{{{name}}}" for name in packages]
        head += ["", f"\\title{{{tex_escape(brief['title'])}}}"]
        head += author_block(brief)
        head += ["", "\\begin{document}", "\\maketitle"]

    head += [
        "",
        "% ============================================================",
        "% 由 scripts/draft_scaffold.py 生成，是写作脚手架，不是成稿。",
        "% TODO 注释必须逐条替换为有证据支撑的正文。",
        "% [UNCONFIRMED: ...] 表示证据缺失，不得原样投稿。",
        "% 标签使用 sec:todo-* 前缀，避免与正文的 sec:* 标签冲突。",
        "% ============================================================",
    ]
    if brief.get("notes"):
        head.append("% NOTE: " + str(brief["notes"]).replace("\n", " "))

    body: list[str] = []
    for section in sections:
        body += ["", f"\\section{{{tex_escape(section['name'])}}}"]
        slug = section.get("short") or slugify(section["name"])
        body.append(f"\\label{{sec:todo-{slug}}}")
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
    sections = ordered_sections(brief)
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
    total = 0
    for section in sections:
        for claim in section.get("claims", []):
            total += 1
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
        f"合计：{total} 条 claim，其中 {unconfirmed} 条缺证据。",
        "",
    ]
    return "\n".join(lines)


def _evidence_state(evidence: object, root: Path) -> str:
    """Classify evidence as ok / missing / path / inline (mirrors preflight)."""
    text = str(evidence).strip() if evidence is not None else ""
    if text == "MISSING" or not text:
        return "missing"
    head = text.split("#", 1)[0].strip().strip("`'\"")
    first = re.split(r"[\s，,;；、（）()\[\]【】]+", head)[0]
    pathish = (
        "/" in first
        or "\\" in first
        or re.search(
            r"\.(?:csv|tsv|json|txt|md|py|tex|bib|png|jpe?g|pdf|xlsx?|docx?|log|yml|yaml)$",
            first,
            re.IGNORECASE,
        )
    )
    if not pathish:
        return "inline"
    candidate = Path(head.strip().strip("。.;；,)）]】"))
    if not candidate.is_absolute():
        candidate = root / candidate
    return "ok" if candidate.is_file() else "path"


def review(brief: dict, root: Path) -> tuple[list[str], list[str]]:
    """Return (degraded, warnings).

    ``degraded`` are gaps that still allow drafting with ``[UNCONFIRMED]``.
    ``warnings`` are wording risks: clinical language on a non-clinical claim.
    """
    degraded: list[str] = []
    warnings: list[str] = []
    for section in ordered_sections(brief):
        claims = section.get("claims") or []
        if not claims:
            degraded.append(f"{section['name']}: 没有登记 claim（只能写占位）")
            continue
        concluding = _norm(section["name"]).startswith(
            tuple(_norm(name) for name in CONCLUDING)
        )
        for claim in claims:
            evidence = claim.get("evidence", "MISSING")
            state = _evidence_state(evidence, root)
            if state == "missing":
                degraded.append(f"{claim['id']} ({section['name']}): 缺证据")
            elif state == "path":
                degraded.append(
                    f"{claim['id']} ({section['name']}): 证据路径不存在：{evidence}"
                )
            strength = claim.get("strength", "descriptive")
            text = str(claim.get("text", "")).lower()
            hits = [word for word in CLINICAL_WORDS if word in text]
            if concluding and hits and strength != "clinical":
                warnings.append(
                    f"{claim['id']} ({section['name']}): 含 {', '.join(hits)} "
                    f"但 strength={strength}；降级措辞或补临床证据"
                )
    return degraded, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a drafting skeleton from a brief.")
    parser.add_argument("--brief", required=True, help="brief JSON path")
    parser.add_argument("--root", default=".", help="base dir for template/evidence paths")
    parser.add_argument("--out", required=True, help="output .tex path")
    parser.add_argument("--evidence-out", help="output evidence markdown path")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    args = parser.parse_args(argv)

    brief_path = Path(args.brief)
    if not brief_path.exists():
        print(f"brief not found: {brief_path}", file=sys.stderr)
        return 2
    brief = load_brief(brief_path)
    root = Path(args.root)

    out = Path(args.out)
    template = brief.get("template")
    if template:
        template_path = Path(str(template))
        if not template_path.is_absolute():
            template_path = root / template_path
        if template_path.resolve() == out.resolve():
            print("refusing to overwrite the template file itself", file=sys.stderr)
            return 2
    if out.exists() and not args.force:
        print(f"refusing to overwrite {out} (use --force)", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_tex(brief, root), encoding="utf-8")

    if args.evidence_out:
        path = Path(args.evidence_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_evidence(brief), encoding="utf-8")

    degraded, warnings = review(brief, root)
    total = sum(len(section.get("claims", [])) for section in brief["sections"])
    preamble, template_path = template_head(brief, root)
    print(f"skeleton : {out}")
    if args.evidence_out:
        print(f"evidence : {args.evidence_out}")
    print(f"claims   : {total} in {len(brief['sections'])} sections")
    if template_path:
        state = "copied" if preamble else "not usable (fallback to documentclass)"
        print(f"template : {template_path} [{state}]")
    if degraded:
        print(f"degraded : {len(degraded)}")
        for item in degraded:
            print(f"  - {item}")
    else:
        print("degraded : 0（仍需补正文与引用，脚手架不代写句子）")
    if warnings:
        print(f"warnings : {len(warnings)}")
        for item in warnings:
            print(f"  - {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
