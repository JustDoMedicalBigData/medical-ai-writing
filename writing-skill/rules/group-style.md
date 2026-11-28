# 本组写作风格与术语约定

适用范围：本组（医学影像 AI 方向）投稿稿件与课程论文。若目标期刊模板另有规定，**模板优先**，
本文只补模板没规定的部分。发现冲突时以期刊 author guideline 为准，并在 summary 里记一句。

## 1. 分析单位与术语

| 中文 | 英文首选 | 禁用/慎用 | 说明 |
|---|---|---|---|
| 受试者/患者 | `subject`（影像学语境）/ `patient`（临床语境） | 混用 | 同一篇里选定一个并全文统一；研究队列来自医院时用 `patient`，来自公开数据集时多用 `subject` |
| 检查/扫描 | `examination`（一次检查）/ `scan`（口语）/ `study` | 与 `case` 混用 | 只有真的按"病例"分析时才用 `case` |
| 图像/切片 | `image` / `slice` / `section` | 把切片数当患者数 | 必须写清分析单位：患者 ≠ 检查 ≠ 切片 |
| 病灶 | `lesion` | `tumor` 与 `tumour` 混用 | 英式/美式选一种；`glioma` 是具体病种，不要泛化成 `tumor` |
| 数据集划分 | `training / validation / test split` | `train set`（非正式） | 首次出现写 `at the subject level` |

**硬规则**：摘要、正文、表、图注中的分析单位必须一致。摘要写 `examinations` 而正文写 `patients`，
即使数字对得上，也算术语漂移——这是本组已被审稿人指出的问题。

## 2. 数字、单位与统计

- 百分比：正文写 `95\%`（必须转义）。"从 0.82 提到 0.87" 说 **5 个百分点**，不说 "5%"。
- 指标范围：AUROC/SSIM/Dice 用 0–1；PSNR 用 dB；明确写区间是 95% CI 还是 ± SD。
- **置信区间**：写清方法（bootstrap / 正态近似 / t 分布）、重采样次数、是 percentile 还是 BCa。
  不要用 ± SD 冒充 CI；不要从 SE 反推 CI 后当作原始结果。
- 配对比较：写清配对对象（同一受试者的 T1/T2）、检验名（paired *t*-test / Wilcoxon）、
  是否多重比较校正。
- 显著性与等效性分开写：`p > 0.05` 只能说"未观察到显著差异"，**不能**说"等效"或"相当"。
- 有效数字：同一指标全文保留位数一致（PSNR 一位小数、SSIM 三位小数之类），表与正文必须完全一致。

## 3. 主张强度

按证据强度选动词，不能反向操作（先写强结论再找证据）：

| 证据 | 允许的表述 | 禁止的表述 |
|---|---|---|
| 单中心回顾性、内部测试集 | `improves`、`outperforms on our test set` | `clinically effective`、`generalizes to`、`state-of-the-art` |
| 多中心 / 外部验证 | `generalizes to the external cohort` | `ready for deployment` |
| 无临床终点、无 reader study | 只谈影像指标 | `clinically`、`diagnostic utility`、`improves diagnosis` |
| 差异未达显著 | `no significant difference was observed` | `equivalent`、`comparable to`、`as good as` |

- 结论段必须与结果段强度一致。若 conclusion 出现 `Clinically`，全文必须有临床终点证据，否则删。
- 局限性要写真实的那几条（单中心、样本量、缺外部验证、仅影像指标），不要写成"未来工作展望"。

## 4. 医学 AI 专用写法

- 首次出现的缩写写全称：`structural similarity index measure (SSIM)`。已定义的缩写不要重复定义。
- 指标名不要缩写混用：`AUROC` ≠ `AUPRC` ≠ `accuracy`；换了指标就换名字。
- 数据与伦理：写清来源、时间跨度、纳排标准、伦理审批或豁免、去标识状态。
  公开数据集也要写"publicly available + 引用"，不能空着。
- 复现信息：代码/数据可得性、超参、随机种子、硬件、预处理是否只在训练集拟合。

## 5. LaTeX 约定

- 编号一律走 `\label` / `\ref` / `\eqref`，禁止手写 "Fig. 3" "Section 4.2"。
- 浮体必须有 `\caption` 与 `\label`；caption 第一句是结论不是"示意图"。
- 维度表达式用 `$H \times W$`，不要写 `256x256`；百分号写 `\%`。
- 数学符号一符一义：`x` 是观测、`\hat{x}` 是预测、`y` 是目标，全文不要换。
- 图内文字与图注、正文数值必须同源；改数要连图一起改，改不了就在 summary 里标"部分修复"。

## 6. 本组已踩过的坑（写稿时先自查）

1. 摘要与正文的分析单位不一致（`examinations` vs `patients`）。
2. 正文报的配对 SE 与补充材料 CI 反推值系统性不符（0.06/0.08/0.45 vs ≈0.083/0.131/0.52）。
3. 结论出现 `Clinically`，但全文没有任何临床终点或 reader study。
4. 补充材料只重编号表格、不重编号图，导致正文 `Fig. S-1` 与实际 `Fig. 1` 不符。
5. 维度写 `256x256`、百分号漏转义导致 `%` 之后整行被当注释——编译后内容静默消失。

这些都可以先用 `python scripts/run_audit.py --root paper/` 扫一遍，第 1、2、3 条必须人工核。
