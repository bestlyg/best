# OmniMemEval LoCoMo 顺序窗口配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14），Linux、Python 3.12.13。

- best-memory `2fc1839fb474ce0cfca8c44dc65101663360c37f`；OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。数据及开发、留出面板沿用第一轮，数据 SHA256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`，面板 SHA256 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。
- Runner SHA256 `08073ff494e14bf76b096e51841da1d1175ba6e5b46eefb8db784498bbdd8081`，E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`。
- 重新执行两臂，引擎配置 `hybrid` 与 `hybrid-window`，共享官方回答及判分函数、qwen38_27b_junlian_tp4、temperature=0、8192 token 原生思考回答、512 token 非思考判分、48,000 字符预算和 limit=160，concurrency=1。
- 原始回执 `$HOME/best-memory-eval/receipts/omni-locomo-window-dev-v2.json`，SHA256 `d2d0eb1a1f2957056675585d3fd1937a8c90baf29a5c142bb6af9ca1fc67bf5b`。

## 同环境配对

120 道尝试题中，116 道共同有效，4 道无效。

| 官方题类 | 有效 | 混合召回 | 混合 + 窗口 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 116 | 101/116 (87.07%) | 102/116 (87.93%) | 5/4 |
| 1 | 23 | 20/23 | 20/23 | 1/1 |
| 2 | 24 | 20/24 | 20/24 | 1/1 |
| 3 | 9 | 7/9 | 7/9 | 0/0 |
| 4 | 60 | 54/60 | 55/60 | 3/2 |

配对差值 +0.86 pp，精确双侧 McNemar p=1.0000。

## 开发集证据覆盖

| 指标 | 混合召回 | 混合 + 窗口 |
| --- | ---: | ---: |
| 至少一条标注证据 | 109/116 | 113/116 |
| 全部标注证据 | 93/116 | 96/116 |
| 标注证据条目覆盖 | 139/169 | 146/169 |
| 正确且证据完整 | 84 | 89 |
| 错误且证据完整 | 9 | 7 |
| 错误且证据不完整 | 6 | 7 |

标签仅用于离线诊断。窗口提升来源覆盖，但本轮准确率差值小，未证明稳定增益。原生 AgentMemoryBench LoCoMo 的该策略亦未超过完整历史参照。窗口保留为可选策略，后续继续独立的通用交叉编码器重排消融。独立留出仍未使用，公开 SOTA 尚未确认。

使用 [第一轮评估协议](omni-protocol.md) 的同一面板、模型、数据，增加 `--baseline hybrid --candidate hybrid-window --concurrency 1` 并改用本报告输出路径即可重现。
