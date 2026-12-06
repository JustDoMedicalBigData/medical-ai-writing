# 入场检验（模式 A 第 0 步）

动笔前先回答一个问题：**这批输入够不够执行撰写？** 判定必须是可复现的三态，不能靠模型当场感觉。

本文件是判定规则的唯一来源；机器判定由 `scripts/preflight.py` 执行，写作规程见 `rules/drafting.md`（证据与章节契约）。

## 一、三态与允许动作

| 判定 | exit | 含义 | 允许做什么 |
|---|---|---|---|
| `ready` | 0 | 无阻塞、无降级 | 按 `rules/drafting.md` 正常撰写 |
| `partial` | 1 | 有降级项，无阻塞项 | **只写报告列出的可写范围**；其余留 `[UNCONFIRMED]` |
| `blocked` | 2 | 有阻塞项 | **不写正文**；先补输入，最多给填写模板与缺口清单 |

`partial` 不等于"差不多能写"，`blocked` 也不等于"这个题目做不了"——它只表示**当前输入**缺少开始条件。

## 二、怎么跑

```bash
python scripts/preflight.py --brief <brief.json> --root <材料根目录> \
    [--bib <refs.bib>] [--out-dir <目录>] [--json]
```

- `--root`：证据相对路径的基准目录（默认当前目录）。
- `--bib`：给了才核验引用键（相对路径按 `--root` 解析）；不给则引用键一律标"未核验"。
- `--out-dir`：写出 `intake-report.md`（人读）与 `intake.json`（机读）。
- 退出码即判定，可直接作为流水线门禁。

`template` 指**版式骨架**（`.tex` / `.cls` / `.sty`），不是"已有稿件"：缺失只回退通用 `article`，属建议项，不阻塞。已有成稿要改，走模式 B/C。

brief 在 `draft_scaffold.py` 的字段上增加：

```json
{
  "mode": "drafting",
  "title": "…",
  "language": "en",
  "target": {"kind": "course-paper|journal", "venue": "…", "sections": ["Method", "Experiments"]},
  "analysis_unit": "patient|study|image|slice",
  "template": "path/to/layout.tex",
  "citations": ["key1"],
  "ethics": {"approval": "…", "registration": "…"},
  "sections": [{"name": "Method", "claims": [{"id": "C1", "text": "…", "evidence": "…", "strength": "descriptive"}]}]
}
```

## 三、判定规则

### 阻塞项（B）

| 码 | 条件 | 为什么阻塞 |
|---|---|---|
| `B1` | brief 不可读、非合法 JSON、顶层不是对象 | 没有可解析的输入 |
| `B2` | `mode` 缺失或不是论文撰写 | 模式未定，可能该走 B/C/D/E |
| `B3` | `title` 缺失 | 稿件无法生成 |
| `B4` | `target` 缺失或 `target.kind` 为空 | 用途未定，篇幅与主张强度无从判断 |
| `B5` | `target.sections` 缺失或为空 | 章节范围未定，等于没有交付边界 |
| `B6` | `sections` 缺失/为空/条目无 `name` | 没有可写的章节 |
| `B7` | `target.sections` 声明的章节在 brief 中不存在 | 范围承诺与材料不一致 |
| `B8` | `claim.id` 重复 | 证据表无法一一对应 |
| `B9` | claim 缺 `id` 或 `text` | 无法登记为可核对的主张 |
| `B10` | `strength` 不在 `descriptive/comparative/causal/clinical` | 动词强度无阶梯可用 |

### 降级项（D）

| 码 | 条件 | 影响 |
|---|---|---|
| `D1` | `evidence` 为 `MISSING` | 该 claim 只能写 `[UNCONFIRMED]` |
| `D2` | `evidence` 是路径但文件不存在 | 按缺证据处理；路径必须能指到真实文件 |
| `D3` | 章节没有 claim | 只能写占位，不写实质内容 |
| `D4` | `citations` 中的键不在 `.bib` | 该引用不可用，删掉或补文献 |

### 建议项（A）

`A1` 未声明语言（默认英文）、`A2` 模板不存在（回退 article）、`A3` 未声明分析单位、`A4` 未提供 `.bib`（引用不可核验）、`A5` 结论/讨论 claim 使用 `clinically`/`generalizable`/`state-of-the-art` 等措辞但 strength 不是 `clinical`（降级措辞或补临床证据）、`A6` 未提供伦理批号/注册号（禁止写具体编号）、`A7` 期刊稿未给 venue（按通用规范）、`A8` 证据是内联描述（表号/图号/粘贴内容，无法机器核验）、`A9` 刻画/比较类表述（`combine`/`propose`/`outperform`/`in contrast to` 等，英文词表）的证据仅指向 `.bib`——键级依据不足以支撑此类表述，应补原文（PDF/笔记）或降为弱描述；证据指向 `.pdf`/`.md` 等内容载体时不触发。

建议项**不改变判定**，但必须写进 summary 的未核实项，不能当作已完成。

### 章节可写状态

| 状态 | 含义 |
|---|---|
| `writable` | 全部 claim 有可用证据 |
| `partial` | 部分 claim 有证据，其余留 `[UNCONFIRMED]` |
| `unconfirmed` | 只有 `[UNCONFIRMED]` 框架 |
| `placeholder` | 没有 claim，仅占位 |

## 四、机器判到哪，人判到哪

| 机器判 | 人/评审层判 |
|---|---|
| 字段在不在、枚举对不对、id 重不重 | 材料是否真实、是否支持该主张 |
| 证据路径是否存在 | 路径里的数字是否就是正文要用的数字 |
| `.bib` 键是否存在；刻画措辞是否仅有键级依据（A9） | 该文献是否真的支持这一句、刻画是否与原文一致 |
| 章节范围与 brief 是否一致 | 这个范围能否兑现贡献列表 |
| strength 是否越级（结论节无 clinical） | 动词是否整体过强 |

机器通过 ≠ 可以投稿；它只表示"输入没缺到写不了"。

## 五、记录与交付

- `intake.json` / `intake-report.md` 是本次入场结论，随稿交付；`run.json` 写 `intake` 字段（见 `references/records-and-evaluation.md`）。
- 聊天 summary 必须报：判定、阻塞项数、降级项数、建议项数、可写范围、未写范围。
- `blocked` 时 summary 写明"未写正文"及缺失项，不生成虚构稿件。
- 同一输入重跑必须得到同一判定；判定变化要说明是输入变了还是规则变了。

## 六、三条禁止

1. **不把建议项升级成阻塞**：缺模板、缺 `.bib`、缺分析单位，都不该拦住写方法与框架。
2. **不要求材料齐全才动笔**：`partial` 就是为"先写能写的"设计的；无法写的用 `[UNCONFIRMED]` 显式留下。
3. **不把 `partial` 报成 `ready`**：判定与可写范围必须一致，否则等于把缺口藏起来。
