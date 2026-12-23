# 保留通道分差是否能提高召回

2026 年 12 月 15 日，14 服务器，提交 [db0687f](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/db0687fe0d4ebb15cd7b98424b4d8c9dc23e9acb)。**推荐版保留 RRF。** [相对分数融合](../docs/guides/retrieval.md#按通道内的分差融合)在 LoCoMo 开发池补齐 2 题、损失 1 题，在 LongMemEval-S 少交付 1 条标注消息，四个原生小样均未改变逐题成败，DB 的工具对倒序增加。

## 唯一变量

全文和向量分数的量纲不同。RRF 只保留通道内的名次，两个连续名次之间可能有很大的原始分差。这轮只把融合器替换为 `relative.fusion`。同一通道、同一版本仅以最高分参与，分别用每个通道本次可见候选的最小值和最大值归一化后求和。全相等时每个命中加 1。没有数据集、题型、答案或标注分支。

推荐版和实验版用同一完整历史、全文 BM25、multilingual-e5-small、预算排序、48,000 字符与 160 条上限。原生答题沿用 `qwen38_27b_junlian_tp4` 和上游原提示。对话按 OmniMemEval 生成和判分，答题开启思考、最多 8,192 token，裁判关闭思考、最多 512 token。EventQA 用完整长度原生任务与子串精确匹配，DB 从空状态连续执行原生任务。没有召回或形成模型生成调用。全是开发数据，未开新留出。

## 先看两套完整开发池

每项 120 题。LoCoMo 一题的标注不能全部定位，LongMemEval-S 两题无消息级标注，仅从相应的消息诊断中排除。只在验证原文、顺序、范围和选材摘要后连接标注。每个箭头从推荐指向实验。

| 面板 | 消息完整交付 | 新增 / 丢失 | 全部消息齐全的题数 | 补齐 / 退化 | 选材改变 | 进入 / 移除引用 |
| --- | --- | --- | --- | --- | --- | --- |
| LoCoMo | 142 → 144 / 178 | 5 / 3 | 93 → 94 / 119 | 2 / 1 | 120/120 | 1,844 / 1,844 |
| LongMemEval-S | 211 → 210 / 218 | 0 / 1 | 112 → 112 / 118 | 0 / 0 | 116/120 | 667 / 586 |

LongMemEval-S 标注会话全覆盖从 120/120 变为 119/120。每套原文的最终上下文均有 120 次变化。按完整历史重抽 10,000 次，LoCoMo 8 组的消息差和题级差描述性 95% 区间为 [0.00, +3.82] 和 [−2.40, +5.36] 个百分点，LongMemEval-S 有消息标注的 118 组为 [−1.40, 0.00] 和 [0.00, 0.00]。两套历史均已用于开发，区间不包含策略选择的不确定性。

| 面板 | 召回 p50 / p95 毫秒 | 双侧分别耗时，秒 | 独立重建后遗漏的原因 |
| --- | --- | --- | --- |
| LoCoMo | 125.6 / 199.2 → 126.0 / 186.6 | 42.610 + 41.123 | 36 → 34 条均已入池，受条数上限截断 |
| LongMemEval-S | 176.1 / 242.3 → 165.2 / 236.3 | 112.950 + 109.428 | 7 → 8 条均已入池，剩余字符不足 |

两个面板并行，两轮墙钟 112.952 + 109.430 秒。480 次独立召回重建与两侧的预算遍历、来源版本、区间及交付相符。首次尝试复核时通用解释器的缓存环境指纹不符，运行器拒绝读取。改用两侧的原生 Omni 环境完成复核，没有重跑答题。

## 原生 L2 与轮换 L3

各面板共同有效 5/5，均为实验相对推荐 0 胜、0 负、5 平。LoCoMo 对照复用 cachly 公开上下文并用本轮模型重新回答。LongMemEval-S 是内部词法参照。L2 与 L3 复用的原生对照按完整指纹核对。

| 档位和面板 | 历史组 | 对照 / 推荐 / 实验通过数 | 推荐 → 实验召回 p50 / p95 毫秒 | 两轮 SDK 答题和判分请求 | 在线面板秒 |
| --- | ---: | --- | --- | --- | --- |
| L2 LoCoMo | 5 | 5 / 5 / 5 | 124.6 / 133.0 → 129.6 / 167.5 | 10 + 10 | 80.032 + 57.219 |
| L3 LongMemEval-S | 5 | 5 / 5 / 5 | 165.0 / 189.3 → 163.3 / 212.0 | 10 + 10 | 61.780 + 40.466 |
| L3 EventQA 完整长度 | 3 | BM25 3 / 4 / 4 | 593.3 / 762.7 → 547.3 / 831.6 | 5 + 5 | 25.871 + 20.407 |
| L3 DB | 1 | SkillNudge 4 / 4 / 4 | 45.2 / 57.1 → 47.1 / 60.6 | 18 + 19 | 64.563 + 70.286 |

L2 离线 14.666 + 15.876 秒，在线 80.037 + 57.221 秒。共用 10 次对照请求，第二轮少发 10 次。L3 两个固定历史面板离线 26.028 + 25.372 秒，另用 5.505 秒固定 DB 历史复算。三项并行在线墙钟 64.569 + 70.291 秒。第一轮 LongMemEval-S 和 EventQA 分别发出 10、5 次对照请求，DB 复用 22 次，第二轮再复用 37 次。L2、L3 合计少发 69 次对照请求。

固定历史的 30 次在线交付均与离线一致。LoCoMo 完整标注 6/7，新增与丢失各 1 条，证据齐全仍为 4/5。LongMemEval-S 8/8，齐全 5/5。两项各有两题回答变化。EventQA 有四题选材变化，回答都没变。与[连续展示](contiguous-delivery.md)相应面板相比，三个固定历史小样均无重复问题，分别共享 4、0、2 份历史。DB 沿用同一连续前缀。三个可重抽面板在本批次上的逐题差区间均为 [0, 0]，无法据此判断两种方法等效。

**工具交互中的退化。** 冻结产品 v1 的 DB 前五步时，28 个完整工具对中倒序从 11 增到 22。在线两轮从第二题起前史不同，逐一固定实际推荐历史和实验历史，各用两套装配重放。两种前史的首题都没有记忆，后四次都只改变顺序。推荐前史中 27 个完整工具对的倒序从 12 增到 21，实验前史从 11 增到 21。回放分别耗时 10.664 和 9.021 秒。单条有状态序列无法估计独立组区间。未观察到答题增益，不升入 Standard。

补充的 [Travel 固定前史回放](anchor-delivery.md#memoryarena-travel-的同前史回放)中，交付最新一步从 113 增至 117/145，没有新判分。[DB 双历史分段审计](anchor-delivery.md#把首次交付变化前的分差分开)确认两条前史均从第 2 题起发生顺序变化。

## 复现与原件

在 14 上的干净检出 `db0687f` 执行，模型端点和密钥按[通用说明](evaluation-tiers.md#在-14-运行)注入。新建输出目录，避免覆盖原始回执。控制组复用量会随可用索引而改变。

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
cd "$B/checkouts/evolution-db0687fe0d"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
D=$(mktemp -d "$B/receipts/relative-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-relative-pool --panels locomo longmemeval-s --jobs 2 --evidence-only)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin relative.fusion --output "$D/experiment"
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment" --evidence-only > "$D/compare.json"
for panel in locomo longmemeval-s; do
  for side in base experiment; do
    PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" benchmarks/replay_dialogue_ranks.py \
      "$panel" --run-dir "$D/$side" --output "$D/$panel-$side.json"
  done
done
```

L2 离线用 `--tier l2-5 --rotation 2026-W51-relative-answer --panels locomo --jobs 2`。L3 离线用 `--tier l3 --rotation 2026-W51-relative-regression --panels longmemeval-s eventqa-full --jobs 2`，离线比较器只传 `--panels longmemeval-s`，EventQA 在执行时直接重建。DB 另按[工具回放命令](rank-and-neighbors.md#在-14-重放)用 `--count 5 --evidence-plugin relative.fusion`。在线改用下面的参数，L3 改为 `args=(--tier l3 --rotation 2026-W51-relative-regression --panels longmemeval-s eventqa-full db --jobs 3)`。DB 的两条前史按[原生回放命令](rank-and-neighbors.md#三组原生连续任务)用本次检出的 `replay_pair_histories.py` 和实验目录 `experiment`。

```bash
D=$(mktemp -d "$B/receipts/relative-native-XXXXXXXX")
args=(--tier l2-5 --rotation 2026-W51-relative-answer --panels locomo --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin relative.fusion --reuse-from "$D/base" --output "$D/experiment"
for side in base experiment; do
  "$V" benchmarks/screen_report.py --run-dir "$D/$side" --output "$D/$side-report.json"
done
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment"
```

下表是 `$B/receipts` 中的原件。在线两轮独立复核均逐字节核对两份报告、逐字段核对配对文件。在线摘要按 base-report.json、experiment-report.json、experiment/paired.json 顺序拼接。

| 内容 | 目录或字段 | SHA-256 |
| --- | --- | --- |
| 推荐 / 相对分数 | runtime.evaluation.config | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` / `8c7e0a608d1a697d07442875b84f16f6593aa587349eca721af230de0f80630d` |
| 完整开发池 | `score-dev-pool-HnoBkG99/compare.json` | `e14f0c4cd81c73680c252b4e01b16fd646121b11d6bda7eae1b94e5619f68747` |
| 独立排名复核 | `relative-rank-y30uxqXq` 中依次拼接 `{locomo,longmemeval-s}-{base,experiment}.json` | `a965d08b844211eed855b89e715077ecb79d456e1cb489b868ef90d8e79efb9f` |
| L2 离线 | `score-l2-5-Tsch03dh/compare.json` | `69c569f4ea1d9a6e452f7fe14d0ae8cdd7e0e03f10afb15e9c04915383388154` |
| L3 离线 | `score-l3-eOEWCJcH/compare.json` 和 `db.json` | `f7c24e1968032e7328590ed99df7f91328f81893d3b3e31b79fd2da3ee3a3d1b` / `99e77c58ae28bbd5ff2c4f6892a9d782fb75e9c9dc9b193dc9b6e885a793a200` |
| L2 在线 | `relative-l2-kxIMRfQO`，复核 `relative-l2-audit-ZRlCWhzW` | `b2ebb5a6a392aac9c607067cfbea2d5f98dde90dc1dc34bfee36629ad09197f3` |
| L3 在线 | `relative-l3-GlXPm0Gy`，复核 `relative-l3-audit-GQO8eYKy` | `d97219b9e9036a68499c22989675c66da3328f9b2b4131b47d2f250ddef9d823` |
| DB 双历史 | `relative-l3-audit-GQO8eYKy/db.json` | `89e2de2576d89f3eaa63e4283064465619a237362e18a135e45ece9e02cbffb4` |
