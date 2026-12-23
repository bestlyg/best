# LongMemEval-S 查询扩展开发评估

2026-12-12 在 192.168.110.14（T440-14，Linux，Python 3.12.13）完成。混合召回和查询扩展共用 E5、48,000 字符与 160 条证据上限，以及 OmniMemEval 原生回答与评分。回答和裁判均使用 `qwen38_27b_junlian_tp4`，分别为开启思考的 8192 token 和关闭思考的 512 token。查询扩展按需生成最多四条补充检索表达。

- best-memory `864ad5ee90524846649b12ab57bb70e663a17653`，OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`，runner SHA256 `b11c881e054e5df7026b6718f4b95425d18526e495f4be8433361ebce7bd81bd`。
- 数据 SHA256 `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442`，面板 SHA256 `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce`，E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`。
- 回执 `$HOME/best-memory-eval/receipts/omni-longmem-query-expanded-dev-v1.json`，SHA256 `b49e227ba5893b567d006aaf092ef8aef675250119c6db7888bacd4856d4a3c1`。

核验了 120 道题与冻结开发面板的顺序一致，且历史身份与留出面板互斥。混合召回全部取得有效评分，查询扩展有 2 道缺少有效评分，共同分母为 118。

| 官方题类 | 共同有效 | 混合召回 | 查询扩展 | 查询扩展独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 118 | 109/118（92.37%） | 109/118（92.37%） | 2/2 |
| knowledge-update | 21 | 19/21 | 19/21 | 0/0 |
| multi-session | 25 | 21/25 | 21/25 | 1/1 |
| single-session-assistant | 19 | 18/19 | 18/19 | 0/0 |
| single-session-preference | 10 | 9/10 | 9/10 | 1/1 |
| single-session-user | 13 | 13/13 | 13/13 | 0/0 |
| temporal-reasoning | 30 | 29/30 | 29/30 | 0/0 |

准确率差值为 0.00 个百分点，双侧精确 McNemar p=1.0000。共同有效题的召回耗时中位数为混合召回 0.219 秒、查询扩展 1.317 秒。LongMemEval-S 与 Maasv 的独立留出轮沿用已冻结的混合召回。 [统一评估协议](omni-protocol.md)

两臂在 118 道共同有效题中均覆盖了全部 210 条官方标注会话。每臂仍各有 9 道题答错。该出处标注的粒度是会话，无法确定回答实际看到了同一会话中的哪些关键原话。
