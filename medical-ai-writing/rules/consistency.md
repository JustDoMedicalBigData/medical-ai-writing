# 机械审计错误码（28 个）

来源：`scripts/vendor/latex_audit.py`（确定性、纯正则、无第三方依赖）。
运行：`python scripts/run_audit.py --root <file-or-dir> --json`

这一层只报**可机械判定**的问题。它不判断主张是否被证据支撑，也不判断报告是否完整。
**没有告警 ≠ 稿件正确**；有告警也**不等于**必须改写（例如 `CITE002` 可能是有意保留的补充文献）。

严重度含义：`error` 会破坏编译或造成悬空引用；`warning` 是写作规范/一致性风险；`info` 仅提示。

| 码 | 严重度 | 类别 | 触发条件 | 处理方式 |
|---|---|---|---|---|
| `ENV001` | error | structure | `\end{x}` 没有对应 `\begin` | 补 `\begin` 或删多余 `\end` |
| `ENV002` | error | structure | 环境不匹配（期望 `\end{a}`，实得 `\end{b}`） | 按嵌套顺序补齐 |
| `ENV003` | error | structure | 环境未闭合 | 补 `\end{...}` |
| `LBL001` | error | labels | `\label{}` 空键 | 给唯一键或删除 |
| `LBL002` | error | labels | 同一 `\label` 被定义多次（跨文件也算） | 保留一处，其余改键并同步 `\ref` |
| `REF001` | error | references | `\ref`/`\eqref`/`\cref` 等指向未定义的键 | 补 `\label` 或改指向真实对象 |
| `REF002` | warning | references | `\eqref` 指向的不是编号公式 | 公式用 `\eqref`，其余用 `\ref`；**可安全自动修复** |
| `REF003` | warning | references | `fig:`/`tab:`/`eq:`/`alg:` 标签从未被引用 | 在正文引用它，或删掉无用标签 |
| `CITE001` | error | citations | 引用键不在任何 `.bib` 中 | 补条目或删引用（不可猜键名） |
| `CITE002` | info | citations | `.bib` 条目从未被引用 | 确认是否有意保留（补充材料/备用） |
| `CITE003` | warning | citations | `\cite{}` 空键 | 补键或删除命令 |
| `CITE004` | warning | citations | 有引用但目录下找不到 `.bib` | 把 `.bib` 放到稿件同目录，或 `--root` 指向项目根 |
| `FILE001` | error | files | `\input`/`\include` 目标不存在 | 补文件或改路径 |
| `FILE002` | error | files | `\includegraphics` 目标不存在 | 补图或改路径（含扩展名差异） |
| `FLOAT001` | warning | floats | `figure`/`table`/`algorithm` 无 `\caption` | 补 caption 或删浮体 |
| `FLOAT002` | warning | floats | 浮体无 `\label` | 补 `\label` 并在正文引用 |
| `ABBR001` | warning | abbreviations | 大写缩写被使用但从未定义 | 首次出现写 `Full Name (ABC)` |
| `ABBR002` | warning | abbreviations | 缩写在定义之前就被使用 | 把定义移到首次使用处 |
| `ABBR003` | warning | abbreviations | 同一缩写有多种全称 | 统一全称 |
| `ABBR004` | info | abbreviations | 缩写定义了却不再使用 | 保留一处定义或删缩写 |
| `TERM001` | warning | terminology | 同一术语出现多种写法（术语变体表） | 全文统一，保留领域内有意区分 |
| `UNIT001` | error | units | 数字后的 `%` 未转义，`%` 之后整行被当注释 | 写成 `\%`；**可安全自动修复** |
| `UNIT002` | warning | units | 同一单位多种写法（如 `dB` / `DB`、`mm` / `millimeter`） | 选定一种写法全文统一 |
| `MATH001` | warning | math | 维度表达式用 `x` 代替 `\times` | 改 `\times`；**可安全自动修复** |
| `MATH002` | warning | math | 同一符号混用多种加粗风格（`\mathbf` / `\boldsymbol` / `\bm`） | 选定一种风格 |
| `MATH003` | warning | math | 同一符号混用多种重音（`\hat` / `\tilde` / `\bar`） | 按语义统一，勿盲改 |
| `MACRO001` | warning | macros | 同一宏被重复定义 | 合并定义，避免后定义覆盖前定义 |
| `MACRO002` | info | macros | 宏定义了但从未使用 | 删除或补使用 |

## 安全自动修复边界

`scripts/vendor/latex_edit.py` 只处理**无歧义**的三类：`UNIT001`、`MATH001`、`REF002`。
其余码需要判断上下文（改哪个键、补什么文献、哪个全称才对）——由本 Skill 的修订层实改，
或交人工确认。**不得**为了"让审计变绿"而删内容、清空文献或换模板。

## 用法约定

```bash
# 单文件（会同时读取同目录的 *.bib）
python scripts/run_audit.py --root manuscript.tex --json

# 整个项目
python scripts/run_audit.py --root paper/ --report audit.md

# 只在有 error 时失败（适合接到 CI）
python scripts/run_audit.py --root paper/ --fail-on error
```

跨文件检查（`LBL002`、`REF003`、`CITE002`）需要 `--root` 指向**整个项目目录**；
只审一个文件时，这些码的结果不完整，交付时要说明范围。

## 与语义两层的关系

机械层是"硬约束体检"，只覆盖 `rules/medical-ai-review.md` 里"全文一致性与技术正确性"的一部分。
报告完整性、逻辑论证、证据与结论的匹配，**任何正则都查不出来**，必须走语义层。
两者分开报告：机械层给码与位置，语义层给 issue ID 与依据。
