# 固定选材，连续展示相邻原话

2026 年 12 月 15 日在 14 服务器执行。**连续展示改善了相邻原话的可读顺序，尚无跨场景原生得分增益。** 本轮均为开发实验。保留 `BestMemory.recommended` 默认配置。

[Python 用法](../docs/guides/retrieval.md#把已经选中的连续原话放在一起) · [改变选材的独立实验](rank-and-neighbors.md) · [开发档使用方式](evaluation-tiers.md#完整对话开发池和逐题证据变化)

## 要解决的问题

两条原话都入选时，阅读者可能先看到回复，或在问题与回复之间读到几十条其他会话的内容。现有 `--session-order` 只在各会话原来占用的位置内恢复顺序。按推荐版已选项模拟这种顺序，LoCoMo 的 5,637 个连续来源对中，295 对按原序紧邻。LongMemEval-S 的 1,846 对中有 599 对。这个模拟只检查原始位置，不是一次模型问答。

在 `7e5e56a` 上只改变交付顺序，复用原来的全文、向量、RRF 与预算组装器。宿主使用 `session.compose` 的 `group_adjacent=True`。每个连续段用该段最靠前的原始名次参加排列，段内恢复来源顺序。不同空间、连接、会话或缺失序号不能跨越。可靠位置缺失或重复时不合并该会话。位置计费超限则沿用原序。该实验没有使用 `neighbor.compose`、角色保护或工具配对。

## 对话证据复核

`b913931` 的离线比较器从原始对话头部开始扫描，用未入选的消息和会话边界切段，独立重建期望的完整交付序列。核对每题引用、区间、选材摘要和渲染正文。全部 240 次请求的变化都符合预期，入选证据和区间完全不变。只在选材和交付完成后检查标注，不向 SDK 提供任何标注或评估信息。

| 面板 | 问题 / 完整历史 | 原序紧邻的消息对 | 原来倒序的消息对 | 完整标注消息 | 证据齐全 | 推荐 → 连续 p50 / p95 毫秒 | 墙钟秒 |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| LoCoMo | 120 / 8 | 40 → 5,637 / 5,637 | 2,782 | 142 / 178 | 93 / 119 | 137.5 / 203.0 → 142.9 / 208.3 | 44.651 + 45.831 |
| LongMemEval-S | 120 / 120 | 105 → 1,846 / 1,846 | 858 | 211 / 218 | 112 / 118 | 194.9 / 276.3 → 183.5 / 254.3 | 124.069 + 118.784 |

消息对以每次请求计数，要求两个已选来源属于同一会话且原始序号相差 1。LoCoMo 有 1 题标注无法定位，LongMemEval-S 有 2 题无消息标注。两侧完整标注覆盖和题级完整率逐题相同，按历史重抽的差值区间都为 [0, 0]。调序无法恢复未选中的原文。LongMemEval-S 热回放两侧共 242.853 秒，超过 L1 目标，完整开发池只用于扩大验证。

## 三条真实工具历史

按原顺序重放 AgentMemoryBench 的三条完整开发序列。用推荐版核对每次原始注入，再将刚完成的可见轨迹传入两个 SDK。所有 421 次请求的引用增删均为零，实际费用与条数均未超出预算。下表仅统计原始两侧都有原生判分的 416 次。每项只有一条有状态序列，组间区间不可估计。

| 面板 | 有效 / 尝试 | 调序请求 | 完整工具对 | 其中倒序 | 仅返回 / 仅调用 | 推荐 → 连续 p50 / p95 毫秒 | 墙钟秒 |
| --- | --- | ---: | ---: | --- | --- | --- | ---: |
| DB | 148 / 151 | 147 | 1,169 | 425 → 0 | 1,953 / 2,779 | 174.2 / 351.4 → 186.0 / 330.0 | 65.901 |
| OS | 148 / 150 | 128 | 1,051 | 305 → 0 | 520 / 1,754 | 187.7 / 314.8 → 198.6 / 302.9 | 63.085 |
| ALFWorld | 120 / 120 | 15 | 107 | 107 → 0 | 3,374 / 11 | 419.0 / 731.7 → 432.1 / 760.8 | 128.412 |

按原生调用 ID 连接一对工具调用和返回。倒序从 837 次降到 0，但缺一端的情况保持不变。存在并行调用、缺失中间消息或无可靠原序时，连续展示不能替代显式关联。以上离线实验均无答题、动作生成或模型判分调用。

## 原生答题

对话使用 OmniMemEval 原流程。SDK 使用同一 `Xenova/multilingual-e5-small`、48,000 字符、160 条预算。模型为 `qwen38_27b_junlian_tp4`，对话答题开启思考，上限 8,192 token，裁判关闭思考，上限 512 token。各面板使用同一提交、同一批次的实际对照记录，候选重新生成回答。

### L2 单项

LoCoMo 5 题分属 5 份历史，5/5 共同有效。cachly 公开上下文重答 5/5，推荐与连续各 4/5。5 次均改变顺序，2 次回答变化。逐题 0 胜 0 负 5 平，历史组重抽差值区间 [0, 0]，样本太少，不能由此断言等效。完整交付 5/6 条标注，4/5 题证据齐全。完整开发池已包含这些问题。

离线复算 15.778 + 15.546 秒。两侧全部 10 次在线交付与离线结果的选材、原文区间和渲染摘要一致。在线墙钟 307.886 + 83.295 秒，超过 5 分钟目标。召回 p50 / p95 分别为 175.9 / 223.2 和 140.4 / 226.4 毫秒。对照共请求 11 次，推荐和实验各 10 次。复用节省 11 次对照请求，模型调用和重试是主要耗时来源。

### L3 跨场景回归

同一 `7e5e56a` 检出执行 `--tier l3 --panels longmemeval-s eventqa-full db --rotation 2026-W51-contiguous-check --jobs 2`。先在两项固定历史上运行离线命令，DB 另按连续任务回放。三项在线均使用原生流程，从相同的初始条件重新执行。与前次相邻发言 L3 相比，两项固定历史均无重复问题。LongMemEval-S 没有重复完整历史，EventQA 仍共享 3 份文档。DB 前缀由原生顺序决定，轮换种子不能使它变为未见任务。

| 面板 | 有效 / 尝试 | 历史组 | 对照 / 推荐 / 连续，答对数 | 对照 / 推荐 / 连续，模型请求 | 推荐 → 连续 p50 / p95 毫秒 | 分项墙钟秒 |
| --- | --- | ---: | --- | --- | --- | --- |
| LongMemEval-S | 5 / 5 | 5 | 4 / 4 / 4 | 10 / 11 / 10 | 168.3 / 188.6 → 156.9 / 172.0 | 245.820 + 118.684 |
| EventQA 全长 | 5 / 5 | 4 | 4 / 4 / 4 | 5 / 5 / 5 | 664.5 / 867.8 → 551.7 / 633.0 | 28.594 + 21.833 |
| DB | 5 / 5 | 1 | 4 / 4 / 4 | 22 / 19 / 20 | 39.9 / 51.1 → 47.0 / 85.0 | 204.349 + 65.462 |

各自对照是全文检索、原生 BM25 和原生 SkillNudge。两轮离线用时 28.237 + 27.450 秒。在线三面板并行用时 245.826 + 118.685 秒，共省去 37 次对照调用。三项均为 0 胜 0 负 5 平，前两项组重抽区间均为 [0, 0]，DB 只有一条序列。LongMemEval-S 五次顺序和回答均变化，EventQA 只有一次顺序变化，回答未变化。DB 从第二题开始历史分叉，第三题起出现超出调用 ID 的差异。

两项固定历史的 20 次在线交付与离线逐次一致。分别使用原始两轮 DB 轨迹，在同一前史上重放两个 SDK，均为首题不变、后四题只改顺序。推荐历史中 27 个工具对的倒序为 10 → 0，实验历史中 29 个工具对的倒序为 13 → 0。两次回放分别用时 9.998 和 9.505 秒。没有更换引用，未观察到实际得分改善。暂不扩大到 Standard。

## 复现

在 14 的干净 `7e5e56a` 检出中执行。离线比较器用 `b913931`，这两个提交之间的 SDK 与模型协议相同。两个面板分别设置 `p=locomo` 或 `p=longmemeval-s` 并各用新目录。

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
p=locomo
D=$(mktemp -d "$B/receipts/contiguous-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-rank-pool --panels "$p" --jobs 2)
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-only --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-only --evidence-plugin session.compose --output "$D/grouped"
(
  cd "$B/checkouts/evolution-b9139311f2"
  "$V" benchmarks/compare_screens.py "$D/base" "$D/grouped" --evidence-only --panels "$p"
)
```

工具回放参见[相同依赖与命令](rank-and-neighbors.md#在-14-重放)，只将 `replay_pairs.py` 的插件参数改为 `--evidence-plugin session.compose`。开发档的这个参数固定表示连续段模式。普通会话复序继续用 `--session-order`。两者不能叠加，Full 不接受实验选项。

```bash
D=$(mktemp -d "$B/receipts/contiguous-native-XXXXXXXX")
args=(--tier l2-5 --rotation 2026-W51-contiguous --panels locomo --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin session.compose --reuse-from "$D/base" --output "$D/grouped"
for side in base grouped; do
  "$V" benchmarks/screen_report.py --run-dir "$D/$side" --output "$D/$side-report.json"
done
"$V" benchmarks/compare_screens.py "$D/base" "$D/grouped"
```

服务端点和密钥按[通用运行方法](evaluation-tiers.md#在-14-运行)单独注入。原件位于 `$B/receipts`，不包含在仓库内。

| 内容 | 目录或文件 | SHA-256 |
| --- | --- | --- |
| 推荐配置 | `runtime.evaluation.config` | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` |
| 连续段配置 | `experimental/contiguous` | `a85518bb519c602a76f426836b0618ace3dcd897691628062445888036116255` |
| LoCoMo 完整开发池 | `adjacent-locomo-4f28lUc2`，复核 `offline-compare-HOWRX5RV/adjacent-locomo-4f28lUc2.json` | `93a0f3b7fed4bf9270e7fade2a14c1f64c34def2f16810ed8bde29cafc6f2e0e` |
| LongMemEval-S 完整开发池 | `adjacent-longmemeval-s-d48g0ESL`，复核 `offline-compare-0mviVeNg/adjacent-longmemeval-s-d48g0ESL.json` | `69935d9964769b114bd8330da33d962fe39730635176b531db7cba7c29c8fc8c` |
| 工具，依次拼接 alfworld、db、os 三份 JSON | `grouped-matched-RZP6FBQT` | `198f5083136ca7b369a6e865e191dd81e25d47bc92e3de72a1c6d46ac1281a25` |
| L2，依次拼接 base-report、grouped-report、paired 三份 JSON | 离线 `adjacent-l2-1sbtUjcx`，在线 `grouped-l2-FAPRD1de`，复核 `grouped-audit-iKOjpFp3` | `24d0b259f7ddcead0a90b35de8bfad098c5b18fbdce04bb01980690c24db9c43` |
| L3，按 L2 相同顺序拼接 | 离线 `adjacent-l3-vyUVRkKN`，在线 `grouped-l3-JtI1qqXS`，复核 `grouped-audit-DspFuoUH` | `46c8fb811cb3f7d9cdef90749dfa2b28724340c3f15a23783e43d5016554865d` |
| DB 同前史复核 | `grouped-audit-DspFuoUH/db.json` | `bc0de4d2130ccec4b5c6aedeb1be86bcddad646191cfb6a2520e4cd9d2565386` |

复核目录内的 `paired.json` 由比较器重新输出。两个报告与原版逐字节一致，配对 JSON 逐字段一致。DB 复核沿用[两套前史的复核命令](rank-and-neighbors.md#三组原生连续任务)，将实验目录换为 `grouped`，在原始 `7e5e56a` 检出内执行。
