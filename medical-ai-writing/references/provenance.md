# 来源与本组改动

课程要求：说明复用来源与本组修改。本文件是打包前必须核对的清单。

## 一、复用来源（含许可）

| 包内路径 | 来源 | 许可 | 本组改动 |
|---|---|---|---|
| `scripts/vendor/latex_audit.py` | AutoSci 工作区 `tools/latex_audit.py`（OmegaWiki Contributors） | MIT（仓库根 `LICENSE`） | **无**，原样 vendor。SHA-256 `F8BAA323…C50FD` |
| `scripts/vendor/latex_edit.py` | AutoSci 工作区 `tools/latex_edit.py` | MIT | **无**，原样 vendor。SHA-256 `7AD9C3FD…78493` |
| `scripts/summarize_run.py` | 本组 `overleaf-medical-ai-editor` skill 的 `scripts/summarize_run.py` | 本组自有 | **无**，原样复制。SHA-256 `2D45A196…1F6F` |
| `references/online-editing.md` | 同上 skill 的 `references/online-editing.md` | 本组自有 | **无**，原样复制 |
| `references/records-and-evaluation.md` | 同上 | 本组自有 | **无**，原样复制 |
| `rules/medical-ai-review.md` | 同上 skill 的 `references/medical-ai-review.md` | 本组自有 | 仅移动位置（`references/` → `rules/`），内容不动 |
| `rules/latex-workflow.md` | 同上 skill 的 `references/latex-workflow.md` | 本组自有 | 仅移动位置，内容不动 |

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
| `rules/drafting.md` | 撰写规程：claim–evidence 表、章节契约、交付前 8 项自检、四条硬禁止 |
| `scripts/draft_scaffold.py` | brief → 骨架 `.tex` + 证据表 + 阻塞项清单（确定性、输出 0 告警） |
| `rules/consistency.md` | 28 个机械错误码说明、是否可安全自动修复、跨文件注意事项 |
| `rules/scoring-rubric.md` | 5 维打分锚点与使用规则（防止把打分当评审结论） |
| `rules/group-style.md` | 本组术语、数值、主张强度约定 + 已踩过的 5 个坑 |
| `scripts/run_audit.py` | 包内自解析：优先 `scripts/vendor/latex_audit.py`，回退到开发者代码库 |
| `scripts/inject_errors.py` | 受控错误注入：唯一锚点替换，产出注入稿 + `answer.json`（唯一标准答案来源） |
| `scripts/eval_local.py` | 自包含自测：机械检出率 / 误报率 / 安全自动修复覆盖率 / 语义待审数；缺答案或跑挂时置 `status=incomplete` 并非 0 退出 |
| `scripts/check_all.py` | 全包回归门禁 8 项：基线/夹具 0 告警、锚点唯一、sha 同步、码数一致、自测完整达标、坏锚点必须被拒 |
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
# 2) 撰写夹具可复现且 0 告警
python scripts/draft_scaffold.py --brief tests/briefs/demo-brief.json \
    --out "$TMPD/demo-skeleton.tex" --evidence-out "$TMPD/evidence.md"
python scripts/run_audit.py --root "$TMPD/demo-skeleton.tex" --json
# 3) 自测可通过
python scripts/eval_local.py --dir . --report evals/eval-report.md
# 4) 无敏感串（凭证 / 会话 / 绝对路径）
grep -rniE "passw|secret|credential|bearer|/home/|Users[\\/]" \
    --include=*.md --include=*.py --include=*.json .
# 预期：除本文件与 README 的口径说明外无命中
```
