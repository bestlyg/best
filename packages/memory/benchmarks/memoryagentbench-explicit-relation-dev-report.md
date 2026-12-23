# 原文关系形成与多步证据的开发对照

2026 年 12 月 16 日在 14 服务器使用 MemoryAgentBench 的 FactConsolidation 32K 开发面板。单跳和多跳各 100 题，共享同一份 136,565 字符的官方历史。候选通过现有 `ModelFactReviewer` 从完整历史提取主体、关系和对象，原文出处绑定到不可变的来源版本与字符坐标。形成阶段只读取官方数据的可见正文和定位元数据。题面仅在召回阶段使用，参考答案仅用于离线覆盖统计和原生评分。

## 形成和输出上限

在 `3d8ff9b` 上按自然换行划分 35 个连续段，单段最多 4,000 字符。相邻段的拼接逐字等于完整输入。形成使用 `qwen38_27b_junlian_tp4`、温度 0、关闭思考、最多三个并行请求。统一使用一个 `related_to` 谓词，连接两端由原文明示，保留原话用于判断实际关系。SDK 检查主体和对象在唯一的连续引文中有完整词命中。

| 形成尝试 | 段数 | 已发布关系 | 形成错误 | 实耗，秒 |
| --- | ---: | ---: | ---: | ---: |
| 4,096 输出 token 首轮 | 35 | 1,993 | 2 | 337.582 |
| 只重试失败的 2 段，上限仍为 4,096 | 35 | 1,993 | 2 | 39.198 |
| 同样只处理失败的 2 段，将输出上限提高至 8,192 | 35 | 2,102 | 0 | 40.647 |

两段都遇到 `TruncatedJSONError`。每次恢复沿用相同输入和 Schema，另外 33 段核验后原样复用。最终模型提出 2,124 条关系，SDK 接受 2,102 条。新检出用全部保存响应重放，逐条重建相同事实、引文坐标和来源摘要，用时 5.856 秒。

[85d2465](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/85d2465) 把一次长度重试落实到 [OpenAI 兼容适配器](../docs/guides/retrieval.md#区分模型停止和解析失败)。用两份原失败输入验证该选项。4,096 token 均因长度停止，同一请求在 8,192 token 重试后均正常停止，实际发布 46 和 63 条关系。其余 33 段也由保存响应重放。形成和校验共 75.550 秒，新发 4 次模型请求。两次请求中除输出上限外的摘要逐段相同。在 14 的干净检出通过 190 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy。

## 固定控制的证据覆盖与原生答题

控制沿用[已审计的混合召回及片段初选](memoryagentbench-reviewed-support-dev-report.md)，逐题按原生分块和字符区间重建上下文，并检查原始答题请求指纹。候选以题目中的显式实体为起点，按主体或对象精确名称连接事实，最多沿三步取相邻原文。只有至少两步的完整路径可以在剩余位置追加。双方共用 48,000 字符和 10 条证据上限。第一段原型检查发现直接插入关系会挤掉旧片段，所以整份历史形成完成前冻结了保留原交付的追加方案。最终重建的所有旧证据顺序与正文逐题保持相同。

| 面板 | 离线请求 | 交付改变 | 参考文字出现，控制 → 候选 | 总交付字符，控制 → 候选 |
| --- | ---: | ---: | ---: | ---: |
| 多跳 | 100 | 95 | 48 → 57 | 60,629 → 106,609 |
| 单跳 | 100 | 93 | 99 → 100 | 19,209 → 62,943 |

参考文字出现按 Unicode 和词边界匹配，只检验文字覆盖。相同实体的两条陈述可能使用不同关系，原文齐全也可能提供互相冲突的线索。

用固定种子 `2026-W51-explicit-relations` 各取 5 道开发题，两侧按原生模板、相同模型和 10 token 输出上限分别作答。多跳 **2/5 → 1/5**，单跳 **5/5 → 4/5**，两类各 0 胜 1 负。实际模型请求 21 次，包括一次重试，墙钟 123.831 秒。10 题全部共同有效，20 次输入和判分独立复算一致。覆盖增加没有在这次原生答题中产生收益，关系路径的追加策略留在开发回执。两项共享同一历史，本轮没有提供独立留出或公开 SOTA 的证据。

## 只保留一条经复核的关系路径

14 上使用 `7a29b8f` 和同一批形成结果。只改变追加策略。模型收到题面、原交付和已有候选原文路径，最多选一条能够补充相关关系的完整路径，也可以弃选。未传入参考答案、原判分或任务类别。原证据、答题提示、模型、预算和判分沿用前轮。单跳、多跳各复验此前 5 题，并用固定轮换值 `2026-W51-relation-path-review` 各另取 5 道开发题。

| 开发题 | 共同有效 | 原交付 | 追加全部候选路径 | 追加经复核的单条路径 |
| --- | ---: | ---: | ---: | ---: |
| 复用的多跳题 | 5/5 | 2 | 1 | 2 |
| 复用的单跳题 | 5/5 | 5 | 4 | 5 |
| 新取的多跳题 | 5/5 | 3 | 未在这轮执行 | 2 |
| 新取的单跳题 | 5/5 | 4 | 未在这轮执行 | 4 |

20 次复核选择 4 条，弃选 16 次，共 30 次新答题调用。原件回读复算 50 份交付、请求和判分，包括 20 份核对摘要后复用的旧响应。原生工作进程墙钟 4.597 秒，不含加载官方历史与最后的离线审计。10 道新取题合计 0 胜、1 负、9 平。新出现的错答发生在实际追加了原文的多跳题。所有对照的参考文字命中数在复核前后相同。单纯放宽证据池或用模型筛一条共用实体的路径，尚无原生答题收益，保持研究状态。

在 14 上重算。输出首两行是官方数据加载日志，最后一个 JSON 对象包含汇总。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/relation-path-review-TEkw5bhT"
OLD="$B/receipts/explicit-relation-memory-P19VthzK"
cd "$D/checkout"
export PYTHONPATH="$D:src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/venv/bin/python" -P "$D/gate.py" "$B" "$OLD" "$D/native.json" audit | cmp - "$D/audit.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `$D/gate.py` | `0eeb9e4373bf8f567404fee2cbf0071cadde1c4ea3c20b1c62121b546c41ada0` |
| `$D/native.json` | `2eadf2070d0d482c8ffd7ca126a12e57b01c82f7e5ff026418aaac23bf646b46` |
| `$D/audit.json` | `f78c8fe224a5f52cc00e05f5509829d264ad7d49d71a6b6050e31e3d19a65e25` |

## 保留原文谓词后按查询关系选路

14 上在 `95ac6a5` 的独立检出中，用 `quote_predicate=True` 重新形成同一份完整开发历史。35 段在 371.870 秒内完成，得到 2,220 条提案，SDK 发布 2,211 条可定位的原文关系。原件逐条复算用时 6.815 秒。按规范化文本去重后有 117 种关系短语。稳定结构化接口可按原文谓词和方向查询；下述实验仍允许从实体两端发现候选边，用问题里的关系顺序排序，并附上原文供答题模型核对。

各面板的 100 道题均执行一次只读题面的规划。模型逐字指出从哪个实体开始，再列出依次需要找的关系，不会接触标准答案、原文图谱、已选证据或任何原生判分。模型是 `qwen38_27b_junlian_tp4`，输出上限 512 token，关闭思考。130.676 秒内，多跳 98/100、单跳 99/100 产生有效计划，另外 3 题沿用原交付。实际路径按原文谓词和规划步骤的 E5 相似度逐跳搜索，只允许在余量内追加一条完整路径。保持原有证据、渲染顺序和 48,000 字符及 10 条的上限。参考文字仅用于事后覆盖统计。

| 开发面板 | 发生追加 | 完整路径中含多步的题 | 参考文字出现，原交付 → 路径 | 累计交付字符 |
| --- | ---: | ---: | ---: | ---: |
| 多跳 | 59/100 | 59 | 48 → 58 | 60,629 → 70,009 |
| 单跳 | 14/100 | 2 | 99 → 99 | 19,209 → 20,212 |

200 题的路径与覆盖复算共 11.595 秒。旧原文逐题保持，多跳新增 10 处参考文字命中，字符总量增加约 15.5%。候选路径同时改了形成字段和检索机制，因此这些差异不能单独归因于谓词抽取或规划。

另从未用于前两轮小样本的开发题里各轮换 5 题。原生答题多跳双方均 **1/5**，单跳均 **5/5**。3 对交付变化，其余 7 对相同请求共用同一次模型响应。13 次回答请求用时 2.071 秒，20 份交付与判分逐条复核一致。两个面板继续共享同一份历史。

在 14 复算已保存的路径和小样本。会重读原生数据、规划回执和事实坐标，并在本机执行 E5 编码。命令不请求模型或读取密钥。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/quoted-predicate-formation-i3GqLGrc"
O=$(mktemp -d "$B/receipts/quoted-predicate-recheck-XXXXXXXX")
cd "$D/checkout"
export PYTHONPATH="$D:src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
V="$B/venv/bin/python"
"$V" -P "$D/walk.py" "$B" "$D" "$O/walk.json"
cmp "$O/walk.json" "$D/walk.json"
"$V" -P "$D/native.py" "$B" "$D" "$D/native.json" audit | cmp - "$D/native-audit.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `$D/full.json` | `be436b7e01006610f9f2e29527a6885a99cacd7009106541f0071935c83b978d` |
| `$D/replay.json` | `78d640ca4e7612ba6cc0c50092b24731e7cacc1fcd09c08b628731861b2a802c` |
| `$D/plans.json` | `00adebe80a524da981a66eb840fa0e9fb96f7f0708eca1abe9ad3ecfea8ee282` |
| `$D/walk.json` | `2f29c717d96ff2ede1c1090a8473834dcaccead73c8f578ec8ef1d637a69e2f6` |
| `$D/native.json` | `ee315841e55fbf471dee548eb22f19f772a2288a747138d7c4e25623f5eaebe7` |
| `$D/native-audit.json` | `f8bf562a246665d14d39d319397872ff7bcb5951d682b747b5947350fe24d6be` |
| `$D/tests.log` | `adce0f9ebfadb33d9a5bf6b5b63bbe37d75186db0f4d2021531241ab5e23940d` |

该提交在 14 的干净检出通过 191 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy。

### 扩大到每组 100 道原生开发题

固定上述形成结果、关系规划、E5、路径、原交付和原生判分。逐题保留小样本的已验证响应，按前缀顺序补齐每组官方 100 道开发题。两组各有 50 题由候选先答。完全相同的原生输入只调用一次，两臂共用其真实响应。扩跑新发 262 次答题请求，含自动重试，耗时 126.967 秒。14 上独立重建 400 份输入并复算全部 400 个原生判分，两个面板各 100 个共同有效配对。

| 官方开发面板 | 有效 | 原交付 | 追加按计划选出的路径 | 候选独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 多跳 32K | 100/100 | 30 | 35 | 8 / 3 |
| 单跳 32K | 100/100 | 97 | 97 | 0 / 0 |

多跳的 59 道实际改变交付题中，答对数从 15 升到 20。新增参考文字的 10 题里有 8 道候选独胜、2 道判分持平。候选独负的 3 道题在两侧的原文里都已经出现参考文字。单跳的 14 道实际改变交付题保持 13/14。这组多跳的双侧精确 McNemar p = 0.2266，所有题共用一份完整历史。把它记录为开发增益，下一阶段需冻结策略并使用不同历史验证。

扩跑复核使用上段环境和检出，执行 `"$V" -P "$D/audit-100.py" "$B" "$D" "$D/native-100.json"`。已保存的扩跑耗时属于同环境本轮测量。运行器 `native-100.py` 验证小样本摘要后才复用前五对，其余从相同的官方问题和控制上下文重新作答。

| 14 上的扩跑原件 | SHA-256 |
| --- | --- |
| `$D/native-100.json` | `01a93adbbd41f9c717069a736a06636b3ebdaad67c30a8b44a90e22a7f479221` |
| `$D/native-100-audit.json` | `e33a780948090994b6ff367be554473b00a5d2f2c759cc19d4dc02f1c347fb49` |
| `$D/native-100.py` | `768cfeb7faaadb94856d182030e7130ecda07c71ee5155f82aa673976221e2e5` |
| `$D/audit-100.py` | `991ac8f7e2a5147ba568b6518be5e84e2a3730b8bff3cdea47aff5e646449d0c` |
| `$D/arrange.py` | `d1cfcda2b667e73a5e31f592015c8a3baad8d9c462cead7fe59dfaf4583c580b` |
| `$D/discordant-paths.json` | `6751da10df4eb1b3460b734ef56d619fb623331561847b11fac112ee189c9f47` |

### 64K 公开迁移与历史接触范围

14 上根据同一官方数据快照的原始历史、题面和已有原生回执核对八种 FactCon 配置。单跳与多跳在每种长度上共用一份完整历史，官方一共四份。四个历史摘要都能匹配到曾执行的 100 道题。64K 原文与 32K 互不完整包含，多跳 64K 与 32K 开发问题有 3 道在归一化后文字相同。64K 保留全部 100 道原生问题，后续结果按已接触的跨长度公开复测报告。只读审计没有请求模型，也没有读取参考答案列。[历史审计脚本](audit_factcon_history_exposure.py)

| 历史长度 | 完整历史对应的既有记录 | 多跳和 32K 开发题的同文本数 |
| --- | --- | ---: |
| 6K | [跨长度验证](memoryagentbench-factcon-6k-transfer-report.md) | 14 |
| 32K | [开发对照](memoryagentbench-reviewed-support-dev-report.md) | 100 |
| 64K | [窗口重排试验](memoryagentbench-factcon-mh64k-windowed-holdout-v1-report.md) | 3 |
| 262K | [扩大候选池试验](memoryagentbench-factcon-session-compose-transfer-report.md#多跳-262k-扩大候选池) | 1 |

64K 运行目录为 `$B/receipts/quoted-predicate-public-64k-WMWrO2S6`。迁移前固定原文谓词形成模型、问题关系规划、E5 打分、搜索宽度、路径字符上限、原生评分和同题比较。对照侧用部署在 14 的原实验版本 `e5e09b9` 重建 `hybrid-expanded-compose` 和官方 BM25。候选保留同题 `hybrid-expanded-compose` 的原始上下文和顺序，只在余量中追加一条完整路径。模型、形成和答题均为原冻结 Qwen，同一原生模板保留 10 token 回答上限。历史接触核对是独立的证据步骤，不参与路径选择或评分。核对命令如下。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/factcon-history-exposure-XNFCQqnp"
cd "$A/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
R="$B/receipts/memoryagentbench-factcon"
"$B/venv/bin/python" -P benchmarks/audit_factcon_history_exposure.py \
  --dataset "$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet" \
  --receipt "$R-mh6k-bm25-planned-spans-holdout-v1-retry.json" \
  --receipt "$R-mh32k-reviewed-dev-v1.json" \
  --receipt "$R-mh64k-windowed-holdout-v1.json" \
  --receipt "$R-mh262k-expanded-transfer-v1.json" | cmp - "$A/exposure.json"
```

`$A/exposure.json` 的 SHA-256 为 `8bddb1fe3b403b83137679e693e0f2bc4f77bff0db7a41181903df5821c456ba`。将 64K 回执中一条记录的历史标识替换后，复核器拒绝了该回执。

### 64K 原生迁移结果

2026 年 12 月 16 日，14 服务器完成 **100/100** 个共同有效配对。原生混合召回答对 **27/100**，追加按计划选出的路径答对 **26/100**，3 胜 4 负。相同历史上的原生 BM25 为 **2/100**。BM25 和混合召回的另一次同步对照也为 2/100 与 27/100。实际改变交付的 60 道题里，答对数从 10 变为 9。其余 40 道采用同一原生输入与真实答复。配对检查的双侧精确 McNemar p = 1.0，每组仅有一份完整历史。

| 观察量 | 原交付 | 追加按计划选出的路径 |
| --- | ---: | ---: |
| 连续原文出现参考文字 | 43/100 | 47/100 |
| 实际交付字符合计 | 55,336 | 64,431 |
| 答对 | 27/100 | 26/100 |

4 道新增参考文字的题中，候选独胜 3 道。4 道候选独负题里，3 道两侧已包含参考文字，另 1 道两侧均无参考文字的连续字面匹配。这里的文字命中只是事后诊断。相对 32K 的开发结果，64K 仍增加了可见原文，答题增益没有迁移。路径追加继续保留为研究配置。

69 个连续段完整形成，得到 4,515 条提案，发布 4,453 条可定位关系，形成用时 785.437 秒。19.135 秒的保存响应回放逐条重建关系和出处。100 条题面规划均有效，用时 19.205 秒，无原文、答案或评分输入候选规划。路径筛选与预算复算用时 10.768 秒。原生答题共 164 次实际 API 请求，包含重试，双臂比较墙钟 206.575 秒。冻结 BM25 对照与混合召回另复算 200 个原生输入及判分。候选比较独立复算了另 200 个输入及判分，首答顺序按固定题单等分。此次是不同完整历史的公开迁移复测。

在 14 上使用归档检出重放。下面的命令用冻结原件重建整个证据交付和原生评分，不请求生成模型。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/quoted-predicate-public-64k-WMWrO2S6"
cd "$D/checkout"
export PYTHONPATH="$D:src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/venv/bin/python" -P "$D/native.py" "$B" "$D" audit | cmp - "$D/native-audit.json"
```

| 14 上的 64K 原件 | SHA-256 |
| --- | --- |
| `$D/full.json` | `dba503dfcec7359477c1d7f6c8fc54bb810ab9ec70ff6e7ee418d0e51399e0c6` |
| `$D/formation-replay.json` | `eae029943ca6f111300db22b4646c083801607e8e6bf4cc4bbb8c9bc9f49db98` |
| `$D/plans.json` | `25129fc1a2907ddc78995b95cc122249c365c5ecfeea2d97f3f88316f21c51d7` |
| `$D/walk.json` | `fa8e8f48fc7c9f7fefbf62957850bd5f95ccb05fc1ca9e3948c0d90f241b1673` |
| `$D/control.json` | `982b151885fb644cb1e68a67d8ff60ff1792c77381b010f3437e45c4cfc50119` |
| `$D/control-audit.json` | `1e666e8cbf5e8435652bed6922c73ee283ea177c76630e7b47de0b06be58c23b` |
| `$D/native.json` | `7ac55bb66bfa9a52400d4ea422de6e684aca58eec02c3ce7c782ea1b1851f324` |
| `$D/native-audit.json` | `23bf7ae4a66c6ddf4820eaaff9aaa5828d8b96ee7a1c629b9330fee92a01d85e` |
| `$D/discordant-paths.json` | `f0a3767844c3a18e22c5b6573f6ce850dc37336f578abafe64cf5bd784d91c1b` |

### 64K 同证据位置消融

2026 年 12 月 17 日，14 上用同一份已接触的官方历史及原生 100 题对比把已选原文路径放在证据末尾和开头。双臂使用同一份路径、基础证据、块标签、字符数、原生答题模板、同一 Qwen 配置和 10 token 生成上限。按同一规则冻结题单并交替先答的一侧。60 道题的输入发生顺序变化并重新调用双臂，另外 40 道题的双臂输入逐字相同，复用已验明完整对话输入与评分的既有真实回复。

| 范围 | 共同有效 | 路径在末尾 | 路径在开头 | 开头独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部原生题 | 100/100 | 26 | 25 | 0 / 1 |
| 实际改变块顺序 | 60/60 | 9 | 8 | 0 / 1 |

配对双侧精确 McNemar p = 1.0。答题阶段用时 226.161 秒，含重试共 123 次新答题调用，另复用 80 个不变输入臂。只读复算逐一重建 200 个上下文和 200 个原生判分。当前证据支持继续把路径交付及位置选择留在研究配置。这里是一份公开已接触历史上的单因素对照。

在 14 上复算，记录的 SDK 检出为 `9ee5e4743077d0abb2a48d499572043083b6133b`。下列命令将新审计写到临时目录，原件供只读比较。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts"
F="$R/quoted-predicate-public-64k-WMWrO2S6"
D="$R/factcon-64k-path-position-resume-zSreMQfb"
A=$(mktemp -d "$R/factcon-position-recheck-XXXXXXXX")
ln -s "$D/paired.json" "$A/paired.json"
cd "$F/checkout"
export PYTHONPATH="$F:src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/venv/bin/python" -P "$D/run.py" "$B" "$F" "$A" audit
cmp "$D/audit.json" "$A/audit.json"
```

| 14 上的位置消融原件 | SHA-256 |
| --- | --- |
| `$D/run.py` | `c0204c2bd5e70dd398f2de8ffabfa450f419d52c617a37a638063f2fa3bb3158` |
| `$D/paired.json` | `a7d887d79eeacbe32182b9bd0f295bccb51e92cb8e270d17d5f83c6235a32604` |
| `$D/audit.json` | `969278ef539154378230c119a5043793ca654479050dc831e04c24cc98fdc517` |

## 14 服务器复算

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/explicit-relation-memory-P19VthzK"
O=$(mktemp -d "$B/receipts/relation-recheck-XXXXXXXX")
cd "$D/checkout"
export PYTHONPATH="$D:src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
V="$B/venv/bin/python"
"$V" -P "$D/retry.py" "$B" "$O/formation.json" 0 "$D/recovered-capacity.json"
"$V" -P "$D/compare.py" "$B" "$D/recovered-capacity.json" "$O/offline.json" offline
"$V" -P "$D/audit-native.py" "$B" "$D/recovered-capacity.json" "$O/native-audit.json" "$D/native-5.json"
cmp "$O/offline.json" "$D/offline.json"
cmp "$O/native-audit.json" "$D/native-5-audit.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `$D/full.json` | `e0a5ec20ab8d120d4a656fe7e7eec18219e485aa6bb86250742757df4b5705de` |
| `$D/recovered.json` | `29fdc257adea9a6b115efc5e40d96dfbd31762d5415faeeb057a754700219a6f` |
| `$D/recovered-capacity.json` | `00a5f4150e3a4b3290a839d73d6816d055532ec689811cb9d27124499541b304` |
| `$D/formation-audit.json` | `fffc7343e4211823094fbf987c4429e59db62e69bab510e4e14376b2bf57ca6a` |
| `$D/compare.py` | `b32e1ba4fef0add97ccf2851999896c4f313ecf7ad49c6c7b3ca6f7b3c80620f` |
| `$D/offline.json` | `ac9e4174f958d7c64328b87b05e307f1eebbeeb0152c68afb3ca2cf38059f2ab` |
| `$D/native-5.json` | `bc7166152821441f17c2935f5c52d546f746e503aa0c81605c3c72157b1bcd0e` |
| `$D/native-5-audit.json` | `5ec0e64b7c761d454a823de611b35cc3b6b6bf025bf8f5180cb0edaa6b48f01b` |
| `structured-output-retry-DKHecI2E/recovery-by-adapter.json` | `632ea5acc0da02985dc23a076aafe12a0f930c843ead6e94602f8436fc930487` |
| `structured-output-retry-DKHecI2E/tests.log` | `e21aa797ad7542b9f2c76f160eadd852e27caa5c08bbd349d9b317131b7805a2` |
