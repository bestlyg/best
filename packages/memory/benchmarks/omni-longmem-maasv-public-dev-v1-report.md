# LongMemEval-S 与 Maasv 公开上下文的开发配对

2026-12-12 在 `192.168.110.14` 完成。BestMemory `hybrid` 执行实时索引和混合召回，最多提供 160 条证据。参照使用 Maasv v0.4.48 在榜单发布的逐题 `search_context`，并保留原有内容和顺序。两臂均使用 OmniMemEval 官方回答与裁判函数、`qwen38_27b_junlian_tp4` 和 60,000 字符预算。回答启用思考，预算 8,192 token，裁判关闭思考，预算 512 token。

| 官方题类 | 共同有效 | Maasv 公开上下文 | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 119 | 109/119（91.60%） | 111/119（93.28%） | 6 / 4 |
| knowledge-update | 21 | 20/21 | 19/21 | 0 / 1 |
| multi-session | 24 | 21/24 | 21/24 | 1 / 1 |
| single-session-assistant | 19 | 19/19 | 18/19 | 0 / 1 |
| single-session-preference | 10 | 9/10 | 9/10 | 1 / 1 |
| single-session-user | 13 | 13/13 | 13/13 | 0 / 0 |
| temporal-reasoning | 32 | 27/32 | 31/32 | 4 / 0 |

120 道开发题中，Maasv 回放臂有一次 `ValueError`，该题从共同分母排除。候选的配对差值为 +1.68 个百分点，双侧精确 McNemar `p=0.7539`。核验了原始发布归档中 500 道题的身份、问题和顺序，以及回执中 120 道开发题的双臂身份和 119 条有效参照上下文指纹。另 120 道题的题目 ID 与开发集无重叠。[v1 对照](omni-longmem-maasv-public-holdout-v1-report.md)发现其中 45 道与开发集存在证据会话交叉。

这轮衡量统一回答模型和裁判下的记忆上下文效果。Maasv 的公开榜单结果 456/500 来自另一套回答及裁判模型，检索上下文回放也省略了 Maasv 的实时索引和召回。 [发布归档](https://github.com/maasv-ai/omnimemeval-results/releases/tag/lme-20261101-r2) · [公开参照](sota-reference.md#omnimemeval-对话)

## 复现

按 [公开上下文回放协议](omni-protocol.md#公开高分产品检索上下文回放)，运行 BestMemory `cdc1cc2d25ffeef53f99612ec65679441ed1b157`、OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`，传入 `--kind longmemeval-s --split dev --baseline maasv-public --candidate hybrid --budget 60000 --limit 160 --concurrency 2`。留出使用相同参数、独立输出及 `--split holdout`。

| 回执或复现资产 | SHA-256 |
| --- | --- |
| `omni-longmem-maasv-public-dev-v1.json` | `be5da479a44ac33c5996f49c6f93e48c157902c6ac3dd187577ad44a7cfa1657` |
| `omni-longmem-maasv-public-dev-v1.log` | `3c33c3909f24a3d72dfe916f787b4396039a1a4e34d35e3ddca838fa7d6f6645` |
| `omni-longmemeval-s-panels-v1.json` | `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce` |
| 官方 `longmemeval_s_cleaned.json` | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` |
| Maasv 发布归档 | `a8de7cd36dba930f2dc6518ab0dc7d17f6d1ca569b497c55eba5a1fab030417e` |
| 评估运行器 `omni_dialogue.py` | `a0e41d11f5587855fdbc15f907571939fffeadd60e525289d10dd41315c53694` |
| 发布上下文适配器 `published_contexts.py` | `b90d5025faa39944fc9ac7da5156b508340213a30abecddb6edb9dc2efeabee9` |
| E5 嵌入模型清单 | `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091` |
