# FactConsolidation 6K 跨长度验证

14 服务器使用冻结提交 `de5d6866c48e037e2fab4e2d2c88a7a9710e4fc3`，MemoryAgentBench 上游 `538026089d1a8a8eff05121d0db89b388f360eba`。对照为 BM25，候选为开发阶段确定的 `hybrid-planned-spans`。两组共用一份历史，单跳和多跳各按官方全量 100 题单独报告。[预先冻结的完整面板、重复标记和运行命令](omni-protocol.md#factcon-6k-跨长度留出验证)可用于复核。

## 多跳

| 范围 | 共同有效 | BM25 | BestMemory | 候选独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 官方全量 | 100 | 0 | 1 | 1 / 0 |
| 全文件唯一问题诊断 | 79 | 0 | 1 | 1 / 0 |

两侧各先运行 50 次。原生 substring_exact_match 逐题配对的双侧精确 McNemar p=1。单一历史内问题相关，不能据此判断跨历史优势。模型 qwen38_27b_junlian_tp4，温度 0，关闭思考，官方生成长度 10。分块大小 4096，交付上限 10 条、48000 字符。全部 200 份回答非空。

每题双方都交付了两个来源块。BM25 交付完整分块，候选执行两轮检索，100 题的交付区间均有变化。上下文字符数中位数分别为 26178 和 20209，召回耗时中位数为 0.51 和 437.17 毫秒，包含候选的规划请求。只统计来源块命中会掩盖低答题率。仅凭本轮无法区分片段缺失、事实冲突消解、推理或生成约束各自的影响。未根据本轮留出数据调整模型、提示或策略。

在 `$HOME/best-memory-eval/receipts` 下，文件前缀为 `memoryagentbench-factcon-mh6k-bm25-planned-spans-holdout-v1`。初次有一对超时，复制回执后按原协议重跑该对。核对 99 行完全一致，原失败保存在 previous_attempts。复原 200 份交付上下文，重算 100 次 BM25 及 200 个原生评分。候选的模型补查未离线重跑。

| 回执后缀 | SHA-256 |
| --- | --- |
| .json | `cdac683ca5376b6d60b9f47e87426a81ba902823f2d1f70c922883bfdca7c40d` |
| -retry.json | `143b0b1091b22890c4b40420cb9fc0ca7a8a552ea73442e4927792051b808c29` |
| -retry-audit.json | `03dd3ba71481185fe4ff0dc1a79ada99b39399b64dd5fcce303e4005031c5c68` |

## 单跳

| 范围 | 共同有效 | BM25 | BestMemory | 候选独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 官方全量 | 100 | 50 | 61 | 24 / 13 |
| 全文件唯一问题诊断 | 89 | 47 | 54 | 19 / 12 |

单跳的双侧精确 McNemar p=0.0989。两侧各先运行 50 次，同一模型、预算和原生评分配置。全部 200 份回答非空。候选执行第二轮检索 39 次。每题两侧均交付两个来源块，区间均不同。BM25 与候选的上下文字符数中位数分别为 26178 和 15961.5，召回耗时中位数为 0.37 和 361.10 毫秒。单跳的差距没有在多跳中复现，保留现有默认策略。

回执前缀 `memoryagentbench-factcon-sh6k-bm25-planned-spans-holdout-v1`。初次两对超时，按原协议重跑这两对，98 行完全一致，原始失败保留。复原 200 份交付上下文，重算 100 次 BM25 及 200 个原生评分。

| 回执后缀 | SHA-256 |
| --- | --- |
| .json | `9d3d512bec25894d34ce6eae652cd704dec30cac2db17c9fd545f1fb5403658f` |
| -retry.json | `14fe3f89578d609dd467b13df38aee0fbf33a3b640330d7332697dca1c8640d3` |
| -retry-audit.json | `b558311089534bef3660d4ab753d10e6d9bfc3e403c058812660332b4a965952` |

## 重复问题诊断

答题前冻结的唯一问题共有 168 题。两种难度合计，BestMemory 55 题正确，BM25 47 题正确，独胜 20、独负 12。共享历史且难度分布不同，该汇总仅用于检查剔除重复问题后的变化。按来源配置、历史标识与问题序号联合定位，避免将两组相同位置的问题当成同一道题。

```bash
B="$HOME/best-memory-eval"
py="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
cd "$B/checkouts/evolution-de5d6866c4"
"$py" - "$B/receipts/memoryagentbench-factcon-" <<'PY'
import json,sys,collections
from paired_round_report import paired
base=sys.argv[1]
mask=json.load(open(base+'6k-transfer-mask-v1.json'))['sources']
unique=[]
for mode in ('sh','mh'):
 r=json.load(open(base+mode+'6k-bm25-planned-spans-holdout-v1-retry-audit.json'))
 p=r['protocol']
 assert p['verified_bm25_retrievals']==100 and p['verified_native_grades']==200
 unique.extend(row for row in r['rows'] if row['index'] in mask[p['source']][row['case']]['unique_indices'])
 print(mode,[(n,collections.Counter(len(row['arms'][n]['evidence']) for row in r['rows']),sum(len(row['arms'][n]['answer'].strip())==0 for row in r['rows'])) for n in p['arms']])
print('unique',paired(unique,*p['arms']))
PY
```
