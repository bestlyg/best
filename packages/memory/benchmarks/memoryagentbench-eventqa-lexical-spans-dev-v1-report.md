# MemoryAgentBench EventQA 64K 词法与向量联合定位

2026-12-12 在 `192.168.110.14` 完成。两臂使用同一冻结开发面板、官方 4096 token 分块、Qwen3.8 27B、temperature=0、关闭思考、40 token 输出上限、48,000 字符证据预算、最多 10 个来源及官方 `substring_exact_match` 判分。

候选 `hybrid-lexical-spans` 使用 BM25 定位词法命中，并与向量通道的区间交错融合。两类区间的窗口均为 800 字符、重叠 160 字符，各通道每来源最多提供三个命中。候选复用之前的覆盖选择器及同一原文内最多 1,024 字符的前后上下文。

| 开发历史 | 共同有效 | 原生 BM25 | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 118/120（98.33%） | 116/120（96.67%） | 1 / 3 |
| `7e4f8ba209` | 36 | 36/36 | 35/36 | 0 / 1 |
| `153a2cce98` | 42 | 40/42 | 40/42 | 1 / 1 |
| `ec65b7cb50` | 42 | 42/42 | 41/42 | 0 / 1 |

对原生 BM25 的配对差值为 −1.67 个百分点，双侧精确 McNemar `p=0.625`。两轮 BM25 的逐题判分一致。候选本轮平均呈现 9.40 个来源、45,620 字符，上轮只用向量区间时为 9.64 个来源、46,348 字符，答对数为 115/120。本轮候选保留在开发阶段，独立历史继续封存。 [上轮区间覆盖报告](memoryagentbench-eventqa-span-coverage-dev-v1-report.md)

## 复现

以 [官方 EventQA 协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照) 为入口，冻结提交 `a1036be22d5f31fd1f8e0dc359cb271e52a9296a`，指定 `--candidate hybrid-lexical-spans --split dev`，使用独立回执路径。

| 回执或执行组件 | SHA-256 |
| --- | --- |
| `memoryagentbench-eventqa-panels-v1.json` | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` |
| `memoryagentbench-eventqa-lexical-spans-dev-v1.json` | `e5bddbfa0d6679a035b70690fb7fa40662b99acc1f6d68d09ee5c4198cb9d1d8` |
| 官方任务适配器 | `6a01366aea914f9e19fae8022637814e8972fa6c70f5c318269eec2a73bb9f9d` |
| 共用召回装配 | `7ab08a44032d99bdb93ddb7320879b6c99da4f771a3700800ec6801a0e4a97ac` |
