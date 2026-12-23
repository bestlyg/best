# MemoryArena 旅行历史的结构化证据交付

2026 年 12 月 15 日在 14 服务器，从旅行产品 v1 的 20 个开发组、18 份起始行程重建 145 次请求。每步只写入已经可见的原生计划和工具轨迹。两侧共用同一份完整来源、查询、全文通道、E5、RRF、48,000 字符、160 条及渲染。试验侧启用 [JSON 字段组](../docs/guides/retrieval.md#从结构化原文交付完整字段)，交付原生轨迹中的 `name`、`query` 和 `final_plan`，保留有值的可选字段 `is_base_person`。工具轨迹仍由完整来源保存和索引。没有使用后续计划、原生判分或旅行约束答案选材。

| 固定同一前史 | 推荐版 | 字段组 |
| --- | ---: | ---: |
| 至少交付一条历史 | 145/145 | 145/145 |
| 交付起始行程 | 130/145 | 145/145 |
| 交付最近一次记录 | 113/145 | 145/145 |
| 交付全部已有非空计划 | 49/145 | 145/145 |
| 计划累计交付次数 / 当时已有 | 324/554 | 554/554 |
| 字符合计，计入分隔符 | 4,761,723 | 1,501,138 |
| 召回 p50 / p95 毫秒 | 99.15 / 157.14 | 95.06 / 148.69 |

每次请求均改变交付，字符计费减少 68.47%。带倒序引用的请求为 119 → 125。13 条原生轨迹的最终计划为空，空计划没有计作一个完整产物。没有从历史记录中的得分推断计划是否正确。原文和版本由同一引擎核验。回放时独立解析选中的 JSON 字段，检查完整字段组、绝对区间、预算、顺序和实际交付摘要。双侧用时 48.331 秒，共复用 9,864 段原文向量，无答题请求。这个结果验证了计划交付，答题和约束满足率需要原生规划重新执行。

## 原生 Quick 配对

14 服务器用 `c1c9a6e` 执行 `2026-W51-json-fields`。6 位旅行者共同有效，1 个完整旅行组、1 份起始行程。字段组和推荐版使用同一模型、工具、任务顺序及原生评分，各自累积可见历史。字段组复用了同一份官方长上下文计划。

| 原生指标 | 推荐版 | 字段组 | 官方长上下文 |
| --- | ---: | ---: | ---: |
| SPS，约束满足率 | 48.41% | 83.77% | 89.68% |
| PS，旅行者计划完全通过 | 0/6 | 0/6 | 0/6 |
| SR，整组通过 | 0/1 | 0/1 | 0/1 |
| 原生模型步骤 | 15 | 19 | 12 |
| 模型输入 token | 135,496 | 225,553 | 510,022 |
| 模型输出 token | 170,102 | 127,784 | 135,367 |
| 候选交付正文，字符 | 17,340 | 76,256 | 无同口径计数 |
| 召回 p50 / p95，毫秒 | 111.23 / 140.76 | 106.01 / 159.64 | 无同口径计数 |

SPS 相对推荐版增加 35.36 个百分点，仍低于官方长上下文 5.91 个百分点。推荐版每次只交付起始行程。字段组逐步交付 1 至 6 条历史记录，增加了实际正文和生成输入。第 1 位旅行者共用相同的前史，从第 2 位起两侧历史已经分叉。独立复算原生提交及两轮共 24 条逐人判分，包含复用对照，并在字段组自己的前史上重建 6 次配对注入，均发生选材变化。单一行程无法估计跨组区间。

逐人复算原生约束字段，第 1 位由 13/13 降至 12/13。其余 5 位中 4 位改善、1 位持平，第 6 位由 0/9 提至 8/9。该变化包含前序规划不同对后续历史的影响。

推荐版和对照一共用时 4,368.413 秒。字段组复用全部 6 位对照，另耗时 1,964.976 秒。双侧候选原生执行分别为 2,315.78 和 1,947.50 秒，独立复核共 170 秒。原生步骤不含完整的 HTTP 重试计数。

同提交、同轮换批次的 Standard 在下节单独报告。4 组使用 4 份起始行程，其中 1 组和 Quick 重合，复用了该组的长上下文计划。

### Standard 推荐版与长上下文复核

4 组共 27 位旅行者已全部取得双方评分。14 按原提交 `c1c9a6e` 复算了 54 份原生评分和 27 次推荐版上下文。推荐版 PS 为 5/27，SPS 为 78.84%，SR 为 0/4。官方长上下文 PS 为 1/27，SPS 为 89.79%，SR 为 0/4。

原件 `travel-fields-standard-hoNxeStq/base/travel.json` 的 SHA-256 为 `5dcc5bb0c00624804af18777cf60215722bd01aca83a99e2c059972e2e88f0e4`，离线复核 `travel-fields-standard-audit-smDLcLNT/base.json` 为 `7359241c59c0c355c49a1c06837772d4fede70b3852bdadcbd014301ac949961`。按下方原生复验命令替换 `R` 为 Standard 目录并先执行 `base`，可以在实验臂运行期间单独复核这一阶段。

### Standard 字段组完整配对

在 14 用 `c1c9a6e` 和同一轮换协议完成 4 组、27 位旅行者，全部共同有效。字段组与推荐版使用同一模型、原生环境、任务顺序和评分，分别积累各自已结束的轨迹。字段组完整复用了 27 位旅行者的长上下文对照。独立复核两轮共 108 份原生判分和 54 次 SDK 上下文。再次执行配对比较，原版和复跑的 JSON 逐字段一致。

| 原生指标 | 推荐版 | 字段组 | 官方长上下文 |
| --- | ---: | ---: | ---: |
| PS，计划完全通过 | 5/27 | 10/27 | 1/27 |
| SPS，变更约束满足率 | 78.84% | 93.85% | 89.79% |
| SR，整组通过 | 0/4 | 0/4 | 0/4 |
| 去掉 Quick 重合组后的 PS | 5/21 | 10/21 | 1/21 |
| 去掉 Quick 重合组后的 SPS | 85.11% | 93.65% | 89.82% |

字段组相对推荐版 8 胜、3 负、16 平。PS 提高 18.52 个百分点，起始行程重抽的描述性 95% 区间为 [−15.38, +50.00] 个百分点。SPS 提高 15.01 个百分点，四组差异分别为 +5.56、+2.04、+18.04、+34.39，描述性 95% 区间为 [+3.80, +27.18]。仅有 4 份起始行程，差值可能受单组主导。与 Quick 重合的组覆盖 6 人，在本轮字段组 SPS 为 94.44%，推荐版 60.05%，复用的长上下文 89.68%。另外 3 组与本次 Quick 题单无交集，仍属于已登记的开发范围。

各组第 1 位旅行者的输入历史相同且都改变了选材 4/4。之后 23 位旅行者基于各自实际前序轨迹。独立复核另在字段组前史上恢复推荐版选材，27/27 次出现实际注入变化。这个结果测量完整运行的影响，包含交付差异经后续旅行者前史传递的效应。

| 开销 | 推荐版 | 字段组 | 官方长上下文 |
| --- | ---: | ---: | ---: |
| 原生模型步骤 | 60 | 71 | 54 |
| 模型输入 token | 762,512 | 604,519 | 1,888,714 |
| 模型输出 token | 525,908 | 304,368 | 442,655 |
| 候选交付，字符 | 812,853 | 292,677 | 无同口径计数 |
| 召回 p50 / p95，毫秒 | 101.39 / 160.31 | 100.22 / 147.65 | 无同口径计数 |

长上下文共 54 个原生模型步骤，其中 12 个直接复用自 Quick。推荐版及缺少的长上下文对照阶段用时 7,853.400 秒。字段组阶段复用全部长上下文计划，另耗时 3,758.654 秒。字段组的模型输入减少 20.72%，输出减少 42.13%，实际交付字符减少 63.99%，原生步骤增加 11 次。输入和输出量取自官方 usage，包含原生多步交互，步骤数不等同于 HTTP 尝试数。长上下文一列包含复用组当初的 token 开销。

#### 计划完全通过率的剩余差距

官方 SPS 对起始方案中被修改的字段计分，PS 同时要求保留应维持原值的字段，SR 要求组内所有人的计划都完全通过。按冻结原生计划重新逐字段归因。三侧均没有出现非空计划缺少日期的情况。

| 旅客结果 | 推荐版 | 字段组 | 长上下文 |
| --- | ---: | ---: | ---: |
| 完全通过 | 5 | 10 | 1 |
| 无可解析计划 | 0 | 1 | 2 |
| 仅变更字段出错 | 8 | 0 | 0 |
| 仅原本应保留的字段出错 | 6 | 13 | 18 |
| 两类字段同时出错 | 8 | 3 | 6 |

日期完整的计划中，字段组的变更字段错误从 29 降到 3，应保留的字段错误从 38 增至 64。按同一官方字段相似度标准比对已经交付的前序方案，推荐版有 18/38 个偏离起始值的字段与此前某位旅行者的已交付方案匹配，字段组为 58/64。这个比对说明错误值在当时的可见历史中经常有同值，无法单凭原生日志确认模型取值因果。扩大采样前，值得单独验证调用方如何区分应保留的基准版本与其他人生成的历史版本。字段诊断仅用于事后分析，本轮交付策略未读取参考值。

用下节的离线复现命令，将 `R` 指到 `travel-fields-standard-hoNxeStq`，并创建新的复核输出目录。起始行程分组、是否与 Quick 重合以及按分组的原生复算另见原件 `subgroups.py`。

| 14 服务器回执目录下的文件 | SHA-256 |
| --- | --- |
| `travel-fields-standard-hoNxeStq/experiment/travel.json` | `728d096270905d0f78247a8233c99773d46aa24e6603948ba2f354b044597914` |
| `travel-fields-standard-audit-smDLcLNT/experiment.json` | `c51ee460d4fdbb66174b2aa8e7d9f70ab80d8120a6c5af8b916ec2bcf9246850` |
| `travel-fields-standard-audit-smDLcLNT/paired.json` | `58e8afcdf15267ae889cad8bbe627a1dacc35ebb5d839ab774de4645bd2a254c` |
| `travel-fields-standard-audit-smDLcLNT/subgroups.py` | `b3bc853f80f256ecbeee152cdfe5295e0dcbed2554d7957c019cbb03b26d46f4` |
| `travel-fields-standard-audit-smDLcLNT/subgroups.json` | `a5a9b2710215e71ff61621c53b01c3f13e1ce0c607dc847e97a035f04b80f3fe` |
| `travel-fields-standard-audit-smDLcLNT/remaining.py` | `2353daa3d1c35f8ca93b96792faad1ccc613216400d9fb7e2a51d892727c1414` |
| `travel-fields-standard-audit-smDLcLNT/remaining.json` | `c6016f4e6a64f3aa7fce91c3a78dabeb9105883677b5c9dc94c7e2aa89410e38` |
| `travel-fields-standard-audit-smDLcLNT/previous_values.py` | `3bee397ca7003e5d98cd463aa416478131e736c42877b1c18a0dd83f9939cfae` |
| `travel-fields-standard-audit-smDLcLNT/previous-values.json` | `770ffe367262fd1359a57f0407d76088a50eb3d640a389168dd278cd31b71cba` |

## 区分起始行程和先前生成的版本

用 Standard 两侧各自真实可见的前史复算交付。检查只读取起始行程和已结束的历史产物。对于已交付的起始字段，按大小写和空白归一化后统计存在不同历史值的字段，每个请求的同一日同一字段最多计一次。

| Standard 的实际上下文 | 推荐版 | 字段组 |
| --- | ---: | ---: |
| 完整交付起始行程 | 26/27 | 27/27 |
| 交付的起始字段 / 当时可用 | 780/810 | 810/810 |
| 起始行程位于最后一条 | 26/27 | 27/27 |
| 同时交付起始行程及含不同值的历史版本 | 19/27 | 23/27 |
| 出现不同历史值的起始字段累计次数 | 227 | 385 |

字段组已有完整的起始行程，起始行程也始终在末尾。新实验只为交付内容增加来源标签。宿主通过原生交互自带的 `is_base_person` 判定基准版本，其他版本标为历史变体。标签由 `recall(overhead=…)` 计入原 48,000 字符预算，按实际返回的顺序渲染。两侧使用同一套字段区间，配置指纹额外记录角色标签。排序、原文、工具交互、官方评分及默认 SDK 装配保持原协议。通用接入见[标注基准版本和历史变体](../docs/guides/retrieval.md#标注基准版本和历史变体)。

14 在 `0927fde` 上用旧开发池的 20 个完整组、18 份行程、145 次固定历史比较字段组与角色标注。145 次实际渲染全部改变，来源、顺序、原文区间逐次相同。两侧都交付了全部 554 次当时可见的非空行程。计费字符 1,501,138 → 1,522,322（+1.41%）。召回 p50/p95 为 86.77/132.60 → 87.65/146.31 毫秒。用时 38.298 秒，复用 9,864 段原文向量，无答题请求。14 上 170 个 SDK 用例和 36 个评估契约用例通过，Ruff 和 mypy 通过。

| 14 的回执文件 | SHA-256 |
| --- | --- |
| `travel-authority-audit-Y3oThOx9/audit.py` | `e95893fe5c0738f3a0918c2aa2c99a0c1d33af0eee59bb7ba705483603f686e2` |
| `travel-authority-audit-Y3oThOx9/audit.json` | `ad4505886753bd18e6adc46fa47ddc1f3d5257c68b3200f2b8c913547e9b6c62` |
| `travel-role-labels-replay-q1RHkkCE/replay.json` | `8cbb69e5d89fbdb7b8464bbcf9ffca77affa232aaea5d8fcd6e28364bb77d431` |

离线复现沿用下节命令，在 `0927fde` 的干净检出把实验改为 `--evidence-plugin travel.source-roles`，脚本自动以原字段组为对照。

### 原生 Quick 的角色标注结果

14 用 `0927fde` 和固定轮换值 `2026-W51-source-roles` 跑完 1 个完整组。与 Standard 的四份起始行程无重合。7 位旅行者全部共同有效。先执行推荐版，再让字段组和角色标注两侧复用同一份 7 人的官方长上下文对照。

| 原生指标 | 推荐版 | 字段组 | 字段组加角色标注 | 官方长上下文 |
| --- | ---: | ---: | ---: | ---: |
| PS，计划完全通过 | 0/7 | 7/7 | 7/7 | 2/7 |
| SPS，变更约束满足率 | 69.05% | 100% | 100% | 100% |
| SR，整组通过 | 0/1 | 1/1 | 1/1 | 0/1 |
| 原生模型步骤 | 12 | 20 | 18 | 14 |
| 输入 token | 137,672 | 170,842 | 151,152 | 416,124 |
| 输出 token | 86,485 | 65,746 | 48,002 | 63,077 |
| 交付字符 | 230,797 | 71,256 | 72,260 | 无同口径计数 |
| 召回 p50 / p95，毫秒 | 105.20 / 179.63 | 106.28 / 142.50 | 99.71 / 129.57 | 无同口径计数 |

字段组相对推荐版 7 胜，角色标注相对字段组 7 平。两侧都未出现需要保留的起始字段错误。角色标注两侧从第 2 位开始基于各自前序轨迹。独立复核重建了 42 份逐人判分和 21 次上下文，在角色侧的同前史上逐次恢复未标注的字段组，7 次只改变渲染，来源、区间和顺序一致。推荐版与长上下文阶段用时 1,226.114 秒，字段组和角色标注各用 573.122、432.519 秒，三轮与配对验证合计 2,455.784 秒。角色侧的 token 更少，但只有一份起始行程，无法区分标签与后续轨迹、工具调用量的影响。角色标签继续由宿主按需使用。

| 14 的回执文件 | SHA-256 |
| --- | --- |
| `travel-source-roles-native-bx6dor8j/recommended/travel.json` | `b8b4d567a7c00c06533e938428de8f098b912659d23f0e81de644c576839d69d` |
| `travel-source-roles-native-bx6dor8j/fields/travel.json` | `f93e896cd0a64fda4b10ed149b4e7a8aa34fb361679f70c845379e15fa2e54e5` |
| `travel-source-roles-native-bx6dor8j/roles/travel.json` | `7a8614ca5616d008576f22af3a201bfb9eae6bd95aae7d5388fbadda88dad2b6` |
| `travel-source-roles-native-bx6dor8j/paired.json` | `31bf107c72b5bf2789ec4b64b210b4d4057c51e9183d7471e127a02db488fbdb` |
| `travel-source-roles-native-audit-MtGNPsM4/slots.json` | `a0021a6af6ce251744dba5758ab84a053cd2d128cc5a3a4da3451a1642d8e675` |

以下命令分别从同一完整起始行程运行各侧，再对照字段组和角色标注的回执。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-0927fde"
export PYTHONPATH="src:benchmarks" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
: "${MODEL_ENDPOINT:?Set MODEL_ENDPOINT to the model gateway URL}"
V="$B/venv/bin/python"
D=$(mktemp -d "$B/receipts/travel-source-roles-native-XXXXXXXX")
args=(--tier quick --rotation 2026-W51-source-roles --panels travel --jobs 1)
"$V" -P benchmarks/evaluate.py "${args[@]}" --output "$D/recommended"
"$V" -P benchmarks/evaluate.py "${args[@]}" --reuse-from "$D/recommended" \
    --evidence-plugin travel.fields --output "$D/fields"
"$V" -P benchmarks/evaluate.py "${args[@]}" --reuse-from "$D/recommended" \
    --evidence-plugin travel.source-roles --output "$D/roles"
"$V" -P benchmarks/compare_screens.py "$D/fields" "$D/roles" --panels travel --root "$B" > "$D/paired.json"
```

### 扩大开发配对

2026 年 12 月 16 日，14 服务器在 `c04571f` 上完成扩大开发轮的推荐版和原生长上下文。覆盖 20 个完整组、18 份起始行程，145/145 位旅行者共同有效。两侧使用同一 Qwen3.8 27B、温度 0 和相同工具、最多 30 个原生步骤及原生判分，各自积累实际轨迹。推荐版使用 48,000 字符和 160 条证据上限，原生长上下文使用其 120,000 token 上限。

| 原生指标 | 推荐版 | 官方长上下文 |
| --- | ---: | ---: |
| PS，计划完全通过 | 22/145 | 31/145 |
| SPS，变更约束满足率 | 78.60% | 93.11% |
| SR，整组通过 | 0/20 | 0/20 |
| 原生模型步骤 | 294 | 289 |
| 模型输入 token | 3,805,826 | 8,575,698 |
| 模型输出 token | 2,585,747 | 1,679,437 |

推荐版独胜 13 人、独负 22 人、持平 110 人，PS 与 SPS 分别低 6.21 和 14.51 个百分点。两侧墙钟共 41,370.886 秒，无原生对照复用。独立复核重建 40 份分组计划中的原生提交、290 个官方判分和 145 次推荐版证据交付记录。27 人 Standard 与本轮属于开发数据，正式验证仍按起始行程隔离。字段组在同一目录下继续复用这 145 份长上下文结果。

轮换值为 `2026-W51-travel-fields-dev-pool`。重跑原生阶段时，用上文前两轮命令并将 `--tier quick` 改为 `--tier dev-pool`，替换轮换值及检出，写入新的运行目录。以下命令只复算推荐版和原生长上下文的已保存结果，无模型调用。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/travel-fields-dev-pool-native-88ukgs0i"
OUT=$(mktemp -d "$B/receipts/travel-dev-pool-recommended-audit-XXXXXXXX")
cd "$B/checkouts/evolution-c04571f"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P benchmarks/replay_travel_screen.py \
  --root "$B" --run-dir "$R/recommended" --output "$OUT/recommended.json"
```

| 14 回执目录下的文件 | SHA-256 |
| --- | --- |
| `travel-fields-dev-pool-native-88ukgs0i/recommended/travel.json` | `7055ebf555309aad593bff1da25f690c445c4b7b390dbf76e5da1e0c822f8c24` |
| `travel-fields-dev-pool-native-88ukgs0i/recommended/summary.json` | `805f2fe022f07c477672405fd0168d6eec18149b2a60ac895e84d782b5b66c0a` |
| `travel-dev-pool-recommended-audit-8iCi3EVa/recommended.json` | `774f12841ae663672e149ce8e075f6c7237cd13310f3a17f3e6a57e77a6d94fb` |

v2 验证和最终测试预登记为 291 人（7 份行程）和 330 人（8 份行程）。正式阶段候选须先冻结，至少取得 100 对共同有效结果，同时报告独立起始行程数。[旅行行程划分与 Full 协议](evaluation-tiers.md#旅行组和起始行程的重合)

#### 扩大开发轮的错误类型

用官方逐字段判定重新归类这 145 对计划。推荐版有 60 人的计划出现变更字段错误，原生长上下文有 24 人。两侧分别有 10 人和 2 人未提交可解析计划，均未发现可解析但缺少日期的计划。变更字段与保留字段在同一计划中可以同时出错。

| 旅客结果或错误字段 | 推荐版 | 官方长上下文 |
| --- | ---: | ---: |
| 完全通过 | 22 | 31 |
| 无可解析计划 | 10 | 2 |
| 仅变更字段出错 | 12 | 4 |
| 仅应保留的字段出错 | 53 | 88 |
| 两类字段同时出错 | 48 | 20 |
| 可解析且日期完整的计划中，变更字段出错次数 | 100 | 28 |
| 可解析且日期完整的计划中，应保留的字段出错次数 | 537 | 448 |

推荐版的变更字段错误次数约为长上下文的 3.6 倍。分类使用已提交的计划和原生参考结果，只用于复盘。字段错误数无法定位一次具体的召回遗漏。沿用上节的检出与环境，把 `$B/upstream/MemoryArena` 加入 `PYTHONPATH` 后执行以下命令。脚本会用冻结回执核对全部逐人完全通过判分。

```bash
A="$B/receipts/travel-dev-pool-failure-types-HB1AXXbm"
PYTHONPATH="$PYTHONPATH:$B/upstream/MemoryArena" "$B/omni-venv/bin/python" \
  -P "$A/failure_types.py" "$B" "$R/recommended/travel.json" | cmp - "$A/recommended.json"
```

`$A/failure_types.py` 的 SHA-256 为 `c1261c69f2c80a37e9a2e2e0575e707477e7f8966f3c76ba8b209ccd767d200c`，`$A/recommended.json` 为 `61a51caa5996a90c20801a0a86df394acbe948c0477646a80be8ece3bcfef87a`。

#### 字段组的 145 人原生结果

14 上同一旧开发池的 20 个组、18 份起始行程、145 位旅行者均完成字段组的原生运行，145/145 有共同有效判分。两轮原生长上下文对照的 145 份记录逐项相同。字段组在 `c04571f` 上通过宿主声明的 JSON 字段进行交付，工具交互和原生评分沿用原协议。字段组及推荐版各自累积已完成轨迹，从后续旅行者开始可能经历不同的可见历史。

| 原生指标 | 推荐版 | 字段组 | 官方长上下文 |
| --- | ---: | ---: | ---: |
| PS，计划完全通过 | 22/145 | **31/145** | 31/145 |
| SPS，变更约束满足率 | 78.60% | **91.75%** | 93.11% |
| SR，整组通过 | 0/20 | 0/20 | 0/20 |

字段组相对推荐版 21 胜、12 负、112 平，PS 提升 6.21 个百分点、SPS 提升 13.15 个百分点。相对长上下文各胜 17 人、111 人持平，SPS 低 1.36 个百分点。字段组运行用时 14,529.026 秒，复用全部长上下文对照。召回中位数为推荐版 95.79 毫秒、字段组 95.74 毫秒。

字段诊断已经按官方逐字段判定重算。相对推荐版，无可解析计划从 10 降至 7，日期完整方案中变更字段错误次数从 100 降至 22，应保留的字段错误次数从 537 降至 414。145 人来自接触过的开发池。更新后的接触检查仍在 14 上记录到 v2 验证与最终测试分别保留 7 份与 8 份起始行程，未匹配到该登记范围内的既往使用。此检查不证明其他环境的独立性。推荐配置和正式验证划分不因本轮开发结果改变。

原生配对复核已在 14 结算。在字段组的同一条可见前史上重跑两种 SDK 配置，145/145 次的选材与最终注入都发生变化。没有观察到只改变顺序的请求。比较两条真实轨迹时，从每组第二位旅行者开始，可见历史均不同，共 125 次。按 18 份起始行程整体重抽，PS 差的描述性 95% 区间为 −3.36 至 +16.67 个百分点。

另在原生检出 `c04571f` 从原件独立复算了字段组运行的 145 次 SDK 交付和 290 次原生判分。20 组均有效，字段组与官方长上下文分别有 31/145 份计划完全通过，SPS 为 91.75% 与 93.11%。复算使用已记录的可见轨迹，无新生成请求。 同一审计目录的 `compared.json` 复算推荐版与字段组的配对结果，与原回执的有效数、独胜独负、计划完全通过率及同前史复核逐项一致。

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `travel-fields-dev-pool-native-88ukgs0i/fields/travel.json` | `7d2d02775c874a14dd996e4b7a1b8f0a51e51a533ef8e9ed01e5f3c1ab268298` |
| `travel-fields-dev-pool-native-88ukgs0i/fields/summary.json` | `b01f8b1f0e216183fc19ed0bac1f675054b7debd774dc9dd62a15bffc6f1f947` |
| `travel-fields-dev-pool-native-88ukgs0i/fields/paired.json` | `6df72cfa3b6fb70ecda1e2faef8885bd9b0dfdae2bc4cc43b6607aac5fd0782c` |
| `travel-fields-dev-pool-final-audit-FsDd3xCK/fields.json` | `66d601aaf382e62364960f2784d1e68dbb3d3f268c5b51715ca4f2382be8abb3` |
| `travel-fields-dev-pool-final-audit-FsDd3xCK/compared.json` | `b1d7df7e8374c9d3688ce1697535137f9f22aec240d89963ed56c44f55407903` |
| `travel-fields-dev-pool-diagnostics-iErx4rMt/fields-error-types.json` | `67a9e457e573b05dc421438c19c1ce1be8836aaa435a241c857db5333c83a3dc` |
| `travel-fields-dev-pool-diagnostics-iErx4rMt/current-exposure.json` | `ca6f8bd3c2addf86da1f6625e8a72f1abdbcd06143d4afbf60bc65cff93811d4` |

#### 来源连接绑定的证据回放

SDK 提交 `7e79084` 为 `json.fields` 增加 `connection_ids`。混合来源的 SDK 测试覆盖两条具有相同字段名的 JSON 来源，指定连接返回字段原文区间，其他连接返回原文。14 上的 SDK 测试 206 项、评估契约测试 37 项均通过，Ruff 和 mypy 检查通过。

在 14 用同一份原生回执恢复 20 个组的可见历史，固定每次请求已交付的来源。全局投影、限定 `inline` 连接的投影和归档区间三者逐项相同，覆盖 **145/145 次请求、606 次来源投影**，墙钟 7.612 秒。这一步同时核对记录中的历史摘要、来源顺序和上下文摘要，不请求答题模型。结论适用于字段投影回归，原生分数沿用上节。

另用 `product-v1-travel-dev.json` 的固定前史重跑两侧 SDK。限定 `inline` 后，145/145 个配对的完整交付记录与 `028b00b` 的归档逐项一致，包括召回顺序、绝对区间、预算和交付摘要。运行用时 58.581 秒，复用 9,864 段向量，未新编码或调用答题模型。这批固定前史来自较早的推荐版轨迹。

在字段组自己的原生轨迹上另行从空记忆逐步重放。限定 `inline` 后，20 个组的 **145/145 次 SDK 交付**与字段组归档逐项一致。重建向量和召回共用时 683.423 秒。继续使用下方的同一条命令，将最后一个参数 `projection` 改为 `recall`。归档 `$R/recall.json` 的 SHA-256 为 `da332167776a039433ade87d9859ee27bfc1931b2bc857e5770118617a6dcfbf`。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/travel-json-scope-7e79084-zQCgXxMp"
T="$B/receipts/travel-fields-dev-pool-native-88ukgs0i/fields"
cd "$R/checkout"
PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps" PYTHONHASHSEED=0 \
  "$B/omni-venv/bin/python" -P "$R/replay_scope.py" "$B" "$T" projection
```

`$R/replay_scope.py` 的 SHA-256 为 `8ca2c539fb562489e43bd7d28de30142610ace23dca98142d46ed5573a39c361`，`$R/projection.json` 为 `dce72e377ba8f20a7f083733fc9d1ba63573973df5c2204d9888ac9b94251ecf`。

上述 SDK 回放归档在 `$R/cached-original-history.json`，SHA-256 为 `a1406a0640d0a7ea6d38fbec723a2ce3bab88d7f0362892a68eca7b295fea847`。沿用下节 `replay_travel_evidence.py` 的模型和正文缓存，在独立进程中把 `connection_ids=("inline",)` 加入 `product_baseline.TRAVEL_FIELD_OPTIONS`，调用 `replay(root, TRAVEL_FIELDS)`，逐条对照下节 `028b00b` 归档的 `steps`。

#### 扩大开发池中仍应保留的字段

用官方判定函数从两臂原生提交中识别应保留的字段错误。只统计日期齐全、起始行程含参考值的错误字段，再用官方相似度判断错误值是否也出现在同日同字段的先前行程。先前计划的来源编号必须小于当前请求编号，实际交付由该臂回执核对。

| 字段错误的事后观察 | 推荐版 | 字段组 |
| --- | ---: | ---: |
| 应保留的字段错误 | 537 | 414 |
| 其中起始行程也已交付 | 422 | 414 |
| 其中起始行程已交付，错误值也与已交付的先前计划相符 | 232 | 362 |

字段组剩下的 414 个错误都伴随起始行程交付。362 个错误值与已交付的先前计划相符，49 个没有匹配到先前计划，3 个缺少提交值。相似度只能描述值的重合，无法确定模型取值来源。两臂各自生成后续历史，字段计数也不能视为独立旅行者配对。这个现象将后续验证的重点放在如何保留不同来源和版本的归属。

在 14 服务器的同一 SDK 检出中复算，不调用生成模型。命令沿用上节路径，`$D/base` 和 `$D/experiment` 分别指向旧开发池的推荐版和字段组原件。

```bash
D="$B/receipts/travel-pool-stable-fields-zK8dtvip"
PYTHONPATH="src:benchmarks:$B/arena-deps:$B/upstream/MemoryArena" PYTHONHASHSEED=0 \
  "$B/omni-venv/bin/python" -P "$D/base_available.py" "$B" "$D" | cmp - "$D/base-available.json"
```

`$D/base_available.py` 的 SHA-256 为 `b9c5dccdde1d5882c1430eebe937a1d2eef75eb7f7346fd4e72220a548a30903`，`$D/base-available.json` 为 `b07bb3b7ba97e1ab4b0d3bfb9cb73965136b049a3e6e12214a80b606118f1d65`。

### 角色标注扩大开发轮的中断记录

2026 年 12 月 16 日，14 服务器在原 `c04571f` 检出上运行相同的 20 个开发组。角色标注侧在原生 `chat_with_tools` 收到 `openai.APITimeoutError` 后退出，墙钟 3,971.199 秒，配对复核进程也退出。复用的长上下文原件保有 20 组、145 人，角色标注侧落盘 6 个完整组、42 人的原生规划日志。正式回执只保存了运行协议，未写入任何已结算的配对。

这 6 个组的工具轨迹和计划仍可用于故障复盘。上游日志只打印交付记忆的前 2,000 字符，且中断前的完整交付记录只在进程内保存，无法据此逐人核验实际送入模型的正文。保留原件和全部失败，不把日志中的 42 人纳入准确率、已有字段组的 145 人成绩或独立验证。重试须沿用原任务、同一模型与原始评分，另设目录。

| 14 上的 `travel-roles-dev-pool-native-J1P5vh2v/roles` 内文件 | SHA-256 |
| --- | --- |
| `travel.json` | `92969a985818b3d25f7f1b227170b456dbcbb9226acf3ddae2013bdc169db87e` |
| `summary.json` | `f2cf8b63be4deab652357bd5bc8cd2ed22063f7134c145e390f3af300ecea5da` |
| `travel.log` | `c8744f4e7b7b87123e78238964b9a89d31dc3e5e2da4b4c6f2f1ea86b2031148` |

### 从未完成的开发轮恢复完整组

旅行开发轮在返回每次召回结果前，将原始问题、可见历史链、来源区间及实际交付的摘要原子写入 `travel-native-logs/development-deliveries.json`。原生规划仍由上游执行。用同一提交、模型、题单、插件和对照配置，在一个新目录重启时，可以重新核验已完成组的资料并复用候选轨迹。提交摘要与源码、数据和配置有任何差异时，直接停止恢复。没有完成的组从起始行程重新执行，不接续中断的 Agent 状态。只在开发轮使用，后续原生判分继续覆盖整批。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/travel-recovery-XXXXXXXX")
"$B/venv/bin/python" -P benchmarks/evaluate.py --tier dev-pool --panels travel \
  --rotation 2026-W51-travel-fields-dev-pool --jobs 1 --evidence-plugin travel.source-roles \
  --reuse-from "$RECOMMENDED_RUN" --resume-travel-from "$INTERRUPTED_RUN" --output "$D/roles"
"$B/omni-venv/bin/python" -P benchmarks/replay_travel_screen.py \
  --root "$B" --run-dir "$D/roles" --output "$D/recovered-audit.json"
```

`RECOMMENDED_RUN` 指同版本已核验的推荐版对照，`INTERRUPTED_RUN` 指带有交付检查点的未完成原生轮目录。沿用本轮同一服务器的网关和令牌注入方式。恢复回执标出原回执摘要、复用组及原生计划摘要。复核的总步数含恢复组，新增步骤与本次模型费用分开记录。一次中断前的未结算请求和开销仍归原失败回执。

在 14 服务器验收 `ac35d813311c1d4c2c14220b651d25ed421c803c`。从已验证的字段组原件构造开发中断检查点，恢复了一组 7 人的原生计划与交付，截断的另一组被留给下次完整执行。篡改交付正文摘要时恢复被拒绝。另用真实 HTTP 记忆适配器核对写盘的摘要与响应正文一致。该检查用时 13.299 秒。

随后模拟在整批规划结束、汇总前中断，从已归档的 **20 个完整组**恢复 **145 次记忆交付**与原生计划，重新合并候选提交，按官方评分复算 **290 个判分**。逐人结果和 PS、SPS、SR 均与原件一致，墙钟 8.554 秒。两个验收均无新增模型调用，分数仍归原字段组的开发轮。通过 208 项 SDK 测试、41 项评估契约测试、Ruff 与 mypy。Full 派发在创建输出目录前拒绝恢复参数。

| 14 上的复核原件 | SHA-256 |
| --- | --- |
| `travel-checkpoints-ac35d81-buUNJPAZ/trial.py` | `178988a3cbdca91c56e5363c0415293ca6f467a68b1df9f1f98abe9f056a0754` |
| `travel-checkpoints-ac35d81-buUNJPAZ/trial.json` | `245084c159ce0898aea5b3c358b48bb35210142067919f22eef184fb6cf46baf` |
| `travel-recovery-native-audit-CyL3F6rM/recovery.py` | `6ac0ff25cb7102cde01bc21b6b70926e5ad8a07bd67209a5b5793ca729f2dc98` |
| `travel-recovery-native-audit-CyL3F6rM/recovery.json` | `1abb8f92a22baa2cbe94d07ae16f3c46a2c3e18e445140820e66303a1e6d3fe6` |
| `travel-checkpoint-gate-2YVmd8vD/gate.log` | `79b4a83f3cdcd242823da7dc08c1b615b665fc1570fe5cd1856de61712e9fd34` |

将复核输出写入一个新目录。以下检查量级为一组真实轨迹加一组截断轨迹，以及独立的 20 组完整恢复。计时因运行环境会变化。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/travel-checkpoints-ac35d81-buUNJPAZ"
F="$B/receipts/travel-recovery-native-audit-CyL3F6rM"
O=$(mktemp -d "$B/receipts/travel-recovery-recheck-XXXXXXXX")
mkdir "$O/one" "$O/all"
cd "$A/checkout"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
V="$B/omni-venv/bin/python"
env -u BEST_MEMORY_API_KEY -u OPENAI_API_KEY "$V" -P "$A/trial.py" "$B" "$O/one"
env -u BEST_MEMORY_API_KEY -u OPENAI_API_KEY "$V" -P "$F/recovery.py" "$B" "$O/all"
```

## 旧版约束差距来自哪里

在 14 上按[冻结版旅行开发回执](product-baseline.md#memoryarena-旅行开发复核)复算。对 143 位有变更约束的旅行者，用官方 `find_constraint_slots` 和 `check_slot_pass` 重算每人约束满足率。按原生组内与组间等权计算，把每人的配对差按两侧原生日志末步 `final_output` 是否为空分组。四项贡献之和等于官方 SPS 的 −10.87 个百分点。

| 官方长上下文的计划 / 推荐版的计划 | 人数 | 推荐版 SPS 差距的贡献，百分点 |
| --- | ---: | ---: |
| 都非空 | 122 | −7.60 |
| 非空 / 空 | 11 | −7.49 |
| 空 / 非空 | 8 | +4.23 |
| 都空 | 2 | 0.00 |

推荐版最终计划为空的 13 人中，1 人达到原生步数上限，1 人的旅行轮次记录了错误。仅补齐没有交付的历史计划，仍需验证是否能改善两侧都生成计划时的约束满足率。分解描述同一开发面板的差距，无法定位约束错误由哪一次交付造成。

对推荐版未满足的 175 个变更约束，再检查请求发生前的计划正文。用 `travel_inputs` 恢复历史，用官方 `parse_plan_text` 及 `check_slot_pass` 在相同日期和字段上查找显式匹配，再与字段回放 `steps[*][*].order` 逐次对照。33 个约束的匹配计划仅在字段组回放中交付，9 个两侧均交付，133 个在当时可见的计划里没有同日同字段匹配。这里只检查计划正文，工具观察和查询中的线索未计入。先前计划的值可能属于其他旅行者。参考答案只用于事后判分诊断，未参与任何一侧的检索或生成。

## 复现

在 14 使用 `c1c9a6e` 检出和官方旅行的原始开发回执。所有阶段使用不同输出目录。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-c1c9a6ed3b"
export PYTHONPATH="src:benchmarks:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
D=$(mktemp -d "$B/receipts/travel-fields-replay-XXXXXXXX")
"$B/omni-venv/bin/python" -P benchmarks/replay_travel_evidence.py --root "$B" \
    --evidence-plugin travel.fields --output "$D/replay.json"
```

原件 `travel-fields-replay-dhINI1ZX/replay.json` 的 SHA-256 为 `c9b93fba99d83c4869fc6b355749aade7d5bad782f9de51a5e573aebc22db9aa`。旅行产品原始回执 `product-v1-travel-dev.json` 的 SHA-256 为 `7909930deef35115c19cbec84b8ffb7881d68cd405c7a7d2492c6282296a0921`。

在 `028b00b` 上重新运行同一命令，验证限定整份原文可见后才投影 JSON 字段的修复。145 次回放逐次比较 `steps`，两侧选材、顺序、绝对区间和交付摘要与原件相同。复验耗时 39.733 秒，165 项 SDK 单元测试在 14 上通过。新回执 `travel-fields-complete-source-g80uhxq7/replay.json` 的 SHA-256 为 `9200d927b388e399b60af8e03008f6f5d683011722788c4afa5bef6d96fd23cb`。

`a78b1b1` 允许跳过自定义通道命中的空正文。同一查询中，旧版报 `Invalid text span`，新版仍交付合法 JSON 的原文字段，空正文可通过其引用直接回读。整套 165 项 SDK 测试在 14 上再次通过。旅行复验耗时 44.123 秒，145 次 `steps` 与原件相同。回执 `travel-fields-empty-source-YfSBwCN1/replay.json` 的 SHA-256 为 `4d14f805d449b6c856972dac62791f9b226ce6d22e366c1a5b1bdb4d508e296b`。

原生开发轮固定 `2026-W51-json-fields`、Quick 的完整旅行组。在原生交互和计分不变的条件下，先生成推荐版及官方长上下文，再复用已核验的长上下文运行字段组。两侧的 SDK 独立积累可见历史。启动时从终端输入模型令牌，运行地址由宿主传入 `MODEL_ENDPOINT`。

```bash
V="$B/venv/bin/python"
D=$(mktemp -d "$B/receipts/travel-fields-native-XXXXXXXX")
args=(--tier quick --rotation 2026-W51-json-fields --panels travel --jobs 1)
"$V" -P benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" -P benchmarks/evaluate.py "${args[@]}" --reuse-from "$D/base" \
    --evidence-plugin travel.fields --output "$D/experiment"
"$V" -P benchmarks/compare_screens.py "$D/base" "$D/experiment" > "$D/compare.json"
```

原件目录 `travel-fields-native-RBPdFRZu`。按同一检出，可在新的审计目录独立复算两次官方评分和字段组注入。

```bash
R="$B/receipts/travel-fields-native-RBPdFRZu"
OUT=$(mktemp -d "$B/receipts/travel-fields-native-audit-XXXXXXXX")
for side in base experiment; do
  "$B/omni-venv/bin/python" -P benchmarks/replay_travel_screen.py \
    --root "$B" --run-dir "$R/$side" --output "$OUT/$side.json"
done
"$B/omni-venv/bin/python" -P benchmarks/compare_screens.py \
  "$R/base" "$R/experiment" --root "$B" > "$OUT/paired.json"
```

| 14 服务器回执目录下的文件 | SHA-256 |
| --- | --- |
| `travel-fields-native-RBPdFRZu/base/travel.json` | `41a23b76d0d5aabc7d7fe86f0759b035aafad8f7fc66532ac589c0357f29ee8f` |
| `travel-fields-native-RBPdFRZu/experiment/travel.json` | `b52bf77f6b2ce05e452b4e706db029894ded03e2de0d1562f9f278b3ec5cc8c3` |
| `travel-fields-native-RBPdFRZu/experiment/paired.json` | `b7faf0e5d96f0d48d64ec6e8ef0b6c0e34056594c4c2729aac1753c7ac35bd74` |
| `travel-fields-native-audit-LkPczmqp/base.json` | `af27030433d038090cb23d6d253c2d62857ee84dd9ab36eaf54f1211ad308a01` |
| `travel-fields-native-audit-LkPczmqp/experiment.json` | `bc180e5a6f2b2174e6f0722c072239a4f9c790ab80eeeb6742e6d546ec82902b` |
| `travel-fields-native-audit-LkPczmqp/paired.json` | `69fa3661dce4229e5d77a59c84faa7df3e53fbb6271f7599039cedd34d4098ef` |

