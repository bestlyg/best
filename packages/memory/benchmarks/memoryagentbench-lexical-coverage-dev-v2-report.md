# 词法召回的片段覆盖诊断

2026-12-12 在 14 服务器复用两个冻结开发面板。FactCon 单跳 32K 的首窗口净增加 1 题，17 题改善、16 题退步。默认仍按文档计分。EventQA 64K 不适合用答案字符串衡量证据覆盖，继续以官方答题评估为准。

## 诊断范围

在相同的官方原文分块和查询上直接调用 `lexical.bm25`，仅替换 `scoring_unit`。每份来源最多三个窗口，窗口长 800 字符，重叠 160 字符，最多十份来源。第一窗口指排名第一的来源的首个命中。所有窗口逐个匹配，不跨区间拼接。检索完成后才用官方的答案归一化和子串匹配函数统计覆盖。未启用向量、证据扩展、重排和答题模型。

| 开发面板 | 全部问题 | 答案出现在完整历史中 | 答案出现在问题中 | 文档 / 片段检索中位耗时 |
| --- | ---: | ---: | ---: | ---: |
| FactCon 单跳 32K | 100 | 100 | 0 | 57.42 / 42.02 ms |
| EventQA 64K | 120 | 1 | 120 | 103.64 / 130.09 ms |

耗时按所有开发题统计，服务器同时运行其他任务。此版复用了抽题哈希决定顺序，EventQA 的片段策略在 120 题中全部先运行。耗时存在顺序偏差，不能据此比较速度。后续评估单独平衡执行顺序。

| FactCon 范围 | 文档 | 片段 | 片段独有 / 文档独有 |
| --- | ---: | ---: | ---: |
| 首窗口 | 52/100 | 53/100 | 17 / 16 |
| 任一窗口 | 99/100 | 100/100 | 1 / 0 |

FactCon 的问题共享一份历史。文本匹配不能判断命中的内容是否为最新事实，也不能排除偶然重合。EventQA 只有一道题满足原文可匹配条件，两个通道在该题均未命中。它不足以评价检索效果。上述统计不计作答题正确率、独立留出验证或产品排名。

## 复现

冻结提交 `edf12217bb390ace0ce00172d25164f981532a89`。在该提交根目录使用以下命令。已存在的回执会被拒绝，复跑需另选输出文件名。

```sh
B="$HOME/best-memory-eval"
py="$B/venv/bin/python"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
U="$B/upstream/MemoryAgentBench"
nice -n 12 "$py" benchmarks/diagnose_lexical_coverage.py \
  --upstream "$U" \
  --dataset "$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet" \
  --config "$U/configs/data_conf/Conflict_Resolution/Factconsolidation_sh_32k.yaml" \
  --panel "$B/receipts/memoryagentbench-factcon-sh32k-source-order-panel-v1.json" \
  --limit 10 \
  --output "$B/receipts/memoryagentbench-factcon-sh32k-lexical-coverage-dev-v2.json"
nice -n 12 "$py" benchmarks/diagnose_lexical_coverage.py \
  --upstream "$U" \
  --dataset "$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet" \
  --config "$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_64k.yaml" \
  --panel "$B/receipts/memoryagentbench-eventqa-panels-v1.json" \
  --limit 10 \
  --output "$B/receipts/memoryagentbench-eventqa-lexical-coverage-dev-v2.json"
```

| 14 服务器 receipts 目录中的文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| memoryagentbench-factcon-sh32k-lexical-coverage-dev-v2.json | `79e88549c4feb0841fb12576822baea8c76402d5b4cbc363655af834c5032343` |
| memoryagentbench-eventqa-panels-v1.json | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` |
| memoryagentbench-eventqa-lexical-coverage-dev-v2.json | `638ef14d716f0997a65860bd6b9f084aa62eba65653a4e9d95856d78a3220c94` |

保留旧版 `memoryagentbench-eventqa-lexical-coverage-dev-v1.json`（SHA-256 `e7e34dc6dce2a20e58b330aa85c1396a432fa684cd123e9f6d67b7d44bdd1aba`）。该版缺少原文可匹配数，不能解释为零召回率。
