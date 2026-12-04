# 第三方组件声明

本 Skill 包内含以下第三方代码，按 MIT 许可证使用。其余文件为本课程项目组原创。

## latex_audit.py / latex_edit.py

- 包内路径：`scripts/vendor/latex_audit.py`、`scripts/vendor/latex_edit.py`
- 来源：OmegaWiki Contributors，`tools/latex_audit.py`、`tools/latex_edit.py`
- 改动：本组补丁（2 处）：审计使用 root 相对路径判断隐藏目录，root 自身位于点目录时仍可审计；缩写检查忽略 `A9`/`RQ1`/`A40` 一类标识符，并把 `NVIDIA` 加入默认白名单。
- SHA-256：
  - `latex_audit.py` `9C2BB2E8ACFC5DAEE8670830CBD9CB97DC7D3B0B2EDA7A4407C7D9D7D00077F1`
  - `latex_edit.py` `7AD9C3FD4C2B513FC8487368B4EC0A5B55E38FE0F1BFAF27D0AFF52966478493`

### 许可证原文

```
MIT License

Copyright (c) 2026 OmegaWiki Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 本组自有文件

`SKILL.md`、`README.md`、`manifest.json`、`rules/*`、`references/*`、`scripts/draft_scaffold.py`、
`scripts/run_audit.py`、`scripts/inject_errors.py`、`scripts/eval_local.py`、`scripts/score_paper.py`、
`scripts/check_all.py`、`tests/*`、`evals/*` 为本课程项目组编写，仅用于课程提交与后续研究使用。
`scripts/summarize_run.py` 与 `references/online-editing.md`、`references/records-and-evaluation.md`、
`rules/medical-ai-review.md`、`rules/latex-workflow.md` 为本组在 `overleaf-medical-ai-editor` skill 中的原创内容。
