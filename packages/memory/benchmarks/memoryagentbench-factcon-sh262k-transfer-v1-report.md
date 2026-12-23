# MemoryAgentBench FactConsolidation 单跳 262K 迁移评估

2026-12-12 在 `192.168.110.14` 完成，覆盖一份官方长历史的全部 100 道题。候选 `hybrid-full-source` 沿用此前在 EventQA 冻结的配置。两臂使用 Qwen3.8 27B、temperature=0、关闭思考、官方 4096 token 分块、10 token 生成上限、官方 RAG 模板和 `substring_exact_match` 判分。每臂最多召回 10 个来源，证据预算为 48,000 字符。

| 尝试 | 共同有效 | 官方 BM25 | BestMemory | 候选独赢 / 独输 |
| --- | --- | --- | --- | --- |
| 100 | 100 | 40/100 | 46/100 | 21 / 15 |

候选领先 6 个百分点。逐题双侧精确 McNemar 检验得 `p=0.4050`，100 道题共享同一历史，结果的适用范围限于该上下文。论文报告的同长度公开参考包括 GPT-5-mini 长上下文 78.0%、HippoRAG-v2 54.0% 和 BM25 48.0%，本次候选低于这些公开分数。 [论文](https://arxiv.org/html/2507.05257v4)

## 复现

冻结提交 `02fab21461c8dfac020fa918770345fe141b2476`。使用 [评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照) 的远端环境，换用 `Conflict_Resolution-00000-of-00001.parquet` 和上游 `configs/data_conf/Conflict_Resolution/Factconsolidation_sh_262k.yaml`，传入 `--official-full --split holdout --candidate hybrid-full-source`。

| 14 服务器 `$HOME/best-memory-eval/receipts/` 下的文件 | SHA-256 |
| --- | --- |
| `memoryagentbench-factcon-sh262k-full-v1.json` | `1092c38ba4f8bc63336994a35f6a43db6da2d36f2ba0807a5a349b1f9e709252` |
| `memoryagentbench-factcon-sh262k-transfer-v1.json` | `a9b812c1b418cc66279335e4e68bbfaef3aa577f219ca0d508af28dbbf86b7f1` |
