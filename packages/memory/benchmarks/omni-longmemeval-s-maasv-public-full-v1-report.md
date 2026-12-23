# LongMemEval-S 官方 500 题研究复测

**共同有效的 490 对中，BestMemory 答对 456 题（93.06%），Maasv 公开上下文答对 457 题（93.27%）。** 两边仅差 1 题。10 对缺少共同判分，按全部 500 题计算，缺失结果足以改变领先方向。现有证据无法确认哪一方稳定领先。

本轮于 2026-12-13 在 14 服务器完成，使用 [f1b049a](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/f1b049a45a170b3f52ed2c50d6a4c415f12a160b) 的研究配置。题集含已使用的开发和留出样本，按公开集复测归档。[产品 v1](product-baseline.md#longmemeval-s-同环境内部对照)使用另一版本、48,000 字符和全文对照。公开榜的 [Maasv 91.20%](sota-reference.md) 采用其他回答和裁判模型。三者的分数不能直接作差，也不能据此晋升 SDK 配置或宣称 SOTA。

## 同题结果

官方顺序共尝试 500 题，两方各先答 250 题，无整对补跑。以下只统计两侧均有原生布尔判分的题。两侧在这 490 道题交付的上下文摘要均不同。双方都对 445 题，都错 22 题。BestMemory 独胜 11 题、独负 12 题。题型只用于结算后的说明，不参与策略选择。

| 官方分组 | 共同有效 | BestMemory 正确 | Maasv 正确 | BestMemory 独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| knowledge-update | 78 | 74 | 75 | 0 / 1 |
| multi-session | 130 | 110 | 116 | 3 / 9 |
| single-session-assistant | 56 | 56 | 56 | 0 / 0 |
| single-session-preference | 30 | 26 | 27 | 1 / 2 |
| single-session-user | 70 | 70 | 70 | 0 / 0 |
| temporal-reasoning | 126 | 120 | 113 | 7 / 0 |
| 合计 | 490 | 456 | 457 | 11 / 12 |

**历史重合。** 准确率差按 BestMemory 减 Maasv 计算，为 −0.20 个百分点。逐题双侧精确 McNemar p = 1。按 490 个历史编号有放回重抽 10,000 次，差值的描述性 95% 区间为 [−2.24, +1.63] 个百分点。进一步对每个会话依序保留所有非空消息的角色与原文，忽略标注及会话编号。490 份完整会话序列各不相同，但以共享任一完整会话为连边，所有题连成一组，无法估计跨独立组区间。这并不意味着每两题都共享背景。

**缺失判分。** 3 题两侧都失败，5 题只有 BestMemory 失败，2 题只有 Maasv 失败。BestMemory 答题超时 5 次、生成长度耗尽且无正文 3 次，Maasv 对应为 1 次和 4 次。原生复核还原 1,000 份上下文和 987 个已知判分。保留单侧已知结果，两侧已知正确数分别为 457 和 459。穷举 13 个未知判分的 8,192 种取值，全部 500 题的正确数差可从 −7 到 +6，折合 [−1.40, +1.20] 个百分点。这个范围只表示缺失的影响，不填补成绩。

## 按原协议补跑失败配对

2026 年 12 月 16 日在 14 只重跑最初失败的 10 对，两臂均重新作答和判分。旧回执原件保留，490 个共同有效配对逐条校验一致，包括两侧均答错的记录。相同的提交、数据、完整历史、原生回答、评分、模型和预算恢复了 3 对。**补跑后 BestMemory 为 457/493（92.70%），Maasv 公开上下文为 458/493（92.90%）**。BestMemory 独胜 11 题、独负 12 题。参考区间按 493 份历史编号重抽为 [−2.03, +1.62] 个百分点，上文所述的共享背景仍限制独立性。

| 观察量 | 首轮 | 原协议补跑后 |
| --- | ---: | ---: |
| 共同有效 / 全部 | 490/500 | 493/500 |
| BestMemory 正确 | 456 | 457 |
| Maasv 正确 | 457 | 458 |
| 跨会话题，BestMemory / Maasv | 110/130、116/130 | 110/131、116/131 |
| 时间推理，BestMemory / Maasv | 120/126、113/126 | 121/128、114/128 |

重新核验 1,000 份原生上下文和 992 个已知判分。仍缺 7 对共同判分，BestMemory 有 6 个未知判分，Maasv 有 2 个，全部由答题耗尽长度后没有正文造成。保留可判分的单侧结果后，全部 500 题差值的缺失敏感度区间为 [−0.60, +1.00] 个百分点。此轮使用同一公开题集，独立留出状态沿用原纪录。

14 上的补跑回执在 `$B/receipts/omni-public-recovery-y9x1dRzH/longmemeval-s-recovery.json`。从下节环境将 `--receipt` 指向补跑回执，使用新输出目录。对话原生复核仍在原冻结检出执行。运行报告时使用 `3d8ff9b`，并将生成的新复核传给 `--omni-audit`。用 `verify_pair_recovery.py "$R" "$RECOVERY"` 核对保留、重试及恢复的计数，两个参数分别为首轮和补跑。独立复算目录为 `$B/receipts/longmemeval-public-recovery-review-gm0XW4Eu`。

| 补跑原件 | SHA-256 |
| --- | --- |
| 补跑回执 | `78a579acc862afd9fc1c62f82a920ae6c9958d5d6070798ab3f27ba0a2c92de5` |
| 保留与恢复审计 | `5497871e6fed62648da3238a639b2e4331e1f06d250a9a2aa8e3595c71dd5da4` |
| 原生复核 | `6c9aefac62785df31a7078cf25a7bc76c3245c9c9291df39fee85396da150828` |
| 配对汇总 | `4849c0ffdde0a21bdeb2c3ee596ff3f66773143605a9b10c8a5aefd7e33c23e4` |

## 运行条件与成本

两侧都用 OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e` 的原生回答和裁判，模型为 `qwen38_27b_junlian_tp4`。答题最多 8,192 token，开启思考。裁判最多 512 token，关闭思考。共同上限 60,000 字符，可容纳最长 56,992 字符的发布上下文。BestMemory 用 `hybrid`、E5 和 160 条证据上限，编码缓存按历史隔离。对照为 [Maasv 发布归档](https://github.com/maasv-ai/omnimemeval-results/releases/tag/lme-20261101-r2)的原始上下文，重新回答并判分。

| 指标 | BestMemory | Maasv 公开上下文 |
| --- | ---: | ---: |
| 500 题召回 p50 / p95 | 216.36 / 489.99 ms | 无在线检索计时 |
| 490 对交付字符中位数 | 59,985.5 | 15,923.5 |
| 490 对答题加判分耗时中位数 | 13.98 秒 | 11.00 秒 |
| 真实 API 请求量（含重试） | 未记录完整 | 未记录完整 |

Linux，Python 3.12.13，并发 2，种子 `best-memory-omni-v1`。北京时间 2026-12-12 20:21:28 启动，最后一次回执写入为 12 月 13 日 22:18:35，约 25 小时 57 分钟，含完整历史处理。判分数不能替代 API 请求数。相同预算下，两边实际交付字符数差异明显，不能据此比较检索服务的效率。

## 在 14 复算

按[全量复测协议](omni-protocol.md#官方题集全量复测)在冻结版本选 `K=longmemeval-s`。只需核对已完成的原件时，在当前仓库根目录执行以下命令。原生重放不调用模型，不会覆写回执。

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/omni-venv/bin/python"
R="$B/receipts/omni-longmemeval-s-maasv-public-full-v1.json"
P="$B/receipts/omni-longmemeval-s-official-full-v1.json"
OLD="$B/receipts/omni-longmemeval-s-verified-zAYpTcqJ"
OUT=$(mktemp -d)
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1
(cd "$B/checkouts/evolution-f1b049a45a" &&
 "$V" benchmarks/replay_omni_contexts.py --receipt "$R" --panels "$P" \
   --dataset "$B/data/longmemeval-official/longmemeval_s_cleaned.json" \
   --omni "$B/upstream/OmniMemEval-ff13e4a5" \
   --archive "$B/assets/omni-top-contexts/maasv-omnimemeval-lme-20261101-r2.tar.gz") > "$OUT/audit.json"
cmp "$OLD/audit.json" "$OUT/audit.json"
(cd "$B/checkouts/evolution-d46036955d" &&
 "$V" benchmarks/paired_round_report.py "$R" --baseline maasv-public --candidate hybrid \
   --panels "$P" --omni-audit "$OUT/audit.json" --output "$OUT/report.md")
cmp "$OLD/report.md" "$OUT/report.md"
sha256sum "$P" "$R" "$OUT/audit.json" "$OUT/report.md" "$OLD/visible-overlap.json"
```

| 原件 | SHA-256 |
| --- | --- |
| 题单 | `d130cae64e5518f755a6295694a946a82fedc2fceb5b51174a826e1e95b275c8` |
| S-cleaned 数据 | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` |
| Maasv 归档 | `a8de7cd36dba930f2dc6518ab0dc7d17f6d1ca569b497c55eba5a1fab030417e` |
| E5 清单 | `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091` |
| 原始回执 | `12a93488662cdd4d36d4f6eb1594f7ba310a17be344f1f1d6475627889d4a98a` |
| 原生复核 | `40b9325886e0b11cdb209a16d93c99cb494063cf208d4c3da0144227b9c44066` |
| 配对汇总 | `2336f171daaec1d2f43369eb8aac27f6197dc9c879398da5c0128d285d41048e` |
| 可见会话重合 | `045ddddd059d60eb668e8adfd7821eeb8be1fa4f83ea7f61f0c7ae1e18bc69f3` |
