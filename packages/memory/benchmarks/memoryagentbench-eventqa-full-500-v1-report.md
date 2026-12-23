# MemoryAgentBench EventQA 完整长度全量配对

2026-12-12 在 `192.168.110.14` 完成。官方 `Eventqa_full.yaml` 的五份完整历史各有 100 道题。固定候选 `hybrid-full-source` 与原生 BM25 共用 Qwen3.8 27B、temperature=0、关闭思考、官方 4096 token 分块、40 token 生成上限、48,000 字符预算及 10 条证据上限。两臂使用同一官方答题模板及 `substring_exact_match` 判分。

| 官方历史顺序 | 共同有效 | BM25 | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 500 | 412/500（82.40%） | 407/500（81.40%） | 35 / 40 |
| 1 | 100 | 79/100 | 72/100 | 5 / 12 |
| 2 | 100 | 82/100 | 79/100 | 5 / 8 |
| 3 | 100 | 85/100 | 85/100 | 9 / 9 |
| 4 | 100 | 84/100 | 89/100 | 8 / 3 |
| 5 | 100 | 82/100 | 82/100 | 8 / 8 |

配对差值为 −1.00 个百分点，逐题双侧精确 McNemar `p=0.6445`。同一历史内的题目共享上下文，五份历史的候选差值介于 −7 与 +5 个百分点。全量回执包含此前完整长度留出的 120 道题，因此本结果用于报告官方完整题集的表现。早先留出上的候选领先没有在全量复现。论文公开的 GPT-4.1-mini 长上下文成绩为 82.6%，使用不同模型设置。本轮的候选也低于同环境 BM25。 [论文](https://arxiv.org/html/2507.05257v4) · [120 题留出报告](memoryagentbench-eventqa-full-length-holdout-v1-report.md)

## 复现

冻结提交 `02fab21461c8dfac020fa918770345fe141b2476`，runner SHA-256 `a6c4f4db1f56d242162ed7aac55463300f2ee0d302ea6b79c2ac55b282d1fe64`。使用 [评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照) 的远端环境和官方 `Accurate_Retrieval-00000-of-00001.parquet`，配置选用 `Eventqa_full.yaml`。传入 `--official-full --split holdout --candidate hybrid-full-source --shard-count 2`，两个进程各传入 `--shard-index 0` 或 `--shard-index 1`。分片各含 300 和 200 道题，按完整历史分配。使用 `merge_memoryagentbench_shards.py` 按冻结身份合并。

| 14 服务器 `$HOME/best-memory-eval/receipts/` 下的文件 | SHA-256 |
| --- | --- |
| `memoryagentbench-eventqa-full-500-v1.json` | `e30f7b7acb62640c4e0c4c34cd341980782f81a01fa0ce1619c9910ccd6cb225` |
| `memoryagentbench-eventqa-full-500-v1-shard0.json` | `fc5158ffb6c1c9f08608ab33278fa9040dd1085fc846727aa1aff4c7e357ccd0` |
| `memoryagentbench-eventqa-full-500-v1-shard1.json` | `c67834abb1b3c59f4e3b8708f3d16fefef914557bc6606bd96ad705ce3f9df8f` |
| `memoryagentbench-eventqa-full-500-paired-v1.json` | `7623e79aae6c4136d6df028fc72f5ac0e5d46e0cf987c528cca88fa46d6a3a84` |
