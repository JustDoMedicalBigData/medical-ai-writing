#!/usr/bin/env python3
"""One-command verification gate for the whole package.

Everything that used to be a manual checklist is encoded here, so a change that
silently breaks the package fails loudly instead of shipping green.

Checks
------
1. `tests/clean` audits to 0 findings (baseline is really clean).
2. `tests/draft` audits to 0 findings (the scaffold template is not dirty).
3. Every spec's anchors match exactly once (dry run, nothing written).
4. Every expected answer's `source_sha256` still matches its clean source.
5. Every case's actual audit codes equal its expected mechanical codes
   (catches hand-edited cases and silently changed detectors).
6. `eval_local.evaluate()` reports `status=complete` with the advertised numbers.
7. Negative test: a broken anchor must make `inject_errors` exit non-zero.
8. Mode A intake gate: the demo brief must stay `partial` with the expected
   blocking/degraded split, and dropping `target` must turn it `blocked`;
   A5 must fire only when clinical wording meets a non-clinical claim.
9. A root inside a dot-directory must still be audited (not "0 files").
10. The scaffold must copy an IEEEtran template, keep its author/title, order
    sections by `target.sections`, and use `sec:todo-*` labels.
11. Identifier-like tokens (A9, RQ1, A40) and vendor names (NVIDIA) must not
    be reported as undefined acronyms.
12. Intake A9: characterization/comparison wording backed only by a `.bib`
    evidence locator must fire advisory A9 exactly once, while the same wording
    backed by a content file must not.

Usage:
    python scripts/check_all.py [--dir .]
Exit code: 0 = all checks pass, 1 = at least one failed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "vendor")]

import draft_scaffold  # type: ignore  # noqa: E402
import eval_local  # type: ignore  # noqa: E402
import inject_errors  # type: ignore  # noqa: E402
import latex_audit  # type: ignore  # noqa: E402
import preflight  # type: ignore  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))


def codes_of(root: Path) -> Counter:
    return Counter(item["code"] for item in latex_audit.audit(root).get("findings", []))


def check_clean(root: Path) -> None:
    clean = root / "tests" / "clean"
    files = sorted(clean.glob("*.tex"))
    if not files:
        record("clean 基线存在", False, "tests/clean 下没有 .tex")
        return
    found = codes_of(clean)
    record("clean 基线 0 告警", not found, ", ".join(sorted(found)) or f"{len(files)} 个文件")


def check_draft(root: Path) -> None:
    draft = root / "tests" / "draft"
    files = sorted(draft.glob("*.tex"))
    if not files:
        record("撰写夹具存在", False, "tests/draft 下没有 .tex")
        return
    found = codes_of(draft)
    record("撰写夹具 0 告警", not found, ", ".join(sorted(found)) or f"{len(files)} 个文件")


def check_specs(root: Path) -> None:
    specs_dir = root / "tests" / "specs"
    specs = sorted(specs_dir.glob("*.json"))
    if not specs:
        record("注入规格存在", False, "tests/specs 为空")
        return
    bad: list[str] = []
    for spec_path in specs:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        src = root / spec["source"]
        if not src.exists():
            bad.append(f"{spec_path.name}: 源稿缺失 {spec['source']}")
            continue
        try:
            inject_errors.apply_injections(
                src.read_text(encoding="utf-8"), spec.get("injections", [])
            )
        except SystemExit as exc:
            bad.append(f"{spec_path.name}: {exc}")
    record("规格锚点唯一匹配", not bad, "; ".join(bad) or f"{len(specs)} 份规格")


def check_provenance(root: Path) -> None:
    stale: list[str] = []
    for expected in sorted((root / "tests" / "expected").glob("*.json")):
        payload = json.loads(expected.read_text(encoding="utf-8"))
        src = root / payload["source"]
        if not src.exists():
            stale.append(f"{expected.stem}: 源稿缺失")
            continue
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        if digest != payload.get("source_sha256"):
            stale.append(f"{expected.stem}: 源稿已改，答案过期")
    record("答案与源稿同步", not stale, "; ".join(stale) or "sha256 全部一致")


def check_case_codes(root: Path) -> None:
    mismatched: list[str] = []
    expected_dir = root / "tests" / "expected"
    cases = sorted((root / "tests" / "cases").glob("*.tex"))
    for case in cases:
        answer = expected_dir / f"{case.stem}.json"
        if not answer.exists():
            mismatched.append(f"{case.name}: 无答案")
            continue
        payload = json.loads(answer.read_text(encoding="utf-8"))
        issues = payload.get("issues", [])
        if issues:
            expected = Counter(i["code"] for i in issues if not i.get("semantic"))
        else:
            expected = Counter(payload.get("mechanical_codes", []))
        actual = codes_of(case)
        if actual != expected:
            mismatched.append(
                f"{case.name}: 实际 {dict(sorted(actual.items()))} != 期望 {dict(sorted(expected.items()))}"
            )
    record("用例码集与答案一致", not mismatched, "; ".join(mismatched) or f"{len(cases)} 个用例")


def check_eval(root: Path) -> None:
    result = eval_local.evaluate(root)
    metrics = result["metrics"]
    if metrics.get("status") != "complete":
        record("自测完整", False, json.dumps(metrics.get("blocking_cases"), ensure_ascii=False))
        return
    record("自测完整", True, f"{result['totals']['cases_ok']} 个用例全部执行")
    ok = (
        metrics["mechanical_recall"] == 1.0
        and metrics["false_positive_rate"] == 0.0
        and metrics["new_error_count"] == 0
    )
    record(
        "自测指标达标",
        ok,
        f"recall={metrics['mechanical_recall']} fp={metrics['false_positive_rate']} new={metrics['new_error_count']}",
    )


def check_preflight(root: Path) -> None:
    brief = root / "tests" / "briefs" / "demo-brief.json"
    if not brief.exists():
        record("入场门禁回归", False, "缺少 tests/briefs/demo-brief.json")
        return
    result = preflight.evaluate(brief, root=root)
    degraded = Counter(item["code"] for item in result["degraded"])
    ok = (
        result["verdict"] == "partial"
        and not result["blocking"]
        and degraded == Counter({"D1": 1, "D2": 4})
    )
    detail = (
        f"demo-brief → {result['verdict']} "
        f"blocking={len(result['blocking'])} degraded={dict(sorted(degraded.items()))}"
    )

    with tempfile.TemporaryDirectory() as tmp:
        payload = json.loads(brief.read_text(encoding="utf-8"))
        payload.pop("target", None)
        broken = Path(tmp) / "no-target.json"
        broken.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        negative = preflight.evaluate(broken, root=root)
    negative_ok = negative["verdict"] == "blocked" and negative["exit_code"] == 2
    ok = ok and negative_ok
    detail += f"；去掉 target → {negative['verdict']}"

    with tempfile.TemporaryDirectory() as tmp:
        payload = json.loads(brief.read_text(encoding="utf-8"))
        for section in payload["sections"]:
            if section["name"].lower().startswith(("conclusion", "discussion")):
                section["claims"][0]["text"] = "The model is clinically useful."
        clinical = Path(tmp) / "clinical.json"
        clinical.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        clinical_result = preflight.evaluate(clinical, root=root)
    demo_a5 = [item for item in result["advisory"] if item["code"] == "A5"]
    clinical_a5 = [item for item in clinical_result["advisory"] if item["code"] == "A5"]
    a5_ok = not demo_a5 and len(clinical_a5) == 1
    ok = ok and a5_ok
    detail += f"；A5 仅在临床措辞时触发={a5_ok}"
    record("入场门禁回归", ok, detail)


def check_hidden_root(root: Path) -> None:
    with tempfile.TemporaryDirectory(prefix=".audit-") as tmp:
        base = Path(tmp)
        (base / "a.tex").write_text(
            "\\documentclass{article}\n\\begin{document}\nPlain text.\n\\end{document}\n",
            encoding="utf-8",
        )
        result = latex_audit.audit(base)
    ok = result.get("file_count") == 1 and not result.get("findings")
    record(
        "点目录可审计",
        ok,
        f"file_count={result.get('file_count')}, findings={len(result.get('findings', []))}",
    )


def check_scaffold_template(root: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "layout.tex").write_text(
            "\\documentclass[journal]{IEEEtran}\n"
            "\\begin{document}\n\\title{T}\n\\author{A and B}\n\\maketitle\n",
            encoding="utf-8",
        )
        brief = {
            "title": "T",
            "author": "A and B",
            "template": "layout.tex",
            "target": {"sections": ["Method", "Results"]},
            "sections": [
                {"name": "Results", "claims": []},
                {"name": "Method", "claims": []},
                {
                    "name": "Conclusion",
                    "claims": [
                        {
                            "id": "C9",
                            "text": "The model is clinically useful.",
                            "evidence": "MISSING",
                            "strength": "descriptive",
                        }
                    ],
                },
            ],
        }
        text = draft_scaffold.render_tex(brief, base)
        _, warnings = draft_scaffold.review(brief, base)
    ok = (
        "\\documentclass[journal]{IEEEtran}" in text
        and "\\author{A and B}" in text
        and "sec:todo-method" in text
        and text.index("sec:todo-method") < text.index("sec:todo-results")
        and len(warnings) == 1
    )
    record("脚手架沿用模板", ok, "class/author copied, target order, todo labels, A5 warning")


def check_acronym_noise(root: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "a.tex").write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "A9, RQ1, A40, NVIDIA and ZZZQ appear here.\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        findings = latex_audit.audit(base).get("findings", [])
    codes = Counter(item["code"] for item in findings)
    undefined = [item for item in findings if item["code"] == "ABBR001"]
    ok = codes == Counter({"ABBR001": 1}) and "ZZZQ" in undefined[0]["message"]
    record("缩写噪声过滤", ok, f"{dict(codes)}")


def check_intake_a9() -> None:
    """A9 regression: characterization wording backed only by a `.bib` locator
    must fire advisory A9 exactly once; the same wording backed by a content
    file, and non-characterization wording on the same `.bib`, must not."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "refs.bib").write_text(
            "@article{kara2024,\n  title={Soft Prior Diffusion Bridges},\n"
            "  author={Kara, A. and Ozgun, R.},\n  year={2024}\n}\n",
            encoding="utf-8",
        )
        (base / "paper-notes.md").write_text(
            "Kara 2024 reading notes: combines a soft prior with recursive sampling;\n"
            "outperforms pix2pix on tumor SSIM in their Table 2.\n",
            encoding="utf-8",
        )
        wording = (
            "Kara et al. combine a soft prior with recursive sampling and "
            "outperform GAN baselines."
        )
        brief = {
            "mode": "drafting",
            "title": "A9 probe",
            "language": "en",
            "target": {"kind": "journal", "sections": ["Related Work"]},
            "analysis_unit": "patient",
            "citations": ["kara2024"],
            "sections": [
                {
                    "name": "Related Work",
                    "claims": [
                        {
                            "id": "K1",
                            "text": wording,
                            "evidence": "refs.bib",
                            "strength": "comparative",
                        },
                        {
                            "id": "K2",
                            "text": wording,
                            "evidence": "paper-notes.md",
                            "strength": "comparative",
                        },
                        {
                            "id": "K3",
                            "text": "Diffusion bridge models are studied for medical image translation.",
                            "evidence": "refs.bib",
                            "strength": "descriptive",
                        },
                    ],
                }
            ],
        }
        path = base / "a9-brief.json"
        path.write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
        result = preflight.evaluate(path, root=base, bib=base / "refs.bib")
    a9 = [item for item in result["advisory"] if item.get("code") == "A9"]
    ok = len(a9) == 1
    record(
        "A9 键级依据提示",
        ok,
        f"A9 命中 {len(a9)} 次（期望 1：K1 仅 .bib 触发；K2 有原文笔记、K3 无刻画措辞不触发）",
    )


def check_negative(root: Path) -> None:
    spec_path = root / "tests" / "specs" / "consistency-001.json"
    if not spec_path.exists():
        record("负向测试（坏锚点）", False, "缺少 consistency-001.json")
        return
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if not spec.get("injections"):
        record("负向测试（坏锚点）", False, "规格没有注入项，无法测试")
        return
    src = root / spec["source"]
    broken = json.loads(json.dumps(spec))
    broken["injections"][0]["anchor"] = "___ANCHOR_THAT_DOES_NOT_EXIST___"
    try:
        inject_errors.apply_injections(src.read_text(encoding="utf-8"), broken["injections"])
    except SystemExit:
        record("负向测试（坏锚点）", True, "坏锚点被拒绝")
    else:
        record("负向测试（坏锚点）", False, "坏锚点没有被拒绝")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify the whole Skill package.")
    parser.add_argument("--dir", default=".", help="package root (default: .)")
    args = parser.parse_args(argv)
    root = Path(args.dir).resolve()

    check_clean(root)
    check_draft(root)
    check_specs(root)
    check_provenance(root)
    check_case_codes(root)
    check_eval(root)
    check_negative(root)
    check_preflight(root)
    check_intake_a9()
    check_hidden_root(root)
    check_scaffold_template(root)
    check_acronym_noise(root)

    width = max(len(name) for name, _, _ in RESULTS)
    for name, ok, detail in RESULTS:
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name.ljust(width)}  {detail}")

    failed = [name for name, ok, _ in RESULTS if not ok]
    print()
    if failed:
        print(f"{len(failed)} 项未通过：{', '.join(failed)}")
        return 1
    print(f"全部 {len(RESULTS)} 项通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
