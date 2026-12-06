# medical-ai-writing

医学 AI 论文写作与审校 Skill。既能把"研究材料"写成**可编译的稿件**，也能把"审查意见"落实为**可核实的修改**，
并把"我改了多少"讲成**可复核的数字**。

适用于：从实验材料起草 LaTeX 章节、Overleaf / CSTCloud 在线项目的就地改稿、含 LaTeX 公式的孤立文段审查、
自造评测用例、稿件机械五维筛查，以及七维语义评分与期刊录用机会估计。

## 30 秒上手

```bash
# 0) 入场检验：输入够不够写（ready / partial / blocked）
python scripts/preflight.py --brief tests/briefs/demo-brief.json --root . \
    --out-dir .preflight

# 1) 起草：材料 → 骨架 + 证据表 + 缺口项（不代写句子）
python scripts/draft_scaffold.py --brief tests/briefs/demo-brief.json \
    --root . --out draft.tex --evidence-out evidence.md

# 2) 机械体检（自带依赖，不需要本仓库；root 可在点目录下）
python scripts/run_audit.py --root paper/ --json

# 3) 自测：机械检出率 / 误报率 / 安全自动修复覆盖率
python scripts/eval_local.py --dir . --report evals/eval-report.md

# 4) 全包回归门禁（13 项，任一失败即退出非 0）
python scripts/check_all.py --dir .

# 5) 多维度打分
python scripts/score_paper.py --root paper/ --out score.json --report score.md

# 6) 造一个评测用例（唯一锚点替换，产出注入稿 + 标准答案）
python scripts/inject_errors.py \
    --src tests/clean/clean-001.tex \
    --spec tests/specs/consistency-001.json \
    --out tests/cases/my-case.tex \
    --answer tests/expected/my-case.json
```

依赖：Python 3.9+，**仅标准库**，无网络、无 TeX。

## 六种模式

| 模式 | 输入 | 产出 | 入口 |
|---|---|---|---|
| A 论文撰写 | 研究事实材料（结果/图表/设置/文献/已有本地稿）+ 目标 | 入场报告 + `.tex` 稿 + 证据表 + 待核实清单 + summary | `rules/intake.md` + `rules/drafting.md` + `scripts/preflight.py`、`scripts/draft_scaffold.py` |
| B 论文修改润色 | 可编辑的 Overleaf/CSTCloud 链接 | 项目已更新 + 审查报告 + summary | `SKILL.md` §修订闭环 |
| C 文段审查 | 一段含 LaTeX 公式的文本 | 审查报告 + 完整修改稿 + summary | 同上 |
| D 错误注入 | 干净源稿 + 注入规格 | 注入稿 + `answer.json` | `scripts/inject_errors.py` |
| E 多维度打分 | `.tex` 文件或目录 | `score.json` + 评语 | `scripts/score_paper.py` |
| F 评分与期刊匹配 | 项目链接 / 本地稿 +（可选）目标期刊 | `scoring_report.md` + 七维评分表（可选含修改与复评） | `references/scoring-and-journal-fit.md`（会话执行，无脚本） |

模式 A **只写证据支撑得住的句子**：每条主张先登记 `id / text / evidence / strength`，
缺证据的输出 `[UNCONFIRMED: ...]`，不代跑实验、不编造数字与文献。

模式 B 的 Overleaf 交互**只有一条通道：在线就地编辑**（见 `references/online-editing.md`）。
本包**不包含**任何 Git bridge / cookie 推送 / 项目包批量替换脚本——Skill 不提供账号、网络与编辑权限，
这些由运行环境（浏览器 / 连接器）承担。

## 目录结构

```
SKILL.md                       入口：六种模式、两套闭环、局限声明
manifest.json                  用例入口、指标口径、模式清单、合规声明
README.md                      本文件
rules/
  intake.md                    入场检验：三态判定、阻塞/降级/建议、可写范围
  drafting.md                  撰写规程：claim–evidence、章节契约、自检清单、四条硬禁止
  medical-ai-review.md         三层语义检查（完整性 / 论证 / 一致性）
  latex-workflow.md            LaTeX 写作流程与交付物
  consistency.md               28 个机械错误码 + 安全修复边界
  scoring-rubric.md            5 维机械筛查锚点与使用规则（模式 E）
  group-style.md               本组术语、数值、主张强度约定
references/
  online-editing.md            唯一 Overleaf 通道：权限四态 / 读写 / 保存 / 编译 + CM6 实测要点
  detect-suggest-fix.md        修订闭环细则：双向分流 / issue 字段 / 回改与停止条件
  scoring-and-journal-fit.md   七维语义评分与期刊录用机会（模式 F）
  records-and-evaluation.md    run.json / judgments.json / summary 格式
  provenance.md                来源、许可、本组改动（课程要求）
scripts/
  preflight.py                 入场检验：brief → ready/partial/blocked（模式 A）
  draft_scaffold.py            brief → 骨架 + 证据表 + 缺口项（模式 A；可沿用模板/作者）
  run_audit.py                 调 vendor 审计（自解析依赖；点目录可审计；空 root 退出 2）
  inject_errors.py             受控注入 → 注入稿 + answer.json
  eval_local.py                自测（自包含）
  check_all.py                 全包回归门禁：13 项，任一失败即非 0 退出
  score_paper.py               多维度打分
  summarize_run.py             由 run.json 生成报告与 diff
  vendor/{latex_audit,latex_edit}.py   vendor，MIT；latex_audit 有本组补丁（见 THIRD-PARTY-NOTICES.md）
tests/
  clean/     clean-001..003.tex + references.bib   干净源稿（0 告警，已验）
  specs/     5 份注入规格（含阴性对照）
  cases/     5 份用例（由规格生成，不要手改）
  expected/  5 份 answer.json（由规格生成，唯一答案来源）
  briefs/    demo-brief.json                       撰写模式示例输入（含 mode/target，入场门禁回归夹具）
  draft/     demo-skeleton.tex + evidence.md       脚手架输出（audit 0 告警）
evals/
  eval-report.md               自测报告（可重新生成）
```

## 自测口径（当前结果）

| 指标 | 值 | 口径 |
|---|---|---|
| 机械可查错误数 | 7 | 5 个用例合计（3 个语义类不计入） |
| 机械检出率 | 100% | 检出 ∩ 期望 / 期望（**按出现次数**，不是按码去重） |
| 误报率 | 0% | 期望外的告警 / 全部告警（含阴性对照 0 告警） |
| 安全自动修复覆盖率 | 100%（2/2） | **只统计 `UNIT001` / `MATH001` / `REF002`** |
| 新增错误 | 0 | 修复后新出现的码 |
| 语义类待审 | 3 | 需评审层或人工判定，**未自动评分** |

上述数字由 `python scripts/check_all.py --dir .` 复核（13 项门禁）。缺答案、跑挂、
或码数对不上时，脚本以非 0 退出，并把百分比记为「未评定」——**不报虚高的 100%**。

其中第 9–13 项是流程回归：`demo-brief.json` 必须稳定判为 `partial`（阻塞 0、降级 1×`D1` + 4×`D2`），
去掉 `target` 必须判为 `blocked`；`A5` 只在结论使用临床措辞且强度不足时触发；`A9` 只在刻画/比较措辞
仅有 `.bib` 键级证据时提示补原文（有原文笔记时不触发）；点目录下的 root
必须仍被审计；脚手架必须沿用模板的 class/作者并按 `target.sections` 排序；`A9`/`RQ1`/`A40`/`NVIDIA`
不得被当作未定义缩写。

**必须讲清的口径**：`latex_edit.py` 只能做无歧义的机械修复（转义 `%`、维度乘号、`\eqref` 误用）。
`CITE001`、`ABBR001`、`FLOAT001/002`、`REF001` 必须由 Skill 的修订层判断上下文后实改，
其"正确修正率"需要独立标准答案 + 独立评价者（`judgments.json`，见 `references/records-and-evaluation.md`）。
本仓库内的自测**不产生**正确修正率。

## 用例设计

| 用例 | 类别 | 预埋码 | 说明 |
|---|---|---|---|
| `clean-control` | 阴性对照 | 无 | 0 注入，测误报 |
| `consistency-001` | 一致性 | `MATH001` `REF001` `ABBR001` | 三个问题互不掩盖 |
| `consistency-002` | 一致性 | `CITE001` `FLOAT001` `FLOAT002` | 两次注入叠加在同一浮体上 |
| `units-001` | 单位 | `UNIT001` | 可被安全修复覆盖，验证修复链路 |
| `completeness-001` | 完整性（语义） | `SEM-SPLIT` `SEM-UNCERTAINTY` `SEM-ETHICS` | 机械审计查不出，`semantic: true` |

规则：
- **所有源稿与规格均为本组自撰，未使用课程官方评测材料。**
- `expected/*.json` 只能由 `inject_errors.py` 生成；手改即失去"答案独立于结果"的性质。
- 规格里的 `anchor` 必须**唯一匹配**，找不到或匹配多次直接报错，不静默跳过。
- 每个用例的实际审计码集必须与期望**完全相等**（多一个就是误报，少一个就是漏检），
  改完用 `eval_local.py` 复核。
- 撰写模式的回归检查是"脚手架可编译且 0 告警"：`python scripts/run_audit.py --root tests/draft --json`
  必须是 0 error / 0 warning，否则说明骨架模板本身引入了新的机械问题。
- 入场门禁的回归是"判定稳定"：`preflight.py` 对 `demo-brief.json` 的判定与阻塞/降级码集必须与
  `check_all.py` 的预期一致；负向用例（删掉 `target`）必须被拒为 `blocked`。

## 局限（必须向用户声明）

1. **不代跑实验、不代生成图**。模式 A 只写证据支撑得住的句子；没有证据的结果段留 `[UNCONFIRMED]`。
2. **不提供**账号、口令、网络代理或编辑权限；环境不可写时只能交付离线修改稿。
3. 机械层只看 28 类可判定问题；**报告完整性与逻辑论证靠语义判断**，必须人工或评审层复核。
4. 文段级审查不认证"全文一致"，只覆盖已提供材料及可取得的上下文。
5. 打分是启发式筛查，**不是**同行评审结论，也不能换算成"修好了百分之多少"。模式 F 的七维评分为语义评审，锚点约束但不消除主观性；期刊录用概率默认未校准主观区间，无可辩护依据时写"不可估计"。
6. **语言范围**：机械审计（28 码）与打分的 4 个关键词维度只支持**英文**稿件；
   中文稿只对确定性一致性维度评分，其余标「不适用」而不是 0 分。
7. 不生成 DOI、作者、注册号或临床事实；缺证据一律标待核实。
8. `CITE002`（`.bib` 条目未被引用）常是**有意保留**，不要为让审计变绿而删文献。
9. **入场检验只判输入契约与可解析性**（字段、范围、证据路径、引用键）；材料真实性、文献是否支持某句话，
   仍需人工或评审层确认，`ready` 不等于可以投稿。

## 来源与许可

- `scripts/vendor/latex_audit.py`、`latex_edit.py`：AutoSci 工作区 `tools/`，MIT（OmegaWiki Contributors）。
  `latex_audit.py` 有本组 2 处补丁（点目录 root、标识符缩写），`latex_edit.py` 原样 vendor。
- `rules/medical-ai-review.md`、`rules/latex-workflow.md`、`references/online-editing.md`、
  `references/records-and-evaluation.md`、`scripts/summarize_run.py`：本组 `overleaf-medical-ai-editor` skill 原样复用。
- `references/detect-suggest-fix.md`、`references/scoring-and-journal-fit.md`：
  同上 skill 的后续维护版（2026-12，新增修改闭环与评分功能），链接改写后纳入；七维量表借鉴 ARS academic-paper-reviewer，改每维 10 分数值制。
- 其余文件（`SKILL.md`、`consistency.md`、`scoring-rubric.md`、`group-style.md`、4 个脚本、`tests/`）为本组原创。

逐项来源、SHA-256 与改动清单见 `references/provenance.md`。
