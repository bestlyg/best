# EventQA 64K 文档与片段计分开发对照

2026-12-12 在 14 服务器上完成 120 道共同有效题。两种方法各答对 117 题，逐题有一胜一负。**运行顺序存在偏差，本轮保留为开发记录，不能用于比较速度或选择留出候选。**

**[平衡顺序复验](#平衡顺序复验结果)已完成。** 复用同一面板，按文档计分 116/120，按片段计分 117/120。每臂先运行 60 次。相同上下文的一次回答变化足以解释这轮差距，保留文档计分默认值。

## 方法与结果

两臂使用 BestMemory 混合召回，分别建立索引。基线 `hybrid-lexical-spans` 按文档计算 BM25，候选 `hybrid-passage-spans` 在来源窗口上计算 BM25，以最佳命中为来源得分。共用 E5、官方 4096 token 分块、800 字符窗口、160 字符重叠、每通道每来源最多三个区间和每侧最多 1,024 字符的上下文。最终上限为十份来源、48,000 字符。使用 `qwen38_27b_junlian_tp4`，温度 0，关闭思考，生成上限 40 token，使用官方模板与 `substring_exact_match`。三份开发历史与留出历史指纹无交集。

| 按历史标识排序 | 共同有效 | 文档 | 片段 | 片段独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 117 | 117 | 1 / 1 |
| 1 | 42 | 40 | 41 | 1 / 0 |
| 2 | 36 | 36 | 36 | 0 / 0 |
| 3 | 42 | 41 | 40 | 0 / 1 |

两臂准确率均为 97.50%，逐题双侧精确 McNemar p=1。问题来自三份历史，逐题检验只作描述。已核对冻结面板、程序和模型指纹、证据引用范围、字符预算和全部 240 份原生判分，未重试。全部 120 对上下文的 SHA-256 均不同。上下文长度中位数为文档 45,266 字符，片段 47,882.5 字符。复核只对已保存的回答重新评分，不从原始分块重建上下文。

## 顺序偏差和复验

本轮抽题时按哈希值从小到大取前 120 题，执行时又用该哈希的首位决定先后。实际 120 题全部先运行片段臂。第二臂可复用查询编码，且服务器有并发负载。文档与片段观测到的召回耗时中位数分别为 144.01 ms 和 309.62 ms，无法据此分离方法和顺序的影响。

冻结 `c939f96677ca10090f9780f0f9f35057d637ead9` 复验。用独立哈希对每份历史中的题目排序，全局轮换先后顺序，本面板各先行 60 次。每次查询独立计算向量，原文索引仍可复用编码。其余参数不变，独立回执 `memoryagentbench-eventqa-passage-vs-document-balanced-dev-v2.json`。复验使用原开发面板，不能算作独立留出。两臂均为内部组件比较，不作公开排名结论。

## 平衡顺序复验结果

2026-12-12 在 14 服务器用上述冻结版本 `c939f96` 完成。同一份历史内保持先后平衡，每臂分别建索引，查询编码不复用。逐题复核执行顺序、候选 ID、预算、上游源码、模型和题单指纹。全部 240 份原生判分复算一致，无重试。

| 按历史标识排序 | 共同有效 | 文档 | 片段 | 片段独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 120 | 116 | 117 | 2 / 1 |
| 1 | 42 | 39 | 41 | 2 / 0 |
| 2 | 36 | 36 | 36 | 0 / 0 |
| 3 | 42 | 41 | 40 | 0 / 1 |

文档臂 96.67%，片段臂 97.50%，差 0.83 个百分点，逐题精确 McNemar p=1。组内问题共享历史。召回耗时中位数分别为 402.84 和 402.51 ms，运行时有其他任务并发。两臂的上下文在 120 道题上均不同。同一臂跨两轮逐题核对，240 份上下文指纹全部相同，239 份回答完全相同。文档臂有一份回答在相同上下文下从对变错。无法据此判定片段计分有稳定优势。

复验和首轮共用同一批题，不累加分母。复验对应的代码早于格式预算及多轮区间调整。复现时沿用下节参数，答题版本改为 `c939f96677ca10090f9780f0f9f35057d637ead9`，核验版本改为 `1601e719eaa4219990c398e881aa19e01b2f7988`，使用以下文件名。旧协议不提供原文区间，无法从回执独立还原正文。

| 复验回执 | SHA-256 |
| --- | --- |
| memoryagentbench-eventqa-passage-vs-document-balanced-dev-v2.json | `32d6e48d29c09dc8d76deeac616146b5841473dd891c3249daa1344274cbbeda` |
| memoryagentbench-eventqa-passage-vs-document-balanced-dev-audit-v2.json | `baeee20dc33f54f4ed3ae8960316ff1fb63f6cdf182ef2e241ae5abea23fc305` |

## 复现与核验

答题使用 `d5d486307cd46b2bc0a4da035fedadb70e835621`，按[官方 EventQA 对照](omni-protocol.md#memoryagentbench-官方-eventqa-对照)传入 `--split dev --count 120 --limit 10 --budget 48000 --baseline hybrid-lexical-spans --candidate hybrid-passage-spans`。复核使用 `3561245c33a4a31b616409440c3dc617be8edd03`，在相同环境下运行以下命令。复跑请另选输出文件。

```sh
B="$HOME/best-memory-eval"
py="$B/venv/bin/python"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
U="$B/upstream/MemoryAgentBench"
nice -n 10 "$py" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$B/receipts/memoryagentbench-eventqa-panels-v1.json" \
  --split dev \
  --receipt "$B/receipts/memoryagentbench-eventqa-passage-vs-document-dev-v1.json" \
  --regrade "$U" "$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_64k.yaml" "$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet" \
  --output "$B/receipts/memoryagentbench-eventqa-passage-vs-document-dev-audit-v1.json"
```

| 文件或组件 | SHA-256 |
| --- | --- |
| memoryagentbench-eventqa-panels-v1.json | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` |
| memoryagentbench-eventqa-passage-vs-document-dev-v1.json | `dc3d8ae0615489d6b36136d144ab972c09497b8cf603b9407b9bbcc5da5713c5` |
| memoryagentbench-eventqa-passage-vs-document-dev-audit-v1.json | `f5e64b0293b4f7768150795b4fb443803c57be8361d0aaeed6fbe997e3592b8c` |
| E5 manifest | `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091` |
