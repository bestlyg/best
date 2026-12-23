# 长查询分段的开发验证

**结论**　[measured.query](../docs/guides/retrieval.md#避免长查询被静默截断) 能区分原来因右截断得到相同向量的 4 组查询。完整长度 EventQA 的两次开发答题都是推荐版与实验版逐题持平。分段增加编码次数，暂不进入推荐配置。下列实验只在 14 服务器进行，未改题目、模型提示、原生判分或产品榜。

## 输入复核

在 `42e751f` 用冻结的 E5 和产品 v1 的[原始查询](product-baseline.md#查询在向量编码时丢失了什么)复核。11 个面板共 1,781 次请求，原先 590 次发生截断，累计溢出 306,239 个 token。输入与上一轮的配置、协议、原件、审计及模型摘要逐面板一致。复核耗时 120.080 秒。

| 面板 | 请求 | 原先截断 | 分段后总段数 | 单次最多段数 |
| --- | ---: | ---: | ---: | ---: |
| ALFWorld | 120 | 66 | 200 | 4 |
| InfBench | 100 | 100 | 2,032 | 32 |
| EventQA 完整长度 | 500 | 413 | 913 | 2 |
| ReDial | 200 | 10 | 210 | 2 |
| PersonaMem-v2 | 120 | 1 | 121 | 2 |
| LoCoMo、LongMemEval-S、两项 FactCon、DB、常规 OS | 741 | 0 | 741 | 1 |
| 合计 | 1,781 | 590 | 4,217 | 32 |

逐条验证各段拼接可还原输入、每段含查询前缀和特殊 token 都没有溢出。4,217 是全部执行时需要的查询编码次数估计，约为原先的 2.37 倍。实际只对原来发生合并的不同输入执行双侧向量推理，关闭查询缓存。ALFWorld 的 3 组覆盖 10 次请求、10 个不同完整输入，InfBench 的 1 组覆盖 62 次请求、2 个不同完整输入。每组内原向量逐值相同，分段后每组内互不相同。没有检验全体输入两两互异，也无法从向量差异推出准确率提高。

## 同环境配对

在 `b965816` 上两批都先做离线对照，再对 EventQA 做原生答题。推荐版和实验组使用同一 E5、`qwen38_27b_junlian_tp4`、完整原生历史、48,000 字符、160 条上限和相同渲染。仅替换向量检索通道的查询编码器。推荐配置 SHA-256 为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`，实验配置为 `219d0994b9e69603175e159364925cc357359ac868c1c9e9870c9435f3c1dd1d`。全文检索、正文向量、索引、融合和预算排序均不变。

| EventQA 原生 substring exact match | 有效 / 计划，历史数 | BM25 | 推荐 → 分段 | 换选材 / 仅调序 / 不变 | 召回 p50 / p95，毫秒 | 两轮用时，秒 |
| --- | --- | --- | --- | --- | --- | --- |
| L2，2026-W51-query | 5/5，5 | 5/5 | 4/5 → 4/5 | 3 / 1 / 1 | 546.9 / 689.1 → 568.3 / 832.1 | 29.244 + 23.821 |
| L3，2026-W51-pool-regression | 5/5，4 | 4/5 | 5/5 → 5/5 | 1 / 2 / 2 | 652.0 / 754.1 → 537.7 / 933.0 | 25.667 + 21.001 |

- 两批共 10 题、5 份不同原始历史，题目不重合、4 份历史重合。均为公开开发样本。每题从一次编码变成两次。两批分别替换 3 和 1 个引用。7 次交付有变化，候选回答逐题相同，0 提升、0 退化、0 失败。按历史重抽的差值 95% 区间均为 [0, 0]，小样本无法证明等效。
- 每批 BM25、推荐和分段各有 5 次答题请求，原生判分无需模型。实验组复用同提交的 5 条 BM25 对照，两批共少用 10 次请求。重算四份判分报告，结果逐字节一致。两份配对报告逐字段一致。原生分块、区间、选材和上下文摘要与离线交付逐题相同。
- 交付完成后使用官方归一化检查参考文本。10 题的参考文本在查询中均已可见，在各自的原始历史块内均未字面命中。这个指标无法判断推理需要的事实是否交付，未用它筛选题目或调整召回。
- 首批离线只有 EventQA，两侧用时 19.434 和 19.569 秒，各复用 18,461 段正文。第二批离线共 15 题，三项并发上限为 2，两侧用时 108.234 和 38.669 秒。推荐组 LongMemEval-S 额外编码了 958 段，不能用两轮时间差推断分段提速。
- 第二批 LoCoMo 的 5 题来自 3 份历史，标注消息完整交付均为 6/6。LongMemEval-S 的 5 题来自 5 份历史，均为 6/7。两项逐题核对选材、次序、区间和上下文完全相同，没有启动这 10 题的答题或判分。L3 在线数据只代表 EventQA。

## 运行与复核

在 14 上按[分级评估的运行环境](evaluation-tiers.md#在-14-运行)设置 `B`、`V` 和 `MODEL_ENDPOINT`，在线命令启动时输入令牌。输入复核在 `evolution-42e751f86b` 运行，照[原命令](product-baseline.md#查询在向量编码时丢失了什么)将 `--queries` 替换为 `--measure-queries`。以下命令用于复现 `b965816` 的交付和评分。要测当前版本，整体换用同一份干净检出，禁止跨提交复用实验对照。

```bash
set -eu
cd "$B/checkouts/evolution-b965816d22"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
for tier in l2-5 l3; do
  rotation=2026-W51-query
  panels=(eventqa-full)
  if [ "$tier" = l3 ]; then
    rotation=2026-W51-pool-regression
    panels+=(locomo longmemeval-s)
  fi
  args=(--tier "$tier" --rotation "$rotation" --jobs 2)
  D=$(mktemp -d "$B/receipts/query-XXXXXXXX")
  "$V" benchmarks/evaluate.py "${args[@]}" --panels "${panels[@]}" --evidence-only --output "$D/offline-base"
  "$V" benchmarks/evaluate.py "${args[@]}" --panels "${panels[@]}" --evidence-only \
    --evidence-plugin measured.query --output "$D/offline-query"
  "$V" benchmarks/evaluate.py "${args[@]}" --panels eventqa-full --output "$D/base"
  "$V" benchmarks/screen_report.py --run-dir "$D/base" --output "$D/base-report.json"
  "$V" benchmarks/evaluate.py "${args[@]}" --panels eventqa-full --evidence-plugin measured.query \
    --reuse-from "$D/base" --output "$D/query"
  "$V" benchmarks/screen_report.py --run-dir "$D/query" --output "$D/query-report.json"
done
```

### 独立重建离线交付

初版离线汇总只在生成回执时核验上下文。用副本修改轮换编号或渲染摘要并重算正文缓存旁证，旧汇总仍会接受。从 `8b51a88` 起，结算时在原生环境独立恢复题池、轮换、完整历史及原始区间，核验来源版本、选材摘要、渲染摘要和零次答题判分。修改轮换、渲染、选材或调用计数的四份副本均被拒绝。前两批四份原件共 20 次交付均通过新复核。用以下命令复核单侧原件，无需生成新答案。

```bash
cd "$B/checkouts/evolution-8b51a885d6"
"$V" benchmarks/replay_screen_grades.py --panel eventqa-full --evidence-only \
  --run-dir "$B/receipts/queries-l2-5-FiNIcJCt/base"
```

在新版本上实际重跑 L2 离线两侧，耗时 28.816 和 28.108 秒。题单、配置、区间、选材和交付与旧版相同。两轮共 56.924 秒，比原来增加 17.921 秒，包含重新加载原生数据和分块。两版计时来自不同运行时刻。

## ALFWorld 的连续历史对照

在 14 先用 `f8b3a71` 重放冻结产品 v1 的 120 局完整开发轨迹，再用 `02045d9` 比较推荐版、分段后合成向量的 `measured.query` 和各段独立召回的 [`measured_query.search`](../docs/guides/retrieval.md#让长查询的各段独立召回)。三个策略使用同一 E5、原始查询、当时可见历史、词法通道、外层融合和预算。唯一实验变量是向量通道处理长查询的方式。逐步重建并核对推荐版的原生注入指纹。两个检出的平均策略交付与诊断逐条一致。已保存的 120/120 个共同有效结果只用于核验原件，未重新答题、执行动作或判分。

按实际 E5 分词和每步查询摘要独立复核。54 条无需分段的查询，三侧交付完全一致。66 条截断查询，两种分段策略均改变交付，两种实验的交付也逐条不同。

| 120 次固定历史交付 | 推荐版 | 分段合成向量 | 各段独立召回 |
| --- | ---: | ---: | ---: |
| 完整调用与返回对 | 107 | 108 | 109 |
| 倒序的完整工具对 | 107 | 108 | 109 |
| 只交付返回 | 3,374 | 3,726 | 3,573 |
| 有孤立工具返回的请求 | 102 | 115 | 113 |
| 新增 / 移除原用户消息引用 | — | 59 / 316 | 110 / 283 |
| 完整历史轨迹 | 6 | 6 | 6 |
| 总交付消息 | 7,077 | 7,175 | 7,109 |
| 候选两轮的召回 p50，毫秒 | 510.04 / 504.15 | 542.89 | 622.83 |

用户引用和工具对按每个请求累计。独立召回与向量合成相比少交付 153 次孤立返回，也保留了更多原用户消息。相对推荐版，两种实验都减少了用户原话，并增加了孤立工具返回。没有达到升级到答题筛选的依据，两个插件保留为可选。两轮墙钟分别为 162.38 秒和 170.61 秒，每轮复用 7,606 段正文向量，新增 0 段。两轮并行，墙钟包含部分共享负载。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/alfworld-query-segments-HoRHrCbj"
D=$(mktemp -d "$B/receipts/alfworld-query-replay-XXXXXXXX")
cd "$R/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
V="$B/venv/bin/python"
"$V" -P benchmarks/replay_pairs.py alfworld --root "$B" --count 120   --evidence-plugin measured.query --output "$D/average.json"
"$V" -P benchmarks/replay_pairs.py alfworld --root "$B" --count 120   --evidence-plugin measured_query.search --output "$D/segments.json"
"$V" -P "$R/compare.py" "$B" "$D" "$D/compare.json"
```

| 14 上原件 | SHA-256 |
| --- | --- |
| `average.json` | `7fa603ea301cc023cec212ce96eae7575d4a421b8f5ecd3014c38699488a513b` |
| `segments.json` | `105e82c29812d9eec0f51071cc1c3154cdf8c523492e3a7607fde7fbad3c42fc` |
| `compare.py` | `ef78e7f222dea2cc10d4dd269a21e302fe89d7bf3af4a8b5e42f008442c4fc4f` |
| `compare.json` | `b32ef3a0172af1834e9a640544a8515c9dc10dd4738bf5219cb18da28e010c33` |

## 原件索引

目录相对于 14 上的 `$B/receipts`。输入检查和独立复核对目录内的 `*.json` 按文件名排序拼接。离线批按 `base/summary.json`、`query/summary.json` 顺序，在线批按 `base-report.json`、`query-report.json`、`query/paired.json` 顺序，使用 `cat` 拼接原始字节后计算 SHA-256。

| 阶段 | 目录 | 联合 SHA-256 |
| --- | --- | --- |
| 输入检查 | `measured-query-gtUIwJYh` | `3e5e5deb9991a38d5423e7c947f9b980a668805a5b8a14da3b4f06fd0184d267` |
| L2 离线 | `queries-l2-5-FiNIcJCt` | `549fe66ae5ae2591e5d6582198ef921ec8baee954dc8b774baaa17674386abd0` |
| L2 在线 | `l2-query-AZveRxoD` | `18c88b247eaf43aef340d290687720b9ff5ec5933c5bb00643c054d72fd37df0` |
| L3 离线 | `queries-l3-q2wlGgZq` | `6a4778d4e9f5eb52fd288d3974ebfb6ba3b51578a2ac8c310f00388e0abae99c` |
| L3 在线 | `l3-query-j5bigZ4M` | `bbe6454a0796d7012173864ef8ac59ed3348c51595957f5b0419255886ca08ea` |
| 独立复核 | `native-input-verify-YvF1u8Z7` | `522cb91fbfa4b63fbf7ed77f27be06748fa32f1c7ee44c75efe046c18a350162` |
| 新版 L2 离线 | `queries-l2-5-5t0MJ4Ui` | `3c9e815d423d9e0fd393f4ab288c34da99ecce01b749aca04804f2f4564e89a3` |
