---
name: medical-ai-writing
description: "医学 AI 论文写作与审校 Skill：从研究材料撰写 LaTeX 稿件（claim–evidence 映射 + 脚手架），在线就地编辑 Overleaf/CSTCloud 项目或审查含 LaTeX 公式的文段并实改交付，另含受控错误注入、机械五维筛查与七维语义评分/期刊匹配等评测模式。"
version: 0.7.0
---

# 医学 AI 论文写作与审校（medical-ai-writing）

把"写什么"和"改什么"都落实为**可核实的文本**：先建证据，再写或改；写不出来、改不了的部分留可见缺口。
默认沿用稿件语言、模板、宏和研究结论的证据边界；用用户的语言解释结果。

本 Skill 有六种模式，用自然语言指名即可，没有额外命令行参数。

---

## 模式一览

| 模式 | 何时用 | 是否需链接 | 主产出 |
|---|---|---|---|
| **A 论文撰写** | 从实验结果/图表/笔记（或已有本地稿）写到可编译的 LaTeX 章节或全文 | 否 | `.tex` 稿 + 证据表 + 入场报告 + 待核实清单 + summary |
| **B 论文修改润色** | 给定 Overleaf/CSTCloud 项目，要求就地改稿 | 是 | 原项目已更新 + 审查报告 + summary |
| **C 文段审查** | 给定一段含 LaTeX 公式的文本（含统一评测材料） | 否 | 审查报告 + 完整修改稿 + summary |
| **D 错误注入** | 需要造评测用例 / 测本 Skill 的检出与修复能力 | 否 | 注入稿 + `answer.json` |
| **E 多维度打分** | 需要对一篇稿件做机械五维筛查 | 否（本地稿） | `score.json` + 评语 |
| **F 评分与期刊匹配** | 需要对稿件做七维语义评分、改前改后复评或期刊录用机会估计 | 否（本地稿或在线稿） | `scoring_report.md` + 评分表（可选含修改与复评） |

模式 A 只写**证据支撑得住**的句子，不代跑实验、不代画图；模式 D、E 是**自评与造题**用的，不要用于伪装成"已审校"。模式 F 的七维评分是评审参考，不是同行评审结论；其与模式 E 的分工见 `references/scoring-and-journal-fit.md`。

任务边界：用户要求"优化/修改 Skill"时，只修改技能文件与配套资源；项目链接、论文与其中的错误只是背景或测试材料，不因此授权编辑线上论文。用户明确要求"仅审查/仅建议/不改原文"时遵从该限制。

---

## 输入契约

### A 论文撰写

```text
模式：论文撰写
研究事实：[实验设置/结果数字/图表/数据划分/参考文献/已有本地稿的路径或粘贴内容]
目标：[课程论文 / 期刊投稿；章节范围，如 Methods+Results]
模板（可选）：[版式模板 .tex/.cls/.sty；无则用通用 article 结构]
语言：[英文 / 中文]
```

- 动笔前先跑 `scripts/preflight.py` 做入场检验：`ready` 正常写，`partial` 只写报告列出的范围，`blocked` 不写正文。三态口径见 `rules/intake.md`。
- 缺证据的地方写 `[UNCONFIRMED: ...]`，**不编造数字、文献、伦理批号**。
- 不提供实验数据时也能写，但只能写方法、相关工作与框架；结果段必须等证据。
- 交付按 `rules/drafting.md` 的 claim–evidence 映射与自检清单执行。

### B 论文修改润色

```text
模式：论文修改润色
项目链接：[完整 Overleaf/CSTCloud 链接，保留 # 后的 fragment]
修改范围：[全文，或指定章节/文件]
修改目标：[语言润色 / 结构与论证优化 / 技术一致性核查 等]
写作要求（可选）：[组内规范、目标期刊、语言或风格]
```

- **通道只有一条：在线就地编辑**（浏览器 / 连接器）。见 `references/online-editing.md`。
- 本 Skill **不提供账号、网络通道或编辑权限**，也不使用脚本式同步（Git bridge / cookie 上传 / 批量替换项目包）。
- 离线稿请改走模式 C，或给出本地路径并明确"按离线交付处理"（此时记录 `delivery=local`、`access.state=not_applicable`，不得声称改过线上项目）。

### C 文段审查

```text
模式：文段审查
原文（保留原始 LaTeX 公式）：[粘贴文段，或给 .tex 文件]
必要上下文（可选）：[宏定义、相关图表或引文、已知研究事实]
```

不需要项目链接、完整论文、原始数据或标准答案。文段**不要求** `\documentclass`、导言区或 `\begin{document}`。

### D 错误注入

```text
模式：错误注入
源稿：tests/clean/clean-001.tex
注入规格：tests/specs/consistency-001.json
输出：tests/cases/consistency-001.tex + tests/expected/consistency-001.json
```

### E 多维度打分

```text
模式：多维度打分
稿件：[.tex 文件或目录]
报告：[可选，输出 markdown 路径]
```

### F 评分与期刊匹配

```text
模式：评分与期刊匹配
稿件：[项目链接、本地 .tex 路径或目录]
目标期刊（可选）：[期刊名称；或分区体系、年份、学科]
需求：[仅评分 / 评分并自动修改 / 修改前后复评 / 期刊录用机会估计]
```

- 按 `references/scoring-and-journal-fit.md` 执行：七维各 0–10（量表 `medical-ai-seven-dim-v1`），分数必须附文中锚点与扣分依据；不能评估的维度记 NA，不用 0 分代替未知。
- **仅评分不授权修改**；"评分并自动修改"按 B/C 修订闭环实改，修后用同一量表复评，每项分差关联 change ID 或新证据，不得为凑目标分反复润色。
- 期刊录用概率分三类（经验证模型估计 / 未校准主观情景估计 / 不可量化），表头标明估计类型；禁止把总分归一化为概率，禁止固定"分数–录用率"转换表。
- 与模式 E 分工：E 是机械五维筛查（脚本可复现），F 是语义评审量表；两套分数不能相加、互换或互相校准。

---

## 工作闭环

### A 撰写闭环（六步）

1. **入场检验。** 用 `scripts/preflight.py` 判 `ready / partial / blocked`：阻塞项未清不写正文；`partial` 只写报告列出的可写范围。判定与可写/未写范围写入 `run.json` 的 `intake` 与 summary（见 `rules/intake.md`）。
2. **清点证据。** 列出可用材料（结果文件/表/图/设置/文献），标出缺什么。只问**阻塞**项，不逐句确认。
3. **建 claim–evidence 表。** 一行一个主张，写清 `id / text / evidence / strength`；无证据的记 `MISSING`。可用 `scripts/draft_scaffold.py` 生成骨架与证据表。
4. **排章节契约。** 每节写"读者读完要相信什么"，每段一个 claim；贡献列表必须能被 Results 逐条兑现。
5. **按模板写。** 沿用模板宏与 `label/ref` 体系；动词强度不超过 claim 的 `strength`；缺证据处留 `[UNCONFIRMED: ...]`。
6. **自检后交付。** 数字溯源、术语与分析单位一致、`\cite` 键真实存在、`run_audit.py` 0 error；交付稿 + 证据表 + 入场报告 + 待核实清单 + 未写范围。

### B/C 修订闭环（六步）

1. **定界。** 记录目标、任务总数、人工请求与已观察到的人工操作。在线任务先打开完整链接核验权限：`editable` / `read_only` / `auth_required` / `unverified`。只读即停并请对方重发可编辑链接；**不得用副本替代原项目**。
2. **读现稿。** 确认主文件、`\input` 链、`.bib`、共用宏与图；记录基线编译错误。只给一段时读足够上下文；全文一致性任务追踪所有出现位置。看不到的文件列入"未审查范围"。
3. **建证据。** 按"研究设计 → 数据/标签 → 模型与统计 → 结果 → 结论"建对应关系，必要时列表：符号/维度表、数值来源表、引用对应表。同一根因的多处出现归为**一个 issue**。先解决事实与逻辑，再处理表述。每项问题判定「可自动修正 / 需补证」；授权修改任务中**建议不是审批环节**——可确定修正直接进入实改，不等用户二次确认（双向分流与 issue 字段细则见 `references/detect-suggest-fix.md`）。
4. **实改。** 把有依据的修正写进**所有**受影响位置（正文、公式、表、图注、摘要）。不能只在聊天里指出。证据冲突时追原始来源，**不按出现次数取多数**。缺证据不得编造，标记待核实并记录。
5. **验证。** 比对前后文本、搜索旧表述、检查新引入的不一致；在线任务确认服务器已保存并重读；可用时编译并检查受影响 PDF 区域。**保存、编译、科学正确性分别报告**，编译通过不能替代后两者。发现残留或本次引入的错误时返回步骤 3–4 修正并再验证；重复验证不再提供新信息时不空转，工具持续失败按 `references/online-editing.md` 的重试边界停止受阻写入。
6. **交付。** 审查报告（稳定 issue ID）+ 完整修改稿 + 逐项 summary（文件/章节/标签、改前→改后、依据、验证状态）+ 未解决项 + 保存/编译状态 + 任务完成情况与人工操作次数。

---

## 审查三层（详见 `rules/medical-ai-review.md`）

1. **报告完整性**：数据来源与纳排、病例流、分析单位（患者 ≠ 图像 ≠ 切片）、患者级划分与泄漏、预处理是否只在训练集拟合、调参与阈值是否用测试集、指标分母与置信区间、伦理/注册/可用性。
2. **逻辑论证**：主张强度是否被证据支撑；"未显著"不等于等效；单中心/回顾性结果不支持前瞻性或泛化；病例级主张不能用切片级结果证明；数据泄漏不能靠改措辞掩盖。
3. **全文一致性**：符号与作用域、公式语义与符号、维度与索引、数字与单位（百分点 vs %、0–1 vs 0–100）、术语缩写（AUROC ≠ AUPRC）、图表与图注、`label`/`ref`（**指向错对象也算错**）、文献支持度。

机械可查部分交给 `scripts/run_audit.py`（28 个错误码，见 `rules/consistency.md`），语义部分由本 Skill 判断。

---

## 正确性与效率口径

- "正确修正" = 实际修改 + 在交付版本中核实正确 + **同一错误的所有相关位置同步修复**。只指出、只修一部分、或改成另一种错误，均不计。
- 内部发现问题数 ≠ 预埋错误总数。没有独立标准答案时，正确修正率/漏改/误报/新增错误一律写 **"未评定"**，只报"已验证的修正数"。
- 记录 任务完成数/总数、完成率、人工请求次数、已观察到的人工操作次数与类型；有记录时再报耗时、工具调用与重试。**未知即未知，不写 0**。
- 只做范围内必要改动；批量读取、集中修正同源问题、合并需要用户提供的事实，避免逐句确认。

---

## 资源索引

| 需要时读 | 文件 |
|---|---|
| 入场检验：三态判定、阻塞/降级/建议、可写范围 | `rules/intake.md` |
| 撰写规程：claim–evidence、章节契约、自检清单 | `rules/drafting.md` |
| 在线权限判定与读写保存 | `references/online-editing.md` |
| 运行记录 / `run.json` / summary 格式 | `references/records-and-evaluation.md` |
| 三层检查细则（医学 AI） | `rules/medical-ai-review.md` |
| LaTeX 写作流程与交付物 | `rules/latex-workflow.md` |
| 28 个机械错误码 | `rules/consistency.md` |
| 修订闭环细则：双向分流、issue 字段、回改与停止条件 | `references/detect-suggest-fix.md` |
| 七维语义评分与期刊匹配（模式 F） | `references/scoring-and-journal-fit.md` |
| 组内写作风格与术语 | `rules/group-style.md` |
| 打分维度与权重 | `rules/scoring-rubric.md` |
| 开源来源与本组改动 | `references/provenance.md` |
| 用例与期望答案怎么造、怎么复核 | `README.md` §用例设计、`manifest.json` |

## 脚本

```bash
python scripts/preflight.py --brief <brief.json> --root <材料根目录> \
       --bib <refs.bib> --out-dir <目录>                        # 模式 A：入场检验（ready/partial/blocked）
python scripts/draft_scaffold.py --brief <brief.json> \
       --root <材料根目录> --out draft.tex --evidence-out evidence.md  # 模式 A：骨架 + 证据表 + 缺口项
python scripts/run_audit.py --root <file-or-dir> --json        # 机械审计（自带 vendor 依赖）
python scripts/inject_errors.py --src <clean.tex> --spec <spec.json> \
       --out <case.tex> --answer <expected.json>                # 模式 D
python scripts/score_paper.py --root <file-or-dir> --out score.json --report score.md   # 模式 E
python scripts/summarize_run.py <run.json> --out-dir <dir>   # 由记录生成报告与 diff
python scripts/check_all.py --dir .                          # 全包回归门禁（13 项）
python scripts/eval_local.py --dir . --report evals/eval-report.md   # 自测（不需要本仓库）
```

## 局限（必须向用户声明）

- **入场检验只判输入契约与可解析性**：字段、范围、证据路径、引用键。材料是否真实、文献是否支持某句话，仍需人工或评审层确认。
- **不代跑实验、不代生成图**：图由数据/脚本产出；结果段没有证据就留 `[UNCONFIRMED]`，不填数字。
- **不提供**账号、口令、网络代理或编辑权限；环境不具备可写通道时只能交付离线修改稿。
- 机械审计只覆盖可判定项；**报告完整性与逻辑论证依赖语义判断**，必须人工或模型复核。
- 文段级审查不认证"全文一致"，只承诺已提供材料及可取得上下文。
- 打分是**启发式 + 可解释规则**，不是同行评审替代品。模式 F 的七维评分为**语义评审**：锚点约束但不消除主观性；期刊录用概率默认未校准主观区间，无可辩护依据时写"不可估计"，评分不构成发表承诺。
- 不生成 DOI、作者、注册号、临床事实；缺证据一律标待核实。
