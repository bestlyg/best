# MemoryAgentBench EventQA 64K 区间重排开发评估

2026-12-12 在 192.168.110.14 完成。开发面板包括 3 份官方历史和 120 道题。两臂共用官方 4096 token 分块、`substring_exact_match` 评分、`qwen38_27b_junlian_tp4`、温度 0、关闭思考、40 token 输出上限，以及 48,000 字符和 10 条来源的证据预算。候选在词法与向量联合定位后，用交叉编码器在同一来源内重排原文区间，每题最多处理 160 对查询和区间。

| 尝试 | 共同有效 | 原生 BM25 | BestMemory 区间重排 | BestMemory 独胜 / 独负 |
| ---: | ---: | ---: | ---: | ---: |
| 120 | 120 | 118/120 | 117/120 | 1 / 2 |

以官方评分函数复算全部 240 份判分，均与原回执一致。配对差值为 −0.83 个百分点，双侧精确 McNemar p=1.0000。候选上下文长度中位数为 44,428 字符，BM25 为 34,733.5 字符。此前完整来源候选在这个开发面板上答对 119 道，已冻结的完整来源留出结果继续单独报告。 [完整来源开发轮](memoryagentbench-eventqa-dev-v2-report.md) · [完整长度留出](memoryagentbench-eventqa-full-length-holdout-v1-report.md)

## 复现

BestMemory 冻结提交为 `05b5f499953de7f5df684f03447ed602421bf142`。使用官方 `Eventqa_64k.yaml`、对应的 `Accurate_Retrieval-00000-of-00001.parquet`，传入 `--split dev --candidate hybrid-span-rerank --reranker-dir "$B/models/bge-reranker-base"`。 [评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照)

| 文件或组件 | SHA-256 |
| --- | --- |
| `memoryagentbench-eventqa-panels-v1.json` | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` |
| `memoryagentbench-eventqa-span-rerank-dev-v1.json` | `ad7202b625eaaf64a7cf6e1ae80cd588d40964fa416c1582c5ae3faacf53c89f` |
| BGE 重排模型 manifest | `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d` |
