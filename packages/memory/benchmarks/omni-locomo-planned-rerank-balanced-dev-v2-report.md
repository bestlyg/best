# LoCoMo 补查与单轮重排的平衡复测

开发面板 120 题均已尝试，115 对共同有效，来自 8 份历史。单轮重排答对 101 题，补查重排答对 103 题，差值 +1.74 个百分点。候选独胜 4 题、独负 2 题，双侧精确 McNemar p=0.6875。维持默认策略。5 对未取得两份有效判分，原始错误保留。该轮与[首次开发对照](omni-locomo-planned-rerank-dev-v1-report.md)重复使用题单，不能合并为独立样本。

| 指标 | hybrid-rerank | hybrid-planned-rerank |
| --- | ---: | ---: |
| 全部尝试中先执行 | 60 | 60 |
| 有效配对中先执行 | 59 | 56 |
| 有效题命中至少一条标注消息 | 108 | 109 |
| 有效题命中全部标注消息 | 94 | 96 |
| 标注消息全部命中后仍答错 | 7 | 7 |
| 召回中位耗时，毫秒 | 19661.92 | 21080.61 |
| 上下文字符数中位数 | 27709 | 27533 |

补查实际执行第二轮 82 次。上下文不同的 82 对中候选独胜 3 题、独负 1 题。上下文相同的 33 对中各自独胜 1 题，说明答题和裁判环节也可能引入差异。两侧均覆盖 166 条标注中的 143 条。消息入选不能保证模型使用了所需信息。同一历史内的问题存在相关性，不能由这组数据断言跨历史领先。

## 复核

14 服务器固定 BestMemory `6742f7e130a956d71e46e9bbc3523ee0f789f84e`、OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。使用 [OmniMemEval 开发协议](omni-protocol.md#2026-12-12-补查与搜索开发协议)，balanced-by-history-v2，模型 qwen38_27b_junlian_tp4，并发 1，预算 48000 字符、160 条，作答 8192、裁判 512。

| 文件 | SHA-256 |
| --- | --- |
| benchmarks/omni_dialogue.py | `2360b8a3266a610ff77156f43a7fbb47bb866a5f761ffaee8aba0d288971706c` |
| receipts/omni-locomo-panels-v1.json | `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03` |
| receipts/omni-locomo-planned-rerank-balanced-dev-v2.json | `05cf92ec34392e843aa9c56c581e158926839d24e49fdd4b646412c0f21c3722` |

在原检出目录执行。审计脚本来自 `557e44420e`。已核验面板、两臂顺序和全部 230 份有效上下文的区间、长度与指纹。配对统计使用保存的 OmniMemEval 判分，未重新调用裁判。

```bash
B="$HOME/best-memory-eval"
export PYTHONPATH=src:benchmarks
AUDIT="$B/checkouts/evolution-557e44420e"
R="$B/receipts/omni-locomo-planned-rerank-balanced-dev-v2.json"
P="$B/receipts/omni-locomo-panels-v1.json"
O="$B/upstream/OmniMemEval-ff13e4a5"
py="$B/omni-venv/bin/python"
"$py" -P "$AUDIT/benchmarks/replay_omni_contexts.py" --receipt "$R" --panels "$P" --dataset "$O/data/locomo/locomo10.json" --omni "$O"
"$py" -P "$AUDIT/benchmarks/paired_round_report.py" "$R" --panels "$P" --baseline hybrid-rerank --candidate hybrid-planned-rerank
"$py" -P "$AUDIT/benchmarks/omni_evidence_diagnostics.py" --receipt "$R" --dataset "$O/data/locomo/locomo10.json"
```
