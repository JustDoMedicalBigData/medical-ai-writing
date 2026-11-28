#!/usr/bin/env python3
"""Self-test for this package: mechanical recall, fix rate, false positives.

Runs the vendored audit on every ``tests/cases/*.tex``, applies the vendored
mechanical fixer, and re-audits. Semantic issues (``semantic: true`` in the
answer file) are reported separately because no deterministic tool can judge
them — they need the Skill's review layer or a human.

This script is self-contained: it never needs the AutoSci repository.

Usage:
    python scripts/eval_local.py --dir . --report evals/eval-report.md
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent / "vendor"), str(HERE.parent)]

import latex_audit  # type: ignore  # noqa: E402
import latex_edit  # type: ignore  # noqa: E402

# Error codes the vendored latex_edit.py can fix without human judgement.
SAFE_AUTOFIX_SCOPE = ("UNIT001", "MATH001", "REF002")


def codes_of(result: dict) -> Counter:
    return Counter(item["code"] for item in result.get("findings", []))


def evaluate(root: Path) -> dict:
    manifest = {}
    manifest_path = root / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = sorted(root.glob(manifest.get("case_glob", "tests/cases/*.tex")))
    expected_dir = root / manifest.get("expected_dir", "tests/expected")

    rows: list[dict] = []
    totals = {
        "cases_total": 0,
        "cases_ok": 0,
        "cases_skipped": 0,
        "cases_error": 0,
        "mech_expected": 0,
        "mech_detected": 0,
        "mech_fixed": 0,
        "mech_fixable": 0,
        "false_positive": 0,
        "new_error": 0,
        "semantic_issues": 0,
    }

    for case in cases:
        totals["cases_total"] += 1
        answer_path = expected_dir / f"{case.stem}.json"
        if not answer_path.exists():
            totals["cases_skipped"] += 1
            rows.append(
                {
                    "case": case.name,
                    "status": "skipped",
                    "reason": f"缺少期望答案 {answer_path.name}",
                }
            )
            continue
        answer = json.loads(answer_path.read_text(encoding="utf-8"))
        # Compare occurrences, not just the set of codes: a case with three
        # undefined refs must not pass against an answer that expects one.
        issues = answer.get("issues", [])
        if issues:
            mech_counts = Counter(
                i["code"] for i in issues if not i.get("semantic")
            )
        elif "mechanical_codes" in answer:
            mech_counts = Counter(answer["mechanical_codes"] or [])
        else:
            mech_counts = Counter(answer.get("codes") or [])
        mech = set(mech_counts)
        semantic = [i for i in issues if i.get("semantic")]

        before = Counter(item["code"] for item in latex_audit.audit(case).get("findings", []))
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "revised"
                with contextlib.redirect_stdout(io.StringIO()):
                    latex_edit.main(
                        [
                            "--root",
                            str(case),
                            "--out",
                            str(out),
                            "--report",
                            str(Path(tmp) / "report.md"),
                            "--patch",
                            str(Path(tmp) / "patch.diff"),
                        ]
                    )
                # The audit resolves .bib relative to the manuscript directory, so the
                # temporary copy needs the bibliography too. Without this the re-audit
                # reports a spurious CITE004 ("no .bib located").
                if out.is_dir():
                    for bib in case.parent.glob("*.bib"):
                        shutil.copy2(bib, out / bib.name)
                after = Counter(
                    item["code"] for item in latex_audit.audit(out).get("findings", [])
                )
        except Exception as exc:  # pragma: no cover - defensive
            totals["cases_error"] += 1
            rows.append({"case": case.name, "status": "error", "error": str(exc)})
            continue

        matched = {code: min(n, before.get(code, 0)) for code, n in mech_counts.items()}
        detected = sorted(code for code, n in matched.items() if n > 0)
        missed = sorted(code for code, n in mech_counts.items() if matched.get(code, 0) < n)
        false_positive = sorted(before - Counter(matched))
        fixed = sorted(
            code
            for code, n in mech_counts.items()
            if before.get(code, 0) > after.get(code, 0)
        )
        new_error = sorted(set(after) - set(before))
        fixable = sorted(mech & set(SAFE_AUTOFIX_SCOPE))

        detected_count = sum(matched.values())
        expected_count = sum(mech_counts.values())
        fp_count = sum(before.values()) - detected_count
        fixed_count = sum(
            max(0, matched.get(code, 0) - after.get(code, 0))
            for code in mech_counts
        )

        totals["mech_expected"] += expected_count
        totals["mech_detected"] += detected_count
        totals["mech_fixed"] += fixed_count
        totals["mech_fixable"] += len(fixable)
        totals["false_positive"] += fp_count
        totals["new_error"] += len(new_error)
        totals["semantic_issues"] += len(semantic)
        totals["cases_ok"] += 1

        rows.append(
            {
                "case": case.name,
                "case_id": answer.get("case_id", case.stem),
                "category": answer.get("category", ""),
                "status": "ok",
                "expected": sorted(mech),
                "expected_count": expected_count,
                "detected": detected,
                "detected_count": detected_count,
                "missed": missed,
                "false_positive": false_positive,
                "false_positive_count": fp_count,
                "fixed": fixed,
                "fixed_count": fixed_count,
                "fixable": fixable,
                "new_error": new_error,
                "semantic_issues": [
                    {"id": i.get("id"), "code": i.get("code"), "fix": i.get("fix")}
                    for i in semantic
                ],
            }
        )

    exp = max(totals["mech_expected"], 1)
    seen = max(totals["mech_detected"] + totals["false_positive"], 1)
    fixable = max(totals["mech_fixable"], 1)
    complete = totals["cases_skipped"] == 0 and totals["cases_error"] == 0
    if complete:
        metrics = {
            "status": "complete",
            "mechanical_recall": round(totals["mech_detected"] / exp, 4),
            "safe_autofix_coverage": round(totals["mech_fixed"] / fixable, 4),
            "safe_autofix_scope": list(SAFE_AUTOFIX_SCOPE),
            "false_positive_rate": round(totals["false_positive"] / seen, 4),
            "new_error_count": totals["new_error"],
            "semantic_issues_pending_review": totals["semantic_issues"],
            "semantic_scored": False,
        }
    else:
        # 缺答案或跑挂时不给百分比：跳过一个用例就报 100% 等同于虚报。
        metrics = {
            "status": "incomplete",
            "mechanical_recall": None,
            "safe_autofix_coverage": None,
            "safe_autofix_scope": list(SAFE_AUTOFIX_SCOPE),
            "false_positive_rate": None,
            "new_error_count": totals["new_error"],
            "semantic_issues_pending_review": totals["semantic_issues"],
            "semantic_scored": False,
            "blocking_cases": [
                {"case": row["case"], "status": row["status"],
                 "reason": row.get("reason") or row.get("error")}
                for row in rows
                if row.get("status") in {"skipped", "error"}
            ],
        }
    return {"root": str(root), "manifest": manifest, "totals": totals, "metrics": metrics, "cases": rows}


def to_markdown(result: dict) -> str:
    m = result["metrics"]
    t = result["totals"]
    complete = m.get("status") == "complete"

    def pct(value) -> str:
        return "未评定" if value is None else f"{value:.1%}"

    lines = [
        "# 自测报告（机械层）",
        "",
        f"- 用例根目录：`{Path(result['root']).name}/`（技能包根）",
        f"- 用例：{t['cases_total']} 个（成功 {t['cases_ok']} / 跳过 {t['cases_skipped']} / 失败 {t['cases_error']}）",
        f"- 机械可查错误数：{t['mech_expected']}",
        f"- 检出：{t['mech_detected']}　误报：{t['false_positive']}　新增错误：{t['new_error']}",
        f"- 语义类问题（需评审层/人工）：{t['semantic_issues']}（**未自动评分**）",
        "",
    ]
    if not complete:
        lines += [
            "> ⚠️ **本次自测不完整，百分比一律记为「未评定」。**",
            "> 缺期望答案或用例执行失败时，剩余用例的命中率不能代表整体能力。",
            "",
        ]
    lines += [
        "| 指标 | 值 | 口径 |",
        "|---|---|---|",
        f"| 机械检出率 | {pct(m['mechanical_recall'])} | 检出 ∩ 期望 / 期望 |",
        f"| 安全自动修复覆盖率 | {pct(m['safe_autofix_coverage'])} | 仅统计 `{'`, `'.join(m['safe_autofix_scope'])}` 这类可机械判定的码 |",
        f"| 误报率 | {pct(m['false_positive_rate'])} | 期望外的告警 / 全部告警 |",
        f"| 新增错误 | {m['new_error_count']} | 修复后新出现的码 |",
        "",
        "> `latex_edit.py` 只应用**无歧义的机械修复**（转义 `%`、维度乘号、`\\eqref` 误用）。",
        "> `CITE001`、`ABBR001`、`FLOAT001/FLOAT002`、`REF001` 需要判断上下文才能改，",
        "> 由 Skill 的修订层实改，不能用确定性脚本替代；其正确修正数需人工或评审层判定。",
        "",
        "## 逐用例",
        "",
        "| 用例 | 类别 | 计数(期望/检出/误报) | 期望码 | 漏检 | 误报 | 已修 | 新增 | 语义待审 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in result["cases"]:
        if row.get("status") != "ok":
            lines.append(f"| {row['case']} | - | - | - | - | - | - | - | {row.get('reason', row.get('error'))} |")
            continue
        lines.append(
            "| {case} | {cat} | {cnt} | {exp} | {miss} | {fp} | {fix} | {new} | {sem} |".format(
                case=row["case"],
                cat=row.get("category", ""),
                cnt="{}/{}/{}".format(
                    row.get("expected_count", len(row["expected"])),
                    row.get("detected_count", len(row["detected"])),
                    row.get("false_positive_count", len(row["false_positive"])),
                ),
                exp=", ".join(row["expected"]) or "—",
                miss=", ".join(row["missed"]) or "—",
                fp=", ".join(row["false_positive"]) or "—",
                fix=", ".join(row["fixed"]) or "—",
                new=", ".join(row["new_error"]) or "—",
                sem=len(row.get("semantic_issues", [])),
            )
        )
    lines += [
        "",
        "## 口径说明",
        "",
        "- 检出率 = 检出 ∩ 期望 / 期望；误报率 = 期望外的告警 / 全部告警。",
        "- 修复覆盖率只对 `UNIT001` / `MATH001` / `REF002` 计算，其余码不由机械脚本修复。",
        "- 语义类问题只登记，不计入机械指标；其正确修正数需人工或评审层判定。",
        "- 本目录用例均为本地自造，**未使用课程官方评测材料**。",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Self-test the writing Skill package.")
    parser.add_argument("--dir", default=".", help="package root (default: .)")
    parser.add_argument("--report", help="write a Markdown report here")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    result = evaluate(Path(args.dir).resolve())
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(to_markdown(result))
    if args.report:
        path = Path(args.report)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(to_markdown(result), encoding="utf-8")
        print(f"\nreport written: {path}")
    if result["metrics"].get("status") != "complete":
        print(
            "\nINCOMPLETE: 有用例被跳过或执行失败，百分比已记为「未评定」。",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
