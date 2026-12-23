# MemoryAgentBench InfBench 摘要迁移评估

2026-12-12 在 192.168.110.14 完成。测试包含官方 `infbench_sum_eng_shots2` 的 100 道摘要题，涉及 99 份原始历史。候选 `hybrid-full-source` 沿用 EventQA 冻结的策略。两臂使用官方 4096 token 分块和原生摘要答题模板、最多 10 条来源、48,000 字符证据预算，以及同一 `qwen38_27b_junlian_tp4` 生成模型。生成温度为 0，关闭思考，输出上限为 1200 token。

| 记忆方法 | 共同有效题 | 原生 F1 | 流畅度 | 召回率 | 精确率 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 官方 BM25 | 100 | 7.38% | 98.00% | 29.05% | 5.87% |
| BestMemory | 100 | 7.80% | 100.00% | 32.28% | 5.69% |

BestMemory 的逐题 F1 独胜 40 道、独负 35 道，25 道持平。均值差为 +0.42 个百分点，以原始历史为单位重采样的 95% 区间为 −1.42 至 +2.27 个百分点。候选的 F1 仍低于论文公布的 BM25 19.0% 和 GPT-5-mini 长上下文 56.3%。公开结果与本次 Qwen 同环境对照分开记录。 [MemoryAgentBench 论文](https://arxiv.org/html/2507.05257v4)

## 离线复核与概览复测

后续使用 `fd48710e940b69ab51bf318667ab0aa23d5c3af8` 的分片合并器，读回两份 JSON 重判回执和原生三项裁判输出，逐题重算 200 份评分。每行和整体统计与原合并结果一致。新文件 `memoryagentbench-infbench-summary-json-transfer-audit-v1.json` 的 SHA-256 为 `bfb1e1e91410b6817608813bca4b9c2aa00a6b708965df7a6dbe8e6400aa0763`。此前未记录裁判输入指纹，旧轮只能核对判分计算。

使用 `ab19c5e36465f5f32d9a8cc3750a13e709da3953` 再次合并两份 JSON 重判分片，以原始问题和全量分块重算 100 次 BM25 排名及预算筛选，交付来源序列和字符数均一致。200 份原生判分和整体统计仍与原回执一致。旧回执没有上下文指纹，不能逐字验证当时提供给模型的正文。这次审计未新增题目。文件 `memoryagentbench-infbench-summary-json-transfer-bm25-audit-v1.json` 的 SHA-256 为 `83cc083c24f4da522b94ec856b624d7d58fc8bd587e932f1924050dcc22eb54a`。

原生 BM25 和混合全文召回每题交付来源数中位数分别为 2 和 3。按原文顺序采样的[概览复测](omni-protocol.md#有序来源概览与摘要复核)使用同一 100 题，保留原始分块和判分公式，不能用作全新独立留出。来源覆盖量本身不代表 F1。

## 章节策略的迁移条件

2026-12-16 在 14 上检查官方 100 条摘要输入对应的 99 份不同完整历史。按原文 SHA-256 去重，用固定上游的 `chunk_text_into_sentences` 和原生 4,096 token 上限重建 4,234 个块。仅加载 Parquet 的 `context` 和 `metadata` 列。按照 [`relevant.section` 的选节条件](../docs/guides/retrieval.md#在分节归档中交付相关章节)，分别统计同一块内至少有两行使用同一字面前缀的情况。

| 行首前缀 | 满足条件的完整历史 | 原生分块后仍有合格块的历史 | 合格块 |
| --- | ---: | ---: | ---: |
| `CHAPTER ` | 7 | 2 | 14 |
| `Chapter ` | 10 | 3 | 11 |
| `# `、`## `（分别检查） | 0 | 0 | 0 |

其中有 5/99 份历史在原生分块后仍有任一合格块，合格块共 25/4,234。未改变分块、拼接章节或按标题筛题。该检查用时 56.332 秒，未读取参考答案、调用模型或产生答题分数。章节投影继续用于由宿主声明格式的归档来源。这组结果只覆盖上述前缀，其他来源格式需要各自的结构信息。

回执为 `$HOME/best-memory-eval/receipts/infbench-native-sections-TwvnNhLh/audit.json`，SHA-256 为 `4c2f78b5dc15a07e6593e4dd93da3ec4f47dd516fb242d2ffae9911233a9105b`。该轮以 `re.MULTILINE` 逐个比较行首前缀，原始数据 SHA-256 为 `5ab175461954db67770d4a4cb69e569b513ebb96aceb9ee79b57f67488bcd539`。

## 复现

官方代码固定为 `538026089d1a8a8eff05121d0db89b388f360eba`，数据修订为 `7ea066982b140a19337e17e60d45d4076e042faf`。答题提交为 `02fab21461c8dfac020fa918770345fe141b2476`，重判脚本提交为 `cc778b780656067c9b603019ee8214b35658ac74`。

先前轮次生成了全部 200 份答案，98 道题取得有效配对。本轮保留所有原答案及检索回执，对两臂统一使用 `json_object` 响应格式重判。裁判沿用原生三种提示和 F1 公式，模型与生成侧相同，temperature=0.1、top_p=0.9、seed=42、输出上限 8192 token、关闭思考。核验两分片题目覆盖互斥、原答案字段与来源回执一致，并用保存的裁判输出调用原生评分器复算全部 200 份评分，所有指标精确一致。 [运行协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照)

| 14 服务器 `$HOME/best-memory-eval/receipts/` 下的文件 | SHA-256 |
| --- | --- |
| `memoryagentbench-infbench-summary-full-v1.json` | `0ef56d6348f41ab828dc8b86144fc6a476e9496bf22b1aeb5d4cb308b35ac0c9` |
| `memoryagentbench-infbench-summary-v2-shard0.json` | `cf9e12f947dce3440b79e122fa913ef004f3d1d93d655e8afed90d46dbf6bfa3` |
| `memoryagentbench-infbench-summary-v2-shard1.json` | `d997e4003f1a3cfafd63dbd71905270e6a8c262f6540771f45abf16c2fc4eadc` |
| `memoryagentbench-infbench-summary-json-shard0.json` | `b741491c5322821e097f1447b50650e2d64645353f9d9c1e4d7eef377d37bbf6` |
| `memoryagentbench-infbench-summary-json-shard1.json` | `84360ee2a72d33a57fc1117a5b8af966939ab277e8ef1a490da7425813121e17` |
| `memoryagentbench-infbench-summary-json-transfer-v1.json` | `cbbedaf1b1e8378bfdf6087c87aae3eba6f263ba92d5bd3090bc2051b18a54d6` |
