# OmniMemEval LoCoMo 独立留出及 cachly 公开上下文回放

2026-12-12 在 `192.168.110.14` 完成。从两份独立对话冻结 120 道题，全部取得两臂有效判分。开发的八份对话与留出的两份对话互斥。两臂共用 Qwen3.8 27B、官方 OmniMemEval 回答和裁判函数、48,000 字符预算。回答使用原生思考，输出预算 8,192 token，裁判关闭思考，预算 512 token。

| 官方题类 | 共同有效 | cachly 公开上下文 | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 108/120（90.00%） | 109/120（90.83%） | 4 / 3 |
| 1 | 17 | 14 | 14 | 1 / 1 |
| 2 | 25 | 23 | 25 | 2 / 0 |
| 3 | 4 | 2 | 3 | 1 / 0 |
| 4 | 74 | 69 | 67 | 0 / 2 |

同环境配对差值为 +0.83 个百分点，逐题精确 McNemar `p=1.0`。回放沿用 cachly 发布的原始检索上下文与顺序，由当前相同模型重答和重判。BestMemory 则执行实时索引、召回和交叉编码器重排。该留出的推断范围是这两份对话和同环境回放，公开榜单的 90.71% 来自 1,540 道题及另一套回答和裁判模型。 [公开结果说明](sota-reference.md#omnimemeval-对话)

## 复现

按 [公开上下文回放协议](omni-protocol.md#公开高分产品检索上下文回放)，运行 BestMemory `87202b11e1f913c8e8093bf5deb4a08720c29570`，OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`，`--split holdout --baseline cachly-public --candidate hybrid-rerank --budget 48000 --limit 160 --concurrency 1`。

| 回执或复现资产 | SHA-256 |
| --- | --- |
| `omni-locomo-cachly-public-holdout-v1.json` | `c4b12eac5cf429206813e67156b6c0ec6c97a240fb96fa9278807c7d080026a4` |
| `omni-locomo-panels-v1.json` | `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03` |
| LoCoMo 原始数据 | `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` |
| cachly 发布归档 | `fae88340204ed2a2986252d27bc2f4875b310b4bd05248cce44b695f74cf5045` |
| 评估运行入口 | `b3e4335d22d62b2fb681d52f59e5e17a52b3f6e219b7371c280abd0d2c89bcc0` |
| E5 嵌入模型清单 | `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091` |
| BGE 交叉编码器清单 | `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d` |
