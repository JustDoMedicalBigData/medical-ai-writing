#!/usr/bin/env python3
"""Pre-flight gate for Skill mode A (drafting).

Answers one question before any prose is written: *is the input sufficient to
start?*  The answer is deterministic and three-state, so "enough or not" is
reproducible instead of a judgement call:

    ready    (exit 0)  - nothing blocking, nothing degraded
    partial  (exit 1)  - drafting may start, but only on the listed scope
    blocked  (exit 2)  - required input missing; do not write prose

The gate only checks what a machine can check: required fields, section/scope
agreement, claim strength enums, duplicate ids, evidence paths, bib keys, and
an advisory when characterization/comparison wording is backed only by a
`.bib` locator (A9).  It never decides whether a source actually supports a
sentence - that stays a human/agent judgement (see ``rules/intake.md``).

Brief schema extends the ``draft_scaffold.py`` one with intake fields::

    {
      "mode": "drafting",                     # required
      "title": "...",                         # required
      "language": "en" | "zh",                # default en
      "target": {                             # required
        "kind": "course-paper" | "journal",
        "venue": "...",                       # journal only, optional
        "sections": ["Method", "Experiments"] # required, non-empty
      },
      "analysis_unit": "patient" | "study" | "image" | "slice",  # optional
      "template": "path/to/layout.tex",       # optional: layout skeleton (.tex/.cls/.sty),
                                              # not an existing manuscript
      "citations": ["key1", "key2"],          # optional
      "ethics": {"approval": "...", "registration": "..."},      # optional
      "sections": [ ... ]                     # as in draft_scaffold.py
    }

Usage::

    python scripts/preflight.py --brief tests/briefs/demo-brief.json --root .
    python scripts/preflight.py --brief brief.json --bib refs.bib \\
        --out-dir .preflight --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

READY, PARTIAL, BLOCKED = "ready", "partial", "blocked"
EXIT_CODES = {READY: 0, PARTIAL: 1, BLOCKED: 2}
STRENGTHS = ("descriptive", "comparative", "causal", "clinical")
MODES = {"drafting", "a", "论文撰写", "paper-writing", "paper"}

PATHISH = re.compile(
    r"[/\\]|\.(?:csv|tsv|json|txt|md|py|tex|bib|png|jpe?g|pdf|xlsx?|docx?|log|yml|yaml)$",
    re.IGNORECASE,
)
SPLIT_LOCATOR = re.compile(r"[\s，,;；、（）()\[\]【】]+")
URLISH = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)
BIB_ENTRY = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")

# A9 词表：刻画/比较类表述通常需要原文（PDF/笔记）支撑，仅 .bib 键级依据时提示核对。
# 面向英文稿件（与其它 keyword 类检查的语言范围一致）；大小写不敏感的子串匹配。
CHARACTERIZATION_WORDS = (
    "combine", "combines", "combined", "combining",
    "propose", "proposes", "proposed",
    "introduce", "introduces", "introduced",
    "extend", "extends", "extended",
    "outperform", "outperforms", "outperformed",
    "superior", "surpass", "surpasses",
    "improve over", "improves over", "improved over",
    "state-of-the-art",
    "first to",
    "in contrast to",
    "unlike",
    "does not evaluate", "does not report", "does not consider",
    "lacks",
)


def _characterizes_prior(text: str) -> bool:
    lowered = text.lower()
    return any(word in lowered for word in CHARACTERIZATION_WORDS)


def _text(value: object) -> str:
    return str(value).strip() if value is not None else ""


def _norm(name: str) -> str:
    return re.sub(r"\s+", "", name).lower()


def _add(bucket: list[dict], code: str, message: str, **extra: object) -> None:
    item: dict[str, object] = {"code": code, "message": message}
    item.update({key: value for key, value in extra.items() if value is not None})
    bucket.append(item)


def evidence_path(evidence: object) -> str | None:
    """Return a path-like evidence locator, or None for inline/table refs."""
    head = _text(evidence).split("#", 1)[0].strip().strip("`'\"")
    if not head or URLISH.match(head):
        return None
    first = SPLIT_LOCATOR.split(head)[0]
    if PATHISH.search(first):
        return head
    return None


def _resolves(head: str, root: Path) -> bool:
    """True if the locator (or its leading path token) points to a real file."""
    candidates = [head, SPLIT_LOCATOR.split(head)[0]]
    seen: set[str] = set()
    for item in candidates:
        item = item.strip().strip("。.;；,)）]】")
        if not item or item in seen:
            continue
        seen.add(item)
        candidate = Path(item)
        if not candidate.is_absolute():
            candidate = root / candidate
        if candidate.is_file():
            return True
    return False


def read_bib(path: Path) -> list[str] | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return BIB_ENTRY.findall(text)


def evaluate(
    brief_path: str | Path, root: str | Path | None = None, bib: str | Path | None = None
) -> dict:
    """Run the gate and return a JSON-serialisable verdict (never raises)."""
    root_path = Path(root) if root is not None else Path(".")
    result: dict = {
        "schema_version": 1,
        "brief": str(brief_path),
        "verdict": BLOCKED,
        "exit_code": EXIT_CODES[BLOCKED],
        "inputs": {
            "mode": None,
            "title": None,
            "language": None,
            "target": None,
            "template": None,
            "analysis_unit": None,
            "bib": str(bib) if bib else None,
            "root": str(root_path),
        },
        "blocking": [],
        "degraded": [],
        "advisory": [],
        "scope": [],
        "counts": {
            "sections": 0,
            "claims": 0,
            "with_evidence": 0,
            "without_evidence": 0,
        },
    }
    blocking: list[dict] = result["blocking"]
    degraded: list[dict] = result["degraded"]
    advisory: list[dict] = result["advisory"]

    path = Path(brief_path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        _add(blocking, "B1", f"brief 不可读：{exc}")
        return _finalize(result)
    try:
        brief = json.loads(raw)
    except json.JSONDecodeError as exc:
        _add(blocking, "B1", f"brief 不是合法 JSON：第 {exc.lineno} 行第 {exc.colno} 列 {exc.msg}")
        return _finalize(result)
    if not isinstance(brief, dict):
        _add(blocking, "B1", "brief 顶层必须是 JSON 对象")
        return _finalize(result)

    mode = _text(brief.get("mode")).lower()
    result["inputs"]["mode"] = mode or None
    if not mode:
        _add(blocking, "B2", "缺少 mode：无法确认按模式 A（论文撰写）执行")
    elif mode not in MODES:
        _add(blocking, "B2", f"mode={mode!r} 不是论文撰写；本门禁只适用于模式 A")

    title = _text(brief.get("title"))
    result["inputs"]["title"] = title or None
    if not title:
        _add(blocking, "B3", "缺少 title：无法生成稿件头")

    target = brief.get("target")
    scope_names: list[str] = []
    target_kind = ""
    if not isinstance(target, dict):
        _add(blocking, "B4", "缺少 target：写哪个用途（课程论文/期刊投稿）未定")
    else:
        target_kind = _text(target.get("kind"))
        result["inputs"]["target"] = {
            "kind": target_kind or None,
            "venue": _text(target.get("venue")) or None,
            "sections": target.get("sections"),
        }
        if not target_kind:
            _add(blocking, "B4", "target.kind 为空：用途未定，主张强度与篇幅无从判断")
        raw_scope = target.get("sections")
        if not isinstance(raw_scope, list) or not raw_scope:
            _add(blocking, "B5", "target.sections 缺失或为空：章节范围未定")
        else:
            scope_names = [_text(name) for name in raw_scope if _text(name)]
            if not scope_names:
                _add(blocking, "B5", "target.sections 没有有效章节名")
        if target_kind == "journal" and not _text(target.get("venue")):
            _add(advisory, "A7", "target.kind=journal 但未给 venue：格式与引用密度按通用规范处理")

    language = _text(brief.get("language")).lower()
    result["inputs"]["language"] = language or None
    if not language:
        _add(advisory, "A1", "未声明 language：默认按英文处理")
    elif language not in {"en", "zh"}:
        _add(advisory, "A1", f"language={language!r} 不常见：默认按英文处理")

    template = _text(brief.get("template"))
    result["inputs"]["template"] = template or None
    if template:
        candidate = Path(template)
        if not candidate.is_absolute():
            candidate = root_path / candidate
        if not candidate.is_file():
            _add(advisory, "A2", f"模板不存在：{template}；回退到通用 article 结构")

    analysis_unit = _text(brief.get("analysis_unit")).lower()
    result["inputs"]["analysis_unit"] = analysis_unit or None
    if not analysis_unit:
        _add(advisory, "A3", "未声明 analysis_unit（patient/study/image/slice）：全文口径需人工确认")

    sections = brief.get("sections")
    if not isinstance(sections, list) or not sections:
        _add(blocking, "B6", "缺少 sections：没有可写的章节")
        sections = []
    result["counts"]["sections"] = len(sections)

    section_names: set[str] = set()
    scope_set = {_norm(name) for name in scope_names}
    seen_claims: set[str] = set()
    claims_total = with_evidence = without_evidence = 0
    section_rows: list[dict] = []

    for section in sections:
        if not isinstance(section, dict):
            _add(blocking, "B6", "sections 中存在非对象条目")
            continue
        name = _text(section.get("name"))
        if not name:
            _add(blocking, "B6", "存在没有 name 的章节")
            continue
        section_names.add(_norm(name))
        claims = section.get("claims")
        if claims is None:
            claims = []
        if not isinstance(claims, list):
            _add(blocking, "B6", f"章节 {name} 的 claims 必须是数组")
            claims = []

        sec_with = sec_without = 0
        if not claims:
            _add(degraded, "D3", f"{name}：没有登记任何 claim，只能写占位", section=name)
        for claim in claims:
            if not isinstance(claim, dict):
                _add(blocking, "B9", f"章节 {name} 中存在非对象 claim")
                continue
            cid = _text(claim.get("id"))
            text = _text(claim.get("text"))
            if not cid or not text:
                _add(blocking, "B9", f"章节 {name}：claim 需要 id 与 text", section=name)
                continue
            if cid in seen_claims:
                _add(blocking, "B8", f"claim id 重复：{cid}", claim=cid)
                continue
            seen_claims.add(cid)
            strength = _text(claim.get("strength")) or "descriptive"
            if strength not in STRENGTHS:
                _add(
                    blocking,
                    "B10",
                    f"{cid}：strength={strength!r} 不在 {'/'.join(STRENGTHS)} 中",
                    claim=cid,
                )

            claims_total += 1
            evidence = claim.get("evidence")
            if _text(evidence).lower() in {"", "missing"}:
                without_evidence += 1
                sec_without += 1
                _add(
                    degraded,
                    "D1",
                    f"{cid} ({name})：evidence=MISSING → 正文只能写 [UNCONFIRMED]，交付前必须补或删",
                    claim=cid,
                    section=name,
                )
                continue

            head = evidence_path(evidence)
            if head is not None and not _resolves(head, root_path):
                without_evidence += 1
                sec_without += 1
                _add(
                    degraded,
                    "D2",
                    f"{cid} ({name})：证据路径不存在：{head} → 视为缺证据，正文留 [UNCONFIRMED]",
                    claim=cid,
                    section=name,
                    path=head,
                )
                continue

            with_evidence += 1
            sec_with += 1
            if head is None:
                _add(
                    advisory,
                    "A8",
                    f"{cid}：evidence 是内联描述（{_text(evidence)}），无法机器核验",
                    claim=cid,
                )
            elif head.lower().endswith(".bib") and _characterizes_prior(text):
                _add(
                    advisory,
                    "A9",
                    f"{cid} ({name})：刻画/比较表述的证据仅指向 .bib（键级依据，未提供原文）"
                    "→ 建议补原文（PDF/笔记）或降为弱描述，否则按未核对处理",
                    claim=cid,
                    section=name,
                )

        if not claims:
            status = "placeholder"
        elif sec_without and sec_with:
            status = "partial"
        elif sec_without:
            status = "unconfirmed"
        else:
            status = "writable"
        section_rows.append(
            {
                "section": name,
                "in_scope": _norm(name) in scope_set,
                "claims": len(claims),
                "with_evidence": sec_with,
                "without_evidence": sec_without,
                "status": status,
            }
        )

    for name in scope_names:
        if _norm(name) not in section_names:
            _add(blocking, "B7", f"target.sections 声明了 {name}，但 brief 中没有该章节", section=name)

    clinical_words = (
        "clinically",
        "diagnostic utility",
        "clinical utility",
        "generalizable",
        "state-of-the-art",
    )
    for section in sections:
        if not isinstance(section, dict):
            continue
        name = _text(section.get("name")).lower()
        if not name.startswith(("conclusion", "discussion", "结论", "讨论")):
            continue
        for claim in section.get("claims") or []:
            if not isinstance(claim, dict):
                continue
            text = _text(claim.get("text")).lower()
            strength = _text(claim.get("strength")).lower() or "descriptive"
            hits = [word for word in clinical_words if word in text]
            if hits and strength != "clinical":
                _add(
                    advisory,
                    "A5",
                    f"{_text(claim.get('id'))}: 含临床/泛化措辞（{', '.join(hits)}）"
                    f"但 strength={strength}；降级措辞或补临床证据",
                    claim=_text(claim.get("id")),
                )

    ethics = brief.get("ethics")
    if not isinstance(ethics, dict) or not (
        _text(ethics.get("approval")) or _text(ethics.get("registration"))
    ):
        _add(advisory, "A6", "未提供伦理批号/注册号：正文不得出现具体编号，只能写「已获批准」类占位")

    citations = brief.get("citations")
    if bib:
        bib_path = Path(bib)
        if not bib_path.is_absolute():
            bib_path = root_path / bib_path
        entries = read_bib(bib_path)
        if entries is None:
            _add(advisory, "A4", f".bib 不可读：{bib}（相对路径按 --root 解析）；引用键无法核验")
        else:
            if isinstance(citations, list) and citations:
                missing = [str(key) for key in citations if _text(key) not in set(entries)]
                if missing:
                    _add(
                        degraded,
                        "D4",
                        "声明的引用键在 .bib 中不存在：" + ", ".join(missing),
                        keys=missing,
                    )
            result["inputs"]["bib_entries"] = len(entries)
    else:
        _add(advisory, "A4", "未提供 .bib：引用键无法核验，只能引用已读文献")

    result["counts"]["claims"] = claims_total
    result["counts"]["with_evidence"] = with_evidence
    result["counts"]["without_evidence"] = without_evidence
    result["scope"] = section_rows
    return _finalize(result)


def _finalize(result: dict) -> dict:
    if result["blocking"]:
        verdict = BLOCKED
    elif result["degraded"]:
        verdict = PARTIAL
    else:
        verdict = READY
    result["verdict"] = verdict
    result["exit_code"] = EXIT_CODES[verdict]
    return result


def _scope_line(row: dict) -> str:
    status = {
        "writable": "可写（全部 claim 有证据）",
        "partial": "部分可写（其余留 [UNCONFIRMED]）",
        "unconfirmed": "仅可写框架 + [UNCONFIRMED]",
        "placeholder": "仅占位（没有 claim）",
    }[row["status"]]
    scope = "范围内" if row["in_scope"] else "范围外"
    return (
        f"| {row['section']} | {scope} | {row['claims']} | {row['with_evidence']} | "
        f"{row['without_evidence']} | {status} |"
    )


def render_report(result: dict) -> str:
    counts = result["counts"]
    lines = [
        "# 入场检验报告（模式 A）",
        "",
        f"- brief：`{result['brief']}`",
        f"- 判定：**{result['verdict']}**（exit {result['exit_code']}）",
        f"- 规模：{counts['sections']} 节 / {counts['claims']} 条 claim，"
        f"有证据 {counts['with_evidence']}，缺证据 {counts['without_evidence']}",
        "",
        "判定口径：`ready` 可直接开写；`partial` 只能写下列范围；`blocked` 不写正文。",
        "",
        "## 阻塞项（必须补，否则不写）",
        "",
    ]
    lines += [f"- [{item['code']}] {item['message']}" for item in result["blocking"]] or ["- 无"]
    lines += ["", "## 降级项（可写，但必须留可见缺口）", ""]
    lines += [f"- [{item['code']}] {item['message']}" for item in result["degraded"]] or ["- 无"]
    lines += ["", "## 建议项（按默认处理，并写进 summary 的未核实项）", ""]
    lines += [f"- [{item['code']}] {item['message']}" for item in result["advisory"]] or ["- 无"]
    lines += [
        "",
        "## 章节可写范围",
        "",
        "| 章节 | 目标范围 | claim | 有证据 | 缺证据 | 状态 |",
        "|---|---|---|---|---|---|",
    ]
    lines += [_scope_line(row) for row in result["scope"]] or ["| — | — | 0 | 0 | 0 | 无章节 |"]
    lines += [
        "",
        "## 边界（机器判不了）",
        "",
        "- 证据路径存在 ≠ 内容支持该句；文献键存在 ≠ 该文献支持该论断。",
        "- 材料真实性、期刊篇幅匹配、临床终点是否成立，需人工或评审层确认。",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mode A input-sufficiency gate.")
    parser.add_argument("--brief", required=True, help="brief JSON path")
    parser.add_argument("--root", default=".", help="base dir for evidence paths (default: .)")
    parser.add_argument("--bib", help="optional .bib to verify declared citation keys")
    parser.add_argument("--out-dir", help="write intake-report.md and intake.json here")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args(argv)

    result = evaluate(args.brief, root=args.root, bib=args.bib)

    if args.out_dir:
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "intake-report.md").write_text(render_report(result), encoding="utf-8")
        (out_dir / "intake.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_report(result))
        if args.out_dir:
            print(f"artifacts: {Path(args.out_dir) / 'intake-report.md'}, "
                  f"{Path(args.out_dir) / 'intake.json'}")
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
