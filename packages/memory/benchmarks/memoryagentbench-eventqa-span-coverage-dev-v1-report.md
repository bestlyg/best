# MemoryAgentBench EventQA 64K 区间覆盖开发评估

2026-12-12 在 `192.168.110.14` 完成，使用此前冻结的 3 份 EventQA 64K 开发历史和 120 道题。两臂共用官方 4096 token 分块、Qwen3.8 27B、temperature=0、关闭思考、40 token 生成上限、48,000 字符证据预算、最多 10 个来源及原生答题模板和 `substring_exact_match` 判分。

候选 `hybrid-span-coverage` 每个来源召回最多三个区间。核心在同一授权原文内提供每侧最多 1,024 字符的上下文，覆盖选择器先分配不同来源的主命中。参考臂使用原生 BM25 排名和完整原始分块。

| 开发历史 | 共同有效 | 原生 BM25 | 区间覆盖 | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 118/120（98.33%） | 115/120（95.83%） | 1 / 4 |
| 1 | 36 | 36/36 | 35/36 | 0 / 1 |
| 2 | 42 | 40/42 | 40/42 | 1 / 1 |
| 3 | 42 | 42/42 | 40/42 | 0 / 2 |

配对差值为 −2.50 个百分点，逐题双侧精确 McNemar `p=0.3750`。候选每题平均呈现 9.64 个来源、46,348 字符。BM25 平均呈现 2 个完整分块、34,683 字符。来源覆盖量增加，这轮官方答对数低于参照。EventQA 64K 的独立历史继续保留给后续冻结候选。

## 复现

冻结提交 `3b45bdc442bce91b80931bc6a52f91e1a0885b4c`，runner SHA-256 `1fd8db298e980ca841d8efcdae283b730b643879f3c9b6f0d94dd2f43629ddd7`。使用 [原生 EventQA 评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照)，传入 `--split dev --candidate hybrid-span-coverage` 和独立回执。

| 14 服务器 `$HOME/best-memory-eval/receipts/` 下的文件 | SHA-256 |
| --- | --- |
| `memoryagentbench-eventqa-panels-v1.json` | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` |
| `memoryagentbench-eventqa-span-coverage-dev-v1.json` | `7a17779a123c5b3197510fbababc62a2d52fac449ef909ab483d0f086061f089` |
