# LongMemEval-S 证据会话隔离复验与规划开发对照

两轮在 14 服务器运行，模型为 `qwen38_27b_junlian_tp4`，使用 OmniMemEval。两轮的题单、候选、字符预算和先行分配不同，不能合并。

## 全部合格题复验 v4

[冻结协议](omni-protocol.md#longmemeval-s-全部合格题复验-v4)使用 `a11b6946fb67333a5874662fe4a7312d8ae85d89`。与开发集按可见角色和正文双向排除标注证据会话，可能共享背景。前 100 题和 v3 同序，其中 98 对有效。另 10 题全部有效。双方各先行 55 次，覆盖 110 题。108 对共同有效，每对对应一个历史标识。

| 方法 | 正确数 | 召回中位数 | 交付字符中位数 | 答题与判分中位数 |
| --- | ---: | ---: | ---: | ---: |
| Maasv 发布上下文 | 102/108 | 未执行在线召回 | 16020 | 12.69 秒 |
| BestMemory hybrid | 96/108 | 167.52 毫秒 | 59985.5 | 15.97 秒 |

候选独胜 0，独负 6，落后 5.56 个百分点，逐题双侧精确 McNemar p = 0.03125。两边使用相同的答题和判分设置。上限为 60000 字符，实际交付长度相差很大。比较范围仅为公开上下文和本地检索形成的答题输入，不能比较两套在线服务的速度。

一次 BestMemory 答题超时，另一题双方均达到生成长度上限且无正文。这两题保留失败记录，未计入共同有效分母。使用[离线上下文核对](omni-protocol.md#离线核对对话上下文)，替换为 v4 路径，216 份上下文的长度与 SHA-256 全部一致。该版本未保存完整裁判交换记录，无法独立重放判分。此轮不用于调整召回策略。

## 规划开发轮

冻结提交 `74ec3ff6eb002098c85cc5e855fc29e48b2956ee`，最多 48000 字符。120 题中候选侧 1 次 ValueError，共同有效 119 对。普通重排答对 108 题，规划后重排答对 109 题，候选独胜 5、独负 4，双侧精确 McNemar p = 1。召回中位数分别为 84.25 秒和 89.67 秒。规划侧先执行 118 次，普通重排先执行 2 次。有 33 对的上下文指纹相同，其中 2 对判分不同，不据此更改默认策略。

旧回执仅保存引用和上下文指纹，缺少原文区间。按冻结运行器用完整消息尝试重建，普通重排 109/119 份匹配，规划重排 113/119 份匹配。其余 16 份无法用完整消息复原。该轮仅作历史开发记录。

## 复核文件

下表文件均在 14 的 `$HOME/best-memory-eval/receipts`。运行 `benchmarks/paired_round_report.py`，传入回执、`--panels` 和下表的方法名。v4 上下文核验使用 `bd823811503e2de978c01c3ccee5a7c66fd4b354` 的脚本，脚本 SHA-256 为 `d4b2cfd6507ad58ec7d1c2d060aea96c4b742d33d018a309723d1a0e3ab0051c`。

| 文件 | 方法或用途 | SHA-256 |
| --- | --- | --- |
| omni-longmemeval-s-full-reserve-v4.json | v4 题单 | `4b7d151b72812fca4705f5927b35e4eda8ff7cc925f449b8c7173b1da5d63fd3` |
| omni-longmem-maasv-full-reserve-holdout-v4.json | maasv-public / hybrid | `ed4669c9ea832bde14379579d919a89e4aa017db1b7bafdd4ddb9a634d70925e` |
| omni-longmemeval-s-panels-v1.json | 开发题单 | `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce` |
| omni-longmemeval-s-planned-rerank-dev-v1.json | hybrid-rerank / hybrid-planned-rerank | `207b427e0e31ec64ae3315facdc5a284a66c270a1e4ef79859e6858ae9d3c562` |
