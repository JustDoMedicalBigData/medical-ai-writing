# 课程项目提交材料（索引）

| 文档 | 内容 | 状态 |
|---|---|---|
| [`01-项目要求.md`](01-项目要求.md) | 课程说明原文的结构化整理（选题、任务、四项交付、评分与预埋错误口径） | ✅ 完成 |
| [`02-项目报告.md`](02-项目报告.md) | 分工、研究内容、AI 辅助科研方案、Skill 设计与验证、复现说明 | 🔶 主体完成，待补学号与录屏 |
| [`medical-ai-writing/`](medical-ai-writing/) | Skill 初版源码（五模式 + 28 码审计 + 5 用例 + 撰写脚手架 + 回归门禁） | ✅ 初版可跑 |
| [`medical-ai-writing.skill`](medical-ai-writing.skill) | 打包产物（46 个文件，`check_all.py` 8/8 通过） | ✅ 初版 |

## 四项交付物状态

| 交付 | 对应材料 | 状态 |
|---|---|---|
| ① 论文 PDF + Overleaf 项目 + 链接 | `paper/`、Overleaf `tmi-tumor-region-fidelity` | 🔶 85%（Overleaf 落后本地，待重新推送） |
| ② 项目报告 | `02-项目报告.md` | 🔶 主体完成 |
| ③ 汇报 PPT + 自动编辑录屏 | 待制作 | ⬜ 未开始 |
| ④ 论文写作 Skill（`.skill`） | `medical-ai-writing/` + `medical-ai-writing.skill` | ✅ 初版完成（机械层 100% 检出 / 0 误报；语义层与真实录屏待补） |

## 成员分工速览

| 成员 | 负责 |
|---|---|
| 陈文静 | 论文复现、idea 确认、消融实验、实验报告 |
| 钟谢伟 | Skill 写作执行层（论文怎么写）+ Overleaf 在线就地编辑与编译 |
| 王爵 | Skill 问题构造层（制造不合理问题）+ 多维度打分 |
| 郑宇睿 | Skill 审查层（review 与问题排查） |

## 仓库边界

本仓库（`MedBigDataHW`）作为**资产源与一次性验证环境**；Skill 的后续开发在**独立项目目录**进行，避免与本仓库 `.opencode/skills` 的生成链（`i18n/<lang>/skills` → `setup.sh`）冲突。
