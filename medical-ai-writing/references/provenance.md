# 来源与本组改动

课程要求：说明复用来源与本组修改。本文件是打包前必须核对的清单。

## 一、复用来源（含许可）

| 包内路径 | 来源 | 许可 | 本组改动 |
|---|---|---|---|
| `scripts/vendor/latex_audit.py` | AutoSci 工作区 `tools/latex_audit.py`（OmegaWiki Contributors） | MIT（仓库根 `LICENSE`） | 本组 2 处补丁：点目录 root 可审计；`A9`/`RQ1`/`A40` 等标识符与 `NVIDIA` 不计入缩写检查。SHA-256 `9C2BB2E8…77F1` |
| `scripts/vendor/latex_edit.py` | AutoSci 工作区 `tools/latex_edit.py` | MIT | **无**，原样 vendor。SHA-256 `7AD9C3FD…78493` |
| `scripts/summarize_run.py` | 本组 `overleaf-medical-ai-editor` skill 的 `scripts/summarize_run.py` | 本组自有 | **无**，原样复制。SHA-256 `2D45A196…1F6F` |
| `references/online-editing.md` | 同上 skill 的 `references/online-editing.md` | 本组自有 | 原样复制；2026-12 追加「编辑器实测要点（CodeMirror 6 类）」一节（虚拟化读回、文档级命令写入、服务端 zip 校验等实测经验），其余未动 |
| `references/records-and-evaluation.md` | 同上 | 本组自有 | **无**，原样复制 |
| `rules/medical-ai-review.md` | 同上 skill 的 `references/medical-ai-review.md` | 本组自有 | 仅移动位置（`references/` → `rules/`），内容不动 |
| `rules/latex-workflow.md` | 同上 skill 的 `references/latex-workflow.md` | 本组自有 | 仅移动位置，内容不动 |
| `references/detect-suggest-fix.md` | 同上 skill 后续维护版（2026-12，团队同学新增修改闭环功能）的 `references/detect-suggest-fix.md` | 本组自有 | 链接改写为包内路径（`../rules/medical-ai-review.md`、`online-editing.md`、`records-and-evaluation.md`），显式命名 `summarize_run.py`；其余原样。SHA-256 `B39AB128…5FC6` |
| `references/scoring-and-journal-fit.md` | 同上 skill 后续维护版的 `references/scoring-and-journal-fit.md` | 本组自有 | 新增与模式 E 机械筛查的分工段落及包内链接；其余原样（量表借鉴 ARS academic-paper-reviewer 七维，改每维 10 分数值制，非 ARS 官方制度）。SHA-256 `34EBE2DE…84EF` |

> `overleaf-medical-ai-editor` 是本组在 AutoSci 工作区内维护的 skill（位于 `.opencode/skills/`），
> 不是上游开源组件；其内容的知识来源为通用 LaTeX 写作规范与本组投稿经验，不含第三方代码。

### 明确未复用

| 组件 | 原因 |
|---|---|
| `overleaf-sync`（Git bridge / cookie 通道 / 上传回退 / `overleaf.py build`） | 本组约定 Overleaf 交互**只走在线就地编辑**，不使用脚本式同步通道；包内不留任何同步脚本 |
| `paper-skill-build` 脚手架默认 `SKILL.md` | 那是"一致性审计"型模板，与本 Skill 的"实改 + 五模式"定位不符；仅参考其打包流程 |
| `tools/paper_skill.py::evaluate()` | 依赖仓库内 `tools.latex_audit`，无法在独立目录运行；本组重写为自包含的 `scripts/eval_local.py` |

## 二、本组新增（原创）

| 包内路径 | 作用 |
|---|---|
| `SKILL.md` | 五种模式入口（撰写 / 修改润色 / 文段审查 / 错误注入 / 多维度打分）+ 两套闭环 + 局限声明 |
| `rules/intake.md` | 入场检验：模式 A 动笔前的三态判定（ready/partial/blocked）、阻塞/降级/建议项、可写范围 |
| `rules/drafting.md` | 撰写规程：claim–evidence 表、章节契约、交付前 8 项自检、四条硬禁止 |
| `scripts/preflight.py` | 入场检验：brief → `ready/partial/blocked`（exit 0/1/2），检查字段、范围、证据路径、引用键，产出 `intake.json`/`intake-report.md` |
| `scripts/draft_scaffold.py` | brief → 骨架 `.tex` + 证据表 + 缺口项清单；支持 `template`（复制 IEEEtran 等模板头）、`author`、按 `target.sections` 排序、`sec:todo-*` 标签避免冲突（确定性、输出 0 告警） |
| `rules/consistency.md` | 28 个机械错误码说明、是否可安全自动修复、跨文件注意事项 |
| `rules/scoring-rubric.md` | 5 维打分锚点与使用规则（防止把打分当评审结论） |
| `rules/group-style.md` | 本组术语、数值、主张强度约定 + 已踩过的 5 个坑 |
| `scripts/run_audit.py` | 包内自解析：优先 `scripts/vendor/latex_audit.py`，回退到开发者代码库 |
| `scripts/inject_errors.py` | 受控错误注入：唯一锚点替换，产出注入稿 + `answer.json`（唯一标准答案来源） |
| `scripts/eval_local.py` | 自包含自测：机械检出率 / 误报率 / 安全自动修复覆盖率 / 语义待审数；缺答案或跑挂时置 `status=incomplete` 并非 0 退出 |
| `scripts/check_all.py` | 全包回归门禁 12 项：基线/夹具 0 告警、锚点唯一、sha 同步、码数一致、自测完整达标、坏锚点必须被拒、入场判定与 A5 语义、点目录可审计、脚手架沿用模板、标识符缩写不误报 |
| `scripts/score_paper.py` | 5 维启发式打分，每维带 `evidence` 与 `reviewer_required`；非英文稿标「不适用」而非 0 分 |
| `THIRD-PARTY-NOTICES.md` | 第三方组件（MIT）许可原文与文件清单（合规要求） |
| `tests/` | 3 份干净源稿 + 5 份用例 + 5 份期望答案 + 5 份注入规格 + `manifest.json`；另含撰写夹具 `tests/briefs/` + `tests/draft/` |
| `evals/eval-report.md` | 自测报告（可重新生成） |
| `manifest.json` | 用例入口与口径声明 |

## 三、课程合规声明

- **未使用课程官方评测材料**：`tests/clean/*.tex` 全部由本组自撰，`tests/specs/*.json` 自行设计。
- 预埋错误**既指出也修改**：`latex_edit.py` 自动处理可机械判定的三类，其余由 Skill 修订层实改；
  `eval_local.py` 只统计"改后确实消失"的码，不统计"仅被指出"。
- 注入规格与期望答案**成对生成**，`answer.json` 由 `inject_errors.py` 从规格直接产出，
  不存在"先看结果再写答案"的回填。
- 包内**不含**任何凭证、`.env`、会话令牌或绝对路径；`manifest.json` 只列白名单字段。

## 四、打包前核对

```bash
# 1) 依赖完整（干净目录也能跑）
python scripts/run_audit.py --root tests/clean --json
# 2) 入场门禁可复现（判 partial；删 target 判 blocked）
python scripts/preflight.py --brief tests/briefs/demo-brief.json --root . --json
# 3) 撰写夹具可复现且 0 告警
python scripts/draft_scaffold.py --brief tests/briefs/demo-brief.json \
    --out "$TMPD/demo-skeleton.tex" --evidence-out "$TMPD/evidence.md"
python scripts/run_audit.py --root "$TMPD/demo-skeleton.tex" --json
# 4) 自测可通过
python scripts/eval_local.py --dir . --report evals/eval-report.md
# 5) 无敏感串（凭证 / 会话 / 绝对路径）
grep -rniE "passw|secret|credential|bearer|/home/|Users[\\/]" \
    --include=*.md --include=*.py --include=*.json .
# 预期：除本文件与 README 的口径说明外无命中
```
