# OmniMemEval LoCoMo 交叉编码器重排配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14），Linux、Python 3.12.13。

- best-memory `acebf062665fd362700ad548e506e205b0ac4843`；OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。数据 SHA256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`，冻结面板 SHA256 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。
- Runner SHA256 `08073ff494e14bf76b096e51841da1d1175ba6e5b46eefb8db784498bbdd8081`，E5 清单 SHA256 `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091`，BGE 重排器清单 SHA256 `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d`。
- 重新执行 `hybrid` 与 `hybrid-rerank`。两臂共用官方回答和判分函数、qwen38_27b_junlian_tp4、8192 token 原生思考回答、512 token 非思考判分、48,000 字符预算、limit=160 及 concurrency=1。
- 原始回执 `$HOME/best-memory-eval/receipts/omni-locomo-rerank-dev-v3.json`，SHA256 `ea84712bb0573b4011d0541bbfaa7433e3d78f1b94e2eef80f6182d62f64ba21`。

## 同环境配对

120 道尝试题中，119 道共同有效，1 道无效。

| 官方题类 | 共同有效 | 混合召回 | 混合 + 重排 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 119 | 104/119 (87.39%) | 105/119 (88.24%) | 5/4 |
| 1 | 24 | 20/24 | 20/24 | 2/2 |
| 2 | 25 | 22/25 | 22/25 | 1/1 |
| 3 | 10 | 8/10 | 9/10 | 1/0 |
| 4 | 60 | 54/60 | 54/60 | 1/1 |

配对差值 +0.84 pp，双侧精确 McNemar p=1.0000。

## 开发集证据覆盖

| 指标 | 混合召回 | 混合 + 重排 |
| --- | ---: | ---: |
| 至少一条标注证据 | 112/119 | 112/119 |
| 全部标注证据 | 95/119 | 98/119 |
| 标注证据条目覆盖 | 146/177 | 154/177 |
| 正确且证据完整 | 86 | 91 |
| 错误且证据完整 | 9 | 7 |
| 错误且证据不完整 | 6 | 7 |

开发集重排后的证据完整性增加，官方问答正确数只增加一题。尚未证明跨历史稳定收益或达到公开 SOTA。重排保持可选插件，邻近证据召回作为独立开发轮次运行，最终候选冻结后进行独立留出评估。

按 [统一评估协议](omni-protocol.md) 使用 `--baseline hybrid --candidate hybrid-rerank --reranker-dir "$B/models/bge-reranker-base" --concurrency 1` 与独立输出路径可以复现。

冻结候选的独立复验共 118 道有效配对，见 [留出报告](omni-locomo-rerank-holdout-v3-report.md)。

## 推荐装配的前 64 条重排

2026 年 12 月 16 日在 14 服务器，用 `93e2d0792b2011e741b7bb23e49316630d55b007` 从 8 份完整开发历史重建 120 题的推荐装配。两臂共用全文、E5、RRF、48,000 字符及 160 条上限。候选只用同一个 BGE 交叉编码器重排初排前 64 条。两侧每题去重后的来源集合相同，120 题的交付顺序均发生变化。对照正文的 120 个摘要与冻结推荐版回执一致。

| LoCoMo 开发配对 | 推荐版 | 前 64 条重排 |
| --- | ---: | ---: |
| 完整交付可定位标注消息 | 144/180 | 144/180 |
| 完整交付全部可定位标注的题 | 94/120 | 94/120 |
| 展示字符数中位数 | 29,716 | 29,716 |
| 展示会话数中位数 | 29 | 29 |

另有 1 条标注无法在历史中定位。逐题的完整标注命中数 120 对全部相同。只改变排序的效应仍需要原生答题验证，当前没有覆盖收益。全过程复用 4,845 段正文向量，墙钟 791.759 秒，无答题或裁判调用。独立核对从完整历史重建了 240 份交付正文、精确区间及覆盖计数。不修改推荐配置。本轮为已有开发面板的离线比较，不能与本页早期 320 条重排的原生分数直接合并。

在 14 上使用以下检出和原件。验证只读归档，不启动在线模型。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/dialogue-bge64-replay-5BH62P1W"
V="$B/receipts/dialogue-session-allocation-w68MQlSM"
cd "$B/receipts/contextual-ranker-93e2d07-TqlEZR2p/checkout"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$V/verify.py" "$B" "$R" locomo | cmp - "$R/locomo.audit.json"
```

| 原件 | SHA-256 |
| --- | --- |
| `$R/replay.py` | `93c6740a183db9a7ae81d61cce133cf897f3e83e0efbb896f5b6d6ff553e0e88` |
| `$R/locomo.json` | `a1e5026f3f91e57ae0f5bb288c9935eda655d6f640e31ccf0371bd73f0db36f2` |
| `$V/verify.py` | `a8ee0810abd494e6ca7c8d05841dc2da064ea6823adcbecb8b4d09e711a79e52` |
| `$R/locomo.audit.json` | `78857d17282c16e2e84d3f4cf1fd09a7d79ab834a4eb9ec9837cea99f7e33904` |
