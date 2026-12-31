# ReDial 推荐任务跨任务复测

14 服务器使用 [MemoryAgentBench 原生推荐协议](omni-protocol.md#模型筛选对原生-bm25-的跨任务验证) 的完整 200 题，比较官方 BM25 和 BestMemory 的 `hybrid-model-passages`。两边均使用 qwen38_27b_junlian_tp4、官方分块、作答模板、300 token 生成上限和电影实体映射。单题 Recall@5 可能是分数，表格对所有共同有效题的原始值求平均。

| 方法 | Recall@1 | Recall@5 | Recall@10 | 召回耗时中位数（毫秒） | 交付字符中位数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 3.50% | 15.83% | 23.67% | 40.95 | 46859 |
| 模型筛选 | 2.92% | 14.58% | 23.50% | 5439.88 | 1051 |

候选的 Recall@5 低 1.25 个百分点。逐题比较，候选更高 14 题、更低 17 题、相同 169 题。两边各先执行 100 次。所有题的上下文指纹均不同，无空上下文。BM25 有 2 次答题触及生成上限，模型筛选有 5 次。双方都使用完整 200 题，但共用一份历史，无法估计跨历史的置信区间。

这轮保留了开发阶段的短片段选择策略，候选每题额外执行一次编号筛选。在推荐任务上交付的正文显著减少，但没有带来更好的 Recall@5。两臂的检索方法和筛选过程都不同，不能直接认定是上下文变短导致成绩下降。下一次验证可在同一检索结果上比较完整消息与进一步筛选的差异。本轮不支持把短片段筛选作为通用默认值。

## 回执核对

固定版本 `70246f422ea555b82ee95db2e45d0862f8f526ca`。按上述协议使用官方字典、editdistance 0.8.1 和 PYTHONHASHSEED=0。候选首次两次召回超时、一次 JSON 解析失败。只重试 3 个不完整配对，其余 197 对逐条一致。按原题目身份核对合并前后结果，复算 200 次 BM25 排序、200 次候选召回、200 次模型选材请求与响应指纹、400 个原生判分。重放利用已保存的选择和回答，不再次调用模型。

14 上的目录为 `$HOME/best-memory-eval/receipts`。合并器使用 -retry 回执和新的审计输出路径。

| 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-redial-full-panel-v1.json | `3b7eecda5fbdf85a27cc0ae8eef78320f4bdfb9f86bf6d3db5f2067f4019b05a` |
| memoryagentbench-redial-id-selection-transfer-v1.json | `2bb19ae2d5a537083637430699a051585cc74f1d5570edf84f994f18d30ab4bb` |
| memoryagentbench-redial-id-selection-transfer-v1-retry.json | `e082f39a8ff4703fa1c8fda9de6d8b7587519144562d1ccc0e78275e5c19a36c` |
| memoryagentbench-redial-id-selection-transfer-v1-retry-audit.json | `5273840e74a5823f4442dc70d4afff62eea4af12cfc396688afa9d77d0dffb08` |

## 归档章节与原文交付

2026 年 12 月 16 日，在 14 复查[推荐版的 200 题回执](product-baseline.md#redial-全量复验)。原生 BM25 和推荐版均交付 600 条引用，每题各 3 条。363 个完整原生块的正文长度中位数为 15,605 字符，每块内的归档对话标题数中位数为 14。下表检查官方参考片名是否逐词出现在已交付的连续区间。片名先按官方字典映射及统一归一化，再排除题面已经提供的片名。178/200 道题有至少一个只在历史中出现的参考片名。字面出现也可能来自无关对话。

| 已核验的 200 题 | 原生 BM25 | 推荐版 |
| --- | ---: | ---: |
| 至少交付一个题面未出现的参考片名 | 83 | 90 |
| 交付该题所有仅在历史出现的参考片名 | 66 | 72 |
| 独有片名覆盖的题 | 19 | 26 |
| 原生 Recall@5 | 15.58% | 13.00% |

[6233736](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/623373692aaab6fe15c2593dc13853fdb6fc467d) 提供 `relevant.section`。本次适配只声明原生归档的 `Dialogue ` 行前缀。SDK 用查询词和本次候选的章节词频选取连续原文，沿用精确来源版本与字符坐标。适配器在 SDK 交付完成后才统计参考片名。配置和其他格式示例见[分节归档接入](../docs/guides/retrieval.md#在分节归档中交付相关章节)。

| 14 上的证据回放 | 样本 | 参考片名出现 | 引用数 | 实际交付字符合计 |
| --- | ---: | ---: | ---: | ---: |
| 冻结已有来源顺序，交付后选节 | 200 | 90 → 40 | 600 → 600 | 9,376,658 → 1,465,960 |
| 推荐装配，预算分配前选节 | 5 | 2 → 4 | 15 → 105 | 235,005 → 238,917 |

第一组回放只读取原来已选的 3 个来源，逐题校验交付来源顺序和原始区间，压缩后有 50 题失去片名，未补回任何一题。第二组直接运行两套 SDK 装配，在同一份完整历史、同一 E5、RRF 和 48,000 字符预算下，章节选取提前到预算分配之前。采用最近一次已登记 ReDial Quick 的冻结五题，保留两道原有命中并新增两道。两组分别用时 10.743 和 33.895 秒，无模型请求。201 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy 均在 14 通过。

预算分配前选节随后完成 **5/5** 对原生验证，推荐版 Recall@5 为 **6.67%**，章节版为 **13.33%**，1 题提高、0 题下降。双方重新调用同一 Qwen，保持原生模板、关闭思考及 300 token 上限。10 次作答全部有效，原生阶段用时 35.130 秒。离线审计逐题重建原文和请求，复算 10 次原生判分。两臂共享同一份历史，单题变化只能视为开发信号。

在 14 使用同一绝对路径复算，驱动在标准输出末行写出 JSON。原始输出保留官方加载进度。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/redial-section-delivery-5wfqB86I"
P="$B/receipts/redial-title-diagnostic-m3KbIlQ9"
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$D:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/venv/bin/python" -P "$P/presence.py" "$B"
for mode in fixed live; do
  "$B/venv/bin/python" -P "$D/delivery.py" "$B" "$mode"
done
env -u MODEL_ENDPOINT -u BEST_MEMORY_API_KEY \
  "$B/venv/bin/python" -P "$D/answer.py" "$B" "$D" audit
```

| 14 上的回执或复核文件 | SHA-256 |
| --- | --- |
| `$P/presence.py` | `30ae51604ad756a67e108b4061ead2ce15e5bee60848d7f8ef9d370d88a35fae` |
| `$P/presence.json` | `d9e45377968ed1beed8c182068e5a0bb8fbaa6a4bc3c0a2411cf4d7bc7d5ce89` |
| `$D/delivery.py` | `21e4bc1e6cd5c239e1fe1459580ecdda39f45bbbc1afea9cdd5660f8d5dc7160` |
| `$D/fixed.json` | `ee80f6c73e85a4e170d28325cb206fc52ec4c26fb3179dc9128cd866b28799c9` |
| `$D/live.json` | `f58ae3cb87188a78b5ef691bac8bf56480c74938cc49234c6f3d495808e4d4cb` |
| `$D/verify.log` | `4552d337ea7899dd9c0f2b4649684f846e8e2232c8d07431859c2b5fc4e45467` |
| `$D/answer.py` | `2ff0a6b79481334ac6d7e97c377b6057d5c92aeb8eeb079197268b4326a3d4bb` |
| `$D/native.json` | `3ac428fd90758423bfff3c39864d463f0ba2ffb8ce174ad63908aa8dd6b5ada0` |
| `$D/audit.log` | `b53c3a42bce3d9e8b67fb1b8d252b6183a6a3dbef5d48ff4eb176d49a077f181` |

### 另外 20 题的原生开发复验

沿用预算前选节和同一检出。从正式题池排除首轮 5 题，按问题长度分层抽取 20 题。抽样只读可见题面长度和身份，两个题单交集为零，仍共用一份完整历史。两侧每题均采用同一原生模板、模型和选项。**20/20 对有效。Recall@5 从 15.00% 升至 18.33%，1 题提高、0 题下降、19 题持平。**

字符预算仍为每题 48,000。推荐版 60 个来源引用、935,772 字符，章节版 412 个来源引用、956,761 字符。片名覆盖由 5 题变成 7 题，3 题补上覆盖、1 题失去覆盖。此次原生得分提高发生在新增覆盖的题上。首轮五题的唯一得分提高来自两侧本就能看到参考片名的题。两轮都用同一份历史，这些统计不支持跨历史效果，引用文字出现也无法单独说明答题变化。

两臂各作答 20 次，无失败。证据准备 81.033 秒，在线轮用时 127.082 秒。移除模型凭据与地址后，按原始上下文和模板复算 40 次原生判分。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/redial-section-delivery-5wfqB86I"
S="$B/receipts/redial-section-standard-qzopRnHs"
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$S:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
env -u MODEL_ENDPOINT -u BEST_MEMORY_API_KEY \
  "$B/venv/bin/python" -P "$S/answer.py" "$B" "$S" audit
PYTHONPATH="src:benchmarks:$D:$B/memoryagentbench-deps:$B/arena-deps" \
  "$B/venv/bin/python" -P "$D/score_coverage.py" "$B" "$S"
```

| 14 上的回执或复核文件 | SHA-256 |
| --- | --- |
| `$S/draw.json` | `640bb94f536876c449b2855633a7c95fa88000fd1cb1b336a55eedbb8d4da2f9` |
| `$S/delivery.py` | `cb5f977b5f5b716fb625fc62c78663da0f2872522f91454ae299f6f51c5c9b1f` |
| `$S/live.json` | `7928ab1ee61c56f8bd54b23fbd72fc77bbda312c14293f4195d790ba73c7f3d0` |
| `$S/answer.py` | `24e91c138b926b2eaf9d4c5094b62b17f37674d7ae188d29c1024ce658be25c9` |
| `$S/native.json` | `0d8e664f2cb90c6eb62d85a7d4c590d7c6943de6610c5334875b49367694763b` |
| `$S/audit.log` | `42858cd4c45248c08266f14f2f64b590db3224bc879d214641a03256c0f2b011` |
| `$D/score_coverage.py` | `1a4b8f458410a083a8fe7786094a460f2af60aad9e0a30d287f16982c099769d` |
| `$S/scored-coverage.json` | `b70e4f07849d9d930a2b45fb300fa6b905afb2bc7c3c6bc7910e34fa9ec6433b` |

### 多连接部署的回放检查

[e1c8d60](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/e1c8d6044c08508dd279b75e544d318312eccfe4) 支持在 `relevant.section` 配置 `connection_ids`，让共享一次召回的多个连接按各自的归档格式处理。14 上的 SDK 测试在两个连接写入相同标题格式的原文，只有指定连接的原文会投影为章节。201 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy 均通过。

以该提交重放原 200 道题的固定来源选材。把插件显式配置到原归档连接后，200 题的来源顺序、区间、上下文摘要和覆盖统计逐条一致。配置空连接列表时，200 题均保留原交付。分别用时 12.186 秒和 11.060 秒，未调用模型。

在 14 使用新版检出，沿用本节前面的数据和分词环境：

```bash
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
C="$B/receipts/section-connection-scope-ev4GZeoH"
cd "$C/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken" PYTHONHASHSEED=0
for scope in scoped empty; do
  SECTION_SCOPE="$scope" "$V" -P "$C/scoped_replay.py" "$B" fixed
done
```

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `$C/scoped_replay.py` | `a7def15973adea82332a444e5c1d591a7e459ef3c990ba0347a8d64f62505635` |
| `$C/scoped.json` | `f7680205b9f07c4e048fb186e0227e89eb0123f7768d6c37b358e86d28c8237f` |
| `$C/empty.json` | `e547839dba320b5f8e2545a94a1e52cdae5db345b8a3f8` |
| `$C/verify.log` | `c97dd2a9674a8f57f96e3fcf4452824b0045471d63e4b08fad8fc4a3cb6c3250` |

### 200 题公开复验的证据阶段

14 上沿用 `6233736` 和轮换开发轮的两套装配，在同一份完整公开历史上运行官方 200 题。推荐版 200 份交付的来源顺序、区间、字符数和摘要均与已归档的产品回执一致。章节版继续在预算前选节，两边都使用相同的检索模型、候选上限和 48,000 字符交付预算。

| 证据阶段 | 推荐版 | 章节版 |
| --- | ---: | ---: |
| 交付题面未出现的历史参考片名 | 90/200 | 98/200 |
| 来源引用总数 | 600 | 4,324 |
| 交付正文中位数（字符） | 46,869 | 47,865 |
| 交付字符合计 | 9,376,658 | 9,560,728 |

两侧交付的上下文全部发生变化，27 题新增片名覆盖，19 题失去覆盖。证据准备耗时 716.668 秒，阶段内未调用答题模型。随后从该份冻结交付继续运行推荐版、章节版和同环境原生 BM25 的三臂比较。这 200 题属于已使用的公开历史，证据覆盖统计单独归档。

| 14 上的原件目录 `$HOME/best-memory-eval/receipts/redial-section-public-qGGHrNAX` | SHA-256 |
| --- | --- |
| `delivery.py` | `907d7da6cbc591858faccf64d97542f3c3f3af8607585a5c673ae095c1ad1ad3` |
| `live.json` | `8bc98aeb9352a1fbbbd5ccbf0b9154bb4f25d02a44dc4930a086565b876d08a3` |
| `answer.py` | `99036c33e53f539d59a59700798a44c3f246bc6886caab5adb460e211f8ad847` |

### 200 题原生三臂结果

2026 年 12 月 16 日，14 上完成同题 **200/200** 个有效配对。推荐版和章节版用同一 E5、RRF、候选规模及 48,000 字符交付预算，唯一区别是章节版在预算前调用 `relevant.section`。三臂共用原生模板、片名映射、Qwen3.8 27B、temperature=0、关闭思考和 300 token 的回答上限。推荐版与章节版的相对先行顺序各占 100 题，BM25 的位置按题轮转。

| 方法 | Recall@1 | Recall@5 | Recall@10 | 答题请求 | 交付字符中位数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 推荐版 | 2.33% | 13.33% | 25.25% | 202 | 46,869 |
| 预算前选节 | 3.92% | **17.33%** | **27.58%** | 203 | 47,865 |
| 同环境原生 BM25 | 3.50% | 15.67% | 23.92% | 200 | 46,859 |

按题比较 Recall@5，章节版较推荐版提高 **4.00 个百分点**，21 题更高、8 题更低、171 题相同。相对 BM25 提高 **1.67 个百分点**，21 题更高、13 题更低、166 题相同。每臂均有 2 次回答触及生成上限，沿用官方判分。请求数含重试，无无效配对。原生答题和在线评分共用时 1,791.881 秒。

独立检出用时 136.016 秒复算全部 600 个原生判分，逐题核对两种 SDK 交付的冻结区间、BM25 排名、三侧答题请求与返回指纹及执行次序，未重新请求模型。200 道题共享同一份已用于开发的公开历史，无法评估跨历史的稳定性。选节保持按来源格式配置，未晋升为推荐默认值。公开参照 18.3% 使用不同模型，见[公开成绩与比较口径](sota-reference.md#memoryagentbench)。

在 14 上离线复算，驱动末行输出聚合结果。此命令由已归档的独立检出执行。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/redial-section-public-qGGHrNAX"
J="$B/receipts/redial-public-independent-replay-OxLPpUsV"
C="$B/receipts/recommendation-cache-replay-MGeX2NWo"
cd "$C/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/venv/bin/python" -P "$J/replay.py" "$B" "$R"
```

| 原件 | SHA-256 |
| --- | --- |
| `$R/native.json` | `c5204081421ac7617f79659cdff636a23a03fcf6accf3d15ca85b39215b14d95` |
| `$J/replay.json` | `af5aed381435379e18c646745a48122f0620d4667392775af353c21840fa787c` |

#### 每份来源提供两节的开发检查

在 14 上用 `3a4a4d4` 的 [`max_sections` 配置](../docs/guides/retrieval.md#在分节归档中交付相关章节)，沿用同一 200 题和完整历史，把单份来源在预算前可提供的章节数从一增加到二。对照准确复用上节已冻结的单章节交付。仍按相同的 48,000 字符预算分配，并逐题核验两侧原文区间。

| 证据指标 | 每份来源一节 | 每份来源最多两节 |
| --- | ---: | ---: |
| 交付题面未出现的参考片名 | 98/200 | 98/200 |
| 交付引用总数 | 4,324 | 4,348 |
| 交付字符中位数 | 47,865 | 47,877.5 |

118 题的交付发生变化，1 题新增片名覆盖，1 题失去覆盖。本轮用时 536.477 秒，无答题或裁判请求，也没有复用不同上下文的旧答案。每份来源一节仍为默认，最多两节可由宿主按来源格式显式启用。

| 14 上原件目录 `$B/receipts/archive-section-count-3a4a4d4-wwDAlAZk` | SHA-256 |
| --- | --- |
| `redial-two.py` | `e22579c34921effaf14012a32932a9d90fff072ad577b852ddc9e2047c2826ad` |
| `redial-two.json` | `945be8e0eccde05739d67c09ec78208b3495112743028c81146d478ac6f78b97` |
| `redial-two.passages.json` | `e2703c2b1a799b92ee9c8afb6c4b158c8f0cf4ddac572fe08cb84f694d6fc9c5` |

#### 字面片名覆盖与实际得分变化

在同一 200 题上补做事后诊断。每题排除题面已提供的参考片名，再用原生目录映射和已核验的字符区间检查字面覆盖。下表用原生 Recall@5，覆盖分类没有用于召回、选节或答题。

| 参考片名覆盖 | 题数 | 推荐版 | 预算前选节 | 候选更高 / 更低 |
| --- | ---: | ---: | ---: | ---: |
| 从无到有 | 27 | 0.00% | 9.26% | 4 / 0 |
| 从有到无 | 19 | 7.89% | 0.00% | 0 / 2 |
| 两侧均覆盖 | 71 | 23.94% | 29.58% | 12 / 4 |
| 两侧均无额外覆盖 | 83 | 9.84% | 13.45% | 5 / 2 |

全量 8.0 个单题分值净增中，7.0 来自字面覆盖状态相同的题。包含全部参考片名的比例、语义支持和可组合上下文均可能不同，因此不能把净提升只归因于片名出现率。复查脚本及 JSON 位于 14 的 `$B/receipts/inspired-transfer-inventory-WKgccwvc`，分别为 `redial-strata.py`（SHA-256 `4784a862d0532a254d1657b9e385d788bdc882727b2000ce8bbfc3a207d5a0f5`）和 `redial-strata.json`（SHA-256 `cc9f2a3f6c2befc770a098ae98d6829d7e5ab296ad634a1885001971692fbfef`）。沿用本报告的原生分词环境，在 `PYTHONPATH` 加入 `$R` 和 `$B/upstream/MemoryAgentBench`，使用 `"$B/venv/bin/python" -P "$B/receipts/inspired-transfer-inventory-WKgccwvc/redial-strata.py" "$B" "$R"` 可复算。

#### 独立推荐对话语料

在 14 固定 [INSPIRED 官方发布](https://github.com/sweetpeach/Inspired/blob/782d7c1845d11f75d2542809c7f2a51b63ef0304/data/dialog_data/README.md) 的提交 `782d7c1845d11f75d2542809c7f2a51b63ef0304`。用对话 ID 及有序角色和发言计算的转录指纹复核，三份文件之间无相同 ID 或相同完整转录。该快照实际包含训练 801、开发 99、测试 99 份对话，开发及测试比发布说明各少一份。测试文件仅用于资产指纹、记录数量和分区交叉检查。INSPIRED 用于独立语料迁移，ReDial 官方榜单仍使用原协议。[INSPIRED 论文](https://aclanthology.org/2020.emnlp-main.654/)

| `$B/receipts/inspired-transfer-inventory-WKgccwvc` 下的文件 | SHA-256 |
| --- | --- |
| `train.tsv` | `b998f43d0d5ab8f514770639617f85baa0067efe57a44e3b7b5964f40cffaf3a` |
| `dev.tsv` | `15a955be002222ba9e95f886802e06a91fb5e457f8a25deae3e7908d58faa947` |
| `test.tsv` | `a10f63ff26045158460730d4829ffba74bee86fb744d9f48c1c1c511ef609993` |
| `inventory.json` | `53891139ac24a24631c957227bbb94636c50b89d55c98e7391dd62ebafdc3451` |

按对话 ID 的固定摘要把训练集分成 266、286、249 份对话的三个互斥档案。每份对话用相同的 `Dialogue ` 标记序列化，保留角色和完整发言，使用 ReDial 复验的 4,096 token 分块。102 块中 89 块含至少两个归档对话标题。开发请求只保留推荐者首次提到前文未出现片名之前的完整可见历史，参考片名只用于离线覆盖核对。按固定次序从三个档案各取 2、2、1 个开发请求，沿用同一 E5、RRF、48,000 字符预算和章节插件配置。推荐版合计交付 18 条引用，章节版 36 条。整轮用时 280.704 秒，10 份原文交付和访问边界在 3.018 秒内独立复核。

五道开发题的参考片名在各自获准档案中均未出现，因此两侧的字面命中均为 0/5。扩展到完整开发集做原文可见性诊断，96 个符合题面条件的请求中，仅 3 个在指定档案里有逐字参考片名，即使合并三份档案也只覆盖 4/96。这个字段无法检验章节选择对推荐质量的迁移收益。未生成推荐答案，也未挑选含有参考片名的题来代替原开发组。测试集保持封存。

| 开发回放原件 | SHA-256 |
| --- | --- |
| `development.py` | `4318f356e842a5cf26563bc7b0bfcfab8b08b8b54daff339b7596874f3227b5c` |
| `panel-dev.json` | `7995a28869d740de019f48b05d2a808f3e0d493801a8bacc996bc9b60861c3ad` |
| `development.json` | `346425bae84043ce5c2af78844c72a0fa75984f64f23b6aedc0d68cbcd21e920` |
| `verify-development.py` | `32e3f7e9be777430d637989a55bd5e676132ad6b86c16bb43f9de0351502585f` |
| `development-audit.json` | `8d6db2caee7b4b129ea3c61a1b453ca4e8dd13984927c3ee535e25558afcca0d` |
| `development-ceiling.py` | `fed6f56fcdbd0537d9358b962b705c4d0253daf07c3a1558692d1a1cd89f79a1` |
| `development-ceiling.json` | `741a34dab7acdf1b97d0084f5a67c75a4d54dd4cc295759681d1ba3ea123b64b` |

### 原生离线复算耗时

[4987e8a](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/4987e8a5f8d2e85842fa8492412321f6d471c914) 使 ReDial 离线复算在同一份已验证的电影目录内复用匹配结果。确认大小写折叠后完全相同的片名时，沿用上游候选去重顺序取首个零距离结果。其余查询调用原生编辑距离函数。答复解析、前三种 Recall 指标、同名处理及最终分数仍调用原生逻辑。

| 14 上的复算检查 | 已核对的判分 | 秒 |
| --- | ---: | ---: |
| 相同抽样，直接原生匹配 | 40 | 81.342 |
| 相同抽样，仅复用原生匹配 | 40 | 47.654 |
| 全量，仅复用原生匹配 | 400 | 228.379 |
| 全量，复用匹配并处理精确片名 | 400 | 75.797 |
| 新版入口，含原生输入、BM25、出处和请求指纹重建 | 400 | 85.418 |

全部复算分数与冻结的 200 题原件逐项相同，未重新调用答题或裁判模型。精确路径的 40 个结果另与原生匹配函数逐项比较。新版入口在 14 通过 201 项 SDK 测试、37 项评估契约测试、Ruff 与 mypy。上节公开复验的原生作答沿用起跑时的冻结检出，完整回执由新版入口独立审计。

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `native-grade-verification-cost-0Sl5cP7L/check.py` | `2ce1c39cb8971085f3ec43d61967160d04f1c9e8cfb85a5eb33b025f6c4cf650` |
| `native-grade-verification-cost-0Sl5cP7L/check.json` | `a93ab892e75ebff5ff0d16b788fbf90b32b3d69d54f49219d51c94d8eb1bec91` |
| `native-grade-verification-cost-0Sl5cP7L/check-exact.py` | `7a679e8507565fed7a5355dcb89e60b1f8457523cbee29ab511bbe094ec07032` |
| `native-grade-verification-cost-0Sl5cP7L/check-exact.json` | `896f39a2c443921beccc836727b3ac317c032ac172d4d29212bd3643b5cc4cc5` |
| `recommendation-cache-replay-MGeX2NWo/native-grade.json` | `691641501890c83ef4eb150463f734c561c236b06578145bb68b1d28eabb0` |
| `recommendation-cache-replay-MGeX2NWo/verify.log` | `cadbf748c0b826dca3163aac8b415ddc441d6208337165781864fac8a81e4018` |
| `redial-public-independent-replay-OxLPpUsV/replay.py` | `7e501b34ab9a8fa6e4a08838d99c43c1414023a26145279f5b242605658fe75f` |

### TypeScript 章节选材回放（2026-12-28）

24 使用原冻结开发池的 200 道题、按原生 BM25 排序的每题前 160 个来源，以及同一个原文行前缀。回放只向选材器提供原始查询和候选正文。新版 TypeScript `72e8612` 在 **200/200** 题逐来源交付与 Python 相同的原文片段，旧版 `4756c8a` 对应 **0/200** 题逐来源一致。

| 章节选材器 | 覆盖的来源候选 | 交付正文字符合计 | 回放墙钟 |
| --- | ---: | ---: | ---: |
| 旧版 TypeScript | 32,000 | 84,467,722 | 19.12 秒 |
| 新版 TypeScript | 32,000 | 80,617,170 | 35.84 秒 |
| Python | 32,000 | 80,617,170 | 75.83 秒 |

此轮仅比较预算分配前的章节选材。墙钟含进程启动与序列化，不含构建。线上 `2026-W53` 预先冻结的 20 题使用同一 Qwen 与官方判分，比较显式启用章节选材的 TypeScript 候选与同批原生 BM25，原生小样的独立结算见下节。

24 目录为 `ts-redial-section-parity.xxPUAaDx`。离线回执 `verified.json` 的 SHA-256 为 `677b8e7d0f805cf4fea6e236aa7395ca4bfab30f47853b5081e4015f6fc095a1`。原生小样保存在该目录的 `screen/`。

### TypeScript 章节选材原生 20 题结算（2026-12-28）

`72e8612` 的 TypeScript 章节选材在 24 对同一份公开开发历史的冻结 `2026-W53` 题单完成 **20/20** 对。两臂使用同一 Qwen 模型、原生提示及官方 Recall@5。原始题面、待选来源和章节标题参与选材。

| 共同有效 / 计划 | TypeScript 章节选材 | 同批原生 BM25 | 净差 | 逐题胜 / 平 / 负 |
| ---: | ---: | ---: | ---: | ---: |
| 20 / 20 | 29.17% | 9.17% | +20.00 个百分点 | 6 / 13 / 1 |

按原始题序、答题请求摘要、候选交付来源和原生评分入口独立验算 **40** 个判分。完整面板汇总器要求覆盖 200 题，先前的小样汇总因此退出。小样独立复核直接使用冻结 `check-20` 序列，保留原始答题回执。公开 200 题参照为 Claude 3.7 Sonnet 的 18.3%。200 题同环境 MemOS OSS 配对已排队，复用同一 `sections.toml` 并等待原生检索收件。[公开参照](sota-reference.md#memoryagentbench)

- 原始 `ts-redial-section-parity.xxPUAaDx/screen/redial.json` SHA-256 为 `9601cfab4d9ee43d9c58afc7bc69f7911f6ead9239d60ef7bee933149c775eba`，配置摘要为 `cf91efb215af3725f24999c7e981413648ed0e5e2c5e78859a6b0bd7b9e786c6`。
- 独立复核 `ts-redial-section-screen-audit.tsV17VAd/verified.json` SHA-256 为 `2aa61732b9003e911299ae8af418c5dfd4462925a5ef967ef5bfeedf0b0182b7`。原生竞品续跑目录为 `ts-redial-sections-memos-pair.VKt6fR9p`。

复核器新增 `--development-screen` 后，在 24 从同一原始回执再次复算 **40/40** 个官方判分，核对冻结题单、原生 BM25 证据与 TypeScript 的逐题入模请求。逐题结果与之前的独立复核一致。可复用复核回执 `ts-mab-native-screen-cli.qIzWLInS/verified.json` 的 SHA-256 为 `2936e3493e5d669d40139b2fe03a4e58f82e4590b8fd8fce43d70207a182bdcc`。原生 MemOS OSS 的 200 题取证已在 `ts-redial-direct-memos-prefetch.HitV3uFn` 独立启动。

### TypeScript 默认装配的 200 题复判与章节选材扩测

24 上以 TypeScript `qwen38-27b@2.0.1`（`ecb9f19`）完成 `2026-W52` 的 **200** 题公开开发池。**200/200** 对共同有效，覆盖一份完整归档历史。每题原生 Recall 用未舍入分数求均值。

| 方法 | Recall@1 | Recall@5 | Recall@10 | 入模证据字符中位数 |
| --- | ---: | ---: | ---: | ---: |
| TypeScript 内置装配 | 4.42% | 13.17% | 21.33% | 811.5 |
| 同批原生 BM25 | 3.50% | 15.83% | 23.17% | 46,859 |

Recall@5 相差 **−2.67** 个百分点（**12 胜、169 平、19 负**）。首次离线审核使用了 Omni 环境的 NLTK 3.10.4，在依赖版本检查阶段退出。切回原生入口使用的 `venv` 和冻结的 NLTK 3.9.1、editdistance 0.8.1 后，按原题序复算双方 **400** 项原生评分并核验 **200** 份候选入模归档。原始回执 SHA-256 为 `d455d9b13ad509cf30ace7d2083303a61b2119ea84106e631857b35a729a1fa2`，独立复核 `ts-redial-frozen-native-full-audit.rYKPLhle/verified.json` 为 `825b5e7b902a8ca6d3c1763c4b80862e8261beb670ca204ec775c06b309b6317`。

章节选材候选沿用 20 题筛选使用的 `72e8612` 及 `sections.toml`，在与上述内置装配相同的 **200** 题全量序列上重新与原生 BM25 配对。全量实验使用 **48,000** 字符和 **160** 条交付的原预算。此前 20 题筛选的条数上限为 **10**。新批次沿用原生提示、同一模型、共享辅助模型、共享生成限流及 **300** token 答题上限。本地 **17** 项 TypeScript 插件测试通过，24 已确认全量题单并启动两臂。运行计划 `ts-redial-full-sections-native-bm25.OLue93ge/plan.json` 的 SHA-256 为 `a8ec6c915c99bffd7e836d25a53a29bb17cd4cdd9d408ae6c0414284b892b11f`。原生 MemOS OSS 取证及章节选材的同批配对继续沿既有队列执行。

同一 **200** 题扩测的前 **14** 对已独立复判，覆盖一份公开开发历史。按完整计划核对原题序和双臂先行顺序，逐题重算 BM25 证据，从候选归档重建实际入模请求，复算双方 **28** 项原生判分。**14/14** 对共同有效，章节选材和同批原生 BM25 的 **Recall@5 均为 10.71%**，逐题 **0 胜、14 平、0 负**。复核回执 `ts-redial-section-selection-completed-prefix.cgmqDtol/verified.json` 的 SHA-256 为 `3db4120c7a0c4ec67fc2bc0a41150a73d4596c26206f3e34c249a7a5923aabf7`。原生 MemOS OSS 对照继续取证。

同一全量实验独立复判至 **20/200** 题，前 **14** 对原始记录逐条一致。全部 **40** 份原生判分复算通过。**20/20** 对共同有效，TypeScript 章节选材与同批原生 BM25 的 **Recall@5 均为 7.50%**，逐题 **0 胜、20 平、0 负**。这一段沿用全量实验的 **160** 条上限和完整开发题序。复核 `ts-redial-section-selection-completed-prefix.I20xaxjB/verified.json` 的 SHA-256 为 `f9ca54910a421c6596b6fb16dba08cc161709a03ed75744e45fcd6d5459db580`。

24 已从同一冻结 200 题题序固定前 **16** 题的原生 MemOS OSS 检索。逐题核对实际出站查询，按原候选 SQLite 版本重建章节选材的 **16** 份入模正文。两臂已开始同题原生作答，使用 **48,000** 字符、**160** 条、**300** token 上限、同一共享生成限流和 Recall@5 判分。完整 200 题原生对照取证继续。阶段运行 `ts-redial-sections-native-memos-prefix16.DVh2YuNi/plan.json` 的 SHA-256 为 `04e24e3f9733c3b6dabf892e114500233412efbe4e070ca8721e08776b3cf3e7`，`retrieval.json` 为 `e2042024cc75af4bf792254620d6128adcf5dc2521ae8f8d26159ee49ae25553`。

前 **16/200** 题已完成，**16/16** 对共同有效。TypeScript 章节选材与同批原生 MemOS OSS 的 Recall@5 均为 **9.38%**，逐题 **0 胜、16 平、0 负**。同题归档原生 BM25 也为 **9.38%**。离线复算了双方 **32** 项原生判分。独立复核 `ts-redial-sections-native-memos-prefix16.DVh2YuNi/verified.json` 的 SHA-256 为 `3ea590d97c96870aba731ca2055b6fe895e2d020a678838b5a3d0f765e552d91`。


全量章节选材与原生 BM25 的同批扩测现已复判 **135/200** 题，前 **20** 份原始记录逐条一致。**135/135** 对共同有效，Recall@5 为 **11.98% 对 15.80%**，差 **−3.83** 个百分点（6 胜、115 平、14 负）。离线复算 **270** 份原生判分，并按原文重建 BM25 证据、核对双方入模摘要。**135** 题来自一份冻结公开开发历史，较早的 **20** 题平局已经包含在这个分母内。

同一章节配置的另一批作答使用了完整 **200** 题的原生 MemOS 检索，现已复判该批的前 **10/200** 题。**10/10** 对共同有效，章节选材和同批原生 MemOS OSS 的 Recall@5 均为 **10.00%**（0 胜、10 平、0 负）。复判用 `f359627` 校验原始全量检索与查询顺序，核对冻结题序和双臂答题顺序，再复算已提交的 **20** 项原生判分。单独启动的 16 题 MemOS OSS 前缀试验有自己的独立回执。两个全量批次继续评分。

离线复核目录 `ts-redial-expanded-native-audit.jlP7lNo1` 中，`bm25/verified.json` 的 SHA-256 为 `fdb7911a9524a2936e6d2a9056e03baee424baa26a1f014379b740994c43006a`，`memos/verified.json` 为 `d8af2ac86796e622575057e60f41934a970812a0d4cd5de2be4f8f2fc615eb80`。

同一完整 MemOS 检索批次已复判前 **95/200** 题。原 **10** 对回执逐条一致，新快照和全量原生出站查询均已核验。**95/95** 对有效，独立复算双方 **190** 个原生判分。章节选材 Recall@5 为 **12.98%**，原生 MemOS OSS 为 **13.33%**，差 **−0.35** 个百分点（6 胜、81 平、8 负）。两臂各有一次 `length` 结束，均返回可评分答案。复核 `ts-redial-memos-native-audit-after10.wOsM1rgV/memos/verified.json` 的 SHA-256 为 `7346d39f7b0078a6ff2da0996cc9ea21a17cfeca845838840400eb9342cf7d25`，逐题快照清单 `snapshot.json` 为 `0735553d17b36c2b3ab1bc1adf07a718f3dbb074df5a983d037c7b14623b2690`。

独立复判推进至 **96/200** 题，前 **95** 对原始回执与复判行逐条一致，新增一对双方得分均为零。**96/96** 对共同有效，复算 **192** 个原生判分。章节选材 Recall@5 为 **12.85%**，原生 MemOS OSS 为 **13.19%**，按未舍入分数相差 **−0.35** 个百分点（6 胜、82 平、8 负）。复核 `ts-redial-memos-native-audit-after95.g2hgy9ZC/memos/verified.json` SHA-256 为 `2972fa69bc1aa9074b6f459b97d3bf43c76e3ba4a3ffff2ca4c4469f2aecf4cc`，同目录 `snapshot.json` 为 `1be9822d1be80fd0f512d0dae8860a52e9acaa8416d0ab06317c37d3cd4cf321`。

独立复判覆盖 **100/200** 题。前 **96** 对逐项回执和复判行一致，新增四题为 **2 平、2 负**。**100/100** 对共同有效，复算 **200** 个原生判分。章节选材 Recall@5 为 **12.33%**，原生 MemOS OSS 为 **14.67%**，按未舍入分数相差 **−2.33** 个百分点（6 胜、84 平、10 负）。独立复核 `ts-redial-memos-native-audit-after96.F97XGNuT/memos/verified.json` SHA-256 为 `080aa22cbd97bf78a1c8890598f20e5f5df41a039ebc7e432e5f29b7e2e0264f`，同目录 `snapshot.json` 为 `70f152129cf38ea491654bbbaa94d272f6f706b1b2fc106817e308e4ad2a2be9`。

独立复判覆盖 **104/200** 题。前 **100** 对回执和复判行逐条一致，新增四对逐题持平。**104/104** 对共同有效，复算 **208** 个原生判分。章节选材 Recall@5 为 **11.86%**，原生 MemOS OSS 为 **14.10%**，差 **−2.24** 个百分点（6 胜、88 平、10 负）。独立复核 `ts-redial-memos-native-audit-after100.Nf8K8bI3/memos/verified.json` SHA-256 为 `53ce3a535a666e098f29e43c21b7b4e7569d38e202bdd6cb7d5a40b48dc410fe`，同目录 `snapshot.json` 为 `ded84a7b9e2eaf84e9617d0e4584e0eafae3fa5d545ada027dcfad0982fbf92a`。

独立复判覆盖 **110/200** 题，前 **104** 对回执和复判行逐条一致，新增六对逐题持平。**110/110** 对共同有效，复算 **220** 个原生判分。章节选材 Recall@5 为 **11.52%**，原生 MemOS OSS 为 **13.64%**，差 **−2.12** 个百分点（6 胜、94 平、10 负）。独立复核 `ts-redial-memos-native-audit-after104.2aQ7atXl/memos/verified.json` SHA-256 为 `f99189716443b564de2b3a3aa74243df1d68870c4b2162ab2913b6641a9b1587`，同目录 `snapshot.json` 为 `18eabf4eee696d07400e3ea60d143973621879062caad547bcf2f3e6391266ba`。

独立复判覆盖 **115/200** 题，前 **110** 对回执和复判行逐条一致，新增五对为 **1 胜、2 平、2 负**。**115/115** 对共同有效，复算 **230** 个原生判分。章节选材 Recall@5 为 **12.32%**，原生 MemOS OSS 为 **14.78%**，差 **−2.46** 个百分点（7 胜、96 平、12 负）。独立复核 `ts-redial-memos-native-audit-after110.hF6Dwblw/memos/verified.json` SHA-256 为 `2575edc145d056eb7a4b2808209677484c4a508d84feedc4d7df277bffa5ff61`，同目录 `snapshot.json` 为 `abe2ced387593768e388f53b1d9fdbb513bc8ab91f71fce752c00751f8279f3a`。

独立复判推进至 **123/200** 题，前 **115** 对原始记录和逐题收件摘要均一致。**123/123** 对共同有效，已复算 **246** 项原生判分。章节选材 Recall@5 为 **12.33%**，同批原生 MemOS OSS 为 **13.82%**，差 **−1.49** 个百分点（8 胜、103 平、12 负）。新增八对为 **1 胜、7 平**。独立复核 `ts-redial-memos-native-audit-after115.hX01E8Oq/memos/verified.json` SHA-256 为 `55571a8b25b810b0b9f81a1f29bdad4db664f6eb078db476606619a837546c77`，同目录 `snapshot.json` 为 `56b29cde3fab1b06130ec25b967613dd0278c214dd27a04e51f10471f0efb799`。

独立复判推进至 **126/200** 题，前 **123** 对原始记录和逐题收件摘要均一致。**126/126** 对共同有效，章节选材 Recall@5 为 **12.04%**，同批原生 MemOS OSS 为 **15.08%**，差 **−3.04** 个百分点（8 胜、104 平、14 负）。新增三对为 **1 平、2 负**。独立复核 `ts-redial-memos-native-audit-after123.LQkOlGyb/memos/verified.json` SHA-256 为 `726d8f181ef45f96cb5cf7610cfdfeadd8836b092251af117673d7ca9c6247ec`。

独立复判推进至 **128/200** 题，前 **126** 对的原始记录及逐题收件摘要逐条一致。**128/128** 对共同有效，章节选材 Recall@5 为 **11.85%**，同批原生 MemOS OSS 为 **15.63%**，差 **−3.78** 个百分点（8 胜、105 平、15 负）。新增两对为 **1 平、1 负**。独立复核 `ts-redial-memos-native-audit-after126.fa6GtnWP/memos/verified.json` SHA-256 为 `ec4aae93cce719b8dd2030352eb612b8cd8c892a7c0252c52dd84c3652661ae2`。

独立复判推进至 **131/200** 题，前 **128** 对的原始记录与逐题收件摘要逐条一致，新增三题逐题同分。**131/131** 对共同有效，章节选材 Recall@5 为 **11.58%**，同批原生 MemOS OSS 为 **15.27%**，差 **−3.69** 个百分点（8 胜、108 平、15 负）。独立复核 `ts-redial-memos-native-audit-after128.mS69U6Iw/memos/verified.json` SHA-256 为 `79dfe1959f594b1118926a15d86e1cd2af74e1859ba146615e60c6b286a0fbd1`。

独立复判推进至 **133/200** 题。此前 **131** 对原始记录与逐题收件一致，新增两题逐题同分。**133/133** 对有效，已复算 **266** 个原生判分。章节选材 Recall@5 **11.40%**，同批原生 MemOS OSS **15.04%**，按未舍入分数差 **−3.63** 个百分点（8 胜、110 平、15 负）。复核 `ts-redial-memos-native-audit-after131.T8zUlXVU/memos/verified.json` 的 SHA-256 为 `e9601ca05156bbaf0263e3141162d69d345dea9c1c45d8c62c15a14e862e365b`。

同批 **133** 对离线重建了候选原文区间和原生 MemOS 实际入模上下文，并核对每题查询、证据和出站上下文摘要。排除题面及原查询中已出现的片名，按题统计的 **158** 次参考片名中，章节选材交付 **77** 次，原生 MemOS OSS 交付 **112** 次，两侧交集 **71** 次。MemOS 独有的 **41** 次中，**36** 次仍可在候选已经选择的完整来源中找到，另 **5** 次没有落在候选已选来源。**15** 道候选负题中，**9** 道两侧覆盖的参考片名集合相同，其余 **6** 道中 MemOS 独有的 **8** 次覆盖均来自候选已经选择的完整来源。参考片名仅用于离线回执核对，作答和裁判调用数为零。回执 `ts-redial-memos-delivery-audit.BhiQe47C/verified.json` 的 SHA-256 为 `42f1c58d3a909c131cb2dc92ea4e94369168bd17a58d93292f6a7c062aa99b39`。

原生配对复判推进至 **134/200** 题。前 **133** 对原始记录和逐题收件一致，第 **134** 题逐题同分。**134/134** 对有效，章节选材 Recall@5 **11.32%**、同批原生 MemOS OSS **14.93%**，按未舍入分数差 **−3.61** 个百分点（8 胜、111 平、15 负）。复核 `ts-redial-memos-native-audit-after133.EFiHobQG/memos/verified.json` 的 SHA-256 为 `6e0cf513b65d94d83c0cab9de4583ff618f01074108b6c4b6a6e7fd4b0183ee1`。

原生配对复判推进至 **137/200** 题。前 **134** 对原始记录和收件逐题一致，全部 **274** 项原生判分复算通过。**137/137** 对有效，章节选材 Recall@5 **11.80%**、同批原生 MemOS OSS **14.96%**，差 **−3.16** 个百分点（9 胜、113 平、15 负）。复核 `ts-redial-memos-native-audit-after134.0UitIzXk/memos/verified.json` SHA-256 为 `a0402575efcf1a6cdc752bf438d6ad1986c30f2038553acb7fced895dc2a06e4`。

原生配对复判推进至 **145/200** 题。前 **137** 对原始记录和收件逐题一致，全部 **290** 项原生判分复算通过。**145/145** 对有效，章节选材 Recall@5 **12.18%**、同批原生 MemOS OSS **14.14%**，按未舍入分数差 **−1.95** 个百分点（11 胜、119 平、15 负）。复核 `ts-redial-memos-native-audit-after137.NzABbZbO/memos/verified.json` SHA-256 为 `41417f87a7ad938cd30c6330c730cc776c86af17c6fde580fed34ad0c9a5adb7`。

原生配对复判推进至 **153/200** 题。前 **145** 对原始记录和收件逐题一致，全部 **306** 项原生判分复算通过。**153/153** 对有效，章节选材 Recall@5 **14.16%**、同批原生 MemOS OSS **14.71%**，按未舍入分数差 **−0.54** 个百分点（13 胜、125 平、15 负）。复核 `ts-redial-memos-native-audit-after145.obw85Ejn/memos/verified.json` SHA-256 为 `deebe2e59433675fcbc2efd538b7d5fcba045a94ed3f00f04f07c9554bc1b3b7`。

原生配对复判推进至 **162/200** 题。前 **153** 对原始记录和收件逐题一致，双方 **324** 项原生判分独立复算。新增 **9** 对全部有效且逐题同分。累计 **162/162** 对共同有效，TypeScript 章节选材 Recall@5 **14.61%**，同批原生 MemOS OSS **15.12%**，差 **−0.51** 个百分点（13 胜、134 平、15 负）。复核目录 `ts-redial-memos-native-audit-after153.a5YQ0IwF/memos` 中，`verified.json` SHA-256 为 `380d598765bc417a33ce5076bbde3d8d822c1f50bcb791cc4b67480f344abfc6`，`snapshot.json` 为 `3b86a8b32588663f094132091973fbf1971ee7a2254b4e1727aa241373fd88e6`。

原生配对复判推进至 **164/200** 题。前 **162** 对原始记录和收件逐题一致，双方 **328** 项原生判分独立复算。新增 **2** 对均有效且双方得分均为零。累计 **164/164** 对有效，TypeScript 章节选材 Recall@5 **14.43%**，同批原生 MemOS OSS **14.94%**，差 **−0.51** 个百分点（13 胜、136 平、15 负）。复核目录 `ts-redial-memos-native-audit-after162.VjNREgzw/memos` 中，`verified.json` SHA-256 为 `bce0005d6c616575a071823ee4cc8f0051fa8c0de19f675ff73301fff86ae8a2`，`snapshot.json` 为 `4c8b4ebb827be004bbf51035b7a9b21ec5308c92646ab7ac07be1a463360bc2f`。

原生配对复判推进至 **170/200** 题，前 **164** 对原始记录和收件逐题一致，双方 **340** 项原生判分独立复算。新增 **6** 对均有效，TypeScript **2 胜、3 平、1 负**。累计 **170/170** 对有效，章节选材 Recall@5 **15.10%**，同批原生 MemOS OSS **15.00%**，差 **+0.10** 个百分点（15 胜、139 平、16 负）。复核目录 `ts-redial-memos-native-audit-after164.ng5UCeMe/memos` 的 `verified.json` SHA-256 为 `316a672738b6608f70a5db3e6751a5bb5686ea62f0170d052a2ac48f7b438b9d`，`snapshot.json` 为 `6d9f2a2e5e84ad225290a0aef62cc6efa5a092fd60e9b7c43aacef07f739966d`。

原生配对复判推进至 **178/200** 题。前 **170** 对原始记录和收件逐题一致，两侧 **356** 项原生判分独立复算。新增 **8** 对均有效且两臂均得零分。累计 **178/178** 对有效，TypeScript 章节选材 Recall@5 **14.42%**，同批原生 MemOS OSS **14.33%**，差 **+0.09** 个百分点（15 胜、147 平、16 负）。复核目录 `ts-redial-memos-native-audit-after170.m33sarQh/memos` 中，`verified.json` SHA-256 为 `7e11b861a9c9156431c6e69933244db5c0f09eb9e02de43a726ae2c0036bd33c`，`snapshot.json` 为 `0e162e79aab26a3a4c484c6f616da58fc2e5fdc40957eac5417ca16587104b0c`。

原生配对复判推进至 **184/200** 题。前 **178** 对原始记录和收件逐题一致，两侧 **368** 项原生判分独立复算。新增 **6** 对均有效，TypeScript **4 平、2 负**。累计 **184/184** 对有效，TypeScript 章节选材 Recall@5 **15.04%**，同批原生 MemOS OSS **15.67%**，差 **−0.63** 个百分点（15 胜、151 平、18 负）。复核目录 `ts-redial-memos-native-audit-after178.a67AiZth/memos` 中，`verified.json` SHA-256 为 `b927f171553dd1f200f5c3beaeeff13872452b61b833cd5adf761c1f31f5b8f2`，`snapshot.json` 为 `a45410f323d80de91f693997eab308446dde5d2836e6f128301f3d888eb773ee`。

原生配对复判推进至 **189/200** 题。前 **184** 对原始记录和收件逐题一致，两侧 **378** 项原生判分独立复算。新增 **5** 对均有效，TypeScript **1 胜、4 平**。累计 **189/189** 对有效，TypeScript 章节选材 Recall@5 **15.17%**，同批原生 MemOS OSS **15.26%**，差 **−0.09** 个百分点（16 胜、155 平、18 负）。复核目录 `ts-redial-memos-native-audit-after184.tJw17dqW/memos` 中，`verified.json` SHA-256 为 `af5ab5721f9dc8e338d98f8470e99d87fba14aa0ee13109d8e92278c1fec9176`，`snapshot.json` 为 `9fa70ee665f66b878de7dccd900154db8d7e516a874876accebfcf6512c7551e`。

该冻结开发题单 **200/200** 题已全部独立复判，前 **189** 对原始记录和收件逐题一致，双方 **400** 项原生判分复算通过。**200/200** 对有效，TypeScript 章节选材 `72e8612` 的 Recall@5 为 **16.00%**，同批原生 MemOS OSS 为 **15.50%**，差 **+0.50** 个百分点（18 胜、163 平、19 负）。原生提示、原题序、同一生成网关和完整取证归档均由独立复判核对。回执 `ts-redial-memos-native-full-audit.HnS8TYMl/memos/verified.json` SHA-256 为 `a6958bfd9bfa681b706e2b542e6e49167dbdba9f202126406fdac5a2b453fa97`，`snapshot.json` 为 `5d59c8196845324529e406aef4f999cb7b44e0d095414b03c8ba5f73638a57d5`。

随后用章节版已复判的 **200** 份交付固定来源集合、顺序和 **48,000** 字符预算，分别以同一批可选章节重算查询词存在分和 BM25 分。两种离线重算均只读原查询和可见章节，保留原来选中非章节证据。BM25 固定 `k1=1.5`、`b=0.75`。按题统计的字面参考片名覆盖，归档交付 **116** 次、重算存在分 **109** 次、BM25 **122** 次。相对于归档交付，前 **133** 题为 **77→81**，后 **67** 题为 **39→41**。BM25 入模字符中位数 **47,809→38,877.5**，证据条数中位数均为 **20**。该研究使用同一份已接触公开历史，未增加作答或裁判调用。复核 `ts-redial-section-bm25-fixed-sources.zWkmgHsz/verified.json` SHA-256 为 `15592da3ed5b42b7917707c94c089442953f9404950b3670bd10fa2d8466a2e1`。

TypeScript `1ab117a` 为 `relevant.section` 增加可显式启用的 `scoring = "bm25"`。评分仅依赖可见章节的查询词频率、章节长度和候选章节内的文档频率。默认按查询词是否出现计分，保留同分次序。回归覆盖默认行为和选配的原文区间，**65** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试通过。

在线验证将评分选项回移植到原冻结章节候选（`bff48fc`），用预注册的 `2027-W04/check-20` 顺序抽取 **20** 道公开开发题。预检核对两套 SDK 装配仅章节评分选项改变，从同一 **200** 题原生 MemOS 检索归档按所选题序截取 **20** 条，逐条通过历史、原查询、存储和模型收件核验。在线两臂沿用原生提示、原判分、预算及共享限流，已进入评分。计划 `ts-redial-bm25-sections-W04.baXBbvvl/plan.json` 的 SHA-256 为 `016580e76977bd1c7958b2a4f362869b4e0424e3896adf3958f97ddd9bb708ae`。

这组 **20/20** 道已完成独立复判，双方 **40** 项原生判分和候选 **20** 份实际入模均经核对。BM25 章节评分候选 Recall@5 **17.50%**，同批原生 MemOS OSS **9.17%**，差 **+8.33** 个百分点（2 胜、17 平、1 负）。与已复判的旧候选 **153** 题重合 **10** 道。重合题的新候选 **10.00%**，旧候选 **0%**（1 胜、9 平、0 负），两批原生 MemOS OSS 的入模、证据次序和得分均逐题一致，均为 **10.00%**。两批双臂执行先后有 **4/10** 题一致，候选入模正文 **10/10** 道变化。试验原件 `ts-redial-bm25-sections-W04.baXBbvvl/redial.json` SHA-256 为 `bd05c40d50be15a5ce213edd815f14241e8baadb3931295459c856e239773343`，独立复核 `verified.json` 为 `02551c66e79beb298541b1866a6b58f9ab0570c24cc18236af79681064271458`，同题比较 `ts-redial-bm25-sections-W04-matched.idtgAX5S/verified.json` 为 `8e1e8242187ba96f3a9295b675996b1ea50c60d0b6a7341bdb535f918e3b15b9`。

同一回移植已冻结 `2026-W53/dev-pool` 的完整 **200** 题，按旧批次原题序执行，预检通过全部 **200** 条原生 MemOS OSS 检索。两臂继续使用同一原生提示、预算、判分和共享限流。原章节候选的全量对照仍在生成，扩测控制器先等待该队列终态。首次预检缺少启动进程的 NLTK 资源设置，作答前退出。复跑沿用 W04 的资源目录，冻结计划 `ts-redial-bm25-sections-full-retry.UgzMpOHt/plan.json` SHA-256 为 `bdf1c9a3bbd559be2c4358842fb34c1295eec7da1646d17ace56d9977b7e3eff`。

扩测已独立复判 **24/200** 题，**24/24** 对有效，双方 **48** 项原生判分通过。BM25 章节评分候选 `bff48fc` 与同批原生 MemOS OSS 的 Recall@5 均为 **10.42%**（1 胜、22 平、1 负）。与全量复判旧候选逐题对齐，其同题 Recall@5 为 **6.25%**（新候选 1 胜、23 平、0 负），两批原生 MemOS OSS 的入模摘要和判分 **24/24** 道一致。回执 `ts-redial-bm25-section-full-prefix-audit.AiNMRu8j/verified.json` SHA-256 为 `03bddc1a2505ea1ad4fed532c0947f73dcb5c450785afab28d27ebc10c3062d7`，`matched.json` 为 `be0d6a8fd952bad476f702d4aecb772c50e2abff4cd317f20d5525bfa56123eb`。

扩测已独立复判 **43/200** 题，前 **24** 题原始回执和归档收件逐条一致。**43/43** 对有效，双方 **86** 项原生判分通过。BM25 章节评分候选与同批原生 MemOS OSS Recall@5 均为 **6.98%**（1 胜、41 平、1 负）。同题旧候选也为 **6.98%**，共享原生对照的入模摘要与判分逐题一致。回执 `ts-redial-bm25-section-full-after24.uKibvsK5/verified.json` SHA-256 为 `3ce7b129e8ca2697fbb4e641688690ec866be5d8945fe62908bd9cf5ce8a11a1`，同题复核 `matched.json` 为 `065015e2ba39d12868dc14f392a7e23e22e5f50e89f3c3fc605ba777d5a39f55`。

扩测复判至 **47/200** 题，前 **43** 题原始回执及独立作答归档逐条一致。**47/47** 对有效，双方 **94** 项原生判分通过。BM25 章节评分候选和原生 MemOS OSS 的 Recall@5 均为 **8.51%**（1 胜、45 平、1 负）。旧章节候选在同一 **47** 题为 **6.38%**，新候选领先 **2.13** 个百分点（2 胜、44 平、1 负）。两批原生 MemOS OSS 的入模摘要与判分逐题一致。回执 `ts-redial-bm25-section-full-after43.GTqYRXON/verified.json` SHA-256 为 `226ff229f4c3dcd97b933a48eb3c6dc30f56b7ac101942396a5ae3cf8936cb6a`，同题复核 `matched.json` 为 `148a1caf775cf0e7b7c20342f393e39ee0ae260df4d737dbd3fc4c4b2fadd2d9`。

扩测复判至 **53/200** 题，前 **47** 题的原始回执及独立作答归档逐条一致。**53/53** 对有效，双方 **106** 项原生判分通过。BM25 章节评分候选 Recall@5 **9.43%**，同批原生 MemOS OSS **10.38%**（按未舍入分数 **−0.94** 个百分点，1 胜、50 平、2 负）。同题旧章节候选 **5.66%**，新候选领先 **3.77** 个百分点（3 胜、49 平、1 负）。两次原生对照的入模与判分逐题一致。回执 `ts-redial-bm25-section-full-after47.M7pud5cg/verified.json` SHA-256 为 `ed9772233c6018348716cbd98316143bbd4a6e940b9701d7919bd39f14e00db4`，同题复核 `matched.json` 为 `62ec03f4d53f003c56e0cd1fb029a49fa162b58a507c93cce4f8982094b20959`。

扩测复判至 **66/200** 题，前 **53** 题的原始行及作答归档逐条一致。**66/66** 对有效，双方 **132** 项原生判分通过。BM25 章节评分候选 Recall@5 **13.64%**，同批原生 MemOS OSS **11.11%**（**+2.53** 个百分点，5 胜、57 平、4 负）。同题旧章节候选 **9.85%**，新候选领先 **3.79** 个百分点（4 胜、61 平、1 负）。两次原生对照的入模摘要及逐题得分一致。复核 `ts-redial-bm25-section-full-after53.v4Kw5GL4/verified.json` SHA-256 为 `abb1a4c9279aa553c5c9ff2baa0e6ef80f8ead0e64eaecd0e582b6cdd926cf09`，同题复核 `matched.json` 为 `30bd031f1463ee6227dd026f1114ef7d427791b650a25f62d2ae16eb626b693e`。

扩测复判至 **73/200** 题，前 **66** 题的原始行和作答归档逐条一致。**73/73** 对有效，双方 **146** 项原生判分通过。BM25 章节评分候选 Recall@5 **13.70%**，同批原生 MemOS OSS **12.79%**（**+0.91** 个百分点，5 胜、63 平、5 负）。同题旧章节候选 **11.64%**，按未舍入分数差 **+2.05** 个百分点（4 胜、67 平、2 负）。两次原生对照的入模摘要及逐题得分一致，复判零新增模型调用。复核 `ts-redial-bm25-section-full-after66.kii14et0/verified.json` SHA-256 为 `5c2fc8b91501bd6851e91364e3193f5629f15d5cfce41bf8e71154cc2e6aa9c2`，同题复核 `matched.json` 为 `efd9380c520b5fe32369ae82e9fc06d8da8ccb992194234848239eab13ca7e05`，原始快照 `redial.json` 为 `3ae59d2f15d744da862c54bdf4bad2b58f71cc2553d18d02deff2f1c87f6528c`。

扩测复判至 **81/200** 题，前 **73** 题的原始行及作答归档逐条一致。**81/81** 对有效，双方 **162** 项原生判分通过。BM25 章节评分候选 Recall@5 **13.99%**，同批原生 MemOS OSS **15.02%**（**−1.03** 个百分点，5 胜、69 平、7 负）。同题旧章节候选 **13.37%**，按未舍入分数领先 **0.62** 个百分点（4 胜、74 平、3 负）。两次原生对照的入模摘要及逐题得分一致。复核 `ts-redial-bm25-section-full-after73.buelme75/verified.json` SHA-256 为 `141db8cd42ba2c955eebd412b5150ba4a6dc55af53ff9c82ec834b4c0782a5f6`，`matched.json` 为 `538d5638738f0441017afdc36654a99700f2751e10d9ff2b95d692dc6220dc1e`，`redial.json` 为 `d0564689495fcd37c950087c01fee3bf4ea208f05e4a1821ea5b2af7b9a2cc8e`。复判零新增模型调用。

按预定 **100** 题复核门槛冻结首个可用前缀，实际覆盖 **101/200** 题，前 **81** 份原始行及作答归档逐条一致。**101/101** 对共同有效，两臂 **202** 项原生判分通过。BM25 章节评分候选 Recall@5 **15.18%**，同批原生 MemOS OSS **14.52%**，领先 **0.66** 个百分点（7 胜、86 平、8 负）。同题旧章节候选 **12.21%**（相差 **+2.97** 个百分点，8 胜、89 平、4 负），两个批次的原生对照逐题入模和判分均一致。回执 `ts-redial-bm25-section-milestone100.r27wx4ic/verified.json` 的 SHA-256 为 `4462803651214a19cb440507b8188fc3d8563f52df6af6b2172246cc30b5e5f9`，`matched.json` 为 `bd3f5f935f644cde1ae97362f4548eca8b8170b2660eecd7e541507ee2395001`，`redial.json` 为 `779852575b11647c21258209348cb0a2ba67092331d6e9e972f0c05294823f72`。独立复判零新增模型调用，完整 **200** 题继续按原题序评分。

按同一冻结题序离线复判前 **114/200** 题。前 **101** 个原始评分行及作答归档逐条一致。**114/114** 对共同有效，两臂 **228** 项原生判分通过。BM25 章节评分候选 Recall@5 **15.50%**，同批原生 MemOS OSS **14.47%**（**+1.02** 个百分点，9 胜、95 平、10 负）。按未舍入成绩计算差值。同题旧章节候选 **12.43%**（新候选 **+3.07** 个百分点，10 胜、98 平、6 负），两个批次的原生对照逐题入模和判分一致。`ts-redial-bm25-section-milestone114.YT1UfJqD/verified.json` 的 SHA-256 为 `b42f7129541b105c435e92d1773e0a3f1a13c334d8f474e9415b0ede58694cd8`，`matched.json` 为 `2afe1abb5b5320eddd2f7b9f98812ec871e4fc0f0e8f881d0b8ddfef4bc64501`，`redial.json` 为 `93b6b5e31945dd9965237376547b1be0560e6eb980edfb879125fc1815492364`。本次复判未调用模型。

原生评分继续按相同冻结题序运行。调度 `ts-redial-bm25-standard-milestones.0ptp3pLw` 等待前缀达到 **125** 题及完整 **200** 题收齐，依次离线复判。复判核验旧前缀的原始行、已有评分和原生入模摘要，保留原生 MemOS OSS 同批对照与旧章节候选的同题比较。计划 `plan.json` SHA-256 为 `05c44a9b326bcd19b6e7343e1293b3b21be443dea33ab328fabdd755f97817fb`。

达到 **125** 题复判门槛时，已落盘 **127/200** 题。前 **114** 条原始评分行及独立作答归档逐条一致。**127/127** 对共同有效，离线复算两臂 **254** 项原生判分。TypeScript `bff48fc` BM25 章节评分候选的 Recall@5 为 **15.09%**，同批原生 MemOS OSS 为 **14.57%**（**+0.52** 个百分点，11 胜、104 平、12 负）。同题旧章节候选 `72e8612` 为 **11.94%**（新候选 **+3.15** 个百分点，11 胜、110 平、6 负）。两批 MemOS OSS 的入模正文摘要 **127/127** 道一致，成绩 **126/127** 道一致。冻结题序第 **115** 道两次均以 `stop` 结束，当前批次为 **0**，旧批次为 **0.5**。同批比较使用本次实际原生判分。

回执目录 `ts-redial-bm25-standard-milestones.0ptp3pLw/milestone-125` 的 `verified.json` SHA-256 为 `5fda2cd65a8191a1e2d96f4d6f9d4a7e18fe170e0c4e323cbc2bb72fe5ee04f1`，`matched.json` 为 `9fafd63dcd0bf0d08826b432d4c2b58256f1d54771922d2436b3a598fdfd0bbc`，`redial.json` 为 `9dc46d75da5eda73c04f5fa918c5bb603f5b638af143631d5e2df69014f06106`。复判零新增模型调用，完整 **200** 题继续评分。

另将这 **127** 道题与 [原生 BM25 的全量归档](#typescript-章节选材-200-题原生-bm25-结算) 对齐。开发轮换标签不同，完整题单摘要、逐题执行顺序、原生评分器、模型、预算及共享限流均一致。原生 BM25 在相同 **127** 道题的 Recall@5 为 **16.80%**，新候选相差 **−1.71** 个百分点（7 胜、108 平、12 负）。这是跨批次基础线，直接配对继续以同批 MemOS OSS 为准。零模型调用核对 `ts-redial-archived-bm25-milestone.ndrlajuF/verified.json` 的 SHA-256 为 `62fcbe1232bcbefa11f411f0fc195661c0f2e1df50a1952cdba5b41b0e2f53c3`，同目录 `compare-v2.py` 为 `fdd33f720a3913200f0248bc67ccf3948be7436460de0de0f95154c81d1ab384`。

冻结前缀已独立复判至 **150/200** 题。前 **127** 道原始评分行和逐题作答归档保持一致，共复算 **300** 项原生判分，**150/150** 对有效。BM25 章节评分候选 `bff48fc` 的 Recall@5 为 **16.11%**，同期原生 MemOS OSS **14.67%**（**+1.44** 个百分点，14 胜、123 平、13 负）。同题旧章节候选 `72e8612` 在其 MemOS OSS 批次为 **13.78%**（新候选 **+2.33** 个百分点，12 胜、130 平、8 负）。

同题归档原生 BM25 的 Recall@5 为 **15.22%**，新候选领先 **+0.89** 个百分点（12 胜、126 平、12 负）。三个批次的题序、模型、预算、原生判分和限流核验一致。旧章节候选在 MemOS OSS 和 BM25 两批的正文、选材摘要及交付证据 **150/150** 道相同，第 **128** 题分数分别为 **0** 和 **1**。两次作答均以 `stop` 结束。跨批次比较各自使用实际判分，同批对照仍为原生 MemOS OSS。

回执目录 `ts-redial-bm25-section-milestone150.vMkn5Vlx` 的 `verified.json` SHA-256 为 `babfc82f03aea36e478cb72455b5130e17d661da0607446c8d948360eaa70896`，`matched.json` 为 `adce3084403e3d5740aa0e5d442b4bfa27f3433900b8c807f72422f0047ea142`，三批同题核对 `cross-run-comparison.json` 为 `aa4e10ad12dadb631d02e1035aaaff729ef25357d45fb2ac85aefeacfa49ed03`，复算脚本 `compare-v4.py` 为 `d2d58beac98b93ac047af93c9a1196eb294dabe0ddda34693b97edbd1280c6ef`。两项核验均无新增模型调用，完整 **200** 题继续评分。

同一冻结题序已独立复判 **169/200** 题。前 **150** 份原始评分行和逐题作答归档保持一致。**169/169** 对共同有效，复算原生判分 **338** 项。TypeScript `bff48fc` 的 Recall@5 为 **16.96%**，同批原生 MemOS OSS 为 **14.79%**，相差 **+2.17** 个百分点（17 胜、138 平、14 负）。旧章节候选 `72e8612` 在相同 **169** 题的 MemOS OSS 批次为 **15.19%**，新候选领先 **+1.78** 个百分点（14 胜、145 平、10 负）。

跨批次的同题原生 BM25 为 **16.17%**，新候选领先 **+0.79** 个百分点（15 胜、139 平、15 负）。三个批次的题序、模型、预算、原生判分及限流一致。旧章节候选的正文、选材摘要和交付证据在原生 MemOS OSS 与 BM25 批次 **169/169** 道相同，原生得分在第 **128、153** 题有差异。两批 MemOS OSS 的入模正文逐题一致，第 **115** 题得分差异仍保留。各比较使用对应批次的原生判分。

回执目录 `ts-redial-bm25-section-interim169.2VyKku8g` 中，`verified.json` SHA-256 为 `c7d82623384bf26acb0690fea37e5d78b7763fa3dc121c8339240c62a53789f9`，`matched.json` 为 `8f54e055c67937bf38fe4737b4a1bf67b594586c77d35fedc048ed4a452a0eb9`，三批对齐 `cross-run-comparison.json` 为 `a509e5be5602ce37aed4fa4c5aa78070037d5f19b70a1817528269d01f745d5a`，原始冻结前缀 `redial.json` 为 `f0ba8cb1ffb07b630a276b3691795c9a338e22f5682f973ee56e22916ecc94e0`。复核新增模型调用为 **0**，完整 **200** 题继续评分。

在此前 **115** 对原生复判中，章节选材的 **7** 道胜题与 **12** 道负题两臂均以 `stop` 结束。负题候选和原生对照的入模字符数中位数分别为 **47,658.5** 和 **47,936.5**。按逐题对比，原生对照在其中 **10/12** 题交付了更多正文。上下文长度与得分的关系仅限观察。分层回执 `ts-redial-memos-context-score-diagnostic-115.tbxvpuls/verified.json` SHA-256 为 `33ac17e601afbb9e417eb298d213353ccba78697de4ce8179e798807fc224d64`。

另对这 **115** 道 ReDial 题和第二份 EventQA 历史的 **100** 道题逐字重建候选实际入模，从较早的证据条目开始统计后续条目内的精确重复。使用 **16** 个空白分隔词且至少 **128** 原文字符的连续匹配窗口，两份开发记录均未出现符合条件的跨条目重复。整条正文精确重复仅在 EventQA 的一题出现，共 **34** 字符。该零模型调用检查未见长片段重复占用预算，未将事后判分用于检测。复核 `ts-memory-delivery-duplicate-coverage.w7gyc4ze/verified.json` SHA-256 为 `42012e0a563f2fbe1de2dc3490a979f7a09250784b487c6393ec1d9798924f78`。

对齐同配置的 **200** 题 BM25 配对中的相同前 **95** 题，两轮候选的入模正文、交付证据和逐题分数均一致，**44/95** 份回答文本逐字一致。同题归档 BM25 的 Recall@5 为 **15.79%**。这项跨批次核对未重新作答，保持原生 MemOS OSS 同批比较为主结论。离线回执同目录 `candidate-repetition.json` 的 SHA-256 为 `24852e34885c716a90a528c7f026ebf5a5664e0184526130be04b25917d88e36`。

### TypeScript BM25 章节评分的 200 题原生结算

TypeScript 回移植候选 `bff48fc` 完成同一公开开发历史的 **200/200** 题，**200** 对共同有效，**0** 对无效。前 **169** 道原始记录和逐题判分与先前归档完全一致。离线独立复算双方 **400** 项原生判分。

| 比较对象 | 候选 Recall@5 | 对照 Recall@5 | 差值 | 候选胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: |
| 同批原生 MemOS OSS | 17.58% | 15.25% | **+2.33** 个百分点 | 21 / 162 / 17 |
| 同题归档原生 BM25（跨批） | 17.58% | 15.83% | **+1.75** 个百分点 | 19 / 164 / 17 |
| 同题旧章节候选 `72e8612`（旧 MemOS OSS 批次） | 17.58% | 16.00% | **+1.58** 个百分点 | 16 / 172 / 12 |

三个批次的题序、模型、预算、原生判分和共享生成限流一致。两批 MemOS OSS 的入模正文 **200/200** 道一致，第 **115** 题判分不同。旧候选在两批的入模正文、选材摘要和证据 **200/200** 道一致，第 **128、153** 题判分不同。跨批核对使用各次归档的实际评分，新增模型调用为 **0**。成绩适用于这份冻结开发题单和本次候选，独立留出保持封存。

`ts-redial-bm25-sections-full-retry.UgzMpOHt/verified.json` SHA-256 为 `afffb6fceb5f6b716132f4f0a4a94ccf81d9c3d53b5db973c7b2d475746e9bf5`，同目录 `redial.json` 为 `f6b53b957c0b3457a12d16692564d34e4696392768a23f4a11c1e27c1177440b`。`ts-redial-bm25-sections-full-cross-run.X8ikavrU/cross-run-comparison.json` 为 `7c13a4911b44af585660a994aecf4c7797eba3148ab55ac27b20a8c17e05c2cc`，同目录 `frozen-prefix-verification.json` 为 `7d8b29755c86be99201f05ee80232d16435809d95b8b82a4dc308dc3077a0b24`。

### 同题跨批次对照与长文短名单消融

对齐上述章节选材的 **135** 题与已复判的 TypeScript 默认装配。两个批次的原生 BM25 正文、证据顺序及逐题得分在 **135/135** 题上相同，题单、答题先行顺序和预算也一致。默认装配的 Recall@5 为 **9.75%**，章节选材为 **11.98%**，差 **+2.22** 个百分点（9 胜、120 平、6 负）。对照 BM25 为 **15.80%**。默认装配、章节选材与 BM25 的实际入模字符中位数分别为 **806、47,810、46,851**，证据条数中位数为 **12、19、3**。这是同题跨批次比较，两个候选的检索装配也不同。复核 `ts-redial-matched-context-diagnostic.hyria1lh/verified.json` SHA-256 为 `6c662167b078bd1ec825cbd41d9a01c2ccda7f815e4f10e7ba4a576879c5157a`。

下一轮使用同一 Qwen TypeScript 预设和 `72e8612`，通过 [实验覆盖配置](../examples/configs/advanced_v2_without_passage_shortlist.toml) 仅移除预算分配前的长文短名单。24 的 Node 24.11.0 实际装配已核对，只改变 `recall.dependencies.composition_filters`。在 ReDial 和 EventQA 公共开发池使用 `2027-W01`、`check-20` 各冻结 **20** 题，顺次与各自同批原生 BM25 配对，沿用官方提示、作答和判分，统一使用 **48,000** 字符、**160** 条上限及既有共享生成限流。两项预检均通过，ReDial 已开始评分，EventQA 排在其后。

目录 `ts-wide-recall-check20.8CUrsB3N` 的 `assembly-verified.json` SHA-256 为 `a88e006101bdd0e2a9af38e6e517cf6e4aa8afa5be5e3411f3bc59625298b465`，`plan.json` 为 `151dc9224151e79b63f541f93082fc0a2f3f13f50758821d08877accd1b260c7`。

`2027-W01/check-20` 的 ReDial 短名单消融已独立复判 **20/20** 对。移除短名单的 TypeScript 为 **14.17% Recall@5**，同批原生 BM25 **24.17%**，差 **−10.00** 个百分点（**1 胜、16 平、3 负**）。双方实际入模字符中位数为 **46,956** 和 **46,831.5**。同题归档的较早默认装配为 **15.00%**，其 BM25 正文、来源顺序及逐题得分与本批一致。两个批次只有 **7/20** 道题的双臂先行顺序相同，默认分数作为同题跨批次参照。

原评分批次保留生成回执。随该批启动的旧复判器不支持 `--development-screen`，独立换用 `61db424` 重算 **40** 项原生判分，作答调用为 **0**。原始 `redial/redial.json` SHA-256 为 `735a7c2f429807e94c21b07550a9d199c853a25b2e0e2be52b6381570c40aea5`。独立复判 `ts-wide-recall-native-audit.NJWY0vzO/redial/verified.json` 为 `4a4c0920a5ac6ccaa9bbf80c77a48e63d5ddd1ed1ebeefa686ed152370148104`。同目录 `control-reuse.json` 核对 **20/20** 份 BM25 原始请求和判分，修改存档请求的生成上限会拒绝复用。该证据 SHA-256 为 `eea35eb06e0ee658da34eb3c45d80e70788c5c7806fa2a8d9812a928df137eb0`。

同批 EventQA 已独立复判 **20/20** 对。移除短名单的 TypeScript 为 **13/20（65.00%）**，同批原生 BM25 为 **17/20（85.00%）**，SubEM 差 **−20.00** 个百分点（**0 胜、16 平、4 负**）。两侧 **20/20** 份入模正文均不同，字符中位数为 **36,107** 和 **36,504**。这组题的对照臂为原生 BM25，尚无同批启用短名单的候选得分。

EventQA 随原批次启动的复判器也因不支持 `--development-screen` 退出。独立复判器从已保存回执复算全部 **40** 项原生 SubEM，新增模型调用 **0**。原始 `ts-wide-recall-check20.8CUrsB3N/eventqa-full/eventqa-full.json` 的 SHA-256 为 `85478f7331dc2f7fef143df25bfdf9b212e6f5e1eac7e26692e5f51cc9122b59`。独立复判 `ts-wide-recall-native-audit.NJWY0vzO/eventqa-full/verified.json` 为 `157441e995cc982f0e2413854c27c6e31b979c3cdd829945d7e0f97fee619181`。同目录 `control-reuse.json` 核对 **20/20** 份原生 BM25 请求和判分，SHA-256 为 `613c764cccec5ef5030569ed82e9bbaf2e7998c4be37783fff20484712c07170`。

### TypeScript 章节选材前 147 题复核与原文覆盖

章节选材扩测的前 **147/200** 题已按原冻结协议独立复算 **294** 项官方判分。前 **135** 份记录逐条一致。**147/147** 对有效，章节选材的 Recall@5 为 **14.06%**，同批原生 BM25 为 **15.53%**，差 **−1.47** 个百分点（**10 胜、123 平、14 负**）。此前独立复判的 TypeScript 默认装配在这 **147** 道相同题上为 **10.66%**。两个批次的 BM25 交付正文、来源顺序和逐题得分均一致。

事后逐题从官方分块和入模归档重建两种 TypeScript 装配及 BM25 的实际交付，排除题面已有的参考片名，再按官方电影目录核对字面覆盖。**173** 次逐题参考片名中，默认装配交付 **3** 次，章节选材 **87** 次，BM25 **73** 次。BM25 交付的片名中有 **21** 次未出现在章节版入模正文。**19** 次仍能在章节版实际选中的完整来源内找到，涉及 **16** 题（**0 胜、14 平、2 负**）。另 **2** 次在所选来源中也无字面覆盖，两题均持平。剩余 **129** 题仍有 **12** 负、**10** 胜。字面覆盖检查仅用于事后归因，模型与选材器都沿用原有输入。下一轮组装检查可同时比较完整来源保留、其余章节覆盖和实际送达预算。

回执目录 `ts-redial-native-audit-after135.Vy5GHP38`。其中 `bm25/redial.json` SHA-256 为 `ea195b79def254f7c4d5f9df297d1640261ee36b38dbd31798c91adf3f11840b`，`bm25/verified.json` 为 `2ab95a95c196edbe2c738e2644bcaf5cf3d9da5801103d45525d6df303269bb4`，离线 `delivery-diagnostic.json` 为 `4c4d8e179afc2387da26eea51adc24aa6d2785608103a1eb82af685d22365f8e`。

同一归档上测试保留首条来源完整原文，其余已交付章节按原序填入 48,000 字符预算。替换规则只依据交付顺序和原文长度。**147/147** 份正文发生变化，字面覆盖 **87→85** 次（新增 **8** 次、丢失 **10** 次）。其中 BM25 已交付的片名补回 **5** 次、另丢失 **4** 次，交付条数中位数 **19→14**。这个固定交付集合上的离线试验未重新检索或作答，保留当前章节选材作为运行配置。回执 `retain-first-whole-pilot.json` SHA-256 为 `36f3ee04d9f3acc6c8905bf52743384a15400ff06fd44e0349248da2d65cbfa8`。

### TypeScript 章节选材前 160 题复核

在同一份冻结公开开发历史上，前 **147** 条原始记录逐条一致，已独立复算前 **160/200** 题两臂共 **320** 项原生判分。**160/160** 对共同有效。章节选材的 Recall@5 为 **14.79%**，同批原生 BM25 为 **16.46%**，差 **−1.67** 个百分点（**11 胜、133 平、16 负**）。复核只读取原始生成回执，无新增模型调用。

复核目录 `ts-redial-native-audit-after147.moqwtS3V/bm25` 中，`verified.json` SHA-256 为 `25085112fe70b75badad7332c8c103a1b019245c2ea5a375bc86557c8648573b`，`snapshot.json` 为 `80314093d1c27c6d48f567d188c7effb6100ab6c2aa10a1c4277d778ffccb0ff`，`redial.json` 为 `dd42bdc3d430eee66db2535cbe4374752fcc31aefd5f1f220121fe276309afe6`。

### TypeScript 章节选材前 173 题复核与双端核对

同一冻结公开开发历史扩至 **173/200** 题，前 **160** 条原始记录逐条一致。两臂 **346** 项原生判分均已独立复算，**173/173** 对共同有效。TypeScript 章节版的 Recall@5 为 **14.84%**，同批原生 BM25 为 **15.80%**，差 **−0.96** 个百分点（**13 胜、143 平、17 负**）。

按每题固定官方原查询和两臂实际交付的来源并集，从原始分块重建 **3,909** 个查询与来源组合。在 24 比较 TypeScript 和 Python 的章节过滤器。两端每题的查询词集合一致，选出的原文章节逐字一致。复放只执行章节过滤端口，无模型调用。本次结论覆盖同一来源集合下的章节选择，实际召回和预算分配各自仍按原评估协议执行。

复核目录 `ts-redial-native-audit-after160.kbgziHyN/bm25` 中，`verified.json` SHA-256 为 `049bd2e76c33803dc057256e8cd73c104d3844acf745c8d3b9f38774b8e743af`，`snapshot.json` 为 `e585b86c9d08a2b62e7c0216e20e06feb3457fa918b9d935b449d9d509310af1`，`redial.json` 为 `74e6b35eda1e22200a4ed550b43285c7c95191561fd6c6fcc494a9e0e6525f8a`。双端复放 `ts-redial-section-parity.JRTfwsOy/verified.json` 的 SHA-256 为 `d6ec21798d8d4e5dea34fdf0e4fdbac66910096f1a2d7a457242c7d6852b927b`。

### TypeScript 章节选材前 178 题复核

24 从同一冻结开发历史独立复算前 **178/200** 题的 **356** 项原生判分，前 **173** 对原始记录逐条一致。**178/178** 对共同有效，新增五对逐题同分。TypeScript 章节版 `72e8612` 的 Recall@5 为 **14.42%**，同批原生 BM25 为 **15.36%**，差 **−0.94** 个百分点（**13 胜、148 平、17 负**）。本次仅复算已有判分，模型调用数为零。

复核目录 `ts-redial-native-audit-after173.dhb0cMqT/bm25` 中，`verified.json` 的 SHA-256 为 `83e35c0d03c3fd320deb696afb2ca93e82b3a61850b31fd76f916f64b125a320`，`snapshot.json` 为 `f5387e212a38ffb8335f279fb03529d5fdd2f3e25d83bf1fe06c72ef06f2d092`，`redial.json` 为 `976251d1528e3848c0b14b7007cc48c9a0cd4d1a5968f96f787604f34d9b2fe2`。

### TypeScript 章节选材 200 题原生 BM25 结算

同一份冻结公开开发历史已完成 **200/200** 对。24 独立复算两臂 **400** 项原生判分，前 **178** 对的原始回执与复判结果逐条一致。**200/200** 对共同有效。TypeScript 章节选材 `72e8612` 的 Recall@5 为 **16.00%**，同批原生 BM25 为 **15.83%**，按未舍入分数相差 **+0.17** 个百分点（**15 胜、168 平、17 负**）。最后 **22** 题的结果为 **2 胜、20 平**。同题原生 MemOS OSS 主对照仍在独立运行。

原批次的在线作答全部落盘，随后其冻结复判器因不支持 `--development-screen` 退出。独立复判使用经过核验的复判器，逐份重建 **200** 道固定题的入模证据与判分，新增模型调用数为零。复核 `ts-redial-native-audit-complete.Q4ECcSqK/bm25/verified.json` 的 SHA-256 为 `42dbcca4d59459ff1284f69f112b69a75ae7bb32da45c1eeff51ba9ffe75c373`，同目录 `snapshot.json` 为 `5a08b9f95402d0b8899c83e0132cc8a4dcf8e54d2aaf196962da0637a61d58d2`，冻结作答 `redial.json` 为 `7aa423b7df7d0513e99f44be15cc519ac4aea44c52d4b2a724894a655ed15e26`。原批次的 `audit.log` 为 `273f933cf15d891c2c88a43af43d74be16d1f18e02e68974a341250ebfa4c4d7`。

#### 全量同题交付复核

在同一冻结开发题单上，对齐默认装配 `ecb9f19` 和章节选材 `72e8612` 的 **200/200** 题。两批的原生 BM25 入模正文、证据顺序和逐题得分全部一致。逐题从原始分块和留存出处重建已交付正文，前 **147** 道的交付诊断结果逐条一致。章节选材相较默认装配的 Recall@5 为 **16.00% 对 13.17%**（**+2.83** 个百分点，19 胜、168 平、13 负）。两种配置的入模正文中位数为 **47,809** 和 **811.5** 字符。该比较同时反映选材与实际交付规模的变化。

排除题面已有片名后，按题统计的 **231** 次参考片名在默认装配、章节选材及 BM25 正文中分别可见 **4、116、100** 次。BM25 交付而章节选材漏交的 **28** 次中，**26** 次仍能在章节选材已选的完整来源内找到。其中 **3** 次位于章节选材负题、**23** 次位于平局题。固定章节版来源集合与总预算，把首条来源替换为完整原文的离线试验使参考片名字面覆盖 **116→113**（新增 **8** 次、失去 **11** 次）。因此这项替换暂无覆盖增益，尚无在线分数。参考片名仅用于事后复核，未传入召回、组装或模型请求。

全量分析未新增作答或裁判调用。回执 `ts-redial-full-delivery-diagnostic.XF02xZsY/full-delivery-diagnostic.json` 的 SHA-256 为 `3716d2382e82c8dcf2c2c942f01a277ca28d5c1f196f8f9e14962ecf3595f669`，同目录 `diagnostic.py` 为 `0fb37c46a7fea4749c214f393860edfa63bc366aba5d3e5eff3f09d82b0ef439`。

### TypeScript 查询窗口重排开发试验

24 用 TypeScript `4716239` 和 [查询窗口实验配置](../examples/configs/advanced_v2_query_window_rerank.toml) 装配同一个 `qwen38-27b@2.0.1`。只替换主重排节点，沿用共享 alime 和最多 160 份候选。每份长正文用原查询词定位最多 800 字符的连续原文，短正文仍按原格式评分。组装继续读取原始证据。回归检查了长文后段命中、无命中时的开头窗口、短文、评分次数和原始证据保留，24 的 Node 24.11.0 通过该回归。

ReDial 与 EventQA 各冻结 `2027-W02/check-20` 的 **20** 道公开开发题，保持原生提示、Qwen 模型、各自原生 BM25 对照、48,000 字符／160 条预算和共享生成限流。控制器已核对实际装配与两套题单，接续既有长文短名单消融批次执行。

回执目录 `ts-query-window-check20.NOrGPEMU`。其中 `plan.json` SHA-256 为 `5835d5effe42e30edbb52ee00698cbfda33aa2980df2664be40acafbb8710a89`，`assembly-verified.json` 为 `24b658090a1698d5ff043b770e3d85294511ddb0e8d7590377fca905be42b54d`，远端回归 `remote-regression.log` 为 `105dca15d9fafc05174fac922b730945a977d60ef112c6b1a05d3ab9ab8827bf`。

ReDial 已在 `2027-W02/check-20` 结算 **20/20** 对，两个臂的 **40** 项原生判分均已复算。查询窗口重排 Recall@5 **24.17%**，同批原生 BM25 **22.50%**（**+1.67** 个百分点，2 胜、15 平、3 负）。同题默认 TypeScript 装配为 **24.17%**，两轮得分逐题相同。BM25 交付、证据顺序及判分在两轮都逐题一致。查询窗口改变了 **5** 题的候选实际交付，候选正文中位数由 **819** 变为 **820** 字符。

原生 ReDial 回执 `ts-query-window-check20.NOrGPEMU/redial/redial.json` 的 SHA-256 为 `23303ea81e68c8f6e111ec60b23dd1bc54d35fc50e7b4d3758c334dbd50fe438`，同目录 `verified.json` 为 `51822ac34ad5f2c0b01c72651560447eb0ba4992c8233207b1e3ff745095eda2`。同题比较 `ts-query-window-redial-matched-dev.qm07qk76/verified.json` 为 `c40a1d37e3f1a6e6b150835f3f80a041c36325b83cfab053fb36cb2017462945`，无新增模型调用。

EventQA 同样完成 **20/20** 对，复算双臂 **40** 项官方判分、**20** 份候选实际入模和 **20** 份原生 BM25 检索。查询窗口重排 SubEM **18/20（90%）**，同批原生 BM25 **16/20（80%）**（3 胜、16 平、1 负）。对齐原 500 题开发归档的同题默认装配，候选也是 **18/20**，二者逐题同分。重排改变了 **8/20** 份候选交付，跨批 BM25 的 **20** 份入模、证据顺序和判分一致，双臂执行先后有 **8/20** 题一致。两种配置仍各归于原开发批次。

EventQA 原始收件 `ts-query-window-check20.NOrGPEMU/eventqa-full/eventqa-full.json` 的 SHA-256 为 `6ab6052299df42e21b24777476c615c98c5cdb0a2d673dd0fd29a6f84d26a3e5`，同目录 `verified.json` 为 `3e6a083e6a02c74d3e0ff70cf809e046e1f60c272d5701f39ae68a5a66a27770`。同题比较 `ts-query-window-eventqa-matched-dev.3NG2DaFE/verified.json` 为 `188777490cf2d5160635c6dfa3b1ac1f3cc214ea371d57ea788df0d171585f8c`，无新增模型调用。

### TypeScript 向量摘录开发试验

向量分块与词法段落分块都按 Unicode 码点记位置。TypeScript `02f94dd` 在读取原文时换算为 JavaScript 字符串下标，评估桥接给 Python 复判器返回码点坐标。包含补充平面字符的回归验证了实际向量索引、词法段落、召回正文和原文坐标。24 的 Node **24.11.0** 通过该文件的 **11** 项测试。本地 Memory 回归 **59** 项 TypeScript、**451** 项 Python 与 **80** 项子测试通过。

ReDial 和 EventQA 各冻结 `2027-W03/check-20` 的 **20** 道公开开发题。同一 TypeScript 预设的全文臂与 [向量摘录臂](../examples/configs/advanced_v2_vector_projection.toml) 只改变 `vector.options.project_matches`，保持 **4** 秒向量查询时限、原生提示、共享模型、**48,000** 字符、**160** 条证据上限及共享生成限流。全文臂先取得原生 BM25 回执，确认同题作答请求与判分后供摘录臂复用。ReDial 与 `W01`、`W02` 各重合 **2** 题，EventQA 与这两批各重合 **0** 题。试验等待查询窗口重排批次结束。

执行目录 `ts-vector-projection-check20.do9RK270` 的 `plan.json` SHA-256 为 `616874e43e37492c9e9d4bc2f4d911b48241a0268452016585b8c9a9b03cae25`，`assembly-verified.json` 为 `31eab443df5b66cce62e102c1e57cf7ad28e994008930d6cbae638efd4e6fb91`，`remote-regression.log` 为 `000c24c5a50c315b3e0675d75187eb1369e2c7def598494c6825b017f2d80513`。第一份预检只登记了向量投影开关，未计入同一插件已有的查询时限，因此在装配比对阶段退出。第二份在开始评分前交接给最终控制器，以按原生入口的语义复核复用臂的调用计数。交接 `handoff.json` SHA-256 为 `9e47db28ff1c13bce31b3797fe2751bb7e9ac744690e85be08a810468a345bcf`。

ReDial 的两个候选各完成 **20/20** 对独立复判。全文交付与向量摘录 Recall@5 均为 **24.17%**，复用的原生 BM25 为 **33.33%**（两候选各 1 胜、16 平、3 负）。候选两轮入模正文 **20/20** 道不同，入模字符中位数 **757→47,876.5**，两题评分改变而均分持平。原生 BM25 的入模、作答与判分逐题一致。全文和向量摘录复判的 SHA-256 分别为 `0ada23beed0b1049f8a23443718c4c71227bd71a7b6ae7d58a7ea0eb306eb5b1`、`99ae83158cf9180758c6a098b77df909dba1c24887d7a8192704406ec2b68d46`，联合核对 `ts-vector-projection-redial-joint-audit.2op9HFei/verified.json` 为 `0f117dcb112a406247d757e198a141ee0ae9651846b7bba23886a59f0dc9da0e`。

同一冻结试验的 EventQA 全文交付臂已复判 **20/20** 对，候选和原生 BM25 各 **18/20**（1 胜、18 平、1 负）。复判 `ts-vector-projection-check20.do9RK270/eventqa-full/whole-source/verified.json` SHA-256 为 `e83922bd53862ffb7e94d8f218479b29d5882e36cfbacb2c5dc003a255d111d3`。

EventQA 的向量摘录臂也已独立复判 **20/20** 对，原生 SubEM **15/20**，同批原生 BM25 **18/20**（1 胜、15 平、4 负，**−15.00** 个百分点）。与全文候选同题比较也是 **1 胜、15 平、4 负**。两种候选的 **20/20** 份入模正文均不同，字符中位数 **12,678.5→47,947.5**，证据条数中位数 **10.5→59**。20 份复用的原生 BM25 入模、答案和判分逐题一致，两种交付各复算 **40** 项原生判分。向量摘录复判 `ts-vector-projection-check20.do9RK270/eventqa-full/vector-ranges/verified.json` 的 SHA-256 为 `741901df3039916419226099c9d725d6b1804846ce06e969183c1280fea3806d`，联合核对 `ts-vector-projection-eventqa-joint-audit.jmsbv99e/verified.json` 为 `df54ed64611acdcfc8be1d04f40260300bd43ebb44bbd5a3671790d3c83179eb`，无新增模型调用。


### 全文与片段共同命中时的交付试验

TypeScript `recall.pipeline` 提供 `prefer_whole_source_matches`。只有同一来源版本有明确全文命中、且全文含首条渲染开销放得进请求预算时，才在片段投影前保留全文参加排序。仅有片段命中时沿用原区间。后续过滤、组装、来源撤回和允许列表仍走正常入口。回归覆盖全文、超预算片段、只有片段的来源和权限收窄。TypeScript **69** 项、Python／跨语言 **451** 项及 **80** 个子测试通过。

在 `02f94dd` 的原向量摘录对照上回移植到 `b16b108`，24 比对实际装配，唯一配置变更为召回绑定的全文命中优先选项。EventQA、ReDial 分别沿用 `2027-W03/check-20` 的原 **20** 道开发题，以及已复判的原生 BM25 请求与判分。原生提示、模型、48,000 字符、160 条上限和共享限流沿用原试验。预检曾因复用臂多出的对照摘要字段退出，调整后仍逐题校验固定题序、对照原件摘要和其余冻结字段。重试 `ts-whole-source-match-check20-retry.IvZnbq8d/plan.json` 的 SHA-256 为 `6f8db5b10d591a98e33d752112b3b9c9d2af132c0cd8f102f38593dfff4d40f7`，装配 `assembly.json` 为 `3688a8bb72e109bf939008a5ca169740b6d14364bbeb93fd1822629f7a6f53f3`。EventQA 先评分，ReDial 按计划随后运行。


EventQA 全文命中优先臂已独立复判 **20/20** 对，SubEM **17/20**，原生 BM25 **18/20**（1 胜、17 平、2 负）。与同题向量摘录 **15/20** 相比增加 **10.00** 个百分点（4 胜、14 平、2 负），相对全文交付 **18/20** 少 **5.00** 个百分点（0 胜、19 平、1 负）。三个批次的题序已对齐，BM25 入模摘要、作答、原生请求交换和逐题判分全部一致。ReDial 继续使用先前冻结的同批题序和原生 BM25。

`ts-whole-source-match-check20-retry.IvZnbq8d/eventqa-full/verified.json` SHA-256 为 `c2c75f28dd458763f335b76eb60a38e02ab589656b69d0d65892ddd6b1acf518`，同目录 `eventqa-full.json` 为 `39e9c3d97cbd8d4a81765e17fb5d25772b0bb32be109f2c7167560c48af32c32`。

ReDial 全文命中优先臂已独立复判 **20/20** 对。Recall@5 **29.17%**，复用的原生 BM25 **33.33%**，相差 **−4.17** 个百分点（1 胜、17 平、2 负）。同题向量摘录和原全文交付各 **24.17%**，与全文命中优先的逐题差异均为 1 胜、19 平、0 负。复核 `ts-whole-source-match-check20-retry.IvZnbq8d/redial/verified.json` 的 SHA-256 为 `465d3a165d3d5a1f39af61e6cdc9c2865889d561c5b31bb5ac9392783e28c0ee`。

三臂联合核对确认每项复用的 **20** 道原生 BM25 对照逐题一致。EventQA 和 ReDial 中，全文命中优先与原全文交付各 **20/20** 份入模正文逐字一致，正文字符中位数分别为 **12,678.5** 和 **757**。两项相对原全文交付各有 **1** 题在相同正文下重答变分。相对向量摘录，两项均有 **20/20** 份入模变化。联合复核零新增模型调用，`ts-whole-source-match-verified-comparison._1kf5fiq/verified.json` 的 SHA-256 为 `820afb6ab1c8ff50eab897f418c953cff5337d4bbc888da080683f3fcabcd622`。

### 2.0.2 统一预设的 ReDial 原生配对

TypeScript `1437923` 的 `qwen38-27b@2.0.2` 使用与 EventQA、FactCon 和 OSBench 相同的冻结装配。ReDial 取 `2026-W53/dev-pool` 的完整 **200** 题，候选从空状态写入，原生 MemOS OSS 沿用已核验的检索原件。预检逐题确认 **200/200** 条可配对，排除 **0**，新增模型调用 **0**。两臂重新按官方推荐提示作答，沿用 **48,000** 字符和 **160** 条上限、关闭思考、**300** 个作答 token、同一模型与共享限流，再独立复算官方 Recall@5。评分已启动，章节选配的既有成绩按原回执查阅。

目录 `ts-redial-qwen202-native200.ubuEkyVG` 的 `plan.json` SHA-256 为 `b19f4cbb11f18ca014bd96c8d1810c535edfdd42f87724cc8a4f245568d0c2ae`，`preflight.json` 为 `82234c517ea4a1729a9ef068c412a94043954d542428051f351845cec84c8b8a`，复用的检索原件为 `897d6667b6e909eb5ddca76b50ae936187d4ab387ebb4e684d008a9d54ac9744`。

已独立复判冻结题序前 **10/200** 题，**10/10** 对共同有效。TypeScript `1437923` 和同批原生 MemOS OSS 的 Recall@5 均为 **10.00%**，差 **0.00** 个百分点，逐题持平。**20** 份实际作答请求逐字匹配官方模板及各臂证据，独立复算 **20** 项原生判分，新增模型调用 **0**。回执 `ts-qwen202-native-prefix10-mab.zU2ojb9c/redial/verified.json` SHA-256 为 `ddff9f79a85094ef60bd30cc4c74a7636a6181d3c22d5fbc68c621a043143bef`。

复判扩展至前 **25/200** 题，原 **10** 份快照和原始作答回执逐项一致。**25/25** 对共同有效，TypeScript `1437923` 与同批原生 MemOS OSS 的 Recall@5 均为 **10.00%**，差 **0.00** 个百分点（1 胜、23 平、1 负）。**50** 份实际作答请求逐字匹配原生模板与证据，**50** 项原生判分复算一致，新增模型调用 **0**。回执 `ts-qwen202-native-prefix25-mab.RN01pYav/redial/verified.json` SHA-256 为 `098c31339b0d2af8c1dd037f9740516f0b1b37151ff52a66f116628f19396b8d`。

前 **50/200** 题已独立复判，**50/50** 对共同有效。TypeScript `1437923` 的 Recall@5 为 **8.00%**，同批原生 MemOS OSS 为 **10.00%**，差 **−2.00** 个百分点（1 胜、47 平、2 负）。前 **25** 道的原始快照和逐题作答归档摘要一致。核对 **100** 份原生作答请求与各自证据，复算 **100** 项原生判分，新增模型调用为 **0**。回执 `ts-qwen202-redial-native-prefix50-v2.um4qQ1yx/redial/verified.json` SHA-256 为 `dc3862102ba87668e4d903b1a3dfac2a69dcebe6ad18938fccbd1221af7f6b23`，同目录快照 `redial.json` 为 `dccb0b26cf3231e27bae08c4c4c176ac679176da81a86956481a0cb6adac73aa`。

前 **100/200** 题已完成独立复判，**100/100** 对共同有效。TypeScript `1437923` 的官方 Recall@5 为 **10.33%**，同批原生 MemOS OSS 为 **14.67%**，按未舍入分数差 **−4.33** 个百分点（4 胜、86 平、10 负）。新增 **50** 对为 **12.67% 对 19.33%**（3 胜、39 平、8 负）。前 **50** 道的原始快照与逐题作答归档摘要逐项一致。独立进程逐字复核 **200** 份原生请求、复算 **200** 项原生判分，新增模型调用 **0**。

`ts-qwen202-redial-memos-prefix100-v2.Gr7ANolK/redial/verified.json` SHA-256 为 `725520e547fedfc32f94459e903c96ef0a082ad8a2cc4a04f25720b3126b13f5`，同目录快照 `redial.json` 为 `6823069cb90a2d2066ba709125ec641cd0c2973e6f8e9b22caa96b5eac27f2a3`。

`2.0.2` 全量 **200/200** 题均为共同有效。TypeScript `1437923` 的 Recall@5 为 **13.17%**，同批原生 MemOS OSS **15.25%**，差 **−2.08** 个百分点（16 胜、162 平、22 负）。前 **100** 题的原始行与逐题作答归档摘要逐项一致。离线进程按官方模板复建 **400** 份实际请求并复算 **400** 项原生判分，新增模型调用 **0**。

`ts-redial-qwen202-native200.ubuEkyVG/redial.json` SHA-256 为 `07389b50c6b38368f5158b8bb50579d3046bbad324ac7fec49c53c5fe1ddb03c`，同目录 `independent-native.json` 为 `94f98a8c97bcd7083bdd43aeaddf6e223ed69ca22f6c72ce14fe671f4bdcded8`。原生请求复核 `ts-qwen202-redial-memos-exact200.Q9TPgZpD/redial/verified.json` 为 `341d4744af225827a13d94800a943bb5d4155c1d4ee53d5e0830012cbb3043b9`。

### 统一预设与历史章节选配的同题跨批核对

对齐统一预设 `1437923` 与历史 BM25 章节选配 `bff48fc` 的 **200** 道冻结公开开发题。核对题序、作答先行顺序、原生模型及配置、预算、判分器和限流。两批原生 MemOS OSS 的入模正文和逐题判分 **200/200** 一致，Recall@5 均为 **15.25%**。当前统一预设为 **13.17%**，历史章节选配为 **17.58%**，历史选配领先 **+4.42** 个百分点（19 胜、172 平、9 负）。候选入模正文中位数分别为 **811.5** 和 **47,885** 字符。两批候选的召回装配有多项差异。复核 `ts-redial-unified-section-cross-run.shx992MP/verified.json` SHA-256 为 `e5b09b525cce7d6c2ac184e89c28195b496bdf401ed92f8175c18360c29cb4c8`，新增模型调用 **0**。

随后在统一预设上组合两个开关，按空行做 BM25 分段选材，以及保留既有长文短名单。四份已冻结开发历史各回放首 **5** 题，ReDial 额外回放冻结位置 **101–105**，合计 **25** 题。**25/25** 份基准正文逐字复现。统一使用原 **48,000** 字符预算，回放执行了 **25** 次嵌入和 **50** 次重排，作答和判分调用为 **0**。

| 开发面板 | 题数 | 统一预设 | 移除短名单 | 分段加短名单 | 仅分段 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA | 10 | 12,321.5 | 35,675 | 12,321.5 | 35,675 |
| FactCon 32K 单跳 | 5 | 1,053 | 34,462 | 1,053 | 34,462 |
| ReDial | 10 | 851.5 | 46,836.5 | 47,910.5 | 47,910.5 |

表中为实际入模字符中位数。ReDial 两个分段组合的 **10/10** 份实际作答请求逐字一致。四臂使用同一原生提示、题面及评分。每道题轮换先答顺序，同题同一实际请求复用一个响应。**25** 题共 **60** 份不同的原生请求，作答前已逐字复建原候选请求。召回复核 `ts-qwen202-paragraph-shortlist-factorial.bUNk2Mj1/verified.json` SHA-256 为 `9959cadf540c624947b178ac3cce926dfb3aa30a5a5f0bacbfe012403cc9d619`，原生作答计划 `ts-qwen202-paragraph-shortlist-native.TCliADmq/answer-plan.json` 为 `fea33d5bd9c5a8f79d33f2b06aaa72140c1f26482ab310b26382b412c76f1caa`。

四臂共 **25/25** 题有效。独立进程重建原生请求并重算官方判分，本次复判新增生成调用 **0**。原评分对 **60** 份不同请求共记录 **61** 次模型调用。

| 开发面板 | 官方指标 | 统一预设 | 移除短名单 | 分段加短名单 | 仅分段 |
| --- | --- | ---: | ---: | ---: | ---: |
| EventQA（10/10） | SubEM | 90.00% | 70.00% | 90.00% | 70.00% |
| FactCon 32K 单跳（5/5） | SubEM | 100.00% | 0.00% | 100.00% | 0.00% |
| ReDial（10/10） | Recall@5 | 13.33% | 13.33% | 13.33% | 13.33% |

对统一预设，去掉短名单在 EventQA 为 **1 胜、6 平、3 负**，FactCon 32K 单跳为 **0 胜、0 平、5 负**。ReDial 的两个分段组合均为 **1 胜、8 平、1 负**，去掉短名单则逐题同分。统一预设继续保留原短名单。原生复判回执 `ts-qwen202-paragraph-shortlist-native.TCliADmq/verified.json` 的 SHA-256 为 `00570846893e896904cf1163930766fc44f0215fc6c4aea6233095b1871d244e`。

#### 显式章节边界的召回对照

固定同一份公开开发历史的第 **1–5、101–105** 题，在实验检出 `926ed32` 上复放 `1437923` 的冻结装配。统一使用原问题、候选存储、辅助模型和 **48,000** 字符预算。章节选配使用历史源里已有的 `Dialogue ` 标题边界，以 BM25 选一段。**10/10** 份统一预设正文逐字复现。

| 交付装配 | 与历史章节版逐字相同 | 与空行分段版逐字相同 | 入模字符中位数 |
| --- | ---: | ---: | ---: |
| 统一预设 | 0/10 | 0/10 | 851.5 |
| 仅显式章节 | 10/10 | 0/10 | 47,886 |
| 显式章节加长文短名单 | 0/10 | 0/10 | 47,414.5 |

两种显式章节装配均改变了 **10/10** 份交付，两者的重排请求和分数收件也均有逐题记录。本轮有 **10** 次嵌入和 **30** 次重排，作答和判分调用为 **0**。逐字复现说明历史章节选配的输入可以在当前组装中重建。全量 Recall@5 继续按各自原生配对回执查阅。章节标题来自此归档，作为公开开发诊断单列。

`ts-redial-section-boundary-crossover.7jGPygvb/verified.json` 的 SHA-256 为 `264db2ef3aa227bd4012a8412f3af0628dc00030575f33f961720ddb6f9802ec`。同目录 `plan.json` 为 `82142eeec8919b2fdae3d53434bb73a8b77da2536fb691842f8c14778c1c9945`，`contexts-01.json` 为 `5892ed613fbbf1a3ffee0c2d2691a648fb920aeb14817ce38f8abb8a693ea72b`，`checkpoint-01.json` 为 `a5499ecca52f407e4a12b8803954565994ea641feb4a2a75c437f5cefbb806e9`。

随后将仅显式章节的复放扩展到同一公开开发历史的完整冻结题单。**200/200** 份正文均与历史章节版 `bff48fc` 逐字一致，**0/200** 份与统一预设逐字一致。三者的入模字符中位数依次为 **47,885、47,885、811.5**。独立进程按两批题序核对了 **8** 个分片、两套归档正文摘要，以及先导 **10** 题的逐字一致性。实际用了 **200** 次嵌入和 **200** 次重排，作答和判分次数均为 **0**。历史章节版的原生 Recall@5 继续归属原评分批次。此次覆盖一份已用于开发的公开历史，跨历史收益仍待原生配对验证。

全量回执 `ts-redial-section-full-crossover.KMonF1si/verified.json` 的 SHA-256 为 `e2fc1a7af02db04996c32842af6bd9e1bf9a4a8155a5511825c2143fcf36ca1f`，同目录 `plan.json` 为 `025ea8b79f7bf1410e1671652302b3dd7c486aabb8e5ea3d8895af0996dc8e25`。

#### 按来源补充片段筛选的跨任务复放

TypeScript `56451f3` 在 `2.0.2` 装配中试用 `source_fallback.passages`。先按宿主声明的章节边界选材，长文短名单继续处理剩余来源。固定六份公开开发历史、原问题、候选存储、共享辅助模型及原 **48,000** 字符预算。两臂逐题复放，**35/35** 份统一预设正文逐字复现原归档。

| 开发面板 | 题数 | 选配与统一预设逐字一致 | 选配与历史章节版逐字一致 |
| --- | ---: | ---: | ---: |
| EventQA，两份历史 | 10 | 10/10 | — |
| FactCon 32K 单跳 | 5 | 5/5 | — |
| FactCon 262K 单跳 | 5 | 5/5 | — |
| FactCon 262K 多跳 | 5 | 5/5 | — |
| ReDial，第 1–5、101–105 题 | 10 | 0/10 | 10/10 |

ReDial 交付字符中位数为 **851.5→47,886**。EventQA 和 FactCon 的 **25** 题重排收件与统一预设一致。实际发生 **35** 次嵌入和 **70** 次重排，作答和判分调用均为 **0**。章节边界按来源格式声明。当前复放覆盖同一公开开发题单上的交付行为，独立历史的质量收益待验证。

`ts-qwen202-source-fallback-replay.RS4bmW6L/verified.json` 的 SHA-256 为 `94fded0d9450b0da371ad169224256aff11217572586ed88bd5fabb274c434d6`，同目录 `plan.json` 为 `b327951f05eb68c05bd5404066f95e3fd32abe6755386a39664f87bc1244fc55`。

选配的独立原生复验已启动。冻结公开开发池 **200/200** 道题的同批 MemOS OSS 检索通过预检，排除 **0** 道。两臂使用相同原生提示、模型、预算及共享生成限流重新作答。候选提交与实际装配已冻结，预检新增生成调用 **0**。目录 `ts-redial-source-fallback-native200.IKjfrNDE` 的 `plan.json` SHA-256 为 `85602bd34db53a7b6cee5d93dbf54bda96a797c296a060caa5ec234621551bc8`，`preflight.json` 为 `f8a08fe943cc30d86b0bbccc0b905fc0a87fb0bf94d2f2460b7a6a4fe7ebbf96`，`candidate-assembly.json` 为 `8a105e5baf8e7398aff56d0ec3764ca90e0fce4e49ab78ef21536a6d78c24c95`。

前 **10/200** 题已独立复判，**10/10** 对共同有效。TypeScript `56451f3` 和同批原生 MemOS OSS 的 Recall@5 均为 **10.00%**（差 **0.00** 个百分点，0 胜、10 平、0 负）。候选 **10/10** 份正文逐字复现历史章节版。两臂 **20** 份真实请求逐字匹配原生模板，官方判分逐项复算，新增模型调用 **0**。与第 **1** 题的早期独立复判相比，原始结果及归档摘要逐项一致。此项归属显式选配。

`ts-redial-source-fallback-native-prefixes.s3NtFKQ4/verified-010.json` 的 SHA-256 为 `2aab60c52fcedbdfd80db23f1fa4996f39ff923c52b2a051948f4951a50d4ae7`，同目录 `snapshot-010.json` 为 `a254c8a7e6cbe72668da5de1de998a6b845f7e92d6e073b4fe9830f943702a81`，首题复判 `verified-001.json` 为 `eee70fe276acc805ecbaa20207c4a352ce595b18ab25002ea0cf5a97e61651a1`。

复判扩展到前 **25/200** 题，**25/25** 对共同有效。沿用 `56451f3` 选配，双方 Recall@5 均为 **10.00%**（差 **0.00** 个百分点，1 胜、23 平、1 负）。候选 **25/25** 份正文逐字复现历史章节版。两臂 **50** 份实际请求逐字匹配原生模板，**50** 项原生判分已复算，新增模型调用 **0**。前 **10** 题的快照和作答归档摘要逐项一致。

`ts-redial-source-fallback-native-prefixes.s3NtFKQ4/verified-025.json` 的 SHA-256 为 `480b51208d270386328dccd31b1d6ee7e87b04e5d72859aebf574cbf73c7ed09`，同目录 `snapshot-025.json` 为 `113a43a88fc606ee022b7fc986d90841bb4916ac817b3be10044a87e9257e4d5`。

复判扩展到前 **50/200** 题，**50/50** 对共同有效。TypeScript `56451f3` 章节选配与同批原生 MemOS OSS 的 Recall@5 均为 **10.00%**（差 **0.00** 个百分点，1 胜、48 平、1 负）。新增 **25** 题逐题同分，前 **25** 题快照和作答归档摘要逐项一致。候选 **50/50** 份正文逐字复现历史章节版。两臂 **100** 份实际原生请求逐字匹配，**100** 项原生判分已复算，新增模型调用 **0**。

`ts-redial-source-fallback-native-prefixes.s3NtFKQ4/verified-050.json` 的 SHA-256 为 `5fc71322608a77f773badcb1f01f7b460fa2573eeda879efaf40a21e4bea107c`，同目录 `snapshot-050.json` 为 `77e77f6b11e2e4c21bbec1518a3fdb3a60ad8fa1028a8aaa24badd867dcdebb1`。


复判扩展到原序前 **75/200** 题，**75/75** 对共同有效。TypeScript `56451f3` 的 Recall@5 为 **13.78%**，同批原生 MemOS OSS 为 **12.89%**，按未舍入分数差 **+0.89** 个百分点（5 胜、65 平、5 负）。前 **50** 题的原始结果和逐题归档摘要一致，候选 **75/75** 份正文逐字复现历史章节版。逐字核对两臂 **150** 份原生作答请求，复算 **150** 项原生判分，新增模型调用 **0**。`ts-redial-source-fallback-prefix75.pkTJdR0N/verified-075.json` SHA-256 为 `27782174b23d616f6c39e4e58e371145ee8553a04a8073e9b872009966cc4ee7`，对应快照为 `0d37652de0a8927aad3ee84fe79bfb28f155a1ac30c79f621db9f79388f33ae8`。

同题统一预设 `1437923` 的独立批次为 **11.11%**，同批原生 MemOS OSS 为 **12.89%**，差 **−1.78** 个百分点。两批原生对照的入模正文和逐题得分 **75/75** 一致。章节选配较统一预设高 **2.67** 个百分点（3 胜、71 平、1 负），归属两批候选的同题对齐。首份复核的跨批字段把四臂行交给双臂统计函数后得到空分母，已按四臂共同有效的 **75** 题另行复算，以补充回执为准。`ts-redial-fallback-unified-prefix75.lreyldvl/verified.json` SHA-256 为 `757549530f9730849b3388122fd385c08fc4b455aaae282f6cdc303a7179fbf4`。

冻结题序前 **100/200** 题已独立复判，**100/100** 对共同有效。TypeScript `56451f3` 的 Recall@5 为 **15.33%**，同批原生 MemOS OSS 为 **14.67%**，按未舍入分数差 **+0.67** 个百分点（7 胜、85 平、8 负）。前 **75** 题与原回执逐项一致。候选 **100/100** 份入模正文逐字复现历史章节版，复核两臂 **200** 份实际原生请求并复算 **200** 项判分，新增模型调用 **0**。回执 `ts-redial-source-fallback-native-prefixes.s3NtFKQ4/verified-100.json` 的 SHA-256 为 `4d8ba57591b2f8bdf1890021e28fcd2569982f6945d80dbc1817b808c13b833e`，`snapshot-100.json` 为 `06b49d853b0a8ba777895dbbf554e1b28a91b39a08535c182709255f54eb44b4`。


复判推进到冻结题序前 **113/200** 题，**113/113** 对共同有效。TypeScript `56451f3` 的 Recall@5 为 **16.08%**，同批原生 MemOS OSS 为 **13.72%**，差 **+2.36** 个百分点（9 胜、96 平、8 负）。新增 **13/13** 对为 **21.79% 对 6.41%**（2 胜、11 平、0 负）。前 **100** 题原始评分行和逐题作答归档一致。独立进程逐字复建两臂 **226** 份原生请求，复算 **226** 项官方判分，新增模型调用 **0**。控制器继续在 **125、150、175、200** 题写入独立复判回执。目录 `ts-redial-source-fallback-native-continuation.Z8A5vrvC` 的 `plan.json`、`verified-113.json`、`snapshot-113.json` SHA-256 依次为 `2482c6aad5fa4d79f4197db5390fe0143d78372be8ee6e5206af326382c6ea30`、`0e4801d12be3eebff19f9341743e9bddab639c29506078851f2571fe6dbd83b8`、`e6a52933221a9156165d0edcad4f8f7ce367063d95275111b5b0113581a35361`。

同题归档统一预设 `1437923` 为 **10.32%**。两批原生 MemOS OSS 的请求和逐题判分均为 **113/113** 一致，来源后备选配较统一预设高 **5.75** 个百分点（10 胜、100 平、3 负，按未舍入分数计算）。与历史章节候选 `bff48fc` 比较，**112/113** 份候选原生请求逐字相同。第 **111** 题正文变化，双方得分为 **0**。唯一判分差异在第 **112** 题，实际原生请求逐字相同，重答得分从 **0** 到 **0.5**。这批成绩覆盖一份公开开发历史，来源后备筛选仍为显式选配。独立跨批回执 `ts-redial-fallback-exact-cross-run.Sj0F39Y2/comparison.json` SHA-256 为 `7d93e308a76efa5bef1aca42d42bdd93815d6af5e50b079cd0c11c66ee51dcf5`，同目录 `changed-rows.json` 为 `a6164af91c0a7cd398a61861e50d1df5127d0875cfc158b8ad5215a5fb2d65c4`。

冻结题序的前 **125/200** 题完成独立复判，**125/125** 对共同有效。TypeScript `56451f3` 的 Recall@5 为 **15.73%**，同批原生 MemOS OSS 为 **14.00%**，差 **+1.73** 个百分点（11 胜、104 平、10 负）。新增 **12/12** 题为 **12.50% 对 16.67%**，差 **−4.17** 个百分点（2 胜、8 平、2 负）。原 **113** 题的冻结协议、原始评分行及逐题作答归档逐项一致。逐字核对 **250** 份原生作答请求并复算 **250** 项判分，新增模型调用 **0**。

同题统一预设 `1437923` 的 Recall@5 为 **10.53%**，落后其同批原生 MemOS OSS **3.47** 个百分点。两次原生对照的实际正文与逐题成绩均 **125/125** 一致，来源后备选配较统一预设高 **5.20** 个百分点。当前结果覆盖一份公开开发历史。继续按已冻结的 **150、175、200** 题节点复判。目录 `ts-redial-source-fallback-native-continuation.Z8A5vrvC` 的 `verified-125.json` SHA-256 为 `7f228a18829b8c253e975c938b94a5d16e218c17109d9a279bf3e063e4b11473`，同目录 `snapshot-125.json` 为 `edca98a01efbae1da3b8645f31d5b613cef18ff0ca8ab9d02e335fad7048010a`。

已独立复判冻结题序前 **150/200** 题，**150/150** 对共同有效。TypeScript `56451f3` 来源后备选配的 Recall@5 为 **16.44%**，同批原生 MemOS OSS 为 **14.67%**，按未舍入分数差 **+1.78** 个百分点（14 胜、124 平、12 负）。新增 **25/25** 对的 Recall@5 为 **20.00% 对 18.00%**，差 **+2.00** 个百分点（3 胜、20 平、2 负）。核对起始 **125** 题的冻结协议、原始评分行和逐题归档摘要。复判逐字重建 **300** 份实际作答请求，复算 **300** 项原生评分，新增模型调用 **0**。

扩展到原题序前 **175/200** 题，**175/175** 对共同有效。TypeScript `56451f3` 来源后备选配 Recall@5 **16.95%**，同批原生 MemOS OSS **13.71%**，差 **+3.24** 个百分点（18 胜、145 平、12 负）。新增 **25/25** 对为 **20.00% 对 8.00%**（4 胜、21 平、0 负）。同题统一预设的独立批次为 **11.24% 对其同批原生 MemOS OSS 14.29%**（差 **−3.05** 个百分点）。两批原生对照 **175/175** 份正文相同，**174/175** 题判分相同。已逐字核验 **350** 份原生作答请求、独立复算 **350** 项判分。回执 `ts-redial-source-fallback-native-continuation.Z8A5vrvC/verified-175.json` SHA-256 为 `da4d67a3f9849a82f4f9ecc2ea322c07eb6897cbbc1ae9a185e66371b5b68a9f`，冻结快照为 `774740a7e75afdf7bbfc8d2a1f8a19d61fac6fc71ca25b9f8b22135fe4d290ea`。

全量 **200/200** 道已完成独立复判，**179** 对共同有效、**21** 对无效，均为候选召回 `RuntimeError`。来源后备选配 Recall@5 **16.57%**，同批原生 MemOS OSS **13.41%**，按未舍入分数差 **+3.17** 个百分点（18 胜、149 平、12 负）。新增 **25** 道中 **4** 对共同有效，双方均为 **0.00%**。在同一 **200** 道题上的统一预设另批为 **13.17% 对同批原生 MemOS OSS 15.25%**，两批原生对照正文 **200/200** 一致，判分 **199/200** 一致。该选配继续按自身有效分母结算。回执 `ts-redial-source-fallback-native-continuation.Z8A5vrvC/verified-200.json` SHA-256 为 `d5b92ea5cf20123f6678924bed5edbfa527cb99510e5c206187118c28f7f9b78`。

原运行日志进一步定位 **21** 道无效题为冻结顺序第 **180–200** 题的候选嵌入连接失败。各题在召回阶段记录 `ConnectError`，均无候选生成及有效嵌入收件。该批与 LongMemEval-S 索引故障使用同一辅助模型清单，SHA-256 为 `dd5b35e1ba708788812592d0577262b0b6017b5f84b7041d98cc747b45cb2ea3`。原始 `ts-redial-source-fallback-native200.IKjfrNDE/native.log` SHA-256 为 `2640b88a81ff20d475c6cfd3dc945ab7d1eb0f5b89b69101af438ee0cd7d90b1`。

隔离续跑已核对原 **200** 道题的顺序、**179** 对有效成绩、原生检索与候选装配。私有副本保留 **363** 条来源及其 **363** 条索引记录，逐库核对摘要。续跑准备阶段未复制逐题归档，原有 **179** 份归档在重答完成后用于离线复判。第一次启动因 Python 导入路径优先选中其他 checkout 而退出。第二次启动将冻结 checkout 放在搜索路径首位，已进入 `waiting_for_frozen_auxiliary`。隔离续跑沿用原答题和判分入口，仅尝试第 **180–200** 题。回执 `ts-redial-fallback-embedding-resume-v2.AF7VtXmu/resume-plan.json` SHA-256 为 `da087f4974d4939c8724abd8e513569a7c7725e5e90f9f6b30591dc6da7a996f`。离线重建与原 **200** 题作答协议逐字段一致，全部 **200** 份冻结原生上下文通过预检，仅第 **180–200** 题进入重试集合。复核新增模型调用为 **0**。同目录 `offline-resume-verification.json` SHA-256 为 `741d592cb1746cdbe72e770db9cda23a374eb027c668aacac3df60c825a04f7f`。

同一 **150** 道题中，统一预设 `1437923` 的 Recall@5 为 **11.11%**，落后同批原生 MemOS OSS **3.56** 个百分点。两批原生对照的实际正文和逐题判分均 **150/150** 一致，选配较统一预设高 **5.33** 个百分点。该结果覆盖一份公开开发历史，选配继续按来源格式启用。当前控制器等待冻结序列的 **175** 和 **200** 题节点。目录 `ts-redial-source-fallback-native-continuation.Z8A5vrvC` 中 `verified-150.json` 的 SHA-256 为 `bf7235556d01dfb193b5b16f2e6e8b325e7991cd3aa78bacc8a5b0d826ca92f4`，`snapshot-150.json` 为 `22205a33e26df06baa20e60038de3fbfa434fdb5585049fb35b6e22f8f4a632c`。

与历史章节版 `bff48fc` 对齐这 **150** 道题，候选的实际原生请求 **149/150** 逐字一致。同请求重答出现 **3** 次判分变化（2 升、1 降），唯一请求变化的第 **111** 题两次得分均为 **0**。本轮 Recall@5 **16.44%**，历史章节版 **16.11%**，差 **+0.33** 个百分点，三次同请求重答解释了全部分差。两版的原生 MemOS OSS 请求和判分 **150/150** 一致。此项复核逐项复算此前 **113** 道结果，新增模型调用 **0**。目录 `ts-redial-fallback-exact-cross150.OfzlJVC5` 的 `comparison.json` SHA-256 为 `433b9783fc5138783bd98a8b45d1b6c9102cf72800a289d6398e632a1bed351d`。

另核对五个冻结开发面板共 **9** 份历史、**1,000** 题对应的持久化来源。按实际 TOML 和 TypeScript 筛选器的条件检查来源连接和正文标题边界，逐个核对来源版本与归档清单。ReDial 的 **363/363** 条来源满足至少两个标题起点的结构条件。EventQA 五份历史 **0/671**、FactCon 32K 单跳 **0/9**、262K 单跳 **0/67**、262K 多跳 **0/67**。因此其余四项的来源无法触发这条显式章节规则，后备筛选直接处理原来源集合。该核对只检验当前来源格式的适用范围，生成、嵌入及重排调用均为 **0**。回执 `ts-source-fallback-structural-scope.JPpk0tm1/verified.json` 的 SHA-256 为 `c1f52b2cbe04efacb8a04b262df5aa643f67ebf5f1d67d168790f3e869fd0eb8`。


#### 来源后备选配的共同分母与缺失分数范围

对齐来源后备选配 `56451f3`、统一预设 `1437923` 和历史 BM25 章节选配 `bff48fc` 的全部 **200** 道冻结公开开发题。已逐项核对前 **150、175** 道回执、题序、网关、生成设置、实际请求及判分原件。三个批次在当前候选有分的同一 **179** 道题上复算如下。差值按未舍入的原生 Recall@5 计算。

| TypeScript 配置 | 共同有效 / 计划 | 候选 | 各批同题原生 MemOS OSS | 差值（百分点） |
| --- | ---: | ---: | ---: | ---: |
| 来源后备选配 `56451f3` | 179/200 | 16.57% | 13.41% | +3.17 |
| 统一预设 `1437923` | 179/200 | 11.55% | 13.97% | −2.42 |
| 历史章节选配 `bff48fc` | 179/200 | 16.57% | 13.97% | +2.61 |

来源后备选配相对同题统一预设高 **5.03** 个百分点（17 胜、156 平、6 负），**179/179** 份候选请求发生变化。相对历史章节选配，候选 **178/179** 份请求逐字一致，唯一请求变化题得分相同。同请求重答出现 **5** 次评分变化（3 升、2 降），合计差 **0.00** 个百分点。三个批次的原生对照 **200/200** 份实际请求逐字一致，来源后备选配批次与另外两批各有 **199/200** 道原生对照判分相同。第 **168** 题在来源后备选配的原生对照为 **0**，另外两批的原生对照均为 **1**。

全 **200** 道题有 **200** 份原生对照判分和 **179** 份选配候选判分。第 **180–200** 题的候选在召回时连接失败，未发出作答。令这 **21** 道未知候选分数分别在 Recall@5 允许的 **0–1** 范围内取界。对同批原生对照，差值可在 **+0.08 至 +10.58** 个百分点。原生对照的同请求重答有一次得分变化，改用另两批完整原生归档做敏感性核对，差值范围为 **−0.42 至 +10.08** 个百分点。正式得分仍按原批次的 **179** 对共同有效样本结算，来源后备选配的待复验位置为 **21** 道。

复核新增模型调用 **0**。`ts-redial-fallback-matched-closure.uXFTDlo6/comparison.json` 的 SHA-256 为 `03c243ac09754411635e9d466d033befa9f72c4b643658cf8e4673d0c0daaca5`，独立分数边界复算 `bounds-verified.json` 为 `cf41f5fda70b700a2de313c259f79fe7113e7e4d880ceffc969673fa0d68b3e3`。
