# LongMemEval-S 相邻消息重排开发轮 v1

在 14 服务器的 120 道原始开发题上，给交叉编码器补充获准的上下文后，净少答对 3 道题，召回中位耗时增加 43.53 秒。当前保留为可选配置。

| 题类 | 共同有效 | 普通重排 | 相邻消息重排 | 候选独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 111 | 108 | 1 / 4 |
| knowledge-update | 21 | 19 | 18 | 0 / 1 |
| multi-session | 25 | 21 | 22 | 1 / 0 |
| single-session-assistant | 19 | 18 | 18 | 0 / 0 |
| single-session-preference | 10 | 9 | 8 | 0 / 1 |
| single-session-user | 13 | 13 | 13 | 0 / 0 |
| temporal-reasoning | 32 | 31 | 29 | 0 / 2 |

配对差为 −2.50 个百分点，双侧精确 McNemar p=0.375。两臂召回耗时中位数分别为 56.41 和 99.94 秒。上下文长度中位数为 47,976 和 47,978 字符。每道题的来源序列都发生变化，两侧均覆盖 215/215 个标注会话。旧回执无法据此确定具体原话是否进入回答上下文。继续提高会话命中率已无法区分这两个候选。

旧协议用相同哈希同时决定题目顺序和执行顺序。按运行版本逐题复算后，确认候选先执行 118 次，基线先执行 2 次。开发分差仅作观察。新比较使用独立于抽题的按历史平衡顺序，保留原始顺序与回执。

## 复现

- 提交 `af47a3825e4b837213e88da28698241046bbad78`，OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e`。按[对话评估协议](omni-protocol.md)运行 `omni_dialogue.py --kind longmemeval-s --baseline hybrid-rerank --candidate hybrid-context-rerank --split dev --seed best-memory-omni-v1 --count 120 --budget 48000 --limit 160 --concurrency 1`，共用 E5、BGE 和 320 条候选上限。候选在打分时加入前后各至多 256 字符。模型 qwen38_27b_junlian_tp4 答题上限 8192，裁判上限 512。
- 运行入口和两份模型清单的摘要均已核对。使用 `c38d4dc731` 的 paired_round_report.py 与 omni_evidence_diagnostics.py 复核面板、有效题数、原判分与会话覆盖。没有再次调用裁判。
- 14 服务器 receipts 下的 `omni-longmemeval-s-panels-v1.json` SHA-256 为 `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce`。回执 `omni-longmem-context-rerank-dev-v1.json` SHA-256 为 `867d80e65756e5be433c423a9d0f3da4c1c43f35f068195c544959df37aaafd4`。

## 按请求范围批量读取相邻消息定位

2026 年 12 月 16 日在 14 服务器对比 `348e5c6` 与 `93e2d0792b2011e741b7bb23e49316630d55b007`。用冻结的推荐版原始开发回执，从完整可见历史重建候选，并逐题校验原交付的上下文摘要。两侧使用相同的前 64 个候选上限与邻句长度。记录打分器分别取得的查询和候选文本，其摘要以及输出候选顺序在 **240/240** 次请求上逐题一致。

| 开发面板 | 一致请求 | 旧版逐条读取来源 | 新版批量读取定位 | 回放墙钟，旧版 / 新版 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 120/120 | 19,200 次 | 120 次，涵盖 19,200 个引用 | 5.858 / 5.739 秒 |
| LongMemEval-S | 120/120 | 5,182 次 | 120 次，涵盖 5,182 个引用 | 77.170 / 69.545 秒 |

回放使用 InMemory 和返回固定分值的记录打分器，墙钟包含校验历史、写入与重建候选。未运行 BGE、答题模型或裁判。SDK 用例另覆盖同一会话位置存在重复来源的情况。只在可见范围内判断歧义，位置有多个可见来源时省略相应邻句。14 上 207 项 SDK 测试、37 项评估契约测试、Ruff 及 76 个文件的 mypy 检查均通过。[插件接入](../docs/guides/retrieval.md)

在 14 上用已归档检出重放，输出写入新目录。比较的是每题打分输入的摘要和候选顺序。各次回放的耗时留在原始输出中。

```bash
set -eu
B="$HOME/best-memory-eval"
A="$B/receipts/contextual-ranker-93e2d07-TqlEZR2p"
O=$(mktemp -d "$B/receipts/context-inputs-recheck-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
(cd "$B/receipts/dialogue-session-allocation-w68MQlSM/checkout" &&
  "$B/omni-venv/bin/python" -P "$A/compare_inputs.py" "$B" old) > "$O/old.json"
(cd "$A/checkout" &&
  "$B/omni-venv/bin/python" -P "$A/compare_inputs.py" "$B" batch) > "$O/batch.json"
jq -S 'map_values(.rows)' "$O/old.json" > "$O/old.rows.json"
jq -S 'map_values(.rows)' "$O/batch.json" > "$O/batch.rows.json"
cmp "$O/old.rows.json" "$O/batch.rows.json"
```

| `$A` 内的原件 | SHA-256 |
| --- | --- |
| `compare_inputs.py` | `15bc0e9c7df90facd20dff8efcb27002a258a17bbeaa4e72e7028510b2d4f25c` |
| `context-inputs-verified.json` | `1fa9f0189c35d7f1d8db161d42fa7af781cfa04626d57bf839945389d2d0dfd2` |

## 推荐装配的前 64 条重排

2026 年 12 月 16 日在 14 上，用 `93e2d0792b2011e741b7bb23e49316630d55b007` 重放 120 份完整 LongMemEval-S 开发历史。两侧共用推荐版全文、E5、RRF、48,000 字符预算和 160 条交付上限。候选只增加 BGE 对初排前 64 条的重排。120 份对照正文全部和冻结的推荐版回执一致。重排改变 120 题的交付顺序与其中 119 题的来源集合。

| LongMemEval-S 开发配对 | 推荐版 | 前 64 条重排 |
| --- | ---: | ---: |
| 已交付标注会话 | 211/218 | 210/218 |
| 完整覆盖全部标注会话的题 | 112/118 | 111/118 |
| 展示会话数中位数 | 17 | 15 |
| 展示字符数中位数 | 47,986 | 47,987.5 |

其余 2 道题无标注证据。每题标注会话覆盖计数有 119 平、1 降。独立复核由完整历史重建了两侧 240 份交付正文与区间，再计算覆盖。全过程复用 119,322 段正文向量，墙钟 2,712.129 秒，未调用答题模型及裁判。结合 [LoCoMo 同配置回放](omni-locomo-rerank-dev-v3-report.md#推荐装配的前-64-条重排)，目前两项均没有证据覆盖收益，前 64 条重排保持可选。这里只能判断交付覆盖，无法据此估计答题差值。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/dialogue-bge64-replay-5BH62P1W"
V="$B/receipts/dialogue-session-allocation-w68MQlSM"
cd "$B/receipts/contextual-ranker-93e2d07-TqlEZR2p/checkout"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$V/verify.py" "$B" "$R" longmemeval-s |
  cmp - "$R/longmemeval-s.audit.json"
```

| 原件 | SHA-256 |
| --- | --- |
| `$R/replay.py` | `93c6740a183db9a7ae81d61cce133cf897f3e83e0efbb896f5b6d6ff553e0e88` |
| `$R/longmemeval-s.json` | `e9a4fde0920382279ed52ae79ffecb657848e47cea2801c354b2f7e19af8f07a` |
| `$V/verify.py` | `a8ee0810abd494e6ca7c8d05841dc2da064ea6823adcbecb8b4d09e711a79e52` |
| `$R/longmemeval-s.audit.json` | `453775881aae1f479e02a898290e08c20bba6ec48de93e87c1aa5268d8a711dd` |
