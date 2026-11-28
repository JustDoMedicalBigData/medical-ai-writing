#!/usr/bin/env python3
"""Multi-dimension heuristic scoring for a LaTeX manuscript (Skill mode D).

This is a *screening* scorer, not a reviewer. Every dimension carries the
evidence it was computed from, and dimensions that need semantic judgement are
marked ``confidence: low`` with ``reviewer_required: true``. Never present the
output as a peer-review verdict, and never derive a "corrected error rate" from
it.

Usage:
    python scripts/score_paper.py --root paper/ --out score.json --report score.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent / "vendor"), str(HERE.parent)]

import latex_audit  # type: ignore  # noqa: E402

SECTIONS = ("abstract", "introduction", "related", "method", "result", "conclusion")

# The keyword scanners below are English-only. A Chinese manuscript would score 0
# on them for reasons unrelated to quality, so those dimensions are marked
# inapplicable instead of being reported as low scores.
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
CJK_THRESHOLD = 0.15
KEYWORD_DIMENSIONS = (
    "report_completeness",
    "logical_argument",
    "reproducibility",
    "writing_quality",
)

AI_PHRASES = (
    "delve", "leverage", "seamless", "robustly", "it is worth noting",
    "in the realm of", "plays a crucial role", "novel paradigm",
)

CLAIM_WORDS = ("prove", "proves", "demonstrat", "superior", "clinical", "generaliz", "state-of-the-art")
HEDGES = ("suggest", "indicat", "consistent with", "may", "we do not claim", "limitation", "remains")


def read_corpus(root: Path) -> tuple[str, list[str]]:
    files = [root] if root.is_file() else sorted(root.rglob("*.tex"))
    parts, names = [], []
    for path in files:
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        text = re.sub(r"(?m)(?<!\\)%.*$", "", text)
        parts.append(text)
        names.append(str(path.relative_to(root if root.is_dir() else root.parent)).replace("\\", "/"))
    return "\n\n".join(parts), names


def count_hits(text: str, needles) -> int:
    low = text.lower()
    return sum(low.count(n.lower()) for n in needles)


def score_completeness(text: str) -> dict:
    checks = {
        "split_statement": bool(re.search(r"(subject|patient)[- ]level split|split by (subject|patient)", text, re.I)),
        "sample_sizes": bool(re.search(r"\b(\d{2,4})\s*(subjects|patients|examinations|cases)", text, re.I)),
        "statistics": bool(re.search(r"(bootstrap|confidence interval|95\\?%|p\s*[<=]\s*\d)", text, re.I)),
        "ethics_or_availability": bool(re.search(r"(ethic|IRB|consent|data availability|publicly available)", text, re.I)),
        "ablation": bool(re.search(r"ablation", text, re.I)),
        "baseline": bool(re.search(r"(baseline|comparator|compared (with|against))", text, re.I)),
    }
    score = round(5 * sum(checks.values()) / len(checks), 2)
    return {
        "score": score,
        "confidence": "low",
        "reviewer_required": True,
        "evidence": checks,
        "note": "仅检查是否出现相关声明，不判断声明是否充分或正确。",
    }


def score_logic(text: str) -> dict:
    claims = count_hits(text, CLAIM_WORDS)
    hedges = count_hits(text, HEDGES)
    ratio = hedges / max(claims, 1)
    score = 5.0 if ratio >= 1.0 else (3.5 if ratio >= 0.5 else 2.0)
    return {
        "score": score,
        "confidence": "low",
        "reviewer_required": True,
        "evidence": {"claim_markers": claims, "hedge_markers": hedges, "hedge_ratio": round(ratio, 2)},
        "note": "用主张词与限定词的比值做筛查；主张是否被证据支撑必须人工/评审层判断（未显著≠等效、单中心≠泛化）。",
    }


def score_consistency(audit: dict) -> dict:
    by_sev: dict[str, int] = {}
    for item in audit.get("findings", []):
        by_sev[item["severity"]] = by_sev.get(item["severity"], 0) + 1
    errors = by_sev.get("error", 0)
    warnings = by_sev.get("warning", 0)
    score = max(0.0, 5.0 - 0.5 * errors - 0.15 * warnings)
    return {
        "score": round(min(score, 5.0), 2),
        "confidence": "high",
        "reviewer_required": False,
        "evidence": {
            "by_severity": by_sev,
            "codes": sorted({i["code"] for i in audit.get("findings", [])}),
        },
        "note": "由确定性审计计算；不覆盖语义一致性（例如结论与结果的措辞冲突）。",
    }


def score_reproducibility(text: str) -> dict:
    checks = {
        "code_availability": bool(re.search(r"(code (is|will be) (available|released)|github)", text, re.I)),
        "hyperparameters": bool(re.search(r"(learning rate|batch size|epochs|optimizer)", text, re.I)),
        "seed": bool(re.search(r"\bseed\b", text, re.I)),
        "hardware": bool(re.search(r"(GPU|A100|A40|V100|hours)", text, re.I)),
        "preprocessing": bool(re.search(r"(preprocess|normaliz|regis)", text, re.I)),
        "evaluation_protocol": bool(re.search(r"(metric|PSNR|SSIM|Dice|AUC)", text, re.I)),
    }
    score = round(5 * sum(checks.values()) / len(checks), 2)
    return {
        "score": score,
        "confidence": "medium",
        "reviewer_required": False,
        "evidence": checks,
    }


def score_writing(text: str) -> dict:
    words = len(text.split())
    abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", text, re.S)
    abstract_words = len(abstract.group(1).split()) if abstract else 0
    ai_hits = count_hits(text, AI_PHRASES)
    score = 5.0
    if abstract_words > 250:
        score -= 1.0
    if ai_hits > 5:
        score -= 1.0
    if words < 1500:
        score -= 0.5
    return {
        "score": round(max(score, 0.0), 2),
        "confidence": "low",
        "reviewer_required": True,
        "evidence": {"words": words, "abstract_words": abstract_words, "ai_phrase_hits": ai_hits},
        "note": "字数与模板化短语筛查，不等于文风评价。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Heuristic multi-dimension scoring.")
    parser.add_argument("--root", default="paper/", help=".tex file or directory")
    parser.add_argument("--out", help="write score JSON here")
    parser.add_argument("--report", help="write Markdown report here")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        print(f"not found: {root}", file=sys.stderr)
        return 2

    text, files = read_corpus(root)
    audit = latex_audit.audit(root)

    compact = re.sub(r"\s+", "", text)
    cjk_ratio = (
        len(CJK_RE.findall(compact)) / len(compact) if compact else 0.0
    )
    language = "zh" if cjk_ratio >= CJK_THRESHOLD else "en"
    applicable = (
        ["full_text_consistency"] if language == "zh" else
        [
            "report_completeness",
            "logical_argument",
            "full_text_consistency",
            "reproducibility",
            "writing_quality",
        ]
    )

    dims = {
        "report_completeness": score_completeness(text),
        "logical_argument": score_logic(text),
        "full_text_consistency": score_consistency(audit),
        "reproducibility": score_reproducibility(text),
        "writing_quality": score_writing(text),
    }
    weights = {
        "report_completeness": 0.25,
        "logical_argument": 0.25,
        "full_text_consistency": 0.25,
        "reproducibility": 0.15,
        "writing_quality": 0.10,
    }
    for key in KEYWORD_DIMENSIONS:
        if key not in applicable:
            dims[key]["applicable"] = False
            dims[key]["score"] = None
            dims[key]["confidence"] = "none"
            dims[key]["reviewer_required"] = True
            dims[key]["note"] = (
                "稿件以中文为主，英文关键词扫描不适用；该维度不予评分（不是 0 分）。"
            )
    for key in applicable:
        dims[key]["applicable"] = True

    total_weight = sum(weights[k] for k in applicable)
    overall = round(
        sum(dims[k]["score"] * weights[k] for k in applicable) / total_weight, 2
    )

    payload = {
        "root": str(root).replace("\\", "/"),
        "files": files,
        "language": language,
        "cjk_ratio": round(cjk_ratio, 3),
        "applicable_dimensions": applicable,
        "dimensions": dims,
        "weights": weights,
        "overall_out_of_5": overall,
        "disclaimer": "启发式筛查，不是同行评审结论；correctness/修正率不由此脚本产生。",
    }

    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# 多维度打分（启发式）",
        "",
        f"- 稿件：`{payload['root']}`　文件数：{len(files)}",
        f"- 语言判定：`{language}`（CJK 占比 {cjk_ratio:.1%}）",
        f"- 加权总分：**{overall} / 5**（仅在 {len(applicable)} 个适用维度上归一）",
        "",
        "| 维度 | 权重 | 分数(0–5) | 置信度 | 需人工/评审 | 依据 |",
        "|---|---|---|---|---|---|",
    ]
    for key, dim in dims.items():
        lines.append(
            "| {k} | {w:.2f} | {s} | {c} | {r} | {e} |".format(
                k=key,
                w=weights[key],
                s="不适用" if dim["score"] is None else dim["score"],
                c=dim["confidence"],
                r="是" if dim["reviewer_required"] else "否",
                e=json.dumps(dim["evidence"], ensure_ascii=False)[:180],
            )
        )
    lines += [
        "",
        "> 打分不是评审结论；`report_completeness` 与 `logical_argument` 只做出现性筛查，必须人工复核。",
    ]
    if language == "zh":
        lines += [
            "> 中文稿只对 `full_text_consistency`（确定性审计）评分；其余维度标「不适用」，"
            "不得当作 0 分或低分解读。",
        ]
    lines += [""]
    report = "\n".join(lines)
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(report)
    if args.report:
        path = Path(args.report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report, encoding="utf-8")
        print(f"report written: {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
