# OmniMemEval LoCoMo 交叉编码器重排留出评估

2026-12-12 在 192.168.110.14（T440-14，Linux，Python 3.12.13）完成。两臂使用同一 OmniMemEval 官方回答和裁判函数、qwen38_27b_junlian_tp4、48,000 字符预算和 160 条证据上限。回答启用原生思考，上限 8192 token，裁判关闭思考，上限 512 token。

- best-memory `acebf062665fd362700ad548e506e205b0ac4843`，OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。runner SHA256 `08073ff494e14bf76b096e51841da1d1175ba6e5b46eefb8db784498bbdd8081`。
- 数据 SHA256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`，冻结面板 SHA256 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`，BGE 清单 SHA256 `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d`。
- 原始回执 `$HOME/best-memory-eval/receipts/omni-locomo-rerank-holdout-v3.json`，SHA256 `0cc1e7e55765e2cd545dde9323179d82fce5e234747b56866d6cfd293f44ef1f`。

回执完整覆盖冻结留出的 120 道题，来自 `conv-30` 和 `conv-41`，两条对话均未纳入开发面板。已核验开发与留出运行配置只在 `split` 字段不同。 [开发轮次](omni-locomo-rerank-dev-v3-report.md)

| 官方题类 | 共同有效 | 混合召回 | 混合召回 + 重排 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 118 | 104/118（88.14%） | 110/118（93.22%） | 9/3 |
| 1 | 17 | 12/17 | 15/17 | 3/0 |
| 2 | 24 | 23/24 | 23/24 | 1/1 |
| 3 | 4 | 3/4 | 4/4 | 1/0 |
| 4 | 73 | 66/73 | 68/73 | 4/2 |

120 道尝试题中有 2 道无效。有效配对差值 +5.08 个百分点，双侧精确 McNemar p=0.1460。当前结果衡量两条冻结对话上的重排增益。公开 cachly 成绩覆盖 1,540 道题，生成及评分模型也不同，同题同模型对照尚未完成。 [公开参考](sota-reference.md#omnimemeval-对话)

复现时使用上述冻结提交，在开发命令上增加 `--split holdout`，使用独立回执路径。 [统一评估协议](omni-protocol.md)
