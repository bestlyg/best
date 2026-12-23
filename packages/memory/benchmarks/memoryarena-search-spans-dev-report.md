# MemoryArena 渐进搜索区间召回开发复测

**108 个共同有效组中，BestMemory 最终题答对 43 个，BM25 答对 45 个。** 两项原生指标均未超过同环境对照。另有一个影响两侧的答案提取差异，旧结果只作研究归档，不用于 SOTA、独立验证或推荐版晋升。

2026-12-14 在 14 服务器完成 [a6dbc86](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/a6dbc864a5dddd1e11a037131e362003b9e63c40) 的两个开发分片。各尝试 55 组，共 110 组、807 步。分片 0 的 BM25 有两次超时，各涉及 6 步。分片 1 全部完成。两侧都没有重新执行整组或整臂。没有使用 111 组预留数据。

## 旧协议下的成对结果

| 指标 | BestMemory 区间召回 | 原生 BM25 | 差值，百分点 | 按组重抽的 95% 区间，百分点 | 胜 / 负 / 平 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PS，先算每一组的正确比例再等权平均 | 13.09% | 14.23% | −1.14 | [−3.48, +1.12] | 18 / 24 / 66 |
| SR，末题正确比例 | 39.81% | 41.67% | −1.85 | [−10.19, +6.48] | 9 / 11 / 88 |

双方共同完成 795 步，其中 70 步都答对，661 步都答错，BestMemory 独赢 28 步、独输 36 步。每组题数不同。逐步统计不能替代 PS，也不能把 795 步视为独立样本。置信区间按整组重抽 10,000 次，同组内保留全部交互。两项区间均跨零。

保留两份超时组另一侧的已知结果，用全部 110 组计算[缺失判分的影响](omni-protocol.md#渐进搜索缺失判分的影响)。在原有答案和裁判返回不变的条件下，PS 分差范围为 [−2.78, −0.97] 个百分点，SR 为 [−2.73, −0.91] 个百分点。补齐这些未知判分不足以让区间召回领先。这个范围不包括改变答案提取规则后可能出现的交互变化。

## 为什么旧成绩不能对标官方结果

[官方入口](https://github.com/ZexueHe/MemoryArena/blob/6cd9de14b71915e39ac742a20dc33785e14b6aab/agent/search.py#L192-L202)读取整条轨迹中最后一个 `output_text`。若整条轨迹都没有正文，使用 `str(full_result)`。旧适配器只看最后一次模型返回，仍有工具调用时写入空字符串。以下计数仅覆盖 108 个共同有效组，每侧各 795 步。

| 对照官方提取规则 | BestMemory | BM25 |
| --- | ---: | ---: |
| 旧版空答 | 191 | 199 |
| 其中能取到已有的文本块 | 151 | 160 |
| 其中无文本块，官方会使用整份结果 | 40 | 39 |
| 空答被原裁判判对的步数 | 20 | 23 |
| 其中空答被判对的末题数 | 6 | 7 |
| 至少一条子题答案不同的任务组 | 81 | 85 |

这些空答都有可解析的原始裁判返回，仍按当次返回统计。没有把空答手工改成错误，没有补判或排除这些组。子题的预测答案会随工具轨迹进入下一步记忆，直接替换旧答案重新判分无法复原新协议下的任务链。上述差异也影响[冻结产品 v1](product-baseline.md#memoryarena-推理购物和渐进式搜索)，其结果单独保留。

[0b88ed0](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/0b88ed0b7d375cce4d6ba33394185264e446a3ed) 起，新运行和复核使用同一条[原生答案提取规则](omni-protocol.md#渐进搜索原生答案与上下文上限)。14 上对历史日志逐步核对，研究两份分片包含 1,602 个已完成的单侧步骤，其中 1,590 个来自共同有效组。合计检查还包括产品快照的 326 步，两轮各自统计。核对文件为 `receipts/search-extraction-NIbxePZ6/extraction.json`，SHA-256 为 `b5d91d9541aeb4ed768c9560cf0fc18cb7deca5a281923fa0ed8b8b5c1bd9e37`。

## 运行条件与成本

两侧使用 MemoryArena `6cd9de1` 的 Agent、同一套 E5 公共搜索索引、`qwen38_27b_junlian_tp4` 及原生裁判模板。温度 0，关闭思考。子题上限 35 轮、末题 30 轮。每次工具检索最多 10 个片段，每段 512 token。生成和裁判上限分别为 15,000 与 8,000 token。Agent 输入预算 224,000 token。按[原始传输协议](omni-protocol.md#memoryarena-渐进搜索语料索引)在超限时替换最早的工具正文，保留原始日志和最新批次。查询传输上限为 130,000 字符。

对照采用官方 BM25 的 2,048 token 分块和 top-3。研究候选为 `span-coverage`，上限 2,000,000 字符和 160 条，记忆上限 120,000 token。每来源最多取 3 段，前后各扩 1,024 字符，交付时还要服从查询剩余预算。产品 v1 使用 48,000 字符和统一推荐配置，不能把两轮差值归因于某个单独策略。

| 已记录用量 | BestMemory | BM25 |
| --- | ---: | ---: |
| 共同有效组的 Agent 返回 | 11,114 | 11,576 |
| 其中替换过早期工具正文的调用 | 1,946 | 2,208 |
| 共同有效组的 Agent 输入 token | 1,093,893,260 | 1,153,826,120 |
| 单次最大输入 token | 211,944 | 211,406 |
| 含未配对步骤的已记录 Agent 返回 | 11,403 | 11,576 |
| 含未配对步骤的已记录裁判返回 | 807 | 795 |

原研究版本没有保存 SDK 召回时延。返回数不含未留存的中断请求和 HTTP 重试，不能作为完整计费量。两个分片在 14 上并行，最后一个于 12:30 完成。

## 在 14 上复算

以下命令使用原始分片和对应的历史复核器，写入独立目录。与原自动合并器 `bbf857d` 比对所有逐组数据、共同有效数和原生指标。两份合并件包含不同版本的审计信息，文件摘要不同。没有新增模型调用。

```bash
set -eu
B="$HOME/best-memory-eval";V="$B/venv/bin/python"
cd "$B/checkouts/evolution-71e8086f0e"
test "$(git rev-parse HEAD)" = 71e8086f0e6f6fef10f6a3b82ea170d037ced13b
test -z "$(git status --porcelain)"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
S="$B/receipts/memoryarena-search-bm25-spans-budget-dev"
U="$B/upstream/MemoryArena"
P="$B/receipts/memoryarena-search-panels-v1/panel.json"
F="$B/data/memoryarena-da1a37c8/progressive_search/data.jsonl"
"$V" - "$S"-shard{0,1}.json <<'PY'
import json,sys,pathlib
for file in sys.argv[1:]:
 doc=json.loads(pathlib.Path(file).read_bytes())
 assert 'jointly_valid' in doc and len(doc['rows'])==55
PY
umask 077
D=$(mktemp -d "$B/receipts/search-review-71e8086-XXXXXXXX");echo "$D"
time nice -n 15 "$V" benchmarks/merge_memoryarena_shards.py --task search --upstream "$U" --panel "$P" --dataset "$F" --receipt "$S-shard0.json" --receipt "$S-shard1.json" --output "$D/merge.json"
sha256sum "$S"-shard{0,1}.json "$D/merge.json" "$P" "$F"
OLD="$S-verified-bbf857d/merged.json"
"$V" - "$D/merge.json" "$OLD" <<'PY'
import json,sys
from pathlib import Path
from smoke import digest
a,b=[json.loads(Path(f).read_bytes()) for f in sys.argv[1:]]
p=a["protocol"]
for key in ('rows','jointly_valid','official_metrics'):
 assert a[key]==b[key]
assert p['search_verifier_sha']==digest(Path('benchmarks/official_memoryarena_search.py'))
assert p['merge_runner_sha']==digest(Path('benchmarks/merge_memoryarena_shards.py'))
assert all(digest(Path(sh['receipt']))==sh['sha256'] for sh in p['shards'])
print(a['official_metrics'],a['search_diagnostics'])
PY
```

| 原件 | SHA-256 |
| --- | --- |
| 题单 | `62792deb05a10a1edfb65693593bd0e8cd825e209e957336d1947f3537eac9b3` |
| 数据 | `b445ee36fa3ccb9ad08eae9e7adda86bbc64f14f1e2a0682a8b2085cdb8e4c0e` |
| 分片 0 | `e6117c1f6293dc0582fea72add15857bc9d21c9dc033ee1c61e0a959cfb5d6c0` |
| 分片 1 | `13ade8d26cfff2ca2ec25355b7119658195617521b21c60a8611be3abd7d6837` |
| 初次合并 | `d524e29a75f51cc1654cb260b24a3fc7e864f3d3b291970d13afe5852eaca235` |
| `receipts/search-review-71e8086-BbvUv4qm/merge.json` | `e06d633dd446498f37e51c9355d8aa1b45541cf602b1202e7a86ae37fe08f41a` |
