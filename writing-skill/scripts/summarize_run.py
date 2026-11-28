#!/usr/bin/env python3
"""Validate a change ledger and render a complete summary; never grades science itself."""
import argparse
import difflib
import json
import math
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def choices(value, allowed, label):
    require(isinstance(value, str) and value in allowed, f"Invalid {label}: {value!r}")


def number(value, label, integer=False):
    require(value is None or (type(value) in (int, float) and math.isfinite(value)
            and value >= 0 and (not integer or type(value) is int)), f"Invalid {label}")


def strings(value, label):
    require(isinstance(value, list) and all(nonempty(x) for x in value), f"Invalid {label}")


def indexed(value, label):
    require(isinstance(value, list), f"{label} must be a list")
    result = {}
    for item in value:
        require(isinstance(item, dict) and nonempty(item.get("id")), f"Missing {label} id")
        require(item["id"] not in result, f"Duplicate {label} id: {item['id']}")
        result[item["id"]] = item
    return result


def references(value, known, label):
    strings(value, label)
    require(len(value) == len(set(value)) and all(x in known for x in value),
            f"Duplicate or unknown reference in {label}")


def delivered(change):
    return all(loc["saved"] and loc["verified"] for loc in change["locations"])


def validate_run(run):
    require(isinstance(run, dict) and type(run.get("schema_version")) is int
            and run["schema_version"] == 1, "Unsupported run schema")
    require(nonempty(run.get("run_id")), "Missing run_id")
    choices(run["delivery"], {"online", "local"}, "delivery")
    choices(run["access"]["state"], {"editable", "read_only", "auth_required", "unverified",
            "not_applicable"}, "access.state")
    require(nonempty(run["access"].get("evidence")), "Missing access evidence")
    require(run["delivery"] != "online" or run["access"]["state"] != "not_applicable",
            "Online delivery requires an access state")
    for key in ("reviewed", "not_reviewed"):
        strings(run["scope"][key], f"scope.{key}")
    tasks = indexed(run["tasks"], "task")
    for task in tasks.values():
        choices(task["status"], {"completed", "partial", "blocked"}, "task status")
        require(nonempty(task.get("description")) and nonempty(task.get("evidence")),
                "Every task requires a description and status evidence")
    for key in ("human_requests", "tool_calls", "elapsed_seconds"):
        number(run[key], key, integer=key != "elapsed_seconds")
    actions = run["human_actions"]
    require(actions is None or isinstance(actions, list), "Invalid human_actions")
    if actions is not None:
        for action in actions:
            require(isinstance(action, dict) and nonempty(action.get("kind"))
                    and nonempty(action.get("description")), "Invalid human action")
    changes = indexed(run["changes"], "change")
    for change in changes.values():
        require(nonempty(change.get("reason")) and nonempty(change.get("verification")),
                "Every change requires reason and verification evidence/status")
        locations = change["locations"]
        require(isinstance(locations, list) and locations, "Change needs locations")
        for loc in locations:
            require(isinstance(loc, dict), "Invalid location")
            for key in ("file", "anchor"):
                require(nonempty(loc.get(key)), f"Missing location {key}")
            require(isinstance(loc.get("before"), str) and isinstance(loc.get("after"), str)
                    and loc["before"] != loc["after"], "Change must alter text")
            require(type(loc.get("saved")) is bool and type(loc.get("verified")) is bool,
                    "saved/verified must be booleans")
    issues = indexed(run["issues"], "issue")
    for issue in issues.values():
        choices(issue["status"], {"corrected", "partial", "unresolved", "suspected"}, "issue status")
        require(nonempty(issue.get("reason")) and nonempty(issue.get("category")), "Invalid issue")
        references(issue["change_ids"], changes, "issue.change_ids")
        if "locations" in issue:
            strings(issue["locations"], "issue.locations")
        if issue["status"] == "corrected":
            require(issue["change_ids"] and all(delivered(changes[c]) for c in issue["change_ids"]),
                    "Corrected issue must reference saved and verified actual changes")
    validation = run["validation"]
    choices(validation["save"], {"verified", "partial", "failed", "not_attempted"}, "save status")
    choices(validation["compile"], {"passed", "failed", "not_run", "unavailable"}, "compile status")
    strings(validation["notes"], "validation.notes")
    require(validation["save"] != "verified" or all(delivered(c) for c in changes.values()),
            "Global save verification conflicts with change states")
    return tasks, changes, issues


def score(judgments, changes):
    require(isinstance(judgments, dict) and type(judgments.get("schema_version")) is int
            and judgments["schema_version"] == 1, "Unsupported judgments schema")
    require(judgments.get("error_set_complete") is True, "Complete independent error set required")
    errors = indexed(judgments["errors"], "ground truth error")
    counts = dict.fromkeys(("correct", "missed", "partial", "incorrect", "flagged_only"), 0)
    fixable = 0
    for error in errors.values():
        require(type(error.get("fixable")) is bool
                and type(error.get("all_occurrences_fixed")) is bool, "Invalid judgment flags")
        choices(error["outcome"], set(counts), "judgment outcome")
        require(nonempty(error.get("evidence")), "Judgment requires independent evidence")
        references(error["change_ids"], changes, "judgment.change_ids")
        if error["outcome"] == "correct":
            require(error["fixable"] and error["all_occurrences_fixed"] and error["change_ids"]
                    and all(delivered(changes[c]) for c in error["change_ids"]),
                    "Correct judgment requires all occurrences fixed in saved, verified changes")
        if error["fixable"]:
            fixable += 1
            counts[error["outcome"]] += 1
    extra = {}
    for key in ("false_positives", "introduced_errors"):
        items = indexed(judgments[key], key)
        require(all(nonempty(x.get("evidence")) for x in items.values()), f"Missing {key} evidence")
        extra[key] = len(items)
    return {"evaluation": "independent", "seeded_errors_total": len(errors),
            "nonfixable_errors": len(errors) - fixable, "fixable_errors": fixable,
            "correct_fixes": counts["correct"],
            "correct_fix_rate": counts["correct"] / fixable if fixable else None,
            "not_correctly_fixed": fixable - counts["correct"], "outcomes": counts, **extra}


def metrics_for(run, judgments=None):
    tasks, changes, issues = validate_run(run)
    complete = sum(t["status"] == "completed" for t in tasks.values())
    quality = {"evaluation": "not_assessed", "seeded_errors_total": None,
               "nonfixable_errors": None, "fixable_errors": None, "correct_fixes": None,
               "correct_fix_rate": None, "not_correctly_fixed": None, "outcomes": None,
               "false_positives": None, "introduced_errors": None}
    if judgments is not None:
        quality = score(judgments, changes)
    return {"schema_version": 1, "run_id": run["run_id"], "delivery": run["delivery"],
            "tasks_total": len(tasks), "tasks_completed": complete,
            "task_completion_rate": complete / len(tasks) if tasks else None,
            "human_requests": run["human_requests"],
            "human_actions": len(run["human_actions"]) if run["human_actions"] is not None else None,
            "tool_calls": run["tool_calls"], "elapsed_seconds": run["elapsed_seconds"],
            "changes_recorded": len(changes),
            "changes_saved_and_verified": sum(delivered(c) for c in changes.values()),
            "self_reported_corrected_issues": sum(i["status"] == "corrected" for i in issues.values()),
            "quality": quality}


def shown(value):
    return "未记录/未定义" if value is None else str(value)


def percent(value):
    return "未定义" if value is None else f"{value:.2%}"


def quote(value):
    return "\n".join("> " + line for line in (value or "（空文本）").splitlines())


def render(run, metrics, title="修改 summary"):
    lines = [f"# {title} — {run['run_id']}", "", f"交付：{run['delivery']}；权限：{run['access']['state']}。",
             run["access"]["evidence"], "", "## 全部实际修改", ""]
    if not run["changes"]:
        lines.append("无实际修改。")
    for change in run["changes"]:
        lines += [f"### {change['id']}", "", f"依据：{change['reason']}", ""]
        for loc in change["locations"]:
            lines += [f"位置：{loc['file']} — {loc['anchor']}", "", "改前：", quote(loc["before"]),
                      "", "改后：", quote(loc["after"]), "",
                      f"已保存：{loc['saved']}；已重读验证：{loc['verified']}。", ""]
        lines += [f"验证：{change['verification']}", ""]
    lines += ["## 问题状态（按根本问题）", ""]
    for issue in run["issues"]:
        lines += [f"- {issue['id']} [{issue['status']}] {issue['category']}：{issue['reason']}；变更 {', '.join(issue['change_ids']) or '无'}"]
        if issue.get("locations"):
            lines += ["  位置：" + "；".join(issue["locations"])]
    lines += ["", "## 范围与交付验证", "", "已审查：" + ("；".join(run["scope"]["reviewed"]) or "无"),
              "未审查：" + ("；".join(run["scope"]["not_reviewed"]) or "记录中无"),
              f"保存：{run['validation']['save']}；编译：{run['validation']['compile']}。", ""]
    lines += [f"- {note}" for note in run["validation"]["notes"]]
    lines += ["", "## 效率", "", f"任务完成：{metrics['tasks_completed']}/{metrics['tasks_total']}（{percent(metrics['task_completion_rate'])}）。",
              f"人工请求：{shown(metrics['human_requests'])}；观察到的人工操作：{shown(metrics['human_actions'])}。",
              f"工具调用：{shown(metrics['tool_calls'])}；耗时秒数：{shown(metrics['elapsed_seconds'])}。", ""]
    for task in run["tasks"]:
        lines += [f"- {task['id']} [{task['status']}] {task['description']}：{task['evidence']}"]
    for action in run["human_actions"] or []:
        lines += [f"- 人工操作 {action['kind']}：{action['description']}"]
    quality = metrics["quality"]
    lines += ["", "## 修改质量评价", ""]
    if quality["evaluation"] == "not_assessed":
        lines += ["预埋错误指标未评定：没有完整独立标准答案。",
                  f"按本次记录自报完整修正：{metrics['self_reported_corrected_issues']}；不作为外部正确率。"]
    else:
        lines += [f"可修正错误：{quality['fixable_errors']}；正确修正：{quality['correct_fixes']}；正确修正率：{percent(quality['correct_fix_rate'])}。",
                  f"漏改/未正确修正：{quality['not_correctly_fixed']}；误报：{quality['false_positives']}；新增错误：{quality['introduced_errors']}。",
                  f"完整预埋错误总数：{quality['seeded_errors_total']}；不可修正：{quality['nonfixable_errors']}。",
                  "分项：" + json.dumps(quality["outcomes"], ensure_ascii=False)]
    return "\n".join(lines) + "\n"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def source_exports(original, revised):
    before, after = Path(original).read_bytes(), Path(revised).read_bytes()
    diff = list(difflib.unified_diff(before.decode("utf-8-sig").splitlines(),
                after.decode("utf-8-sig").splitlines(), fromfile="original.tex",
                tofile="revised.tex", lineterm=""))
    return {"original.tex": before, "revised.tex": after,
            "changes.diff": (("\n".join(diff) + "\n") if diff else "").encode("utf-8")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("--judgments", help="Independent post-delivery judgments only")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--original-source", help="Complete original UTF-8 LaTeX fragment")
    parser.add_argument("--revised-source", help="Complete, already-edited UTF-8 LaTeX fragment")
    args = parser.parse_args()
    try:
        require(bool(args.original_source) == bool(args.revised_source),
                "--original-source and --revised-source must be provided together")
        run = load(args.run)
        metrics = metrics_for(run, load(args.judgments) if args.judgments else None)
        payloads = {
            "metrics.json": (json.dumps(metrics, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
            "summary.md": render(run, metrics).encode("utf-8"),
            "review_report.md": render(run, metrics, title="审查报告").encode("utf-8")}
        if args.original_source:
            payloads.update(source_exports(args.original_source, args.revised_source))
        out = Path(args.out_dir).resolve()
        inputs = {Path(p).resolve() for p in (args.run, args.judgments,
                  args.original_source, args.revised_source) if p}
        require(not inputs.intersection({(out / name).resolve() for name in payloads}),
                "Output must not overwrite input records")
        out.mkdir(parents=True, exist_ok=True)
        for name, content in payloads.items():
            (out / name).write_bytes(content)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.exit(2, f"Invalid record: {exc}\n")
    for name in payloads:
        print(out / name)


if __name__ == "__main__":
    main()
