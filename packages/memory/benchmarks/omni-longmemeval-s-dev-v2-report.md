# OmniMemEval LongMemEval-S 混合召回开发评估

2026-12-12 在 192.168.110.14（T440-14，Linux，Python 3.12.13）完成。两臂使用同一 OmniMemEval 官方回答和裁判函数、qwen38_27b_junlian_tp4、48,000 字符预算和 160 条证据上限。回答启用原生思考，上限 8192 token，裁判关闭思考，上限 512 token。

- best-memory `0cecc750052a44f1a91cf61b7a885324fa44b699`，OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。runner SHA256 `d0a893a59e61399d76767d43a1d65d04db716902c3ec35da0a24fffc85d6b245`。
- 数据 SHA256 `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442`，面板 SHA256 `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce`，E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`。
- 回执 `$HOME/best-memory-eval/receipts/omni-longmemeval-s-dev-v2.json`，SHA256 `e01e388fc47c695aa05ea7638752cd1969548ae7b44ff1e77edde593c8308cc5`。

| 官方题类 | 共同有效 | 全文召回 | 混合召回 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 119 | 105/119（88.24%） | 109/119（91.60%） | 7/3 |
| knowledge-update | 21 | 18/21 | 18/21 | 1/1 |
| multi-session | 24 | 18/24 | 21/24 | 3/0 |
| single-session-assistant | 19 | 19/19 | 18/19 | 0/1 |
| single-session-preference | 10 | 9/10 | 8/10 | 0/1 |
| single-session-user | 13 | 13/13 | 13/13 | 0/0 |
| temporal-reasoning | 32 | 28/32 | 31/32 | 3/0 |

已核验完整开发面板的 120 道题，与冻结留出的历史身份互斥。共同有效 119 道，配对差值 +3.36 个百分点，双侧精确 McNemar p=0.3438。

官方来源诊断按会话 ID 统计。全文召回覆盖 206/212 条标注会话，115/119 道题覆盖全部标注会话。混合召回覆盖 212/212 条标注会话，仍有 10 道答错。会话级覆盖无法确定具体原话已经进入回答上下文。候选选择使用开发结果，留出及 Maasv 同题对照分别验证。 [统一评估协议](omni-protocol.md) · [公开参照](sota-reference.md#omnimemeval-对话)
