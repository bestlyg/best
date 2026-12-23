# RULER QA1 197K 跨任务留出

2026-12-12，14 服务器完成 MemoryAgentBench 单跳文档问答的全部 100 道配对。**单轮和允许补查均答对 86 题**。补查让 1 题由错变对，另 1 题由对变错，精确 McNemar p=1。无法复现 [FactCon 开发集](memoryagentbench-factcon-sh32k-planned-spans-dev-v1-report.md)的净增益，补查保留为可选插件。

| 配置 | 答对 | 召回中位数 | 交付来源数中位数 | 交付字符数中位数 |
| --- | ---: | ---: | ---: | ---: |
| hybrid-lexical-spans | 86/100 | 442.51 ms | 10 | 47,879.5 |
| hybrid-planned-spans | 86/100 | 1,339.99 ms | 10 | 47,874.5 |

92 题触发第二轮，全部改变了原文区间和最终上下文。其余 8 题上下文和判分均相同。两种配置各先执行 50 次，没有整题重试。耗时包含同机其他任务的影响。

[MemoryAgentBench 表 2、表 3 和附录 B](https://arxiv.org/html/2507.05257v4)中 SH-QA 最高为 Gemini-2.0-Flash 的 87%，BM25 为 66%。本轮只比较两种 BestMemory 配置，答题模型也与论文不同。全部题目共享一份历史，不能用两轮开发与留出得分之差推断通用提升。

## 冻结与复核

沿用[补查对照命令](omni-protocol.md#补查是否改变交付内容)，运行提交 `f7faf3a6c0b5fd655047105982ef14ca1a5a6f40`，复核提交 `2a985e2c95de6aeac2403bdbec887be229e96bb9`。两个命令均改用 `--split holdout`，按下表选择对应题单和回执。数据为 `Accurate_Retrieval-00000-of-00001.parquet`，配置为 `Accurate_Retrieval/Ruler/QA/Ruler_qa1_197k.yaml`。

同一历史共 985,698 字符，官方分为 50 块。100 道问题互异，和 FactCon 单跳 32K、EventQA 64K 及完整长度没有同文本问题或整份历史包含关系，局部内容可能重合。两臂均使用 E5、文档 BM25 和联合区间投影，最多 10 个来源和 48,000 字符。候选可以依据第一轮最多 8 份、每份最多 512 字符的摘录再查一次。固定 qwen38_27b_junlian_tp4、温度 0、关闭思考、原生模板和 50 token 上限。参考答案仅供判分。

从官方分块和交付区间重建 200 份上下文，逐一验证字符数和 SHA-256，原生 `substring_exact_match` 全部复算一致。另核验运行代码、模型清单和执行顺序。

| 14 服务器 receipts 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-ruler-qa1-holdout-panel-v1.json | `280491a4fdfa6efac3859cd6d51f2c133e3eddc9c44077ead80290ca20d1d874` |
| memoryagentbench-ruler-qa1-planned-spans-holdout-v1.json | `85548b8d4326b16c7f112ceecb935144ec512a154057dc14af80798bd185f42c` |
| memoryagentbench-ruler-qa1-planned-spans-holdout-v1-audit.json | `d77bd7f1e709695701060ce9d2c729e206643517664d4fbcc7575b124f4dbd96` |

## 另一份历史的外部对照

[RULER QA2 421K](memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1-report.md) 的留出结果为 BestMemory 72/100、原生 BM25 46/100。该轮采用官方多跳文档问答的 106 个分块，全部 100 题。与本轮及上述开发任务核对，未发现重复问题或完整历史包含。保持同一运行提交、候选、预算和模型，替换为 `Ruler_qa2_421k.yaml`、`--baseline bm25`。原生 BM25 与候选比较整套检索效果，无法单独归因于补查。冻结题单 `memoryagentbench-ruler-qa2-holdout-panel-v1.json` 的 SHA-256 为 `ccf824495de8f6f48ee20959d2343783d8df3c2aa2dacf373a3485d2e8da2467`，独立回执为 `memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1.json`。
