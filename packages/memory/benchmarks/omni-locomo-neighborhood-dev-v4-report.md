# OmniMemEval LoCoMo 邻近证据召回配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14）。沿用统一开发面板、原始数据、E5、官方回答及评分函数，与 `hybrid` 配对比较 `hybrid-neighborhood`。

- best-memory `651f11d0e6665781c24a4d5b25edab0b0aedc182`；runner SHA256 `d0a893a59e61399d76767d43a1d65d04db716902c3ec35da0a24fffc85d6b245`。
- 数据 SHA256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`，冻结面板 SHA256 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。两臂 48,000 字符预算、limit=160，concurrency=1。
- 回执 `$HOME/best-memory-eval/receipts/omni-locomo-neighborhood-dev-v4.json`，SHA256 `88438362be47ade8f510ac0a4d0d73b6b6bd6ff0da161dd874b930fa28cbb046`。

120 道尝试题，117 道共同有效，3 道无效。

| 官方题类 | 有效 | Hybrid | Hybrid-neighborhood | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 117 | 104/117 (88.89%) | 103/117 (88.03%) | 2/3 |
| 1 | 24 | 20/24 | 21/24 | 1/0 |
| 2 | 24 | 21/24 | 20/24 | 0/1 |
| 3 | 9 | 8/9 | 7/9 | 0/1 |
| 4 | 60 | 55/60 | 55/60 | 1/1 |

配对差值 -0.85 pp，双侧精确 McNemar p=1.0000。标注证据全部覆盖从 94/117 增加至 99/117，证据条目覆盖从 142/172 增加至 147/172，但准确率未改善。

四轮开发实验后，选择 [交叉编码器重排](omni-locomo-rerank-dev-v3-report.md) 的固定配置进行互斥完整历史留出。使用冻结提交 `acebf062665fd362700ad548e506e205b0ac4843`、`--baseline hybrid --candidate hybrid-rerank --split holdout` 与原协议参数，留出结果使用独立回执。邻近策略保留可选，以免将同一批开发数据反复用于调整配置。
