# BestMemory 产品基线 v1

本页保留 v1 已启动面板的原始协议。日常改动使用[默认 L3 的分级评估入口](evaluation-tiers.md)，无需重启大面板。

首个统一版本为 [bcaa263](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/bcaa2631053753a65fa39a0b72c787f57ff56cb6)，评估于 2026-12-13 在 14 服务器启动。SDK 使用 [BestMemory.recommended](../docs/guides/assembly.md#如何选择配置)。[产品面板](product-v1.json)登记启动时的协议摘要，[原生复核后汇总](product_report.py)只读取已登记版本。各研究方法的结果见[研究记录](research-archive.md)，公开成绩的出处见[对照快照](sota-reference.md)。

## 产品能力榜

表中的公开参照取仓库已有快照，不代表今天的实时榜单。答题模型、裁判、题集、长度或计分单位不一致时不计算公开差距。各行是独立任务，没有跨榜汇总分。首轮选用已公开、已开发或已复用的数据，尚无新的独立留出结论。[历史重合审计](evaluation-tiers.md#历史样本重合审计)已确认 LoCoMo 不同分发的会话相同，PersonaMem-v2 官方全量也包含历史开发用户。

| 任务和面板 | 同环境对照 | 推荐版与配对差距 | 公开参照和可比性 |
| --- | --- | --- | --- |
| MemoryAgentBench EventQA 64K，120 问，3 份历史 | 原生 BM25 119/120 | **118/120**，−0.83 个百分点 | 快照的 82.6% 为完整长度，不能对 64K 作差 |
| LoCoMo，120 问，8 份历史 | cachly 发布上下文 104/114 | **101/114**，−2.63 个百分点 | 90.71% 来自全量 1540 问和不同模型。仅复用上下文，无法比较线上检索耗时 |
| LongMemEval-S，120 问，120 份历史 | 全文检索 104/119 | **108/119**，+3.36 个百分点 | 仅作内部对照。Maasv 91.20% 来自 500 问，1 条原始上下文超过共同预算。详见[分组复核](#longmemeval-s-同环境内部对照) |
| PersonaMem-v2 官方 val，120 问，77 位用户 | 官方全历史 51/119 | **58/119**，+5.88 个百分点 | [OmniMemEval 重现表](sota-reference.md#personamem-v2-公开检索归档) MemOS 40.58% 来自 5,000 题，划分、选项协议与模型不同 |
| AgentMemoryBench DBBench，151 题 | 原生 SkillNudge 109/148 | **111/148**，+1.35 个百分点 | 开发面板按表分组，在线记忆跨题累积，不能把每题视为独立试验 |
| MemoryArena Travel，20 组，145 位旅行者 | 官方 long_context PS 30/145 | [**PS 28/145**](#memoryarena-旅行开发复核)，−1.38 个百分点，SPS 低 10.87 个百分点 | 本轮覆盖[18 份起始行程](evaluation-tiers.md#旅行组和起始行程的重合)，官方共 45 份。论文表 3 的 PS 0.06 使用其他模型 |
| AgentMemoryBench 常规 Shell OS，150 题 | 原生 SkillNudge 134/148 | **127/148**，−4.73 个百分点 | 单一在线序列，限制独立性 |
| AgentMemoryBench ALFWorld，120 局，74 个场景 | 原生 SkillNudge 91/120 | **80/120**，−9.17 个百分点 | 场景复用，仅限开发对照 |
| MemoryArena 数学与物理，30 篇论文，217 个会话 | 官方 long_context PS 0.34000 | [**PS 0.30857**](#memoryarena-数学与物理开发复核)，−0.03144，SR 6/30 对 8/30 | 快照 PS 分别为 0.39 与 0.70，任务子集和模型不同 |
| MemoryArena WebShop，90 组，3 个商品类别 | 官方 long_context PS 0.28685 | **PS 0.27523**，−0.01162，两侧 SR 均为 0 | 快照 PS 0.79 使用 Claude Sonnet 4.5 长上下文 |
| MemoryArena 渐进式搜索，110 组 | 官方 BM25 | [35/110 组有效，未达验收门槛](#渐进搜索未通过验收) | v1 两侧使用[旧答案提取规则](omni-protocol.md#渐进搜索原生答案与上下文上限)，仅作历史对照。快照 SR 0.28、PS 0.21 来自不同方法 |
| MemoryAgentBench FactCon 单跳 262K，100 问 | 原生 BM25 41/100 | **41/100**，持平 | 快照 78% 使用 GPT-5-mini 长上下文 |
| MemoryAgentBench FactCon 多跳 262K，100 问 | 原生 BM25 1/100 | **1/100**，持平 | 快照 28% 使用 GPT-5-mini 长上下文 |
| MemoryAgentBench ReDial，200 问，1 份历史 | 原生 BM25 15.58% | **13.00%**，−2.58 个百分点 | Recall@5 18.3% 使用 Claude 3.7 Sonnet |
| MemoryAgentBench InfBench，100 问，99 份历史 | 原生 BM25 F1 9.34% | [**F1 9.22%**](#infbench-摘要全量复验)，−0.12 个百分点 | 公开 F1 56.3% 使用 GPT-5-mini 长上下文，模型不同 |
| MemoryAgentBench EventQA 完整长度，500 问，5 份历史 | 原生 BM25 413/500 | **409/500**，−0.80 个百分点 | 快照 82.6% 使用 GPT-4.1-mini 长上下文，恰与这轮 BM25 同分，模型和方法不同 |

### EventQA 首轮实测

两边均为 120 次答案调用。原生字符串匹配无需模型判分，推荐版形成和召回均无 LLM 调用。120 对同时有效，无失败和补跑。原生工具复核了 240 个判分、120 次 BM25 召回和 120 次 SDK 召回。推荐版独赢 0、独输 1，双侧精确 McNemar p = 1。按三份完整历史（42、42、36 问）进行 10,000 次成组有放回抽样，逐题准确率差的描述性 95% 区间为 [−2.38, 0.00] 个百分点。组太少，无法支持稳定优劣结论。

| 方案 | 同题准确率 | 召回 p50 | 召回 p95 |
| --- | ---: | ---: | ---: |
| BM25 | 99.17% | 4.06 ms | 6.38 ms |
| recommended | 98.33% | 145.46 ms | 215.97 ms |

原始回执 SHA-256 为 `6b619c765de451e2f1b1312d3c330e2c8b674c736ea06a11dd62c4b3bf3c965d`，原生审计为 `bbe68520e02676234fdcc64fdffb7fa52fc9b1ac6926ee7e1f93bf582a80af6e`。协议指纹见清单。原始轨迹、私有服务地址和访问凭据不进入公开报告。

### EventQA 完整长度公开复验

500 对全部有效，无整对补跑。复算 1,000 个原生判分，重建 500 次 BM25 和 500 次 SDK 检索。推荐版 81.80%，BM25 82.60%，推荐版独赢 40、独输 44。逐题双侧精确 McNemar p = 0.744。按五份历史有放回抽样 10,000 次，准确率差的描述性 95% 区间为 [−4.00, +2.00] 个百分点。

五份历史各有 100 问。按回执首次出现顺序，推荐版与 BM25 的正确数差为 +1、−3、−6、+4、0。均值掩盖了历史之间的差异。整套公开数据曾用于研究，不能与 64K 结果合并，也不计为独立留出验证。

| 方案 | 正确数 | 召回 p50 / p95（毫秒） | 答题尝试（含请求重试） |
| --- | ---: | ---: | ---: |
| BM25 | 413 | 18.91 / 52.60 | 507 |
| recommended | 409 | 781.43 / 1,455.89 | 503 |

原生判分、形成与召回均无模型调用。14 上的 `product-v1-eventqa-full-dev.json` SHA-256 为 `24f0798027aca9a2da6d6f4bd528612499e2affcdb4ec82a06e3663d4edf852a`，`-audit.json` 为 `670c2065106c85e49c0728ddf9a6246976aedb3ae05194c563ecee370c7b41e2`。

### FactCon 262K 公开全量复验

两组各 100 对有效，均无无效题和整对补跑。每组均复核 200 个原生判分、100 次 BM25 召回及 100 次 SDK 召回。两组源文档摘要相同，合起来只覆盖一份独立材料，无法估计跨文档的成组置信区间。单跳两边各独赢 20 题，多跳各独赢 1 题。两组的逐题精确 McNemar p 均为 1，只描述这一份材料上的分歧。多跳两臂都只答对一题，持平不能说明多跳能力达标。

| 任务 | 方案 | 正确数 | 召回 p50 / p95（毫秒） | 答题尝试 |
| --- | --- | ---: | ---: | ---: |
| 单跳 | BM25 | 41 | 0.72 / 1.50 | 100 |
| 单跳 | recommended | 41 | 240.66 / 402.65 | 101 |
| 多跳 | BM25 | 1 | 2.11 / 3.78 | 101 |
| 多跳 | recommended | 1 | 332.13 / 465.26 | 100 |

答题尝试包含单臂请求重试，原生字符串判分、记忆形成与检索均无大语言模型调用。召回耗时测自 14 的并发负载，未计建索引和生成。原件位于 14 的 `$B/receipts/product-v1-<面板>-dev`，依次追加 `.json`、`-audit.json` 和 `-report.json`。两组的 SHA-256 如下。

| 面板 | 原始回执 | 原生复核 |
| --- | --- | --- |
| factcon-sh262k | `3e5b547f975fc81048e1190a468718855dd7c729f68e0ded4c523b646e76979a` | `d37bc11a4b4a4cc05692acfa134d5a3501edf7e2cab31467fb37daab49e91ebf` |
| factcon-mh262k | `e75ae41196a352719cf7d0dad45136003d4b9eb9a7be45f23425d70a19e5c7ea` | `1d62958379802f7b2805774f4ce0e73f1dc7c0b00559568a6df621170945a7c0` |

### 哪些错误与证据交付有关

在原生判分和两侧的检索回放完成后，用 [6c52b78](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/6c52b78f7eaf1a3c74bccc304dde3721167831f2) 的离线工具检查原文。对官方参考文本、原始问题和每段已交付的连续区间使用官方归一化函数。各段单独做子串匹配，禁止把两段的首尾拼在一起匹配。这里没有新增答题、模型判分或召回调用。四份结果的 820 行与原审计逐行相同，重复核对了 1,640 份判分，跨长度的题目不作独立样本合并。

**EventQA 不适用字面覆盖。** 64K 的 120 题和完整长度的 500 题，全部在问题中就能找到至少一个参考文本。原文分块能匹配的分别只有 1 题和 4 题。不能据此认定检索遗漏了其余题目的证据，也不能用这个数优化选材。

**FactCon 可分开观察遗漏和交付后错误。** 两组各 100 题，参考文本均在历史中出现，均未出现在问题中。下表只看字面现象。多跳还需要连接多条事实，命中一个字符串不能证明完整推理链已交付，也不能将命中后答错直接归因于回答模型。

| 面板 | 方法 | 已交付 / 100 | 已交付仍答错 | 未交付且答错 | 仅本侧交付 / 其中独赢 |
| --- | --- | ---: | ---: | ---: | ---: |
| 单跳 | BM25 | 79 | 38 | 21 | 11 / 9 |
| 单跳 | recommended | 79 | 38 | 21 | 11 / 7 |
| 多跳 | BM25 | 38 | 37 | 62 | 7 / 0 |
| 多跳 | recommended | 38 | 37 | 62 | 7 / 0 |

两侧覆盖总数相同，具体交付的题目有所不同。后续固定选材再调整顺序，只能检验同一组证据的呈现效果。它无法找回缺少的原文区间。是否需要进一步改变选材，须结合其他任务上的错误和独立验证判断。

在 14 上从下文的 `RUN` 检出执行原复核命令。沿用每个面板的 `P`、`U`、`C`、`D` 与已完成的 `R`，切换到诊断脚本并另写输出。只以离线报告统计参考文本，完整检索验证仍使用原始 `-audit.json`。

```bash
cd "$RUN"
DIAG="$B/checkouts/evolution-6c52b78f7e/benchmarks/merge_memoryagentbench_shards.py"
"$V" -P "$DIAG" --panel "$P" --split dev --receipt "$R.json" \
  --regrade "$U" "$C" "$D" --reference-coverage --output "$R-reference-v2.json"
```

| 14 上的文件 `product-v1-<面板>-dev-reference-v2.json` | SHA-256 |
| --- | --- |
| eventqa | `00a16bd51bce4883362a6f1c3bc1845efafa7b0f556f6d80cbccd2c48beb1cb4` |
| eventqa-full | `57e716cd311bdb6daf8447aa4f4d66ccbdc21c024696b9b1065110cc2c98e3e7` |
| factcon-sh262k | `895805cc689bc4cda0eb035dc2b170f3ce6f4e8c23bde3bf708c7d44addb33dc` |
| factcon-mh262k | `44c9ce29bf414214d0b165491fb016d3d8efc82eeb9c947274b66c4354e58cb4` |

### 对话与在线任务复核

以下为 `bcaa263` 产品版，和 [Quick](evaluation-tiers.md) 分开统计。每一行都已从冻结的运行回执与原生审计重新生成报告。召回时间只计推荐版，参考上下文回放和在线技能基线未提供同口径检索计时。调用列为可记录的答题和判分尝试，包含请求重试，不包括 SkillNudge 的技能整理。没有整对补跑。

| 面板 | 有效 / 尝试 | 推荐版 / 对照正确数 | 独赢 / 独输 | 有效组 | 95% 成组差值区间（百分点） | 召回 p50 / p95（毫秒） | 调用（推荐版 / 对照） |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| PersonaMem-v2 val | 119 / 120 | 58 / 51 | 18 / 11 | 77 位用户 | [−1.75, +13.60] | 147.47 / 346.84 | 124 / 124 |
| LoCoMo | 114 / 120 | 101 / 104 | 2 / 5 | 8 份历史 | [−8.47, +2.73] | 248.65 / 520.05 | 249 / 245 |
| DBBench | 148 / 151 | 111 / 109 | 7 / 5 | 128 张表 | [−3.38, +6.00] | 299.73 / 972.47 | 590 / 703 |
| ALFWorld | 120 / 120 | 80 / 91 | 6 / 17 | 74 个场景 | [−16.79, −1.03] | 878.92 / 1,754.91 | 1,588 / 1,448 |
| 常规 Shell OS | 148 / 150 | 127 / 134 | 1 / 8 | 1 条在线序列 | 无独立组可估计 | 250.95 / 995.62 | 503 / 647 |

- PersonaMem-v2 复核 239 个判分，1 对无效。固定子集按 77 位用户重抽，差值区间包含零。该结果只属于验证集，和另行准备的 5,000 题官方 benchmark 分开。v1 的 E5 内存缓存跨用户共享，复核确认[用户顺序可能影响交付](evaluation-tiers.md#独立历史的编码隔离)。旧回执无法逐题还原实际发送的顺序和区间。此轮 120 题全部由候选先答，无法排除固定先后对服务负载的影响。这里保留原始判分，后续隔离版须按[均衡顺序](evaluation-tiers.md#复核-persona-判分与调用顺序)另测。
- LoCoMo 在全部判分结束后才核对标注消息。114 题中 101 题命中至少一条，89 题命中全部。推荐版的 13 个错误中，8 题已覆盖全部标注消息，5 题至少缺一条。消息 ID 命中不保证完整事实进入上下文，也不能据此把错误全部归因于召回或生成。`product-v1-locomo-dev-coverage.json` SHA-256 为 `a69ed85266d3fb6eeb3ccab10535cf168f190278970b92edb186af844a395a21`。
- [按区间重建的复核](omni_evidence_diagnostics.py)保留 SDK 实际交付顺序。114 题中有一题的标注无法在原始历史解析，单列且该题答对。其余 113 题共 164 条标注，131 条完整交付、33 条缺失，没有仅交付部分区间的标注。89 题交付了全部标注原文，其中 5 题有至少两条标注来自同一会话。只有 2 题的这些标注出现倒序，两题均答对。未发现这批错误由同会话标注消息相互倒序直接造成的证据。其他未标注上下文如何影响回答仍需通过固定选材的单因素比较验证。
- 在 14 的 `60e651d` 检出用 `"$V" benchmarks/omni_evidence_diagnostics.py --receipt "$B/receipts/product-v1-locomo-dev.json" --dataset "$B/upstream/OmniMemEval-ff13e4a5/data/locomo/locomo10.json" --message-panels "$B/receipts/omni-locomo-panels-v1.json"` 可重算。原件 `product-v1-locomo-dev-delivery-v2.json` 的 SHA-256 为 `044f2d2abef957c53bddd3c989f5865027f6a24a8f4e43a8ab4a8b4530ed260a`。
- LoCoMo 按官方评测重建 240 份上下文，核对 233 次有效判分。6 对未共同有效，涉及超时、回答长度和响应校验。这里比较的是同题回答和判分，cachly 复用公开上下文。
- DBBench 重放 299 条可判分轨迹、1,248 个动作，另按先后顺序重建 151 次 SDK 注入。三条未判分轨迹不进入有效分母。表之间共享在线记忆，区间仅作描述。
- ALFWorld 所有 120 局均完成原生环境动作回放，并按历史重新核验了 120 次 SDK 首轮记忆交付。推荐版比 SkillNudge 少成功 11 局。跨场景在线状态限制独立性，区间仅供描述。两个有状态环境的任务结果都需要在验证集上关注。
- 常规 Shell OS 核对原生记录和 150 次 SDK 注入，未重新执行保存的命令。2 对无共同有效判分。只有一条共享状态序列，不按 148 次独立试验解释。当前落后 7 题，是需要后续跨任务验证的风险。

| 原件前缀（`$B/receipts/product-v1-<面板>-dev`） | 回执 .json SHA-256 | 复核 -audit.json SHA-256 |
| --- | --- | --- |
| persona | `a5568f3012c458758d5aba59c0e9eb945b1781229fbd3711ff7480356610d340` | `612369d48353f356c738b0ef175cddc385bb1289901eb5ec0924dd8096b1d365` |
| locomo | `5c544258cd9100ad6c717618bc8154c5097e24689f9b6a0e5bc2ca21970bf82c` | `8efa74a55d2037dd82230923e041c1b6618cedd4af3c0a60335d151ea347ded3` |
| db | `d8af5980a9b2354ad8cbfd76dbefbf596feba95a10a6f993e1c6c123030c5740` | `8f8f6f84ec483b2bf1099458fa92c49f99d736bb41530ba24eee37dd0575d335` |
| alfworld | `0f076fdf01194b13a0c6cc26bc946e4e55ab1b1102c68f3f2ed0e5506abd812a` | `d3d867f4d85141332214e335e63a52231b1dea556ada9b7be56185fbec53d51a` |
| os | `e19cfb0e556820f4d7fa6735ad3d19da6acb7c4df82160d2acbc433ee0e6f660` | `5f38bde1238da32373d9252e5746574dffce38d07e747cbd9ea2b32e5b246a5d` |

ALFWorld 另存的原生回放 `-native.json` SHA-256 为 `bb9a22e2d84847c2610cd7621e607a299aaa0f0d4d0c77f085c904677a5d8ead`。DBBench 额外的 `-injection.json` SHA-256 为 `de36dd017b21d34c64febb14eb703816f7c57c3d22a1d90e4890ec4b77df7264`。

### LongMemEval-S 同环境内部对照

`bcaa263` 的 120 道开发题均已执行，每侧先答 60 题。推荐版有 1 次答题超时，未整对补跑。OmniMemEval 官方回放重建了 240 份实际上下文，复核了 239 次有效判分。119 个共同有效配对中，推荐版独赢 5 题、独输 1 题，差值 +3.36 个百分点，双侧精确 McNemar p = 0.21875。没有证据确认稳定提升。

| 方案 | 正确 / 有效 | 准确率 | 召回 p50 / p95（毫秒） | 答题 / 判分尝试 |
| --- | ---: | ---: | ---: | ---: |
| 全文检索 | 104 / 119 | 87.39% | 81.78 / 160.63 | 122 / 120 |
| recommended | 108 / 119 | 90.76% | 242.88 / 476.14 | 123 / 120 |

全文检索按历史顺序渲染，推荐版保留 SDK 交付顺序。119 对的入选区间都发生了增删，差值不能归因于向量检索或排序中的单个因素。两侧形成和召回均无大语言模型调用。已校验 [Maasv 公开归档](https://github.com/maasv-ai/omnimemeval-results/releases/tag/lme-20261101-r2) 的 500 条原始上下文，唯一超额项长 56,992 字符，也在这 120 题中。保留完整题集和 48,000 字符上限，未截断发布内容，未把不同预算的研究分数作为同条件对照。cachly 的 LoCoMo 归档在官方去重后，1,540 条中最长 29,984 字符，均在预算内。

**命中会话仍可能漏掉关键消息。** 119 对共有 212 个标注会话引用。推荐版全部命中，全文检索命中 206 个。117 题带有可定位到具体消息的标注，另 2 题没有该标注。按实际字符区间还原后，推荐版完整交付 208/215 条，全文检索完整交付 191/215 条。两侧都没有只交付部分区间的标注消息。以下只统计有具体消息标注的题。

| 方案 | 完整交付全部标注消息 | 命中全部会话却缺少标注消息 | 完整交付后答错 | 交付不完整且答错 |
| --- | ---: | ---: | ---: | ---: |
| 全文检索 | 104 / 117 | 10 | 8 | 7 |
| recommended | 111 / 117 | 6 | 9 | 1 |

推荐版共错 11 题，另 1 题没有消息级标注。完整交付的 111 题里，有 6 题在同一会话中包含多条标注消息，其中 4 题出现倒序，1 题答错。后续调序只能验证呈现方式的影响，不能补回缺失的消息。上述分析在评分后执行，标注未提供给 SDK。

**样本依赖。** 按 119 个不同完整历史编号重抽 10,000 次，描述性 95% 差值区间为 [0.00, +7.56] 个百分点。按非空消息的角色及原文计算会话摘要，19 段标注会话也出现在其他题的历史中，其中 2 段被多题标注，共涉及 32 题。把共享这些会话的题连成组后得到 101 组，最大组含 4 题，重抽区间为 [0.00, +7.83] 个百分点。若连同所有共同背景一起分组，则 119 题全部连通，无法据此估计跨组区间。三种统计使用同一批配对，不证明独立泛化。

在 14 的 `c409e2c` 检出执行[交付复核与分组审计](omni_evidence_diagnostics.py)，只读开发数据。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/product-v1-longmemeval-s-lexical-dev"
PYTHONPATH=src:benchmarks "$B/venv/bin/python" benchmarks/omni_evidence_diagnostics.py \
  --receipt "$R.json" --dataset "$B/data/longmemeval-official/longmemeval_s_cleaned.json" \
  --message-panels "$B/receipts/omni-longmemeval-s-panels-v1.json" --session-overlap
```

| 14 上的原件，文件名前缀同 `R` | SHA-256 |
| --- | --- |
| `.json` | `5640cac7b1fed917c3698e61b994281df34671e29a800a5da523ee69d75ae011` |
| `-audit.json` | `4b7df44f632686d91783768b3e3ef69ad377e95d08971db6337706aafeaf4ff8` |
| `-report.json` | `38487c1240609f96f8d0ca44daca8fa4047dbf2a03d23a30424075353f8bd680` |
| `-dependence-v1.json` | `b32aca0df8e6c551b80fcaec5ba4833a9db00f7687b39ddf8a56837229cfe029` |

### 缺失判分能否改变对话结论

保留 v1 已核实的每一个布尔判分，包括另一侧失败时单侧取得的判分。以每个面板全部 120 题为分母，仅把未知结果取为正确或错误，计算推荐版减对照的最小和最大可能差值。共同有效题的原始分数保持不变。

| 开发面板 | 共同有效题的分差 | 缺判分（推荐版 / 对照） | 全部已尝试题的可能净胜题数 | 缺失造成的分差范围 | 共同有效题按历史重抽的 95% 区间 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo 对 cachly 公开上下文 | −2.63 个百分点 | 5 / 2 | −7 到 0 | [−5.83, 0.00] | [−8.47, +2.73] |
| LongMemEval-S 对全文检索 | +3.36 个百分点 | 1 / 0 | +3 到 +4 | [+2.50, +3.33] | [0.00, +7.56] |

后两列均以百分点计。**这批 LoCoMo 即使补齐所有缺失判分并取最有利的情况，推荐版最多追平。** LongMemEval-S 在两种取值下都领先全文检索。两项按历史重抽的区间都包含零，不能据此判断跨历史稳定提升。单侧失败时另一侧结果已经确定，所以补齐后的分差范围不一定覆盖共同有效子集的点估计。上述范围不能替代全量排名、独立验证或缺失题的真实判分。

2026-12-13 在 14 使用 [d460369](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/d46036955d3d41583a0beb9d3c5defd078ccbd19) 的报告入口。分别穷举缺失判分的 128 种和 2 种组合，端点与公式一致。历史重抽区间、计时及请求数与原报告一致。两组分别修改回执摘要、有效数、判分数或上下文数，8 份错误审计均被拒绝。没有补跑答题。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-d46036955d"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d "$B/receipts/omni-bounds-XXXXXXXX")
for k in locomo longmemeval-s; do
  if [ "$k" = locomo ]; then left=cachly-public; panel=locomo; else left=lexical; panel=longmemeval-s-lexical; fi
  p="$B/receipts/product-v1-$panel-dev"
  "$B/venv/bin/python" benchmarks/paired_round_report.py "$p.json" \
    --panels "$B/receipts/omni-$k-panels-v1.json" --baseline "$left" --candidate recommended \
    --omni-audit "$p-audit.json" --output "$D/$k.md"
done
sha256sum "$D"/*.md
```

14 上原件目录为 `$B/receipts/omni-bounds-d460369-idWYZ9`。两份报告的 SHA-256 分别为 `0725be06d5f6b5e685d2faa38405c747837a0eb3aee6034c13a63348f63ab5f1` 和 `031445a85315a4d5567631a59f24143ac9fcbcbbbf2eb3fcfa2d93b4055111ed`。

### ReDial 全量复验

200 对全部有效，没有整对补跑。官方 Recall@5 均值为推荐版 13.00%、BM25 15.58%。原生判分 400 次，SDK 与 BM25 的召回各 200 次均已复核。推荐版答题调用 201 次，召回 p50 / p95 为 1,930.98 / 2,748.37 毫秒。BM25 答题 202 次，召回 p50 / p95 为 37.41 / 96.40 毫秒。全量只有一份历史，无法估计跨历史差值区间。单项复验结果不用于切换检索策略。

`product-v1-redial-dev.json` SHA-256 为 `4ebd0015f1dc8eeb0c0d6359c90319c3e501e167b7338f0edadb7c5b9464b98a`，对应 `-audit.json` 为 `4cdeb599d0c4e0f1c19512ef236df72696f6c279e6372c49a586e06f64dd54b8`。

### InfBench 摘要全量复验

2026-12-13 在 14 上完成 `bcaa263` 的公开开发复验，**100 对全部有效，推荐版摘要 F1 比同环境 BM25 低 0.12 个百分点**。推荐版逐题得分更高 31 次、更低 47 次、相同 22 次。按 99 份不同的完整历史成组重抽 10,000 次，配对差的描述性 95% 区间为 [−1.96, +1.78] 个百分点，未显示稳定优势。两侧各有 50 题先答，没有整对补跑。此题集已用于[树形摘要等研究](research-archive.md#infbench-摘要分组复测未达到门槛)，不能证明独立泛化。公开参照使用其他模型。

| 方法 | 原生摘要 F1 | 要点召回率 | 精确率 | F1 为零 | 召回 p50 / p95（毫秒） | 答题 / 裁判请求 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | 9.34% | 28.60% | 7.25% | 33/100 | 63.41 / 160.71 | 100 / 300 |
| 推荐版 | 9.22% | 31.80% | 6.79% | 36/100 | 294.08 / 856.83 | 101 / 301 |

原生摘要裁判逐题评估流畅度、要点召回率和精确率，两侧平均流畅度均为 1。表内各列分别对题目求均值。推荐版有 34 题精确率为零、12 题要点召回率为零，其中 10 题两者均为零。两侧使用同一 Qwen、4,096 token 分块与 1,200 token 回答上限。推荐版 10 题、BM25 17 题触达输出上限，均沿用原生评分。请求数含实际重试。冻结环境另行重放 100 次 SDK 召回、100 次 BM25 召回并复算 200 个判分，全部匹配，复算没有重新调用答题或裁判服务。

**预算限制了可交付的原文。** 推荐版每题进入排序的候选数中位数为 33，候选正文总长中位数为 577,307 字符。所有题都超过 48,000 字符的交付预算。每题最终交付 2 或 3 块，组装与最终交付条数 100/100 一致。两侧交付来源集合和区间相同的只有 3 题，最终上下文相同的只有 1 题。分差包含选材与呈现等多项影响。只有 54 题的已选分块存在倒序，复序无法补充未选原文。未按本任务修改提示、预算或推荐策略。

在 14 的报告检出 `05256d1` 复算。先校验冻结回执与原生审计，再从同一份回执统计候选规模和交付差异。命令只输出指标和指纹。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-05256d1b3e"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
P="$B/receipts/product-v1-infbench-dev"
V="$B/venv/bin/python"
"$V" benchmarks/product_report.py infbench "$P.json" "$P-audit.json"
"$V" benchmarks/audit_delivery_order.py --root "$B" --panels infbench
"$V" - "$P.json" <<'PY'
from collections import Counter
from pathlib import Path
from statistics import fmean, median
import json, sys
rows = json.loads(Path(sys.argv[1]).read_bytes())["rows"]
print(Counter(row["arm_order"][0] for row in rows))
for name in ("bm25", "recommended"):
    sides = [row["arms"][name] for row in rows]
    print(name, {m: fmean(side["metrics"][m] for side in sides)
                 for m in ("f1", "recall", "precision", "fluency")})
    print([sum(side["metrics"][m] == 0 for side in sides) for m in ("f1", "recall", "precision")])
    print(Counter(side["finish_reason"] for side in sides), sum(side["answer_calls"] for side in sides))
stages = [dict(row["arms"]["recommended"]["recall_stages"]) for row in rows]
for name in ("ranked", "projected_chars", "delivered"):
    values = [s[name] for s in stages]
    print(name, min(values), median(values), max(values))
print(sum(s["composed"] == s["delivered"] for s in stages))
for key in ("evidence_ranges", "context_sha256"):
    print(key, sum(r["arms"]["bm25"][key] == r["arms"]["recommended"][key] for r in rows))
PY
```

| 14 上的原件，相对 `$B/receipts` | SHA-256 |
| --- | --- |
| `product-v1-infbench-dev.json` | `c0cd032291f86ad025504245d3bb99bbfe66cb6074ed10e2e87cd6bfa7329d62` |
| `product-v1-infbench-dev-audit.json` | `4f332482cd000397571ec5717286093e84a4b6e4fcef4e57cc0d12f67aa1471c` |
| `product-v1-infbench-review-05256d1-5PJwlb/report.json` | `bc24e7037feac9ef5f33c050ac54e480147569da0f30d68b95ceb58731941c0f` |
| `product-v1-infbench-review-05256d1-5PJwlb/delivery.json` | `0abf077834773b90c02aaa1b0e6731c6581c1efa06f221e1daea3d9b0da19bb8` |

### MemoryArena 旅行开发复核

2026-12-14 在 14 服务器完成冻结版 `bcaa263` 的原生开发轮。**145/145 人配对有效，20 个任务组共享 18 份起始行程。** 双方都没有整组通过。推荐版少 2 人完全通过，约束满足率低 10.87 个百分点。这里沿用 v1 已使用的行程，未运行新的验证组或测试组。

| 官方指标 | 推荐版 | long_context | 推荐版差值和 95% 区间，百分点 |
| --- | ---: | ---: | ---: |
| PS，逐人完全通过 | 28/145，19.31% | 30/145，20.69% | −1.38 [−16.67, +14.58] |
| SPS，组内约束满足率的跨组均值 | 79.55% | 90.41% | −10.87 [−21.27, −1.14] |
| SR，整组全部通过 | 0/20 | 0/20 | 0 |

PS 逐人统计，推荐版独赢 21 人、独输 23 人，双方均通过 7 人、均未通过 94 人。SPS 只统计相对起始行程有变更约束的 143 人，先按人计算约束满足比例，再在组内及组间分别等权平均。推荐版 4 组提高、14 组降低、2 组持平。逐组调用原生评分器和从约束字段独立复算得到相同结果。两项区间均按起始行程成组重抽 10,000 次，保留原生指标各自的权重。这是开发集上的描述性区间，未校正多项比较。SPS 暴露出退化风险，PS 的差异方向仍不确定。

| 方法 | 原生步骤 | 输入 token | 输出 token | 原生秒数 |
| --- | ---: | ---: | ---: | ---: |
| 推荐版 | 344 | 4,922,620 | 2,461,843 | 42,868.45 |
| long_context | 290 | 8,378,270 | 1,808,985 | 32,175.01 |

推荐版 145 次召回 p50 / p95 为 195.34 / 476.61 毫秒。两侧使用同一模型与原生任务协议。推荐版记忆上限 48,000 字符、160 条，官方长上下文上限 120,000 token。实际输入少 41.25%，输出多 36.09%，原生耗时多 33.24%。步骤数不含完整的传输重试，调用量留空。双方各自累积历史，旧日志未记录完整记忆正文。不能将约束差距归因于一次召回、证据顺序或单个预算参数。

**报告版本。** 启动时的自动汇总按 20 个任务组重抽，PS 区间为 [−16.67, +14.48] 个百分点。保留原件，另用 [88fe345](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/88fe345778a8f522967068feae1d77ef5e163f9f) 按 18 份起始行程重算。两个产品报告只有分组信息和区间不同。[离线复核](audit_travel_results.py)另从 40 份原生计划逐字节重建两侧提交，复查 290 份逐人判分、634 步、全部原生指标和 SPS 区间。重复执行所得文件逐字节相同。只读取已用开发批，不调用模型。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-88fe345778"
export PYTHONPATH="src:benchmarks:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
V="$B/omni-venv/bin/python"
R="$B/receipts/product-v1-travel-dev"
D=$(mktemp -d "$B/receipts/travel-review-XXXXXXXX")
"$V" benchmarks/product_report.py travel "$R.json" "$R-audit.json" > "$D/report.json"
"$V" benchmarks/audit_travel_results.py > "$D/audit.json"
sha256sum "$D/"*.json
```

| 14 上的原件，位于 `receipts/` | SHA-256 |
| --- | --- |
| `product-v1-travel-dev.json` | `7909930deef35115c19cbec84b8ffb7881d68cd405c7a7d2492c6282296a0921` |
| `product-v1-travel-dev-audit.json` | `8e42d5cc38a5f883f6d452165d0b93f079d04ebc4a1c6dec92688ab910e6f47e` |
| `product-v1-travel-dev-report.json`，启动时的汇总 | `08af72345049460a9a3948b149cd05873483423ec97f36543d6599a0febf893e` |
| `product-v1-travel-review-88fe345-Zv26jXe6/report.json`，本榜使用 | `13e4d3f3617b4c873870a227bfdc7b2e7f92d9207a72b9335c7215d971713698` |
| `product-v1-travel-review-88fe345-Zv26jXe6/audit.json` | `090bfc41dd44456f4dc0d9ec985c6ea441d48342bffc141e114dcccce8afda9f` |

### MemoryArena WebShop 开发复核

2026-12-13 在 14 完成 `bcaa263` 统一推荐版的 90 组，每组 6 步。三个商品类别各 30 组，全部共同有效，无补跑。首步的输入和动作在每组两侧完全相同。官方 PS 使用全部 540 个步骤的平均奖励，正式最低配对数只计算共享首步之后的 **450 个配对步骤**。这 450 步处在 90 条任务链中，不能当成 450 次独立试验。

| 方法 | 整组 SR | 六步 PS | 共享首步 PS | 后五步 PS | 六步成功数 | 后五步成功数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| long_context | 0/90 | 0.28685 | 0.52222 | 0.23978 | 134/540 | 88/450 |
| 推荐版 | 0/90 | 0.27523 | 0.52222 | 0.22583 | 126/540 | 80/450 |

推荐版与对照的六步 PS 差为 **−0.01162**，组内平均奖励提高 35 组、降低 35 组、持平 20 组。后五步 PS 差为 −0.01394。按商品类别重抽 10,000 次，六步差值的描述性 95% 区间为 [−0.05412, +0.01370]。三个类别的差值分别为烘焙 +0.00556、电子设备 −0.05412、家居 +0.01370。有效类别少，方向不一致，不能确认稳定增益。未依据类别改变产品参数。两个方法均无六步全成功的组。公开 PS 0.79 的模型及协议不同，不据此计算同条件差距。

按购买 ASIN 精确匹配复核，推荐版与长上下文的共享首步均为 45/90，后五步为 78/450 对 86/450，六步为 123/540 对 131/540。此口径与上表官方评分器的步骤成功数分别保存。[原生日志复算、置信区间与公开参照](memoryarena-shopping-dev-v1-report.md#公开参照与-asin-复算)

原生复核读取了 1,260 份日志，核对 1,040 个首步动作、1,080 次记忆请求，使用已保存的属性判定复算 1,080 个奖励。推荐版 540 次召回的 p50 / p95 为 151.66 / 308.92 毫秒。没有完整模型调用计数，保留空值。[旧研究轮](research-archive.md#webshop-共享首步的研究复验)使用不同的装配和预算，不能和本轮拼成消融结果。

[原生运行与审计](#memoryarena-推理购物和渐进式搜索)保留原始轨迹。要只复算已验证的汇总，在报告检出中运行下列命令，无需再次请求模型。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/product-v1-shopping-dev"
PYTHONPATH=src:benchmarks "$B/venv/bin/python" benchmarks/product_report.py shopping "$R.json" "$R-audit.json"
```

| 14 上的原件，文件名前缀同 `R` | SHA-256 |
| --- | --- |
| `.json` | `bc7cc6b592115826b647137fb29a62f6163292c7c27838a0f540546ba651f051` |
| `-audit.json` | `351a91d95dd2f3fe25fa939d0583f42773d50d54cf03cde744a76de78d517140` |
| `-report.json` | `67dcbf764b8e400a697af94a0bfe7e531c5be3d667f328a7986b8e8d35a9cb79` |

### MemoryArena 数学与物理开发复核

2026-12-14 在 14 服务器完成产品 v1 全部 30 篇开发论文。**217/217 个会话共同有效，推荐版少答对 4 个会话，少通过 2 篇论文的末题。** 双方各 30 次论文运行均一次完成，没有从断点重放动作。原生 PS 先算每篇论文的会话正确率，再对论文等权平均。SR 只看每篇最后一题。逐会话总数另列，不能用来替代 PS。

| 范围 | 推荐版 / long_context 答对会话 | 推荐版 / long_context 末题 SR | 推荐版 / long_context PS | PS 差值和按论文重抽的 95% 区间 |
| --- | ---: | ---: | ---: | ---: |
| 数学，20 篇 | 37 / 39，共 172 | 4/20 对 4/20 | 0.21104 对 0.22042 | −0.00938 [−0.08182, +0.06471] |
| 物理，10 篇 | 19 / 21，共 45 | 2/10 对 4/10 | 0.50361 对 0.57917 | −0.07556 [−0.28333, +0.11111] |
| 联合，30 篇 | 56 / 60，共 217 | 6/30 对 8/30 | 0.30857 对 0.34000 | −0.03144 [−0.11785, +0.04926] |

全部会话中推荐版独赢 16、独输 20、共同答对 40。30 篇首题没有真实旧解答，仍有 5 对判分不同，推荐版答对 14 题，长上下文答对 11 题。后续 187 个会话分别答对 42 和 49。双方各自生成，原生裁判温度为 1，后续历史可能不同。保留首题及所有分歧，区间按完整论文重抽 10,000 次。物理单项不足 100 对，不能单独满足验收门槛。各区间均跨零，本轮未使用预留论文。

| 输入和时间 | 推荐版 | long_context |
| --- | ---: | ---: |
| 记忆上限 | 48,000 字符、160 条 | 120,000 token |
| 官方记忆长度均值，token | 9,562 | 16,572 |
| 完整外层记忆均值，token | 9,701 | 29,843 |
| 正文峰值，token | 21,459 | 120,000 |
| 原生记忆字段截短 | 6/217 | 59/217 |
| 原生平均会话秒数 | 180.34 | 154.07 |

推荐版 217 次召回 p50 / p95 为 159.31 / 414.43 毫秒。原生工具轨迹内部可以包含旧的记忆标签。用 434 份动作的完整请求指纹定位外层边界，并与原生日志的题目、响应和裁判结果逐项核对。长度先在论文内平均，再对论文等权平均。原生记忆字段截短会影响长度统计，不能据此认定模型也只看到了截短部分。回执没有完整模型尝试数，保留空值。

**与历史交付有关的缺口。** 187 次后续请求中，124 次交付至少两条真实旧解答，96 次真实解答之间存在倒序。另有 89 次只有初始占位移位。最近一条有 148 次可单独放入预算，实际交付 118 次。39 条历史来源自身超过整条交付上限。两次只有初始占位，均因当时全部真实来源分别超限。30 篇末题都有历史输入。交付顺序、选材、预算和模型生成需要分开看，不能把倒序数解释为可挽回的错误数。未对这些题修改策略或提示词。

以下命令只复算原件。另见[原生运行与复核](#memoryarena-推理购物和渐进式搜索)、[早期交付快照](#长轨迹如何占用交付预算)和[不同预算下的历史研究](memoryarena-math-physics-full-dev-report.md)。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-4f181e4ec6"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
R="$B/receipts/product-v1-math-dev"
D=$(mktemp -d "$B/receipts/reasoning-review-XXXXXXXX")
"$B/venv/bin/python" benchmarks/product_report.py math "$R.json" "$R-audit.json" > "$D/report.json"
"$B/omni-venv/bin/python" benchmarks/audit_arena_delivery.py math "$R.json" > "$D/math.json"
sha256sum "$D/"*.json
```

| 14 上的原件，位于 `receipts/` | SHA-256 |
| --- | --- |
| `product-v1-math-dev.json` | `e16453e9410319b356ee7540f4d32e85f9dc72912f4204c717bd45e529410e21` |
| `product-v1-math-dev-audit.json` | `9e07c58950d4c89dc814b943c468a84ba5b57dc5b986d5c77aa45815bee7589b` |
| `product-v1-math-dev-report.json` | `a731f6ba7205ac361e462295fb3b5016b532220ba445bd4f6632409293c63cc2` |
| `v1-reasoning-delivery-DZmz2Oow/math.json` | `8ccbabc77f9a918f2864246bf057cd729d33aad6b7647cf28e4134011e1c8c90` |

#### 工具输入回存的旧上下文

在 14 上复核推荐版的 30 篇开发论文、217 个原生请求。先用动作日志指纹重建实际外层上下文和交付顺序，再逐条识别工具输入与本轮完整输入完全相同的记录。只统计这段输入中已交付的旧上下文及其包装，保留题面、背景、其他工具参数和工具返回。裁判输出不参与判断。

| 指标 | 结果 |
| --- | ---: |
| 含这种旧上下文副本的历史来源 | 23/187 |
| 工具输入副本，含同一来源内的多次调用 | 28 |
| 按原生序列化试算可省字符 | 1,113,721 / 5,680,595 |
| 单条超过 48,000 字符的来源，去掉副本前 → 后 | 39 → 23 |
| 本次输入里已经直接交付副本所含全部来源的请求 | 4/217 |
| 固定当前选材时这些请求内重复的字符 | 30,584 / 6,469,975 |

16 条超长来源去掉副本后能单独放进预算，但其中的旧材料可能没有独立入选。按现有选材，只有 4 次请求确有其他已交付原文覆盖整个副本。统计未测补入这些来源后会如何改变选材和答题，也没有使用保留的论文。复本在写入来源时形成。宿主可以记录自己注入过的证据及来源版本，让后续形成或索引识别这些副本，并保留原始工具轨迹。

14 上的诊断原件在 `$B/receipts/reasoning-context-copy-CjsQ1N59`。`echo.py` 的 SHA-256 为 `236f73bd9decce21fca8140633ce282d4e5bbf4d51e164968716f4df45608c4f`，`report.json` 为 `cf0602c5531e906ab30b45c7fd983677cdb61ea630dd50ba1f28d24b70d0103d`。沿用上节的检出和环境，执行 `"$B/omni-venv/bin/python" -P "$B/receipts/reasoning-context-copy-CjsQ1N59/echo.py" "$B"`。原件运行耗时 4.615 秒，无模型调用。包括运行耗时的回执摘要只标识原件。

#### 固定原始历史重放旧上下文副本的去除

14 上用 `ac6401f` 检出回放上述 30 篇开发论文的 217 个请求。两侧共用 SDK 推荐装配、E5、48,000 字符和 160 条上限。输入沿用同一份原生动作、工具返回和下一步问题。候选只在索引写入前移除 23 条历史中逐字匹配的旧记忆包装和正文副本，保留题面、动作、原工具返回和其他工具字段。原始轨迹与正式评估入口继续用于复核。本次回放没有生成新的动作或判分。

| 观测量 | 完整原文 | 去除已核验的副本 |
| --- | ---: | ---: |
| 直接交付的真实历史来源，按请求累计 | 393 | 396 |
| 加上直接交付正文里可逐字核验的旧来源副本 | 395 | 396 |
| 有前史但没有交付任何真实历史的请求 | 2 | 2 |
| 送入答题上下文的记忆字符，按请求累计 | 6,470,192 | 6,592,695 |
| 召回 p50 毫秒 | 96.04 | 93.60 |

候选写入和索引的原文少了 1,113,721 字符，实际送入后续问题的记忆多了 122,503 字符。42 次交付发生变化。把可逐字核验的嵌入副本还原为旧来源身份后，候选带回 48 次原对照未覆盖的来源，同时丢失 47 次。对照 217 次选材、原顺序和正文摘要均与原生动作日志逐次一致。两侧的证据交换幅度远大于净覆盖差。这一实验保持为离线诊断，现有索引和交付策略维持原装配。

14 上两侧索引与召回共用时 963.552 秒，独立复核用时 17.711 秒。复核从原生动作和工具日志重建对照上下文，逐请求核对版本、预算、原文和已证实的副本依赖，再重算成组计数。原件保存于 `$B/receipts/reasoning-exact-copy-projection-WJAyHFXT`。如需重新建索引和召回，沿用该环境执行 `"$B/omni-venv/bin/python" -P "$D/compare.py" "$B" "$OUT/comparison.json"`，其中 `OUT` 为新建目录。该命令只有本地向量编码和 SDK 调用。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/reasoning-exact-copy-projection-WJAyHFXT"
cd "$B/receipts/action-observed-lesson-bwhwHrb7/checkout"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$D/comparison.json" | cmp - "$D/audit.json"
```

| 原件 | SHA-256 |
| --- | --- |
| `compare.py` | `1aa36acf30684bc3d5070ae95bc1c6c65362cc5f2e2719175bd57827a08d91d3` |
| `comparison.json` | `b32df569aa769aa410fe6e101dd251c6dff057220f36e1da198e165bc0cd6999` |
| `audit.py` | `5b1da44a1dccf93f9b6fd9a0d761d1976c411492bd60907da5e1163f10731ac9` |
| `audit.json` | `2a21855d82797d88d80ce8df0e220e54b3a59c3470843ab98e818509acef0a16` |

### 长轨迹如何占用交付预算

2026-12-13 在 14 服务器上，用 [e3686b3 的交付复核器](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/e3686b3580442998e9a37cf2f565cf2feced1bf0/benchmarks/audit_arena_delivery.py) 读取产品 v1 运行中的开发快照。**此时两项均未完成。** 搜索第 10 组和推理第 11 篇还没有完整双臂，未纳入。此时推理的已完成部分只有数学题，完整结果见[联合开发复核](#memoryarena-数学与物理开发复核)。每组首步无真实历史，单独计数。每组仅统计末题之前写入、后续可能用到的来源。

| 统计项 | 渐进搜索 | 数学 |
| --- | ---: | ---: |
| 已共同完成的组 / 计划组 | 9 / 110 | 10 / 30 |
| 原生请求位置，含首步 | 63 | 88 |
| 有前序交互的请求 | 54 | 78 |
| 旧来源长度中位数 / 最大值，字符 | 322,252 / 1,634,574 | 26,005.5 / 137,753 |
| 工具轨迹字符占全部来源字符 | 99.72% | 88.82% |
| 单条已超预算的来源 | 51 / 54 | 23 / 78 |
| 所有旧来源单独都放不下的请求 | 40 | 2 |
| 实际无真实旧记录的请求 | 40 次为空 | 2 次只有初始占位 |
| 有可容纳来源却未交付任何真实记录 | 0 | 0 |
| 最近一条可单独容纳 / 实际交付它 | 3 / 3 | 55 / 42 |
| 至少两条真实旧记录 / 其中有倒序 | 0，无法比较 | 49 / 36 |
| 最终题没有真实旧记录 | 6 / 9 | 0 / 10 |

**搜索的主要限制出现在整条交付。** 官方环境把子题、预测回答、完整工具轨迹写成一个来源。推荐版分块建立向量索引，交付时仍以整个来源为单位，48,000 字符预算为每条另计一个分隔符。40 次空交付均可由长度解释。其余 14 次各收到一条，调整顺序不会改变这批已观察到的输入。官方 BM25 按 2,048 token 切片，54 次都有上下文。双方轨迹可分叉，不能据此推算准确率或断言 BM25 的片段更有用。

**数学要区分正文顺序和占位位置。** 78 次后续请求中，36 次真实旧解答间存在倒序，另有 40 次只有初始占位排在真实解答之后。若把占位算成一次旧解答，会夸大复序能影响的有效内容。按每次从短到长装入真实来源、不计占位得到的条数上界合计为 179，实际交付 154 条。22 次低于条数上界。该上界忽略相关性，不能当作召回质量目标。

两项中单独按字符减去轨迹字段的值后，其余部分都可放入预算。这里只计算长度，未删减任何输入。后续值得跨任务验证的是能否交付可回溯到原始来源版本和字符区间的片段。尚未启用该策略，也没有因这些样本调整统一基线、模型、提示或复序实验顺序。

**复核边界。** 先核对冻结配置、协议、面板、任务顺序和原生日志。搜索用官方问题模板与当前题干定位外层记忆，核对各轮工具请求的首条消息，按原协议归一化空白。数学用原生动作请求指纹定位外层记忆。只用已经发生的题目、模型动作和工具观察还原来源，逐项核对交付顺序和完整内容。评分记录仅供验证，未发送模型请求，未重新执行检索。长上下文和 BM25 仅核对记录的输入，不推断它们的内部选材。旅行的旧日志没有完整记忆正文，未按本方法推断。

在 14 上复算以下两个快照。原生大日志仍在运行目录，快照记录其路径和摘要。每次将结果写入新目录。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-e3686b3580"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
D=$(mktemp -d "$B/receipts/arena-delivery-XXXXXXXX")
S="$B/receipts/product-v1-search-delivery-d63871c-FIHoGB"
M="$B/receipts/product-v1-math-delivery-29ca73e-zeOijc"
"$B/venv/bin/python" benchmarks/audit_arena_delivery.py search "$S/snapshot.json" > "$D/search.json"
"$B/omni-venv/bin/python" benchmarks/audit_arena_delivery.py math "$M/snapshot.json" > "$D/math.json"
cmp "$S/e3686b3.json" "$D/search.json"
cmp "$M/e3686b3.json" "$D/math.json"
```

| 任务 | 快照 SHA-256 | 诊断 SHA-256 | 复核耗时 |
| --- | --- | --- | ---: |
| 搜索 | `295736214da8929b120f8c9bd705c9bee3e3f9c7e697fa271f1a53fd80e9c23b` | `9c53cbbbc7041abe50bf9e698df024ac17f2edc041a40c70f628cc4535f24324` | 22.151 秒 |
| 数学 | `ead0f4ac94ce1a96b4eb3ec933d3b0832d0de2eb0caa6e7fedfcc16a0a0cb002` | `f7505061a3acfb50272e12d5e808cd2e7eda608b8f632bc4d097f90587d9b3f3` | 25.543 秒 |

共用复核逻辑的回归检查另用已归档的数学与物理研究轮，30 篇、217 个会话、434 份动作输入。除复核程序自身摘要外，重算数据与历史归档一致。该研究轮不计入上面的产品组数。

### 向量编码实际覆盖的原文

2026-12-13 在 14 服务器用 [7a37a30](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7a37a30566d4fb4bcba58d5bb29f1159b2cc954e) 的[离线复核器](audit_encoder_coverage.py)检查冻结的 `bcaa263` 原始输入。**长工具轨迹的向量编码有明显缺口。** 数学和搜索已完成部分分别有 11.69% 和 5.12% 的非空白字符因长度截断而未进入任何窗口。其余 8 个面板各低于 0.024%。全文通道仍可使用原文。这个比例不能换算成召回损失或答题分差，也无法证明覆盖的内容都能保留语义。

SDK 每窗 800 字符、重叠 160 字符。冻结的 E5 适配器每窗最多接收 256 token，包括特殊 token 和 `passage: ` 前缀。按同一个来源的原文偏移分别合并保留和溢出 token，扣除空白、前缀和特殊 token。一个字符即使在多个窗口溢出也只计一次，只要任何窗口保留就算补回。分词器自身归一化造成的缺失不归入截断。表中“未覆盖”只计算溢出后仍未补回的原文位置。

| 原生面板 | 输入组数 | 受影响来源 / 总来源 | 截断窗口 / 总窗口 | 溢出字符 | 补回字符 | 未覆盖 / 非空白字符 | 未覆盖比例 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 8 | 0 / 4,850 | 0 / 4,850 | 0 | 0 | 0 / 541,643 | 0 |
| LongMemEval-S | 120 | 79 / 59,084 | 893 / 119,763 | 68,987 | 57,275 | 11,712 / 49,172,255 | 0.0238% |
| PersonaMem-v2 val | 77 | 3 / 17,690 | 10 / 27,640 | 540 | 411 | 129 / 10,079,093 | 0.0013% |
| EventQA 完整长度 | 5 | 0 / 671 | 163 / 18,461 | 4,739 | 4,739 | 0 / 9,600,261 | 0 |
| FactCon 单跳 262K | 1 | 0 / 67 | 0 / 1,761 | 0 | 0 | 0 / 934,941 | 0 |
| FactCon 多跳 262K | 1 | 0 / 67 | 0 / 1,761 | 0 | 0 | 0 / 934,941 | 0 |
| ReDial | 1 | 0 / 363 | 0 / 8,957 | 0 | 0 | 0 / 4,600,803 | 0 |
| InfBench 摘要 | 100 | 35 / 4,269 | 2,045 / 116,960 | 71,404 | 69,732 | 1,672 / 60,771,415 | 0.0028% |
| 渐进搜索，部分 | 13 / 110 | 79 / 81 | 34,042 / 63,181 | 5,548,185 | 3,724,179 | 1,824,006 / 35,635,468 | 5.1185% |
| 数学与物理，部分 | 15 / 30 | 113 / 116 | 5,539 / 6,063 | 1,048,557 | 661,651 | 386,906 / 3,311,106 | 11.6851% |

按实际写入的历史、用户、原生记录或完整任务链计数，同组多问共用的历史只算一次。FactCon 两行共用同一份历史。InfBench 按 100 条原生记录写入，其中有 99 份不同历史。搜索和推理采用比上节更新的只读快照，分别覆盖 94 步和 131 个会话，推理此时仅完成数学。只计后续交互可用的真实来源，排除占位和最后一步。输入来自还原的原生动作、结果和工具观察，不使用裁判结果。未检查查询编码、其他面板或留出集。

在 14 上对两个长轨迹快照独立关闭截断和填充，去掉特殊 token 后按前 254 个 token 拆开完整分词序列，保留前缀所占位置。用原文位置集合求差，197 条来源的聚合结果与上表两行全部一致。全部十份诊断均核对协议、回执、配置和编码器指纹，且溢出数等于补回数加未覆盖数。两个并行进程在 23:30:08 至 23:37:02 之间完成，未调用回答、裁判或向量推理。未改动选材、交付或推荐配置。

**在 14 上复算。** 两份快照 `search-snapshot.json` 与 `math-snapshot.json` 的 SHA-256 分别为 `576571de7e9f93266da6ee0a241b0bcfe00925ea075b2ad4580579117b6d9871` 和 `81944fa5e933cdfe886d7b8e6f04d302cd240d70d423b7eb9ddd6091ffb4e0de`。十份诊断按文件名排序后顺次拼接，SHA-256 为 `37119c4f5df563ada3121162661a52d1926ffcc013500139ae2a5e5258e6249c`。以下顺序执行，使用原有原生日志和数据，输出到新目录。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-7a37a30566"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 LC_ALL=C
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
S="$B/receipts/encoder-inputs-7a37a30-BuMRqSNt"
D=$(mktemp -d "$B/receipts/encoder-repeat-XXXXXXXX")
for panel in search math longmemeval-s-lexical locomo persona redial \
    factcon-sh262k factcon-mh262k eventqa-full infbench
do
  P="$B/venv/bin/python"
  opts=()
  case "$panel" in
    search|math) opts=(--snapshot "$S/$panel-snapshot.json") ;;
  esac
  case "$panel" in
    math|locomo|longmemeval-s-lexical) P="$B/omni-venv/bin/python" ;;
  esac
  nice -n 8 "$P" benchmarks/audit_encoder_coverage.py "$panel" "${opts[@]}" \
    > "$D/$panel.json" 2> "$D/$panel.log"
  cmp "$S/$panel.json" "$D/$panel.json"
done
cat "$D"/*.json | sha256sum
```

### 按实际编码上限细分窗口

在 14 上使用 [SDK `measured.chunk`](../docs/guides/retrieval.md#用实际分词器限制向量输入)（`5f9a2c4`）和 [`fa514a1` 双侧诊断](audit_encoder_coverage.py)。同一条来源先按冻结的 800/160 字符窗口处理，另一侧仅对 E5 发生截断的分块按字符中点二分，再次分词，直到每段含前缀和特殊 token 均能放入 256 token。逐段核对坐标、正文和重叠边界。按分词器实际保留的位置记录非空白字符的得失，额外核对原版与上节的计数、输入摘要及协议。原始快照和推荐版未修改。

| 面板 | 历史组 | 来源条数 | 窗口数，原版 → 计量 | 截断窗口 | 未覆盖的非空白字符 | 双侧诊断秒数 |
| --- | ---: | ---: | --- | --- | --- | ---: |
| LoCoMo | 8 | 4,850 | 4,850 → 4,850 | 0 → 0 | 0 → 0 | 3.27 |
| LongMemEval-S | 120 | 59,084 | 119,763 → 120,659 | 893 → 0 | 11,712 → 0 | 314.22 |
| PersonaMem-v2 val | 77 | 17,690 | 27,640 → 27,650 | 10 → 0 | 129 → 0 | 58.23 |
| EventQA 完整长度 | 5 | 671 | 18,461 → 18,624 | 163 → 0 | 0 → 0 | 72.59 |
| MemoryArena 数学快照 | 15/30 | 116 | 6,063 → 11,977 | 5,539 → 0 | 386,906 → 0 | 40.48 |
| MemoryArena 搜索快照 | 13/110 | 81 | 63,181 → 100,363 | 34,042 → 0 | 1,824,006 → 0 | 246.47 |

共 82,492 条来源，非空白字符计 108,339,826 个，原先未进入任何编码窗口的 2,222,753 个全部补回，原先覆盖位置丢失 0 个。总窗口从 239,958 增至 284,123（+18.4%）。数学窗口几乎翻倍，EventQA 只增加了成本，原本的重叠已经能覆盖所有溢出位置。计时包含同一进程读取原始历史与两侧分词诊断，不含初始化模型、向量推理、检索或答题。只验证来源分块，查询端另见下一节。切分会改变窗口内语境及量化批次，不能推出交付或得分提高。保持为可选插件。

在上节同一环境变量和快照目录下切换到 `$B/checkouts/evolution-fa514a137d`，并使用新目录。实际运行使用三个低优先级进程分别执行数学与搜索、两项对话、Persona 与 EventQA。原件位于 `$B/receipts/measured-fa514a1-7SOa7jy3`。原件六份 JSON 按文件名排序后拼接的 SHA-256 为 `f739d45a21c8db1eb360d671b5b31bc7bf29d124e17120a35e115c9036affa86`。新文件包含耗时，复现时核对输入和逐项计数。顶层 `commit` 是原始输入版本，`measured.commit` 是实施对比的版本。

```bash
cd "$B/checkouts/evolution-fa514a137d"
D=$(mktemp -d "$B/receipts/measured-repeat-XXXXXXXX")
for panel in math search locomo longmemeval-s-lexical persona eventqa-full; do
  P="$B/venv/bin/python"
  opts=()
  case "$panel" in search|math) opts=(--snapshot "$S/$panel-snapshot.json") ;; esac
  case "$panel" in math|locomo|longmemeval-s-lexical) P="$B/omni-venv/bin/python" ;; esac
  nice -n 17 "$P" benchmarks/audit_encoder_coverage.py "$panel" --measure-passages "${opts[@]}" \
    > "$D/$panel.json" 2> "$D/$panel.log"
done
```

### 查询在向量编码时丢失了什么

后续[长查询分段实验](measured-query.md)重放了下表全部输入。4 组截断冲突得到区分，原生开发答题暂未见增益。产品 v1 的评分和协议保持原样。

2026-12-14 在 14 服务器用 [9560de0 的离线诊断](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/9560de01636b4ab380a7b55b4e534903fabdbed7/benchmarks/audit_encoder_coverage.py) 复核了冻结产品 v1 的 11 个面板。**1,781 次原始查询中有 590 次被截断。** 其中 72 次分属 4 组，每组中至少两条不同的完整 token 序列，截断后变成了完全相同的 E5 输入。这个现象只发生在 ALFWorld 和 InfBench。这里按面板内的请求次数计数，包含双臂未共同判分的请求，不代表独立题数。

| 开发面板 | 截断 / 查询 | 被截去的 token | 不同完整序列 / 不同实际输入 | 合并组数 / 组内请求数 |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val | 1 / 120 | 39 | 120 / 120 | 0 / 0 |
| LoCoMo | 0 / 120 | 0 | 119 / 119 | 0 / 0 |
| LongMemEval-S | 0 / 120 | 0 | 120 / 120 | 0 / 0 |
| EventQA 完整长度 | 413 / 500 | 14,109 | 500 / 500 | 0 / 0 |
| FactCon 单跳 262K | 0 / 100 | 0 | 100 / 100 | 0 / 0 |
| FactCon 多跳 262K | 0 / 100 | 0 | 100 / 100 | 0 / 0 |
| ReDial | 10 / 200 | 532 | 200 / 200 | 0 / 0 |
| InfBench 摘要 | 100 / 100 | 282,370 | 3 / 2 | 1 / 62 |
| DBBench | 0 / 151 | 0 | 151 / 151 | 0 / 0 |
| 常规 Shell OS | 0 / 150 | 0 | 150 / 150 | 0 / 0 |
| ALFWorld | 66 / 120 | 9,189 | 119 / 112 | 3 / 10 |

**如何判定。** 用原分词器编码 `query: ` 前缀和完整查询，首尾特殊 token 也占用 256 token 上限。合并所有无重叠溢出窗口并剔除各窗的特殊 token，按实际送入编码器的 ID 序列分组。只把组内有多个完整 token 序列的组计为截断导致的合并。原文重复、分词归一化产生的相同输入不会单独计为合并。没有按题型、标注、成功与否选择查询。对话使用原问题，Persona 不加选项，MemoryAgentBench 使用官方预处理返回的原始查询。在线任务取首轮用户请求，排除记忆注入和后续动作。

**独立核对。** 关闭截断和填充，从完整分词结果取含前缀的前 254 个 token，11 个面板的计数全部吻合。另用 `bcaa263` 原始在线适配器，在召回入口记录查询并直接返回空结果，逐一确认 421 个查询输入。此步骤仅验证输入提取，原始 SDK 注入见[在线任务的历史轨迹交付](#在线任务的历史轨迹交付)。使用冻结 E5、禁用查询缓存，对四个合并组中的每条不同查询单独编码，同组向量逐值相同。ALFWorld 三组各含 3、3、4 个不同请求，在线记忆随任务推进而改变。InfBench 组中有两种请求文本，分布在 61 份原始历史上。唯一同时收到这两种请求的历史中，两次最终各交付 2 个原文块，块号没有交集。

**对架构的影响。** 查询向量无法表达被截去的差异，全文通道仍能使用完整查询。多通道融合、可见历史及预算都会影响最终证据。即使两条向量相同，交付和答题也可能不同。下游的同会话复序只能调整已入选的片段，无法让被截去的查询信息重新进入向量检索。本轮不更改查询、提示词或产品配置，没有运行新的答题或判分。

下列命令在 14 生成聚合计数，不保存查询或 token。结果目录为 `$B/receipts/query-inputs-9560de0-e4jfO72e`。按文件名顺序拼接 11 份 JSON，SHA-256 为 `44409b3b33a49db1afd7153d52206ec7c5618585eff06608b4c11ef7e4edcf32`。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-9560de0163"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false LC_ALL=C
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
D=$(mktemp -d "$B/receipts/query-inputs-XXXXXXXX")
for panel in alfworld db os locomo persona longmemeval-s-lexical redial \
    factcon-sh262k factcon-mh262k eventqa-full infbench
do
  P="$B/venv/bin/python"
  case "$panel" in
    locomo|longmemeval-s-lexical) P="$B/omni-venv/bin/python" ;;
  esac
  nice -n 14 "$P" benchmarks/audit_encoder_coverage.py "$panel" --queries --root "$B" \
    > "$D/$panel.json" 2> "$D/$panel.log"
done
cat "$D"/*.json | sha256sum
```

### 在线任务的历史轨迹交付

在 14 上用 [518a17b 的复核器](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/518a17b8015f42b546122b66f7abcad85219ec89/benchmarks/replay_product_history.py)读取原始产品回执。SDK、适配器和 E5 仍使用冻结的 `bcaa263` 环境。按原顺序从空记忆开始，每题先核对初始请求的注入指纹，再写入当题允许学习的可见历史。未向记忆提供成功标签或奖励。421 次注入与旧记录全部吻合，原生判定沿用前文复核结果，无新增模型请求或工具执行。以下仅统计双方共同有效的 416 次请求。

**统计单位。** 一条旧轨迹是适配器把一次任务中的用户、助手和工具消息写入 SDK 后形成的一个会话。每个请求中，只要选中至少一条消息就计为命中该轨迹。同一轨迹在不同请求中重复命中会分别计数。只有该轨迹的所有来源版本和完整正文都出现在本次交付中，才算完整，不要求连续排列。至少有一条轨迹入选两条以上消息时可判断先后。倒序指按交付顺序读取同一轨迹的消息时，至少一次出现序号回退。

| 面板 | 非空 / 有效请求 | 入选消息数 | 完整轨迹 / 命中轨迹 | 至少一条完整轨迹的请求 | 倒序 / 可判断的请求 |
| --- | ---: | ---: | ---: | ---: | ---: |
| DBBench | 147 / 148 | 17,923 | 197 / 9,095 | 45 | 147 / 147 |
| 常规 Shell OS | 147 / 148 | 15,759 | 165 / 10,194 | 39 | 121 / 145 |
| ALFWorld | 119 / 120 | 7,077 | 6 / 3,487 | 3 | 81 / 102 |

三项交付共 40,759 条消息，逐条与其来源版本比较，没有截掉消息内部的字符。ALFWorld 在 119 次非空请求中只有 3 次包含至少一条完整旧轨迹。DBBench 的 147 次非空请求都有轨迹内倒序，其中 110 次仍通过了任务。可见，消息是否完整、轨迹是否完整和相对顺序是三个不同的问题。

下表只看推荐版未通过、对照也有有效判定的请求，所有这些请求均有非空注入。后两列可能重叠。

| 面板 | 未通过 | 未交付任何完整轨迹 | 存在轨迹内倒序 |
| --- | ---: | ---: | ---: |
| DBBench | 37 | 27 | 37 |
| 常规 Shell OS | 21 | 18 | 12 |
| ALFWorld | 40 | 38 | 17 |

ALFWorld 未通过的 40 局里，8 局没有可比较的同轨迹消息对，另 15 局可比较但没有倒序。即使在通过的局中，也有大量请求只包含零散消息。数据不能推出给每题加入完整轨迹就会改善得分。

**结论范围。** 单条消息完整不保证能还原原任务的执行过程。同会话复序可以恢复已选消息的相对顺序，无法把遗漏的请求、动作或结果补入当前交付。完整轨迹也可能包含大量与当前任务无关的交互。上述计数不评判轨迹是否有用，也不能证明应优先召回整条轨迹。在线任务中，前一个动作的变化可能改变后续所有历史，因此不能用当前倒序题数推算整轮提分上限。这里没有切换策略或重跑在线任务。

复算时在干净的运行检出中执行，用 `-P` 保持运行检出的导入优先级。命令只写入新目录。

```bash
B="$HOME/best-memory-eval"
REPORT="$B/checkouts/evolution-518a17b801"
cd "$B/checkouts/evolution-bcaa263105"
DIR=$(mktemp -d "$B/receipts/trajectory-replay-XXXXXXXX")
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
for K in db os alfworld; do
  R="$B/receipts/product-v1-$K-dev"
  export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps"
  opts=()
  if [ "$K" = alfworld ]; then
    V="$B/venv/bin/python"
    opts=(--games "$B/upstream/AgentMemoryBench/data/alfworld/train_valid.json" --native "$R-native.json")
  else
    V="$B/dbbench-venv/bin/python"
    export PYTHONPATH="$PYTHONPATH:$B/product-e5-deps"
  fi
  export PYTHONPATH="$PYTHONPATH:$REPORT/benchmarks"
  nice -n 15 "$V" -P "$REPORT/benchmarks/replay_product_history.py" "$K" --delivery \
    --embedding "$B/models/multilingual-e5-small" --receipt "$R.json" "${opts[@]}" --output "$DIR/$K.json"
done
```

14 上的原件在 `$B/receipts/product-v1-online-delivery-518a17b`。

| 文件 | SHA-256 |
| --- | --- |
| `db.json` | `b75a8139232109ebfc8791027d4d50a4a69679e0b78c40bff6537ca7b8fbc1be` |
| `os.json` | `d2628a8912be36fd450001e352445ef866bd636f3b5e861b5ad1041f688e5a16` |
| `alfworld.json` | `84a27d77d2b9383fef0bbceea82b528a5b67bcf7300bda332a223f80d56c479e` |

### 工具调用与返回是否一起交付

只看完整轨迹，会漏掉一个更小的检查单位。模型读到某条工具返回时，是否同时读到了产生它的动作及参数。在 14 上用 [cb90e55](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/cb90e55be4071ff49ec8aae48b82b4344843cd8a) 重放上面的 421 次注入。逐项比对原件指纹和上一版全部交付统计，结果一致。没有向模型或工具发请求。

仅按同一条原始轨迹中的调用 ID 关联，允许一次助手回复发出多个调用。每次检索分别计数。同一个历史动作可能被多个后续请求召回。两端同时出现才算一对，顺序与相邻性分开。原生输入没有提供返回的动作单列。所有数字均基于 416 个双方有效的请求。

| 面板 | 成对交付 | 其中返回在前 | 只交付动作 | 只交付返回 | 原轨迹未提供返回的动作交付次数 | 已交付返回中缺动作的比例 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DBBench | 1,169 | 425 | 2,779 | 1,953 | 1,995 | 62.56% |
| 常规 Shell OS | 1,051 | 305 | 1,754 | 520 | 1,192 | 33.10% |
| ALFWorld | 107 | 107 | 11 | 3,374 | 0 | 96.93% |

最后一列的分母是成对交付数加只交付返回数。按原始轨迹逐条核对，DB 有 589 次调用和 438 次返回，OS 有 490 次调用和 341 次返回，ALFWorld 两者各 1,562 次。DB 和 OS 原本就有 151 次和 149 次调用没有对应返回。每条已有返回都能定位到唯一且更早的调用。即使同一工具多次给出相同正文，也不会跨轨迹拼接。

| 面板 | 至少有一对的请求 | 至少一对倒序的请求 | 至少一条返回缺动作的请求 | 未通过且至少一条返回缺动作 |
| --- | ---: | ---: | ---: | ---: |
| DBBench | 127/148 | 106/148 | 127/148 | 30/37 |
| 常规 Shell OS | 105/148 | 75/148 | 106/148 | 12/21 |
| ALFWorld | 13/120 | 13/120 | 102/120 | 31/40 |

**复序能修复已交付动作与返回的相对位置，不能补齐只有一端的交互。** 例如 ALFWorld 只有 13 局能通过复序直接改变工具对内部的顺序。它还可能改变用户请求和其他消息的顺序。未通过的 40 局中有 31 局至少一次返回缺动作，通过的 80 局中也有 71 局。仅凭这些计数无法断言哪一条动作有用，更不能推算提分幅度。

复算沿用上节命令，只把 `REPORT` 指向 `$B/checkouts/evolution-cb90e55be4`，保持运行检出为 `bcaa263`。结果的 `delivery.paired` 和 `delivery.failed` 分别统计共同有效请求与其中推荐版未通过的请求。14 上原件目录为 `$B/receipts/product-v1-tool-links-cb90e55-p0UxJi`。

| 复核回执 | SHA-256 |
| --- | --- |
| `db.json` | `9459bb15f0efeaf04e3d47e66a6babe6e4278e29ede629f6884c697050507c1a` |
| `os.json` | `a9a0a2a24f7227c86d16a18d4b874f4bc358e3990180fbaa412f74fb952ada8f` |
| `alfworld.json` | `b79a7a9d88e2a5bad2aaf1ae753dcb80fdb183d6de14acfe7380020f929457ff` |

### 工具对在哪一步缺失

后续实验用[可选组装器对比成对交付、独立消息损失和连续任务](pair-delivery.md)，以下 v1 归因和原始协议保持不变。

**OS 的主要缺口发生在预算组装，ALFWorld 还需要检查组装前的召回。** 用 [1d32038](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/1d32038bfc999c3373c344f20210f231ec7e3454) 在 14 上对冻结的 v1 推荐版重放了同一批 421 次注入。按原适配器的 JSON 序列化规则，两端正文合计最长分别为 DB 1,837、OS 2,007、ALFWorld 1,955 个字符。单对可以放入 48,000 字符总预算，但其他更早入选的消息会消耗预算。

| 面板 | 已交付的一端 | 缺少另一端的次数 | 轮到另一端时剩余字符不足 | 预算组装前已缺失 | 达到条数上限，无法细分 |
| --- | --- | ---: | ---: | ---: | ---: |
| DBBench | 返回 | 1,953 | 1,382 | 11 | 560 |
| 常规 Shell OS | 返回 | 520 | 517 | 3 | 0 |
| ALFWorld | 返回 | 3,374 | 1,787 | 1,587 | 0 |
| DBBench | 动作 | 2,779 | 2,637 | 45 | 97 |
| 常规 Shell OS | 动作 | 1,754 | 1,746 | 8 | 0 |
| ALFWorld | 动作 | 11 | 11 | 0 | 0 |

分母沿用上节的共同有效请求，只看原始轨迹里两端都存在的工具交互。同一工具对在不同请求中分别计数。OS 只交付返回的 520 次中，99.42% 的对应动作曾被预算组装器计费，排到它时余额不足。ALFWorld 同一比例为 52.96%，另有 47.04% 在组装前已经缺失。只扩大字符预算无法找回这些动作。DB 有 12 个请求用满 160 条且未遍历完候选，无法确定尚未计费的动作或返回是在剩余排序中，还是更早就没入围。

**如何复核。** 只在离线 `--delivery` 中记录原格式计费回调第一次接触某个来源时的位置和成本。回调原样返回格式开销，检索配置和每步实际历史不变。按原顺序重算每条能否放入剩余预算，要求重算集合与 SDK 交付一致，计费位置吻合，并将遍历量与 `RecallTrace` 的 `ranked` 数核对。只保留汇总，不保存消息、调用 ID 或查询。若交付片段而非整条消息，则不能按此口径归因。

三列归因依次为 `over_budget`、`before_budget` 和 `unresolved_at_limit`，加在 `result_only` 或 `call_only` 后。前两列分别描述字符约束和组装前的缺口，无法据此断言某条证据有用，也无法区分具体是哪条检索通道漏召。三项的总体及未通过子集都核对了三列之和，原始交付与工具对统计不变。没有增设任务专用规则或调高产品预算。

复算沿用[历史轨迹交付命令](#在线任务的历史轨迹交付)，只将 `REPORT` 改为 `$B/checkouts/evolution-1d32038bfc`。14 上三项串行离线复核合计约 22 分 10 秒，不含生成、判分或工具执行。原件目录为 `$B/receipts/product-v1-tool-links-1d32038-i7FE8a`。

| 复核回执 | SHA-256 |
| --- | --- |
| `db.json` | `b55ebbd6fc6f53a08a2bfae47ffd86c721f3f97713f6e4aae236df6670d406d7` |
| `os.json` | `ace1a6a4971446605352d0c1cc4ea81ae91f831f1db13d8605e0e49efa552652` |
| `alfworld.json` | `4370479cf572e69a7e17c4fccd2d03a950f9ac9a95c2367a8602f7513b2a1031` |

### 相邻发言的缺失与顺序

2026-12-14 在 14 服务器用 [347486c 的交付复核器](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/347486c2039b9ab47bd84813594ef2e0e2d53235/benchmarks/audit_delivery_order.py)复查产品 v1。以每次共同有效请求的原始可见历史为准，先取同一会话内相邻的两条消息，再核对 SDK 实际交付的引用、区间、正文摘要与位置。LoCoMo 只要求说话人发生切换，两个人的发言不一定互为问答。LongMemEval-S 只数用户发言紧接助手回复的情形。没有用题型、标注证据或答案确定相邻关系。

| 面板 | 请求数 | 只交付前一条 | 只交付后一条 | 两条完整但倒序 | 正序但被隔开 | 正序且相邻 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 114 | 12,313 | 11,215 | 2,647 | 2,667 | 40 |
| LongMemEval-S | 119 | 1,618 | 1,327 | 527 | 478 | 78 |

两项均未出现两条都入选但区间残缺的情况。表中只计至少交付一条的相邻发言对。未交付任何一条的分别有 37,894 和 25,033 对，另排除跨会话的 1,394 和 1 对。同一条消息可以与前后两条分别成对。同一份历史下的不同问题也会重复计数，不能当成独立样本。

**复序能处理的范围。** LoCoMo 有 23,528/28,882 对只交付一侧，LongMemEval-S 有 2,945/4,028 对只交付一侧。两条都交付时，倒序分别占 2,647/5,354 和 527/1,083。按会话恢复先后可以修正这部分相对顺序。跨会话穿插的位置仍然保留，因此不能保证相邻，也无法补入未选正文。邻近发言可能与问题无关。这些比例描述输入结构，不能视为漏召率、错因或预计提分。

**复现。** 14 上独立按引用在实际交付中的位置重算，两张计数表逐项一致。仅做离线统计，未运行新的召回策略或请求模型。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-347486c203"
test "$(git rev-parse HEAD)" = 347486c2039b9ab47bd84813594ef2e0e2d53235
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks
T=$(mktemp -d "$B/receipts/dialogue-turns-XXXXXXXX")
"$B/venv/bin/python" benchmarks/audit_delivery_order.py --root "$B" \
  --panels locomo longmemeval-s-lexical > "$T/turns.json"
echo "9e5aad8aa44a11df82531b683ab376d5fd2b4e63605ae31fd9d7fb8a2236ced9  $T/turns.json" | sha256sum -c -
```

### 同会话复序能影响哪些交付

先核对现有产品交付能否通过顺序变化影响答题。这里只读 `bcaa263` 的回执和原生审计，没有调换证据后重新答题，未新增任何模型请求。根据 [402d995 的离线复核](audit_delivery_order.py)，同一会话中较晚的已选来源排在较早来源之前时，计为一题存在倒序。比较的是宿主写入的消息或文档块序号，与事实生效时间无关。多段会话相互穿插不计倒序。

| 面板 | 有效题 / 历史组 | 至少两条同会话证据 | 存在倒序 | 原顺序已正确的错题 / 全部错题 | 固定其余得分时的最高值 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 114 / 8 | 114 | 114 | 0 / 13 | 100% |
| LongMemEval-S | 119 / 119 | 119 | 119 | 0 / 11 | 100% |
| EventQA 64K | 120 / 3 | 120 | 57 | 2 / 2 | 98.33% |
| EventQA 完整长度 | 500 / 5 | 500 | 238 | 49 / 91 | 90.20% |
| FactCon 单跳 262K | 100 / 1 | 100 | 48 | 34 / 59 | 66% |
| FactCon 多跳 262K | 100 / 1 | 100 | 41 | 59 / 99 | 41% |
| ReDial | 200 / 1 | 200 | 173 | 22 / 174 分的损失 | Recall@5 为 89% |
| InfBench | 100 / 99 | 100 | 54 | 42.17 / 90.78 分的损失 | F1 为 57.83% |

最后一列假设只有存在倒序的题可以改变，这些题全部满分且其余题保持原始分数。按每题满分 1 计算，最高均分等于 1 减去未倒序题的总损失除以全部有效题数。ReDial 和 InfBench 按原始连续得分计算，表内损失是每题与满分之差的累加。历史组按完整输入统计，LongMemEval-S 有共享片段，见上文的相关性复核。

- EventQA 64K 的两个错误都已经按原文顺序交付。只动顺序还可能影响 57 个当前已答对的问题。FactCon 单跳即使在上述乐观假设下也只到 66%，低于已有公开快照的 78%。快照的回答模型和协议不同，不能据此计算同条件差距。
- 对话交付普遍包含倒序，涉及标注证据的倒序却少得多。例如 LoCoMo 完整交付标注消息的 89 题中，仅 2 题的同会话标注消息倒序。这份统计没有证明题目因倒序答错。相同交付下模型回答也可能波动，参见 [Persona 开发复测](evaluation-tiers.md#整套-quick-第二轮实测)。
- 表中只覆盖已有逐条来源顺序、且已完成原生复核的八项。Persona v1 只存来源集合，在线环境使用连续交互，两者都不能用这套方法直接估算。没有合并重复历史或将以上假设值登记为产品成绩。

14 上用下面的命令重算前七项。第八项另见 [InfBench 复算命令](#infbench-摘要全量复验)。保留原文和身份检查，在确定分组后才计入得分。结果不回传给检索或组装策略。

```bash
B="$HOME/best-memory-eval"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1
"$B/venv/bin/python" benchmarks/audit_delivery_order.py --root "$B" \
  --panels locomo longmemeval-s-lexical eventqa eventqa-full factcon-sh262k factcon-mh262k redial
```

14 上的 `$B/receipts/product-v1-delivery-order-v1.json` 记录每项原始回执、审计和脚本指纹，文件 SHA-256 为 `d9d45ddbac6053469a2ab5f6bd73f8c1f2913b7c774fe270a65ac65a399be779`。

可选的 `session.compose` 和 `session.passages` 从 `8b4c38d` 起对已知会话中的缺序项保留整组原序。未知会话的来源保留原位，其他会话按各自有效位置处理。默认推荐版没有启用这两个插件。14 上以该版本执行 `--evidence-only --rotation 2026-W50 --jobs 2`，43.207 秒完成 30 题，复用 19,110 段正文，未调用生成或裁判。两个面板的题单、交付指纹及命中数均与[首轮离线记录](evaluation-tiers.md#首轮耗时校准)一致。原件 `$B/receipts/tiers-quick-evidence-8b4c38d/summary.json` 的 SHA-256 为 `57fda0cfdd512d89b6b3d82f2f4aaf6a5b2716564e3e9a41777009093366f460`。

## 渐进搜索未通过验收

14 上的冻结版 `bcaa263` 已结束。按 `product-v1.json` 检查协议并用 `product_report.verify_audit` 对齐 110 组原始与审计记录，只有 35 组两侧有效。72 组双侧连接失败，另 2 组推荐版连接失败，1 组 BM25 的判分无效。两侧共 **146 个 APIConnectionError 记录**，不代表 HTTP 请求尝试次数。下表只描述可配对历史，失败集中时不能外推到全部任务。

| 35 组，268 步 | BM25 | 推荐版 | 推荐版减 BM25，按组重抽的 95% 区间 |
| --- | ---: | ---: | --- |
| SR，末题正确 | 16/35 | 15/35 | −2.86 个百分点 [−22.86, +17.14] |
| PS，逐组进度等权 | 15.686% | 15.731% | +0.045 个百分点 [−4.35, +4.28] |

末题推荐版独赢 6 组、独输 7 组，9 组都对，13 组都错。旧答案提取协议和有效组数都不符合新验收，保留 `product_report.sequence_report` 的 100 组门槛。不能用 268 个相关步骤补齐组数，不能用新版原生答案替换旧轨迹。原件位于 14 的 `~/best-memory-eval/receipts/`。

- `product-v1-search-dev.json` SHA-256 为 `eed4b63dca92a0a8090fc6f1b060de2287b7dcb05fb99414db8b0203ea82c1ec`。
- `product-v1-search-dev-audit.json` SHA-256 为 `01c6d27da6d02b5a1164b2eec495615c3b1df545288ef4c1729c129e0ec64bbb`。

[超长来源开发回放](evaluation-tiers.md#超长来源开发回放)只把已发生的历史作为输入。该实验与本表分开记录。

## 冻结和晋升规则

1. 所有产品臂使用同一次提交、同一个 SDK 配置、`qwen38_27b_junlian_tp4`、相同 E5 快照、48,000 字符和 160 条上限。配置 SHA-256 为 `f7639721a6bc79c2e8e3d99e1c6535c659889a03938a7b4046487c26cc4f8fd9`。模型服务只提供模型名，未提供权重摘要，无法断言网关背后的权重永不变化。E5 清单和文件逐项校验。回答、工具和裁判的协议预算按各官方任务确定并在双臂保持一致。
2. 只向 SDK 提交原始可见来源、授权范围和实际查询。评测入口处理输入格式、可见范围、任务交互、传输预算、判分和日志。不得读题型、榜名、标签、答案、标准证据来决定召回策略。在线任务只在已有有效交互后写入可见历史，不按对错挑轨迹。原生对照保留自己的机制。任何模型或预算变化、隐藏重排、扩展、交付过滤和额外选材均不进入 v1。单独记录失败、重试和证据哈希。确实无法从日志计数的调用记为未知。
3. 优先官方划分。可自由切分的新语料按用户、完整历史、文档或任务环境去重并固定 60/20/20 开发、验证、测试。已有开发或反复接触的留出均归公开复验。共同背景、同一文档的不同长度和相同环境不得冒充独立新样本。在线任务有跨题状态，按表或场景给出的区间仅供描述。每个任务至少 100 个共同有效题且完成冻结面板，另报有效组数、失败、原生指标和检索耗时。缺少额外独立组时明确保留局限。
4. 长任务保持原提交、原始回执和判分协议，开发在独立 Git 检出和新目录并行进行。每轮只改一个通用因素，先做同输入、同预算的离线回放，再做[小样配对和轮换回归](evaluation-tiers.md#开发循环)。超长来源区间交付和会话复序分开验证。复序实验只在末端组装器外加 `SessionComposer`，在同一批入选证据中、同一空间与连接下、同一非空会话内按唯一序号恢复原序。保留其他会话的槽位，缺序、重复序或排序后超预算时保留相关度顺序。两臂核对同一版本、区间和证据集合。不得通过新增或删除候选实现调序。[开发档配对命令和检查](evaluation-tiers.md#同会话复序实验)单独记录固定输入与可能分叉的在线轨迹。
5. 在上述消融开始前固定晋升门槛。按原生主指标的 0 到 1 量纲，至少两个不同任务族在未调参的验证集上点估计提升，且各自成组配对 95% 区间下界大于 0。任何已覆盖任务退化超过 1 个百分点，或完整性、跨组隔离、预算检查失败，均不晋升。证据不足或局部受益时保留可选插件。通过验证后再锁定版本，在未接触的最终留出只验证一次。任何公开 SOTA 结论还需可比的官方协议、完整分母和竞争对手结果。

## 在 14 服务器复现

评估和复核使用各自的干净检出。运行器与检索回放都从冻结的运行检出导入，汇总与 Persona 评分脚本可从较新的报告检出执行。每次新运行使用单独目录。终端在运行时提示输入模型凭据，命令、回执和 Git 中都不填入凭据。上述面板使用同一固定服务地址。以下变量需指向 14 上已配置的服务和资产。

```bash
set -eu
B="$HOME/best-memory-eval"
RUN="$B/checkouts/evolution-bcaa263105"
REPORT="$B/checkouts/evolution-ab4af3345d"
cd "$RUN"
test "$(git rev-parse HEAD)" = bcaa2631053753a65fa39a0b72c787f57ff56cb6
V="$B/venv/bin/python"
E="$B/models/multilingual-e5-small"
DIR=$(mktemp -d "$B/receipts/product-repeat-XXXXXX")
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
model=(--model qwen38_27b_junlian_tp4 --base-url "${MODEL_ENDPOINT:?set MODEL_ENDPOINT}")
sdk=(--embedding-dir "$E" --budget 48000 --limit 160)
U="$B/upstream/MemoryAgentBench"
C="$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_64k.yaml"
D="$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet"
P="$B/receipts/memoryagentbench-eventqa-panels-v1.json"
R="$DIR/eventqa"
"$V" benchmarks/official_memoryagentbench.py --upstream "$U" --dataset "$D" --config "$C" \
  --panels "$P" --split dev --count 120 --baseline bm25 --candidate recommended \
  "${model[@]}" "${sdk[@]}" --output "$R.json"
"$V" benchmarks/merge_memoryagentbench_shards.py --panel "$P" --split dev --receipt "$R.json" \
  --verify-retrieval "$E" --regrade "$U" "$C" "$D" --output "$R-audit.json"
"$V" "$REPORT/benchmarks/product_report.py" eventqa "$R.json" "$R-audit.json"
```

### 对话、个性化、数据库和旅行

下列命令沿用上一段的变量。检出与环境应分别匹配各自协议，输出目录使用本次的 `DIR`。保留 Omni 官方题面和评分，Persona 采用官方 MCQ 选项、历史和判分。网关只接受开头的 system 角色，因此按原文将末尾 MCQ 指令追加到两臂最后一条用户消息。

```bash
O="$B/upstream/OmniMemEval-ff13e4a5"
for K in locomo longmemeval-s; do
  P="$B/receipts/omni-$K-panels-v1.json"
  if [ "$K" = locomo ]; then
    D="$O/data/locomo/locomo10.json"
    A="$B/assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz"
    other=(--baseline cachly-public --published-archive "$A")
    audit=(--archive "$A")
  else
    D="$B/data/longmemeval-official/longmemeval_s_cleaned.json"
    other=(--baseline lexical)
    audit=()
  fi
  PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" benchmarks/omni_dialogue.py \
    --kind "$K" --dataset "$D" --omni "$O" --panels "$P" --count 120 --concurrency 1 \
    --candidate recommended "${other[@]}" "${sdk[@]}" "${model[@]}" --output "$DIR/$K.json"
  PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" benchmarks/replay_omni_contexts.py \
    --receipt "$DIR/$K.json" --panels "$P" --dataset "$D" --omni "$O" "${audit[@]}" > "$DIR/$K-audit.json"
done
persona=(--upstream "$B/upstream/PersonaMem-v2-d29d91d0" --persona "$B/data/persona-v2"
         --ledger "$B/data/official-val-ledger-v2.json")
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
"$V" benchmarks/official_persona.py "${persona[@]}" "${sdk[@]}" "${model[@]}" --count 120 \
  --answer-thinking --answer-max-tokens 8192 --concurrency 1 --output "$DIR/persona.json"
"$V" "$REPORT/benchmarks/replay_persona.py" "${persona[@]}" --receipt "$DIR/persona.json" \
  --output "$DIR/persona-audit.json"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
db=(--agentbench "$B/upstream/AgentMemoryBench" --dataset "$B/data/agentbench-db-native/standard.jsonl"
    --panel "$B/receipts/agentbench-db-panel-v1.json"
    --image sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63)
"$B/dbbench-venv/bin/python" benchmarks/official_dbbench.py "${db[@]}" --baseline skill_nudge \
  --memory-profile recommended "${sdk[@]}" "${model[@]}" --output "$DIR/db.json"
"$B/dbbench-venv/bin/python" benchmarks/replay_dbbench.py "${db[@]}" --tasks-per-fixture 30 \
  --receipt "$DIR/db.json" --output "$DIR/db-audit.json"
export PYTHONPATH="src:benchmarks:$B/arena-deps"
travel=(--upstream "$B/upstream/MemoryArena"
        --dataset "$B/data/memoryarena-da1a37c8/group_travel_planner/data.jsonl"
        --panel "$B/receipts/memoryarena-travel-panels-v1.json")
"$B/omni-venv/bin/python" benchmarks/official_memoryarena_travel.py "${travel[@]}" \
  --memory-profile recommended "${sdk[@]}" "${model[@]}" --output "$DIR/travel.json"
"$B/omni-venv/bin/python" benchmarks/merge_memoryarena_shards.py --task travel "${travel[@]}" \
  --receipt "$DIR/travel.json" --output "$DIR/travel-audit.json"
for name in persona locomo longmemeval-s db travel; do
  panel=$name
  if [ "$name" = longmemeval-s ]; then panel=longmemeval-s-lexical; fi
  "$V" "$REPORT/benchmarks/product_report.py" "$panel" "$DIR/$name.json" "$DIR/$name-audit.json"
done
```

`product_report.py` 对比完整协议摘要，只忽略存放原生日志的目录名。统计按同一提交、实际配置指纹和面板分别进行。先用冻结提交对应的原生脚本做复核，再给汇总工具传原始回执与审计路径。运行中、缺少原生复核、少于 100 对和被篡改的输入不会产出产品成绩。模型调用数指已记录的答题和裁判尝试，包含已保存的重试，DB 对手的技能整理另计。Travel 的原生回执未提供完整调用计数时记为未知。

自 `ab4af33` 起，旅行产品报告用 `group_unit=itinerary` 标出重抽单位。`groups` 统计有效起始行程数，`valid_task_groups` 统计有效任务组数。逐人通过率与原生指标不变。汇总时从默认资产根校验官方输入，换目录需传 `--root "$B"`。在 14 上用历史研究回执验证，开发 20 组和旧留出 21 组各对应 18 份行程，复算区间与[历史原件分析](native-holdout-20261212.md#memoryarena)一致。上述 v1 原命令只复现旧开发批。新正式运行用[按行程隔离的三阶段入口](evaluation-tiers.md#分阶段运行旅行-full)。

其他原生入口中，`official_memoryarena_math.py` 同样传入 `--memory-profile recommended` 和 SDK 参数。Shell OS 和购物入口传入该选项和 `--embedding-dir`，使用固定预算。渐进式搜索改用原生 `--embedding` 路径，显式传入 `--budget 48000 --limit 160`。所有扩展任务必须另行固定题组与原生复核协议。原有轨迹切片、模型选择和任务经验参数不参与运行。

### ALFWorld 与常规 Shell OS

两个面板在同一提交和配置下运行。ALFWorld 首轮使用 74 个场景中的 120 局游戏。Shell 采用已冻结的 150 道常规开发任务，沿用隔离、无网络、无宿主挂载的官方任务环境。报告保守地将共用记忆的 Shell 轮次视作一条连续轨迹，不给出虚假的独立题目区间。ALFWorld 按场景计算描述性区间，跨场景共享在线状态仍限制独立性。

复核脚本根据保存的首轮请求指纹逐题重新召回，然后只写入当题可见消息，完全不向 BestMemory 提供评分和成功标签。ALFWorld 还会调用原生环境逐局复核。Shell 核对原生运行记录、执行顺序、动作数量和首轮注入，不重新执行保存的命令。两者的验证深度不同。DBBench 另行回放 SQL 动作。新启动的面板执行以下命令。运行版本与汇总版本分别固定，`-P` 让复核器优先导入运行时原始检出的代码。

```bash
cd "$RUN"
A=$B/assets/alfworld-native-python39
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$REPORT/benchmarks"
alf=(--agentbench "$B/upstream/AgentMemoryBench" --worker-python "$A/venv/bin/python"
     --worker-root "$A/worker" --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json")
"$V" benchmarks/official_alfworld.py "${alf[@]}" --split train_valid --count 120 --seed alfworld-online-v1 \
  --memory-profile recommended --baseline skill_nudge "${sdk[@]}" "${model[@]}" --output "$DIR/alfworld.json"
"$V" benchmarks/replay_alfworld.py "${alf[@]}" --receipt "$DIR/alfworld.json" --workers 2 \
  --output "$DIR/alfworld-native.json"
"$V" -P "$REPORT/benchmarks/replay_product_history.py" alfworld --receipt "$DIR/alfworld.json" \
  --games "$B/upstream/AgentMemoryBench/data/alfworld/train_valid.json" --embedding "$E" \
  --native "$DIR/alfworld-native.json" --output "$DIR/alfworld-audit.json"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps:$REPORT/benchmarks"
"$B/dbbench-venv/bin/python" benchmarks/official_os_interaction.py \
  --agentbench "$B/upstream/AgentMemoryBench-os-9dfda8de" --panel "$B/receipts/agentbench-os-panels-v1.json" \
  --split dev --memory-profile recommended --embedding-dir "$E" "${model[@]}" --output "$DIR/os.json"
"$B/dbbench-venv/bin/python" -P "$REPORT/benchmarks/replay_product_history.py" os \
  --embedding "$E" --receipt "$DIR/os.json" --output "$DIR/os-audit.json"
"$B/dbbench-venv/bin/python" -P "$REPORT/benchmarks/replay_product_history.py" db \
  --embedding "$E" --receipt "$DIR/db.json" --output "$DIR/db-injection.json"
for name in alfworld os; do
  "$V" "$REPORT/benchmarks/product_report.py" "$name" "$DIR/$name.json" "$DIR/$name-audit.json"
done
```

### MemoryAgentBench 的五个全量面板

沿用上文的运行检出、报告检出和新建结果目录。每行依次指定面板名、官方配置和题数。全量面板以公开开发复验登记，不能拿首次判分或跨长度重合样本做新的盲测。InfBench 按原生摘要裁判的三次判定聚合，双方使用同一 JSON 传输及输出上限。评分依据和模型输入与召回选择隔离。ReDial 和 InfBench 报原生连续分数，不转成二元正确率。

```bash
cd "$RUN"
U="$B/upstream/MemoryAgentBench"
G="$B/data/memoryagentbench-7ea06698"
export PYTHONHASHSEED=0 PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
panels=(
  'factcon-sh262k Conflict_Resolution/Factconsolidation_sh_262k.yaml 100'
  'factcon-mh262k Conflict_Resolution/Factconsolidation_mh_262k.yaml 100'
  'redial Test_Time_Learning/Recsys/Recsys_redial_full.yaml 200'
  'infbench Long_Range_Understanding/InfBench_sum.yaml 100'
  'eventqa-full Accurate_Retrieval/EventQA/Eventqa_full.yaml 500'
)
for item in "${panels[@]}"; do
  read -r K relative N <<< "$item"
  P="$B/receipts/product-v1-$K-dev-panel.json"
  D="$G/${relative%%/*}-00000-of-00001.parquet"
  C="$U/configs/data_conf/$relative"
  R="$DIR/$K"
  judge=()
  if [ "$K" = infbench ]; then judge=(--judge-json --judge-max-tokens 8192); fi
  "$V" benchmarks/official_memoryagentbench.py --upstream "$U" --config "$C" --dataset "$D" \
    --baseline bm25 --candidate recommended --panels "$P" --split dev --official-full --count "$N" \
    "${sdk[@]}" "${model[@]}" "${judge[@]}" --output "$R.json"
  "$V" benchmarks/merge_memoryagentbench_shards.py --panel "$P" --split dev --receipt "$R.json" \
    --verify-retrieval "$E" --regrade "$U" "$C" "$D" --output "$R-audit.json"
  "$V" "$REPORT/benchmarks/product_report.py" "$K" "$R.json" "$R-audit.json"
done
```

若面板结算后不足 100 对，仅允许对有基础设施错误的配对做一次原协议整对重试。保留原件，在副本继续，双臂一起重跑，已有效配对不得替换。运行 `verify_pair_recovery.py 原件 副本` 后对副本重新完整复核，仍不足 100 对则只记失败。在线状态相互依赖的其他评估不使用此规则。

### MemoryArena 推理、购物和渐进式搜索

**渐进搜索 v1 有协议限制。** 末次模型返回仍有工具调用时，旧适配器把空串交给记忆和裁判。22 组快照中 21 组共同有效，每侧 156 步。两侧共 54 步按官方规则能取到先前文本，另有 18 步官方会使用整份结果。v1 原件和下方运行命令均保留在原版本上，离线合并可使用 `71e8086`。正式比较须另用[新协议](omni-protocol.md#渐进搜索原生答案与上下文上限)从起始状态执行整个面板。禁止直接替换已写入后续历史的答案。另一项[旧区间研究](memoryarena-search-spans-dev-report.md)使用不同候选和预算，不能填入产品结果。

这三项在 14 上均为单分片开发轮。原生方法名 `best-memory-hybrid` 由适配器保留，实际装配由 `evaluation.config_sha256` 和 `memory_profile`（搜索为 `candidate_memory_profile`）共同核对。SDK 版本、选材和预算与其他面板相同。所有原生动作、观察和裁判输出都保留在原运行目录。下列命令使用篇章、商品类别和查询组划分好的开发面板，分别启动时运行上文公共变量设置。

| 面板 | 计入 100 对门槛的单位 | 官方指标与复核 |
| --- | --- | --- |
| math | 数学和物理合计 217 个会话，30 篇论文 | 一篇任一臂无效则整篇剔除。先算每篇的末题成功和平均进度，再对论文等权平均。逐会话核对原始动作、请求指纹及裁判日志，数学和物理分别保留统计。物理单项不足 100 题 |
| shopping | 90 组各 6 步，共享首步后最多 450 步 | 复核共享首步、每次可见记忆交付与奖励。官方 SR 计算全组六步均成功的组占比，PS 计入首步在内的六步平均奖励。成组区间按 3 个商品类别抽样，独立性很有限 |
| search | 110 个完整查询组，含 807 个子题和最终题 | 只以共同有效组计数，SR 看最终题，PS 对组内进度等权平均。复核原生搜索日志和逐步判断。两侧共用相同传输预算，原始工具返回完整保留 |

差值和成组区间使用 PS。原始回执没有完整记录所有模型调用尝试，汇总将调用数记为 `null`，不以任务步数替代。购物回放使用含 [756ebd7](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/756ebd7dbe323e6b07df4ccc49121a1c6f9f8eb1) 修正的报告检出。回放读取原协议的装配选项，另外核验 SDK、适配器、运行器和嵌入模型摘要。旧研究回放继续使用其对应版本。

```bash
cd "$RUN"
U="$B/upstream/MemoryArena"
D="$B/data/memoryarena-da1a37c8"
V="$B/omni-venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/arena-deps"
P="$B/receipts/memoryarena-math-physics-panels-v1.json"
R="$DIR/math"
reasoning=(--upstream "$U" --dataset "$D/formal_reasoning_math/data.jsonl"
           --physics-dataset "$D/formal_reasoning_phys/data.jsonl" --panel "$P")
"$V" benchmarks/official_memoryarena_math.py "${reasoning[@]}" --split dev \
  --memory-profile recommended --no-reasoning-thinking "${sdk[@]}" "${model[@]}" --output "$R.json"
"$V" benchmarks/merge_memoryarena_shards.py --task math "${reasoning[@]}" \
  --receipt "$R.json" --output "$R-audit.json"
"$V" "$REPORT/benchmarks/product_report.py" math "$R.json" "$R-audit.json"

A="$B/assets/memoryarena-shopping-46120a5c"
P="$B/receipts/memoryarena-shopping-panels-v1/panel.json"
R="$DIR/shopping"
shop=(--upstream "$U" --panel "$P" --assets "$A" --embedding-dir "$E")
"$V" benchmarks/official_memoryarena_shopping.py "${shop[@]}" --split dev \
  --assets-sha f2fe15599b0fe6e7ec1db3ebb47634bf3a84088e24413f93a279f0b4bbb369a1 \
  --worker-python "$B/assets/memoryarena-shopping-python39/bin/python" \
  --memory-profile recommended "${model[@]}" --output "$R.json"
"$V" "$REPORT/benchmarks/audit_memoryarena_shopping.py" "${shop[@]}" \
  --receipt "$R.json" --output "$R-audit.json"
"$V" "$REPORT/benchmarks/product_report.py" shopping "$R.json" "$R-audit.json"

V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
A="$B/assets/memoryarena-browsecomp-b27b02bc"
P="$B/receipts/memoryarena-search-panels-v1"
R="$DIR/search"
"$V" benchmarks/official_memoryarena_search.py --upstream "$U" --panels "$P" \
  --assets "$A" --index "$A/e5-index" --embedding "$E" --tokenizer "$A/qwen3-tokenizer.json" \
  --baseline bm25 --budget 48000 --limit 160 --memory-profile recommended \
  --split dev "${model[@]}" --output "$R.json"
"$V" benchmarks/merge_memoryarena_shards.py --task search --upstream "$U" \
  --dataset "$D/progressive_search/data.jsonl" --panel "$P/panel.json" \
  --receipt "$R.json" --output "$R-audit.json"
"$V" "$REPORT/benchmarks/product_report.py" search "$R.json" "$R-audit.json"
```
