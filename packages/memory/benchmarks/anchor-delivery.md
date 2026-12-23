# 优先补齐第一条命中的连续上下文

2026 年 12 月 15 日，14 服务器。**有更多请求能看到一条完整的历史任务轨迹，但对话标注覆盖下降。** 推荐版继续使用普通预算组装器。[Python 接入、定位及计费契约](../docs/guides/retrieval.md#优先补齐首条命中所在的连续段)。

## 实验设计

1. 推荐版的全文、向量、RRF、预算排序和原文格式不变。相同的 E5、48,000 个字符和 160 条上限。没有数据集分支、标签、答案、题型、奖励或人工提示加入 SDK。
2. `f795e00` 只用 `anchor.compose` 包裹原预算组装器。由委托选择首条实际交付的来源，再尝试补齐排序候选里和它相连的同会话原话。按原序把连续段放在最前。成员全在原选择内时不重排，段内成员无法全部安排时整批回到原选择。缺序、重复序号、裁剪以及候选中断都不能越过。不能补读候选池外的消息。
3. 这一步损失了原选中的 298 次用户引用。`fd13d41` 在相同策略上只开启 `preserve_roles=["user"]`。若有原本可交付的此类引用丢失，优先将这些引用安排在连续段之后，重新委托计费。仍放不下就保留原选择。角色只来自宿主写入的可信 `locator.role`。
4. 两个实验各自与同一提交的推荐版对照，再复核两个版本之间的差异。完整顺序、原始历史和任务状态按各面板原生协议处理。模型答题和离线历史回放分开统计。没有打开留出。

## 三条连续工具历史

使用[产品 v1 的完整开发回执](pair-delivery.md#三条开发序列的完整回放)和原始问题次序。每步先验证原推荐版注入摘要，再消费当时可见的历史。一次请求交付了旧轨迹的全部原始消息才算带回这条轨迹。下表每列依次为推荐版、首段补齐、首段补齐加角色保护。全部 421 次原始请求均已重放，按原件双方共同有效性统计其中 416 次，三项各一条有状态序列。

| 面板 | 有效 / 尝试 | 至少一条完整旧轨迹的请求 | 完整调用返回对 | 只交付返回 | 其中完整对倒序数 | 丢失原用户引用次数 |
| --- | ---: | --- | --- | --- | --- | --- |
| DB | 148/151 | 45 → 139 → 139 | 1,169 → 1,379 → 1,375 | 1,953 → 1,902 → 1,879 | 425 → 391 → 390 | 0 → 71 → 0 |
| OS | 148/150 | 39 → 142 → 130 | 1,051 → 1,287 → 1,257 | 520 → 446 → 448 | 305 → 289 → 287 | 0 → 174 → 0 |
| ALFWorld | 120/120 | 3 → 32 → 32 | 107 → 544 → 544 | 3,374 → 2,889 → 2,830 | 107 → 99 → 100 | 0 → 53 → 0 |

同一条历史消息可能在不同请求中多次计数。每次核对版本、原文、费用和引用唯一性。比较两版时，全部步骤的原始回执、协议、向量缓存环境、查询、推荐版交付和有效性逐项相同。只有发生用户引用丢失的步骤才改变交付。角色保护在 DB 的 44 次、OS 的 39 次和 ALFWorld 的 19 次请求上保住用户引用且仍改变交付。另有 OS 12 次、ALFWorld 1 次整批恢复。

**保护的代价。** OS 完整轨迹覆盖相较未保护版减少 12 次。相对推荐版，保护版三项均没有让原本带回完整轨迹的请求失去全部完整轨迹，但 DB 有 6 次请求的完整工具对数变少。DB 和 OS 分别有 26、14 次请求的孤立返回数增加，ALFWorld 仍有 102/120 次请求含孤立返回。保住用户引用不能保证保住其余相关证据。

| 面板 | 加保护后变更交付的请求 | 新选 / 移除消息 | 召回 p50 / p95 毫秒，推荐 → 加保护 | 两次双侧回放秒，初版 / 加保护 |
| --- | ---: | --- | --- | --- |
| DB | 122 | 389 / 307 | 179.7 / 305.6 → 187.3 / 338.7 | 61.868 / 64.345 |
| OS | 112 | 491 / 402 | 177.6 / 260.0 → 180.7 / 322.2 | 58.940 / 59.697 |
| ALFWorld | 39 | 590 / 261 | 427.4 / 699.5 → 444.3 / 697.7 | 128.547 / 125.459 |

加保护后首个交付变化分别出现在 DB 第 20、OS 第 17 和 ALFWorld 第 5 次请求。五题连续前缀在 DB、OS 上无法测试这份前史中的补齐效果。历史回放只重建交付，不发模型请求，不能推算环境里的新行为、成功率或独立序列置信区间。

## 两个对话开发池

两项各 120 题，保留所有历史。LoCoMo 8 份历史，1 题的标注无法定位。LongMemEval-S 120 份历史，2 题无消息标注。两套适配器仅提供会话和序号，不从展示名称推断角色。因此加保护前后两个版本在这 240 次请求上的交付逐一相同，各自推荐版也逐一相同。以下比较推荐版和加保护版。

| 面板 | 完整标注消息 | 新增 / 丢失 | 齐全题 | 补齐 / 退化 | 选材变化 | 进入 / 移除引用 |
| --- | --- | --- | --- | --- | --- | --- |
| LoCoMo | 142 → 139 / 178 | 4 / 7 | 93 → 94 / 119 | 3 / 2 | 120/120 | 1,700 / 1,700 |
| LongMemEval-S | 211 → 209 / 218 | 1 / 3 | 112 → 112 / 118 | 1 / 1 | 100/120 | 541 / 534 |

按完整历史重抽 10,000 次，LoCoMo 消息完整率差和题级齐全率差的描述性 95% 区间分别为 [−4.84, +1.29]、[−1.68, +3.57] 个百分点，LongMemEval-S 为 [−3.18, +0.97]、[−2.54, +2.54]。后者标注会话全覆盖从 120/120 降为 119/120。当前开发池已多次用于诊断，区间无法反映筛选策略造成的不确定性。

加保护版的 LoCoMo 召回 p50 / p95 从 132.5 / 194.7 变为 133.1 / 215.4 毫秒。LongMemEval-S 从 180.2 / 250.9 变为 185.6 / 260.9 毫秒。两项并行，未保护两侧墙钟 112.903 + 112.036 秒，加保护两侧 117.218 + 112.697 秒。

## MemoryArena Travel 的同前史回放

在 `fd13d41` 和 `db0687f` 分别按各自的 SDK 运行 `replay_travel_evidence.py`。沿用产品 v1 推荐版真实计划，20 个完整组，18 份不同起始行程，145 位旅行者。逐人核验计划、问题、可见前史、原文顺序和选择摘要。两次回放的 145 次推荐交付逐项一致，各复用 9,864 个正文向量，不使用查询缓存。

| 单独启用的插件 | 换选材 / 仅换序 / 不变 | 包含最新一步 | 字符合计 | 召回 p50 / p95 毫秒，推荐 → 插件 | 双侧秒 |
| --- | --- | --- | --- | --- | ---: |
| 首段补齐加保护 | 0 / 0 / 145 | 113 → 113 | 4,761,723 → 4,761,723 | 85.8 / 155.9 → 84.7 / 131.8 | 38.182 |
| [相对分数融合](relative-fusion.md) | 9 / 14 / 122 | 113 → 117 | 4,761,723 → 4,788,118 | 84.4 / 142.0 → 85.7 / 159.1 | 38.426 |

相对分数融合新增 5 次最新步骤，同时损失 1 次。两项都交付 365 条来源，包含全部前史 49 次、包含起始计划 130 次，没有空注入。没有重新规划、答题或判分。旧版没有保存逐步选材，因此只能比较当前成对回放的交付，不给候选复用旧分数。

## 原生小样与生效时点

`fd13d41` 的三项小样均在 14 从同一原始状态开始，每项共同有效 5/5。统一 `qwen38_27b_junlian_tp4`、原生动作或问答与裁判，使用完整历史。L2 的 ALFWorld 是一条连续轨迹。L3 的 LoCoMo 有 4 份历史，LongMemEval-S 有 5 份。对照为 SkillNudge、cachly 公开上下文重答和内部全文检索。

| 档位与面板 | 对照 / 推荐 / 加保护 | 推荐 → 加保护 p50 / p95 毫秒 | 两轮 SDK 模型请求 | 面板耗时秒 |
| --- | --- | --- | --- | --- |
| L2 ALFWorld | 1 / 2 / 3 | 114.4 / 128.0 → 114.3 / 175.0 | 88 + 72 | 297.281 + 85.966 |
| L3 LoCoMo | 4 / 4 / 4 | 129.1 / 225.4 → 116.3 / 189.1 | 10 + 10 | 107.904 + 99.610 |
| L3 LongMemEval-S | 4 / 4 / 5 | 165.3 / 250.3 → 180.1 / 266.8 | 10 + 10 | 155.577 + 91.191 |

**ALFWorld 多通过的一题发生在插件改变交付之前。** 实验第 4 题独胜，无独负。两轮从第 2 题起前史有差异，第 3 题起差异超出工具 ID。把每轮实际前史固定，再分别使用推荐和实验 SDK，两条历史都只有第 5 题换了进入模型的证据。前三题和第 4 题即使替换插件，也会在各自的前史上得到相同交付。第 5 题双方均未通过。不能把本轮胜出归因于插件，也无法用单条轨迹估计独立组区间。

| 固定的 ALFWorld 前史 | 完整工具对 | 其中倒序 | 至少带回一条完整旧轨迹的请求 | 回放秒 |
| --- | --- | --- | --- | ---: |
| 推荐 | 96 → 101 | 96 → 93 | 3 → 4 | 25.252 |
| 实验 | 130 → 130 | 129 → 121 | 4 → 4 | 21.879 |

L2 两轮墙钟 297.292 + 85.972 秒，第二轮复用 90 次对照请求。总计超出 5 分钟目标。L3 两项并行离线 27.181 + 25.522 秒，在线 155.583 + 99.612 秒，第二轮复用 20 次对照请求。独立复核重建 20 次固定历史的交付，选材、原文和区间均和离线一致。和相对分数融合的两个对话小样没有重复题，LoCoMo 共享 3 份历史，LongMemEval-S 无重复完整历史。这些题仍来自开发池。

- LoCoMo 两侧均完整交付 5/7 条标注，齐全题 3 → 4/5。五题均换选材，两题回答改变，判分逐题持平，差值区间 [0, 0]。
- LongMemEval-S 两侧均完整交付 9/9 条标注。四题换选材，其中一题原生判分由错变对，新增 5 条、移除 8 条引用，另三题判分未变。还有一题交付完全相同但回答不同。按五份完整历史重抽的差值区间为 [0, +60] 个百分点，不能由这一题推断稳定收益。

### 把首次交付变化前的分差分开

用 `6ade11b` 的回放器配合每次试验原检出的 SDK，分别固定推荐版和插件版的实际前史。两套 SDK 全部退出后才加载原生对错，检查两段胜负加总和原配对报告一致。边界取两条前史中较早的首次变化，包含该题的后段仍可能受到生成差异和前史分叉影响。

| 实验 | 两条前史首变题号 | 变化前题数，插件胜 / 负 | 此后题数，插件胜 / 负 |
| --- | --- | --- | --- |
| ALFWorld 首段补齐加保护 | 5、5 | 4 题，1 / 0 | 1 题，0 / 0 |
| DB 相对分数融合 | 2、2 | 1 题，0 / 0 | 4 题，0 / 0 |

复核中两份原配对报告、两次运行各自的注入和先前回放的选材摘要都匹配。DB 第 2～5 题仅换序。以上不额外计算题数或模型调用。

## 三项 Quick 回归

`fd13d41`，轮换为 `2026-W51-anchor-quick`。这次只选三项，共 40 题，39 题共同有效。推荐版与加保护版在所有共同有效题上逐题持平，未进入 Standard。各面板按完整历史重抽的差值区间均为 [0, 0]，样本量不足以证明两者等效。和上面的 L3 两项对话都没有重复问题，LoCoMo 仍共享 4 份历史，LongMemEval-S 无重复完整历史。

| 面板 | 有效 / 尝试，历史数 | 对照 / 推荐 / 加保护答对数 | 推荐 → 加保护召回 p50 / p95 毫秒 | 实发对照 / 推荐 / 加保护模型请求 | 原始轮 / 实验轮秒 |
| --- | --- | --- | --- | --- | --- |
| LoCoMo | 14/15，8 | 14 / 14 / 14 | 133.4 / 522.2 → 137.6 / 193.6 | 29 / 31 / 31 | 767.021 / 330.834 |
| LongMemEval-S | 15/15，15 | 14 / 14 / 14 | 182.7 / 263.5 → 204.9 / 566.2 | 30 / 30 / 30 | 277.846 / 171.394 |
| EventQA 完整长度 | 10/10，5 | 7 / 8 / 8 | 572.2 / 832.4 → 557.0 / 782.5 | 10 / 10 / 10 | 41.502 / 27.689 |

- 离线两侧用时 49.608 + 50.018 秒。LoCoMo 全部 15 题换选材，完整标注仍为 25/29，齐全 11/15。LongMemEval-S 的 13 题换选材，9 题回答变化。完整标注 23 → 24/24，齐全 14 → 15/15。EventQA 全部 10 题交付和答案均相同。80 次交付的引用、顺序、原文区间、选材和上下文摘要全部与离线一致。
- 原始三项并行墙钟 767.034 秒，第一轮已复用 2 次对照调用。LoCoMo 的 cachly 公开上下文对照和推荐版在同一题触发 `EmptyLengthLimitError`。常规复用在开始实验前退出，退出码 2。原件不补题。独立执行冻结的 15 题 LoCoMo 候选，15 题均有判分，其中共同缺失的那一题候选未通过。按整批 15 题估算，候选相对推荐或对照的缺失界为 [−6.67, 0] 个百分点。
- 另外两项并行用时 171.397 秒，复用 25 条有效对照，少发 40 次模型请求。两种恢复作业有时间重叠。原生流程和 SDK 仍用 `fd13d41`，只使用更新的外层驱动。分别重建两份原生报告、LoCoMo 独立比较及其余面板配对结果，全部与原件一致。配对文件保留 LoCoMo 的缺失数和原件摘要。没有把恢复结果合并成一份新的全套 Quick 回执。

### 复现这次部分失败后的比较

在下节环境使用 `--tier quick --rotation 2026-W51-anchor-quick --panels locomo longmemeval-s eventqa-full`。离线用 `--jobs 2`，离线比较只指定两项对话。原生用 `--jobs 3`。复核原件时无需再调模型。下面使用 `-P` 和仅含两个文件链接的目录，保留原始 SDK、协议及原生适配器。

```bash
P="$B/receipts/anchor-quick-rlRbMwPw/base"
F="$B/receipts/score-quick-cdKhWS7u/experiment"
S="$B/receipts/anchor-mixed-dialogue-uff2ryYO/candidate"
R="$B/receipts/anchor-mixed-reuse-c5r7s1mT/experiment"
A="$B/checkouts/evolution-557fa8c0c0/benchmarks"
C="$B/checkouts/evolution-b93b584c50/benchmarks"
T=$(mktemp -d)
ln -s "$A/answer_dialogue_screen.py" "$T/"
ln -s "$C/compare_screens.py" "$T/"
export PYTHONPATH="$T:src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$B/omni-venv/bin/python" -P "$A/compare_dialogue_candidate.py" locomo \
  --original "$P" --offline "$F" --independent "$S" > "$T/dialogue.json"
"$V" -P "$C/compare_screens.py" "$P" "$R" --panels longmemeval-s eventqa-full > "$T/remaining.json"
```

重新生成时按[对照失败处理](evaluation-tiers.md#完整对话开发池和逐题证据变化)执行单侧对话，另以 `"$V" -P "$C/evaluate.py"` 运行 `--tier quick --rotation 2026-W51-anchor-quick --jobs 3 --panels longmemeval-s eventqa-full --evidence-plugin anchor.compose --reuse-from "$P"` 并指定新的输出目录。

## 在 14 重放

模型及环境变量见[启动说明](evaluation-tiers.md#在-14-运行)。首段补齐初版用 `f795e00` 的独立检出，角色保护版用 `fd13d41`。保持同一插件参数，角色保护由各提交的开发装配指定。

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
cd "$B/checkouts/evolution-fd13d411dc"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
D=$(mktemp -d "$B/receipts/anchor-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-anchor-pool --panels locomo longmemeval-s --jobs 2 --evidence-only)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin anchor.compose --output "$D/experiment"
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment" --evidence-only >"$D/compare.json"

for task in db:151 os:150 alfworld:120; do
  panel=${task%:*}
  PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps" \
    "$V" benchmarks/replay_pairs.py "$panel" --count "${task#*:}" \
    --evidence-plugin anchor.compose --output "$D/$panel.json"
done
PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps" \
  "$B/omni-venv/bin/python" benchmarks/replay_travel_evidence.py \
  --evidence-plugin anchor.compose --output "$D/travel.json"
```

旅行的另一组在 `db0687f` 执行，改用 `relative.fusion`。以下是原生开发运行命令，L3 取 `args=(--tier l3 --rotation 2026-W51-anchor-regression --panels locomo longmemeval-s --jobs 2)`。试验前按上面两套对话命令加 `--evidence-only` 先重建固定历史。每次新建目录。

```bash
D=$(mktemp -d "$B/receipts/anchor-native-XXXXXXXX")
args=(--tier l2-5 --rotation 2026-W51-anchor-action --panels alfworld --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin anchor.compose --reuse-from "$D/base" --output "$D/experiment"
for side in base experiment; do
  "$V" benchmarks/screen_report.py --run-dir "$D/$side" --output "$D/$side-report.json"
done
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment"
# 仅对 ALFWorld 这条连续轨迹复核首次生效位置，保留原版 SDK 和适配器。
A="$B/checkouts/evolution-6ade11ba29/benchmarks/replay_pair_histories.py"
PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps" "$V" -P "$A" alfworld \
  "$D/base" "$D/experiment" --output "$D/alfworld.json"
```

## 原件与指纹

在 `$B/receipts` 下按表定位。工具按 `alfworld.json`、`db.json`、`os.json` 依次拼接，在线按 `base-report.json`、`experiment-report.json`、`experiment/paired.json` 依次拼接。三项原生小样仅使用角色保护版。

| 内容 | 目录或文件 | SHA-256 |
| --- | --- | --- |
| 推荐版 | runtime.evaluation.config | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` |
| 初版 / 加保护 | runtime.evaluation.config | `10a6418aca14cad0b9e8035bce2043cc266dc7bbb71c63ae720be3e9b4e39b74` / `4c845a63990ffea5714fbd6d0f48151b94c4cef7922e7abf9ff85c3e52403ff5` |
| 初版开发池 | `score-dev-pool-DxjiCd5S/compare.json` | `29bab118a79012b613445cddb6372c29a8c730b76055a049f5435dd2b641e63a` |
| 加保护开发池 | `score-dev-pool-UihYn8pc/compare.json` | `ba95b1103f3e2860044d92a4ed7b2845ab128fcb526d24358109850bddd1e8bc` |
| 初版工具 | `block-trajectory-LSqBGXps` | `19cdc93a1fb2b3f70f0eaddabce4a7e3088744c0c185c4a260440d0c46355877` |
| 加保护工具 | `reserved-trajectory-NbMmUsEp` | `8bccb3b1be52ea0ea2999472578ef330ccab09339cf093a0b1caf23325470bff` |
| 旅行加保护 | `trajectories-anchor.compose-wdFNeMCV/travel.json` | `2e6b58a9a965646ea48e1055bc3868c5778fc3d96e80b5e204a695ad8202ad79` |
| 旅行相对分数 | `trajectories-relative.fusion-gtxRrdUy/travel.json` | `619970b128107f62715d357f0473d87a3fff5bab69cc81f7c8caa092f64bed11` |
| L2 在线 | `anchor-l2-yYSMrZdz` | `6abbc35bd4f264a4cc80e69c298215fc2c2d8830a65ca487214ecbd243537df8` |
| L2 双历史 | `anchor-l2-audit-IAVhMDYI/alfworld.json` | `105c276d9d520eaad4cdcfcba09b103f5c9c6f388c4ee4083abdf386980a1679` |
| L3 离线 | `score-l3-esSGA4TL/compare.json` | `d3bae755fb238d9148a4dd4f6cc1796a57fc35e6a11bf3f465394873973f70ac` |
| L3 在线 | `anchor-l3-TB2VZShR` | `9738b8304295c1409f6d838295bfcf9136730929c8d15cf703f535fcb32f244f` |
| ALFWorld 分段 | `grade-boundary-auk1HtVz/alfworld.json` | `f20b41568b6badff21ab7dcafcc9d034b41a179fbc897fe1861bcd90756771c0` |
| DB 分段 | `grade-boundary-auk1HtVz/db.json` | `ab868c4c76b2c158e1b0f03c9d3ab91801135ad20ad098bf96f559efbb12271a` |
| Quick 离线 | `score-quick-cdKhWS7u/compare.json` | `7e5cdd2f86cc92a1b18da339ef359ae834efcde5338685ef7adb7719f2254088` |
| Quick 推荐和对照 | `anchor-quick-rlRbMwPw/base-report.json` | `cbd6b4d698bfba3428580d9e4790c1b2d9ff86f1f55e6dc39a27519933471b91` |
| Quick LoCoMo 独立候选 | `anchor-mixed-dialogue-uff2ryYO/candidate/candidate.json` | `b0ffaf948434be7964a0e74f73e3af838cbf90ff08e129ceeb5b6ef3fbf63015` |
| Quick LoCoMo 复核 | `anchor-mixed-dialogue-uff2ryYO/audit.json` | `b6d02b4af993796836806b3d89a7317ea075ebb2721da03b24e93af6e042319d` |
| Quick 其余两项 | `anchor-mixed-reuse-c5r7s1mT/experiment-report.json` | `395b4fd5a44f898255c4b2a03e8817ab96e6190d9ca7ffe578ae7e281e178dff` |
| Quick 其余两项配对 | `anchor-mixed-reuse-c5r7s1mT/experiment/paired.json` | `8ddc42fd3ca538c806e63b965479aba364ea21e7dd538257fb1a19c9796bdc1e` |

## 长任务优先保留连续段的两端

**可选插件，不进入推荐配置。** 在 14 使用 `efe2ef5`，单独启用 [boundary.compose](../docs/guides/retrieval.md#长任务保留起点首条命中和末端状态)。第一条已选证据所在的连续候选段可能长于预算。优先保留段首、首条命中、段尾三者的去重集合。原来已入选的可信用户角色仍受保护。只有这些成员能同时容纳时才会替换。起止位置只取自可信来源定位，策略看不到任务名、题型、分数和参考答案。推荐版、原生模型、48,000 字符、160 条及取样协议均不变。

### 旅行任务固定历史

使用产品 v1 的 20 个完整开发组，共 18 份不同起始行程，145 次实际请求。先重建已完成的原生计划和每一步允许访问的轨迹。两侧只复用相同批次的 E5 正文向量，查询向量重新计算。起始计划和最近一次可见记录**同时交付**的请求从 102/145 升至 122/145，新增 20 次，无损失。按 18 份行程重抽的差值 95% 区间为 [+8.55, +20.00] 个百分点。这是交付覆盖，不能推导原生任务得分。

| 交付观察 | 推荐版 | 保留两端 |
| --- | ---: | ---: |
| 带回起始计划 / 带回最近记录 | 130 / 113 | 141 / 123 |
| 全部历史入选 / 出现倒序 | 49 / 119 | 49 / 110 |
| 交付引用 / 计费字符 | 365 / 4,761,723 | 370 / 4,610,000 |
| 召回 p50 / p95 毫秒 | 89.1 / 158.0 | 86.9 / 148.1 |

双侧共 39.155 秒，复用 9,864 个正文向量。20 次变更累计增加 25 个引用、移除 20 个，原首条命中均保留。另外 125 次未变。用 `7a71378` 在相同前史重新构造两套 SDK，145 次实验选材和注入与原件逐项相符，20 次注入变化，无仅重排，复核用时 38.765 秒。全部历史已有开发暴露。

### 对话与连续工具历史

离线对话按 `2026-W51-boundary-pool`、`dev-pool` 运行，两轮墙钟 125.481 和 121.185 秒。每套 120 问。LoCoMo 有 8 组、1 题标注无法定位，LongMemEval-S 有 120 组、2 题没有标注。保留这些题的原文交付核验。两项均无新增齐全题。

| 面板 | 完整标注消息 | 齐全题 | 换选材 | 新增 / 移除引用 | 召回 p50 / p95 毫秒 |
| --- | --- | --- | ---: | ---: | --- |
| LoCoMo | 142 → 142/178 | 93 → 93/119 | 106 | 147 / 147 | 142.0 / 217.9 → 144.6 / 225.1 |
| LongMemEval-S | 211 → 210/218 | 112 → 111/118 | 50 | 130 / 148 | 201.0 / 277.7 → 189.9 / 284.9 |

按完整历史重抽的齐全率差 95% 区间分别为 [0, 0]、[−2.54, 0] 个百分点。三条工具序列则以同一个原生前缀分别重建两套 SDK。重放全部 421 次请求，按原始共同有效性统计其中 416 次，各只有一条连续序列。没有调用答题模型、裁判或执行新的任务。每次推荐版交付摘要均与上文的角色保护轮一致。

| 面板 | 有效 / 尝试 | 改变交付 | 完整工具对 | 带回完整轨迹的请求 | 移出 / 新增用户引用 | 双侧秒 |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| DB | 148/151 | 27 | 1,169 → 1,165 | 45 → 45 | 0 / 3 | 69.522 |
| OS | 148/150 | 60 | 1,051 → 1,044 | 39 → 38 | 0 / 15 | 65.148 |
| ALFWorld | 120/120 | 16 | 107 → 106 | 3 → 3 | 0 / 2 | 134.669 |

### 复现与原件

在上节的离线命令中使用 `efe2ef5`，替换轮换值及 `--evidence-plugin boundary.compose`。对话、工具、旅行使用各自的新目录。下列命令在 `7a71378` 检出运行原生旅行组，另由宿主按[在线入口](evaluation-tiers.md#在-14-运行)注入模型配置。原生任务出现前史分叉后，按整组重算 PS、SPS、SR。独立回放不会重新生成规划，也不将分叉后的逐人胜负归因于某个单步选材。

```bash
D=$(mktemp -d "$B/receipts/boundary-travel-native-XXXXXXXX")
args=(--tier quick --rotation 2026-W51-boundary --panels travel --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/screen_report.py --run-dir "$D/base" --output "$D/base-report.json"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin boundary.compose --reuse-from "$D/base" --output "$D/experiment"
"$V" benchmarks/screen_report.py --run-dir "$D/experiment" --output "$D/experiment-report.json"
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment"
```

| 原件 | SHA-256 |
| --- | --- |
| 实验配置 | `cbe1bb2328159a2c61fd38fa5f9e6bf8f9e342c4b20249244d4ebaf44d14c53a` |
| `boundary-travel-yTf0zVPL/travel.json` | `29a09667c05e62f71cd1a3b389ad75ce2173497814b836547f8fa9592e53396f` |
| `boundary-same-fmQA6MuU/check.json` | `3faecbee38cd896b106fbadcab59e59e58da47823154a2b72f2d96e67d911366` |
| `boundary-pool-C3etS60R/compare.json` | `15cd822115b12a9f3cf767d46bc0e2a0c2dff1c8bdb2996f8cb59c2853f8eaad` |
| `boundary-tools-Db6LavKE` 按 `{db,os,alfworld}.json` 顺序拼接 | `51ce3e45874dc64192e24f3174b413ae8277d367215a984d9172ef2d20ac9403` |

## 重排时保留完整工具对

**目的与边界。** 用 `5092c50` 给同一 `boundary.compose` 增加 `preserve_complete=True`，其他配置不变。实验配置指纹 `27fa02f484faadfc24745e12eed99d7b341a7bb5cc37003d651e857d7a4674b2`。上一节的原生 Travel 仍按 `7a71378` 运行。新插件只保护委托组装器原本能同时交付的完整请求和返回。角色约束与配对约束都须满足，首尾预留无法兼顾时保留原来的证据。没有调整召回分数、预算、提示或评分。详见[SDK 配置及直接构造方式](../docs/guides/retrieval.md#重排时保护已经选中的完整工具对)。

在 14 用种子 20261215 生成 6,000 次合成请求。两个空间复用同一会话名和调用编号，每空间一个用户请求和四对工具消息。随机隐藏约一成引用，随机设置长度、预算、位置费和条数上限。分别检查原文引用属于本次许可集合、条数、费用、已选用户角色以及每个原有完整交互的两端。三种策略各用独立的 2,000 次输入，同一策略内开关两侧逐次配对。总墙钟 3.417 秒，不计入原生评估分母。

| 插件 | 原选择完整工具对 | 未保护时移出至少一端 | 开启后移出至少一端 | 开关前后交付变化次数 |
| --- | ---: | ---: | ---: | ---: |
| anchor.compose | 2,565 | 494 | 0 | 374 |
| boundary.compose | 2,545 | 498 | 0 | 461 |
| neighbor.compose | 2,503 | 242 | 0 | 277 |

### 固定 421 次真实请求复查

对同一原生请求、同一可见历史和同一推荐交付，逐次核验原来完整的工具对是否仍在。**单看完整对总数会漏掉原完整对被拆开、同时新增其他对的情况。** 在原 416 次共同有效请求中，上一版移出至少一端的工具对为 20 个，新版为 0 个。三条序列均没有丢失原选中用户引用。每个面板依然仅有一条连续历史，不给出跨环境区间。

| 面板 | 有效 / 全部 | 完整工具对，推荐 → 首尾 → 加保护 | 原完整对丢失，首尾 → 加保护 | 两次首尾选材或交付变化 | 推荐 → 加保护，召回 p50 / p95 毫秒 | 双侧秒 |
| --- | --- | --- | --- | ---: | --- | ---: |
| DB | 148/151 | 1,169 → 1,165 → 1,170 | 5 → 0 | 6 | 214.3 / 370.7 → 243.7 / 405.0 | 77.748 |
| OS | 148/150 | 1,051 → 1,044 → 1,054 | 13 → 0 | 15 | 207.5 / 336.9 → 221.6 / 381.3 | 73.020 |
| ALFWorld | 120/120 | 107 → 106 → 108 | 2 → 0 | 2 | 529.2 / 807.8 → 515.4 / 788.9 | 145.223 |

仍有 425、306、108 个完整工具对以返回在前的顺序交付。能够带回完整旧轨迹的请求分别为 45、39、3 次。与推荐版相比，OS 恢复了上一版损失的那一次，其余持平。保护完整对不保证恢复次序。

**轮换回归。** 同一对话开发池双侧 130.791 + 121.880 秒。两侧各 240 次选材、区间及渲染摘要与各自的上一版本逐项相同。LongMemEval-S 相对推荐版少 1 道证据齐全题的退化仍在。旅行双侧 44.456 秒，145 次交付与上一版本相同，起点和最近状态的联合覆盖仍为 122/145。此处均无模型答题，没有将对话或旅行历史中的正文猜成工具标识。

**复现。** 使用上节的 `dev-pool`、完整工具序列和旅行离线命令，在 `5092c50` 检出以新目录执行。对 `replay_pairs.py` 输出只取 `valid` 为真的步骤，按 `transitions` 中来自 `tool_pairs` 且去向不同的事件求和。保护前后分别使用各自提交和上述固定任务列表。历史 v1 的前三条连续序列均在前 5 题没有出现选材差异。前 20 题 DB、OS 仍相同，ALFWorld 有 3 次相对推荐版变化，2 次相对未保护版变化。原生验证使用完整的 Standard 前缀，命令为 `--tier standard --rotation 2026-W51-guard --panels alfworld --jobs 1`，候选仅增加 `--evidence-plugin boundary.compose --reuse-from "$D/base"`。不能从其他轮的轨迹推断本轮实际生效位置。

| 14 上原件 | SHA-256 |
| --- | --- |
| `guard-random-o1UIxa9M/results.json` | `0a8be19494fee93425b38e1cdcf834e08f20134ed62ec633392d3317eb5ce3a1` |
| `guard-tools-bPYmNN0D` 按 `{db,os,alfworld}.json` 顺序拼接 | `3a529624210e5dc7dd1555dcfe9a2eceed7cd67a35f74029542a24aeadf4e799` |
| `guard-pool-GAnXf2Df/compare.json` | `b6fe6b00382ea339fd28cb4917fb8af5e673f56f657302e7c4e1cdda5a112ee9` |
| `guard-travel-5wkj2m42/travel.json` | `38d9e03eaaf01cab29ecf781a807924b0cf37f393421b40446fa069477e6631f` |

## 固定选材后的会话复序

**原文未变，完整交互的倒序从 839 降到 0。** 在 14 用 `5092c50`，对上一节的保护版只增加外层 [session.compose](../docs/guides/retrieval.md#保留选材并按会话复序)。每次先按原生顺序重建前史，在相互独立的 SDK 实例中分别运行保护版与外包复序版。421 次请求逐条核对选材摘要，包括引用、来源、版本、区间和正文，全部相同。核对推荐版原始注入、保护版原始交付和任务查询摘要。两边均遵守 48,000 字符和 160 条上限。按原生两侧共同有效性统计下表。

| 连续序列 | 有效 / 尝试 | 顺序改变的请求 | 完整工具对 | 其中返回在前，复序前 → 后 | 回放秒 |
| --- | --- | ---: | ---: | --- | ---: |
| DB | 148/151 | 147 | 1,170 | 425 → 0 | 104.972 |
| OS | 148/150 | 121 | 1,054 | 306 → 0 | 98.332 |
| ALFWorld | 120/120 | 81 | 108 | 108 → 0 | 195.619 |

仅恢复各会话内的相对次序。349/416 次请求的顺序改变，改变可能来自用户消息或其他同会话来源。2,332 是跨请求累计的交互数，同一对可能被多次召回。完整旧轨迹、只有请求、只有返回的计数不变。没有调用答题模型或裁判。每项只有一条连续历史，无法估计跨环境置信区间，也不能从倒序消失推算任务分数。

**复核方法。** 使用上节的 `guard-tools-bPYmNN0D` 和三份原始 v1 轨迹。内层通过 `experiment_config(evidence_plugin="boundary.compose")` 构造。外层使用上面的 SDK 示例，`group_adjacent` 保持关闭。两者使用相同 E5 和正文批次缓存。按 [replay_pairs.compare](replay_pairs.py) 逐步运行。对返回给 `compare` 的实验侧，先在内外两实例执行同一 `observe`、`sync_index`、`recall`，核对 `selection_digest` 一致及内层按顺序的引用与正文摘要等于旧 `after_sha256`，再返回外层结果。对 `valid` 步骤累计各自的 `after.reversed_pairs`。不要将两个插件同时传入正式评估入口。

外层装配 `fingerprint(asdict(config))` 为 `251cb621dac2814a70d03aa9b535ba7e823cf4dcbf8e8dc5cc64f35ec44752a2`。目录 `guard-order-t442fo4Y` 的 `{db,os,alfworld}.json` 依次拼接 SHA-256 为 `70c72e5fefcc05ddc86605125e647b3e96a465a21ea09ffa8f5e46c8b5a0a737`。

## 原生 Travel 首尾预留开发回放

**两次额外通过都早于插件第一次改变输入。** 在 14 使用 `7a71378` 和上文的 `2026-W51-boundary` 命令，按一组连续 6 位旅行者原生执行。启用的是首尾预留和用户角色保护，未叠加完整工具对保护或会话复序。6/6 对有效，没有补题。原生 PS 指逐人通过率，SPS 衡量软约束通过率，SR 为整组成功率。

| 方法 | PS | SPS | SR | 新增原生步骤 | 原生记录的输入 / 输出 token |
| --- | --- | --- | --- | ---: | ---: |
| 官方 long_context | 0/6 | 100.00% | 0/1 | 12 | 233,944 / 39,664 |
| recommended | 0/6 | 66.67% | 0/1 | 11 | 151,339 / 74,692 |
| boundary.compose | 2/6 | 77.78% | 0/1 | 12 | 122,320 / 56,686 |

第一轮 1,151.582 秒，第二轮 548.221 秒，合计 28 分 20 秒。复用对照的 12 个原生步骤。按每步一次生成计，不推断网络重试。两轮 SDK 召回 p50 / p95 为 57.7 / 87.0 和 57.8 / 61.8 毫秒，主要时间花在原生任务生成。复算双方提交、软约束、整组与逐人判分，两个报告和配对结果与原件一致。

**分叉核验。** 首人的输入相同，第二人的可见前史已不同。两次通过发生在第 2、5 人。分别固定推荐和实验实际发生的前史，每份从空记忆重建两套 SDK，先核对各自原始交付，随后逐人比对 `context_sha256`。在推荐前史中换插件，6 次都不改变交付。在实验前史中仅第 6 人改变选材，该人两边均未通过。因而本轮记为 2 胜、0 负、4 平的路径观察，**不能将增益归因于首尾预留**。仅一组，无跨行程区间，不扩大验证或晋升。

复核可使用 [replay_travel_screen.py](replay_travel_screen.py) 的 `travel_inputs`，从两份原生 `generated_plan` 的 `scratchpads` 依次还原每一步。对每条前史按 `replay_reference` 的 `reconstruct` 方法分别传入 `evidence_plugin=None` 和 `"boundary.compose"`。先调用 `add` 写入前一步已知状态，再用当前问题调用 `wrap_user_prompt`。两套交付完成后才关联逐人判分。

- `boundary-travel-native-4ty7C9hf` 中 `base-report.json`、`experiment-report.json`、`experiment/paired.json` 顺序拼接的 SHA-256 为 `3b766205f29505231a053898f8d2b2f65f2bd7eafec1e811d172742cc98df440`。
- `travel-change-KXpAe9Rp/change.json` 两条前史重建的 SHA-256 为 `281da0a8eb58a7fe45966b093b262d0d4299ba593d15dcd99ef0099588463563`。

## ALFWorld 原生 20 局与两条固定历史

**Standard 开发筛选，保留原生连续前缀。** 14 上的 `5092c50`，用[保护版命令](#固定-421-次真实请求复查)。推荐版和候选均从空记忆开始逐局执行，候选只启用 `boundary.compose`，保留用户消息与原选完整工具对。未启用会话复序。20/20 共同有效。官方 SkillNudge 通过 12 局，推荐版 14 局，候选 15 局。相对推荐版 1 胜 0 负 19 平，仅一条连续历史，不能估计跨环境区间。

| 轮次 | 墙钟秒 | SDK 召回 p50 / p95 毫秒 | SDK 原生请求 | 实发 / 复用的对照请求 |
| --- | ---: | ---: | ---: | ---: |
| 推荐版与原生对照 | 771.559 | 163.6 / 235.5 | 259 | 286 / 0 |
| 保护版与同一对照 | 324.385 | 169.1 / 255.2 | 243 | 0 / 286 |

请求数按运行器记录，不含额外管理器整理。复算两份原生报告、两次各 20 局的注入与配对报告，另以 `replay_pair_histories.py alfworld "$D/base" "$D/experiment" --output "$T/alfworld.json"` 在两条前史上重建每次召回。两次独立回放剔除耗时后逐步相同。实际前史从第 2 局不同，忽略工具编号后第 3 局出现差异。

| 固定哪条历史 | 切换插件改变选材的局号，从 1 开始 | 完整工具对，推荐 → 候选 | 其中倒序 |
| --- | --- | --- | --- |
| 推荐 | 14、17、18、19 | 136 → 137 | 135 → 136 |
| 候选 | 14、18、19 | 127 → 127 | 127 → 127 |

两条前史上均从第 14 局才出现策略交付变化。前 13 局无胜负变化，后 7 局中候选独赢第 19 局。在两种前史中该局都会换选材，但先前的执行轨迹和状态不同，无法确认单次选材带来的净增益。未满足晋升条件。

- `guard-alf-native-mTGJhjDG` 中 `base-report.json`、`experiment-report.json`、`experiment/paired.json` 顺序拼接 SHA-256 为 `828c8a2a5289db0b5059568dd00a27796fcff0de1e88bc84b58234d968358495`。
- 同目录 `alfworld.json` SHA-256 为 `32872eaa66f6c09b66cf81cc13988def16162edb3d324fd1d3182d16edcb80c7`。
