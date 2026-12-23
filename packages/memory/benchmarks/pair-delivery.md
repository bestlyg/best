# 请求与响应如何一起进入上下文

[SDK 示例](../docs/guides/retrieval.md#一起交付请求与响应) · [历史缺口](product-baseline.md#工具对在哪一步缺失) · [分级评估](evaluation-tiers.md#开发循环)

本页记录 14 上的开发实验。推荐版仍用全文、向量、RRF 和普通预算组装器。各实验不改变提示、工具、模型或题型路由。完整工具对是交付指标，未经过原生答题验证的选项保持关闭。

## 协议与计数

1. 使用 `product-v1.json` 中冻结的 DB、常规 OS、ALFWorld 开发回执。每个面板从空记忆起按连续序列消费。第一个请求计入分母，没有先前历史。只把当时可见的消息写给两套独立 SDK。每次先验证推荐版的首轮注入与历史摘要一致，再追加当题允许学习的消息。历史奖励、判分、用例类型和未来消息不参与策略。
2. 两侧用相同 E5、48,000 字符、160 条上限，按最终位置计入标题和分隔符。每条交付验证完整正文、已观察的精确来源版本与唯一性。调用 ID 在各条轨迹内解释。优先核对同一批次的查询、推荐版注入、SDK 配置和旧回执指纹。仅统计原回执双方共同有效的请求。没有重新调用模型答题、判分或执行工具。
3. 按每次交付的工具调用计数。一个调用与对应结果均交付算一对。只有一端计入“仅请求”或“仅返回”。原轨迹本身没有结果的调用另计，不算缺失。重复命中的历史会被多次计入，不能把工具对当作独立题。每项只有一条有状态序列，无法估算独立序列的置信区间。
4. `1637a24` 的 `pair.compose` 只处理同一空间、连接、会话内关联明确的一对一候选。原记录里多个动作共用同一消息时，适配器不把第一条调用当作全部。缺端、重复或裁剪时按单条处理。原来没有命中请求时，单独更换组装器不能补读请求。

## 同一版本下的两次单因素比较

`34c782f` 上每项前 20 次注入均为 20/20 有效。第一步从普通组装改为成对组装，第二步只把成对组装的 `reserve_unpaired` 从 false 改为 true。第二步先保护普通预算已选择的非配对来源，用户消息没有特殊分支。逐步检查两次回放的历史、选择和预算，所有推荐版摘要一致。未预留时的候选交付也与 `b21a355` 首次实验完全一致。

| 面板 | 完整对，普通 → 配对 → 预留 | 仅返回 | 倒序的完整对 | 丢失的用户消息，配对 → 预留 | 两次回放秒数 |
| --- | --- | --- | --- | --- | --- |
| OS | 469 → 527 → 522 | 25 → 0 → 0 | 150 → 0 → 0 | 0 → 0 | 33.86 / 39.08 |
| DB | 473 → 505 → 504 | 7 → 0 → 0 | 107 → 1 → 1 | 0 → 0 | 39.40 / 40.45 |
| ALFWorld | 103 → 711 → 706 | 785 → 0 → 0 | 103 → 0 → 0 | 4 → 0 | 106.06 / 102.26 |

三条序列共 60 次请求。完整对从 1,045 增至 1,743。为独立证据预留空间后为 1,732，少了 11 对。仅返回从 817 次降到 0，仍有 1 对倒序、3 次仅请求。与普通组装相比，预留版新选 705 条、挤掉 250 条原消息，其中原先入选的用户消息没有丢失。证据变多也可能引入无关内容。不能根据这些数字推断模型更会完成任务。

## 继续同一开发历史

`34c782f` 从头重放每项前 40 次。逐请求验证前 20 次的双侧交付摘要，全都匹配。这里只统计第 21～40 次，每项新增 20 个有效请求。两侧是推荐版与开启预留的配对版。这段历史与前段相关，不是独立留出。

| 面板 | 完整对 | 仅返回 | 仅请求 | 产生孤立返回的请求 | 新选 / 挤掉消息 | 前 40 次回放秒数 |
| --- | --- | --- | --- | --- | --- | ---: |
| OS | 311 → 638 | 189 → 0 | 389 → 0 | 20 → 0 | 363 / 285 | 64.59 |
| DB | 299 → 707 | 159 → 6 | 658 → 28 | 20 → 4 | 455 / 420 | 64.47 |
| ALFWorld | 1 → 506 | 719 → 51 | 4 → 0 | 20 → 11 | 513 / 173 | 197.04 |

这里仍未挤掉已选用户消息。ALFWorld 仍有 11/20 次请求至少丢失一个返回对应的动作，说明短序列上观察到的零缺失无法延伸到更长历史。后续需单独核对原始消息是否能关联，以及请求是否存在于已授权的候选池。不能直接放大预算或从留出中选有利样本。

`128f3f4` 又处理了宿主按序号收取不同标题开销的情况。去掉先前消息后，独立证据移到首位可能反而超预算，此时沿用原始选择。14 上另外做了 5,000 组费用与位置随机变化的合成检查。全部符合字符、条数和独立证据保留约束，改变选择时配对均相邻且有序。合成检查不计入真实题目。

## 三条开发序列的完整回放

14 上用 `128f3f4` 从第一条请求开始，保持原历史不变。下表对比推荐版与成对组装加独立证据预留。两侧未开启池外补查。已核对原始回执 SHA、协议、首次注入和逐项费用。各序列前 40 次的双侧摘要与上轮一致，计数已包含这些前缀。

| 面板 | 有效 / 尝试 | 完整对 | 仅返回 | 仅请求 | 倒序 | 新选 / 挤掉消息 | 双侧回放秒数 |
| --- | --- | --- | --- | --- | --- | --- | ---: |
| DB | 148/151 | 1,169 → 3,411 | 1,953 → 93 | 2,779 → 91 | 425 → 7 | 2,459 / 2,495 | 354.07 |
| 常规 OS | 148/150 | 1,051 → 2,327 | 520 → 18 | 1,754 → 9 | 305 → 0 | 1,448 / 1,058 | 258.84 |
| ALFWorld | 120/120 | 107 → 1,432 | 3,374 → 1,612 | 11 → 3 | 107 → 0 | 1,369 / 480 | 827.17 |

合计 416/421 次有效，三条有状态历史。原始 DB 第 84、86、139 次以及 OS 第 71、89 次缺少共同有效结果，未计入指标。完整对 2,327 → 7,170，含孤立返回的请求 335 → 161。没有单次请求的完整对变少。共挤掉 4,033 条原交付消息，未挤掉原先入选的用户消息。DB 有 55 次、OS 有 10 次交付消息总数减少。原始轨迹没有返回的调用从 3,187 增至 3,244，无法靠重排恢复。ALFWorld 的 77/120 次请求仍含孤立返回。

| 面板 | 累计字符 | 召回 p50 毫秒 | 召回 p95 毫秒 |
| --- | --- | --- | --- |
| DB | 6,611,487 → 6,640,637 | 194 → 201 | 396 → 404 |
| 常规 OS | 6,744,359 → 6,737,544 | 174 → 197 | 293 → 341 |
| ALFWorld | 5,638,708 → 5,634,685 | 479 → 490 | 989 → 966 |

三进程低优先级运行，时间有重叠。没有调用答题或评分模型。历史交付变化无法代表新策略执行后产生的后续轨迹或原生任务成功率。

原始数据为 `$B/receipts/product-v1-<面板>-dev.json`，离线结果在 `$B/receipts/pairs-128f3f4-dev-3sIs2iSt/<面板>.json`。按下节环境运行 `"$V" benchmarks/replay_pairs.py "$k" --count "$n" --reserve-unpaired --output "$D/$k.json"`，按表中尝试数设置各自的 `n`。

| 面板 | 原始回执 SHA-256 | 离线回放 SHA-256 |
| --- | --- | --- |
| db | `d8af5980a9b2354ad8cbfd76dbefbf596feba95a10a6f993e1c6c123030c5740` | `5e4191773cc7fc4c52be715644e878c0037e7469217934ac1cd9e2e9309b527e` |
| os | `e19cfb0e556820f4d7fa6735ad3d19da6acb7c4df82160d2acbc433ee0e6f660` | `18612cf93c152ea1ea2e4c3aa486a629b415e76acc602f021f7f4651baa56465` |
| alfworld | `0f076fdf01194b13a0c6cc26bc946e4e55ab1b1102c68f3f2ed0e5506abd812a` | `712db84111247a76f116a38f6799f8472aa7f0a88f1557b00ee492e6c7eb64bf` |

## 显式补查请求的收益与代价

在 `6ea1404` 逐项重放前 40 次。两轮均带 `--reserve-unpaired`，第二轮额外带 `--expand-requests`。仅依据已经可见的响应中记录的精确请求版本回查。未提供请求引用时不做推断。默认补查分数为响应分数的 0.85 倍，已入围的请求不加分。

| 面板 | 交付变化 / 有效 | 完整对 | 仅返回 | 相对推荐版丢失用户消息 | 累计字符 | 双侧回放秒数 |
| --- | --- | --- | --- | --- | --- | --- |
| DB | 0/40 | 1,211 → 1,211 | 6 → 6 | 0 → 0 | 1,461,873 → 1,461,873 | 85.38 / 72.10 |
| 常规 OS | 0/40 | 1,160 → 1,160 | 0 → 0 | 0 → 0 | 1,561,371 → 1,561,371 | 63.74 / 70.42 |
| ALFWorld | 11/40 | 1,212 → 1,253 | 51 → 0 | 0 → 2 | 1,802,440 → 1,802,065 | 249.46 / 247.91 |

ALFWorld 有 10 次交付的完整对增加。相对推荐版，挤掉的原消息从 361 增至 369 条。预留在组装阶段执行，扩展先改变了当时的排序。即使不放大预算，也可能挤走有价值的直接命中。后续用 `ebfdf82` 的 `--append-requests` 替代 `--expand-requests`，仅把管线的 `expansion_weight` 调为 0。两者互斥，均只允许在离线开发回放中选择。

`e10b7fe` 将定位信息改为批量读取，重跑第二轮。核对原件、SDK 指纹和 120 次逐步回执，除耗时外全部一致。DB、常规 OS、ALFWorld 批量读取前后召回 p95 分别为 161 → 148、161 → 126、667 → 468 毫秒。ALFWorld 的 p50 同时从 264 升到 317 毫秒。进程共享服务器，不能把端到端的时间差归因于某一处优化。两次原件分别在 `$B/receipts/links-6ea1404-6SvkAbnY/<面板>-{base,expand}.json` 和 `$B/receipts/pairs-e10b7fe-40-cUmyF9bM/<面板>.json`。

### 补查项的排序优先级

在 14 上检出 `ebfdf82`，重放三条完整开发序列。每轮同一批 416/421 次有效。两轮都有 `--reserve-unpaired` 和精确请求补查，只有 `expansion_weight` 从 0.85 改成 0。先核验两轮与原始推荐版的逐次查询和注入，再核对前 40 次与批量读取版的摘要。未使用答题结果挑选分数。权重为零时，直接命中排在补查项之前，组装器仍可按响应的位置成组。

| 面板 | 有效 | 被挤掉的原用户消息 | 完整对 | 仅返回 | 候选召回 p95 毫秒 | 两轮秒数 |
| --- | ---: | --- | --- | --- | --- | --- |
| DB | 148 | 6 → 0 | 3,416 → 3,413 | 74 → 75 | 448 → 401 | 334.96 / 301.97 |
| 常规 OS | 148 | 0 → 0 | 2,327 → 2,327 | 0 → 0 | 428 → 356 | 292.73 / 259.87 |
| ALFWorld | 120 | 85 → 0 | 2,676 → 2,583 | 0 → 0 | 870 → 1,249 | 793.85 / 852.40 |

默认补查分数在 DB 的 6 次和 ALFWorld 的 44 次请求里，共挤掉推荐版已交付的 91 条用户消息。只在补查后置的这一轮降到 0，不能推广为所有排序器的保留保证。完整对 8,419 → 8,323，减少 96 对，分别有 3 次 DB 和 40 次 ALFWorld 请求的完整对变少。ALFWorld 前 40 次的 2 条用户消息损失也消失，但完整对 1,253 → 1,250。OS 交付逐次不变。累计费用 19,007,634 → 19,009,122 字符。两轮相对推荐版挤掉的消息总数 4,489 → 4,495，降低补查优先级并未减少全部损失。

按全序列的 `n`，用 `--count "$n" --reserve-unpaired` 分别附加 `--expand-requests` 或 `--append-requests`，两轮均不开 `--reserve-complete`。14 上原件在 `$B/receipts/priority-ebfdf82-dUz3sKhD/<面板>-{expand,append}.json`，六份 JSON 按文件名顺序拼接的 SHA-256 为 `8dfee65043d44e1339a9713f10dd54f9243ee2775222a186da77dafdc3ee0802`。

## 预留已选中的完整交互

只比较完整对总量会掩盖已选交互被替换的情况。`19db9cc` 加入 `transitions`，在同一请求中按原轨迹、调用 ID 分别核对两端，用 `tool_pairs`、`result_only`、`call_only`、`absent` 表示完整、仅返回、仅请求和都未选中。两侧均未选中以及原生没有返回的调用不计入转移。逐项核对行、列和与原交付统计。新统计未改变旧版交付。

14 上 `4463c2e` 两轮均为 `--reserve-unpaired --append-requests`，只在第二轮加 `--reserve-complete`。核对有效配置，唯一差异为 `pair.compose` 的 `reserve_complete`。两轮各自与原始推荐版进行独立 SDK 回放，同一请求的推荐版摘要均匹配，第一轮逐项复现 `ebfdf82` 的低优先级补查交付。以下“原有”都指推荐版已经交付的工具对。每项从头回放，仍为前述三条开发历史共 416/421 次有效。

| 面板 | 原有完整对保留 | 全部完整对 | 仅返回 | 仅请求 | 完整对变多 / 变少的请求数 | 两轮秒数 |
| --- | --- | --- | --- | --- | --- | --- |
| DB | 1,043 → 1,169 / 1,169 | 3,413 → 3,409 | 75 → 68 | 91 → 87 | 14 / 19 | 74.48 / 73.28 |
| 常规 OS | 984 → 1,051 / 1,051 | 2,327 → 2,326 | 0 → 0 | 11 → 11 | 6 / 7 | 70.02 / 67.64 |
| ALFWorld | 106 → 107 / 107 | 2,583 → 2,583 | 0 → 0 | 7 → 7 | 0 / 0 | 148.40 / 145.10 |

原有完整对的损失从 194 降到 0。总数 8,323 → 8,318，20 次请求完整对增加、26 次减少。两轮均有 7 次倒序，均未挤掉原先已选的用户消息。相对推荐版，共挤掉的原消息从 4,495 条降至 4,308 条。每次仍按原 48,000 字符和 160 条预算，累计费用 19,009,122 → 19,008,848 字符。三项候选召回 p95 依次为 417 → 441、361 → 417、914 → 912 毫秒。三进程并行，正文完整批次均命中缓存。

| 推荐版的交付状态 | 第一轮去向 | 开启完整预留后的去向 |
| --- | --- | --- |
| 完整的 2,327 对 | 留下 2,133，移除 194 | 全部留下 |
| 只有返回的 5,847 对 | 补全 3,506，移除 2,331，仍缺请求 10 | 补全 3,428，移除 2,409，仍缺请求 10 |
| 只有请求的 4,544 对 | 补全 2,669，移除 1,776，仍缺返回 99 | 补全 2,550，移除 1,899，仍缺返回 95 |
| 原本均未选中 | 新选 15 对、65 个孤立返回、10 个孤立请求 | 新选 13 对、58 个孤立返回、10 个孤立请求 |

**如何解读。** 最终只剩 68 个孤立返回，其中 58 个是新出现的。原来单独交付的返回中有 2,409 个直接消失，不能当成全部补齐。举例来说，常规 OS 的孤立返回降到零，但其中 311 个实际被移除。独立预留只保护当前排序下未配成组的单条材料。完整预留只保护合法的一对一交互。多动作共用一条消息、已裁剪或关联标识冲突时不承诺成组。未在原生答题证明收益，默认仍关闭。

在 14 另用固定种子 202651、2,500 组不同候选排名与位置费用、四种开关组合验证 10,000 次，核对预算、条数、引用唯一性、预留和相邻先后。另有 3,588 次受保护的完整对检查。合成数据不计入上述分母。

按下节环境和全序列的 `n` 运行。每个面板先写 `append` 再写 `keep`。

```bash
args=("$k" --count "$n" --reserve-unpaired --append-requests)
"$V" benchmarks/replay_pairs.py "${args[@]}" --output "$D/$k-append.json"
"$V" benchmarks/replay_pairs.py "${args[@]}" --reserve-complete --output "$D/$k-keep.json"
```

14 上原件位于 `$B/receipts/preserve-4463c2e-Zvhbo8kg`。六份 JSON 按文件名顺序拼接的 SHA-256 为 `5150a3c8d74e4577c6f97ae6f8f3124784ea2e50e76327df3d3a78217fbe0996`。此前 `$B/receipts/transitions-19db9cc-A1A4deeJ` 为仅预留独立证据和叠加低优先级补查两轮，合并摘要为 `90de18b62e351ecdf8aa3933919bacee3433187b98a6dab62560cc924576693b`。新回放的时长和缓存计数会变化。

## 宿主计量下的整组交付

14 上使用 DBBench 和常规 OS 的完整开发轨迹，固定三版共同使用的全文、E5、RRF、低优先级请求补查、预留配置和 48,000 字符、160 条预算。研究候选额外通过 `measured.compose` 限制为 8,192 token，按原生适配器的证据渲染顺序计量。每次回放从空记忆起读完整历史，逐请求核对固定的推荐版交付摘要。模型、工具和裁判均未调用。此处比较交付完整性。

| 面板与实现 | 共同有效 / 尝试 | 完整工具对 | 仅返回 / 仅请求 | 相对同轮推荐版少交付的用户消息 | 召回 p50 / p95 毫秒 | 回放秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DB，`3fd0368` 单条计量及复核 | 148/151 | 2,103 | 98 / 54 | 2,638 | 217 / 403 | 70.83 |
| DB，`9411b84` 最终整组复核 | 148/151 | 2,102 | 0 / 9 | 2,638 | 230 / 417 | 71.65 |
| DB，`f992786` 整组计量及复核 | 148/151 | 2,115 | 3 / 10 | 2,590 | 220 / 409 | 70.17 |
| 常规 OS，`3fd0368` 单条计量及复核 | 148/150 | 987 | 40 / 57 | 1,735 | 213 / 365 | 67.86 |
| 常规 OS，`f992786` 整组计量及复核 | 148/150 | 998 | 0 / 2 | 1,685 | 243 / 402 | 73.31 |

DB 只增加最终复核时，101/148 次交付变化，其中 1 次少一个完整对。进一步把宿主预算按整组分配，66/148 次交付变化，12 次的完整对增加，无请求的完整对减少。OS 从旧版直接切到整组计量及复核，71/148 次交付变化，10 次的完整对增加，无请求的完整对减少。两项各一条连续历史，同一调用可跨请求重复计数。DB 新版仍有 3 次仅返回，保证适用于已经成功成组的候选。用户消息损失是相对未叠加 8,192 token 上限的原推荐版。回放共享服务器负载。实验沿用开发数据，保留为可选配置。

两项改动各有远程前后回归。第一项模拟后置筛选移除或截短返回。第二项验证超预算的成组证据不会先用一端占额度，挤掉后续独立证据。最终 185 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy 通过。首次回放脚本误把冻结产品会话当作核心引擎，两个进程都在第一次请求前退出。实际回放用正常 SDK 配置装配研究候选，继续用原冻结入口核验推荐版。

14 上的复现与原件位于 `$B/receipts/atomic-evidence-delivery-mfBnjAva`。三个 GitLab 检出分别为 `before`、`checkout` 和 `grouped`。离线汇总先核对输入数据、每次查询、共同有效标记、推荐版交付摘要及两侧生效配置，随后才汇总工具对和变化。

```bash
set -eu
B="$HOME/best-memory-eval"
D="$B/receipts/atomic-evidence-delivery-mfBnjAva"
"$B/venv/bin/python" -P "$D/compare-meter.py" "$D" db
"$B/venv/bin/python" -P "$D/compare-meter.py" "$D" os

cd "$D/grouped"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
OUT=$(mktemp -d "$B/receipts/metered-group-repeat-XXXXXXXX")
"$B/omni-venv/bin/python" -P "$D/meter-other-panel.py" "$B" "$OUT/grouped-db.json" db 151
"$B/omni-venv/bin/python" -P "$D/meter-other-panel.py" "$B" "$OUT/grouped-os.json" os 150
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `meter-other-panel.py` | `70301748b2369b25481d362aa80de3e6eba40ead5dbd62c17fdfbce13ef3576c` |
| `compare-meter.py` | `34e6ed7436ee1b5c9ad073c4ca1a4e599f35f0f7f060948edf40e5c38e58e38f` |
| `before-db.json` | `129deb47c9a37d10f8dfe0b2cdb6af4e36fc0983d273952a18a9729e2898297e` |
| `checkout-db.json` | `343c65cadf7cad99ac3457be60f9f9304478fbe2af4bc545ca483916ee7ade58` |
| `grouped-db.json` | `2b725fa6ca62c00ec862863008e4d55001d24a5a6d29dbb7fc9c61a9165caf8f` |
| `before-os.json` | `0c5f95f627fd2db5579423deb5c356f84608b71754cc48218d7e54b442bb7d90` |
| `grouped-os.json` | `26fbe69ff95889ed93e3d5a9d94769ab3f6169dd22ce069db0675050ca574304` |
| `comparison-db.json` | `a4aaf27a914ecad42ffbc81265789e9f5f3b1968ecca5820df99dd6d6a872f93` |
| `comparison-os.json` | `549ca6d0a342ca3bc69b4b384fa59ad6ce80f8498299f274d468428e037688e4` |

### 固定前史的 DBBench 原生筛选

14 上用 [237ef5c](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/237ef5cee19481bb04d76eb39e6b7d1b46bd3864) 跑第 11～15 道开发任务。先载入原开发回执的十道历史。每题结束后，两臂都只接收冻结原回执中的可见轨迹。在线答复、得分及未来轨迹不进入形成。两侧均使用同一 E5、8,192 token 宿主预算、模型和采样参数、官方 MySQL 8.0.44 任务及原生评分。对照在组装后移除整组声明，以复现旧版的逐条计量。预检中，两臂选材的全部十个摘要与相应的旧版和新版离线回执一致。两个版本分别先行 2 次和 3 次。

| 固定前史 | 共同有效 | 原生答对 | 模型请求 | 完整工具对 | 仅返回 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 逐条计量 | 5/5 | 3/5 | 19 | 133 | 3 |
| 整组计量及复核 | 5/5 | 3/5 | 19 | 133 | 0 |

两道题的选材发生变化，交付分别减少 54 和 74 token。一道两边均通过，另一道两边均失败。五对原生评分逐题持平。墙钟 133.403 秒。独立复放在同镜像重新运行了十条轨迹，核对 38 次原生动作、完整观察、终态、评分及首轮注入摘要，用时 25.130 秒，无模型请求。样本来自五张表，但共享同一条冻结历史，不能视作五个独立序列。此轮未观察到答题增益，继续保留可选配置。

原件位于 14 的 `$B/receipts/native-metered-db-iD9VmojX`。起初 DBBench 运行环境缺少分词器，借用同机对话评估环境中已验证的包目录后完成预检，原环境包保持原样。

| 14 上的原件 | SHA-256 |
| --- | --- |
| `native.json` | `63b7dce321d00640bd898b1e02cf5575f4a1a891451a711c1071fca19f90fc84` |
| `audit.log` | `e91fcc41994d0ae5696c9abbbc1b78e497bed6107bb76d8848e9cd25f99515cb` |
| `preflight-ready.log` | `e04a5cf65f03e9772d8105c3d8a998b3751e50fc8c9f22a996deaa331666c07b` |

```bash
set -euo pipefail
B="$HOME/best-memory-eval"
D="$B/receipts/native-metered-db-iD9VmojX"
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$D/tokenizer:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
inputs=(--root "$B" --offline "$B/receipts/atomic-evidence-delivery-mfBnjAva")
"$B/dbbench-venv/bin/python" -P benchmarks/answer_metered_db.py "${inputs[@]}" \
  --output "$D/native.json" --mode audit
```

要重新答题则由运行环境提供 `BEST_MEMORY_API_KEY`，将 `--mode` 换为 `run` 并使用新输出路径。端点沿用已核验的原开发回执。

## 在 14 复现

使用独立 GitLab 检出。以下为 `34c782f` 的离线命令。取 40 时也从头重放，不可跳到第 21 题。缓存、模型和数据都在服务器上。每次用新目录。

```bash
set -eu
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/paired-replay-XXXXXXXX")
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
for k in os db alfworld; do
  V="$B/dbbench-venv/bin/python"
  export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps"
  if [ "$k" = alfworld ]; then
    V="$B/venv/bin/python"
  else
    export PYTHONPATH="$PYTHONPATH:$B/product-e5-deps"
  fi
  "$V" benchmarks/replay_pairs.py "$k" --count 20 --output "$D/$k-plain.json"
  "$V" benchmarks/replay_pairs.py "$k" --count 20 --reserve-unpaired --output "$D/$k-reserved.json"
  "$V" benchmarks/replay_pairs.py "$k" --count 40 --reserve-unpaired --output "$D/$k-40.json"
done
```

每份文件含原始回执和协议的摘要、当前提交、两侧生效装配及指纹、逐次交付摘要、费用、耗时和变化计数，不含原始消息。下表为 `$B/receipts` 下的目录。文件按面板命名。

| 目录 | 用途 |
| --- | --- |
| `pairs-b21a355-20-hv0aQriP` | 首次配对 |
| `plain-34c782f-20-MibcjO2X` | 未预留 |
| `pairs-34c782f-20-1VlS5QMe` | 预留 |
| `pairs-34c782f-40-9EGHA2sw` | 延长同一历史 |

| 40 次回放文件 | SHA-256 |
| --- | --- |
| os.json | `012453e967426c60e118447769ed87b98064f5a9cbd39ce4f6f29535e5876a87` |
| db.json | `d5c21aa7bb49f91fa32eae18d30577b692386cabc40b883eb929e9ca6f082fb7` |
| alfworld.json | `0a1ed65e16837cc4c14ff2ec6e154f4c273dddc481fc13d36e9ae946d15daead` |

### 缩短重复回放

从 `bdcbd1f` 起，`replay_pairs.py` 默认复用同一机器、环境、编码器、模型清单、批大小与有序正文全部匹配的 E5 批次。两侧 SDK 的历史、索引和会话缓存仍然独立。只对公开开发数据使用，目录为 `$B/receipts/development-passages`。沿用正文批次摘要与向量文件校验。查询单独编码，不复用召回结果或判分。原生在线入口未开启此项。可加 `--no-passage-cache` 完全重算。

在 14 按 ALFWorld、常规 OS、DB 的顺序串行，各取连续前 10 次，均为 10/10 有效。每个面板依次跑首次复用、关闭复用、再次复用。三轮均开 `--reserve-unpaired --expand-requests`。表中为程序内部秒数，包含初始化、双侧索引和召回。旧版 `e10b7fe` 前 10 次与三轮的查询、选材、顺序、正文摘要和费用全部相同。

| 面板 | 首次复用 | 关闭复用 | 再次复用 | 首次新编码 / 复用段数 | 再次复用段数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ALFWorld | 37.55 | 65.36 | 9.49 | 325 / 325 | 650 |
| 常规 OS | 16.01 | 26.01 | 7.36 | 82 / 82 | 164 |
| DB | 13.37 | 21.35 | 6.55 | 68 / 68 | 136 |

同一批 30 次请求，关闭复用共 112.73 秒，首次 66.93 秒，再次 23.39 秒，比关闭复用少 89.33 秒（79.25%）。单次共享主机测量，不能据此估算线上答题或推理延迟。原件位于 `$B/receipts/cache-bdcbd1f-amxIHdOA/<面板>-{cold,uncached,warm}.json`。要核对热复用，两次运行用相同参数并写入不同文件，勿删除共享缓存。

## 原生答题

从 `5120ad7` 起，在开发档可单独选择 `--pair-events`。该选项只启用原始配对策略，不启用独立证据预留、额外扩展或会话复序。通过适配器接收可见调用标识的三个连续任务面板支持此命令。Full 拒绝实验装配。两轮之间要求提交、模型、工作机、题单、并发数和对照轨迹完全一致。固定原生对照，重新执行候选的完整工具链。报告首次历史分叉，并用实际发生的前史逐步核验注入。分叉后的得分代表整条策略路径，不能解释为相同前史下某次检索的净影响。

```bash
export PYTHONPATH=src:benchmarks
V="$B/venv/bin/python"
args=(--tier l2-5 --rotation 2026-W51-pairs --jobs 1 --panels alfworld)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/base" --output "$D/base-report.json"
"$V" benchmarks/evaluate.py "${args[@]}" --pair-events --reuse-from "$D/base" --output "$D/pairs"
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/pairs" --output "$D/pairs-report.json"
```

模型地址来自运行环境的 `MODEL_ENDPOINT`，令牌仅在启动时输入。两轮都通过核验后才读 `$D/pairs/paired.json`。

要隔离验证带保护的组装器，候选改用 `--evidence-plugin pair.compose:preserve`，推荐版和其他运行参数沿用上面的命令。该候选仅把 `budget.compose` 替换为 `pair.compose`，启用 `reserve_unpaired` 和 `reserve_complete`，从本次已核验候选中组装。两轮使用相同的检索通道、预算和提示词，均未启用额外的来源补查。旧 `--pair-events` 的配置仍可用于复算原回执。Standard 的 DB、常规 OS 和 ALFWorld 各按固定顺序从空状态执行前 20 题。

#### 带保护组装的固定历史复验

14 使用 `5437ca5` 和现有产品 v1 的完整开发轨迹，逐次重建推荐版原始注入。两臂在每次召回前看到相同的完整前史。只切换上述组装器，字符预算和条数相同。共复放 421 次请求，按原件判分保留 416 次共同有效请求。这条复验未生成新回答、执行工具或判分。

| 面板 | 共同有效 | 完整工具对 | 完整对倒序 | 只交付返回 | 含完整旧轨迹的请求 | 交付变化 / 其中换选材 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DB | 148/151 | 1,169 → 3,429 | 425 → 0 | 1,953 → 45 | 45 → 115 | 147 / 130 |
| 常规 OS | 148/150 | 1,051 → 2,326 | 305 → 0 | 520 → 18 | 39 → 70 | 143 / 129 |
| ALFWorld | 120/120 | 107 → 1,432 | 107 → 0 | 3,374 → 1,612 | 3 → 11 | 75 / 72 |

三项保留了原已交付的全部用户请求，候选共移出 3,862 条其他消息。孤立返回数减少既可能来自补全，也可能来自移除。工具对和轨迹会随不同请求重复计数。三条历史均只有一条有状态序列，不能据此推断原生任务成功率或估计跨独立序列区间。

按上文离线环境，从 `5437ca5` 检出运行 `replay_pairs.py "$k" --count "$n" --evidence-plugin pair.compose:preserve --output "$D/$k.json"`。为每项取表中原始尝试总数，独立进程并行，DB、OS 和 ALFWorld 分别用时 94.258、88.354 和 169.074 秒。召回 p50/p95 毫秒依次为 DB 227.63/490.70 → 238.11/531.46，OS 219.51/450.14 → 233.89/438.82，ALFWorld 558.34/868.72 → 579.04/938.49。回执在 `~/best-memory-eval/receipts/protected-pairs-fixed-history-CEebu2W8`。

| 原件 | SHA-256 |
| --- | --- |
| `db.json` | `9f63a0ed3a3325cc2db700acf2c78cb19668f74860df94f91a266bc52c697e87` |
| `os.json` | `d7b1bbc1cffb027fb998cd10a6c92319e1f0c664ce5916b44c019adf9dc95fe7` |
| `alfworld.json` | `a782c06d6b0a57d745c5e371e8f5dbdc5396b28448241a6d2753bd6654d0a06c` |

#### DB 和常规 OS 的带保护原生对照

14 在同一提交 `5437ca5` 按 `--tier standard --rotation 2026-W51-protected-pairs --jobs 1` 分别运行 DB 和常规 OS。每个任务保留原生工具、评估和连续的 20 题开发前缀。推荐和保护版都从空记忆开始积累各自的可见历史，候选只改用 `--evidence-plugin pair.compose:preserve`。SkillNudge 的 40 条原生对照轨迹逐项校验并复用，少发 179 次可计的对照请求。没有使用留出数据。

| 任务 | 共同有效 | SkillNudge | 推荐版 | 带保护组装 | 相对推荐版胜 / 负 / 平 | 推荐 / 候选调用 | 召回 p50 / p95 毫秒，推荐 → 候选 | 推荐 / 候选运行秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| DB | 20/20 | 14/20 | 15/20 | 14/20 | 0 / 1 / 19 | 80 / 83 | 59.67/82.15 → 61.91/98.26 | 570.693 / 446.236 |
| 常规 OS | 20/20 | 18/20 | 19/20 | 18/20 | 0 / 1 / 19 | 67 / 77 | 61.59/91.49 → 64.72/89.00 | 662.227 / 327.875 |

两项都从第 2 题产生交付变化。4 条实际前史的 80 次注入全部重建，冻结同一条前史时，换组装器在 DB 的两条历史上分别有 2、3 次换选材，在 OS 有 2、4 次。DB 第 4 题、OS 第 7 题是仅有的两次退化，分别在本题两条固定前史上都只改变了顺序，完整工具对数量与选材相同。两臂从第 2 题起已有不同轨迹，不能把退化单独归因于本题的顺序。两个任务各仅一条有状态历史，未估计跨历史区间。保留可选用法，推荐版维持原组装器。

在 14 执行本节开头命令时按上述参数分别选择 `--panels db`、`--panels os`，候选加 `--evidence-plugin pair.compose:preserve`。每个任务的两份 `screen_report.py` 结果通过原生回执校验。再用同一检出运行 `replay_pair_histories.py "$k" "$D/$k/base" "$D/$k/protected" --output <新路径>`，核对每条固定前史的注入与首个变更。原件在 `~/best-memory-eval/receipts/standard-protected-pairs-fOtSVODE`。

| 面板 | 原生配对 `protected/paired.json` SHA-256 | 同前史复核 `attribution/<面板>.json` SHA-256 |
| --- | --- | --- |
| DB | `c761a63494ff13f86aa6a23b6f3469a25c550a19aa8c9b091e40b550830bbf6b` | `8fde7b8f0dee460c91adecbc9ab85f2478315666cbe89383340088247591b504` |
| 常规 OS | `8fb4e60b9995afa728ed5ccd3f9f413c788ad6cbe6afdda5c92f2aa3ec8bb613` | `cb612d4d8cb8568de98ec678cefb1a07f8fe8b4845c0aef640d888325d90cf4e` |

### ALFWorld 连续五题

14 上沿用 [5120ad7](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/5120ad7b8d2fcb65dd21a70a72dd5a464d532fda) 的原始配对插件。没有开启后来加入的预留和请求补查。原生对照 SkillNudge 成功 1/5。推荐版成功 2/5，配对版成功 3/5。5/5 共同有效，第 4 题由失败变为成功，其他四题得分不变。只有 1 条连续序列，无法按独立组给出置信区间。**这一结果不能证明配对带来了提升。**

| 配置 | 通过 / 有效 | 候选调用 | 本轮对照调用 | 召回 p50 / p95 毫秒 | 墙钟秒 |
| --- | --- | ---: | ---: | ---: | ---: |
| 推荐版 | 2/5 | 111 | 132 | 125.9 / 254.3 | 4,447.732 |
| 配对版 | 3/5 | 72 | 0 | 100.0 / 129.5 | 87.526 |

首轮发生模型不可用和重试。第二轮复用全部 5 个 SkillNudge 对照，省去 132 次可计请求，候选仍重新执行整条任务序列。两轮第一题都用了 8 步，候选请求数分别为 12 和 8，原生单侧耗时 303.0 和 5.6 秒。服务负载、重试和实际步数均不同，墙钟差不能作为插件加速比。两轮合计 75 分 35 秒，超出 L2 的 1～5 分钟目标。

**历史何时不同**　只有第 1 题的前史完全相同，此时没有可注入的历史。第 2 题输入的历史已有工具 ID 差异，第 3 题起出现其他差异。第 2～5 题两轮的注入均不同。复用的对照轨迹一致，候选历史不能视为相同。

**固定前史后**　把每轮真实历史独立喂给两套 SDK，每次先核对原注入，再接收本题已完成的可见历史，不把打分或未来轨迹提供给 SDK。两个方向均重现了 5 次原注入。首题无变化，第 2～4 题只有顺序变化，第 5 题才改变选材。下表固定按普通 → 配对统计，无额外判分。

| 固定的前史 | 第 4 题完整对 | 第 4 题倒序 | 第 5 题完整对 | 第 5 题仅返回 | 第 5 题总消息 |
| --- | --- | --- | --- | --- | --- |
| 推荐版实际轨迹 | 47 → 47 | 47 → 0 | 11 → 47 | 51 → 0 | 77 → 98 |
| 配对版实际轨迹 | 46 → 46 | 46 → 0 | 44 → 49 | 8 → 0 | 100 → 102 |

第 5 题的两条路径都未通过。不能把孤立返回减少解释为调用全部补全，也不能用它推算得分。原件位于 `$B/receipts/l2-alfpairs-pkHmvLYE`。两份报告在原检出重复运行逐字节一致，配对报告逐字段相同。

| 文件或有效配置 | SHA-256 |
| --- | --- |
| 推荐版 | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` |
| 配对版 | `8509c7bbd4bf42f9ea8a3ee90c42ac2477114d9923ee8b1a750ee20e55b3bf41` |
| `base-report.json` | `045b7ab070ae03ef428f5b85751f3157c3b282e9400fb4514bb2e29ff9bd5148` |
| `pairs-report.json` | `6f17bf4d87bd23759f1b6602d0fa80456e31ddd34cdf6b0874a4fea5e18a577d` |
| `pairs/paired.json` | `de60a6b34d6e0cc6fd3d714ef201bd15b7cb875f30dace68ca327b686c8a20f2` |
| `$B/receipts/paired-histories-gH3Ubl3q/alfworld.json` | `ea8dff9caaf6a929377f64a5f37c5bce8423c7c485a9d9cd3fafce3e2e46e21a` |

**复算两条实际前史。** [replay_pair_histories.py](replay_pair_histories.py) 在 14 使用原提交的 SDK 和适配器。用 `-P` 避免脚本所在目录覆盖原提交的导入路径。新回放的计时会改变文件摘要。每份历史中 `steps.before` 指该轮真实运行，`steps.after` 指替换组装器后的同前史交付，`totals` 按策略名汇总。

```bash
B="$HOME/best-memory-eval"
A="$B/checkouts/evolution-ee24ad0ff0/benchmarks/replay_pair_histories.py"
cd "$B/checkouts/evolution-5120ad7b8d"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
D="$B/receipts/l2-alfpairs-pkHmvLYE"
T=$(mktemp -d "$B/receipts/paired-histories-XXXXXXXX")
"$B/venv/bin/python" -P "$A" alfworld "$D/base" "$D/pairs" --output "$T/alfworld.json"
```

### DB 与常规 OS 的跨任务复核

14 上复用同一个 `5120ad7` 检出，执行上面的原生答题命令，将参数数组换成 `args=(--tier quick --panels db os --rotation 2026-W51-pairs --jobs 2)`，另用新目录。只取 Quick 中的两个连续前缀，各 1 条开发序列。两轮的起始状态、配置指纹、候选与对照模型和判分协议与上节一致。两项各 5/5 有效，均为 0 提升、0 退化、5 持平，没有独立组置信区间。

| 任务 | SkillNudge | 推荐 → 配对 | 候选调用 | 对照调用 | 候选召回 p50 / p95 毫秒 | 面板秒 |
| --- | --- | --- | --- | --- | --- | --- |
| DB | 4/5 | 4/5 → 4/5 | 19 → 19 | 19 → 0 | 48.7 / 88.7 → 50.8 / 57.6 | 111.821 → 58.998 |
| 常规 OS | 5/5 | 4/5 → 4/5 | 20 → 22 | 23 → 0 | 51.5 / 57.0 → 61.3 / 73.7 | 260.814 → 50.812 |

两面板并行，墙钟 260.835 + 59.000 秒。复用 10 份 SkillNudge 对照，直接少用 42 次请求。两项均从第 2 题起前史不同，且差异超出工具 ID。独立复核两轮报告逐字节一致，配对报告逐字段一致。

**分别固定前史。** 两条 DB 轨迹各累计交付 27 个完整对，倒序均由 8 降到 0。两条 OS 轨迹分别累计交付 30、35 个完整对，倒序均由 15 降到 0。对每条固定历史，换组装器后首题仍为空，后续 4 次都只改变顺序，没有更换引用。每条历史均有 10 次被选中的调用在原生记录中没有对应返回，未按丢失计算。两种组装的原注入共核验 20 次。

三项合看，改善了工具请求与响应的相对次序。ALFWorld 单题上的原生收益没有在另两项复现，常规 OS 仍比 SkillNudge 少通过 1 题。维持可选，不升级推荐版，不为单项改参数。

原件位于 `$B/receipts/quick-dbospairs-pUrONL9q`。使用上节的 `A` 和环境，另设 `D` 为该目录。对 `db`、`os` 分别执行 `"$B/venv/bin/python" -P "$A" "$k" "$D/base" "$D/pairs" --output "$T/$k.json"`。两次同前史回放用时约 21 和 22 秒，不含原生答题。

| 文件 | SHA-256 |
| --- | --- |
| `base-report.json` | `e7a425d4404f910a995091df3bab63f2da69148ca56ba2cc1813c896d45e7422` |
| `pairs-report.json` | `ea6385936093a25bc79308542fbbc425602b35e1bd57101834c194490fa36167` |
| `pairs/paired.json` | `156c7931224508d559ac9081902783a468b473382271a0e75e3871ff72c46c58` |
| `$B/receipts/paired-histories-4KLLJtQY/db.json` | `569b6c343a98ecabad914dec35ee99e2bd00f640897d1282278d0738a94491db` |
| `$B/receipts/paired-histories-4KLLJtQY/os.json` | `34aef83768a9764cd172723062c0f8beabf2e1632310a82b714bffd0f166a1cd` |

## 补邻句在在线轨迹上的固定前史回放

在 14 用 `f7f3e1c` 重放公开产品开发回执的 421 次首轮注入。逐题重建推荐版摘要，然后用相同的已观察消息、E5、RRF、48,000 字符预算和 160 条上限比较可选 `retained_neighbor.compose`。比例固定为 90，逐题核对原选材前缀。没有重新调用模型、执行工具或读取留出。下表沿用原回执的共同有效范围，三项各只有一条连续历史。

| 面板 | 原生已有共同判分的请求 | 注入改变 | 完整工具对 | 返回在调用之前 | 仅交付返回 | 至少一条完整历史 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DBBench | 148/151 | 143 | 1,169 → 1,540 | 425 → 505 | 1,953 → 1,564 | 45 → 82 |
| 常规 OS | 148/150 | 143 | 1,051 → 983 | 305 → 298 | 520 → 351 | 39 → 39 |
| ALFWorld | 120/120 | 107 | 107 → 810 | 107 → 808 | 3,374 → 2,405 | 3 → 4 |

DBBench 同时出现更多完整工具对和完整历史。OS 的工具对减少。ALFWorld 新交付了许多工具对，其中绝大部分的返回仍排在原调用之前。邻句优先改变选材，不能保证工具交互按原序呈现。固定前史的离线变化不用于推算原生成功率。三个面的回放分别用时 83.657、77.893 和 164.184 秒。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/retained-neighbors-agent-trajectories-6fJ1wFw8"
O=$(mktemp -d "$B/receipts/retained-neighbors-agent-repeat-XXXXXXXX")
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for panel in db os alfworld; do
  "$B/venv/bin/python" -P "$D/pair.py" "$B" "$O/$panel.json" "$panel"
  cmp <(jq -cS 'del(.seconds)' "$D/$panel.json") <(jq -cS 'del(.seconds)' "$O/$panel.json")
done
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/pair.py` | `7041ee8d63372c3f5e7d3de7ac7d978f4f49aebaa8dffc9425a379b2a14c01b9` |
| `$D/db.json` | `77c0aeca0f1f5657d00902cdb66bfc318d69bc6dc49b1d9540da07b8824c5413` |
| `$D/os.json` | `92cbdc1e543bd38f8f703dc6afc01aa597c66fe19475a7275c9acdf261601392` |
| `$D/alfworld.json` | `847cd138c9cf1a32751fbcadd97458408acc9fe7bb24ee1737e63eadd0192f58` |

### DBBench 固定前史的原生复验

在 14 使用 `c996431` 复验开发序列固定第 76～80 题。两侧先读取原开发回执的完整 75 题前史，随后每题结束时只从同一个原始回执推进。推荐版 5 次初始注入均匹配冻结摘要，邻句版的 5 次选材均变化。两臂交替先行，共用原生 MySQL 8.0.44 环境、模型、采样、工具及判分。本轮只改变组装插件。

两侧各答对 **4/5**，逐题 5 平。推荐版与补邻句版分别发出 18 与 19 次模型请求，原生交互累计用时 38.786 和 44.902 秒，含生成及工具，不含前史重建和独立审计。新实例复算了 37 次原生动作、结果和全部首轮注入。尽管全开发历史的离线复验能看到更多工具对，本轮原生任务成功率持平，且仍来自一条已接触的开发前史。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/retained-neighbor-db-native-gILxUgHT"
cd "$B/receipts/lesson-cited-steps-sdk-oC1AD4O5/checkout"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/dbbench-venv/bin/python" -P "$D/driver.py" --root "$B" \
  --offline "$D/preflight.json" --output "$D/native.json" --mode audit
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/driver.py` | `99bc6aedf1e17e8f92b18cf5f1956e57ff7baead07de1eb39137ad72f0719906` |
| `$D/preflight.json` | `b780f94995a02b3308c0d4dbf83d1dabdfcbeed37ed58e8f9a1041165ea61ce6` |
| `$D/native.json` | `3b46485246ef8813328bb873ae23c9e270539a768a959ce0f5cc50338a128050` |
| `$D/audit.log` | `ce79fd632a954f7ff5cc420d9b02aab86f6eb493160e730b335e2da62f31d9a7` |

## 同一条请求包含多个调用

**开发轨迹复验。** 在 14 的产品 v1 原件里，DB 的 589 次调用中有 6 次来自 3 条共享请求消息。这 3 条消息各有两个调用、两个真实返回。OS 的 490 次和 ALFWorld 的 1,562 次调用都没有共用请求。用 `bb77547` 复算 DB 151 步，查询、推荐版及原插件交付摘要与[完整预留原件](#预留已选中的完整交互)逐次一致。原插件余下的 68 次仅返回和 7 次倒序都属于这三条消息在后续请求中的重复交付。归因复核耗时 90.253 秒。它们不能算成 68 个独立案例。

**接入。** [Python 示例](../docs/guides/retrieval.md#一条请求包含多个工具调用)用 `pair_ids` 保存请求中真实可见的调用列表。每条返回只保存自己的标识，能够确定父请求时携带 `request_ref`。不读取判分或后续消息生成请求字段。SDK `18cdc0f` 在所有成员都进入本次可见候选且关联无歧义时按原始顺序交付，原请求只占一次预算。适配器从 `b88aae2` 开始映射多个 ID。没有改变普通预算组装、模型或提示。缺端、版本冲突或只有片段时仍按独立证据处理。

**单因素与修订。** DB 对照侧使用 `18cdc0f`，其适配器尚未映射并行声明。初版 `7ed16ed` 已映射。两者的 SDK 一致。两次回放都用 `7ed16ed` 的脚本记录各条返回的状态。初版把整组均入选当作预留条件，丢了普通预算原有的 1 对。`1f4f587` 仅修正预留，当请求与任一响应已经成对时预留整组。若预留本身放不下则使用原始选择。仅 1 次有效请求的选材与初版不同。三轮均启用 `--reserve-unpaired --reserve-complete --append-requests`，未使用留出。各轮都重新验证普通推荐版原始注入。

| DB，148/151 次有效 | 未映射 | 初版 | 修订版 |
| --- | ---: | ---: | ---: |
| 普通预算原有的 1,169 对保留数 | 1,169 | 1,168 | 1,169 |
| 完整对 / 其中倒序 | 3,409 / 7 | 3,431 / 0 | 3,431 / 0 |
| 仅返回 / 仅请求，原始双方都存在 | 68 / 87 | 19 / 49 | 19 / 49 |
| 至少一次仅返回的请求 | 57 | 16 | 16 |
| 交付的调用在原轨迹中无返回 | 2,011 | 2,014 | 2,014 |
| 累计字符费用 | 6,640,044 | 6,635,348 | 6,635,485 |
| 召回 p50 / p95 毫秒 | 221 / 443 | 229 / 497 | 306 / 540 |
| 整轮秒数，含推荐版复核 | 80.117 | 84.927 | 100.413 |

**不只计算总量。** 与未映射侧相比，修订版改变了 68/148 次交付，16 次完整对增加，3 次减少。以下仅比较共享请求对应的每条原始调用，按两端精确版本和当前步骤对齐。

| 未映射侧的状态 | 修订版交付去向 |
| --- | --- |
| 仅返回 68 次 | 补全 3，移除 48，仍仅返回 17 |
| 仅请求 38 次 | 补全 21，移除 17 |
| 完整 26 次 | 保留 23，移除 3 |
| 两端都没有 446 次 | 变为完整 1，变为仅返回 2，仍未入选 443 |

因此孤立返回的减少主要来自删除。预留只保护同轮普通预算已经选中的完整调用，不能保证保留另一套插件额外选中的每一对。修订版相对普通预算少交付 2,413 条原消息，未丢已选用户消息。三轮程序并发负载不同，延迟只报告实测值。

**跨场景复核。** 对照为 `4463c2e` 启用相同预留和补查的归档，逐次核对完整历史、查询、普通预算及交付版本摘要。常规 OS 148/150 次、ALFWorld 120/120 次有效。两轮新版在这两项上均未改变交付。修订版 OS 召回 p50 / p95 为 267 / 395 毫秒，整轮用时 82.031 秒。ALFWorld 为 756 / 1,277 毫秒，整轮用时 196.669 秒。三项合计 416/421 次有效，只有三条有状态序列。旧 DB 三次、OS 两次失败未补跑。所有线上动作均来自原件，本轮没有重新调用答题、工具或裁判，也没有独立序列置信区间。不能推断任务成功率变化。

**合成检查。** `1f4f587` 用种子 20261215 生成 2,500 组候选，每个请求有 1～5 个调用，随机打乱返回与检索顺序。四种预留开关组合共 10,000 次，预算、条数、位置费用和无重复引用检查通过。9,216 次原有完整对保护检查及 8,596 次改变选择后的原序检查通过，用时 2.641 秒。同提交 141 项 SDK 测试、35 项评估测试以及 Ruff 和 mypy 通过，合计 13.020 秒。接入指南的单请求和并行请求两段程序在 `2e8b92d` 运行通过。

### 并行调用回放复现

在 14 的[回放环境](#在-14-复现)按面板选取解释器和依赖。DB 在三个检出依次执行，首轮通过 `-P` 固定脚本版本并从当前检出导入 SDK 与适配器。OS 和 ALFWorld 只运行后两轮，另与历史原件比较。每次换用独立输出文件。

```bash
A="$B/checkouts/evolution-7ed16ededd/benchmarks/replay_pairs.py"
D=$(mktemp -d "$B/receipts/shared-pair-XXXXXXXX")
for rev in 18cdc0f44c 7ed16ededd 1f4f587684; do
  cd "$B/checkouts/evolution-$rev"
  V="$B/dbbench-venv/bin/python"
  export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
  "$V" -P "$A" db --count 151 --reserve-unpaired --reserve-complete --append-requests \
    --output "$D/$rev-db.json"
done
```

用同一脚本替换为 `os --count 150` 或 `alfworld --count 120`，ALFWorld 按上文改用 `$B/venv/bin/python` 及对应依赖。比对原件、协议、尝试数、有效数和配置摘要。逐步核对 `query_sha256`、`before_sha256`、`valid`。向新版本比较时，在有效行校验 `shared_calls` 的键集合一致，按键统计各状态去向。按步骤计算 `after_sha256` 的变化。所有计数只用于离线复核。

| 14 上原件，同目录多文件按文件名升序拼接 | SHA-256 |
| --- | --- |
| `tool-groups-Nju4FkeP/stats.json` | `7f07301b4c0e09560ef1e5b852968352c7e9c398b2356e266a22bc8aeb6c1752` |
| `multi-pair-diag-tvLPEEmb/check.json` | `0b7a1c448b6ef5645808d64b1ae8cf282e79f4aa1a72b789881b02667a048876` |
| `shared-group-LNrrZIX9`，before-db 和三项 after 共四份 JSON | `3cd54a87140426e0ff272507da5f72ab968bb5533853409a92742cd6d3d81834` |
| `shared-keep-BJUgiaXw`，三项修订版 after JSON | `6d417ceae5e88eab66c9ffeee13811883d3fa30c1c8d1eb934bbf0165de139f9` |
| `shared-audit-aXts2nab/check.json` | `af127bbe18eb79dd95c9077a5ebf1d5da6280acedd475e0d3a203f32ee2488f2` |
| `group-contract-N9WdeyWa/counts.json` | `20ea89df4827303c46718b092fc40a1a175db76f34b5cca4be399edfdd3aa98a` |
