# RULER QA2 421K 多跳文档问答留出

2026-12-12 在 14 服务器完成全部 100 对。保持[QA1](memoryagentbench-ruler-qa1-planned-spans-holdout-v1-report.md)的候选和预算，改用另一份历史和原生 BM25 对照。BestMemory 比 BM25 多答对 26 题，独胜 27 题、独负 1 题，双侧精确 McNemar p=2.16×10⁻⁷。问题共享同一份历史，逐题检验不能推断跨历史稳定性。

| 方法 | 正确 | 来源数中位数 | 上下文字符数中位数 | 召回耗时中位数 |
| --- | ---: | ---: | ---: | ---: |
| 原生 BM25 | 46/100 | 2 | 35,528.5 | 3.65 毫秒 |
| hybrid-planned-spans | 72/100 | 10 | 47,857 | 2.145 秒 |

候选有 98 题执行了第二轮检索。100 对交付的原文区间和上下文指纹均不同。候选组合文档 BM25、E5、按命中位置取规划摘录、补查和区间选择，BM25 交付完整分块。比较覆盖了整条流程，无法把 26 题净差归给某一个插件。召回耗时包含补查调用，未计入建库和最终答题。

[MemoryAgentBench 论文表 3](https://arxiv.org/html/2507.05257v4#S4.T3) 的 MH-QA 中，MIRIX 搭配 GPT-4.1-mini 为 75%，GPT-5-mini 长上下文为 71%，BM25 为 56%。本轮 Qwen 同环境只有 BM25 参照，数字低于该表最高值，尚不能判定公开领先。

## 复现与核对

运行提交 `f7faf3a6c0b5fd655047105982ef14ca1a5a6f40`，复核提交 `ab19c5e36465f5f32d9a8cc3750a13e709da3953`。沿用[原生配对和复验命令](omni-protocol.md#补查是否改变交付内容)，配置 `Accurate_Retrieval/Ruler/QA/Ruler_qa2_421k.yaml`、数据 `Accurate_Retrieval-00000-of-00001.parquet`，使用 `--official-full --split holdout --count 100 --baseline bm25 --candidate hybrid-planned-spans --limit 10 --budget 48000`。双方使用 qwen38_27b_junlian_tp4、温度 0、关闭思考、原生模板与 50 token 输出上限。候选每次规划最多读取 8 份各 512 字符的摘录，最多补查一次。

- 原始历史 1,881,772 字符，官方分成 106 块。与 QA1 及其开发任务未发现相同问题或整份历史包含，局部重叠未排除。
- 首次执行有一对发生 APITimeoutError。保留原文件，将副本传入原始命令的 `--output` 续跑。协议相同，99 对逐行未变，仅第 92 对双侧重试，旧结果保留在 previous_attempts 中。最终两种执行顺序各 50 对。
- 用 `merge_memoryagentbench_shards.py --regrade` 重算 100 次 BM25 排名、200 份原生 substring_exact_match 判分，按原文区间重建 200 份上下文并核对长度和 SHA-256。另核对入口、适配器与 E5 清单。运行未使用新版本的重排预算调度或失败阶段记录。

| 14 服务器 receipts 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-ruler-qa2-holdout-panel-v1.json | `ccf824495de8f6f48ee20959d2343783d8df3c2aa2dacf373a3485d2e8da2467` |
| memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1.json | `b7002ba60e69eb8eef49288ca89f011df6a0c1b8320416e297bb15e92fa8c878` |
| memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1-retry.json | `cc4e4b767f7c9cc94b22031ea83e6e58c59f845afd7bf0d67e2a50e09fb4c5c9` |
| memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1-retry-audit.json | `dde26880e80503d8f4c54198d0ba43db77fe1a018d6f5f8eac8c3108ff555625` |
