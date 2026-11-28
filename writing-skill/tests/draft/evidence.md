# 证据表 — T1-weighted to T2-weighted MRI Synthesis for Tumour Regions

规则：正文里每个数字、每个比较、每个结论都必须能在本表找到来源。
`MISSING` 的行在正文里以 `[UNCONFIRMED: ...]` 出现，交付前必须补或删。

| Claim | 章节 | 主张 | 强度 | 证据 | 状态 |
|---|---|---|---|---|---|
| C1 | Method | The generator is trained with an L1 reconstruction loss on paired T1/T2 volumes. | descriptive | `experiments/code/train.py#L120-L148` | ok |
| C2 | Method | Refinement adds a second stage that reduces boundary error. | comparative | `MISSING` | **MISSING** |
| C3 | Experiments | The cohort is split at the subject level into training, validation and test sets. | descriptive | `experiments/logs/split_summary.txt` | ok |
| C4 | Experiments | PSNR improves over the baseline by a margin larger than the bootstrap interval. | comparative | `experiments/results/metrics.csv` | ok |
| C5 | Conclusion | The method improves tumour-region synthesis fidelity on this single-centre cohort. | comparative | `experiments/results/metrics.csv` | ok |

合计：5 条 claim，其中 1 条缺证据。
