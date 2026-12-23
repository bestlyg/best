# MemoryAgentBench 完整长度 EventQA 留出评估

2026-12-12 在 192.168.110.14（T440-14，Linux，Python 3.12.13）完成。沿用官方 `Eventqa_full.yaml` 和 4096 token 原生分块。BM25 与 `hybrid-full-source` 使用同一套 Qwen 回答配置、40 token 输出上限、48,000 字符预算和最多 10 条检索证据。评分使用官方 `substring_exact_match`。

- best-memory `02fab21461c8dfac020fa918770345fe141b2476`，MemoryAgentBench `538026089d1a8a8eff05121d0db89b388f360eba`。runner SHA256 `a6c4f4db1f56d242162ed7aac55463300f2ee0d302ea6b79c2ac55b282d1fe64`。
- 官方数据 revision `7ea066982b140a19337e17e60d45d4076e042faf`，Parquet SHA256 `56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1`，配置 SHA256 `5b2cbcfda4f43a8a53bb9055bb838b35a912439c03183cb63d330d1153c3ef1c`，E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`。
- 冻结面板 `memoryagentbench-eventqa-full-length-panels-v1.json` SHA256 `05ec73f3bee4f31c98b7d9160699d45f05d08d8451bd0ab3ef7fcd88eaa952e8`。原始回执 `$HOME/best-memory-eval/receipts/memoryagentbench-eventqa-full-length-holdout-v1.json` SHA256 `1bbc2c5ac7179e110791f426a4a8ee4df06f27214b043ea4fa70d6e5b27591b7`。

| 共同有效 | BM25 | 完整来源混合召回 | 候选独胜/独负 |
| ---: | ---: | ---: | ---: |
| 120 | 98/120（81.67%） | 105/120（87.50%） | 12/5 |

已核验逐题回执完整覆盖面板的两份长历史，与完整长度开发面板的三份历史互斥。配对差值 +5.83 个百分点，双侧精确 McNemar p=0.1435。此前 64K 结果使用不同 QA ID 及问题文本。该轮覆盖官方 500 道题中的 120 道，公开论文采用不同模型，完整长度的公开 SOTA 尚待同条件比较。 [统一评估协议](omni-protocol.md) · [公开参照](sota-reference.md#memoryagentbench)
