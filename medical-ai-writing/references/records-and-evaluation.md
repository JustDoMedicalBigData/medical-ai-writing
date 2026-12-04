# 记录、评价与 summary

## 每次交付的聊天 summary

使用用户语言，简明总述后列出全部实际修改。每条包含：变更编号、所有文件/章节/标签、必要的改前→改后片段、原因、保存及验证状态。相同根本问题可合并一条，但列全出现位置；纯润色也必须列出，可按同段同类合并。不能只说“优化了表达/修复了若干问题”。大量修改时按文件分组，附件可含更长 diff，聊天仍覆盖每项逻辑改动。

审校任务同时交付可独立核对的审查报告及完整修改稿；本组模板适配、含 LaTeX 公式文段和交付细则见 [LaTeX 写作流程与评测交付](../rules/latex-workflow.md)。问题 ID、变更 ID 与修后位置保持对应；summary 不能代替完整修改稿。

最后说明：

- 在线/离线交付，当前权限证据，保存与重读结果，编译结果及受影响 PDF 检查；实际审查范围和未检查范围。
- 未解决/部分修正/疑似问题及原因；缺实验、缺原始数值、图内数字无法修改等不能计入已完整修正。
- 任务完成数/总数及完成率（部分完成不计已完成）；人工请求次数、实际观察到的人工操作数与类型。耗时与工具调用次数只报已记录值。未知写“未记录”，不要写 0。
- 有独立完整标准答案才给出可修正错误总数、正确修正数、正确修正率、漏改、误报及新增错误。日常编辑没有标准答案，明确“预埋错误指标未评定”，可另报按本次证据确认的完整修正数。

未发生修改也须说明访问结果和阻塞原因，不生成虚构的修改清单。

## 撰写任务的入场记录（intake）

模式 A 动笔前先用 `scripts/preflight.py` 得出三态判定（`rules/intake.md`），把结论写进 `run.json` 的 `intake`，并随稿交付 `intake-report.md` 与 `intake.json`：

```json
"intake": {
  "verdict": "partial",
  "exit_code": 1,
  "source": "scripts/preflight.py",
  "report": "intake-report.md",
  "counts": {"blocking": 0, "degraded": 2, "advisory": 3},
  "degraded": ["D1:C2", "D2:experiments/results/metrics.csv"],
  "advisory": ["A3", "A4", "A6"],
  "writable": ["Method", "Experiments"],
  "skipped": ["Results（无 metrics.csv）"]
}
```

字段约定：

- `verdict` 只能是 `ready/partial/blocked`，必须来自 `preflight.py`。规则不适用而人工判定时，`source` 写 `manual` 并加 `reason` 说明依据。
- `degraded`/`advisory` 用稳定码（`rules/intake.md`）；指向具体 claim 或路径时写 `D1:C2`、`D2:<path>`；`counts` 记三项条数，须与 `intake.json` 一致。
- `blocked` 时 `writable` 为空且不产正文；summary 写"未写正文"及缺失项。
- `skipped` 逐条写未写章节与原因，不能用"略"代替。
- 同一输入两次判定必须一致；发生变化要写明是输入变了还是规则变了，不得静默改判。
- 聊天 summary 报判定、阻塞/降级/建议项数、可写范围、未写范围；机器判定不等于材料真实或文献支持。

## 轻量记录与机器格式

常规短任务可在工作笔记维护同等信息，无需强制创建文件。需要重复统计、完整导出或基准测试时，创建 `run.json`；记录留在本次工作目录，不写入论文正文或 Skill 包。不得存访问令牌、账号凭证或无关患者信息。每次调用独立记录，从当前版本出发。

以下为脚本接受的最小完整示例，片段仅说明字段；不是医学审校测试题或预埋错误答案。布尔值表示操作者所记录的验证，脚本不证明科学正确性。

```json
{
  "schema_version": 1,
  "run_id": "run-001",
  "delivery": "online",
  "access": {"state": "editable", "evidence": "当前会话编辑模式，源码控件可用"},
  "scope": {"reviewed": ["main.tex"], "not_reviewed": ["未提供的补充材料"]},
  "tasks": [
    {"id": "T1", "description": "修改目标段落并在线验证", "status": "completed", "evidence": "重新打开 main.tex 读到修改"}
  ],
  "human_requests": 0,
  "human_actions": [],
  "tool_calls": null,
  "elapsed_seconds": null,
  "changes": [
    {"id": "C1", "reason": "依据现有方法定义统一术语", "verification": "重读并检索全部相关出现位置", "locations": [
      {"file": "main.tex", "anchor": "Methods，目标句", "before": "改前片段", "after": "改后片段", "saved": true, "verified": true}
    ]}
  ],
  "issues": [
    {"id": "I1", "category": "terminology", "status": "corrected", "reason": "同一术语的全部相关位置已核实", "change_ids": ["C1"]}
  ],
  "validation": {"save": "verified", "compile": "unavailable", "notes": ["当前工具不能编译"]}
}
```

字段约定：

- `delivery` 为 `online` 或 `local`；离线任务 `access.state` 可用 `not_applicable`。其他访问状态见在线参考。
- `scope.reviewed`、`scope.not_reviewed` 是字符串数组，注明实际边界。`tasks` 在开始时按用户可验证的目标设定，避免为提高完成率拆分小任务；`status` 是 `completed/partial/blocked`，完成须有证据。
- `human_requests`：需要用户介入的请求/轮次数，常规进度消息不计。`human_actions`：已观察到的真实人工操作数组，每次操作一项 `{ "kind": "login", "description": "完成一次站点登录" }`；同一个动作不按点击数拆分。类型可为 login、replace_link、supply_fact、resolve_conflict、manual_edit 等。不能观测时整个字段为 `null`；发出请求但用户尚未操作不算一次已操作。
- `tool_calls`、`elapsed_seconds`：非负数或 `null`；工具调用数是整数，起止边界需在 notes 中说明。耗时含等待，不擅自推断人工操作；有额外活动耗时可另记但不可混淆。
- `changes` 包括实质、润色和 LaTeX 修改。每个 `locations` 项是一处实际文本变化；同一段合并前后片段可减少重复，不能漏项。`saved` 表示已持久化到交付位置，`verified` 表示已重读核对；在线任务本地文件的保存不满足 online saved。
- `issues` 按根本错误去重；`category` 自由描述；`status` 为 `corrected/partial/unresolved/suspected`，`change_ids` 引用实际变更。`corrected` 只能在全部相关位置已同步且变更已保存、重读时使用，科学依据须写在 reason 中。纯润色可以有 change 而无 issue。
- 新建记录的 `issues` 还应包含 `locations` 字符串数组，列出全部文件/段落/公式锚点，尤其是没有实际变更的未解决问题。`reason` 写明判断依据、尚缺的事实及所需处理；改前/改后片段通过 `change_ids` 对应。脚本兼容旧记录未提供 `locations` 的情况。
- `validation.save`：`verified/partial/failed/not_attempted`；`compile`：`passed/failed/not_run/unavailable`；`notes` 为字符串数组，可写重试、已有错误、未完成 PDF 检查和阻塞原因。保存和编译结论相互独立。

执行（路径替换为当前 Skill 和运行记录的绝对路径）：

```text
python <skill-dir>/scripts/summarize_run.py <run-dir>/run.json --out-dir <run-dir>/report
```

输出 `metrics.json`、`summary.md` 和 `review_report.md`；报告按问题 ID 对应全部实际修改和未解决状态，内容来自记录。对含公式的单文段需要文件交付时，可额外提供原稿和已经完成的修改稿：

```text
python <skill-dir>/scripts/summarize_run.py <run-dir>/run.json --out-dir <run-dir>/report --original-source <run-dir>/input.tex --revised-source <run-dir>/edited.tex
```

两个源码参数须成对使用，输入为 UTF-8 源码。额外输出保留源文件字节的 `original.tex`、`revised.tex` 及便于阅读的 `changes.diff`，不添加文档包装、不改变反斜杠或宏；diff 按文本行比较，原始换行字节保留在两份 `.tex` 中。多文件稿件由编辑代理按原结构导出，不将单文段参数用于拼接全文。脚本非联网，不修改输入稿件，不自动重写公式或判断科学正确性；代理须核对记录中的修正与实际交付源码相符。最终仍需把完整 summary 放入聊天，必要时补足记录未表达的科学判断和范围。

## 留出测试与独立评分

开发材料与未来测试材料隔离。开发可以用独立合成材料验证流程和统计，不能要求提前取得用户留出测试题、把其答案写入 Skill、根据隐藏题材进行特化。

统一材料的副本、模型及版本、推理配置、Skill 快照/hash、工具权限、网络/登录状态、编辑模式、编译环境、时间/调用预算、人工协助规则。比较条件从同一基线开始；保存起始与最终稿件、逐处 diff、日志和人工操作记录。在线可编辑、只读、需登录、不可达分开记，端到端任务失败不能因离线修好了而算成功。

写作/修改代理先冻结交付稿，再由独立评价者依据预先定义的根本错误清单评分。评价者可读修前/修后稿和原始证据，编辑代理不可提前读标准答案。相同错误涉及多处只计一次，全部相关位置修对才算正确。可修正性按测试提供的证据与授权预先定义；不能因代理没找到依据或修改失败事后缩小分母。并行记录所有预埋错误数和不可修正项，避免混淆。

独立 `judgments.json` 格式：

```json
{
  "schema_version": 1,
  "error_set_complete": true,
  "errors": [
    {"id": "E1", "fixable": true, "outcome": "correct", "all_occurrences_fixed": true,
     "change_ids": ["C1"], "evidence": "评价者根据标准答案和最终稿逐处确认"}
  ],
  "false_positives": [],
  "introduced_errors": []
}
```

`errors` 是完整独立清单，不是代理发现列表；ID 每个根本问题一个。`outcome` 为 `correct/missed/partial/incorrect/flagged_only`；`correct` 必须有对应实际变更、全部位置已修复证据。`false_positives` 和 `introduced_errors` 每项为 `{ "id": "唯一根本问题ID", "evidence": "位置及判定依据" }`；不按提及次数累加，误报与引入错误可同时发生，二者不是互斥分母。

评分阶段额外传入 `--judgments <run-dir>/judgments.json`。仅当 `error_set_complete=true` 才接受完整评分。脚本拒绝重复 ID、指向不存在变更、仅指出却标正确、未保存/未重读却计正确等记录错误；科学判断仍依赖独立评价者。

- 可修正错误总数 `N`：`fixable=true` 的唯一根本错误数。
- 正确修正数 `C`：其中 outcome=correct、全部位置修对且已交付的数。
- 正确修正率：`C/N`；`N=0` 记未定义。
- 漏改/未正确修正：`N-C`，其中分别列出 missed、partial、incorrect、flagged_only，避免把改错算正确。可同时报告狭义完全漏改 missed。
- 误报、新增错误分别按独立列表去重计数；正确内容被无依据改错应留下位置和证据。
- 任务完成率：completed/总任务；任务数为零时未定义。人工操作数直接来自观察记录，与正确率分开报告。

没有独立 judgments 时四类错误评价指标为 `null`，聊天写未评定；脚本不会把 `issues` 自报修正数冒充外部正确修正率。
