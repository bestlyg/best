# InfBench 树形摘要与原生 BM25 配对复测

在 14 服务器上重新形成摘要、答题和判分。100 道题全部有效，涉及 99 份原始历史，两侧各先执行 50 题。题单已用于[概览与树形摘要复测](memoryagentbench-infbench-tree-repeat-report.md)。这次直接比较 BM25 与按预算停止合并的树形摘要，不能用两轮分数之差推断停止条件的效果。

| 同环境方法 | 平均 F1 | 召回率 | 精确率 | 流畅度 | 交付字符中位数 | 输出触及长度上限 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原生 BM25 | 7.45% | 26.75% | 6.27% | 99% | 35876 | 20/100 |
| BestMemory 有序树形摘要 | 26.93% | 76.41% | 18.78% | 99% | 40658 | 45/100 |

F1 按每题的原生分数取平均。树形摘要胜 76、负 14、平 10，平均提高 19.48 个百分点。按原始历史聚类重采样，差值的 95% 区间为 +15.42 至 +23.59 个百分点，随机种子为 0。树形侧精确率仍低，45 次触及输出长度上限。无法仅凭这些统计判断遗漏或冗余的成因。该面板没有提供新的独立留出验证，结果仍低于[公开最高参考](sota-reference.md#memoryagentbench)。

## 资源与边界

两侧使用 `qwen38_27b_junlian_tp4`、官方 4096 token 分块、回答模板、1200 token 回答上限、每题三项判分，最多 10 项记忆、48000 字符。树形侧只依据有序原文形成摘要，覆盖 4269 个原文块，生成 963 次，交付 911 项。BM25 交付 203 项。逐题检查来源链能够验证输入覆盖，不能证明每条信息都被准确保留。

BM25 与树形侧 `recall_ms` 中位数分别为 72.77 毫秒和 132.32 秒。树形侧包括生成与写入，恢复时不重复计入已完成的生成。两侧允许的交付预算相同，推理成本差异很大。预形成后的在线召回耗时需要另测。

## 冻结与复算

在 `36b9dc611ea4ce6457406d09d35a7e0ad5ba6cca` 执行[原生 BM25 与树形摘要直接对照](omni-protocol.md#原生-bm25-与树形摘要直接对照)。首次形成有 11 对超时，保留原回执及 .trees 目录，在副本续跑。逐行核对 89 个已完成配对未变，11 个重试配对保留原始失败记录，复用其中 56 条摘要生成。初次的 908 条记录均与重试后对应历史的前缀一致。

复算时输入 `$R-retry.json`，输出 `$R-retry-audit.json`。离线重建 100 次 BM25 排序、逐次摘要请求、原文顺序及交付指纹，使用保存的回答和裁判输出复算 200 份原生判分。冻结版本未记录回答请求和响应的联合指纹，无法独立证明实际发出的每次答题请求。下表省略 `$HOME/best-memory-eval/receipts/memoryagentbench-infbench-summary-bm25-tree-repeat-v1`。

| 文件 | SHA-256 |
| --- | --- |
| 初次 .json | `0408769e575fb162c0755569f19a1e4d985a895ceb36d5643b3eb5c5919504be` |
| 恢复 -retry.json | `73770e58ae9d20c5bd8ba38d3c6eaa3a2273cb33007db70302a13e780644d56f` |
| 复算 -retry-audit.json | `762101de88d861893a1570e03dba4e231ce8d0a18a0d3caf655fe94afa53ebc1` |
| 题单 memoryagentbench-infbench-summary-full-v1.json | `0ef56d6348f41ab828dc8b86144fc6a476e9496bf22b1aeb5d4cb308b35ac0c9` |

## 摘要形成的长度截断复验

2026-12-16 在 14 上按这份冻结回执的原顺序，取前 5 份确实生成了摘要的不同开发历史。对每份历史重建第一个摘要请求，用精确请求指纹与原生成回执核对，保留原生分块、完整输入组、模型、温度和提示。只读取原始上下文和定位数据，未读取参考答案。响应记录包含实际停止原因。1,024 token 的首次生成 5 次均为 `length`，将同一请求的输出上限提高至 2,048 token 后，4 次正常停止，1 次再次触及上限。10 次生成及输入重建共用时 145.813 秒。

用这批模型响应在 SDK 中分别复算旧版 `41096c5` 和新版 [`7807be6`](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7807be61e34ef674866b92fbbb3ab9d59d46c1f6)，每次通过 `TreeConsolidator.consolidate` 检查实际发布状态和父版本。

| 配置 | 发布完整摘要 | 发布截断摘要 | 拒绝发布 | 回放用时 |
| --- | ---: | ---: | ---: | ---: |
| 旧版，1,024 token | 0/5 | 5/5 | 0/5 | 6.595 秒 |
| 新版，1,024 token | 0/5 | 0/5 | 5/5 | 5.469 秒 |
| 新版，最多重试至 2,048 token | 4/5 | 0/5 | 1/5 | 11.647 秒 |

复算确认发布的节点保留全部原始父版本和来源，拒绝发布时父版本仍可回读。重新获取的 5 份首次回答均与旧回执的正文不同，旧回执也未记录停止原因。这次小样本验证形成行为，既有得分仍按原运行版本保留。本轮未重新答摘要题，无新增 F1 或独立留出证据。新版 SDK 的 204 项测试、37 项评估契约测试、Ruff 和 mypy 均在 14 通过。

在 14 上复算，不请求模型。依赖和 NLTK、tokenizer 资产均与原生切分一致。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/summary-stop-probe-OZuUw5SB"
cd "$D/checkout"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
deps="benchmarks:$D:$B/upstream/MemoryAgentBench:$B/memoryagentbench-deps:$B/arena-deps"
OUT=$(mktemp -d "$B/receipts/summary-stop-replay-XXXXXXXX")
for mode in before strict retry; do
  source_root=src
  if [[ "$mode" == before ]]; then source_root="$D/old/src"; fi
  PYTHONPATH="$source_root:$deps" "$B/venv/bin/python" -P "$D/replay.py" \
    "$B" "$D/probe.json" "$OUT/$mode.json" "$mode"
  diff <(jq -S '.rows' "$D/$mode.json") <(jq -S '.rows' "$OUT/$mode.json")
done
```

| 原件 | SHA-256 |
| --- | --- |
| `probe.py` | `f6b54e6eaff77abea7f8f180bd9a025fc7d1cc55b45cd10ab7e9ebcdd650874e` |
| `replay.py` | `73bc996e7c482529cb9b9ae153ae404a5c36278f5eccaac62c3cbfa5e5fc3b06` |
| `probe.json` | `4cf10c6cb0ff4b7576b6afe4a41646ad575a2bf2b93b3cdf4a4bb1bcfbf8a232` |
| `before.json` | `0e8e3cecb31b917806d2761830e89d327aff75f89188c681b1060e9736e7e517` |
| `strict.json` | `d3fda68edf016fce962208301e9c0a4f7f2f1985e0ca01b79b9033a5748f6b27` |
| `retry.json` | `ac039cfa0b9b6def06988d4337a07b313303a4c05fb8aaff708ba9766915cd42` |

### 完成首个摘要节点后的原生答题

在同一批五份历史上做单节点对照。先逐字重建旧版的五份交付。对照使用 1,024 token 的同轮首个摘要响应，候选换成同请求在 2,048 token 上限内正常停止的响应。其余节点用精确请求指纹匹配并复用旧回执。四份历史能同时重建两侧交付，共覆盖 136 个原生分块，均满足同一 48,000 字符预算。第五份没有正常停止的候选响应，且换入新对照首节点后也需要新增下游生成，因此记为无配对。两侧合计交付字符由 158,064 增至 168,051。

使用相同的 Qwen 模型、原生问答模板、1,200 token 回答上限和三项官方判断，各臂先答两次。四对均有效，候选 1 胜、2 负、1 平。两侧各发出 4 次回答和 12 次裁判请求，八份回答均正常停止。

| 首个摘要节点 | 原生 F1 | 要点召回率 | 答案精确率 |
| --- | ---: | ---: | ---: |
| 长度截断 | 43.13% | 88.76% | 29.17% |
| 正常停止 | 41.52% | 87.62% | 27.78% |

答题及判分用时 110.088 秒。离线逐份复核原生输入、答复和裁判输出，用时 4.879 秒。完整交付另从原文和形成回执重建，12.659 秒后得到相同的五份证据记录及全部上下文指纹。该比较只改变一个已知节点的生成结果，其他节点可能沿用旧版形成内容。四个配对来自已使用的开发历史，结果不足以判断所有节点都完成生成后的效果。SDK 仍拒绝把截断摘要作为完整节点发布，推荐评估配置未晋升。

在 14 沿用上节环境和 `deps` 可从已保存的原生输出复算。上下文重放使用 `full_context.py "$B" "$D/probe.json" <新输出文件>`，去掉耗时字段后与 `full-context.json` 比较。

```bash
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH="src:$deps:$B/receipts/infbench-summary-detail-native-DtwFmE4O" \
  "$B/venv/bin/python" -P "$D/native.py" "$B" "$D/full-context.json" "$D/native.json" --verify
```

| 原件 | SHA-256 |
| --- | --- |
| `full_context.py` | `0dae411389bbd95a42a3c3cc50c66c5fb2c014aa71a1c39690f6de9feda5f5d4` |
| `full-context.json` | `c8805a037fd07edee34a639d6a8e9f64acc38717627f527991bf1f0cf3160b06` |
| `native.py` | `9a9a9d7150c80d1995aceb047c3fa95aef37191da254c3f6ba33162c9a986e4d` |
| `native.json` | `3eac647fe0794ebb4107c382e60f07439df82847c1a3c0a255d6950ccc92b550` |
| `native-audit.log` | `d92e800f92d450c6c5cfbdbcc03abaf8f9ecaa297f10e290cd50e4d5d31efeb3` |

### 原生裁判的句数与要点核对

在 14 上读取两批各 100 题的双臂回执和上节四题的八份答案，共 408 份原生裁判响应。这些回执复用过题单。408 份要点评分的编号均在范围内、无重复，且数量与原生召回分子一致。四题小样本中，有一题的召回率持平，但新增和失去的要点各有三条。有一题的原生精确率分子从 14 降到 12，两侧句数均由裁判报为 36。

| 回执 | 原生裁判句数中位数 | Punkt 分句数中位数 | 裁判句数低于分句数 |
| --- | ---: | ---: | ---: |
| 树形摘要复测，原生 BM25 | 26 | 40.5 | 98/100 |
| 树形摘要复测，有序树形摘要 | 36 | 49 | 98/100 |
| 产品复验，原生 BM25 | 26 | 41 | 97/100 |
| 产品复验，推荐版 | 27 | 39 | 99/100 |
| 首节点小样本，截断与正常停止两侧 | 36 / 36 | 44 / 46 | 4/4 与 3/4 |

去掉 Markdown 标题和列表前缀后，表中的比较结论不变。Punkt 是固定分句参照，无法判定句子是否得到专家摘要支持。另用同一模型重判四题的八份原答案。先重建原生精确率请求并与已存指纹核对，再给相同答案的固定分句标上编号，保留答案字符、参考文本、裁判模板及模型参数。原生重判八次全部复现原计数，句数与分句参照吻合 1/8。编号版本吻合 8/8，其中 3/8 的支持句数也发生变化。16 次请求共 9.376 秒，离线复核用时 1.557 秒。这说明裁判对呈现方式敏感，也说明小样本 F1 变化不能直接归因于记忆形成。榜单及产品报告沿用原生分数，编号版本仅作诊断。

在 14 上复算上述诊断。两条命令均不请求模型。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/infbench-precision-denominator-aIGQuNtP"
cd "$B/receipts/summary-stop-probe-OZuUw5SB/checkout"
export PYTHONPATH="src:benchmarks:$D:$B/upstream/MemoryAgentBench:$B/arena-deps:$B/memoryagentbench-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/venv/bin/python" -P "$D/audit.py" "$B" | cmp - "$D/audit.json"
"$B/venv/bin/python" -P "$D/precision_pair.py" "$B" "$D/precision.json" --verify
```

| 原件 | SHA-256 |
| --- | --- |
| `audit.py` | `66475e1bd4ae229d53985a2d9bf00e085ee5b3c7ec1ee4b0b03d8c19556767cf` |
| `audit.json` | `fdfdebcc0ebc9acda7de41d6af54f36a0d4b62107d26fa0b6f14c416188d1895` |
| `precision_pair.py` | `32fe8e45e9bc6a3d94d1138c245e60cfa58473e71da6ea1b75f6fac2954a5d21` |
| `precision.json` | `e2070a0b4df085704865d4c5905c86adceb8b76a7ffdd2a1380a4309d55e28c3` |
| `precision-audit.json` | `09940734eb1e07bd32b69385cb758fb2dcdaa167e54f4e2ec21ddc9a70431334` |
