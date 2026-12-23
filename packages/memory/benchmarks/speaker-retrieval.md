# 发言人字段与对话检索

**开发结论**　保留[可选的 speaker.bm25](../docs/guides/retrieval.md#让发言人参与全文检索)，推荐配置不变。LoCoMo 的 15 题中，完整交付全部标注消息的题数由 10 增至 11。成本是替换 201 条引用。LongMemEval-S 有 20 次查询未匹配发言人，修订版逐次保留原选材及交付顺序。消息覆盖不等同于答题准确率。

## 两个版本的同题离线对照

在 14 上从 GitLab 分开检出 `eb99265` 和 `cdd0f16`。每版均独立运行推荐版及只替换全文通道的实验组。两版推荐组的选材、交付摘要逐题相同，第一批还与[原始 Quick 对话轮换](evaluation-tiers.md#quick-对话轮换复核)一致。使用完整历史、同一 E5、RRF、160 条和 48,000 字符。标注在交付后用于计数。两批 40 次请求全部有效，没有答题或裁判调用。

- 初版将发言人计入词频、文档频率和长度。即使查询没有匹配任何可见发言人，正文的长度归一化也变了。20 次 LongMemEval-S 查询中 2 次换了选材，另 15 次只改变顺序。
- 修订版只把发言人计入词频和文档频率。原文和所有坐标保持不变。20 次 LoCoMo 查询均有发言人词元匹配，与初版相比，17 次换了选材，全部 20 次上下文改变。Quick 少命中 1 条标注，完整题数相同。另在两个空间各 120 条合成来源上复核 64 组无匹配查询，分数、顺序及区间均与普通 BM25 相同。

下表的命中分母按每次请求可定位的标注消息计数。最后两列仅比较同版推荐组与修订版。新增与移除按请求累计。

| 批次 | 题数 / 完整历史 | 完整消息，推荐 → 初版 → 修订版 | 全部消息完整的题数 | 新增 / 移除引用 | 召回 p50，毫秒 |
| --- | --- | --- | --- | --- | --- |
| Quick LoCoMo | 15 / 8 | 19 → 22 → 21，分母 27 | 10 → 11 → 11 | 201 / 201 | 142.2 → 139.2 |
| Quick LongMemEval-S | 15 / 15 | 21 → 21 → 21，分母 22 | 14 → 14 → 14 | 0 / 0 | 169.4 → 176.5 |
| L3 LoCoMo | 5 / 4 | 8 → 8 → 8，分母 8 | 5 → 5 → 5 | 73 / 73 | 153.2 → 130.5 |
| L3 LongMemEval-S | 5 / 5 | 8 → 8 → 8，分母 8 | 5 → 5 → 5 | 0 / 0 | 173.7 → 160.8 |

两批 LoCoMo 没有重复问题，4 份完整历史重复。LongMemEval-S 有 1 题和 1 份完整历史重复。两批都是开发数据。Quick 和 L3 仅运行两个对话面板。初版 Quick 两侧耗时 32.509 和 33.015 秒，L3 为 236.955 和 25.136 秒，其中推荐组新编码 3,018 段。修订版全部命中正文缓存，Quick 为 32.643 和 33.092 秒，L3 为 25.305 和 25.619 秒。两版相对各自推荐组均未移出标注消息。

**遗漏原因**　按版本重新执行 Quick 两通道，先核对来源、区间、选材、渲染和预算遍历顺序，再接入标注。LoCoMo 超过条数上限的标注从 8 条降至初版 5 条、修订版 6 条。修订版遗漏的融合排名为 161、182、183、208、220、255。LongMemEval-S 唯一遗漏的消息在三组均因剩余字符不足未选入。未放大预算或按标注调参。

## 在 14 复现

下面命令在修订版检出执行。复核初版时将工作目录换成 `evolution-eb99265371`，脚本路径改为 `$B/checkouts/evolution-0b1aa2f8a6/benchmarks/replay_dialogue_ranks.py`。用 `-P` 让脚本从目标检出加载 SDK 和协议。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-cdd0f1657f"
V="$B/venv/bin/python"
A="$PWD/benchmarks/replay_dialogue_ranks.py"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
D=$(mktemp -d "$B/receipts/speaker-XXXXXXXX")
T=$(mktemp -d "$B/receipts/ranks-XXXXXXXX")
for rotation in 2026-W51-budget 2026-W51-speaker; do
  tier=quick
  if [ "$rotation" = 2026-W51-speaker ]; then tier=l3; fi
  args=(--tier "$tier" --rotation "$rotation" --jobs 2 --evidence-only)
  "$V" benchmarks/evaluate.py "${args[@]}" --output "$D/$rotation-base"
  "$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin speaker.bm25 --output "$D/$rotation-speaker.bm25"
done
for panel in locomo longmemeval-s; do
  for name in base speaker.bm25; do
    PYTHONPATH="src:benchmarks:$B/product-e5-deps" "$B/omni-venv/bin/python" -P "$A" "$panel" \
      --run-dir "$D/2026-W51-budget-$name" --output "$T/$panel-$name.json"
  done
done
```

配置 SHA-256 依次为推荐版 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`、初版 `3b58eda916c02fde714daac9790cc662e8efa53f4a7a5ce998a2b04ef954b481`、修订版 `9f634cad34dc8bf584a0eb20e7ecc05ad5c09f309bb8e3e6bc345e240bd95370`。旧版必须用对应检出复核。目录均在 14 的 `$B/receipts`，离线组按 `cat */summary.json | sha256sum`，排名组按 `cat *.json | sha256sum` 取四份原件的联合摘要。

| 原始目录 | SHA-256 |
| --- | --- |
| `l1-speaker-eb99265-sIS3DPh7` | `3de7127393f6e54eadbaa1a5ea27253fac9384a992dcaac45cacf14910955e0a` |
| `l1-speaker-cdd0f16-NFqP8wD5` | `67359f7b031cac5657b4d9113bc42c54a968a0f4c5dc4758f869fbc503e34f0f` |
| `rank-replay-8lYpsaIS` | `d5c2396471c68d48df58c9634aec603ba33099b7d24de0096ab6c4dcb1ca9ae6` |
| `rank-replay-RMl0w2FJ` | `025d3d998b372123314ec09279f67486aab94764ffa87942e106bb4d153976c1` |

## LoCoMo 原生答题

按[模型服务和环境变量](evaluation-tiers.md#在-14-运行)配置 14，在上节相同的基础环境中执行。第一批使用 `evolution-0c0307b176` 和初版计分，第二批使用 `evolution-cdd0f1657f` 和修订版。每批只复用本次同一提交的 cachly 公开上下文对照。回答和裁判保持 OmniMemEval 原协议。

```bash
# 在对应检出执行。第一批改用 --tier l2-5 --rotation 2026-W51-speaker-answer
args=(--tier l2-3 --panels locomo --rotation 2026-W51-speaker-body --jobs 1)
D=$(mktemp -d "$B/receipts/l2-speaker-XXXXXXXX")
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/base" --output "$D/base-report.json"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin speaker.bm25 --reuse-from "$D/base" --output "$D/speaker"
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/speaker" --output "$D/speaker-report.json"
```

| 版本 | 有效 / 计划，历史数 | cachly / 推荐 / 实验 | 标注消息，推荐 → 实验 | 召回 p50，毫秒 | 两轮用时，秒 | 对照 / 推荐 / 实验的回答与裁判请求 |
| --- | --- | --- | --- | --- | --- | --- |
| `0c0307b` | 5/5，4 | 4/5 · 4/5 · 4/5 | 5/5 → 5/5 | 155.6 → 139.2 | 475.369 + 185.715 | 10 / 12 / 11 |
| `cdd0f16` | 3/3，2 | 3/3 · 3/3 · 3/3 | 6/6 → 6/6 | 142.8 → 132.4 | 131.721 + 99.171 | 6 / 6 / 6 |

初版 4 题改变选材、1 题只调序。两侧都未通过的那题已经交付全部标注。修订版 3 题全部改变选材。两个版本各有 2 题回答文本改变，均为 0 提升、0 退化，按历史重抽的答题差值区间都退化为 [0, 0]，小样本无法证明等效。前者超过 5 分钟目标，额外尝试发生在答题及判分，召回 p95 均不足 0.21 秒。后者共 230.892 秒。复用分别省去 10 和 6 次请求。两批题目不同，1 份历史重合，不能用批间得分比较两个版本。

初版与 L3 重复 1 题，修订版与 Quick 重复 2 题。修订版答题前按同一清单分别运行 `--evidence-only` 和 `--evidence-only --evidence-plugin speaker.bm25`，两次用时 13.969 和 14.563 秒。原件在 `l1-before-l2-speaker-6zfZbFYk`，两侧均与在线原件的选材、原文区间和上下文摘要一致。四份判分报告重新计算后逐字节相同，两个 `paired.json` 逐字段相同。不据此晋升。

| 14 的 `$B/receipts` 子目录 | 文件 | SHA-256 |
| --- | --- | --- |
| `l2-speaker-I8MXUgPT` | `base-report.json` | `9993b8d5ba1660125390cc93b9f832ca47ee3066d87b25f3d39af65ca932127e` |
| 同上 | `speaker-report.json` | `40b5d66aee559b63729987ea6a95992b2c4b1ddb910d11d11937d8f028395bdf` |
| 同上 | `speaker/paired.json` | `a3d9086dac6a7a6b403e153c2d62ed4c8b2f6cde274f9e0a855ee86ec5eec6cb` |
| `speaker-body-eWT8bJAL` | `base-report.json` | `39d60b34b611337b75c615f31c2ca5564aa3bc021ab9a7f66b74c1a100bd82c0` |
| 同上 | `speaker-report.json` | `9ea79324b97d710d2cf909947f192708dda47b416bdc6c86416984a73be7197d` |
| 同上 | `speaker/paired.json` | `22739e5adc026b145ae290cc682a082d2b93f3427c690ca18fa298a9f1040d78` |

## 240 题开发池复查

14 服务器，`cb55526`，沿用上述修订版的装配。使用 `--tier dev-pool --rotation 2026-W51-metadata-pool --panels locomo longmemeval-s --jobs 2 --evidence-only`，实验侧只加 `--evidence-plugin speaker.bm25`。两轮墙钟 111.417 + 113.678 秒。LoCoMo 8 份完整历史共 120 题，其中 1 题标注无法完整定位。LongMemEval-S 120 份历史，其中 2 题无消息标注。

| 面板 | 完整标注消息 | 证据齐全题 | 齐全题新增 / 丢失 | 换选材题数 | 召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- |
| LoCoMo | 142 → 147/178 | 93 → 97/119 | 4 / 0 | 118/120 | 127.7 / 196.8 → 132.0 / 174.7 |
| LongMemEval-S | 211 → 211/218 | 112 → 112/118 | 0 / 0 | 0/120 | 166.8 / 247.5 → 177.7 / 251.8 |

LoCoMo 换入和移出各 1,633 个引用。完整消息新增 5 条，未损失。按整份历史重抽的消息差与齐全率差 95% 区间分别为 [+0.65, +5.29] 和 [+0.76, +7.27] 个百分点。标注消息出现同会话倒序的题数由 2 增至 3。LongMemEval-S 两项区间均为 [0, 0]。各组都有先前参与开发的历史，这些区间仅描述当前样本，不能据此判断原生问答胜负。

独立重建 480 次检索、预算和交付。LoCoMo 仍有 31 条标注因 160 条上限无法入选，LongMemEval-S 两侧均有 7 条标注因字符余量不够未交付。按上一节的排名回放命令，输入改成 `$B/receipts/speaker-pool-wvKWRhP1/{base,experiment}`。双臂离线使用 `compare_screens.py "$D/base" "$D/experiment" --evidence-only` 结算。

| 原件 | SHA-256 |
| --- | --- |
| `speaker-pool-wvKWRhP1/compare.json` | `2973d6b1581ebc160d255329f16f5040e031e161016a37b424d77def5d030228` |
| `metadata-rank-pVD20qOE` 按 `{locomo,longmemeval-s}-{base,experiment}.json` 顺序拼接 | `f41e29f5c245925bf203ec8d226a83b4082a063b5d5edccc99e6b02c74d28487` |

## 向量语境和实际编码上限

**先加语境，再计量。** 在 14 用 `dc65911` 完整开发池的推荐侧历史检查索引输入。对话来源使用已有的发言人和时间。[语境插件](../docs/guides/retrieval.md#让向量输入包含语境)给每个窗口单独加前缀。普通滑窗 800 字符、重叠 160 字符。多语 E5 实际上限为 256 token，计入 passage 前缀和特殊 token。每份历史只统计一次。用非空白正文字符的原文坐标取并集，在其他窗口可见的字符不算遗漏。

| 面板和索引输入 | 来源数 | 窗口数 | 被截断的窗口 / 来源 | 仍有遗漏的来源 | 遗漏字符 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo，三种输入相同计数 | 4,850 | 4,850 | 0 / 0 | 0 | 0 |
| LongMemEval-S，正文 | 59,084 | 119,763 | 893 / 542 | 79 | 11,712 |
| 同上，加语境 | 59,084 | 119,763 | 1,714 / 1,101 | 157 | 18,376 |
| 同上，加语境后计量 | 59,084 | 121,484 | 0 / 0 | 0 | 0 |

LoCoMo 8 份历史共 541,643 个非空白字符。LongMemEval-S 120 份历史共 49,172,255 个。语境窗口有 108,965 个非空白字符进入溢出区，相邻重叠窗口补回了 90,589 个。外层增加 `measured.chunk` 会细分 1,101 个来源，增加 1,721 个窗口，约 1.44%。逐块查验坐标连续、语境不变，再按实际分词偏移核算，补回 18,376 个字符，原有覆盖损失 0 个。此项只测编码输入。拆分后批次和向量可能变化，无法由此推断检索或作答有增益。

### 在 14 核对输入

使用上文相同环境，在 `dc65911` 检出运行离线对照。原始目录为 `$B/receipts/contextual-pool-vKXU6tb7`。如果只复核分词，可把 `D` 设为原始目录，直接从切换到审计检出开始。脚本仅读取推荐侧题单，校验实际配置、数据文件、选材、渲染及回执摘要。语境仅参与索引，对照的查询和原生历史不变。

```bash
D=$(mktemp -d "$B/receipts/contextual-pool-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-metadata-pool --panels locomo longmemeval-s --jobs 2 --evidence-only)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin contextual.chunk --output "$D/experiment"
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment" --evidence-only > "$D/compare.json"

cd "$B/checkouts/evolution-ec12320c81"
T=$(mktemp -d "$B/receipts/contextual-audit-XXXXXXXX")
for k in locomo longmemeval-s; do
  PYTHONPATH="src:benchmarks:$B/product-e5-deps" "$B/omni-venv/bin/python" benchmarks/audit_encoder_coverage.py \
    "$k" --contextual-dev "$D/base" > "$T/$k.json"
done
cat "$T"/{locomo,longmemeval-s}.json | sha256sum
```

最初用 `dc65911` 的 `coverage` 按前缀分别核对正文与语境，耗时 217.289 秒。另直接构造 `MeasuredChunker(ContextualChunker(raw), E5PassageMeter(enc))` 逐块检查相同来源与原文，耗时 254.906 秒。`ec12320` 的独立分词复核用时 7.499 + 263.016 秒，无远端模型调用。下表均按 LoCoMo、LongMemEval-S 顺序拼接两份 JSON 原件。

| 原件 | SHA-256 |
| --- | --- |
| `contextual-inputs-rJuZ2BWU` 正文和语境 | `3ab0f5fe88137cb6a68ef665eac37c01fc5b387ffaffbd36fb80a9fe1a991317` |
| `contextual-fit-8TpNquWe` SDK 分块复核 | `81c3830f46f5541d202e71c87554fa8e62f3cfb1cfe1385c48ecb0cdc44c75eb` |
| `contextual-audit-gL9MHw0c` 含语境和计量的逐字符复核 | `98a47c3e437a24159dd60f6b9ef4faea879730dc1723da425cfcf127cd38eabf` |

## 120 题 OmniMemEval 实际答题

**补齐了 4 题的标注消息，答题没有净增益。** 14 上固定 `cb55526`、同一 8 份历史、同一模型与检索预算。先完成前文 240 题离线对照，再用其中的 LoCoMo 全部 120 题执行。cachly 仅复用其公开上下文，答题和裁判按同一 OmniMemEval 配置。推荐版配合对照运行，候选由同一提交的独立入口从离线题单执行，不补跑对照失败题。

| 方案 | 三方共同有效的正确数 | 无判分 / 120 | 回答及裁判调用 | 召回 p50 / p95 毫秒 |
| --- | --- | ---: | ---: | --- |
| cachly 公开上下文 | 105/116 | 1 | 245 | 未在线检索 |
| 推荐版 | 104/116 | 3 | 246 | 144.2 / 235.3 |
| speaker.bm25 | 103/116 | 3 | 253 | 140.1 / 215.8 |

两套 SDK 共同有效的 116 道题也都具备对照判分。实验相对推荐 3 胜、4 负、109 平，差 −0.86 个百分点。按完整历史重抽的 95% 区间为 [−3.67, +1.77] 个百分点，逐题精确 McNemar p = 1。相对 cachly 在三方共同分母上 2 胜、4 负、110 平。只比较候选与 cachly 可用 117 对，为 103 对 105 道正确。缺失判分按最坏、最好情况计入全部 120 道，实验相对推荐的准确率差可能在 [−4.17, +0.83] 个百分点之间。

**失败与耗时。** 推荐版有 2 次生成达长度上限且无有效回答、1 次判分失败。候选分别 1、2 次。cachly 有 1 次生成达上限且无有效回答。两路并行，推荐与对照耗时 4,998.198 秒，候选 3,534.071 秒，不能相加当作墙钟时间。复核两路共 360 份上下文、353 份可用判分及 3 次裁判失败。两套 SDK 共 240 次在线交付与各自离线回执的选材、原文区间及渲染摘要逐题相同。

**标注只用于事后诊断。** 已齐全的 93 题有 90 对共同有效，双方均对 83 题，其中 2 胜 2 负。新齐全的 4 题和另 1 题新增部分消息，两侧全部答对。另有 21 题标注仍不齐全且命中不变，其中 20 题共同有效，推荐答对 15、实验答对 14。余下 1 题标注无法定位，双方均对。增加消息覆盖不能直接推算正确率。保留可选，不晋升。

在原检出使用前文环境。模型地址由运行环境设置，交互时从终端输入密钥。两段答题可在不同终端并行，完成后再执行比较。按 `audit.json`、`candidate/candidate.json` 顺序拼接 SHA-256。

```bash
F="$B/receipts/speaker-pool-wvKWRhP1"
D=$(mktemp -d "$B/receipts/speaker-native-XXXXXXXX")
"$V" benchmarks/evaluate.py --tier dev-pool --rotation 2026-W51-metadata-pool \
  --panels locomo --jobs 2 --output "$D/base"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P benchmarks/answer_dialogue_screen.py locomo \
  --offline "$F/experiment" --output "$D/candidate"
"$B/omni-venv/bin/python" -P benchmarks/compare_dialogue_candidate.py locomo \
  --offline "$F/experiment" --independent "$D/candidate" --original "$D/base" > "$D/audit.json"
```

- `speaker-native-lEEk7knD` 两份联合 SHA-256 为 `5a53e152707b8cac1a9fed13b433b80e981445d29e5b510210e642996f4333f4`。
- `metadata-shift-myMvcfC4/audit.json` 标注变化与答题结果对照 SHA-256 为 `70039e0427f8052d259b455563759190adf600001f27738f6b4b0a8eafc17722`。

## 单独加入向量语境的 240 题回放

**两个场景方向不同。** 在 14 的 `dc65911` 仅把发言人和时间放入 E5 正文输入，未加外层 `measured.chunk`，也未开启 `speaker.bm25`。全文、向量融合、问题、原始历史、交付格式和预算不变。详见[语境接入](../docs/guides/retrieval.md#让向量输入包含语境)。无答题和裁判请求，没有新的留出结论。

| 任务 | 完整标注消息，推荐 → 语境 | 命中增加 / 丢失 | 齐全题，推荐 → 语境 | 齐全增加 / 丢失 | 召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- |
| LoCoMo，120 题，8 份历史 | 142 → 147/178 | 9 / 4 | 93 → 95/119 | 4 / 2 | 126 / 192 → 133 / 194 |
| LongMemEval-S，120 题，120 份历史 | 211 → 209/218 | 2 / 4 | 112 → 111/118 | 1 / 2 | 173 / 240 → 187 / 256 |

- 两侧共 480 次从原始历史独立重建双通道排名和预算。LoCoMo 各有 1 题标注无法定位，遗漏的可定位标注消息均因条数上限，36 → 31。LongMemEval-S 另有 2 题无消息标注，遗漏均因字符预算，7 → 9。
- 按历史重抽 10,000 次。LoCoMo 消息覆盖差值和题级齐全率差值的 95% 区间为 [−1.13, +7.59]、[−3.10, +8.18] 个百分点。LongMemEval-S 分别为 [−2.82, +0.88]、[−4.24, +1.69] 个百分点。区间均跨零。两项各 120 题都改变选材。LoCoMo 换入、移出各 4,280 个引用，交付 19,200 条。LongMemEval-S 换入 1,675、移出 747 条，引用从 5,182 增至 6,110 条，消息覆盖却下降。
- 推荐版全部命中原正文编码缓存，两项分别复用 4,845 和 119,322 段，并行墙钟 114.739 秒。语境改变索引输入，新编码 4,850 和 119,451 段，墙钟 9,094.512 秒。两侧缓存状态和机器负载不同，不能把差值作为单次召回延迟或插件的固定开销。接入时应预留重建索引的时间。

**复现。** 用前文[向量语境和实际编码上限](#向量语境和实际编码上限)的批次命令，在运行检出中执行以下步骤。每个目录的 `*.passages.json` 绑定原件和正文编码计数，运行期不读取标注。保持 `--rotation 2026-W51-metadata-pool --tier dev-pool --jobs 2`。

```bash
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment" --evidence-only > "$D/compare.json"
T=$(mktemp -d "$B/receipts/metadata-rank-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
for panel in locomo longmemeval-s; do
  for side in base experiment; do
    "$B/omni-venv/bin/python" -P benchmarks/replay_dialogue_ranks.py "$panel" \
      --run-dir "$D/$side" --output "$T/$panel-$side.json"
  done
done
cat "$T"/{locomo,longmemeval-s}-{base,experiment}.json | sha256sum
```

| 原件 | SHA-256 |
| --- | --- |
| 单独语境配置 | `753b406a34cefdf1dac5fbdf9591a1e5274b0a0ed0914f9befa0f28cbfb9b9f3` |
| `contextual-pool-vKXU6tb7/compare.json` | `03c12848302e820388c23cbc9b8244a1af2a9c068fc7a99621feada038f8e030` |
| `metadata-rank-bV59kCbA` 四份排名原件 | `5761e9a4f25d09e0fa5bac293019e278d732e699a94a89b75eafb219c30277f7` |
