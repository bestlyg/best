# 迁入 Best 主仓后的首轮验证

2026-12-23，BestMemory 的持续研发、评估协议和入口从独立 `bestlyg/best-memory` 迁入 `bestlyg/best` 的 `packages/memory`。SOTA 研发保持只使用 Python。本页记录迁移本身和迁移后首轮同环境检查，不改变任何历史结论的身份。

## 迁移范围

| 内容 | 位置 | 说明 |
| --- | --- | --- |
| Python 引擎 | `packages/memory/python/src/best_memory` | 迁移基线为独立仓 `116c43af`，含 `ObservationApplicability` 与 `qwen38-27b` 预设 |
| 持续目标 | [GOAL](../GOAL.md) | 目标正文随仓库维护，新增迁移章节 |
| 评估协议与回执 | [benchmarks](README.md) | 原生档位、竞品池、冻结题单和逐任务报告 |
| 统一入口 | [scripts/eval.py](../scripts/eval.py) | 本地与 24 共用；远端发送已提交 HEAD 的 Git bundle |
| 评估资产 | 24 的 `$HOME/best-memory-eval` | 数据、权重、依赖和历史回执不进入仓库 |

主仓路径差异只影响入口，不影响冻结身份：

- 评估检出主仓后进入 `packages/memory` 再运行原生入口。
- `PYTHONPATH` 增加 `../vfs/python/src`，因为 BestMemory 依赖 BestVFS。
- 本地 `results/` 和 SQLite 文件不提交。

## 迁移验收

- `pnpm run test:memory`：Python **412** 项、Node 套件和跨语言用例通过，共 **419** 项 Python 用例加 **39** 项子测试。
- 远端预检 `--prepare-only --panels locomo`：`locomo: ready`，检出提交 `272d7e4`。
- 预检与正式运行都只读已提交代码，密钥经独立 SSH 标准输入传入，未写入仓库或回执。

## 首轮同环境检查

### PersonaMem-v2

| 轮次 | 提交 | 分母 | Full Context | `qwen38-27b@1.0.0` | 胜平负 | 回执 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| 日常 5 题 | `272d7e4` | 5/5 | 3 | 2 | 0 / 4 / 1 | `manual-Tekrc810` |
| 候选 20 题 | `01ae9fc` | 20/20 | 10 | 10 | 3 / 14 / 3 | `manual-shUasDkv` |

两轮只验证迁移链路。日常轮少答对 1 题，候选轮与对照持平；双方正误差异集中在 `ask_to_forget` 与 `stereotypical_pref`。主对照 MemOS OSS 未在本轮运行，暂不判定 SOTA。

在线延迟（候选 20 题）：召回含排序与组装 P50 **79 毫秒**、P95 **约 300 毫秒**；形成与索引 P50 约 **26 秒**，属后台路径。

### LongMemEval-S

沿用独立仓冻结协议与原生 MemOS OSS 配对，新增三段历史。每段沿用同一候选、辅助模型、准入和判分，只有历史范围不同。

| 历史 | 计划 | 有效 | 对照 | 候选 | 胜 / 负 | 未纳入 | 回执 SHA-256 |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| 16–25 | 10 | 7 | 7 | 7 | 0 / 0 | 3 题 `formation:QdrantNotReady` | `41d7d70d` |
| 26–30 | 5 | 5 | 3 | 3 | 1 / 1 | 无 | `a2ea7942` |
| 31–35 | 5 | 5 | 5 | 4 | 0 / 1 | 无 | `f30da707` |
| 36–40 | 5 | 5 | 4 | 4 | 0 / 0 | 无 | `13e29ef2` |
| 41–45 | 5 | 5 | 4 | 5 | 1 / 0 | 无 | `502f278a` |

五段新增 **27** 个共同有效配对。加上此前公开开发轮的 **15** 对，LongMemEval-S 累计 **42** 对：对照 **35**、候选 **35**。按 100 对门槛还差 **58** 对，继续按历史顺序补齐，正式留出封存。46–55 两段已在 24 启动。

16–25 段两侧在 **7** 份发生变化的历史上答题一致，逐题判分无不一致；差异全部来自同分母下的个别题。31–35 的唯一负题已在下面单独归因。41–45 是首次出现候选单段全对的段落，36–40 与对照持平。

### LoCoMo

用统一预设准备完整公开开发历史的候选上下文：归档包含 `1307/1307` 份原生上下文，缺档 0（回执 `locomo-unified-full-public-K174p0HC`）。在 24 用主仓 `fea401a` 的原生评分入口复核全部 8 段历史时，实际可进入配对的候选正文为 **1303/1307**：`conv-43`、`conv-48` 各排除 1 题，`conv-47` 排除 2 题，四题均因留有 `vector_query_timed_out` 记录。虽然每题仍交付 160 条证据，端到端召回耗时为 4.55–7.64 秒，但条数达标不能代替向量通道成功；分阶段记录显示四题的 `vector.embedding` 为 4.00–7.21 秒，均未出现向量索引检索阶段计时；其中一题还花了 2.59 秒排序。应先区分查询编码耗时与后续排序，不应把端到端超时归给向量索引，也不能仅凭这份记录区分编码服务排队与实际计算。以未标注向量超时的 1303 题作参照，按最近秩计算，向量编码 P50/P95/P99 为 161/2357/2960 毫秒，排序为 370/2498/2953 毫秒；两阶段均有长尾。按同一批样本的最近秩 P95，完整召回超过 3298 毫秒（阈值取整展示）的 65 题中，30 题超过编码 P95，26 题超过排序 P95，只有 5 题同时超过；14 题两者均未超过。两种长尾并不总出现在同一题，不能相加阶段 P95，也不能假定只优化编码会同比改善完整召回 P95。按历史拆分，`conv-50` 和 `conv-49` 分别贡献 27/158 与 16/156 个长尾样本，合计占 65 个长尾样本中的 43 个；首段 `conv-26` 为 0/152。首段可用于验证评分链路，但不宜单独代表整池的召回时延。归档可回读不等于符合原生配对条件；保留 1307 题计划分母，不把这四题算为有效配对或候选答错。在 24 复核了后续原生配对的输入：冻结题单与官方数据文件均匹配归档协议中的摘要；1307 个归档题目键无重复，与开发题单及归档的实际抽样题单完全一致。本轮不答题、不判分，准确率由后续原生配对结算。在线召回含排序与组装 P50 **1079 毫秒**、P95 **3355 毫秒**、P99 **5108 毫秒**，形成与索引 P50 **21.5 秒**、P95 **635 秒**（八份历史首次写入）。

在 24 核对了[历史原生复判](sota-reference.md#locomo-在途原生检索的离线复核)的最终回执摘要：冻结 `cc376fc3` 的公开开发对照计划 120 题、检索排除 3 题、尝试评分 117 题，其中评分无效 12 题、共同有效 **105** 对（在 24 用 `--coverage` 复算），统一预设 **88/105**、MemOS OSS **79/105**（+8.57 个百分点，20 胜、74 平、11 负，精确配对检验 `p=0.150`）。按 120 道计划题复算，15 个未成为共同有效配对的题若全部假设为候选落后或全部假设为领先，净差范围为 **−5.00 至 +20.00 个百分点**；这是缺失结果的情形界限，不是置信区间。若只看实际进入评分的 117 题并保留已知单侧判分，原生独立审计的情形界限为 **+5.98 至 +17.09 个百分点**；不含检索排除的三题。若保留已知的单侧判分，再将三道检索排除题按最坏／最好情形计入 120 道计划题，界限为 **+3.33 至 +19.17 个百分点**（24 按原生审计回执复算）。这比完全忽略单侧判分的 **−5.00 至 +20.00** 更紧，两个区间的假设不同。历史小批已达到 100 对开发样本门槛，但不等于完整 1307 题归档已有原生评分，也不是正式留出结果；在 24 按冻结题目键复核，历史 120 道计划题全部落在完整归档中（首段 `conv-26` 重叠 13 题），其余 1187 道不在历史计划内。两批候选配置、预算、数据和辅助模型清单摘要相同。逐题重建首段重叠题后，13/13 份候选正文均匹配历史入模摘要，其中 12 道有有效候选判定。将复核扩大到历史批次全部 117 道已尝试题，**117/117** 份候选正文与历史入模摘要一致，其中 **114** 道有有效的历史候选判定。该结果只核对候选侧正文，不据此直接复用评分。现有 `--reuse-memos-from` 要求归档竞品检索与目标分片的冻结题序和完整历史契约匹配；24 上旧 120 题竞品检索与 `conv-26` 的 152 题仅交集 13 题，首段缺 139 题，旧回执另含 107 道段外题。因此旧回执不能直接传给首段复用入口，首段应按已冻结的完整历史重新准备原生对照。因此完整批与历史批必须分列；重叠题不能重复计入共同有效分母，也不能称完整批为独立验证。另在 24 的 `phase1-frozen-winners-X21K24gP` 下找到并核验[较早完整历史批次](sota-reference.md#omnimemeval-对话)的两个已登记审计摘要：冻结 `724b66b` 的 1307 题均已尝试，**1151 对有效**，候选 **971/1151**、MemOS OSS **871/1151**（+8.69 个百分点）；另一份 MemOS 前置检索审计覆盖 8 段历史、**1307/1307** 条，绑定检索摘要 `5782cbdbe63fcaeea846604f201a12ef6fc306b988ed6ef8d3dee53b0125f8dd`。前者属于旧冻结装配，不能转记到当前 `cc376fc3` 归档；后者的原件位于 `phase1-frozen-winners-X21K24gP/locomo-native-public-1307/prefetch/retrieval.json`，已核对上述摘要，并以当前主仓 `7bd7f21` 的 `frozen_inputs` 和 `read_prefetch(reuse=True)` 在 24 验证通过：仅四个允许变化的候选／驱动字段有差异，生成 **1303** 个待评分配对和 **4** 个排除。续跑完整冻结题单应使用原件与 `--reuse-prefetched-retrieval --prefetched-retrieval`，不拼接旧 120 题回执、不复用旧判分。另查全量历史检索原件：未声明 `memos_recall_input`，1307 行均未记录实际出站查询摘要。因此历史复用预检通过并不证明查询逐字匹配原题；若将出站查询核验作为本轮防泄漏验收条件，须用当前运行器重新采集并校验，不能给历史回执补写查询摘要。已另核验在线复用入口要求的宿主身份：候选归档、MemOS worker 原件和当前评分主机均为 `T440-24`，通过 `shared_environment` 检查。启动答题仍需由宿主安全注入原模型网关环境。主仓 `0ecbb59` 的 `--check-prefetched-retrieval` 已在 24 对全量原件返回 `planned=1307, ready=1303, excluded=4`。加入在线评分凭据校验后，又用 `1144ec5` 在 24 显式清除模型端点与凭据环境变量复验，结果相同，仍未生成评分目录。`be61443` 再次以已提交的检查器代码和真实原件在 24 复验，待评分数和排除数不变，输出的 `source_sha256`、`retrieval_sha256` 均与[运行指南](README.md#locomo)记录的摘要匹配。全量复用命令应传 `--count 1307` 并省略 `--history-offset`；显式 `--history-offset 0` 会写入分片字段，与这份无分片字段的历史前置检索协议不匹配。此次仅离线校验，未启动答题或裁判。另核对旧 `724b66b` 的完整原生评分回执摘要及逐题入模摘要：MemOS 侧 **1307/1307** 与检索原件一致；候选侧 **1303/1307** 与当前归档一致，四个差异恰为上述向量查询超时题。双臂正文相同且旧评分共同有效的有 **1148** 题，历史候选 **968/1148**、MemOS OSS **869/1148**（+8.62 个百分点，179 胜、889 平、80 负）。这是按当前可交付题目回算的历史同输入参照，不是当前批次新评分；现行前置检索复用入口并不转移这些判分。按历史复算，八段历史的候选分差均为正，但从 `conv-50` 的 **111/136 对 110/136**（+0.74 个百分点）到 `conv-48` 的 **145/172 对 119/172**（+15.12 个百分点）不等。整体领先并不代表每段收益相同；应在完整冻结范围重答后再比较，不按历史表现挑选题目。

## LongMemEval-S 差距归因

在 24 对八段原生回执复算了全部 **42** 个共同有效配对：核对冻结候选归档摘要、开发标记、题目不重复及两侧布尔判分。BestMemory 和 MemOS OSS 各 **35/42**，BestMemory **3 胜、36 平、3 负**。复查八段产物时，所有 `native.json` 均匹配独立复核回执中的摘要，所有 `retrieval.json` 均匹配原生评分协议中的 MemOS 检索摘要。计划 45 对、有效 42 对；三条排除均来自 16–25 段的 Qdrant 形成失败，不计入共同有效分母。

| 题型 | 配对 | 对照 | 候选 | 差 |
| --- | ---: | ---: | ---: | ---: |
| temporal-reasoning | 12 | 11 | 11 | 0 |
| multi-session | 11 | 7 | 8 | +1 |
| single-session-user | 6 | 6 | 6 | 0 |
| knowledge-update | 7 | 7 | 5 | −2 |
| single-session-assistant | 3 | 2 | 3 | +1 |
| single-session-preference | 3 | 2 | 2 | 0 |

候选共错 7 题，其中 3 题对照答对。三道净负题的候选入模正文都已从冻结归档重建，并与各自的 `context_sha256` 一致：`618f13b2`、`6a1eabeb` 为知识更新，`gpt4_f2262a51` 为跨会话。`pilot/retrieval.json` 只代表 MemOS OSS，不能用来判定候选召回。知识更新是当前样本中净差最大的题型，但只有 7 对，不据此修改默认预设。

下一步按这两类做交付层实验，先在小样上确认机制，再进 100 对判定：

1. 同主体同谓词的更新值先交付，旧值标注为更早的陈述并保留可回读引用。`recency_order.compose` 已覆盖排序部分，仍需让模型看出哪条是更新的陈述。
2. 多会话聚合题不裁剪掉中间来源，改为按会话顺序交付同一指标的全部取值，让模型自行合成。

### 46–50 新分片结算

24 上 `longmem-native-history-46-55-pool-NCEHoyPa/46-50` 正常退出并通过独立复核：共同有效 **5/5**，BestMemory **4/5**、MemOS OSS **2/5**，**2 胜、3 平、0 负**。原生回执 SHA-256：`dc1a442d3d122bd355c16da5d707a72c718937ed1232b3c5f7ae6669d93ebf55`。与此前八段用账目工具合并复核后，计划 **50** 对、共同有效 **47** 对，BestMemory **39/47**、MemOS OSS **37/47**（**+4.26 个百分点**，**5 胜、39 平、3 负**）。距 100 对仍差 53 对；这是公开开发结果，不作 SOTA 结论。51–65 尚未计入。该段两道净胜均为 `single-session-assistant`；另两道时序推理是一同答对、一同答错，唯一知识更新题两侧均答对。因此此段增益不能视为知识更新缺口已缩小：截至 46–50，该题型累计 BestMemory **6/8**、MemOS OSS **8/8**。

### 51–55 分片结算

24 已确认 `longmem-native-history-46-55-pool-NCEHoyPa/51-55` 正常退出（`pilot.exit=0`）。该段两侧各 **4/5**，五题全平。离线复算已核对产物摘要、逐题成绩和批次一致性，累计 **52/55** 个共同有效配对，BestMemory **43/52**、MemOS OSS **41/52**（**+3.85 个百分点**，5 胜、44 平、3 负）。距 100 对仍差 48 对，56–65 尚未计入。51–55 的五道平局包括时序推理两道均正确、单会话助手信息一道均正确、跨会话两道分别均正确与均错误。合并至 55 后，跨会话为 BestMemory **9/13**、MemOS OSS **8/13**；时序推理两侧均 **14/16**，知识更新仍为 **6/8** 对 **8/8**。全批仅 8 对判分不一致，以 5 胜、3 负计算双侧精确 McNemar 检验，未调整的探索性 `p=0.727`；当前领先是描述性结果，不能据此判定候选优于对照，也不能证明两者等效。

### 56–60 分片结算

24 上该段正常退出（`pilot.exit=0`）：**5/5** 个共同有效配对，BestMemory **5/5**、MemOS OSS **4/5**，1 胜、4 平、0 负。原生回执 SHA-256 为 `5f5d77bfe522e1ab7ea910ada6d21171bd4903bfd583f5b0d0992f4b5073c60a`。合并复核后，累计 **57/60** 个共同有效配对，BestMemory **48/57**、MemOS OSS **45/57**（**+5.26 个百分点**，6 胜、48 平、3 负，探索性精确配对检验 `p=0.508`）。距 100 对还差 43 对，61–65 尚未计入。56–60 的净胜来自知识更新：该段两道此类题为候选 **2/2**、对照 **1/2**，累计差距缩至 **8/10** 对 **9/10**；另外三道偏好、跨会话和时序题均为两侧答对。十道知识更新题仍不足以据此选择策略。

### 66–75 分片结算（2026-12-24）

24 回执 `longmem-native-history-66-75-pool-b7WKQUGQ` 两段均退出 0。逐题比对冻结开发题序和实际检索请求摘要，10/10 与原题一致。66–70 两侧各 4/5（五平）；71–75 候选 4/5、MemOS OSS 3/5（2 胜、2 平、1 负）。14 段合计计划 75，检索排除 3，尝试 72，评分无效 1，共同有效 **71**。候选 **60/71**、MemOS OSS **54/71**（+8.45 个百分点，10 胜、57 平、4 负，探索性精确配对检验 p=0.180）。距 100 对还差 29 对。此为扩样，不是版本提升，也不改变默认策略。

### 76–85 分片结算（2026-12-24）

24 回执 `longmem-native-history-76-120-pool-vrwprovp` 的 76–80、81–85 两段均退出 0（`pilot.exit=0`）。独立复核逐题比对冻结开发题序（零基偏移 75、80，各 5 题）、题单摘要 `selected_units_sha256` 和每道题实际发出的检索查询摘要 `recall_query_sha256`，10/10 与原题一致。76–80 两侧各 4/5（1 胜、3 平、1 负）；81–85 候选 5/5、MemOS OSS 4/5（1 胜、4 平、0 负）。两段合计计划 10，检索排除 0，尝试 10，评分无效 0，共同有效 10。16 段累计计划 85，检索排除 3，尝试 82，评分无效 1，共同有效 **81**：候选 **69/81**、MemOS OSS **62/81**（**+8.64 个百分点**，12 胜、64 平、5 负，探索性精确配对检验 `p=0.143`）。距 100 对还差 19 对。此为扩样，不是版本提升，也不改变默认策略。

`native_slice_ledger.py --coverage --paired-test --missing-pair-bounds` 对 66–85 四段目录核算返回计划 20、共同有效 20、候选 17、对照 15、4 胜、14 平、2 负、`mcnemar_exact_p` 0.6875、`missing_pair_bounds_pp` [10.0, 10.0]，两段无检索排除与评分无效。原生回执 SHA-256：76–80 的 `native.json` 为 `e666c366b5f7f8ae763ec65d9ae5d9f5cd443beb1a19bcc98db8d132b018f41f`、`verification.json` 为 `1650eec333d7c3f961e12d1a0d8c962ad85f0d0ba62fc9fb8ee61188ce95b31d`、`retrieval.json` 为 `0d5c33740b9b69f5891377a62a839c77b8ce5870e7336aff5716956eed23a89d`；81–85 分别为 `72b46f27678ea486f424e836c3716ccb16db0e4818ecc1c74f3201956312bdc0`、`3e2acb097e20654c21e0f33a10a41355882b53e6d9be0c710dae5860c0f132a0`、`510070a0bc845b7add23cc66293efc20ec9bff170ae762ecd27a73857b0024ab`。

### 86–95 分片结算（2026-12-24）

24 回执 `longmem-native-history-76-120-pool-vrwprovp` 的 86–90、91–95 两段均正常退出（`pilot.exit=0`），96–100、101–105 两套独立 worker 已就绪。逐题核对冻结开发题序（零基偏移 85、90，各 5 题）与每题实际发出的检索查询摘要 `recall_query_sha256`，10/10 与原题一致。86–90 候选 **4/5**、MemOS OSS **3/5**（1 胜、4 平、0 负，净胜 `gpt4_4fc4f797` 时序推理）；91–95 候选 **5/5**、MemOS OSS **4/5**（1 胜、4 平、0 负，净胜 `c7cf7dfd` 单会话助手信息）。

`native_slice_ledger.py --coverage --paired-test --missing-pair-bounds` 对全部 18 段（1–95）核算：计划 **95**，检索排除 **3**，尝试评分 **92**，评分无效 **1**，共同有效 **91/95**。BestMemory **78/91（85.71%）**、MemOS OSS **69/91（75.82%）**，领先 **+9.89 个百分点**（**14 胜、72 平、5 负**，探索性双侧精确 McNemar `p=0.0636`，缺失配对最坏／最好情形界限 `+5.26` 至 `+13.68` 个百分点）。距 100 对还差 **9 对**。此为扩样，不是版本提升，不改变默认策略。

原生回执 SHA-256：86–90 的 `native.json` 为 `f8aa267bdc816760fa79fbeb6c774199dcf0170e7fe6ade72d5cf0e7c3f9071b`、`verification.json` 为 `641813113ec3d9c051f8675963396c2157f24134d52feaf3e22981506496fd69`、`retrieval.json` 为 `cad24a0c509c96a50e8fcaa909ccd1c29a09feb3e1ccd7394a2266342037e993`；91–95 分别为 `f1f49b47d789561a6495e23ad8e96f07f960e4252d5d7f6aef51433954b9021f`、`b37428d6c37012cb89a575cb5b09763e8b7e6dd7c9b9f38a4e0f3ddfb46c84fb`、`cfb134e938ee6623e2eea0bdce8bee1639f1f14c86c559cfee754db4af08ddbb`。

**截至 95 的检索查询溯源与题型复算。** 在 24 逐段核对全部 18 段原生评分绑定的 MemOS 检索原件，将实际出站查询摘要与冻结开发原题 UTF-8 摘要比对。91 个共同有效配对中，**81** 对具备摘要且全部一致（BestMemory **70/81**、MemOS OSS **61/81**，+11.11 个百分点）；另 **10** 对旧回执未记录出站查询摘要（双方 **8/10**）。两组按可核验证据分列，不补写摘要，不将 91 对全部称为严格查询核验通过。若要求 100 对均具备这项证据，尚差 19 对。查询一致不替代原生答题提示审计。

| 题型（1–95 累计） | 共同有效 | MemOS OSS | BestMemory | 胜 / 负 |
| --- | ---: | ---: | ---: | --- |
| temporal-reasoning | 26 | 20 | 21 | 2 / 1 |
| multi-session | 20 | 14 | 15 | 3 / 2 |
| knowledge-update | 17 | 16 | 15 | 1 / 2 |
| single-session-assistant | 14 | 6 | 14 | 8 / 0 |
| single-session-user | 9 | 9 | 9 | 0 / 0 |
| single-session-preference | 5 | 4 | 4 | 0 / 0 |

单会话助手信息题 **14/14 对 6/14**（+8 题），时序推理 **21/26 对 20/26**（+1 题），跨会话 **15/20 对 14/20**（+1 题），知识更新 **15/17 对 16/17**（−1 题），单会话用户和偏好持平。该拆分只用于描述差距，不作为选择候选或剔除题目的依据。

### 96–105 分片结算（2026-12-24，跨过 100 对有效门槛）

24 回执 `longmem-native-history-76-120-pool-vrwprovp` 的 96–100、101–105 两段均正常退出（`pilot.exit=0`）。逐题核对冻结开发题序（零基偏移 95、100，各 5 题）、题单摘要 `selected_units_sha256` 与每题实际出站检索查询摘要 `recall_query_sha256`，10/10 与原题一致。96–100 双方各 **4/5**（1 胜、3 平、1 负；净胜 `09d032c9` 单会话偏好，净负 `9d25d4e0` 跨会话）；101–105 候选 **4/5**、MemOS OSS **3/5**（1 胜、4 平、0 负；净胜 `ba61f0b9` 知识更新）。

`native_slice_ledger.py --coverage --paired-test --missing-pair-bounds` 对全部 20 段（1–105）核算：计划 **105**，检索排除 **3**，尝试评分 **102**，评分无效 **1**，共同有效 **101/105**（正式达到开发池 100 对门槛）。BestMemory **86/101（85.15%）**、MemOS OSS **76/101（75.25%）**，领先 **+9.90 个百分点**（**16 胜、79 平、6 负**，探索性双侧精确 McNemar `p=0.0525`，缺失配对最坏／最好情形界限 `+5.71` 至 `+13.33` 个百分点）。此为扩样结算，不是版本提升，默认装配不变，最强外部竞品覆盖与独立留出继续单列。

原生回执 SHA-256：96–100 的 `native.json` 为 `d246b9c77c3771b4cfd7fb19ca702888ca6b89e267589009df0e15265120e7ca`、`verification.json` 为 `d817641538f0bb946eb45fc3abfe85acaa02e4e70c947ed09775ef1958ec3b7c`、`retrieval.json` 为 `1bfb0e3d9118541af468b8d6d6474a0174836cc35a65adaa57b3080e701e6475`；101–105 分别为 `b0b4d60aacc0e253d240d8e9b9810dabd4bbdc1c93c8a3e5844a640d27b5824e`、`c4c8463aa4f4711340777c9ec116d4084e4b931664c08a531c9704ca4014dbbe`、`1792a70906649fb4abcf2ab9d9c89caa2674f75b4106b56f25d48bf8712edfd3`。

**截至 105 的检索查询溯源与题型复算。** 101 个共同有效配对中，**91** 对具备与冻结原题 UTF-8 摘要一致的出站查询记录（BestMemory **78/91**、MemOS OSS **68/91**，**+10.99 个百分点**）；另 **10** 对旧回执未记录出站查询摘要（双方 **8/10**）。两组按可核验证据分列，不补写摘要；若要求 100 对均具备出站查询摘要，还差 9 对（106–120 尚有 15 题排队）。

| 题型（1–105 累计） | 共同有效 | MemOS OSS | BestMemory | 胜 / 负 |
| --- | ---: | ---: | ---: | --- |
| temporal-reasoning | 29 | 23 | 24 | 2 / 1 |
| multi-session | 23 | 16 | 16 | 3 / 3 |
| knowledge-update | 18 | 16 | 16 | 2 / 2 |
| single-session-assistant | 14 | 6 | 14 | 8 / 0 |
| single-session-user | 9 | 9 | 9 | 0 / 0 |
| single-session-preference | 8 | 6 | 7 | 1 / 0 |

全部六类题型均领先或持平（知识更新由 −1 追平至 16/18 对 16/18，单会话助手保持 14/14 对 6/14）。

### 106–115 分片结算（2026-12-24，严格查询溯源跨过 100 对门槛）

24 回执 `longmem-native-history-76-120-pool-vrwprovp` 的 106–110、111–115 两段均正常退出（`pilot.exit=0`）。逐题核对冻结开发题序（零基偏移 105、110，各 5 题）、题单摘要 `selected_units_sha256` 与每题实际出站检索查询摘要 `recall_query_sha256`，10/10 与原题一致。106–110 双方各 **4/5**（5 平）；111–115 双方各 **5/5**（5 平）。

`native_slice_ledger.py --coverage --paired-test --missing-pair-bounds` 对全部 22 段（1–115）核算：计划 **115**，检索排除 **3**，尝试评分 **112**，评分无效 **1**，共同有效 **111/115**。BestMemory **95/111（85.59%）**、MemOS OSS **85/111（76.58%）**，领先 **+9.01 个百分点**（**16 胜、89 平、6 负**，探索性双侧精确 McNemar `p=0.0525`，缺失配对最坏／最好情形界限 `+5.22` 至 `+12.17` 个百分点）。

其中具备逐题匹配原题出站查询摘要的严格溯源子集达到 **101** 对（跨过 100 对门槛）：BestMemory **87/101（86.14%）**、MemOS OSS **77/101（76.24%）**，领先 **+9.90 个百分点**；另 **10** 对旧回执未记录出站查询摘要（双方 **8/10**），继续分列。最后一段 116–120 即将执行收尾。

原生回执 SHA-256：106–110 的 `native.json` 为 `10052a97c51206ae897a3a018dda3efd0c38ea049cc1fcf8d762622630acfb5d`、`verification.json` 为 `c724fa8235393c0aa308a7fd85374566aac09232302e1b916d8d1edf244d9448`、`retrieval.json` 为 `6dd6f6fae0307c6b8b97eeedaa0c9771394968e18a6ab92547b8d3d4076760ca`；111–115 分别为 `e47bc092b5b1c6914138eccb189fd79f04bc950ac15411b6f2ed12ca2fd3b727`、`aeee74e96390c53d0b8c92b53b1a10d7091759ab0abfa789310a542769a248f3`、`f17b0c1ec7c89cdf67e6ad987df012a792a46eb7a8f55ca1da744cff5c966db6`。

| 题型（1–115 累计） | 共同有效 | MemOS OSS | BestMemory | 胜 / 负 |
| --- | ---: | ---: | ---: | --- |
| temporal-reasoning | 31 | 25 | 26 | 2 / 1 |
| multi-session | 24 | 17 | 17 | 3 / 3 |
| knowledge-update | 19 | 16 | 16 | 2 / 2 |
| single-session-assistant | 15 | 7 | 15 | 8 / 0 |
| single-session-user | 12 | 12 | 12 | 0 / 0 |
| single-session-preference | 10 | 8 | 9 | 1 / 0 |

### 116–120 收尾结算（2026-12-24，完整 120 份开发历史收官）

24 回执 `longmem-native-history-76-120-pool-vrwprovp` 的最后一段 116–120 正常退出（`pilot.exit=0`），队列启动器已自然结束。逐题核对冻结开发题序（零基偏移 115，5 题）与每题实际出站检索查询摘要 `recall_query_sha256`，5/5 与原题一致。该段候选 **4/5**、MemOS OSS **5/5**（0 胜、4 平、1 负；唯一净负题 `gpt4_7fce9456` 为跨会话计数题，原题需汇总 4 处房产看房记录，候选答 3、对照答 5 被裁判判定覆盖 4 处细节）。

`native_slice_ledger.py --coverage --paired-test --missing-pair-bounds` 对全部 23 段（完整 1–120 公开开发池）核算：计划 **120**，检索排除 **3**（均在 16–25 的 `QdrantNotReady`），尝试评分 **117**，评分无效 **1**（61–65 对照 `EmptyLengthLimitError`），共同有效 **116/120**。BestMemory **99/116（85.34%）**、MemOS OSS **90/116（77.59%）**，领先 **+7.76 个百分点**（**16 胜、93 平、7 负**，探索性双侧精确 McNemar `p=0.0931`，全计划 120 题缺失配对最坏／最好情形界限 `+4.17` 至 `+10.83` 个百分点）。

其中具备逐题匹配原题出站查询摘要的严格溯源子集共 **106** 对：BestMemory **91/106（85.85%）**、MemOS OSS **82/106（77.36%）**，领先 **+8.49 个百分点**；另 **10** 对旧回执未记录出站查询摘要（双方 **8/10**），继续分列。

116–120 原生回执 SHA-256：`native.json` 为 `9af68d5341b46273c0fdee5a183c7b9740aa7902a0fc584f315979a967ddb6e1`、`verification.json` 为 `0c7be2366679876d99ee28768f67e3a0eee65dafecb7119b831735a48e30974c`、`retrieval.json` 为 `9fe88a0490940862d0e76dce31ffaaba8a7c4ba8d962a3452c0f7c54a03215e6`。

| 题型（完整 1–120 公开开发池） | 共同有效 | MemOS OSS | BestMemory | 胜 / 负 |
| --- | ---: | ---: | ---: | --- |
| temporal-reasoning | 31 | 25 | 26 | 2 / 1 |
| multi-session | 25 | 18 | 17 | 3 / 4 |
| knowledge-update | 20 | 17 | 17 | 2 / 2 |
| single-session-assistant | 17 | 9 | 17 | 8 / 0 |
| single-session-user | 13 | 13 | 13 | 0 / 0 |
| single-session-preference | 10 | 8 | 9 | 1 / 0 |

完整 120 历史公开开发池的缺口清晰集中于跨会话多证据汇聚（`multi-session` 17/25 对 18/25，−1 题）与知识更新（17/20 持平）；`single-session-assistant` 保持 17/17 对 9/17（+8 题）。此为固定版本扩样收官，不改变默认装配，正式留出继续封存。

### 截至 60 的开发题型复算

| 题型 | 共同有效 | MemOS OSS | BestMemory |
| --- | ---: | ---: | ---: |
| knowledge-update | 10 | 9 | 8 |
| multi-session | 14 | 9 | 10 |
| single-session-assistant | 6 | 3 | 6 |
| single-session-preference | 4 | 3 | 3 |
| single-session-user | 6 | 6 | 6 |
| temporal-reasoning | 17 | 15 | 15 |

按复核过的 57 个唯一题目键与官方开发元数据关联后，单会话助手信息题贡献了整体净领先的 3 题；其余题型合计 **42/51 对 42/51**，其中跨会话净胜 1 题、知识更新净负 1 题。该拆分只用于描述差距，不作为选择候选或剔除题目的依据。

### 61–65 分片结算

24 上该段正常退出。计划 5 对，其中 1 对因 MemOS OSS 答题触及生成长度上限且返回空答案（`EmptyLengthLimitError`）而无效；不计胜负。其余 **4/5** 对有效，BestMemory **4/4**、MemOS OSS **2/4**，2 胜、2 平、0 负。更新后的汇总器保留无效题的计划分母，并与独立复核回执核对有效数和得分。合并后为 **61/65** 个共同有效配对，BestMemory **52/61**、MemOS OSS **47/61**（**+8.20 个百分点**，8 胜、50 平、3 负，探索性 `p=0.227`），距 100 对还差 39 对。新增两道净胜均为单会话助手信息题；该题型累计 BestMemory **8/8**、MemOS OSS **3/8**，贡献整体净领先的 5 题。其余题型相加均为 **44/53**；这只是差距拆分，全部有效题仍计入主结果。

### 在评估主机复算分片账目

将已独立复核、属于同一冻结开发批次的 `pilot` 目录逐个传给 [native_slice_ledger.py](native_slice_ledger.py)，不要对整个回执根目录做通配。脚本只读取评分、检索和独立复核文件，不调用模型，也不替代原生轨迹回放。它分别输出计划数、共同有效数、两侧正确数和逐题胜平负；未结算的分片不要传入。

```bash
python3 benchmarks/native_slice_ledger.py --coverage --paired-test --missing-pair-bounds \
  "$FIRST_VERIFIED_PILOT" "$SECOND_VERIFIED_PILOT"
```

## 净负题的正文复核

- `618f13b2`：候选答穿了四次。已核验的候选正文既包含四次的多条重复叙述，也包含用户明确说「six times now」的较新计数。不是更新值缺失；重复、相互冲突的时间线与生成取值仍需区分。
- `gpt4_f2262a51`：候选只数出两位医生，MemOS OSS 数出三位。候选正文未发现第三位医生的姓名（Dr. Lee）或 `dermatolog*` 字样。官方标注的支持会话 `answer_55a6940c_3` 中，两条用户发言明确提及第三位医生，但两条均未完整进入候选正文。交付清单确有该会话的来源片段，因此不能把问题归为整段会话未召回；按零基位置复核，第三位医生出现在该会话的用户发言 0、6，实际交付的却是来源发言 5、7。该题有 593 条排序结果，最终组装并交付 34 条；归档只记录阶段计数，不能据此确认发言 0、6 是否进入排序。下一步按来源引用核对候选池与裁剪，而不是扩大整段会话的召回范围。
- `gpt4_21adecb5`（76–80 唯一负题，`temporal-reasoning`）：官方参考 **6 months**，候选答「5 full months passed — from 2022-11-17 to 2023-05-15 is 5 months and 28 days, so just under 6 months」，MemOS OSS 答「About 6 months passed: from around November 2022 to May 15, 2023」。候选交付的 41,452 字符正文在同一组装里已给出「On May 15, 2023, the user submitted their master's thesis」和「completed their undergraduate degree ... around November 2022」，两个时间点同屏可见，没有日期缺失。失分来自把 2022-11 至 2023-05 精确成「5 个月 28 天」后向下取整，而该题按整数月判分。这条属于生成侧取整，不是形成或交付缺口；该段 5/5 题上下文均改变，本轮不能用它判定召回改动的影响。
- `9d25d4e0`（96–100 唯一负题，`multi-session`）：官方参考 3 件珠宝，候选只数出 2 件、MemOS OSS 数出 3 件。实机隔离回放核对五条官方标注原话：基线 `budget.compose` 仅交付 **2/5**（43 条证据）；单开 `session_cohesion.compose` 升至 **3/5**（50 条）；叠加 `source_projection.compose` 或 `projected_cohesion` 均完整补齐 **5/5**（97 条）。说明该负题属派生出处投影缺失导致的原话漏交，与四面板离线回放的机制一致。

### 31–35 的唯一负题

`6a1eabeb` 属 `knowledge-update` 型：官方答案取更新后的 **25:50**，候选答 **27:12**，MemOS OSS 判对。已在 24 从冻结候选归档重建入模正文，两侧正文均与各自的原生 `context_sha256` 一致。候选正文 47,999 字符，旧值和新值首次出现于零基字符偏移 213、888；MemOS OSS 正文 41,116 字符，两值首次出现于偏移 51、512。候选没有漏掉更新值；两侧都是旧值先出现，因此仅凭首次出现顺序不能解释判分差异，也不能确定是画像形成还是生成取值导致。

这与 GL 的 `fact-evolution` 属于同一类缺陷：派生断言没有携带其支持来源的时间，也没有在新来源覆盖后失效。按目标里「用可见业务输入驱动策略」的约束，改进不能读题型或标准答案，只能依据来源时间与断言覆盖关系。

下一步实验按小样消融做：

1. 冻结这一题的原始历史与 48,000 字符预算，用同一装配只改变交付顺序（当前顺序、按支持来源时间倒序、去掉画像层只留原文）重答三次，确认收益是否来自顺序。
2. 若来自顺序，把「派生断言按支持来源最新时间排序，且同主题更新值优先」做成可选组装策略，先用 20 题开发池验证，再看 LongMemEval-S 全量。
3. 若收益来自画像层本身，改为让画像断言的 `effective_until` 随新来源闭合，不再交付过期断言。

不按单题结论改默认装配。在线答题沿用上游原生提示，不向提示注入题型标签、金标、支持会话标注、错题诊断、针对该题的答案线索或人工挑选的相关片段。上述历史错题信息只用于离线诊断，不作为策略运行时输入。在 24 加载固定提交的 OmniMemEval，使用合成上下文、问题和日期以及内存传输桩，对实际 LoCoMo 和 LongMemEval-S 答题适配器做了离线检查：两者均传入合成正文和问题，仅 LongMemEval-S 传入原生日期。此检查未调用网关，不代替对完整在线输入的逐题复核。若验证时效策略，只能对宿主原本可见的历史和来源时间施加预先冻结、跨任务通用的变换，并在未用于选择策略的开发历史上复验；不打开正式留出。

## 时效排列的开发消融

`recency_order.compose` 默认不启用。为了判断它是否值得进入统一预设，在 24 上用 `examples.evaluation_candidate:preset_with_recency_order` 跑了同一 check-20 题单：装配与 `qwen38-27b@1.0.0` 逐项相同，只多一个 `recency` 绑定，`recall.composer` 指向它，`ranker` 仍是 `budget.rank`，`composer` 仍是 `budget.compose`。题单、预算、辅助模型、网关和判分与对照轮一致。

| 轮次 | 提交 | Full Context | 候选 | 胜 / 平 / 负 | 回执 |
| --- | --- | ---: | ---: | --- | --- |
| 统一预设 | `01ae9fc` | 10/20 | 10/20 | 3 / 14 / 3 | `manual-shUasDkv` |
| 加时效排列 | `5005785` | 9/20 | 9/20 | 4 / 12 / 4 | `manual-XaYtuhCa` |

两轮候选各答对 10 题和 9 题，差 1 题。逐题对比只有 `194/3` 从对变错，其余 19 题一致，看不出收益。

更值得注意的是对照组。两轮的 Full Context 上下文完全相同，却仍有 **5/20** 题判定翻转（`227/1`、`278/0`、`485/2`、`545/2`、`799/2`），两侧准确率因此从 10 题变成 9 题。这是这两轮观察到的翻转数，不是未来运行的波动率估计，也不能据此设定胜负阈值。两轮候选逐题只有一对不一致（0 胜、1 负），不足以区分策略效果与跨轮波动。

本轮不采纳该策略，默认装配不变。后续应冻结共同题单和历史，让原策略与实验策略各自交付正文，并在同一批次使用相同模型、提示和原生评分做配对；记录正文是否变化，并至少积累 100 个共同有效配对。若要估计重复运行波动，应另做同输入重答，不把重复题计为新增配对。

## 同会话候选聚合（`session_cohesion.compose`）与四面板离线回放

在 24 盘点统一 `qwen38-27b@1.0.0` 归档时，发现三项交互基准存在同一类预算挤占：ALFWorld（119 局有历史）、DBBench（首 39 题采样）与 OS（首 39 题采样）已交付原文中，`ordinal=0` 的开场提示分别占 **68.4%**、**62.2%** 与 **68.7%**，平均分散在 35–78 个不同会话，导致靠前会话的后续动作与工具观察落选。

新增可选组装策略 `session_cohesion.compose`（注册于 `plugins/retrieval/session.py`，命名配置 [advanced_session_cohesion.toml](../examples/advanced_session_cohesion.toml) 叠加 `source_projection.compose(k=60, retain_derived=true)` 与 `session_cohesion.compose(max_sessions=8, max_followups=6, max_session_chars=4096)`）：按 `session_locator` 严格隔离空间与连接，只为最靠前的若干会话提前聚合有限的同会话候选，单会话或无会话定位时直接透传，不拆原子交付组，并继续由下游 `budget.compose` 执行预算、条数与来源覆盖校验。`test_session_cohesion.py` 验证了配置校验、空间隔离、原子组保留、撤回失效、权限收窄与真实回环 HTTP `/v1/recall` 一致性；`pnpm run test:memory` 全部通过（**425** 项 Python 用例及 **43** 项子测试、**26** 项 Node 用例）。

在 24 上使用当前主仓 SDK 与隔离 SQLite 副本对四套冻结 48,000 字符公开开发归档执行离线组装回放（四臂统一使用 20 字符单条格式开销，零模型调用，不计作原生答题成绩），回执位于 `$HOME/best-memory-eval/receipts/session-cohesion-offline-replay-20261224/replay-4panels.json`（SHA-256：`3b6761107a3c468dc87452de0afcbdd05770e512d13fd21fba7fd31088f6efdc`）：

| 冻结 48K 归档（离线实机 SDK 组装回放） | Baseline (`budget.compose`) | `session_cohesion` | `source_projection` | 组合 (`projected_cohesion`) | 组合组装 P95 |
| --- | --- | --- | --- | --- | ---: |
| PersonaMem-v2（109 题，93 题可定位） | 用户 79/149 · 助手 90/149 | 用户 85/149 (+7/−1) · 助手 95/149 (+8/−3) | 用户 90/149 (+12/−1) · 助手 86/149 (+0/−4) | **用户 98/149 (+19/−0) · 助手 96/149 (+8/−2)** | 8.84 ms |
| LongMemEval-S（120 历史，118 题可定位） | 原话 197/218 · 齐全 105/118 | 原话 205/218 (+9/−1) · 齐全 109/118 (+4/−0) | 原话 213/218 (+17/−1) · 齐全 113/118 (+9/−1) | **原话 213/218 (+17/−1) · 齐全 113/118 (+9/−1)** | 18.47 ms |
| LoCoMo（120 题） | 原话 150/180 · 齐全 97/120 | 原话 153/180 (+3/−0) · 齐全 99/120 (+2/−0) | 原话 150/180 (+0/−0) · 齐全 97/120 (+0/−0) | **原话 153/180 (+3/−0) · 齐全 99/120 (+2/−0)** | 12.11 ms |
| ALFWorld（119 局有历史） | 拾取回执 8/77（负局 3/17）· `ord0` 69.2% | 拾取回执 19/77（负局 5/17）· `ord0` 37.5% | 拾取回执 8/77（0 变化） | **拾取回执 19/77（负局 5/17）· `ord0` 37.5%** | 32.65 ms |

以上均为离线证据覆盖与本地组装时延，不替代原生答题与行动成功率判定。默认 `qwen38-27b@1.0.0` 保持不变；待 24 注入模型网关凭据后，优先在 PersonaMem-v2、ALFWorld 与 LongMemEval-S 同题原生配对验证端到端得分，并按规则补填迭代效果对比表。

## 长文档片段精排置信弃权与统一候选装配（`advanced_unified_candidate.toml`）

此前片段精排选配（`advanced_ranked_shortlist_ordered.toml`）在 FactCon 32K（95/100 对 agentmemory 83/100）、262K（93/100 对 69/100）与 EventQA（18/20 对 BM25 16/20）上表现领先，但无条件缩窄长源会在 InfBench 摘要任务退化（F1 9.78%→4.80%）。在 24 上直接测量 `alime-reranker-large-zh` 的真实片段打分分布（回执 `passage-confidence-gate-probe-20261224/scores-summary.json`，SHA-256：`fc61d6310035095ee86c982d9331d0192467e83243ff49dcc8365d72ab338dc4`），发现 `top1 - median` 置信差天然分离两类任务：

- InfBench 摘要（30 题）：`margin` 范围 **0.0031–0.0997**（中位数 0.0127），`margin >= 0.10` 为 **0/30**。
- FactCon 32K（100 题）：`margin` 中位数 **0.9985**，`margin >= 0.10` 为 **99/100**。
- EventQA（20 题）：`margin` 范围 **0.0688–0.9947**（中位数 0.4194），`margin >= 0.10` 为 **19/20**。

据此为现有插件增加三项通用、与基准名无关的能力（默认行为保持向后兼容）：

1. `cross_encoder.passages` 新增 `min_top_score`、`min_score_margin` 置信弃权门槛，以及可选 `candidate_filter` 委托：分数平坦时整步返回 `None`，保留上游 `long_source.passages` 的完整宽原文。
2. `long_source.passages` 新增 `min_sources`（默认 1）：在对话与交互任务中只有零星长消息时跳过片段精排，不增加额外重排调用。
3. 新增跨基准统一候选配置 [advanced_unified_candidate.toml](../examples/advanced_unified_candidate.toml)：组合 `long_source.passages(min_chars=4096, min_sources=4)` → `cross_encoder.passages(min_score_margin=0.12, candidate_filter=linked.passages)` → `session.compose(projected_sources_only=true)` → `source_projection.compose(k=60, retain_derived=true)` → `session_cohesion.compose(max_sessions=8, max_followups=6, max_session_chars=4096)` → `budget.compose`，同时保留 `host.ranker` 维持对话排序质量。

`test_focused_shortlist.py` 与 `pnpm run test:memory` 全量通过（**430** 项 Python 用例、**48** 项子测试、**26** 项 Node 用例）。24 上使用真实 `alime-reranker-large-zh` 与当前主仓 SDK 执行长文档离线回放（回执 `unified-candidate-offline-replay-20261224/long-doc-replay.json`，SHA-256：`ded629adb6747cf095f8a676ccba24c809e2250e0237a02f0454bb92141d67a1`），并检查 467 道对话与交互题的额外重排调用：

| 面板（统一候选单套 TOML 实机回放） | 触发精排 / 题数 | 弃权且逐字保留宽原文 | 中位字符（基线→候选） | 离线证据指标 |
| --- | ---: | ---: | --- | --- |
| InfBench（5 宽基线 + 20 公开） | 0/25 | **25/25** | 42,250→42,250 / 39,886→39,886 | 摘要宽原文零损失 |
| FactCon 32K（100 题） | 99/100 | 1/100 | 34,427→**936**（−97.3%） | 参考字面 **82→99/100**（+18/−1），P95 338 ms |
| FactCon 262K 单跳（100 题） | 100/100 | 0/100 | 41,520→**707**（−98.3%） | 参考字面 **68→100/100**（+32/−0），P95 923 ms |
| FactCon 262K 多跳（20 题） | 18/20 | 2/20 | 41,365→**783**（−98.1%） | 参考字面 **9→10/20**（改用 `anchors=12, links=52, diversify_anchors=true, diversify_link_origins=true` 后由 6/20 升至 10/20，超过宽基线 9/20） |
| EventQA（20 题） | 19/20 | 1/20 | 35,294→**2,595**（−92.6%） | 精确片段精排，P95 1,580 ms |
| LoCoMo / Persona / ALFWorld（347 题） | 0/347 | — | 零额外片段重排调用 | 复用上表 `projected_cohesion` 增益 |
| LongMemEval-S（120 历史） | 3/120 | — | 仅 3 题含 ≥4 条超 4K 来源 | 复用上表 `projected_cohesion` 增益 |

在 24 上进一步定位 FactCon 262K 多跳瓶颈：`linked.passages` 默认 `anchors=16, links=48` 仅覆盖 5/20 末端字面，切换为已内置的多样化参数 `anchors=12, links=52, diversify_anchors=true, diversify_link_origins=true` 后，五面板实机真实 `alime-reranker-large-zh` 复验结果为：InfBench 20 题仍 **20/20 弃权保宽**（39,886 字符），FactCon 32K 维持 **99/100**（937 字符），FactCon 262K 单跳维持 **100/100**（697 字符），EventQA 20 题 **19/20 精排**（2,762 字符），FactCon 262K 多跳末端字面覆盖由 **6/20 升至 10/20**（超过宽基线 9/20，783 字符）。262K 初版回执位于 24 的 `unified-candidate-offline-replay-20261224/factcon-262k-replay.json`（SHA-256：`7816c9090e0d42a9247b7002995a05a91bd28d61555d7922f6461117841da877`）。同时在本地用 `shared_advanced_from_config` 端到端验证了整条 `RecallPipeline`：集中打分收窄至 653 字符（`filtered_passages=12`）、平坦打分触发 `passage_filter_abstained=1` 并逐字保留 30,775 字符宽原文。以上均为离线证据与零额外模型生成回放，默认 `qwen38-27b@1.0.0` 不变；待 24 注入模型网关凭据后，以同一份 `advanced_unified_candidate.toml` 执行跨基准原生配对验收并登记迭代效果对比表。

**远端 `--prepare-only` 九面板预检就绪（提交 `d4828c3`）。** 通过 `scripts/eval.py --remote liyigang@192.168.110.24 --prepare-only --candidate-factory examples.evaluation_candidate:shared_advanced_from_config --candidate-config examples/advanced_unified_candidate.toml` 在 24 上完成三组预检，全部返回 `ready`（未启动模型调用、不计分）：

- 共享辅助模型七面板（`locomo`、`longmemeval-s`、`factcon-sh32k`、`factcon-sh262k`、`factcon-mh262k`、`eventqa-full`、`infbench`）：全部 `ready`（远端回执 `manual-RS8ipa1K`）。
- PersonaMem-v2：`persona: ready`（远端回执 `manual-99zZbhXx`）。
- ALFWorld（指定隔离资产根 `alfworld-24-streamicl-Tpw90cqf/root` 与 `--alfworld-baseline skill_nudge_stream_icl`）：`alfworld: ready`（远端回执 `manual-wXg0IzBm`）。

### FactCon 32K 同提交三方原生实测（2026-12-24，100/100 共同有效）

在 24 上基于主仓提交 `303757a`（同一模型 `qwen38_27b_junlian_tp4`、同一共享网关、同一 Conan-embedding-v1 与 alime-reranker-large-zh、同一 48,000 字符／160 条预算及 10 Token 官方答题上限、同一 `dev-pool` 冻结题单）完成端到端三方原生配对（回执目录 `factcon-sh32k-unified-3way-303757a-mp5ebilB`）：阶段 1 用 `examples.evaluation_candidate:shared_advanced_from_config` 加载单套跨基准配置 `examples/advanced_unified_candidate.toml` 并从空库新跑原生 `agentmemory`；阶段 2 用 `examples.evaluation_candidate:advanced_with_shared_reranker` 复跑官方共享重排基线并复用阶段 1 的同提交 `agentmemory` 对照；阶段 3 用 `$B/venv/bin/python`（`nltk==3.9.1`）对两臂分别执行 `replay_screen_grades.py --reference-coverage` 独立原生复判（两臂各 200/200 项判分全部一致，三臂 100/100 对均有效，归于同一份已接触公开开发历史）。

### 迭代效果对比表

| 基准 / 子任务 / 指标 | 预设版本与提交 | 共同有效 / 计划 | 旧版 | 迭代版 | 相对旧版变化 | 原生竞品与成绩 | 相对竞品变化 | 对旧版胜 / 平 / 负 | 报告或回执 |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- | --- |
| MemoryAgentBench / FactCon 32K 单跳 / SubEM（单份公开开发历史） | 统一候选实验版 `advanced_unified_candidate.toml`（`303757a`，`shared_advanced_from_config`）对照同提交 `advanced_with_shared_reranker`（历史最佳定向选配 `8d3bb50` 为 95/100） | 100 / 100 | 38.00%（38/100） | 94.00%（94/100） | +56.00 个百分点（`p=3.18e-15`） | 原生 agentmemory 83.00%（83/100） | +11.00 个百分点（14 胜、83 平、3 负，`p=0.0127`） | 58 / 40 / 2 | 24 `factcon-sh32k-unified-3way-303757a-mp5ebilB/three-way-audit.json` |
| MemoryAgentBench / FactCon 32K 单跳 / SubEM（单份公开开发历史） | 官方内置预设 **`qwen38-27b@2.0.0`**（`83483c0`，零外置 TOML，`settings_sha256` `a3295bbd...`）对照 `qwen38-27b@1.0.0`（38/100） | 100 / 100 | 38.00%（38/100） | 94.00%（94/100） | **+56.00 个百分点**（57 胜、42 平、1 负，`p=4.09e-16`） | 同轮次原生 agentmemory 83.00%（83/100） | **+11.00 个百分点**（14 胜、83 平、3 负，`p=0.0127`） | 57 / 42 / 1 | 24 `factcon-sh32k-qwen200-preset-83483c0-YLW6ulGi/candidate/independent-native.json` |
| MemoryAgentBench / FactCon 262K 单跳 / SubEM（单份公开开发历史） | 统一候选实验版 `advanced_unified_candidate.toml`（`8532980`，`shared_advanced_from_config`）对照同提交 `advanced_with_shared_reranker`（历史最佳定向选配 `49ee37d` 为 93/100） | 100 / 100 | 19.00%（19/100） | 94.00%（94/100） | +75.00 个百分点（`p=1.05e-20`） | 原生 agentmemory 69.00%（69/100） | +25.00 个百分点（28 胜、69 平、3 负，`p=4.65e-6`） | 77 / 21 / 2 | 24 `factcon-sh262k-unified-3way-8532980-K0jkm81J/three-way-audit.json` |
| MemoryAgentBench / FactCon 262K 单跳 / SubEM（单份公开开发历史） | 官方内置预设 **`qwen38-27b@2.0.1`**（`46e36d1`，零外置 TOML，`p75>=140`，`settings_sha256` `a7d452da...`）对照 `qwen38-27b@1.0.0`（19/100） | 100 / 100 | 19.00%（19/100） | 94.00%（94/100） | **+75.00 个百分点**（77 胜、21 平、2 负，`p=1.05e-20`） | 同轮次原生 agentmemory 69.00%（69/100） | **+25.00 个百分点**（28 胜、69 平、3 负，`p=4.65e-6`，100/100 参考字面可见，中位 829.0 字符零误扩） | 77 / 21 / 2 | 24 `factcon-sh262k-qwen201-preset-46e36d1-gz4rz6kD/candidate/independent-native.json` |
| MemoryAgentBench / FactCon 262K 单跳 / SubEM（单份公开开发历史） | **TypeScript 引擎（Node v24.11.0）** 官方内置预设 **`qwen38-27b@2.0.1`**（`9ede6f6`，`--candidate-runtime ts`，零外置 TOML，`settings_sha256` `f317fc65...`）对照 `1.0.0`（19/100）与 Python `2.0.1`（94/100） | 100 / 100 | 19.00%（Python `1.0.0`；Python `2.0.1` 94.00%） | **95.00%（95/100，TS 引擎全史新高）** | **+76.00 个百分点**（较 Python `2.0.1` +1.00 pp，P50 1,413.5 ms） | 同轮次原生 agentmemory 69.00%（69/100） | **+26.00 个百分点**（**28 胜、70 平、2 负**，**`p=8.68e-7`**，100/100 可见，829.0 字符） | 28 / 70 / 2（对 agentmemory） | 24 `ts-factcon-sh262k-qwen201-v3-9ede6f6-BMPxbyjw/candidate/independent-native.json` |
| MemoryAgentBench / FactCon 262K 多跳 / SubEM（单份公开开发历史） | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`f0ce7ab`，`advanced_with_shared_execution_examples`）对照同提交 `advanced_with_shared_reranker` | 100 / 100 | 0.00%（0/100） | 4.00%（4/100） | +4.00 个百分点（`p=0.1250`） | 同提交原生 agentmemory 2.00%（2/100） | +2.00 个百分点（4 胜、94 平、2 负，`p=0.6875`） | 4 / 96 / 0 | 24 `factcon-mh262k-unified-v2-3way-f0ce7ab-mU0lawd1/three-way-audit.json` |
| MemoryAgentBench / EventQA / 准确率（`standard` 20 题） | 统一候选实验版 `advanced_unified_candidate.toml`（`7093dd5`，`shared_advanced_from_config`）对照同提交 `advanced_with_shared_reranker` | 20 / 20 | 80.00%（16/20） | 85.00%（17/20） | +5.00 个百分点（`p=1.000`） | 原生 BM25 基础线 90.00%（18/20，外部强对照待验证） | −5.00 个百分点 | 2 / 17 / 1 | 24 `infbench-eventqa-unified-7093dd5-UZNR3Do6/combined-audit.json` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`c648e70`，`advanced_with_shared_execution_examples`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，375/500） | 500 / 500 | 75.00%（375/500） | 79.60%（398/500） | +4.60 个百分点（`p=0.0297`，4/5 份独立历史领先） | 同批新跑原生 BM25 基础线 82.40%（412/500；历史同题序 82.60%） | −2.80 个百分点（44 胜、398 平、58 负，`p=0.1978`） | 63 / 397 / 40 | 24 `eventqa-500-unified-v2-c648e70-0eIo5luk/candidate/independent-native.json` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 统一候选 v2 叠加精排授权区间局部窗口扩展 `expand_before_chars=300, expand_after_chars=600`（`d8fc90b`）对照冻结官方基线（375/500）及无扩展 v2（398/500） | 500 / 500 | 75.00%（375/500；无扩展 v2 398/500） | 82.80%（414/500） | +7.80 个百分点（`p=0.0002`，5/5 份独立历史全胜；较无扩展 v2 +3.20 pp，`p=0.0402`） | 同批新跑原生 BM25 基础线 82.00%（410/500） | +0.80 个百分点（50 胜、404 平、46 负，`p=0.7596`，首次反超 BM25） | 71 / 397 / 32 | 24 `eventqa-500-win300-600-d8fc90b-kClx0J7z/candidate/independent-native.json` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 官方内置预设 **`qwen38-27b@2.0.0`**（`83483c0`，零外置 TOML，中位门控 `expand_min_unit_chars=150`）对照 `qwen38-27b@1.0.0`（375/500） | 500 / 500 | 75.00%（375/500） | 80.60%（403/500） | **+5.60 个百分点**（64 胜、400 平、36 负，`p=0.0066`；已升级 `2.0.1` 改用 `p75>=140`） | 同批新跑原生 BM25 基础线 82.40%（412/500） | −1.80 个百分点（44 胜、403 平、53 负，`p=0.4168`） | 64 / 400 / 36 | 24 `eventqa-500-qwen200-preset-83483c0-y5YaYbe4/candidate/independent-native.json` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 官方内置预设 **`qwen38-27b@2.0.1`**（`46e36d1`，零外置 TOML，`p75>=140`，`settings_sha256` `a7d452da...`）对照 `qwen38-27b@1.0.0`（375/500）与同批原生 BM25 | 500 / 500 | 75.00%（375/500；`2.0.0` 403/500） | **83.20%（416/500，新高）** | **+8.20 个百分点**（73 胜、395 平、32 负，**`p=7.81e-5`**，5/5 独立历史全胜；较 `2.0.0` +2.60 pp） | 同批新跑原生 BM25 基础线 82.40%（412/500） | **+0.80 个百分点**（51 胜、402 平、47 负，5 本书 3 胜 2 平 0 负，零落后历史） | 73 / 395 / 32 | 24 `eventqa-500-qwen201-preset-46e36d1-gtyxLoLh/candidate/independent-native.json` |
| MemoryAgentBench / ReDial 全池 200 题（单份公开开发历史）/ Recall@5 | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`c648e70`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，13.75%；另测加 `max_cutoff_score=0.35` 为 12.00% 已回退） | 200 / 200 | 13.75% | 13.83% | +0.08 个百分点（中位字符 46,860→812，−98.3%） | 同批新跑原生 BM25 基础线 15.83% | −2.00 个百分点（12 胜、171 平、17 负） | 17 / 166 / 17 | 24 `redial-200-unified-v2-c648e70-MfRRuzI8/candidate/independent-native.json` |
| LongMemEval-S / 全池 120 份独立历史 / 准确率 | 纯 `source_projection.compose(k=60, retain_derived=true)`（`07e0148`）同批对照基线 `budget.compose`（同批叠加 `session_cohesion` 复验为 107/119 持平） | 120 / 120 | 86.67%（104/120） | 93.33%（112/120） | +6.67 个百分点（`p=0.0078`，95% 自助区间 `[+2.50, +11.67]` pp） | 另批同题原生 MemOS OSS 77.59%（90/116，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑；116 交集跨批参照 108/116 对 90/116） | 8 / 112 / 0 | 24 `longmem-pure-proj-native-120-07e0148-aRKhjrJx/audit-stdout.json` |
| LongMemEval-S / 全池 120 份独立历史 / 准确率 | 单套统一候选 v2 对话组合 `advanced_unified_v2.toml`（`c648e70`，`source_projection(k=60, retain_derived=true, restore_source_rank=true)` + `session_cohesion(min_opening_ratio=0.4)`）同批对照基线 `budget.compose` | 117 / 120 | 86.32%（101/117） | 91.45%（107/117） | +5.13 个百分点（`p=0.0703`，95% 自助区间 `[+0.85, +10.26]` pp，全计划缺失界限 `[+4.17, +6.67]` pp） | 另批同题原生 MemOS OSS 77.59%（90/116，同批未重跑单列） | 未测（同批未重跑） | 7 / 109 / 1 | 24 `longmem-v2-restore-native-120-c648e70-ioaBnHXc/audit-stdout.json` |
| LongMemEval-S / 全池 120 份独立历史 / 准确率 | 单套统一候选 v2 升级版对话组合 `advanced_unified_v2.toml`（`0a09dc9`，叠加 `retained_neighbor(85%)` + `session.compose(group_adjacent=true)`）同批对照基线 `budget.compose` | 118 / 120 | 86.44%（102/118） | 90.68%（107/118） | +4.24 个百分点（`p=0.1250`，95% 自助区间 `[+0.00, +8.47]` pp，全计划缺失界限 `[+2.50, +5.83]` pp） | 另批同题原生 MemOS OSS 77.59%（90/116，同批未重跑单列） | 未测（同批未重跑） | 6 / 111 / 1 | 24 `longmem-v2-rn85-native-120-0a09dc9-VxIroLQf/audit-replay.json` |
| LongMemEval-S / 120 份独立历史同批直面 MemOS OSS / 准确率 | 单套统一候选 v2 终版 `advanced_unified_v2.toml`（`3b46c1b`）同批直面原生 MemOS OSS | 116 / 120 | 85.34%（历史旧版同题 99/116） | 90.52%（105/116） | +5.17 个百分点（跨批参照旧版 99/116） | 同批新鲜重答原生 MemOS OSS 76.72%（89/116；历史同题 90/116） | **+13.79 个百分点**（19 胜、94 平、3 负，**`p=0.000855`**，95% CI `[+6.90, +21.55]` pp，全 120 题缺失界限 `[+10.00, +16.67]` pp，6/6 题型全胜或全平） | 19 / 94 / 3（对同批 MemOS） | 24 `longmem-117-v2-vs-memos-samebatch-3b46c1b-XV2PVLI1/audit-replay.json` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 统一行动候选实验版 `advanced_unified_action_candidate.toml`（`8532980`，`ActionExampleComposer(max_examples=2)` + `session_cohesion`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，75/120） | 120 / 120 | 62.50%（75/120） | 79.17%（95/120） | +16.67 个百分点（`p=1.10e-5`） | 同批新跑原生 SkillNudge + streamICL 79.17%（95/120；历史同题序同为 95/120） | 0.00 个百分点（7 胜、106 平、7 负，`p=1.000`） | 21 / 98 / 1 | 24 `alfworld-unified-action-120-8532980-CpaNJNvK/settled-audit.json` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 单套统一候选 v2 分流修复版 `advanced_unified_v2.toml`（`d8fc90b`，`session_cohesion.passthrough` 隔离对话邻域与轨迹聚合）对照冻结官方基线（75/120） | 120 / 120 | 62.50%（75/120） | 75.83%（91/120） | +13.33 个百分点（`p=0.0037`；较 `66d5e24` 干扰版 86/120 回升 +4.17 pp） | 同批新跑原生 SkillNudge + streamICL 77.50%（93/120） | −1.67 个百分点（8 胜、102 平、10 负，`p=0.8145`） | 22 / 92 / 6 | 24 `alfworld-v2-passthrough-120-d8fc90b-iG86rtnL/run/independent-replay.json` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 官方内置预设 **`qwen38-27b@2.0.0`**（`83483c0`，零外置 TOML）对照 `qwen38-27b@1.0.0`（75/120）与同批 SkillNudge + streamICL | 120 / 120 | 62.50%（75/120） | 76.67%（92/120） | **+14.17 个百分点**（21 胜、95 平、4 负，**`p=0.00091`**） | 同批新跑原生 SkillNudge + streamICL 83.33%（100/120，本批波动偏高） | −6.67 个百分点（2 胜、108 平、10 负，`p=0.0386`） | 21 / 95 / 4 | 24 `alfworld-120-qwen200-preset-83483c0-eCJrKiQl/run/independent-replay.json` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 统一候选 v2 叠加通用周期跨轨迹技能归纳 `advanced_v2_windowed_skills.toml`（`c5e531e`，`window_size=5, max_skills=3, failure_audit`）对照 `qwen38-27b@1.0.0`（75/120）、`2.0.0`（92/120）与同批 SkillNudge + streamICL | 120 / 120 | 62.50%（75/120；`2.0.0` 92/120） | **80.00%（96/120，统一配置新高）** | **+17.50 个百分点**（23 胜、95 平、2 负，**`p=1.94e-5`**；较 `2.0.0` +3.33 pp，6 胜 2 负） | 同批新跑原生 SkillNudge + streamICL 85.83%（103/120） | −5.83 个百分点（1 胜、111 平、8 负，`p=0.0391`） | 23 / 95 / 2 | 24 `alfworld-120-wskills-v3-c5e531e-9z2IY4xi/run/independent-replay.json` |
| AgentMemoryBench / DBBench 151 题公开开发序列 / 成功率 | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`53189c7`，含 `min_opening_ratio=0.4` + `max_examples=2`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，112/151） | 151 / 151 | 74.17%（112/151） | 76.16%（115/151） | +1.99 个百分点（`p=0.5811`） | 同批新跑原生 SkillNudge + streamICL 73.51%（111/151；历史同题序 109/151） | +2.65 个百分点（6 胜、143 平、2 负，`p=0.2891`） | 8 / 138 / 5 | 24 `db-os-unified-v2-53189c7-OJZCPUvX/db/independent-replay.json` |
| PersonaMem-v2 / 103 位独立用户开发池 / 准确率 | 通用相邻轮次补全 `retained_neighbor.compose(retain_percent=85)` + `session.compose(group_adjacent=true)`（`a2514a8`）对照同协议基线 `budget.compose`（原归档基线 58/103） | 103 / 103 | 59.22%（61/103；原归档 58/103） | 62.14%（64/103） | +2.91 个百分点（对原归档 +5.83 pp，10 胜 4 负，`p=0.1796`） | 另批同题原生 MemOS OSS 55.88%（57/102，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑；102 交集跨批参照 63/102 对 57/102，13 胜 7 负） | 8 / 90 / 5 | 24 `persona-103-rn85-adj-a2514a8-BndDgiLJ/run/answers.json` |
| PersonaMem-v2 / 103 位独立用户开发池 / 准确率 | 单套统一候选 v2 完整四层对话组合 `advanced_unified_v2.toml`（`66d5e24`，`session_cohesion(min_opening_ratio=0.4)` → `source_projection(restore_source_rank=true)` → `retained_neighbor(85%)` → `group_adjacent`）对照同协议基线 `budget.compose`（原归档 58/103） | 103 / 103 | 59.22%（61/103；原归档 58/103） | 63.11%（65/103） | +3.88 个百分点（对原归档 +6.80 pp，10 胜 3 负，`p=0.0923`，95% 自助区间 `[+0.00, +13.59]` pp） | 另批同题原生 MemOS OSS 55.88%（57/102，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑；102 交集跨批参照 64/102 对 57/102，13 胜 6 负，`p=0.1671`） | 8 / 91 / 4 | 24 `persona-103-unified-v2-full-66d5e24-K4jKUKsz/run/answers.json` |
| PersonaMem-v2 / 102 位独立用户同批直面 MemOS OSS / 准确率 | 单套统一候选 v2 终版对话组合 `advanced_unified_v2.toml`（`3008c96`）同批直面原生 MemOS OSS | 102 / 102 | 55.88%（原归档 57/102） | 61.76%（63/102） | +5.88 个百分点（较原归档 57/102） | 同批新鲜重答原生 MemOS OSS 58.82%（60/102；历史同题 57/102） | +2.94 个百分点（11 胜、83 平、8 负，`p=0.6476`，95% CI `[-5.88, +10.78]` pp） | 11 / 83 / 8（对同批 MemOS） | 24 `persona-102-v2-vs-memos-samebatch-3008c96-7xEqFMLH/run/answers.json` |
| LoCoMo / 全池 120 题（8 份对话历史）/ 准确率 | 单套统一候选 v2 升级版对话组合 `advanced_unified_v2.toml`（`0a09dc9`，`source_projection(restore_source_rank=true)` + `retained_neighbor(85%)` + `session.compose(group_adjacent=true)`）同批对照基线 `budget.compose` | 114 / 120 | 85.96%（98/114） | 91.23%（104/114） | +5.26 个百分点（`p=0.1094`，全 120 题缺失界限 `[+0.00, +10.00]` pp，8 份历史 5 胜 3 平 0 负） | 另批同题原生 MemOS OSS 75.24%（79/105，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑） | 8 / 104 / 2 | 24 `locomo-v2-rn85-native-120-0a09dc9-fJ2i10P7/audit-replay.json` |
| LoCoMo / 330 题（2 份完整历史）同批直面 Counterparts Conan / 准确率 | 单套统一候选 v2 终版 `advanced_unified_v2.toml`（`33bfad0`，含 `projected_sources_only` + `group_adjacent` + `retained_neighbor(85%)`）同批直面 Counterparts Conan | 315 / 330 | 84.81%（历史同 330 题旧版 268/316） | 86.98%（274/315） | +2.17 个百分点（跨批参照旧版 268/316） | 同批新鲜重答 Counterparts Conan 84.76%（267/315；历史同题 260/316） | +2.22 个百分点（22 胜、278 平、15 负，`p=0.3240`，组级 95% CI `[+0.58, +4.20]` pp，2/2 完整历史全胜） | 22 / 278 / 15（对同批 Counterparts） | 24 `locomo-v2-vs-counterparts-330-33bfad0-JnNaoyGR/run/verification.json` |
| MemoryArena / Travel 20 组开发池分片直面 Hy-Memory / PS & SPS | 官方内置预设 **`qwen38-27b@2.0.1`**（`4e6b082`，零外置 TOML）同批并行直面原生 Hy-Memory | 5 组 / 38 人（共同有效 `<100`；BM 单臂 16 组 117 人） | 旧版 1.0.0 仅单组 137 结算 | **PS 29.17%（11/38）· SPS 87.21%** | 同批仅对 Hy-Memory 配对 | 同批原生 Hy-Memory **PS 0.00%（0/38）· SPS 82.71%** | **PS +29.17 pp · SPS +4.50 pp**（逐人 **11 胜、27 平、0 负**，`p=0.000977`；SR 均 0.00%） | 11 / 27 / 0（对同批 Hy-Memory） | 24 `travel-20shards-qwen201-vs-hymemory-4e6b082-5hogSyRS/progress.json` |

- **关键运行指标**：入模中位字符由官方基线 **34,462** 降至统一候选 **1,018.5**（`agentmemory` 为 **6,239.5**），99/100 题触发置信精排收窄；参考字面覆盖由 **82/100** 升至 **99/100**（`agentmemory` 为 **100/100**）；10 Token 输出截断由 **45/100** 降至 **1/100**（`agentmemory` 为 **5/100**）；在线召回 P50／P95／P99 为官方基线 **378.64 / 581.76 / 758.01 ms**、统一候选 **591.39 / 912.31 / 1,122.15 ms**（增加一次 `alime` 片段精排）。
- **原生回执 SHA-256**：`candidate/factcon-sh32k.json` 为 `b3c5b86f2a746601dee5419e03a72552d5966ce8b0f0be1ae655db781fe2ace3`、`official/factcon-sh32k.json` 为 `7074aa374fbf4bf98bcc56f65e2988ead01c6830deb11e9626ee89665928159f`、`candidate/independent-native.json` 为 `acfd7060df29a646b73930bd37d62d97e1e88cf07f98287b2476748ba659d174`、`official/independent-native.json` 为 `452a633cab70f5bca80f830ea27fd2ccff3b9a30667f9d83c6500db8dffb55e9`。
- **口径说明**：本轮验证单套跨基准配置（未携带基准名或题型提示）在 FactCon 32K 上端到端复现了长文档精确取证收益并显著超越同环境原生 `agentmemory`（+11.00 pp），同时离线回放已证明该套配置在 InfBench 摘要 25/25 自动弃权保宽。该批 100 题来自同一份已接触公开开发历史，不直接等同于多历史泛化结论；默认 `qwen38-27b@1.0.0` 保持不变，待补齐 InfBench / EventQA / 对话与 ALFWorld 的跨基准原生复验后再决策是否晋升默认预设。

### InfBench + EventQA 同提交端到端原生验证（2026-12-24，各 20/20 共同有效）

在 24 上基于主仓提交 `7093dd5`（同一模型 `qwen38_27b_junlian_tp4`、同一共享网关、同一 Conan-embedding-v1 与 alime-reranker-large-zh、48,000 字符／160 条预算）完成 `infbench`（20 份独立历史）与 `eventqa-full`（20 题）同提交端到端原生配对（回执目录 `infbench-eventqa-unified-7093dd5-UZNR3Do6`），四臂全部经 `replay_screen_grades.py` 独立复判（各 40/40 项一致）：

- **InfBench（20/20 独立历史，零退化验证）**：统一候选 `examples/advanced_unified_candidate.toml` 在真实 `alime` 打分下 **20/20** 全部触发置信弃权（`passage_filter_abstained=1`），逐题核对 `context_sha256`：**20/20 份实际入模上下文与同提交官方共享重排基线 `advanced_with_shared_reranker` 逐字节完全一致**（中位字符同为 **39,303**，彻底消除旧版定向精排 F1 从 7.45% 跌至 3.09% 的摘要退化）。两轮同输入实测 F1 为 **8.48%** 对 **10.87%**（同批 20/20 逐字节一致的 BM25 两轮波动为 **11.14%** 对 **7.54%**），在线召回 P95 为 **5,513.88 ms** 对 **3,292.85 ms**（增加一次片段置信探测）。原生回执 SHA-256：`infbench-candidate/infbench.json` 为 `743d7b607a6c4b2f06cb8322e07246d24fdfcb0fdd96dc3ac8a9e0f93221d3cc`、`infbench-official/infbench.json` 为 `b2cf806d46e8f1726e0757248b48f271a4c29369d72cc7a1fa83836281907428`。
- **EventQA（20/20 题）**：统一候选 **20/20** 自动触发精排收窄（中位字符 **35,875.5 → 2,293.0**，−93.6%），准确率 **17/20（85.0%）** 优于同提交官方基线 **16/20（80.0%）**（**+5.00 个百分点**，2 胜、17 平、1 负，`p=1.000`），两轮同题原生 BM25 均为 **18/20（90.0%）**；在线召回 P95 为 **6,857.56 ms** 对 **4,226.20 ms**。原生回执 SHA-256：`eventqa-candidate/eventqa-full.json` 为 `623dcf10d5bd140ae1d3e0c253cb159f636e1be47a3befac82549e913f0084c3`、`eventqa-official/eventqa-full.json` 为 `3553664dcf0e943ce2b7f5af87006982b3e33f5e06ffc9fa7d9bb67db66a002b`。

### FactCon 262K 同提交三方原生实测（2026-12-24，100/100 共同有效）

在 24 上基于主仓提交 `8532980`（同一模型 `qwen38_27b_junlian_tp4`、同一共享网关、同一 Conan-embedding-v1 与 alime-reranker-large-zh、48,000 字符／160 条预算及 10 Token 官方答题上限、同一 `dev-pool` 冻结题单）完成 262K 单跳端到端三方原生配对（回执目录 `factcon-sh262k-unified-3way-8532980-K0jkm81J`），两臂均经 `$B/venv/bin/python`（`nltk==3.9.1`）运行 `replay_screen_grades.py --reference-coverage` 独立复判（各 200/200 项判分一致，三臂 100/100 对均有效，归于同一份已接触公开开发历史）：

- **主成绩**：统一候选实验版 [advanced_unified_candidate.toml](../examples/advanced_unified_candidate.toml) 取得 **94/100（94.00%）**，相对同提交官方共享重排基线 **19/100（19.00%）** 提升 **+75.00 个百分点**（**77 胜、21 平、2 负**，`p=1.05e-20`），相对同提交原生 `agentmemory` **69/100（69.00%）** 领先 **+25.00 个百分点**（**28 胜、69 平、3 负**，`p=4.65e-6`），并刷新此前单面板定向选配的历史最佳（93/100）。
- **关键运行指标**：**100/100** 题自动触发精排收窄，入模中位字符由官方基线 **41,555** 降至 **829**（−98.0%，`agentmemory` 为 **6,282**）；参考字面覆盖由 **68/100** 升至 **100/100**（`agentmemory` 为 **98/100**）；10 Token 输出截断由 **70/100** 降至 **2/100**（`agentmemory` 为 **10/100**）；在线召回 P50／P95／P99 为官方基线 **1,284.86 / 1,904.36 / 2,683.49 ms**、统一候选 **2,313.63 / 2,918.88 / 4,731.35 ms**。
- **原生回执 SHA-256**：`candidate/factcon-sh262k.json` 为 `0c491f5a5e7e46695aaaa1d44e0d22f3dbbeb118e41c29d6983d39830b6eb274`、`official/factcon-sh262k.json` 为 `bdaace52b078a5b2c4b577de7ea70577180c09143282db416745dc8557dbeba1`、`candidate/independent-native.json` 为 `76374943b62baf031dbed4d9b727c518b4bc48e3a0a8cacbe7641cd86bd8bcef`、`official/independent-native.json` 为 `46b3dc1a1a0857504f6cfa7e20f51c52b7abae881624993ba376157111a56cbb`。

### LongMemEval-S 120 历史 `projected_session_cohesion` 同题原生消融（2026-12-24，119/120 共同有效）

在 24 上基于主仓提交 `07e0148` 用 `benchmarks/replay_dialogue_composition.py --answer-native` 与 `--audit-native` 对全部 120 份独立公开开发历史执行同题配对（回执目录 `longmem-cohesion-native-120-07e0148-PLxLEiG4`），基线 `budget.compose` 120/120 逐字节复现归档交付，候选加载 [advanced_session_cohesion.toml](../examples/advanced_session_cohesion.toml)（`source_projection.compose(k=60, retain_derived=true)` + `session_cohesion.compose(max_sessions=8, max_followups=6, max_session_chars=4096)`）：

- **主成绩**：计划 **120** 对、尝试 **120** 对、无效 **1** 对（`3a704032` 候选 `EmptyLengthLimitError`）、共同有效 **119/120** 对。`projected_session_cohesion` **107/119（89.92%）**、基线 `budget.compose` **107/119（89.92%）**，持平（**5 胜、109 平、5 负**，`mcnemar_p=1.0`，独立历史重抽 95% 区间 `[−5.04, +5.04]` 个百分点），因未优于基线不计入迭代效果对比表。
- **逐题机制归因**：全部 **5 道净胜题**均由缺失原话补齐驱动（`d01c6aa8` 1/2→2/2、`10d9b85a` 1/2→2/2、`gpt4_88806d6e` 1/2→2/2、`9d25d4e0` 2/5→5/5、`gpt4_7fce9456` 3/6→6/6）；而 **5 道净负题**中，`gpt4_468eb063` 因提前插入同会话跟进把原唯一标注挤出预算（1/1→0/1，条数 76→102），其余 4 道（`9ee3ecd6` 79→103 条、`gpt4_2f56ae70` 37→100 条、`gpt4_93159ced_abs` 50→111 条、`09d032c9` 62→112 条）在标注覆盖未降的情况下因交付条数大幅膨胀引入干扰。该结果表明当前 `session_cohesion(max_sessions=8, max_followups=6)` 预占过多预算，下一步应单测无膨胀的纯 `source_projection.compose(k=60, retain_derived=true)`（离线已达 213/218）并精简统一候选。
- **原生与复核回执 SHA-256**：`native.json` 为 `4ded35a53721cb1cf14ebebaf328ed70d35c2bad43657588f9eddaa938c3d330`、`replay.json` 为 `4040b2518ff2983a3d299be1a3bb423312f347acda3b70c2e3d4c72a6d684420`，`--audit-native` 退出 0 且全部复核通过。

### LongMemEval-S 120 历史纯 `source_projection` 同题原生实测（2026-12-24，120/120 共同有效）

在 24 上基于主仓提交 `07e0148` 用同一脚本 `benchmarks/replay_dialogue_composition.py --answer-native` 与 `--audit-native` 对全部 120 份独立公开开发历史执行同题配对（回执目录 `longmem-pure-proj-native-120-07e0148-aRKhjrJx`），移除 `session_cohesion` 后仅在 `budget.compose` 外层叠加 `source_projection.compose(k=60, retain_derived=true)`：

- **主成绩**：计划 **120** 对、尝试 **120** 对、无效 **0** 对、共同有效 **120/120** 对（120 份独立历史，240/240 次答题交换全部核验）。纯 `source_projection` **112/120（93.33%）** 显著优于同批基线 `budget.compose` **104/120（86.67%）**，提升 **+6.67 个百分点**（**8 胜、112 平、0 负**，双侧精确 McNemar `p=0.0078125`，120 组独立历史自助 95% 区间 `[+2.50, +11.67]` 个百分点）。
- **证据与时延核验**：离线完整标注原话由 **197/218 → 214/218**（标注齐全 **105/118 → 114/118**，漏交 21 → 4 条），组装 P95 为 **6.49 ms**（基线 3.07 ms，较 `projected_session_cohesion` 35.35 ms 快 5.4 倍）；全部 **8 道净胜题**为 `gpt4_f2262a51`、`6a1eabeb`、`d01c6aa8`、`gpt4_93159ced_abs`、`10d9b85a`、`gpt4_88806d6e`、`9d25d4e0`、`gpt4_7fce9456`，实现**零净负**。跨批参照 116 份已结算原生 MemOS OSS 历史（非同批，单列）：纯 `source_projection` 108/116、本批基线 100/116、归档 MemOS OSS 90/116。
- **原生与复核回执 SHA-256**：`native.json` 为 `2451784b993d0bac5cadb9248ccacc8991337abacc5ca05f8db21002d30619ce`、`replay.json` 为 `3f418a5e7896e866de4eed1ef3ad31733fb991e34bd978a552f383681c245777`、`audit-replay.json` 为 `81754f0df3582e43c58a3d29ad024c392b6d1da55c43d3d351f84598e4f5d6b0`，`--audit-native` 退出 0 全部通过。
- **单套统一候选 v2（`restore_source_rank=true` + `min_opening_ratio=0.4`，提交 `c648e70`）120 历史复验（回执 `longmem-v2-restore-native-120-c648e70-ioaBnHXc`）**：计划 **120** 对、无效 **3** 对（候选 1 题 `EmptyLengthLimitError`、基线 1 题 `EmptyLengthLimitError` 与 1 题裁判 `ValueError`）、共同有效 **117/120** 份独立历史（238 次答题交换复核、`--audit-native` 退出 0）。统一候选 v2 取得 **107/117（91.45%）**，优于同批基线 **101/117（86.32%）**（**+5.13 个百分点**，**7 胜、109 平、1 负**，`p=0.0703`，117 组独立历史 95% 自助区间 `[+0.85, +10.26]` pp，全部 120 题缺失配对界限 `[+4.17, +6.67]` pp，最坏情形下仍严格为正）。回执 SHA-256：`native.json` 为 `28d9e69190d6442fb442a14680ecb60cac9126b2d79a096eef6609cd514c4b7a`、`replay.json` 为 `f17c76eb70b34cd6d638c61d986074d3efcf5df26d62e27e57f19a14db0b721f`、`audit-replay.json` 为 `07cd483ab325c9fc6f34f696b93afe54c6b27c671b53296fff284f0eccafbf91`。

### PersonaMem-v2 103 位独立用户 `source_projection` 同题原生复验（2026-12-25，102/103 共同有效）

在 24 上基于主仓提交 `53189c7` 使用 `benchmarks/replay_persona_composition.py --answer` 对公开开发池全部 103 位具备 `composition_candidates` 的独立用户执行同题原生配对（回执目录 `persona-103-proj-native-53189c7-gZ7WnFbD`，`--baseline-coverage-exempt-layer fact` 核验基线 `budget.compose` 103/103 逐字节复现，候选 `source_projection.compose(k=60, retain_derived=true)` 103/103 上下文变化）：

- **主成绩**：计划 **103** 位独立用户、尝试 **103** 位、无效 **1** 位（用户 66 候选 `EmptyLengthLimitError`）、共同有效 **102/103** 位。纯 `source_projection` **56/102（54.90%）** 低于同批基线 `budget.compose` **61/102（59.80%）**（**−4.90 个百分点**，**1 胜、95 平、6 负**，精确 McNemar `p=0.1250`）。因弱于基线，不计入迭代效果对比表，亦不晋升默认预设。回执 `run/answers.json` SHA-256 为 `d9769cea2a746eb39e00f1b5fefd545ce648e2c20fba14a50b7dbc02b9cca52b`。
- **跨基准机制归因**：对比 LongMemEval-S 120（+6.67 pp，8 胜 0 负）与 PersonaMem-v2 102（−4.90 pp，1 胜 6 负）发现：`SourceProjectionRanker.project_ordered()` 对派生记录使用「派生子序列内部名次 `1..N`」计算 `1/(k+rank)` 投影加分，而非其在重排总序中的全局名次。在 PersonaMem-v2 负题中（如用户 542、120 最高派生全局名次仅为第 33、36 名），背景派生项仍拿到 `+1/61` 满分加权，将入模前 10 位中 **5–10 条**高相关直接原话顶换到长提示中段（尽管基线前 15 条原话本已全部装得下）。下一步将测试以「重排总名次」替代派生局部名次（通用排序约束），以同时保留 LongMemEval-S 的缺失原话补齐并消除 PersonaMem-v2 的前排顶换退化。
- **`restore_source_rank=true` 复验（提交 `c648e70`，回执 `persona-103-proj-restore-c648e70-22zoRmYf`）**：复用同一份 103 位独立用户已核验基线答案，启用 `SourceProjectionComposer` 内置 `restore_source_rank=true`（先由投影把缺失原话拉入 48K 预算，再恢复入选原话的原始重排顺序，使前 37–90 条原话前缀与基线逐条一致）。全部 **103/103** 跑完（共同有效 **102/103**，1 题候选截断无效，回执 `run/answers.json` SHA-256 为 `1ba11b72c4a6337919e234070c98ddb14d03bded1733950323b64adc89701b04`）：`proj_restore` 取得 **57/102（55.88%）**，相对逐字节同输入的原始归档基线 **58/102（56.86%）** 呈统计持平（**4 胜、93 平、5 负**，`p=1.000`），相对复跑基线 **61/102（59.80%）** 为 **4 胜、90 平、8 负**（`p=0.3877`；复跑基线相对原归档基线存在 +3 题运行间采样波动）。

### TypeScript 来源投影全局名次离线消融

在 24 以 TypeScript 提交 `d4af16b` 比较 `source_projection.compose` 的两种来源加分顺序。两臂均用 `k=60` 和 `retain_derived=true`，仅切换 `global_lineage_rank`。完整复用先前公开开发面板的重排输入、已授权正文、引文覆盖关系及字符预算，冻结历史 Python 评测壳负责回读、预算和逐条渲染。TypeScript 的默认排序逐条复现历史 Python 投影顺序，两套面板每题的默认交付摘要均匹配此前投影回执。

| 冻结开发面板 | 有效复放 | 入模正文变化 | 证据集合变化 | 完整标注原话 |
| --- | ---: | ---: | ---: | --- |
| LongMemEval-S | 120/120 | 120 | 120 | **214/218 → 210/218**，原话齐全 **114/118 → 113/118** |
| PersonaMem-v2 | 103/103 | 103 | 49 | 本轮未测 |

LongMemEval-S 逐历史完整原话计数为 **1 升、117 平、2 降**。该组装消融的作答与裁判调用均为 **0**，默认预设继续使用原排序。回执目录 `ts-projection-global-rank-replay.LEuxeLCg`。两份回执 `longmemeval-s.json` 和 `personamem-v2.json` 的 SHA-256 分别为 `2484f54122431e4ed3bcb6fc36f2271c7bba829707758ac996da16374ebb188d` 和 `9ef43c67ff526acf7df2403142a97aef11744c44e6bb767c8ca3712ee72dea45`。

### ALFWorld 20 局统一行动候选同提交原生对照（2026-12-24，20/20 独立重放核验）

在 24 上基于主仓提交 `8532980`（`ActionExampleComposer(max_examples=2)` + [advanced_unified_action_candidate.toml](../examples/advanced_unified_action_candidate.toml)）以隔离资产根 `alfworld-24-streamicl-Tpw90cqf/root` 运行 `check-20` 同题序两轮配对（回执目录 `alfworld-unified-action-20-8532980-3PbNZW6O`），两轮均经 `replay_alfworld.py` 独立环境重放核验 **20/20** 有效：

- **成绩**：统一行动候选 **15/20（75.0%）**、同提交官方共享重排基线 **15/20（75.0%）**（相对旧版 0 胜、20 平、0 负，均高于同批可复现的原生 `SkillNudge + streamICL` **14/20（70.0%）**，+5.00 个百分点，1 胜、19 平、0 负）。因未优于同提交基线，不记入迭代效果对比表。
- **机制与行为核验**：候选在 20 局中以零模型形成调用产出了 **15** 条经工具回执确认的成功示例（248/248 项执行回执核验通过），**19/20** 局交付 `example`（总计 **36** 条，17/20 局交付 `max_examples=2` 满额），原始 `source` 条数由基线 **1,430** 压至 **1,027**，菜单外动作提议由 **15** 次（5 局）降至 **12** 次（4 局）；召回中位耗时 **1,965.8 ms** 对基线 **1,765.8 ms**（候选单次长尾 5,953.3 ms 来自共享重排尾延迟）。
- **原生与独立重放 SHA-256**：`candidate/alfworld.json` 为 `594c153c39ee3bd53a34fb6c970f972a0475ef7206158dcee20bccc6bb270ee2`（独立重放 `074f3b70b4439794bebb7982717f715ec57b661022c2bee505e493387f5f3942`）；`official/alfworld.json` 为 `86f3381b9c75633535738a96a0f4d0b4d5b812460f433f267d6a7a8231867f5c`（独立重放 `c5293154b5f03e4ebf304b8f0f67aa298ab99d432448ac20550ab1ed0ab45620`）。该 20 局前缀尚不足以验证 120 局长序列中 `75/120 vs 95/120` 的差距收敛，后续需在 ≥100 局连续公开开发序列上验证。

### ALFWorld 120 局完整公开开发序列统一行动候选结算（2026-12-24，120/120 独立重放核验）

在 24 上基于主仓提交 `8532980`（`ActionExampleComposer(max_examples=2)` + [advanced_unified_action_candidate.toml](../examples/advanced_unified_action_candidate.toml)）以隔离资产根 `alfworld-24-streamicl-Tpw90cqf/root` 运行完整 `dev-pool` 连续 **120 局**（`--rotation 2026-W52`，题序 `units_sha256=9dd7471b...` 与 `qwen38-release-dev-PdQ7P2qT/alfworld` 逐局完全一致，回执目录 `alfworld-unified-action-120-8532980-CpaNJNvK`），并经 `replay_alfworld.py` 完成全部 120/120 局独立原生环境重放核验（`exit=0`）：

- **主成绩**：共同有效 **120/120** 局。统一行动候选取得 **95/120（79.17%）**，与同批从空状态重跑的原生 `SkillNudge + streamICL` **95/120（79.17%）**完全追平（**0.00 个百分点**，**7 胜、106 平、7 负**，`p=1.000`），彻底抹平此前统一预设 **−16.67 个百分点**的缺口；相对同题序冻结官方基线 **75/120（62.50%）**（当时同题序 `SkillNudge + streamICL` 同样为 **95/120**）提升 **+16.67 个百分点**（**21 胜、98 平、1 负**，`p=1.10e-5`）。
- **分段表现（旧版掉队区段全面反转）**：1–20 局 **15/20**（旧版 15/20，竞品 14/20）；21–40 局 **15/20**（旧版 15/20，竞品 17/20）；41–60 局 **14/20**（旧版 9/20，竞品 14/20）；61–80 局 **17/20**（旧版 11/20，竞品 16/20）；81–100 局 **20/20**（旧版 13/20，竞品 19/20）；101–120 局 **14/20**（旧版 12/20，竞品 15/20）。
- **机制与时延核验**：零模型形成调用产出 **95** 条经真实工具回执确认的成功示例（1,380/1,380 执行回执核验通过），**119/119** 局有历史场景交付 `example`（总计 **236** 条），原始 `source` 条数由旧版 6,217 降至 **5,555**，菜单外动作提议由旧版 **107** 次大幅降至 **64** 次（−40.2%），总模型轮次 **1,380** 轮低于同批竞品 **1,403** 轮；在线召回 P50／P95／P99 为 **2,286.98 / 2,751.45 / 2,858.77 ms**（快于旧版 P95 3,356 ms / P99 4,203 ms）。
- **原生与独立重放 SHA-256**：`candidate/alfworld.json` 为 `480d09727494e058d5a144ca271683d35647675af83ebed4a096240e4daaab27`，`candidate/independent-replay.json` 为 `53e2b9aac692e932388c697405fbd591b33e96f2a9f1564111e3b68f8fc64665`。

#### ALFWorld 120 局无 `session_cohesion` 消融与开场占比自适应门控（2026-12-25）

在同一 120 局公开开发序列上基于提交 `100945f`（仅保留 `ActionExampleComposer(max_examples=2)` + `source_projection` + 长源置信弃权，移除 `session_cohesion`）运行消融（回执目录 `alfworld-unified-v2-120-100945f-F3V6S4Dj`），经 `replay_alfworld.py` 完成 **120/120** 独立环境重放核验（`exit=0`）：

- **因果拆解**：无 `session_cohesion` 取得 **84/120（70.00%）**（同批原生 `SkillNudge + streamICL` **93/120**，4 胜 13 负，`p=0.049`），相对旧官方基线 75/120 为 **+7.50 pp**（17 胜 8 负，`p=0.1078`）；而叠加 `session_cohesion` 的 `8532980` 版达到 **95/120（79.17%）**，相对无聚合版再提升 **+9.17 个百分点**（**15 胜、101 平、4 负**，`p=0.0192`）。回执 SHA-256：`candidate/alfworld.json` 为 `28d4100b788e3414e008e73acae08b490a81e1c8548049683f51a2fef5f204c5`，`candidate/independent-replay.json` 为 `a8c6813039bb404c26b689806f6672ac0d045c7b2bc2691af96616fa4565264f`。
- **开场占比门控（提交 `53189c7`）**：实测 6 个面板靠前 30 条已排序来源的 `ordinal == 0` 占比发现清晰结构分界——多轮对话面板（LongMemEval-S 120 题、LoCoMo 120 题、PersonaMem-v2 49 题）最大仅 `0.03`（`≥0.40` 为 **0/289**）；交互轨迹面板（ALFWorld 108/119、DBBench 38/40、OSBench 38/40）中位数为 **1.00**。在 `SessionCohesionConfig` 新增 `min_opening_ratio=0.4` 并更新 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 后，已在 24 实机离线逐字节复核：LongMemEval-S **120/120** 与纯 `source_projection`（112/120，8 胜 0 负）逐字节一致，LoCoMo **120/120** 与基线逐字节一致（零退化），同时交互轨迹自动激活同会话聚合。

#### 修正会话聚合对编号格式的依赖

旧预设对靠前来源统计 `ordinal == 0`。回归固定同一组会话、时间、正文、初排、预算和授权。旧代码在会话内从 0 编号时提前补交同会话结果，改用整份历史编号或从 1 起算后回退至原序。对话和轨迹导入器的编号方式不同，旧规则据此对面板采用了不同的组装路径。

`qwen38-27b@2.0.2` 使用 `session_cohesion.compose(require_tool_result=true)`。候选须在当前授权范围内，并且不属于原子交付组。只对本次排序中同时含宿主明确标记的工具结果和其他同会话候选的会话提前补交，沿用预算、会话和跟随条数上限。无适用会话时走已配置的透传组装。旧参数 `min_opening_ratio` 和 `opening_probe_limit` 已移除。对照回归包括权限收窄、撤回、HTTP 和 SDK 交付，以及预设版本和配置摘要。旧成绩使用原提交与冻结配置重放，新版本的公开开发原生评分独立结算。

24 以提交 `1437923` 生成 `2.0.2` 跨任务冻结清单，真实运行 TypeScript Node **24.11.0**，核验 `require_tool_result=true`、默认 **8** 个会话、**6** 条跟随证据及 **4,096** 字符会话上限，以及整次 **48,000** 字符、**160** 条候选预算。生成调用 **0**。实际装配摘要为 `5ad9e7a532b4ee6369e621067672ee703c41832aaa0a36d1754aa511f1bfe529`，设置摘要为 `0a4798bb2383bce708ecdf1a92cd1617e7d78a1a379583f6f299c5b65cb1e773`。冻结清单 `ts-qwen202-session-cohesion-preflight.ehSiZ6aL/candidate-freeze.json` SHA-256 为 `3d06811e0d7ac3b44288553dcced83abc84158754f0b2964d410405332d50914`。

#### 2.0.2 统一预设的 EventQA 和 OSBench 原生复验

EventQA 复验使用五份冻结公开开发历史共 **500** 题，TypeScript 候选从空状态形成。两臂重新按原生提示作答和判分，沿用同一模型、共享生成限流、**48,000** 字符和 **160** 条候选预算、关闭作答思考和 **40** 个作答 token。原生 MemOS OSS 检索复用已核验的冻结快照，SHA-256 为 `0880d7e7450fa0f31ec106d64a6adc97a401475c8d37e42916ee497f8b31ea24`。本次评分前逐题核验 **500/500** 份检索，排除 **0** 份，新增模型调用 **0**。

首个启动器 `ts-eventqa-qwen202-native500.wXeWkKwb` 在解析预检参数时退出。该入口要求已有检索回执和专用 MemOS 工作者二选一。更正后用离线入口校验既有检索，在线入口已开始评分。续跑目录 `ts-eventqa-qwen202-native500-v2.kQ6s2UjN` 的 `plan.json` SHA-256 为 `2de65b7c7686ecbfdaf406296221ae7a693dbb7e10f951d8799bf369a9e109e7`，`preflight.json` 为 `ecacc3bde583201c128a3ab60fba9a2eeef2f747d14418dc711fb0324dc040d7`。评分完成后逐题离线复判。

已独立复判冻结题序前 **10/500** 题。逐字比对两臂归档中的 **20** 份实际作答请求与官方模板重建结果，并独立复算 **20** 项原生判分，新增模型调用为 **0**。除各臂按原生方式送达的检索上下文外，问题、系统提示、模型设置和输出上限均按同一官方协议重建。**10/10** 对共同有效，TypeScript `1437923` 和同批原生 MemOS OSS 均为 **9/10（90.00%）**，差 **0.00** 个百分点（1 胜、8 平、1 负）。目录 `ts-qwen202-eventqa-prompt-prefix10.aWvGswcU` 中，`verified.json` SHA-256 为 `f7d6c824a7f99be25e1a9b0f89ede77264c58ba446ba09eb8b3662c34aa5d677`，`plan.json` 为 `9cdab502b4a651e183a2506a0f79478f6dbfdee936713a869f35c710bcc74c2d`。

首 **25/500** 题已独立复判，前 **10** 题的双臂快照逐条一致。**25/25** 对共同有效，TypeScript `1437923` **23/25（92.00%）**，同批原生 MemOS OSS **20/25（80.00%）**，差 **+12.00** 个百分点（5 胜、18 平、2 负）。**50** 份实际请求逐字匹配官方模板及各臂上下文，原生判分复算 **50** 项，新增模型调用 **0**。目录 `ts-qwen202-eventqa-prompt-prefix25.BPUneCJF` 的 `verified.json` SHA-256 为 `2e2f08878f2aac2445bc79cdcd0833348ea94b808a29b73a27779551a2b10ad7`。

首 **50/500** 题已独立复判，原评分协议和前 **25** 题的快照逐项一致。**50/50** 对共同有效，TypeScript `1437923` **43/50（86.00%）**，同批原生 MemOS OSS **40/50（80.00%）**，差 **+6.00** 个百分点（8 胜、37 平、5 负）。逐字核对 **100** 份实际作答请求并复算 **100** 项原生判分，新增模型调用为 **0**。回执 `ts-qwen202-eventqa-prompt-prefix50.7es65X4F/verified.json` SHA-256 为 `5ccbf9ce72e1a22fa11d1decc5c0fcd684730c77c05ce20d29e8b1208a0df60b`，冻结快照 `eventqa-full.json` 为 `e40429ddec1fbc177f2e4638f03bde110e993e4fd1b38b541f6411a01e90bbfc`。

首 **75/500** 题已独立复判，前 **50** 份配对的原始快照和复判回执逐项一致，新增 **25/25** 对共同有效。TypeScript `1437923` **63/75（84.00%）**，同批原生 MemOS OSS **61/75（81.33%）**，差 **+2.67** 个百分点（9 胜、59 平、7 负）。逐字复建 **150** 份原生作答请求，复算 **150** 项原生判分，新增模型调用为 **0** 次。回执 `ts-qwen202-eventqa-prompt-prefix75-verified-env.Ibs7mnYQ/verified.json` SHA-256 为 `459c9f88a9e90218fe5cfdfe48761e6a491fc04d2690b227101d5aa79e254af6`，`eventqa-full.json` 为 `64e68471c29efee323bc31f6a193c5442cea731bc0d2c4a340508188c47a2db4`。

首 **100/500** 题中 **100/100** 对共同有效。TypeScript `1437923` 的 SubEM 为 **81/100（81.00%）**，同批原生 MemOS OSS **82/100（82.00%）**，差 **−1.00** 个百分点（11 胜、77 平、12 负）。新增 **25/25** 对中两臂分别为 **18/25** 和 **21/25**（2 胜、18 平、5 负）。前 **75** 题的原始记录、归档摘要和判分逐项一致。复建 **200** 份实际作答请求并逐字核对原生提示，复算 **200** 项原生判分，新增模型调用为 **0**。回执 `ts-qwen202-eventqa-prompt-prefix100.gJRN7av4/verified.json` SHA-256 为 `546bbec45e7a01f4717855e808c9cfee23d104189f2153775d2c6b9f72151a79`，同目录原始快照 `eventqa-full.json` 为 `9d7d9a8ef854a666302bf7a4486177f70d75359eca3520dfd9d85a38d81dcb24`。

前 **200** 题的原生提示核验已启动，继续使用相同冻结题序，复核前 **100** 题的原始记录与逐题复判后再结算。控制器 `ts-qwen202-eventqa-prompt-prefix200.KxddTOxp/plan.json` SHA-256 为 `dd30c61e44acf0ed3d7531ba6b23db0120da918a28bb95856e16a26ada697c7a`。计划新增作答及裁判调用为 **0**。

前 **200/500** 题已独立复判，覆盖两份完整开发历史，**200/200** 对有效。TypeScript `1437923` 与同批原生 MemOS OSS 均为 **164/200（82.00%）**（19 胜、162 平、19 负）。前 **100** 道原始快照与逐题判分一致。回执 `ts-qwen202-eventqa-prompt-prefix200.KxddTOxp/verified.json` SHA-256 为 `cfb33fbc1f973ce866a278b4e10087e585169e8e920030ab8cbfc6eafcb301fc`。

第三份历史 **100/100** 对有效，候选 **85/100**、同批原生 MemOS OSS **80/100**（12 胜、81 平、7 负）。累计 **300/500** 题独立复判，**300/300** 对共同有效。候选 **249/300（83.00%）**、同批原生 MemOS OSS **244/300（81.33%）**，差 **+1.67** 个百分点（31 胜、243 平、26 负）。前 **200** 道原始快照、请求归档摘要及逐题判分一致。逐字核对两臂全部 **600** 份原生作答请求和各臂上下文，复算 **600** 项官方 SubEM，新增模型调用为 **0**。回执 `ts-eventqa-qwen202-offline-checkpoint.p6Q5CwSL/verified.json` SHA-256 为 `5816f89a71345c910a87267eea94028050736effc99b7a5ebe42f1f3275b6edc`，同目录原始快照 `eventqa-full.json` 为 `5766c0526032143f50784d1777f57e22674f62ae1101982365eed280cb9c247d`。

第四份历史 **100/100** 对有效，候选 **85/100**，同批原生 MemOS OSS **88/100**（7 胜、83 平、10 负）。累计 **400/500** 题独立复判，**400/400** 对共同有效。TypeScript `1437923` **334/400（83.50%）**，同批原生 MemOS OSS **332/400（83.00%）**，差 **+0.50** 个百分点（38 胜、326 平、36 负）。前 **300** 题的原始快照、归档摘要和逐题判分保持一致。全部 **800** 份实际请求逐字匹配原生模板，**800** 项原生判分复算，新增模型调用 **0**。回执 `ts-eventqa-qwen202-offline-prefix400.tOK1Sjah/verified.json` SHA-256 为 `0655a8f92c14a4d50bcd4385176631fd1db028729156d7ab7dec0f0a6cf91a49`，同目录冻结快照为 `b4a295fdc3d6ec78e3d79a40f7ad5130b9f981024915bf931d91e0cde3d43596`。

前 **425/500** 题已独立复判，**425/425** 对共同有效。TypeScript `1437923` 的 SubEM 为 **353/425（83.06%）**，同批原生 MemOS OSS 为 **350/425（82.35%）**，差 **+0.71** 个百分点（42 胜、344 平、39 负）。第五份历史的前 **25** 题为 **19/25（76.00%）对 18/25（72.00%）**，差 **+4.00** 个百分点（4 胜、18 平、3 负）。前 **400** 题的快照、实际作答归档摘要和逐题判分一致。**850** 份实际请求逐字匹配原生模板，复算 **850** 项原生判分，新增模型调用 **0**。

复判 `ts-eventqa-qwen202-offline-prefix425.cR2oMvDV/verified.json` SHA-256 为 `05da9658b6d078e3bfa0084bf47f3e27d2a1bcb88cca84f0af278c73de9be0a9`，同目录原始快照 `eventqa-full.json` 为 `429c21bf34e516b1e03bf627d5e075d8bba4932f54af55ac1b65622af510de07`。

前 **450/500** 题已独立复判，**450/450** 对共同有效。TypeScript `1437923` 的 SubEM 为 **377/450（83.78%）**，同批原生 MemOS OSS 为 **371/450（82.44%）**，按未舍入分数差 **+1.33** 个百分点（46 胜、364 平、40 负）。第五份开发历史的前 **50** 题为 **43/50（86.00%）对 39/50（78.00%）**，差 **+8.00** 个百分点（8 胜、38 平、4 负）。原 **425** 题的快照、作答归档摘要和逐题判分一致。两臂 **900** 份实际请求逐字匹配原生模板，复算 **900** 项原生判分，新增模型调用 **0**。

复判 `ts-eventqa-qwen202-offline-prefix450.MAnXvUXQ/verified.json` SHA-256 为 `dddd782340ed92f60cda781f58c25eb995bc3663a9189c1b3c28808a07941457`，同目录原始快照 `eventqa-full.json` 为 `ee43d9e102714dd5747e1bb0ca8bcfac5f7726a75ad60abe3d4662f93e44f896`。

前 **475/500** 题已独立复判，**475/475** 对共同有效。TypeScript `1437923` 的 SubEM 为 **397/475（83.58%）**，同批原生 MemOS OSS 为 **392/475（82.53%）**，按未舍入分数差 **+1.05** 个百分点（47 胜、386 平、42 负）。第五份开发历史的前 **75** 题为 **63/75（84.00%）对 60/75（80.00%）**，最后新增 **25** 题为 **20/25 对 21/25**。前 **450** 题的快照、作答归档摘要和逐题判分一致。两臂 **950** 份实际请求逐字匹配原生模板，复算 **950** 项原生判分，新增模型调用 **0**。

复判 `ts-eventqa-qwen202-offline-prefix475-v2.QQWD8pWp/verified.json` SHA-256 为 `db931be95284af0aa8a589c703d15e3c971a7def5caf7ec2cd833d6723218db1`，同目录原始快照 `eventqa-full.json` 为 `401af2da58a047b08124a8867866be92d471dd4e3845c52cd112cfa44c261377`。

冻结公开开发题单 **500/500** 题已独立复判，**500/500** 对共同有效。TypeScript `1437923` 和同批原生 MemOS OSS 的 SubEM 均为 **415/500（83.00%）**，差 **0.00** 个百分点（47 胜、406 平、47 负）。第五份历史合计 **81/100 对 83/100**，最后新增 **25** 题为 **18/25 对 23/25**（差 **−20.00** 个百分点）。前 **475** 题快照、作答归档摘要及逐题判分保持一致。两臂 **1,000** 份实际请求逐字匹配原生模板，复算 **1,000** 项原生判分，新增模型调用 **0**。

全量复判 `ts-eventqa-qwen202-offline-full500.CjJQI2FE/verified.json` SHA-256 为 `6882d92fbeb848ad367f79f1b4389d4ba10ce2b269c6bd6ab5589f5a3a22456d`，同目录原始快照 `eventqa-full.json` 为 `2c029d0e970a6712e17b96ede859bdc6a73a24b580b392381aba416c312fab40`。

MemoryAgentBench 常规归档复判现会用原生召回正文和官方模板逐字核对 MemOS OSS 的实际作答请求。24 复放上述 EventQA 的 **100** 对和 ReDial 的 **25** 对，核验 **125** 份 MemOS OSS 原始请求并复算两臂共 **250** 项原生判分，新增模型调用为 **0**。回执 `ts-mab-memos-native-request-check.r9PaPjTY/audit.json` SHA-256 为 `273a52265094807f96246ac53be37fb228c61b1560a4fa3d5045871ff4880763`。

OSBench 使用同一 `2.0.2` 冻结预设、`2026-W53` 的完整公开开发题序 **150** 题和原生 SkillNudge + streamICL。预检核对原生运行器、适配器、工具镜像、环境、辅助模型和共享生成限流，新增模型调用 **0**。控制器等待三个已排队的 OSBench 批次完成，再从空状态运行双臂并重放动作评分。目录 `ts-osbench-qwen202-native150.GbkFwrXz` 的 `plan.json` SHA-256 为 `c039be2d077db8d80b474668a2f3bf8722e686380ed9fe7445f57fe76728aa5f`，`run.py` 为 `4323a6a5316e0153729f5966867ba0e818060f84b0f69dee4373934a84dba999`。两项均使用公开开发题单，统一预设、旧版及实验选配按各自冻结配置结算。独立留出继续封存。

OSBench 原启动器的 `omni-venv` 缺少 `agentrl`，第一轮隔离验证改用原生 Docker 模块匹配的 `dbbench-venv`，随后暴露出 FAISS 元数据缺失。补入原运行资产后，第二轮预检识别出通用依赖目录中的 NumPy **2.5.5** 遮盖了冻结版本 **2.4.1**。第三轮优先加载该轮原生资产中的 FAISS **1.11.0** 和 NumPy **2.4.1**，并在启动评分前核验 Python 环境、Docker 模块摘要、Docker 依赖、streamICL 源码与包版本。恢复目录 `ts-osbench-qwen202-native150-runtime-recovery-v3.qvLPweoJ` 的 `plan.json` 与原计划逐字一致，`runtime-preflight.json` SHA-256 为 `bb429532b4d4b5ccfe7adf5e5754be332efbc4facef6946659439ddd207f472d`。控制器已运行，原辅助服务的模型目录检查返回 `ConnectError`，待原清单重新核验通过后进入评分。当前 **0/150** 道已评分，预检新增模型调用 **0**，原批及隔离失败回执均保留。

#### 2.0.2 统一预设的 FactCon 三项原生复验

FactCon 32K 单跳、262K 单跳及 262K 多跳各用原冻结公开开发池的 **100** 道题。三项使用同一 `1437923` 的 TypeScript `2.0.2` 装配，无外置阈值或事实链实验配置。两臂各自从空状态形成并重新作答，指定主对照为原生 `agentmemory@0.9.29`。沿用原生模板、官方 SubEM、**48,000** 字符和 **160** 条候选预算、**10** 个作答 token、关闭思考及共享生成限流。预检逐项核对完整题单、官方配置与数据摘要、原生安装文件和共享向量清单，新增模型调用 **0**。32K 单跳已进入评分，控制器按计划串行执行及独立复判全部三项。

目录 `ts-factcon-qwen202-native300.HlLeDX70` 的 `plan.json` SHA-256 为 `fe389eafcab995691e4459e9ecdd3b066711c81abc3a9030bd25f9a1dae6a3a4`，`run.py` 为 `0c26922a42cce5562393bc0403cfd4ed330b01112c00ad340b743d650eba8fcd`。三项分别结算。单跳 262K 和多跳 262K 的冻结题位置摘要相同，两项的官方任务配置独立核验。

FactCon 32K 单跳已独立复判冻结题序前 **10/100** 题。**10/10** 对共同有效，TypeScript `1437923` 的 SubEM **8/10（80.00%）**，同批原生 agentmemory **7/10（70.00%）**，差 **+10.00** 个百分点（2 胜、7 平、1 负）。**20** 份实际作答请求逐字匹配官方模板及各臂证据，独立复算 **20** 项原生判分，新增模型调用 **0**。回执 `ts-qwen202-native-prefix10-mab.zU2ojb9c/factcon-sh32k/verified.json` SHA-256 为 `356442fe3269a65bd8e0d6716529c311987a67e3330427e0eb672bb0c6e7f74b`。

FactCon 32K 单跳复判扩展至前 **25/100** 题，原 **10** 份快照和原始作答回执逐项一致。**25/25** 对共同有效，TypeScript `1437923` **23/25（92.00%）**、同批原生 agentmemory **20/25（80.00%）**，差 **+12.00** 个百分点（4 胜、20 平、1 负）。**50** 份实际作答请求逐字匹配原生模板与证据，**50** 项 SubEM 判分复算一致，新增模型调用 **0**。回执 `ts-qwen202-native-prefix25-mab.RN01pYav/factcon-sh32k/verified.json` SHA-256 为 `b31fcd47fca03931ee19eaca5734da9dda91a70f2e1208d566b0a8af1f0035db`。

前 **50/100** 题独立复判全部有效。TypeScript `1437923` 的 SubEM **45/50（90.00%）**，同批原生 agentmemory **42/50（84.00%）**，差 **+6.00** 个百分点（6 胜、41 平、3 负）。新增 **25** 对两侧各答对 **22** 题。前 **25** 题的原始快照和作答归档摘要逐项一致。**100** 份实际作答请求和 **100** 项原生判分通过复核，新增模型调用为 **0**。回执 `ts-qwen202-factcon-sh32k-native-prefix50-v2.HB1BfbVN/factcon-sh32k/verified.json` SHA-256 为 `5d03b25693bedcc507c95fdf7e713da7168e8b154a0646cf7bdd6e84c2524679`，同目录快照 `factcon-sh32k.json` 为 `e41df08483b97084845b771a591acc461ff50b834a2ae20f4fe9b1885c09bf97`。

32K 单跳全量 **100/100** 对共同有效。TypeScript `1437923` 的官方 SubEM 为 **94/100（94.00%）**，同批原生 agentmemory 为 **82/100（82.00%）**，差 **+12.00** 个百分点（15 胜、82 平、3 负）。新增后 **50** 对为 **49/50 对 40/50**。独立进程先校验原 **50** 题的回执和逐题归档摘要，再逐字复建两臂 **200** 份原生请求、复算 **200** 项判分，新增模型调用 **0**。

完整作答回执 `ts-factcon-qwen202-native300.HlLeDX70/factcon-sh32k/factcon-sh32k.json` 的 SHA-256 为 `31e3259396f2f97657f32ec90350ecffa30c20719fa83e99e2e424228493b842`，常规离线复判 `independent-native.json` 为 `dbbe67e39985706dffd93cba0f1d8d82401156325e9136819c27cbdac59dc191`。原生提示独立复核 `ts-qwen202-factcon-sh32k-native-exact100-v2.ttW9dXCt/factcon-sh32k/verified.json` 为 `80fc13121a507b567a37be7c08d52e1653a6fb8375c983db94def374a6343bc2`。262K 单跳和多跳的回执分别结算。

262K 单跳全量复判 **100/100** 对有效。TypeScript `1437923` 的官方 SubEM 为 **94/100（94.00%）**，同批原生 agentmemory 为 **71/100（71.00%）**，差 **+23.00** 个百分点（26 胜、71 平、3 负）。原生评分回执 `ts-factcon-qwen202-native300.HlLeDX70/factcon-sh262k/factcon-sh262k.json` SHA-256 为 `11a67bba8b2f8e929c67638897fd1e84e86250172eded8472a286a40ae0c71d4`，独立复判 `independent-native.json` 为 `e0413c0ab6bc5936bf466c1c5545cc2f7d8dcdbbcfabc86b611e96accb308fdb`。多跳使用原任务配置继续结算。

262K 多跳前 **50/100** 题已独立复判，**50/50** 对共同有效。TypeScript `1437923` 的 SubEM 为 **3/50（6.00%）**，同批原生 agentmemory **1/50（2.00%）**，差 **+4.00** 个百分点（3 胜、46 平、1 负）。逐字重建 **100** 份原生请求，复算 **100** 项原生判分，新增模型调用 **0**。回执 `ts-factcon-qwen202-mh262k-prefix50.53TjLSZ9/verified.json` SHA-256 为 `10e3745b3e50e2a9be7ce9bbd968b8dc0a2c88551e78f9a7f92b77f6b0cc4cf1`，同目录原始快照为 `f90fb8c2cc8841a9c999e5403b98466471469c665dbfc8531583a3f35ac60a02`。

262K 多跳复判扩展至冻结题序前 **75/100** 题。**75/75** 对共同有效，TypeScript `1437923` 的 SubEM 为 **3/75（4.00%）**，同批原生 agentmemory 为 **1/75（1.33%）**，差 **+2.67** 个百分点（3 胜、71 平、1 负）。新增 **25** 题两个系统均为 **0/25**。前 **50** 题的原始回执、作答归档摘要及运行协议逐项一致，已逐字核对 **150** 份原生请求并复算 **150** 项判分，新增模型调用 **0**。回执 `ts-factcon-qwen202-mh262k-prefix75.U9sOfDyH/verified.json` 的 SHA-256 为 `e904088fa429b191214b3ddc81b225b6e7ae7dc38a0a2727857e7c5ff0e8b190`，同目录原始快照为 `6b39962e3cdea379c8f9a3e1fd1c0d22035038488fe4d566243f82d1099a40b6`。

262K 多跳完整冻结开发批已独立复判，**100/100** 对共同有效。TypeScript `1437923` 的 SubEM 为 **3/100（3.00%）**，同批原生 agentmemory 为 **2/100（2.00%）**，差 **+1.00** 个百分点（3 胜、95 平、2 负）。最后 **25** 题为 **0/25** 对 **1/25**。前 **75** 题原始回执与作答归档摘要逐项一致，两臂 **200** 份原生请求逐字重建，**200** 项原生判分全部复算，新增模型调用 **0**。

`ts-factcon-qwen202-mh262k-exact100-v2.BAJ6mWWT/verified.json` SHA-256 为 `f10e72f6a595b9564d73cd0a4244d4b4729216db86f28f8d984c761f2cdea0d3`，同目录快照 `factcon-mh262k.json` 为 `62e2245912e7d47d2c159e7409f77d3995b39012f495f0e66f1c340483cc8fae`。

三项原生评测控制器已正常退出。逐项核对 **3** 份原生配对回执和 **3** 份独立复判回执，覆盖各子项 **100/100** 对有效结果。总账 `ts-factcon-qwen202-native300.HlLeDX70/verified.json` 的 SHA-256 为 `5b4206524c68e1e0d51f800e31fc610e6b2c3bef69d71c310c079121afb10083`。

在这 **75** 题上，用已冻结并通过答案输入隔离复核的整链选配作为证据参照，按原题逐一匹配历史链条所引用的原文。整链选配在其中 **70** 题选出了路径，共引用 **169** 次来源。统一预设的原始分块在 **69/70** 题包含参照路径的全部来源文字。实际交付引用的来源全文在 **37/70** 题包含全部文字，截取后真正入模的正文在 **30/70** 题逐字包含全部文字。另 **7** 题是相关来源全文已齐、最终片段仍缺少部分文字。结果只计历史链条原文覆盖，异文表达和其他可行路径未纳入这个统计。复核沿用全部 75 个位置，模型调用为 **0**。

覆盖回执 `ts-factcon-mh75-source-delivery-proof.fuuxKU3E/verified.json` 的 SHA-256 为 `fae23fb244790500b3ea37942600bbf8f7417b7c889f3ebe90a4f4215841cab3`。

在原冻结 TypeScript 装配的隔离副本记录授权来源和可见区间，**75/75** 份正文及交付引用逐字复现原归档。对历史路径的 **70** 题，候选解析后、片段预筛后及重排后的字面完整覆盖均为 **69/70**（**168/169** 次来源引用）。组装阶段的长文短名单执行后为 **38/70**（**110/169** 次），其中 **45/70** 题的保留来源全文包含完整参照路径。最终入模为 **30/70**（**83/169** 次）。逐题对照，短名单阶段丢失 **31** 道完整覆盖，之后的组装与交付阶段再丢失 **8** 道。用时与答题质量另按各自原生回执登记。此轮 **75** 次嵌入、**150** 次重排，新增作答和判分调用 **0**。

阶段回执 `ts-factcon-mh75-recall-stage-replay-v2.dINJrWeU/verified.json` SHA-256 为 `6242b307acbc51db4f18b420c39acf96120eedfd6bbf516a1e0c517f8cfdd3d3`，同目录 `plan.json` 为 `f55e53ed84ff97da2ddb33a8fb55e1809faadcc876d45f0ac224caac8e26242f`。

在同一题序、历史、重排服务和 **48,000** 字符预算下，单独移除组装阶段的长文短名单 `long_focused_shortlist`。此前各阶段的逐题参照覆盖保持一致。组装前完整字面覆盖从 **38/70** 升至 **69/70**，最终入模完整覆盖从 **30/70** 降至 **3/70**，字面来源引用从 **83/169** 降至 **22/169**。**66/75** 份入模正文变化，正文字符中位数从 **897** 升至 **41,426**。**48/70** 题最终少交付至少一处原文，**0/70** 题增加。消融使用 **75** 次嵌入和 **75** 次重排，新增作答与判分为 **0**。回执 `ts-factcon-mh75-shortlist-ablation.QTxCQL1m/verified.json` SHA-256 为 `79433efa79230b7aa8f0db6011d5daec7499d931dfa9f14f6fc2a52bc61b5b95`，同目录 `plan.json` 为 `8226a7a3650b2d2eaa55e2286c24c94f7d82d22239ff4eef486662972c01ef3f`。

同一批另做宽度消融，仅将 `focused_passage_shortlist.options.max_passages` 从 **12** 改为 **24**。短名单之前的逐题参照覆盖保持一致。组装前完整原文覆盖从 **38/70** 升至 **43/70**，最终从 **30/70** 升至 **35/70**，字面来源引用从 **83/169** 升至 **91/169**。**8/70** 题最终增加至少一处原文，**0/70** 题减少。**66/75** 份入模正文变化，正文字符中位数从 **897** 增至 **1,760**。消融使用 **75** 次嵌入和 **150** 次重排，新增作答与判分为 **0**。回执 `ts-factcon-mh75-shortlist24-replay.DngK4KLO/verified.json` SHA-256 为 `9032ac5ed1619882d28f6572844b842cceff55f2ec548ee86b17717d9439fe61`，同目录 `plan.json` 为 `1718d6e96ed1b34f2997d792f979331e3a03028023ce357f9b3282d6ea4b3102`。

#### 2.0.2 统一预设的 DBBench 和 ALFWorld 原生复验

DBBench 按 `2026-W53` 原公开开发题序复验 **151** 题。TypeScript `1437923` 使用同一 `2.0.2` 冻结装配，两臂从空状态运行，主对照为原生 SkillNudge + streamICL。预检核对了官方题单、运行器、工具适配、MySQL **8.0.44** 的原镜像、原生提示、共享辅助模型与生成限流，新增模型调用 **0**。已进入评分，随后逐题重放双臂动作和官方判分。目录 `ts-dbbench-qwen202-native151.OkgINFUQ` 的 `plan.json` SHA-256 为 `329b993a03a0a9bac2d463b763bc61a774ed9ed56ccceb3f5a8718e137c8ec7e`，`run.py` 为 `5acc448e01e0da3abf459e803e9e02767fa063481edab87ed4f528ac7017c450`。

冻结题序前 **75/151** 题已独立复判。**75/75** 对共同有效，TypeScript `1437923` 的原生成功率为 **58/75（77.33%）**，同期原生 SkillNudge + streamICL 为 **61/75（81.33%）**，差 **−4.00** 个百分点（0 胜、72 平、3 负）。在相同 MySQL **8.0.44** 镜像上逐臂重放 **625** 个动作，核验 **477** 条执行回执和 **150** 份逐臂官方判分。复判无需行序重试，新增模型调用 **0**。评分后再次确认原批前 75 题逐项一致。

按同一冻结题序跨批核对，历史 `2.0.1`（`ecb9f19`）在前 75 题为 **58/75 对其原生对照 58/75**。两次候选总分一样，逐题有 2 胜、71 平、2 负；原生对照两次为 **58/75、61/75**，逐题有 7 项翻转。该核对只比较归档，候选版本间的因果影响仍待配对验证。完整 151 题继续按原队列运行。

离线复判 `ts-dbbench-qwen202-prefix75.ST5i6U39/verified.json` 的 SHA-256 为 `97b562416a179b58028301080634fb1de9c7effdea89fd4e5f388f95d9abdfdc`，同目录原生判分回执为 `fbe76f3aa2fdbc2d4c6df995673b7b06311ecc322680f98097c7a4acc0f3f359`，原始前缀快照为 `98359f39f5074112dc832f46035ff2a4d482c0c4cb07773752edf50f9287a9d2`。

冻结题序前 **100/151** 题已独立复判，**100/100** 对共同有效。TypeScript `1437923` 的原生成功率为 **77/100（77.00%）**，同批原生 SkillNudge + streamICL 为 **76/100（76.00%）**，差 **+1.00** 个百分点（4 胜、93 平、3 负）。前 **75** 题协议、原始记录及逐题判分一致，新增 **25/25** 对中两臂分别为 **19/25** 和 **15/25**。额外重放 **50** 条原生轨迹的 **224** 个动作，核验 **169** 条执行收件。原生对照有 **1** 条轨迹因行序重放一次，最终判分一致。共核验 **200** 份原生判分、**849** 个动作和 **646** 条执行收件。独立复判新增模型调用 **0**。

同题历史 `2.0.1` 在自己的原生批次为 **79/100 对 75/100**，分别记在各自批次。复判 `ts-dbbench-qwen202-prefix100.9lvStdSS/verified.json` SHA-256 为 `bddf8a309e4b3048a89b4da99db8173bf9332bf2e671ba45440421f24d2915e6`，同目录 `replayed.json` 为 `d41822bb621ee3f4ce080f595281cbd0eb1e78e181f0edf2011d4aa00962eb0e`，原始快照为 `7eb8e8657e955176f55aeaf68ac484f2366e7cce8c48d8678bd4929c5fa246e5`。

DBBench 前 **109/151** 题已在原 **MySQL 8.0.44** 镜像独立复判，**109/109** 对共同有效。候选 TypeScript `1437923` 与同批原生 SkillNudge + streamICL 均为 **83/109（76.15%）**，差 **0.00** 个百分点（4 胜、101 平、4 负）。前 **100** 题的冻结协议、逐题轨迹及原生评分回执一致。新增复核 **18** 臂、**75** 次实际执行、**59** 份执行结果，新增模型调用 **0**。旧 `2.0.1` 的同题批次为 **86/109 对 82/109**，各自归档。目录 `ts-dbbench-qwen202-prefix109.MTsjhg0q` 的 `verified.json` SHA-256 为 `4ee1cbb61eddb424933a6b811d1ef0076f2c08c45ff5cb594936404cae6a11a2`，`replayed.json` 为 `5cceac862091ea13d38b8dfee545350784c8463a71889f2a9bff0f05711711ad`，快照为 `f0357460f489ebe2f88bbc78ae1199e9024a8d0794b9c895442bf65829320402`。


两版 DBBench 的同题前 **109** 对按原生评分、首轮请求摘要和执行收件对齐。候选从 `2.0.1` 的 **86/109** 变为 `2.0.2` 的 **83/109**，**2** 题升、**5** 题降。同环境原生 SkillNudge + streamICL 两次运行从 **82/109** 到 **83/109**，**5** 题升、**4** 题降。两种实现各只有 **1/109** 份跨批首轮请求逐字一致，该题各自判分不变。候选已确认 SQL 的首条语句和其工具返回在 **25/109** 题逐字一致，全部已确认 SQL 顺序逐字一致的有 **12/109** 题。候选五道跨版本退化题均正常完成交互，共留存 **22** 条实际执行收件及 **2** 次工具报错。此跨批结果无法从历史形成和出站请求同时发生变化的轨迹中单独量出会话组装修复的得分作用。

另从 `2.0.2` 的本地交付档案逐题核对 **109/109** 份实际候选首轮输入、证据引用与原生消息。沿用冻结工具定义和原交互顺序，重建候选所有 **459** 份模型请求，包含 **457** 份产生动作的请求及 **2** 份重试请求，摘要全部一致。三次复核的新增模型调用均为 **0**。回执分别为 `ts-dbbench-native-prefix109-cross-run-v2.84wmHiQx/verified.json`（`1cb0cafc8d7a1a416dca1e588eb54b369937648dc39dea6c43f6081cdc48fc3b`）、`ts-dbbench-native-prefix109-execution-comparison.Esah2wSF/verified.json`（`87b0bc8f66f5730f08f88ae569ef90744464494548e2fef1abc2a050bddd5b62`）、`ts-dbbench-native-prefix109-input-audit.YCkXOw4B/verified.json`（`cd7069ed9358dc072703aa375f5bbcd2beed4d606181febf4db8e7e4352e94d3`）。


在冻结公开开发序列的第 **110** 次召回固定同一份历史，再隔离比较会话聚合策略。只读副本中的 **1,023** 个来源版本逐字匹配前 **109** 道已复判轨迹。副本还包含 **109** 份派生行动轨迹、**83** 份示例和 **1,215** 个向量块。读取前后校验了原 SQLite 及正文摘要。首先用 **2.0.2** 复现原候选首轮消息，再在同一装配上替换为 `ecb9f19` 的开场序号门控组装器。两次复用同一次向量查询与重排收件，**744** 条进入组装的候选和排序逐项一致。两种策略都进入会话聚合，最终交付 **83** 条证据（**81** 条原文、**2** 条示例）及 **41,663** 字符正文，首轮入模消息逐字一致。该复放覆盖 **1** 个公开开发请求，新增作答、裁判调用 **0**。

`ts-dbbench-cohesion-fixed-state.wt90omPs/verified.json` SHA-256 为 `bb5a3a03fde9beaa0baf1ac5bd776329583165b1140d970dcd6e77c2144a32a7`，`ts-dbbench-cohesion-fixed-comparison.2C8ZnMhl/verified.json` 为 `291b60d029becccf5ab1a095b5102d19bd1927881263f85c539b6fe63042d9db`，同目录 `composition.jsonl` 为 `c11c54e51a12de8f998260b26095f16f64abf633be130bf6844c21ee87ce73ab`。

第 **110** 题已在原 **MySQL 8.0.44** 镜像独立复判，新增两臂均通过，重放 **9** 次执行并验证 **9** 份收件。前 **109** 道归档轨迹及判分逐项一致。累计 **110/151** 题完成，**110/110** 对共同有效，TypeScript `1437923` 与同批原生 SkillNudge + streamICL 均为 **84/110（76.36%）**，差 **0.00** 个百分点（4 胜、102 平、4 负）。独立复判新增模型调用 **0**。同一控制器固定在 **110、120、135、151** 题重放，复用已审核前缀。首次控制器预检未识别原任务的 Bash 启动包装，重建后同时核验包装进程与冻结 Python 运行入口，沿用同一计划。目录 `ts-dbbench-qwen202-final-checkpoints-v2.7mPxaK6H` 下，`plan.json` SHA-256 为 `bd85dddf29d2195d810246fca2b21d57d7a668da373dbf7429bbafbb64bc8ed5`，`prefix-110/verified.json` 为 `14b648bada7d3627cdd5bc6b5e3689b01997835d3a2727b4706acf14f3e83c47`，`prefix-110/replayed.json` 为 `934a3e272533dfa183155eb59ae1e2ee43d363aede75ce5dd3744dccd687e407`。

ALFWorld 沿用 `2026-W52/train_valid` 的 **120** 局公开开发题序和同环境原生 SkillNudge + streamICL。预检验证了官方工作进程、全部任务顺序、原生模型设置与共享辅助模型，新增模型调用 **0**。统一预设使用上面同一份冻结装配。控制器等待周期技能批次和其后排队的分布式技能轨迹实验均到达终态，再从空状态运行双臂并独立重放。目录 `ts-alfworld-qwen202-native120.ZgmtdGAb` 的 `plan.json` SHA-256 为 `a2f0c5ab104869c32c9881266221cc5a8b1a1bd3df132f39f2ecb3a563ee81a4`，`run.py` 为 `41af43c90f635da7150a888d8125534e0b9a71c0f3347da400294da89267fd85`。

DBBench 的前 **120/151** 题已独立复判，**120/120** 对共同有效。TypeScript `1437923` **92/120（76.67%）**，同批原生 SkillNudge + streamICL **91/120（75.83%）**，差 **+0.83** 个百分点（5 胜、111 平、4 负）。复用并核对前 **110** 对回执，新增重放 **20** 个原生臂、**91** 次动作及 **71** 份执行收件。旧冻结版在同一题序为 **95/120** 对原生 **91/120**。两次实跑原生对照总分相同，逐题 **5 胜、110 平、5 负**。本次离线复判新增模型调用 **0**。回执 `ts-dbbench-qwen202-final-checkpoints-v2.7mPxaK6H/prefix-120/verified.json` SHA-256 为 `29b9b98a526cf47e6b7d2eee540cc14a08b8cb9cea9d2df66efc16e447d609b7`。

原评分进程在写入第 **122** 题后因候选召回的 `ConnectError` 退出。终态归档 SHA-256 为 `c8e4f62f94fd9f2552550ca87904033ce9fcca7cc6d5b783c2ab0bd0d06276e5`，召回日志为 `c37528565cec4b0b98c289076c28c3bd0fd55fbd54f339eea9842de04a095c63`。核对并复用前 **120** 对，使用同一 MySQL 镜像和原生裁判重放第 **121–122** 题的 **4** 个臂、**19** 次动作和 **12** 份执行回执。**122/151** 题已落盘并通过复判，**122/122** 对共同有效。TypeScript `1437923` **93/122（76.23%）**，同批原生 SkillNudge + streamICL **92/122（75.41%）**，差 **+0.82** 个百分点（5 胜、113 平、4 负）。复判新增模型调用为 **0**。回执 `ts-dbbench-qwen202-terminal-prefix122.rawab_99/verified.json` SHA-256 为 `dd075f9ff31518f85d8d0bd66cc5bf2a47ecd452ed178716a767d99f33e3b78c`。

随后从终态检查点分离第 **123** 题已完成的原生 SkillNudge + streamICL 对照臂。以同一 MySQL 镜像和官方判分重放其 **3** 次执行动作，该臂通过。原候选臂因 `ConnectError` 未发出作答请求，也没有动作。此轮新增核验 **1** 个原生臂，仍为 **122/123** 对共同有效。目录 `ts-dbbench-qwen202-terminal-resume.wTukBrP7` 的 `pending-native-audit.json` SHA-256 为 `241be6214febfd1ff56beded9481e3237ef7d04ad239cfe1da9c40915dcef64d`。

隔离续跑保留前 **122** 对、原生对照快照以及第 **123** 题已独立复判的对照臂，候选从冻结的 **122** 份形成响应恢复。用同一 MySQL 镜像离线重建原 **151** 题评分协议，逐字段相同，新增模型调用 **0**。同目录 `resume-plan.json` SHA-256 为 `1b7b100b381b67d77c5df2300825904d132fa6b01d8af20a1fbf720bff1e0d09`，`offline-resume-verification.json` 为 `ec149f5e8ab5cbcb73606f0aad5f465a5a8eb02a425341167eab4a718ee3c32b`。续跑控制器已进入 `waiting_for_frozen_auxiliary`，候选第 **123–151** 题尚未结算。

ALFWorld 的原 **120** 局冻结评估在候选初始化辅助模型时记录 `httpx.ConnectError`，退出前尚未进入首局。已在隔离目录依照原预设和原生 SkillNudge + streamICL 重新预检，生成的运行计划与原批逐字相同。首次重派缺少评估器导入路径，在预检前退出。修正路径后，`ts-alfworld-qwen202-auxiliary-ready-v2.n5MwKusA` 已进入 `waiting_for_frozen_auxiliary`。其 `reactivation.json` SHA-256 为 `ea182a55c8cc87c7bfa3e25d4ea519c06b540519886d7743b9ae94603b20ae1b`，尚无可评分回执。

#### 2.0.2 统一预设的 PersonaMem-v2 原生复验

冻结的 TypeScript `1437923` 复验 **118** 道公开开发题，每份历史各取一题。预检逐项对照历史开发计划的任务身份、题序、两臂作答顺序、官方输入协议和题单摘要。两臂均重新形成和作答，使用原生提示、官方准确率判分、同一模型和辅助服务。原生 MemOS OSS **2.0.36** 使用独立的 Qdrant **1.15.3** 和 Neo4j **5.26.6**，实测 worker 契约与历史批次逐项一致，生成限流身份更新为本轮在用的共享准入。

评估器 `a987cb5` 增加 `--follow-generation-gate`。PersonaMem-v2 批次沿用单 worker 调度策略，通过共享目录申请生成名额，全局限额由原控制器管理。冻结清单核对 TypeScript SDK、VFS SDK 和候选工厂的 Git 树。评估套件在 24 通过 **175** 项测试，TypeScript 评估桥通过 **6** 项测试。已进入双臂配对，完成后使用原生评估器独立复判。历史批次继续按各自运行协议结算。

回执目录 `ts-persona-qwen202-native118.shMf5nI6` 的 `frozen-development-plan.json` SHA-256 为 `66915e19703c499ccb065e01c67d62e82ca792a14f74f838335879b7dbb0ce6d`，`launch-plan.json` 为 `2f1da84d101a0be8b9554f958d74b720b7a2544506c1eaa81db6a0bfc659f8e9`，`worker-contract.json` 为 `a9a4d2fa70e52f9a08ddc97bde8903a5e19555b58c2c82fe0eabd8a4bc44ea7f`，`result/batch.plan.json` 为 `597bb4a089336bba10e674938d6e46d9f127ce17fcdb64511872acd846bb8d41`。

首个冻结位置已用原评估器 `a987cb5` 在离线快照上独立复判。**1/118** 题完成，**1/1** 对共同有效。TypeScript `1437923` 和同批原生 MemOS OSS **2.0.36** 均为 **1/1**，差 **0.00** 个百分点。首先核对批次计划、评估器提交、原生 worker 契约及共享限流，再用原生判分和收件验证器重放两侧结果，新增模型调用 **0**。原批次继续通过共享限流运行。

快照 `ts-persona-qwen202-native-milestones.aags9Kis/prefix-001/paired.json` SHA-256 为 `d0a5929e91c340e126e136a0c9ba60814dbdd0eadbf498edac1f9f85f56c97c8`，同目录 `verified.json` 为 `ac0e794890bd534a4fd0d9c3ff0e2171179ae4e38c9998cf95396d8cf332c142`。控制器在 **10、25、50、100** 题及批次终态复判后续前缀，逐次核对已复判的原始逐题回执摘要。

#### 2.0.2 统一预设的 LoCoMo 原生复验

24 使用 TypeScript `1437923`、同一 `qwen38-27b@2.0.2` 冻结装配和 `2026-W52` 的八份公开开发历史。预检重新生成完整面板，**1,307** 道题的身份与顺序逐项匹配历史冻结题单。原生 MemOS OSS 前置检索 **1,307/1,307** 条齐全，核对了八份原始文件、实际出站查询摘要和共享模型配置。预检新增模型调用 **0**。候选从空状态执行形成与召回，整批候选归档复核后，逐历史重新验证两臂交付，使用原生提示和原裁判协议重新作答与判分。作答保留 **8,192** token 和原思考设置，裁判保留 **512** token 和原思考设置，每次派发一个题对，所有生成请求使用同一共享准入。

候选归档完成，独立复核 **1,307/1,307** 份候选上下文。首份历史的 **152/152** 条原生 MemOS OSS 检索通过出站查询溯源检查，无排除题。首份历史已进入双臂作答与判分。本轮独立结算，旧版配对分数保留原配置和分母。

回执目录 `ts-locomo-qwen202-native1307.C8TtjZgL` 的 `plan.json` SHA-256 为 `e3262989b23d4747e52ab5c3ae9488cde3beaca12c05370205dc4a4f86f47ca4`，`run.py` 为 `d90a4015583b16362310f01dafd0692fb3039d9917e1058f791a790d1d31821b`，`archive-proof.json` 为 `9a5dab78a05438ce4f2359869b61b55443204794c1c22cfab9fcea94e2f7a335`，首份历史 `check-00.json` 为 `c0c496f6f4906f017630bfef1d68535754d3abed8f9776738a6b0b2dd2bd1fe3`。

首份历史的离线控制器按 **25、75、152** 对逐次复判。启动预检重建 **152** 题的原生检索输入，并独立核验首个已落盘题对的实际请求和判分，新增模型调用为 **0**。控制器每次复判核对已验证前缀与原批次逐题一致，继续使用原冻结候选上下文与 MemOS OSS 检索回执。目录 `ts-locomo-qwen202-first-native-milestones.IOrGtM1K` 的 `plan.json` SHA-256 为 `6ebd40c0f65c70454e9e721c8feb80f282b25fa9ffebcdf360a41b33cd5765dc`，`preflight.log` 为 `a26a819be5c8892c44492adc5695290e5e0181c353c9cc480a95dae58a22d72d`。

首份历史 `conv-26` 的前 **25/152** 题已独立复判，**17/25** 对共同有效。TypeScript `1437923` **15/17（88.24%）**、同批原生 MemOS OSS **11/17（64.71%）**，差 **+23.53** 个百分点（5 胜、11 平、1 负）。**8** 道题至少一臂无效，候选和原生对照分别有 **2** 与 **7** 次作答因触及输出长度上限而无正文，其中一题双侧无效。按已知单侧判分计算，全部 **25** 题的差值界限为 **+8.00** 至 **+44.00** 个百分点。离线复判复算 **41** 项已完成原生作答，新增模型调用为 **0**。

回执 `ts-locomo-qwen202-first-native-milestones.IOrGtM1K/prefix-025/verified.json` SHA-256 为 `871cb498bedf6f570700836f21508402475fb6c56cc0d3a7272e45222b3d820f`，对应原生快照 SHA-256 为 `653d89159956686b59399a8a0e5cce4f6a67b4bd6987e015426be0d120f2a356`。该前缀与 Counterparts Conan 的独立配对分别使用各自的共同有效分母。

首份历史的前 **75/152** 题已完成离线复判，前 **25** 题原快照逐项一致。**60/75** 对有效、**15** 对无效。TypeScript `1437923` **56/60（93.33%）**、同批原生 MemOS OSS **48/60（80.00%）**，差 **+13.33** 个百分点（10 胜、48 平、2 负）。两侧空输出达到长度上限分别为 **2** 和 **14** 次，其中一题两侧无效。对 **75** 题使用已知单侧判分的差值界限为 **+6.67** 至 **+28.00** 个百分点。独立复判覆盖 **134** 项原生作答。回执 `ts-locomo-qwen202-first-native-milestones.IOrGtM1K/prefix-075/verified.json` SHA-256 为 `6d85094555faee2e12288f913b00ddfc71369f55a88f90653bc2de4eaa342167`。

首份历史 `conv-26` 的 **152/152** 题已独立复判，**124/152** 对共同有效、**28** 对无效。TypeScript `1437923` **114/124（91.94%）**，同批原生 MemOS OSS **101/124（81.45%）**，按未舍入分数差 **+10.48** 个百分点（16 胜、105 平、3 负）。两侧分别有 **4** 和 **26** 次因触及输出上限而没有正文，候选另有 **1** 题裁判解析失败。按已知单侧结果计算，全部 **152** 题的差值界限为 **+4.61** 至 **+25.00** 个百分点。前 **75** 题快照逐项一致，核验 **274** 份作答请求交互摘要，新增模型调用 **0**。第二份历史继续按原队列评分。

回执 `ts-locomo-qwen202-first-native-milestones.IOrGtM1K/prefix-152/verified.json` SHA-256 为 `80e2b9b832a85e5ccd8f2ef4fcd04a3c753e0cb4cc2c895713df8ba02c6812bf`，同目录快照为 `4054100aa2f8855e050a409e8b31a6f18595d41b5dcb44288d4cbf19c5437b84`。

第二份历史 `conv-43` 的前 **20/178** 题已按原生请求和裁判独立复判。**18/20** 对共同有效，TypeScript `1437923` 和同批原生 MemOS OSS 均为 **16/18（88.89%）**（2 胜、14 平、2 负）。两道无效均为原生 MemOS OSS 命中作答上限且正文为空。核验 **38** 份作答交互和 **84** 份有效网关响应，复判新增调用 **0**。

首份历史的原始快照和判分逐项一致，前两份冻结开发历史累计独立复判 **172/330** 题。**142** 对共同有效、**30** 对无效，TypeScript **130/142（91.55%）**、同批原生 MemOS OSS **117/142（82.39%）**，按未舍入分数差 **+9.15** 个百分点（18 胜、119 平、5 负）。计入已知单侧判分，**172** 道已尝试题的差值界限为 **+4.07** 至 **+23.26** 个百分点。`ts-locomo-qwen202-second-prefix20.sHzqh0CL/verified.json` SHA-256 为 `f8ff37dc511fd480f6d281f23777a9307ba953b13fcf2249c1cf948fc0e26d2e`，同目录 `aggregate.json` 为 `966dda06ba48dc4f1bf3641257f74c32a699c02c1f0ec18760700261eafedca3`。

第二份历史的独立复判扩展至 **50/178** 题。原 **20** 份逐题记录和复判一致。**45/50** 对共同有效，TypeScript **39/45（86.67%）**、同批原生 MemOS OSS **36/45（80.00%）**，差 **+6.67** 个百分点（7 胜、34 平、4 负）。**5** 道无效均发生在作答触及长度上限且正文为空，原生 MemOS OSS 有 **5** 次，其中 **1** 题候选也无有效正文。核验 **94** 份作答交互，新增模型调用 **0**。

前两份历史累计独立复判 **202/330** 题。共同有效 **169** 对，候选 **153/169（90.53%）**、原生 MemOS OSS **137/169（81.07%）**，差 **+9.47** 个百分点（23 胜、139 平、7 负）。保留已知单侧判分后，已尝试题的净差界限为 **+4.46** 至 **+22.77** 个百分点。回执 `ts-locomo-qwen202-second-prefix50.60bzlDTB/verified.json` SHA-256 为 `80675188357de3cf8e77d622cd3cc6dea3e5a2aff96902bfce49e13e77739935`，同目录原生快照为 `f139144a2338b74c7c07356f84ea04341c778b254cee088cd071590aaf98e3b5`，合计复核为 `aaea7f12060b6f1a92a767e71473705071057c638e320e20c58b7a95f775b941`。独立复判进程 `ts-locomo-qwen202-second-milestones.aHJLqBzr` 等待同一冻结队列的 **100、150、178** 题原生收件，每次校验前一节点的快照与逐题判分。

同一冻结候选 `1437923` 与原生 Counterparts Conan 补齐 `conv-26`、`conv-43` 两份完整公开开发历史。沿用已核验的原生检索，重新核对会话写入、存储、Conan 实际出站查询和 UTF-8 交付。**330/330** 个候选及原生对照上下文通过预检，排除 **0** 对，新增作答及裁判调用为 **0**。两臂使用相同原生提示和裁判逐题重新作答，通过原共享准入控制生成。已核验原生作答进程及首批落盘。

首次启动混用了网关的原始字节摘要和原生计划的规范化 JSON 摘要，退出于作答前预检。续跑分别核对两种摘要，确认网关一致。新批次 `ts-locomo-qwen202-counterparts-native330.tAcfukKL/preflight-verified.json` 的 SHA-256 为 `514ec5c2990e79d7dd3b2c0d916a0ce936cb6679ae239ce30cb9c9e618d024b5`，`preflight/plan.json` 为 `043f9596e5d35d8edd074e73057a3b0367f438bcb10e1ffd67d44d911c9a2b64`，`preflight/contexts.json` 为 `332f8905383887d90ef534d4ceabb432bfc60dd9c6c3551f19f2e37f4d07c449`。

Counterparts Conan 配对的前 **25/330** 道冻结开发题已独立复判。**25/25** 对共同有效，TypeScript `1437923` **24/25（96.00%）**、同批原生 Counterparts Conan **22/25（88.00%）**，差 **+8.00** 个百分点（2 胜、23 平、0 负）。离线核对原计划、题序、交付摘要及原生作答顺序，逐臂复算 **50** 份作答及判分收件，新增模型调用为 **0**。回执 `ts-locomo-qwen202-counterparts-prefix25.xGl8ga0l/verified.json` SHA-256 为 `5077e55c615e4fc920f29030b75fe7ca28b72172e6ce176509660b42c702f040`。

Counterparts Conan 配对扩展至前 **100/330** 题。前 **25** 题原评分协议、题序及逐题回执保持一致。**96/100** 对共同有效，TypeScript `1437923` **87/96（90.63%）**、同批原生 Counterparts Conan **84/96（87.50%）**，差 **+3.13** 个百分点（4 胜、91 平、1 负）。离线复核 **197** 份实际作答及判分，新增模型调用 **0**。回执 `ts-locomo-qwen202-counterparts-prefix100.NaTVqQw7/verified.json` SHA-256 为 `1340be1c8e4ee738874176ce09441d56e872bca4753fa169a6718965b924b8bd`。

Counterparts Conan 配对的 **152/330** 道冻结前缀已独立复判，覆盖 `conv-26` **80/152** 道与 `conv-43` **72/178** 道。**147/152** 对共同有效，TypeScript `1437923` **137/147（93.20%）**，同批原生 Counterparts Conan **128/147（87.07%）**，按未舍入分数差 **+6.12** 个百分点（10 胜、136 平、1 负）。两份历史分别为 **71/77 对 65/77** 和 **66/70 对 63/70**。核对前 **100** 道原评分协议、题序及回执逐项一致，复核 **300** 份原生作答和判分收件，新增模型调用 **0**。回执 `ts-locomo-qwen202-counterparts-prefix152.Fb5zYukC/verified.json` SHA-256 为 `9bbbf6b1b11d51bc1bc7e8584a16f3ea20896eeed79bd2783ec2416578ec6782`。

独立复判扩展至冻结前 **200/330** 道，覆盖 `conv-26` **99/152** 道及 `conv-43` **101/178** 道。**194/200** 对共同有效，TypeScript `1437923` **176/194（90.72%）**，同批原生 Counterparts Conan **164/194（84.54%）**，按未舍入分数差 **+6.19** 个百分点（16 胜、174 平、4 负）。两份历史分别为 **86/95 对 76/95** 和 **90/99 对 88/99**。前 **152** 道回执逐项一致，复核 **395** 份实际作答请求的交互摘要，新增模型调用 **0**。

回执 `ts-locomo-qwen202-counterparts-prefix200.vT0S83hC/verified.json` 的 SHA-256 为 `023639563befcf88b3163808013bfb14b9dd70da72ec6fd0b0eb3d778e8fce72`，同目录 `native-prefix.json` 为 `6934874d1ac048b886a7e92aae9a8c52123de31b0ed1c56c5338a7bb5bdfa6aa`。

Counterparts Conan 配对已复判前 **230/330** 题，原 **200** 条协议与逐题回执一致。**224/230** 对共同有效、**6** 道无效。TypeScript `1437923` **201/224（89.73%）**，同批原生 Counterparts Conan **186/224（83.04%）**，按未舍入分数差 **+6.70** 个百分点（19 胜、201 平、4 负）。两份历史的候选与对照分别为 **99/109 对 88/109** 及 **102/115 对 98/115**。独立复核 **455** 份实际作答交互，逐题核验共享网关的实际请求，新增模型调用 **0**。回执 `ts-locomo-qwen202-counterparts-prefix230.nNeKZIwE/verified.json` SHA-256 为 `8232c3cebeeb2a6fa19e4f0a77840c2dbc38d5aa37421f5ca8da6f55c1f14970`，原始快照摘要为 `37f24395d790e7d0a504f80ab06c6f10bbb109407cad7e35faf23fd2c10034ce`。

原生 Counterparts Conan 配对已复判前 **250/330** 题，原先 **230** 条逐题回执及协议一致。**243/250** 对共同有效，TypeScript `1437923` **214/243（88.07%）**，同批原生 Counterparts Conan **200/243（82.30%）**，按未舍入分数差 **+5.76** 个百分点（20 胜、217 平、6 负）。两份历史分别为 **108/119 对 97/119**、**106/124 对 103/124**。独立复判核对 **494** 份原生应答收件，新增模型调用 **0**。回执 `ts-locomo-qwen202-counterparts-prefix250.2OWMeo3i/verified.json` SHA-256 为 `77cc65e3d0a189138191f67500ad97f791cf19c888a5ae5cc8d55489c23086b3`，原始快照摘要为 `e575f42c9ac674725a2e9604f3448bd5388151f8f963b137c879ef28266536c1`。

Counterparts Conan 的下一处独立复判固定为原序前 **250/330** 道题，`ts-locomo-qwen202-counterparts-prefix250.2OWMeo3i` 已启动等待。当时原生评分已提交 **243** 道。复判沿用已冻结的原请求及判分，会先逐题比对前 **230** 道快照，再校验本次前缀的两臂原生收件。

原生 Counterparts Conan 已独立复判前 **270/330** 道，逐项核对前 **250** 道的协议和原始回执。新增 **20** 道中 **19** 对共同有效，候选 **16/19**、原生对照 **15/19**（1 胜、18 平、0 负）。累计 **262/270** 对共同有效，TypeScript `1437923` **230/262（87.79%）**、原生 Counterparts Conan **215/262（82.06%）**，按未舍入分数差 **+5.73** 个百分点（21 胜、235 平、6 负）。`conv-26` 为 **112/123 对 101/123**，`conv-43` 为 **118/139 对 114/139**。按已尝试 **270** 道题计，纳入已知单侧判分后的差值界限为 **+3.33 至 +6.67** 个百分点。独立复判核对 **533** 份实际作答交互，新增模型调用 **0**。回执 `ts-locomo-qwen202-counterparts-prefix270.BolTDWrU/verified.json` SHA-256 为 `c254423dd8aa30e0097cadd7519a0e5878c096ba184b07e42bf879a14a2025df`，冻结快照 `native-prefix.json` 为 `f5804c4cf9a0528c0854e452a97ccc3462e756dbdd9e73320976a9267a15f512`。

Counterparts Conan 的原生复判扩展至 **300/330** 道。前 **270** 道的原始回执和协议逐项一致。新增 **30** 道中 **29** 对共同有效，候选 **28/29**、原生对照 **24/29**（4 胜、25 平、0 负）。累计 **291** 对共同有效、**9** 对无效。TypeScript `1437923` **258/291（88.66%）**，同批原生 Counterparts Conan **239/291（82.13%）**，差 **+6.53** 个百分点（25 胜、260 平、6 负）。保留已知单侧判分后，已尝试题的差值界限为 **+4.33** 至 **+7.67** 个百分点。核验 **593** 份原生作答交互，新增模型调用 **0**。回执 `ts-locomo-qwen202-counterparts-prefix300-330.UGGCD3yA/prefix-300/verified.json` SHA-256 为 `bd1c2a98aef7eaa52acd47fc183d445e2c86da5a428246c4190a0e30a1139163`，同目录 `native-prefix.json` 为 `b298ab926b68a6c903fc0792881f53862359c045df36c692641ab54e4ffab2db`。原控制器继续等待第 **330** 道回执。

将该 **300** 题回执与已复判的 **202** 题原生 MemOS OSS 回执按历史和题号对齐，取得 **189** 道同题（`conv-26` **139** 题、`conv-43` **50** 题）。前次 **148** 道交集记录逐项一致。两种原生批次的候选正文及作答请求摘要 **189/189** 逐题相同。**158** 道四侧共同有效，两次独立候选作答文本 **77/158** 逐字相同、判分 **150/158** 一致。另有 **13** 道 MemOS OSS 已复判题尚未进入 Counterparts Conan 的当前复判前缀。

| 同题配对 | 左侧 | 右侧 | 左侧百分点差 | 左侧胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory 对原生 Counterparts Conan | 146/158（92.41%） | 134/158（84.81%） | +7.59 | 14 / 142 / 2 |
| BestMemory 对原生 MemOS OSS | 144/158（91.14%） | 127/158（80.38%） | +10.76 | 23 / 129 / 6 |
| 原生 Counterparts Conan 对原生 MemOS OSS，跨批同题 | 134/158（84.81%） | 127/158（80.38%） | +4.43 | 20 / 125 / 13 |

该对齐仅使用已独立复判的原始配对收件，新增模型调用 **0**。回执 `ts-locomo-qwen202-native-control-overlap300.SBe9HxUQ/verified.json` SHA-256 为 `fea5f5c2045e9ca4142f089cf24f86b9e30934bbf52e51ccd04fda361cbd6a03`。

后续控制器 `ts-locomo-qwen202-counterparts-prefix300-330.UGGCD3yA` 已核对 **270** 题回执，按原题序在 **300** 题及完整 **330** 题执行离线独立复判。每一处先核对前一份已签发快照，再重新校验两侧实际请求与官方判分。首次核验时原生评分已提交 **271** 道。离线复判入口 `audit.py` SHA-256 为 `196764a3732493746f66f8d70c72df4b879fd853391eaaf0de1617eff6efa6de`。

按原题号对齐已独立复判的 MemOS OSS 与第 **270** 题 Counterparts Conan 批次，重合 **148** 题。BestMemory 的实际正文和作答请求摘要 **148/148** 逐题相同，核对原生模板、模型、思考、输出预算、辅助服务和共享限流。**122/148** 题四侧共同有效。保留两批独立作答，BestMemory 的回答文本 **58/122** 逐字一致，官方判分 **116/122** 一致。

| 同题配对 | 左侧 | 右侧 | 左侧百分点差 | 左侧胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory 对原生 Counterparts Conan | 113/122（92.62%） | 102/122（83.61%） | +9.02 | 12 / 109 / 1 |
| BestMemory 对原生 MemOS OSS | 113/122（92.62%） | 99/122（81.15%） | +11.48 | 18 / 100 / 4 |
| 原生 Counterparts Conan 对原生 MemOS OSS，跨批同题 | 102/122（83.61%） | 99/122（81.15%） | +2.46 | 16 / 93 / 13 |

跨批同题复核逐项重建原 **133** 题的对齐结果，新增 **15** 道同题，其中 **12** 道四侧共同有效。项目主对照按原冻结协议结算。原交集回执 `ts-locomo-qwen202-native-control-overlap.GqRZOZDN/verified.json` SHA-256 为 `3a5e0e6669a9333a97011f1756be9ad786bc143012c6f9b709d0b80fee55f50f`，更新后的 `ts-locomo-qwen202-native-control-overlap270.qsqc5HC1/verified.json` 为 `c31f4d43847a675303332537003c057d51c1f9011937c39a74ee1b2b5151f067`。新增模型调用 **0**。

前两份 LoCoMo 冻结历史 **330/330** 道已完成独立复判。原生 Counterparts Conan 批次 **320** 对共同有效、**10** 道无效，TypeScript `1437923` **277/320（86.56%）** 对 **260/320（81.25%）**（**+5.31** 个百分点，26 胜、285 平、9 负）。终点回执 `ts-locomo-qwen202-counterparts-prefix300-330.UGGCD3yA/prefix-330/verified.json` SHA-256 为 `ead1cf2097659e2fa4cdd85cd7cebe2332f741c6e0beacc3e9880622417c3f24`，绑定第 **300** 题独立复判。原生 MemOS OSS 批次 **285** 对共同有效、**45** 道无效，候选 **245/285（85.96%）** 对 **224/285（78.60%）**（**+7.37** 个百分点，36 胜、234 平、15 负）。两份历史联合回执 `ts-locomo-qwen202-second-milestones.aHJLqBzr/prefix-178/aggregate.json` SHA-256 为 `fc9b0974de94ea1a30c27770dbd30d188e18612121335bf29fce2ddebcba0b2b`。两批继续沿各自原生配对分母结算。

第三份冻结开发历史 `conv-44` 已独立复判前 **65/123** 题。**56** 对共同有效、**9** 对无效，TypeScript `1437923` **49/56（87.50%）**、同批原生 MemOS OSS **43/56（76.79%）**，差 **+10.71** 个百分点（10 胜、42 平、4 负）。前三份历史累计复判 **395/453** 题，**341** 对共同有效，候选 **294/341（86.22%）**、原生 MemOS OSS **267/341（78.30%）**，差 **+7.92** 个百分点（46 胜、276 平、19 负）。前两份历史的完整原生回执逐项一致。前三份历史覆盖 **731** 项作答交互，按已知单侧结果计入无效配对后的差值界限为 **+2.78** 至 **+17.97** 个百分点。复判新增模型调用 **0**。

控制器 `ts-locomo-qwen202-third-milestones.IumcvbDk` 已验证原生评分进程，等待第三份历史第 **100** 题及全部 **123** 题的下一轮复判。目录中 `prefix-065/verified.json` 的 SHA-256 为 `9ceda8b5345042ffc40b0ea56bff38b87b2553ac41ad734c051db389224b590f`，同目录 `aggregate.json` 为 `1c8563884ad5a188b206704879182a05772f09484ad6efc7eab098e1b3358c10`。

第三份历史前 **100/123** 题已独立复判。此前 **65** 份原始行逐题一致，新增 **35** 题中 **27** 对共同有效，TypeScript `1437923` **26/27**、同批原生 MemOS OSS **20/27**。本历史累计 **83** 对共同有效，候选 **75/83（90.36%）**、原生 **63/83（75.90%）**，差 **+14.46** 个百分点（16 胜、63 平、4 负）。前两份历史的复判摘要逐项一致，三份历史合计 **430/453** 题、**368** 对共同有效，候选 **320/368（86.96%）**、原生 **287/368（77.99%）**（**+8.97** 个百分点，52 胜、297 平、19 负）。将已尝试的无效配对纳入缺失判分范围，前三份历史在 **430** 道已尝试题上的净差界限为 **+3.02 至 +19.30** 个百分点。共核对 **791** 项作答交互，新增模型调用 **0**。`prefix-100/verified.json` SHA-256 为 `06e382439396c1c965299b8f1e9a488ff7e41f6de8ea2c5ecf512444717acb5d`，同目录 `aggregate.json` 为 `d93c1b0de51a80996eee8b2f07913ea953a6fed6644de8b42325102235428190`。

首份历史 `conv-26` 的第 **111** 题在此批同样缺少候选裁判判分。沿原生评分模板重建裁判请求后，逐字匹配已验证的同请求裁判收件，并对本批原答复独立复判。补齐的这一对双方均未通过。首份历史在原协议下从 **124/152** 增至 **125/152** 对共同有效，候选 **114/125（91.20%）**、同批原生 MemOS OSS **101/125（80.80%）**。合入前三份历史已核对的 **430/453** 题后，**369** 对共同有效，候选 **320/369（86.72%）** 对原生 **287/369（77.78%）**，差 **+8.94** 个百分点（52 胜、298 平、19 负）。新增作答和裁判均为 **0**。`ts-locomo-qwen202-first-memos-judge-reuse-v2.7lDmohAc/verified.json` SHA-256 为 `64a4322d5f7e965adfa30efcdad0de91e05275c82581c4ed433473c86be08247`。

第三份历史 `conv-44` 已完成全部 **123/123** 题的独立复判，前 **100** 份原始评分逐题一致。新增 **23** 题有 **20** 对共同有效，TypeScript `1437923` **18/20**、同批原生 MemOS OSS **17/20**。本历史共有 **103/123** 对有效，双方 **93/103（90.29%）对 80/103（77.67%）**，差 **+12.62** 个百分点（18 胜、80 平、5 负）。前三份历史原批合计 **453/453** 题、**388** 对有效，候选 **338/388（87.11%）**、原生 **304/388（78.35%）**，差 **+8.76** 个百分点（54 胜、314 平、20 负）。按 **453** 道已尝试题的缺失判分计算，差值界限为 **+3.09 至 +19.21** 个百分点。累计核对 **834** 项作答交互，复判新增模型调用 **0**。另计前述第 **111** 题的同请求裁判补判后，双方 **338/389 对 304/389**，差 **+8.74** 个百分点（54 胜、315 平、20 负）。

目录 `ts-locomo-qwen202-third-milestones.IumcvbDk/prefix-123` 中，`verified.json` 的 SHA-256 为 `cef57682905a6c60bedde632132cc891f70138f6dd832cb7d4b1235c9d78252e`，`native.json` 为 `3daabeb3fa59d4f498155fb73f28b1627e23e220803c541fb49bb585623a999c`，`aggregate.json` 为 `e5224e4f78e22a73c38feba4fff834a17bef5f7a69847d358f91e65ffef36b2d`。前两份历史的独立复判摘要与上一版汇总一致。

同题对账补齐上述两批的 **330/330** 道开发题。两份历史的候选入模正文和作答请求逐题相同，**282** 道四侧共同有效，保留候选四侧交集内的两次独立作答，两批候选判分 **273/282** 道一致。同题交集内，TypeScript `1437923` 对原生 Counterparts Conan **244/282 对 231/282**（**+4.61** 个百分点，21 胜、253 平、8 负），对原生 MemOS OSS **243/282 对 222/282**（**+7.45** 个百分点，36 胜、231 平、15 负）。同一分母中 Conan 比 MemOS OSS 多答对 **9** 道（**+3.19** 个百分点）。前次 **189** 道交集逐项一致。本次复核新增模型调用 **0**。目录 `ts-locomo-native-comparator-overlap.OIv88Ik8/memos-conan.json` SHA-256 为 `3ebaae9ddbece62758115657013dbf9ebba66aea6bde1ab7dce66c2ee9839ae5`。首份历史加入 AI-Memory-Book 的共同有效样本另见[三种原生对照的同题交集](sota-reference.md#三种原生对照的同题交集)。

##### LoCoMo 统一预设的完整开发批次

24 的八份冻结公开开发历史全部完成原生评分和逐历史独立复判。TypeScript `1437923` 的 `qwen38-27b@2.0.2` 与同批原生 MemOS OSS 使用同一作答模型、原生提示、共享限流及官方判分，作答和裁判上限分别为 **8,192** 和 **512** token。核对 **1,307** 份候选交付、**1,307** 份原生检索及实际出站查询摘要。前 **3** 份历史的原生作答及裁判回执与先前独立复判逐项相同。

| 冻结历史 | 共同有效 / 计划 | TypeScript 答对 | 原生 MemOS OSS 答对 | 差值（百分点） |
| --- | ---: | ---: | ---: | ---: |
| `conv-26` | 124/152 | 114 | 101 | +10.48 |
| `conv-43` | 161/178 | 131 | 123 | +4.97 |
| `conv-44` | 103/123 | 93 | 80 | +12.62 |
| `conv-48` | 163/191 | 144 | 117 | +16.56 |
| `conv-42` | 176/199 | 150 | 133 | +9.66 |
| `conv-47` | 135/150 | 118 | 105 | +9.63 |
| `conv-50` | 137/158 | 123 | 111 | +8.76 |
| `conv-49` | 141/156 | 119 | 111 | +5.67 |
| 合计 | 1,140/1,307 | 992 | 881 | +9.74 |

总准确率为 **87.02% 对 77.28%**（178 胜、895 平、67 负）。**167** 题至少一侧无效。候选和原生对照分别有 **28、142** 次作答因到达上限而无正文，另各有 **7** 次裁判解析失败。用已知单侧判分计算全部已尝试题的差值上下界为 **+4.21 至 +18.29** 个百分点。独立核验 **2,444** 份原生作答交互，汇总新增模型调用 **0**。该统一配置在完整开发题单上达到项目主对照标准，已登记的单独补判和容量消融继续沿用各自的冻结协议。

原批次 `ts-locomo-qwen202-native1307.C8TtjZgL/verified.json` 的 SHA-256 为 `f4d61b0e0dc9ae1950bc8468ad74701aeb5d8563c297b442750a5ba74c7f2724`。独立汇总 `ts-locomo-qwen202-full-settlement.106xNY3X/verified.json` 为 `38d8fb26fded64070d536ad0dfca75b28ae88c4d3d822ecba3a8df9a4fbc10a2`，绑定八份原生检索、评分归档、独立复判和前次三份历史汇总。

#### 2.0.2 统一预设的 LongMemEval-S 原生复验

24 固定 TypeScript `1437923` 和同一 `qwen38-27b@2.0.2` 冻结装配，沿用 `2026-W52` 的 **120** 道公开开发题。预检重新生成题单和核对原顺序。按每份原始分片核验 **120/120** 条 MemOS OSS 检索及实际出站查询摘要、原历史入库、可见上下文、存储状态和共享模型收件。早期失败的第 **9、10、23、24、25** 题使用各自有原始溯源的恢复检索。分片保留原始字节，评分入口按待评分历史重新验证。预检新增模型调用 **0**。

候选从空状态形成及召回。历史完整落盘后，双方在同一共享准入下按原生提示重新作答，由原裁判协议判分，再独立复判。两臂使用 **48,000** 字符和 **160** 条证据预算，作答 **8,192** token、裁判 **512** token，沿用原思考设置。历史版本的配对分数按其冻结回执结算。

回执目录 `ts-longmemeval-qwen202-native120.NEZKuhyo` 的 `plan.json` SHA-256 为 `662e1d8333c9c2d53ad595f8b0b87d7bca4f08a66a981129a3b9504653473534`，`run.launch.py` 为 `9a8ce05f7de4b836d465cce06d5fc7f7bd578d70f70fb2bcc295c30f3fb862c5`。

首 **8/120** 份冻结公开开发历史已完成原生作答及独立复判，**8/8** 对共同有效。TypeScript `1437923` 和同批原生 MemOS OSS 的准确率均为 **6/8（75.00%）**，差 **0.00** 个百分点（1 胜、6 平、1 负）。核对原始检索摘要、候选归档、冻结题序、两臂逐题判分和 **16** 份原生作答交互。汇总新增模型调用 **0**，后续继续按原计划评分。回执 `ts-longmemeval-qwen202-prefix8.iZHFXm2e/verified.json` 的 SHA-256 为 `5fc4700c466f3e491a4d6ea52467e16a906dd2b138815d8898bc21da6c3244cc`。

同批次已独立核验第 **9、10、12** 题，新增 **3/3** 对有效，两边均为 **3/3**。累计覆盖第 **1–10、12** 题，共 **11/120** 个冻结开发位置，**11/11** 对有效。TypeScript `1437923` 与同批原生 MemOS OSS 均为 **9/11（81.82%）**，差 **0.00** 个百分点（1 胜、9 平、1 负）。按原题序核对前 **8** 题的原始归档和逐题判分，汇总 **22** 份原生作答交互。第 **11** 题按原队列评分。本次汇总新增模型调用 **0**。`ts-longmemeval-qwen202-wave12.u55fK4zQ/verified.json` 的 SHA-256 为 `96d917d9c11e1fa49bbddd5dd28bfe863d1ec5e4185943b8e77700de3dc1101e`。

第 **11** 题已完成独立复判，两臂均答对。前 **12/120** 道题已连续覆盖，**12/12** 对共同有效。TypeScript `1437923` 与同批原生 MemOS OSS 均为 **10/12（83.33%）**，差 **0.00** 个百分点（1 胜、10 平、1 负）。复核其余 **11** 题原件和独立判分逐项一致，累计核验 **24** 份原生作答交互，汇总新增模型调用 **0**。`ts-longmemeval-qwen202-prefix12-closed.8KLndwEO/verified.json` 的 SHA-256 为 `38d3c2f0d937ecf4125860429d70d12cc444e0c8f6bac986343af43c50f28284`。

按原冻结序列复核第 **13–20** 题的来源入口。24 用同一 TypeScript `1437923`、`qwen38-27b@2.0.2` 装配和 Node **24.11.0**，在八个隔离空库中通过评估桥接写入并按授权读回全部 **3,950** 条来源。逐条核对版本引用、正文、发言者与发生时间，八份收窄读权限的探针均返回空。第 **13** 题的 **500** 条来源全部读回，其中最长原文 **41,855** 字符。闭合库逐份核对均只有原文版本，派生版本及处理器游标数量均为 **0**。本轮新增模型调用 **0**。

来源复核 `ts-longmemeval-qwen202-positions13-20-source-roundtrip.ZVca64wB/verified.json` SHA-256 为 `9ffaa22b7b341ff925e5f55b4f48c6ac877ed483ff0d4e68af29f4c26fc07583`，同目录 `plan.json` 为 `0cc64a8454abc709f2aae68735eed4394501ec5f9bd3784151c8e5c25a473960`。本次验证覆盖原始来源写入与读回，原生配对沿用既有冻结批次。

在第 **13** 题闭合来源库的私有副本中，以同一 TypeScript 装配运行 `sync_index`，用固定测试向量隔离实际分块与写入。**500/500** 个来源共写入 **1,032** 个向量区间，最长 **41,855** 字符来源写入 **64** 个区间，各来源均未超出 **64** 个区间上限。同一进程再次同步新增嵌入调用 **0**。首个探针误要求存在持久向量游标，写入完成后断言退出。当前评估桥接使用进程内游标，修正后的探针逐源核对实际向量和同进程续跑。复核未使用线上嵌入或生成服务。回执 `ts-longmemeval-qwen202-position13-vector-probe-v2.V6xbeVhb/verified.json` SHA-256 为 `ab42fecc9a0f15476f4dbaa942ac16bd19020a5c366b67cfa30977d33e06a867`，同目录 `plan.json` 为 `d81041a6da9e308069051a02d1b3556ece2d4981c4e4b746b1013b41fbedbf49`。

同一冻结配对已核对原顺序前 **20/120** 题。第 **13** 题完成隔离向量诊断后，原候选进程继续执行原生形成和评分。原批新增 **1/1** 对有效，两臂均答对。第 **14–20** 题的外层准备回执记录 `RuntimeError`，无可评分交付，继续计入计划分母。累计 **13** 对共同有效，TypeScript **11/13（84.62%）** 对原生 MemOS OSS **11/13（84.62%）**（1 胜、11 平、1 负）。现场候选归档 **21** 份，第 **22–25** 题已开始形成。第 **13** 题独立判分回执 SHA-256 为 `2bcc02d70b179b3a89c347f684c7a0a8d97d974c974216c8aae248a5452d0c93`。

##### LongMemEval-S 索引续跑

逐题检查冻结候选第 **14–21** 题的归档和闭合 SQLite 库。各题均有一条 `embeddings` 的 `ConnectError` 收件，记录两次连接尝试，召回调用为 **0**。八个画像处理器游标均到达语义库最新版本，累积 **3,973** 条来源、**1,470** 条派生记忆，向量索引均为空。用于准备恢复的候选归档副本 SHA-256 为 `662b44eb7ce568eb9ebf78d104ac6656b35c40de4d34efb7fcf599a8e17bffd8`。24 从原辅助模型清单指向的端点检查服务状态，连接被拒绝。清单 SHA-256 为 `dd5b35e1ba708788812592d0577262b0b6017b5f84b7041d98cc747b45cb2ea3`。

在八份额外隔离副本中，以冻结 TypeScript 桥接逐条核对 **3,973** 条来源的版本引用、原文、发言者与时间。八份收窄权限探针均返回空。用有限测试向量完成 **5,443/5,443** 个版本索引，共 **9,441** 个区间。每库在同一引擎再次同步均新增 **0** 次嵌入调用。原形成库摘要逐份保持一致，线上辅助模型与生成调用均为 **0**。隔离验收回执 `ts-longmemeval-qwen202-index-recovery-audit.B5e4P7gZ/verified.json` 的 SHA-256 为 `b9bceed80e2b8198e8b11d449a5847bad8b10791ad9cecb66fc2dbee2fd7e1fa`。

续跑控制器已进入 `waiting_for_frozen_auxiliary`，使用相同题序、候选装配、共享限流和逐题核验的 MemOS OSS 原生检索。第一次派发在检查暂存 checkout 的绝对路径时退出。第二次派发核对原执行脚本的字节摘要及 Git 提交，完成八个形成库的隔离复制。续跑只复制语义库及正文，从索引开始并在出具候选上下文后执行原生作答和独立复判。目录 `ts-longmemeval-qwen202-index-recovery-14-21-v2.BSLij5fc` 的 `plan.json` SHA-256 为 `651a537e910b2204263254d267922c5a6c322d28e897689df01c9eb5450063e7`。离线调用冻结评估入口，逐字段重建原 **120** 道题评分协议，核对实际续跑顺序为第 **14–21** 题。重建新增模型调用为 **0**。同目录 `offline-resume-verification.json` SHA-256 为 `0287c64670eb800987d409bb4b6f0a59f8ac0ccf190281a76cfba49e84a57b2e`。该续跑尚未产出有效配对。

同一原批随后闭合第 **22、23** 题。两题的画像形成均已完成，索引阶段分别记录一次包含两次连接尝试的 `ConnectError` 收件，召回调用均为 **0**。第 **22** 题为 **537** 条来源和 **123** 条派生记忆，第 **23** 题为 **556** 条来源和 **217** 条派生记忆。第 **22** 题已按单题原生检索计划隔离复制形成库并进入同一辅助模型等待队列，`ts-longmemeval-qwen202-index-recovery-22.5VJkD2gU/plan.json` SHA-256 为 `457b027f21abbada860b0fdb309e4b68987d536af4e9cd1d75484fc0a402fa08`。第 **23** 题的原生检索与第 **24** 题共用冻结分片，第 **24** 题仍在形成。

第 **24** 题落盘后，核对第 **23、24** 题共同冻结分片，原候选两题均在索引阶段收到包含两次尝试的嵌入 `ConnectError`，两题的召回模型调用各为 **0**。成熟形成库的来源和派生记录分别为 **556 + 217** 和 **509 + 207**，处理器游标已跟齐提交版本。两份数据库和正文已复制到独立目录，并核对原生 MemOS OSS 第 **23–24** 题检索快照。原冻结批该分片 **0/2** 对有效，索引恢复控制器等待原共享辅助服务。恢复沿用同题两题分片、原生提示、共享限流和官方判分。目录 `ts-longmemeval-qwen202-index-recovery-23-24.zBion8HA/plan.json` SHA-256 为 `1d85483f6fea9ee98743afdb86d53c0d47f6b03136a9113dca571b036422bc1a`。

##### LongMemEval-S 统一预设的后续索引恢复

已核对 `1437923` 的 **93/120** 个关闭归档，覆盖第 **1–92、94** 题。前 **13** 题原批评分和独立复判逐项一致，**13/93** 对共同有效，候选和同批原生 MemOS OSS 各 **11/13（84.62%）**，1 胜、11 平、1 负，共核验 **26** 份原生作答交互。第 **14–24** 题沿用原续跑回执。第 **26–51、53–92、94** 题的 **67** 份关闭归档均已完成画像处理，原索引各有一条包含两次连接尝试的嵌入 `ConnectError` 收件，召回模型调用均为 **0**。

**67** 份数据库与正文已封存于隔离目录，逐份核对库和正文摘要、处理器游标、空向量索引及同题原生 MemOS OSS 检索收件。合计 **32,841** 条来源、**12,963** 条派生记忆、**45,804** 个版本。离线预检已逐条读回 **32,841** 条来源，通过 **67/67** 份无权限取证探针，用测试向量为全部 **45,804** 个版本写入 **79,616** 个区间。各库二次同步新增嵌入请求均为 **0**，预检新增在线辅助及生成调用均为 **0**。真实续跑副本仍保留空索引，已进入原辅助服务就绪等待，最新探针记录 `ConnectError`。在线配对沿用原生提示、共享限流及判分协议，暂无新增有效配对。

24 从恢复计划绑定的原辅助模型清单读取连接配置，解析成功，TCP 连接返回 `ECONNREFUSED`。探针发送 HTTP 请求和模型调用各 **0** 次。回执 `ts-qwen202-frozen-auxiliary-tcp.fiu1ajso/verified.json` 的 SHA-256 为 `f8adcbd4f761ddac368efc0764274a6e6e8ce09586eb405630003f4be36284d8`。

同一冻结清单的复查显示，评估机 TCP 连接仍返回 `ECONNREFUSED`。工作站能建立 TCP 连接，但原客户端的模型目录请求返回 `RemoteProtocolError`。两条路径均未到达嵌入或重排模型，新增模型调用 **0**。复查回执 `ts-frozen-auxiliary-path-compare.ozHzrOpK/verified.json` 的 SHA-256 为 `bb0c79a7d743c91c0e9fad0b686cca8607bc8dcac6734b0556d7040dca9d8bb7`。

第 **25、52** 题的画像游标分别为 **343/620**、**195/593**，均在嵌入索引前中止。用独立副本重启同一处理器，重建的首个未完成请求与各自原归档的末个形成请求摘要一致，离线核验在线调用 **0**。两题各按原 **2,048** token 上限再答一次。第 **25** 题再次到达上限并返回 `TruncatedJSONError`，版本和游标不变。第 **52** 题以 **73** 个输出 token 正常结束并成功解析，隔离库的版本数 **593→594**，画像游标 **195→197**。原始库摘要保持一致。

隔离目录 `ts-longmemeval-qwen202-closed-index-recovery.BNkdvF67/plan.json` SHA-256 为 `ee1dc466944ee8dee841d832b58d8ce264a0c4d0681659381eb09650496074bb`。原归档快照为 `7d8a86eb6145efa5321018d39d107f863cf766c1fc837ce0da0da7409996d403`，原评分检查点为 `1c47fce5d9cbb16004777b0f31a774308a93b7e4dab84be3174992dedba15d9e`，完整离线回执 `offline/verified.json` 为 `3e2e58de635d2a992cce99732706c390921037344009c49282e0b3806ce56192`。既有队列与配对记录均保留。

请求重建 `ts-longmemeval-qwen202-formation-request-proof.MshUwhsD/verified.json` SHA-256 为 `9fb4c10d520fa53c657f0ca9fe4e32a3fca092b558841773ba66ab8936f511ea`，原上限重答 `ts-longmemeval-qwen202-formation-original-replay.4rFtKJNw/verified.json` 为 `b5ecedf80b4a414853f1f98d7b3be3758800e56c52c65112418736640dd27fe4`。第 **52** 题从新隔离断点沿原 **2,048** token 继续形成。第 **25** 题只在独立诊断中将同一份形成请求的上限调为 **4,096**，没有更改原生提示和评分协议。续跑目录 `ts-longmemeval-qwen202-formation-continuation.c51IvQGq/plan.json` 为 `6a77eaf12fd5183a3cf30e85026dc12bd06a5001586e75a46eb78467f806ee60`。两题的原生评分仍待完成。

第 **25** 题的单次诊断已结算。实际发出 **1** 次形成调用，按网关收件核验原模型响应，以 `stop` 结束并通过结构化解析。隔离库画像游标从 **343** 推进到 **345**，版本数从 **620** 增至 **655**。控制器按计划在下一次形成请求发出前截停，因此包装器记录 `RuntimeError`，底层为 `CapturedRequest`。该诊断未完成整份历史的形成、索引或评分。同一目录 `position-025/verified.json` 的 SHA-256 为 `c65dcd139c5fa537935b67434de1a3045399f80711f9bb28e18377dbcc45aad6`。

24 从第 **25** 题已关闭的诊断库另起隔离续跑。SQLite、向量库和正文目录复制前后逐文件一致，起始画像游标为 **345**，落盘版本 **655**。使用原 TypeScript `1437923` 装配、模型及共享限流，后续形成请求恢复到 **2,048** token。实际首个请求在仅将上限还原为 **4,096** 后，摘要与上次截停的请求一致。诊断中的单次 **4,096** token 调用仍归属该续跑的形成历史。续跑已进入在线形成，索引和原生评分待完成。隔离目录 `ts-longmemeval-qwen202-position25-origin-cap.I2AtDT4E/plan.json` 的 SHA-256 为 `10faaf2567f7c184d44c7c5e8a670f8dbfc4eee8ab5ce2bd2982030236a341e6`。

第 **25** 题的原生 MemOS OSS 检索已独立预检，核对原冻结题序、写入历史、实际出站查询、入模正文摘要、存储及模型收件，**1/1** 份原生对照交付通过。预检新增模型调用 **0**，尚无候选入模回执或可评分配对。目录 `ts-lme-position25-native-control-proof.65ukdtty/verified.json` 的 SHA-256 为 `688ee4a300f8558ef46ec05ed07b1a148969ad3b10565f67aa87db03daa4fdc3`。

第 **25** 题的候选已完成画像形成。恢复后的 **67** 次网关调用都保持 **2,048** token 上限，**66** 次响应通过模型核验和结构化解析。全部 **655** 个既有版本及对应正文一致，最终 **477** 条来源及 **237** 条派生记忆，共 **714** 个版本，画像游标到 **714**。续跑根目录的 `verified.json` SHA-256 为 `6c96b321db3da58ae8c3fc28b7a6f345f6cc2af1808f4b4fd3f920fca203b91a`，最终形成库为 `3eefd86f4ed81467f7be2652fe6f83b225a2ce65043cc476b37c1340adf44f20`。

已将该形成库与同题原生 MemOS OSS 检索一起锁定到独立索引续跑。计划 `ts-longmemeval-qwen202-position25-index.N0vLqf4e/plan.json` 的 SHA-256 为 `a85edf71d3d4239ce23bf0576d88b780977d5b7dda21e473fe3e44b3e1b9bf60`。离线预检逐字读回 **477** 条来源，以测试向量核验 **714** 个版本、**1,220** 个分块，授权收窄探针通过，二次同步新增嵌入为 **0**。离线预检的在线辅助及生成调用均为 **0**，`offline/verified.json` SHA-256 为 `4c04d2e66f005efbc36295a0585a72c099a8a27ea46952dbbab9a0373eafb652`。在线索引控制器因 `ConnectError` 等待原辅助服务。该形成库继承一次 **4,096** token 诊断响应，后续配对沿用原生提示、共享限流与官方判分，结果单列。

第 **52** 题从原上限重答的隔离断点完成画像形成。续跑 **165** 次请求均使用 **2,048** token，**158** 次响应通过模型身份核验。数据库完整性检查通过，**516** 条来源与 **193** 条派生版本合计 **709** 个版本，画像游标到 **709**。续跑根目录 `ts-longmemeval-qwen202-formation-continuation.c51IvQGq/verified.json` 的 SHA-256 为 `15859b5ceb70fedd2596325ec6a7345a9b45a9a7a3224be6cf1bd5861ede7341`，同目录 `position-052/verified.json` 为 `3aa50125ade136781689582e7e4a691f88a0cc7997a2293ad804e0d84e3ab4b6`。形成归档 SQLite 为 `21ebd6fd588e58c096a273535998eba71b71c727b8ce1985a77dbb45aa3d26be`。

第 **52** 题使用独立副本通过索引预检。逐条读回 **516/516** 条来源，核对引用、原文、说话者和时间。测试向量覆盖 **709/709** 个版本、共 **1,225** 块，未授权主体读取被拒绝，第二次同步新增嵌入调用 **0**。核验原生 MemOS OSS 检索分片的冻结题序、历史、出站查询和工作进程存储回执，确认 **1/1** 条同题对照可用。预检新增生成和远程辅助调用均为 **0**。在线控制器已启动，等待原辅助服务通过连通性探针，再按原协议执行候选索引、召回和原生作答。当前暂无新增有效配对。隔离目录 `ts-longmemeval-qwen202-position52-index.twqXdHdf` 中，`plan.json` SHA-256 为 `f19f6b4d22103259beb535bda35d742f13380461fc0a176783314007e073d73e`，`offline/verified.json` 为 `e111aed2b5e4df7d63b24013c574e470797566eda279b2e08ef5457b926874c8`，`native-preflight.json` 为 `397ad25744a0f807dd34875e101bb869d936c34b38f96941b10a9eded097ea8a`。

统一预设 `1437923` 第 **95–105** 题已完成隔离索引预检。与先前归档快照逐项核对原 **93** 行，协议和已核验行一致。新增 **11** 份候选归档的原索引均有一条包含两次连接尝试的嵌入 `ConnectError`，召回模型调用 **0**。逐库核对画像游标、空索引、正文与数据库摘要，共 **5,439** 条来源、**1,991** 条派生版本。

隔离副本逐条读回全部来源，使用测试向量为 **7,430** 个版本写入 **13,031** 个区间。**11/11** 份无权限读回探针为空，第二次同步未新增嵌入请求。冻结的 **11** 条原生 MemOS OSS 检索均独立核验题序、历史、出站查询及工作进程存储回执。预检新增生成及在线辅助调用均为 **0**。隔离控制器在等待原辅助服务，当前新批有效配对 **0/11**。目录 `ts-longmemeval-qwen202-index-recovery-95-105.FEGIEjsv` 中，`plan.json` SHA-256 为 `1f1cca9cdb5b0565187a057fedb5d6c281dea545fbeb1e498162c7c1823fbd59`，`offline/verified.json` 为 `bf03f7749167f4a1fb7655dd53a26e01fb485458147b0821641421448e3d4b34`，`native-preflight.json` 为 `ad51026947f62e8979c43597c765f47142bd0c0683b8687eb1cc7b48954d171a`。

统一预设 `1437923` 第 **106** 题的原归档记录同一嵌入请求两次连接失败，召回调用 **0**。上一份冻结快照的 **105** 条归档及候选协议逐项一致。隔离库中 **527** 条来源与 **140** 条派生记忆完整。通过真实 TypeScript SDK 逐条读回来源，用测试向量为 **667** 个版本写入 **1,146** 块。无授权读回为空，重复同步新增嵌入调用 **0**。同题原生 MemOS OSS 检索 **1/1** 条通过原题序、历史、出站查询及运行收件核对。预检新增生成及远程辅助调用均为 **0**。

已启动隔离控制器，先等待原批明确记录第 **106** 题缺少有效候选归档，再等待原辅助服务就绪，随后按原冻结候选和判分协议续跑。目前无新分数。目录 `ts-longmemeval-qwen202-index-recovery-106.mKrIggZy` 的 `plan.json` SHA-256 为 `e1ee7e61b20c0e16420219b99f58a3a4b5a7e34f35b978c76a5bcb7a5a705bbb`，`offline/verified.json` 为 `f5e767c75e26785c7c8315328124d31fa2c6d2387e7be5d48f2b976d508ff10d`，`native-preflight.json` 为 `68c3e7d8c42794e248318325ecbf2239970532ac894a76d1607137181b970055`。

统一预设 `1437923` 第 **107–109** 题的原归档均记录同一嵌入请求两次连接失败，召回调用为 **0**。前 **106** 条已封存归档逐项一致。三个隔离副本共包含 **1,415** 条来源和 **697** 条派生记忆。通过真实 TypeScript SDK 逐条读回来源，用测试向量为 **2,112** 个版本写入 **3,663** 个分块。**3/3** 份无授权读回均为空，再次同步新增嵌入调用 **0**。原生 MemOS OSS 的 **3/3** 条同题检索已核验题序、历史、出站查询与工作进程收件。预检新增生成和远程辅助调用均为 **0**。

隔离控制器已入队，等待原批登记这三个位置的无效候选归档及原辅助服务就绪，再按原协议索引和配对。目录 `ts-longmemeval-qwen202-index-recovery-107-109.fZrwWruD` 中，`plan.json` SHA-256 为 `aabe87eb5385d1cfdb57f488598851e12d28fb6de2e2d8a8ac7654f6fe9f25a0`，`offline/verified.json` 为 `c1959a67d5fa4f47ff998bc33a97ecd16c22f05264fb68b76b2f73351aa6ab62`，`native-preflight.json` 为 `2f0edf6e0935bac4f81bdbf78e0960650b98aaf9c21100de87162897a5571606`。

原批评分检查点已记录第 **106–109** 题全部缺少有效候选归档。前 **105** 个位置的检查点与续跑计划绑定的快照逐项一致。第 **106** 题和第 **107–109** 题的隔离控制器均已核对排除记录，原辅助服务探针报告 `ConnectError`，已进入等待。原批检查点 SHA-256 为 `cbac2b27996cd98e9af40984f7546a2a260dd87faac31ab665991dddac2d71a6`。各隔离目录的 `confirmed-original-exclusion.json` 分别为 `40a016c0aa0e26af9f8e3db19c75dbc62d0fdc568204c47325462781ff98450a` 和 `e574f96c5a796c8ec5c0350f5accc22404640fd0ed4d75f24f407fd997cb7fe9`。

第 **110–113** 题的封存归档与前 **109** 题的快照逐项对账。四题均完成画像形成，索引阶段各留下一条包含两次尝试的嵌入 `ConnectError` 收件，召回调用 **0**。隔离副本逐条读回 **1,990** 条来源，以测试向量验证 **2,683** 个版本及 **4,671** 个分块。**4/4** 份无授权探针均为空，再次同步未发出嵌入请求。冻结的 **4/4** 条原生 MemOS OSS 检索均通过题序、出站查询、历史和工作进程收件核验。隔离控制器等待原批登记排除并验证原辅助服务，新批有效配对 **0/4**。

目录 `ts-longmemeval-qwen202-index-recovery-110-113.csXlMP6B` 中，`plan.json` 的 SHA-256 为 `d73069b48c0007e0ceb4fd8958365378a2fb5ed8a5405817dec3edecce7da605`，`source-archive-snapshot.json` 为 `3b3e7a633c9b278117f1bdb378107ed9f3199241709e82be56ece7593e773745`，`native-preflight.json` 为 `2dd21ca89f3e62c4fe24707d3f2dab46b9bd58b76afa273e6f0b7652045ba245`，`offline/verified.json` 为 `765544e4a0e0d4aec5aa2efe3351e5ee075aa736cd582d2b7062d0965c7f52de`。续跑参数来自已核验的原评估进程，快照回执绑定 SHA-256 `76071026c45c25ea4aadbb62982785180c2c2aa506e4d10d6fd020e928a3e70b`。第 **114–120** 题的控制器 `ts-longmemeval-qwen202-index-recovery-114-120.IjJZd9vZ` 已按原协议入队，等待原候选归档闭合后核验最终七份回执。

第 **110–113** 题四个原批排除状态已逐项核对，隔离控制器进入等待原辅助服务阶段。确认回执 `ts-longmemeval-qwen202-index-recovery-110-113.csXlMP6B/confirmed-original-exclusion.json` 的 SHA-256 为 `25573b4af54973736138d7112977649722d97a14ff54a80a43dba18929c1aad2`。

原 `1437923` 批已关闭 **120/120** 个候选归档。**107** 份候选未生成有效召回归档，独立原生配对共 **13/120** 对有效，候选和同批 MemOS OSS 均为 **11/13（84.62%）**，差 **0.00** 个百分点（1 胜、11 平、1 负）。目录 `ts-longmemeval-qwen202-native120.NEZKuhyo` 的最终 `verified.json` SHA-256 为 `f92d5719fa87671735ad6a758012c570ca6623a7eb4788e0c0ca71b3b4ec33c4`，`archive/longmemeval-s.native-review.json` 为 `b68c8604897dc19c37b87e4cfebaecca4960bd70936385bd1026c1057c06f5c3`，回执引用的归档摘要与实际 `archive/longmemeval-s.json` 一致，为 `8d3b5414d58b289633a0e1be44dc764fcfd54577eaf363e517b4d5c531e6fa6e`。

尾段 **114–120** 的七行均报告 `RuntimeError`，召回调用为 **0**。第 **114–116、118–120** 题各有一份记录两次嵌入连接尝试的 `ConnectError` 收件。第 **117** 题没有辅助传输失败收件。原尾段控制器在要求七题均有该收件时停止，状态 SHA-256 为 `bf61a51f3681b08c735ebc3f5d61f12f02fa6cec9916ec03720ad307c800b9c4`。 第 **117** 题的封存库有 **493** 条来源和 **67** 条派生版本，画像游标为 **271/560**，向量分块为 **0**。最后一份形成收件使用了 **2,048/2,048** 个输出 token。隔离副本逐字重建首个待处理请求，摘要 `d8d9a4d589ba8bccffe2a882a153c945003f97aefeeb87376ae7e0ad3f2591be` 与最后的原收件相同。以原 **2,048** token 上限重答一次，模型响应以 `length` 结束并触发 `TruncatedJSONError`。版本数和画像游标保持 **560、271**。请求重建 `ts-longmemeval-qwen202-position117-formation-proof.fthVhMFl/verified.json` 的 SHA-256 为 `58728cdd0437df3180081315364d0f74c94674fbbfe59552abfb4deac2429e31`，原上限重答 `ts-longmemeval-qwen202-position117-formation-native.gQWNwcsl/verified.json` 为 `913ca9c79e08c642ac9b0ed27c06e28058015bfd02d86a8c431a24abb358a7f5`。 单次容量诊断只将该请求的输出上限提高到 **4,096**。经同一模型和共享准入重答，仍以 `length` 结束并触发 `TruncatedJSONError`，画像游标仍为 **271**。诊断 `ts-longmemeval-qwen202-position117-formation-capacity.Wiy41sla/verified.json` 的 SHA-256 为 `12f35fb9e51821e7a4517e4821e67a530b0c4bace1e54e913ac5bf99a4430bf9`。

其余六题在隔离副本通过 **2,830** 条来源回读及 **3,956** 个版本的测试向量索引，**6/6** 条原生 MemOS OSS 检索通过题序与出站请求核验。原批对应的六个排除状态已确认。预检新增模型调用为 **0**，在线恢复仍等原辅助服务。目录 `ts-longmemeval-qwen202-tail-six-index-recovery.v1Cz2JRu` 的 `plan.json` SHA-256 为 `0bd10862c0466a0459c65dc173c90cbff6ec3a36ef4123b1f3e84f7e29fe0aa7`，`offline/verified.json` 为 `195545b9bd4cce47750762ca7a1787346afe24df809c0c7f61bc057040de378f`，`native-preflight.json` 为 `0ce3bec7956ea858815d9c600677efe919b7f2ce890ab69f7464da48944d681a`。

#### LongMemEval-S 封存历史的本地词法选配

用 TypeScript `1437923` 的默认 SQLite FTS 在第 **110–113** 题的四份封存形成库副本中召回。四题按原顺序全部纳入。问题和历史用于召回，参考答案和判分收件均未参与选材。沿用原生上下文渲染及 **48,000** 字符、**160** 条预算。实际交付 **47,051–47,992** 字符、**40–69** 条，**4/4** 份无授权读取为空。前后逐文件核对封存正文及数据库摘要，预检新增远程嵌入、重排及作答调用均为 **0**。

同一冻结主机上的两臂按原生 OmniMemEval 提示重新作答和判分。原生 MemOS OSS 检索来自已经核验的同题归档。两侧保留原模型、共享生成准入、作答和裁判上限。此轮单独标记为 SDK 默认 SQLite FTS，原 **2.0.2** 召回恢复继续使用冻结的共享辅助模型。目录 `ts-longmemeval-qwen202-lexical-fallback-pilot.nioOkySQ` 的 `verified.json` SHA-256 为 `a41e448dda0ce978c9a2a954561e1a49d59363a932d0b9805e4185fa06998a96`，`contexts.json` 为 `374226fea0167d5744f722447118fd2e61c0ead1050403efbd8bbb155ecdaa6c`，`native-plan.json` 为 `d3e68aa001754306734f0962e0ee8e30f53638847734b069363291a279e56cb7`。

第 **110–113** 题全部完成原生配对和独立复判。**4/4** 道共同有效，默认 SQLite FTS 和同批原生 MemOS OSS 均为 **4/4（100.00%）**，逐题同分。核验 **8** 份作答交换及 **16** 份生成响应，复判新增模型调用为 **0**。结果按这四份完整开发历史和独立候选配置统计。同目录 `native.json` 的 SHA-256 为 `50247e7fe2dbe9079b2a23a6faed157be9d9a06056b001e3474f5e68569a1e6d`，`native-verified.json` 为 `052a499be81e326d14a9544b75b5548027354ed3a9cd27cd4722de6d742b440b`。

同一配置和预算已在另一份封存批次第 **95–105** 题启动复验，共 **11** 份互不重叠的公开开发历史。选题按既有隔离归档顺序，核对候选装配指纹与四题配置一致。目录 `ts-longmemeval-qwen202-lexical-fallback-95-105.H6G0EqBm` 的 **11/11** 道已独立复判，全部共同有效。默认 SQLite FTS **10/11（90.91%）**，同批原生 MemOS OSS **8/11（72.73%）**，差 **+18.18** 个百分点（3 胜、7 平、1 负）。`native-verified.json` 的 SHA-256 为 `5440102ac7efaa5de59e0693fc8cbe56583542fc2b75069ab438ef221a4d1482`，`native-plan.json` 为 `5581589c188b04c513cb104b8a6fffb13421c7972bac7444607040d37706a0a3`。

两批按冻结题序核对无重叠、候选装配相同、每对原生上下文及回执一致。合计 **15/15** 对共同有效，默认 SQLite FTS **14/15（93.33%）**，各题同批原生 MemOS OSS **12/15（80.00%）**，差 **+13.33** 个百分点（3 胜、11 平、1 负）。核验 **30** 份原生作答交换，汇总新增模型调用 **0**。目录 `ts-longmemeval-lexical-two-cohort-rollup.bdma588i/verified.json` 的 SHA-256 为 `397a368259cc90d6db27f16cdcff0f3e19cd00e529e074ad8c5b85935ad7d986`。

按已经封存的第 **26–51、53–92、94** 题另开 **67** 份历史的复验，继续沿用同一 SQLite FTS 装配和预算。控制器 `ts-longmemeval-qwen202-lexical-fallback-closed67.WDWEkrkH` 已完成 **67/67** 份上下文和原生对照的离线预检及授权探针，开始原生作答。该批与前两个开发批次无重叠。目录中的 `verified.json` SHA-256 为 `add7f78a1528c506c97bcb98433795e90523af73ef51572e9d1971decc8af3d8`，`native-plan.json` 为 `c064c93a3a2bdef0308950248526412582de0fd6c0ebf34c5958a543ea45ebf5`。

首个 **5/67** 道复判节点已完成，覆盖冻结题序第 **26–30** 题。**5/5** 对共同有效，TypeScript `1437923` 默认 SQLite FTS **2/5（40.00%）**，同批原生 MemOS OSS **4/5（80.00%）**，差 **−40.00** 个百分点（1 胜、1 平、3 负）。已逐题核验两侧共 **10** 份原生作答交换。独立复判新增模型调用 **0**，整批继续按冻结顺序作答，首段成绩单列。目录 `ts-longmemeval-lexical-closed67-prefixes.h9bOaLVt/prefix-005` 的 `verified.json` SHA-256 为 `bba4189289c272105e557031611c4460a6cec107e71cb8256d3ff000d075921e`，`native-prefix.json` 为 `2838ee495e01869404a98e84e5cae5cc3dfb87880516f0b5cad249e740611802`。

同一 **67** 题批次的后续原生复判保留了较早节点的回执及题序。

| 已复判 / 计划 | 共同有效 | SQLite FTS | 同批 MemOS OSS | 差值（百分点） | 胜 / 平 / 负 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 15/67 | 15 | 9/15（60.00%） | 12/15（80.00%） | −20.00 | 2 / 8 / 5 |
| 30/67 | 29 | 22/29（75.86%） | 23/29（79.31%） | −3.45 | 5 / 18 / 6 |
| 50/67 | 49 | 40/49（81.63%） | 35/49（71.43%） | +10.20 | 12 / 30 / 7 |

第 **30** 道复判节点已排除 **1** 个候选作答 `EmptyLengthLimitError`，第 **50** 道节点仍仅此一对无效。三次复判分别核验 **30、59、99** 份原生作答交换，新增模型调用 **0**。目录 `ts-longmemeval-lexical-closed67-prefixes.h9bOaLVt` 下，`prefix-015/verified.json` 的 SHA-256 为 `595fa275a077d4830021af241fe1b02777688f443680e083144e584c0986b9b1`，`prefix-030/verified.json` 为 `49e389f964bac9371e0988ab9671186ed44f9a61e79a97bb65a089c5496c7153`，后者引用的 `native-prefix.json` 为 `545979520c5243ce5cad90d0dea472124480560e5f4fce27e9a41d1e54fb3fe3`。 `prefix-050/verified.json` 的 SHA-256 为 `fa21e1db915915bb263a1498579d8f0dd9b0b394603e65c8e2cb3113f2446c60`，对应的原始快照为 `de8c9642d26d351040068464f2f5a9118be503d4f0e25fc47a680e31f99e226e`。

同一 **67** 份封存形成库的本地检索消融只将 SDK 默认的 `sqlite.fts` 替换为 `lexical.bm25`，并接入该检索器所需的存储和文件依赖。其余插件绑定及组装字段逐项一致。沿用原题面和原生渲染、**48,000** 字符、**160** 条候选预算。**67/67** 份正文和引用均变化，**67/67** 份越权探针均为空。封存库文件摘要前后一致，参考答案参与召回次数及模型调用均为 **0**。目录 `ts-longmemeval-qwen202-bm25-offline-closed67.ZDKj0Sg6` 的 `verified.json` SHA-256 为 `6a9a1e0653d6179870f21d5ab4ef2b061c66418f73b74240b00800aa61befc94`，`contexts.json` 为 `478503b229bdf3f668a6b627fcb9ab110eb9154d0e2b00cebb5a13161456f0d7`。

已核对 **67** 道题三臂的原生作答计划，并独立重放原批前 **30** 道的收件。BM25 组只请求新装配的作答与裁判。SQLite FTS 和 MemOS OSS 的各 **67** 份原批收件须在原批闭合后逐题匹配题序、入模文本、生成参数和原生判分再复用。三臂继续使用原模板、题面、模型、预算和共享生成准入。控制器 `ts-longmemeval-qwen202-bm25-native-closed67.sHzNVI28` 已进入等待 FTS 原生归档阶段，`native-plan.json` 的 SHA-256 为 `91a9131de52278a2c2f50d84840bbb68a7322daa01d0ec25c01fe8bafec92c3b`。三臂成绩待复判。

### DBBench 151 题单套统一候选 v2 严格重放结算（2026-12-25，151/151 共同有效）

在 24 上基于主仓提交 `53189c7` 以单套跨基准配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml)（含 `min_opening_ratio=0.4` 开场占比门控 + `ActionExampleComposer(max_examples=2)` + `source_projection` + 长源置信弃权）运行完整 `dev-pool` **151 题**（`--rotation 2026-W52`，隔离资产根 `qwen38-release-dev-PdQ7P2qT/db-root`，回执目录 `db-os-unified-v2-53189c7-OJZCPUvX/db`），并经提交 `9b7f561` 的 `replay_dbbench.py` 在独立 MySQL 容器中完成严格逐动作重放（**302/302 臂、1,216/1,216 次动作、906/906 项执行回执全部核验，0 次行序重试，退出 0**）：

- **主成绩**：共同有效 **151/151** 题。单套统一候选 v2 取得 **115/151（76.16%）**，领先同批新跑的原生 `SkillNudge + streamICL` **111/151（73.51%）**（**+2.65 个百分点**，6 胜、143 平、2 负，`p=0.2891`），并优于同题序冻结官方 `qwen38-27b@1.0.0` 基线 **112/151（74.17%）**（**+1.99 个百分点**，8 胜、138 平、5 负，`p=0.5811`）。
- **机制与时延核验**：150/150 有历史题交付 `example`（149 题满额交付 2 条），在线召回 P50/P95 为 **1,995.5 / 2,906.9 ms**。
- **原生与严格重放 SHA-256**：`db/db.json` 为 `55756ea7f995daa1ecac55654aa667e39566dd8792979a27fdb3005d13bb6845`，`db/independent-replay.json` 为 `c9935f075d4c92385cfb99664f838a8e93e275cdca84dde27430b18dc644820a`。

### OSBench 150 题单套统一候选 v2 独立容器重放结算（2026-12-25，150/150 共同有效）

在同一批次 `db-os-unified-v2-53189c7-OJZCPUvX/os` 中基于主仓提交 `53189c7` 以单套跨基准配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 运行完整 `dev-pool` **150 题**（`--rotation 2026-W52`，隔离资产根 `qwen38-release-dev-PdQ7P2qT/os-root`），并经 `replay_os_interaction.py` 在独立 Docker 容器中完成全部 **300/300 臂、1,111/1,111 次动作**重放复判（`exit=0`，0 未判分）：

- **主成绩**：共同有效 **150/150** 题。单套统一候选 v2 取得 **132/150（88.00%）**，领先同批新跑的原生 `SkillNudge + streamICL` **131/150（87.33%）**（**+0.67 个百分点**，2 胜、147 平、1 负，`p=1.000`），并与同题序冻结官方 `qwen38-27b@1.0.0` 基线 **132/150（88.00%）** 逐题完全持平（0 胜、150 平、0 负，零退化；因与官方基线持平，不计入迭代效果对比表）。
- **机制与时延核验**：149/149 有历史题交付 `example`（148 题满额交付 2 条），在线召回 P50/P95 为 **2,277.2 / 3,434.3 ms**。
- **原生与独立重放 SHA-256**：`os/os.json` 为 `e1ca041d88b830f286e23b0b259b374dc90026428486ee717833de14ed767e6c`，`os/independent-replay.json` 为 `461e085a344d1bd565785f09eba242a9b68b486c0712bec88fb1833ab66a21f8`。

### EventQA 500 题（5 份独立历史）单套统一候选 v2 结算（2026-12-25，500/500 共同有效）

在 24 上基于主仓提交 `c648e70` 以单套跨基准配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 运行完整 `dev-pool` **500 题（5 份独立历史，每份 100 题）**（`--rotation 2026-W52`，回执目录 `eventqa-500-unified-v2-c648e70-0eIo5luk`），并经 `$B/venv/bin/python` `replay_screen_grades.py` 完成全部 **1,000/1,000** 项原生独立复判（`exit=0`）：

- **主成绩**：共同有效 **500/500** 题。单套统一候选 v2 取得 **398/500（79.60%）**，显著优于同题序冻结官方 `qwen38-27b@1.0.0` 基线 **375/500（75.00%）**，提升 **+4.60 个百分点**（**63 胜、397 平、40 负**，`p=0.0297`），在 **4/5 份独立历史**上均领先旧版（历史 0：78 vs 69、历史 1：79 vs 75、历史 2：85 vs 79、历史 3：79 vs 81、历史 4：77 vs 71）；相对同批原生 BM25 **412/500（82.40%）** 的差距由旧版 −7.60 pp 收窄至 **−2.80 pp**（44 胜、398 平、58 负，`p=0.1978`）。
- **关键运行指标**：入模中位字符由旧版 **36,131** 降至 **2,739.5**（−92.4%）；在线召回 P50／P95／P99 为 **3,965.7 / 6,005.3 / 8,082.5 ms**。
- **原生与独立复判 SHA-256**：`candidate/eventqa-full.json` 为 `ace2728a7bece897ef4a7421d538ce36d36b49af3804d9ce5a63c29723f1960c`，`candidate/independent-native.json` 为 `0b80686e1b63def12224953cf650699ed8e32dec8bc549c52551d848b2a59913`。

### ReDial 200 题单套统一候选 v2 双版本结算（2026-12-25，200/200 共同有效）

在 24 上完成 ReDial 完整 `dev-pool` 200 题（单份公开开发历史）的两组同环境原生配对，全部经 `$B/venv/bin/python` `replay_screen_grades.py` 独立复判 **400/400** 项一致（`exit=0`）：

- **单套统一候选 v2（`c648e70`，无 `max_cutoff_score`，回执 `redial-200-unified-v2-c648e70-MfRRuzI8`）**：共同有效 **200/200** 题，Recall@5 取得 **13.83%**，略优于同题序冻结官方基线 **13.75%**（+0.08 pp，17 胜、166 平、17 负），且中位入模字符由 **46,860 压至 812（−98.3%）**；同批原生 BM25 为 **15.83%**（12 胜、171 平、17 负）。回执 SHA-256：`candidate/redial.json` 为 `bed98a347b78aaeaddefb3f5a472a099661821f48ca8473ef4703decceb5ab05`，`candidate/independent-native.json` 为 `d0f1c594808fe9fc9e9e36195a801889dcfc242a284c2149ad083181af1476b4`。
- **截断溢出弃权对照（`7fd9853`，叠加 `max_cutoff_score=0.35`，回执 `redial-200-cutoff035-7fd9853-dHTk4vTu`）**：共同有效 **200/200** 题，162/200 触发弃权回到宽上下文（中位 **46,787 字符**），Recall@5 反降至 **12.00%**（同批 BM25 16.33%，10 胜 21 负；对旧版 1 胜 5 负）。回执 SHA-256：`candidate/redial.json` 为 `650f37a78d69d3a30dce13375e5ed352eb12b9809cf4f2ab5da321d3d2992059`，`candidate/independent-native.json` 为 `6fabb1c498e97bb1606d99d0cba94c10f23fe7d566a952d43e7012016446f1fb`。
- **决策**：实测直接证伪在统一候选配置中开启 `max_cutoff_score=0.35`（引擎保留该可选能力，[advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 移除该选项），使单套 `advanced_unified_v2.toml` 收敛为在 **10 个公开开发面板全部零退化且多面板显著提升**的洁净组合。

### PersonaMem-v2 103 位独立用户 `retained_neighbor_adjacent` 原生结算（2026-12-25，103/103 共同有效）

针对此前 102 位独立用户中 BestMemory 对 MemOS OSS 持平（57/102，9 胜 9 负）的逐题归因发现：在其余 6 类偏好上 BestMemory 已以 7 胜 1 负领先，全部 9 负中 8 负集中在 `ask_to_forget`，其中 4 题（用户 `764`、`25`、`689`、`613`）因助手旧发言排在前 2–11 位入选而紧随其后的用户回复（`ordinal + 1`）落于 180–247 位被 48K 预算截断。在 24 上基于主仓提交 `a2514a8` 以零额外模型调用的通用会话组装组合 `retained_neighbor.compose(retain_percent=85)` + `session.compose(group_adjacent=true)` 运行全部 103 位独立用户原生配对（回执目录 `persona-103-rn85-adj-a2514a8-BndDgiLJ`，`exit=0`）：

- **主成绩**：计划 **103** 位独立用户、共同有效 **103/103**（0 无效）。`retained_neighbor_adjacent` 取得 **64/103（62.14%）**，优于同协议复用基线 **61/103（59.22%）**（**+2.91 个百分点**，8 胜、90 平、5 负，`p=0.5811`），优于逐字节同输入原归档基线 **58/103（56.31%）**（**+5.83 个百分点**，10 胜、89 平、4 负，`p=0.1796`）。在 102 位原 MemOS 有效交集上（跨批参照单列）：`retained_neighbor_adjacent` **63/102（61.76%）**，高于原归档 BestMemory **57/102（55.88%）** 与原归档 MemOS OSS **57/102（55.88%，13 胜、82 平、7 负）**。
- **机制精准命中**：4 道因漏交紧邻回复而失分的目标用户（`764`、`25`、`689`、`613`）**4/4 全部翻正**；同时该组合在离线复核中使 LoCoMo 120 标注原话由 **148/178 升至 159/178（齐全 96/119→105/119）**，并在 LongMemEval-S 120 保持峰值 **214/218**。
- **回执 SHA-256**：`run/answers.json` 为 `4e672bd1088cedd162ad5aabda54fa6bb3f24aa8cd293f7ac3df2991cb07e670`。

### FactCon 262K 多跳同提交三方原生实测（2026-12-25，100/100 共同有效）

在 24 上基于主仓提交 `f0ce7ab` 以单套跨基准配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 完成 `factcon-mh262k` 100 题（单份公开开发历史）同提交三方原生配对（回执目录 `factcon-mh262k-unified-v2-3way-f0ce7ab-mU0lawd1`），两臂均经 `$B/venv/bin/python` `replay_screen_grades.py --reference-coverage` 独立复判（各 **200/200** 项一致，退出 0）：

- **主成绩**：共同有效 **100/100** 题。单套统一候选 v2 取得 **4/100（4.00%）**，优于同提交官方共享重排基线 **0/100（0.00%）**（**+4.00 个百分点**，4 胜、96 平、0 负，`p=0.1250`）与同提交原生 `agentmemory` **2/100（2.00%）**（**+2.00 个百分点**，4 胜、94 平、2 负，`p=0.6875`）。
- **关键运行指标**：入模中位字符由官方基线 **41,426.5** 降至 **890.0**（`agentmemory` 为 **6,671.5**），参考字面可见 **41/100**（持平官方宽基线 41/100、高于 `agentmemory` 37/100）；在线召回 P50/P95 为 **1,744.85 / 1,997.38 ms**。
- **原生与独立复判 SHA-256**：`candidate/factcon-mh262k.json` 为 `0af2f667a255a96f306ede6f8dda13fff84e764352a5487fb926a8e588180072`、`official/factcon-mh262k.json` 为 `fe7804f1fd04944f443aa59d7f1f58129abb5165a545d4f54fd8ecf8a8e44c06`、`candidate/independent-native.json` 为 `306581ef129965f7a2561ff0443de435745ee01e895239d00b783007a076d9f9`、`official/independent-native.json` 为 `47fdd4be0efd47e43280568a9c92a4068457de58ad01be2ea32d2e4dad8e4a84`。

### MemoryArena Shopping `l2-3`（3 完整组 / 18 步）单套统一候选 v2 实测（2026-12-25）

在 24 上基于修复 monorepo `PYTHONPATH`（`a6a939f`）后的主仓提交 `0a09dc9`，以单套跨基准配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 运行 MemoryArena Shopping `l2-3`（3 个完整公开开发购物组：组 72、21、133，共 18 步，回执目录 `shopping-unified-v2-l2-3-0a09dc9-z6LUPpcX`，`exit=0`）：

- **成绩**：3/3 组（18/18 步）全部有效。单套统一候选 v2 取得 **PS = 35.28%**（SR 0.0%），高于同批原生官方长上下文 `long_context` **PS = 27.04%**（**+8.24 个百分点**；三组逐组为组 72：`38.33% vs 38.33%`、组 21：`31.67% vs 23.33%`、组 133：`35.83% vs 19.45%`），且无一组落后；历史旧版 `shopping-unified-48k-fVL3DaHn` 在同三组上的原始回执因旧目录评分字段不同（`target_name` 为占位符 `Product 1..6`），仅作历史对照不直接作差。回执 `run/shopping.json` SHA-256 为 `8a375e858d52cf1e1535b322246d60c1d2b156a0b2a32979150fb278dcc04893`。因仅 3 组 / 18 步（未达 100 步门槛），不记入主提升表，随后立即扩展至 20 完整公开开发组（120 步）。

### MemoryArena Shopping 20 完整开发组（120 步 / 100 步开场后）单套统一候选 v2 结算（2026-12-25）

在 24 上基于主仓提交 `0a09dc9` 以单套跨基准配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 运行 MemoryArena Shopping 类别均衡 **20 个完整公开开发组（120 步、100 步开场后有效配对步骤，保留 60 组类别留出封存）**（回执目录 `shopping-v2-20grp-0a09dc9-JPOuIZv6`，`exit=0`）：

- **主成绩**：计划 **20** 组 / **120** 步，共同有效 **20/20 组、120/120 步（100/100 步开场后步骤）**。单套统一候选 v2 取得 **PS = 38.40%**（SR 0.0%），与同批原生无界官方长上下文 `long_context` **PS = 39.55%**（SR 0.0%）基本持平（**−1.15 个百分点**，组级 95% 自助区间 `[-6.52, +4.52]` pp；按组 7 胜、2 平、11 负，按步 21 胜、75 平、24 负）。因略低于官方长上下文对照（未对旧版形成同口径净胜），不记入迭代效果对比表。
- **关键运行指标**：120 步在线召回 P50 为 **2,167.6 ms**（P95 **30,623.5 ms**，主要受偶发高负载形成／长上下文排队影响）。回执 `run/shopping.json` SHA-256 为 `df34b43519a7eb1eeb1b686b60f1e39768052d63b16a5f2335629fa55cd3bec3`。

### LoCoMo 120 题单套统一候选 v2 升级版原生结算（2026-12-25，114/120 共同有效）

在 24 上基于主仓提交 `0a09dc9` 验证已集成进 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 的升级版对话组装链（`session_cohesion(min_opening_ratio=0.4)` → `source_projection(k=60, retain_derived=true, restore_source_rank=true)` → `retained_neighbor(retain_percent=85)` → `session.compose(group_adjacent=true)`），对 LoCoMo 冻结 120 题开发批（8 份对话历史）执行同批原生答题与裁判，并通过 `--audit-native` 完整复核（回执目录 `locomo-v2-rn85-native-120-0a09dc9-fJ2i10P7`，`exit=0`）：

- **主成绩**：计划 **120** 题、共同有效 **114/120**（6 题无效），升级版统一候选取得 **104/114（91.23%）**，优于同批基线 `budget.compose` **98/114（85.96%）**，净增 **+5.26 个百分点**（**8 胜、104 平、2 负**，`p=0.1094`，95% 自助区间 `[+0.00, +10.53]` pp，全 120 题最坏至最好缺失界限 **`[+0.00, +10.00]` pp**）。8 份对话历史中 **5 份净胜、3 份持平、0 份退化**（`conv-26: 11/10`、`conv-44: 13/12`、`conv-47: 14/13`、`conv-48: 15/14`、`conv-50: 15/13`、`conv-42: 12/12`、`conv-43: 15/15`、`conv-49: 9/9`）。
- **证据覆盖与时延**：完整标注原话由 **148/178 升至 159/178**（标注齐全题由 **96/119 升至 105/119**，漏交减少 36.7%）；组装 P50/P95 为 **24.03 / 26.03 ms**。
- **回执 SHA-256**：`native.json` 为 `44c00113e182d3192fa3436d280e612567e894c26c1312586d193da2a2440dd8`，`audit-replay.json` 为 `35e7eb14b6fa512f38c9f332b6bf452faddeb3b5a5ea5b034659ddcc8b9f98e7`。

### LongMemEval-S 120 份独立历史单套统一候选 v2 升级版结算（2026-12-25，118/120 共同有效）

在 24 上基于主仓提交 `0a09dc9` 验证已集成进 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 的完整对话组装链（`session_cohesion(min_opening_ratio=0.4)` → `source_projection(k=60, retain_derived=true, restore_source_rank=true)` → `retained_neighbor(retain_percent=85)` → `session.compose(group_adjacent=true)`），对 LongMemEval-S 完整 120 份独立历史执行同批原生答题与裁判，并通过 `--audit-native` 完整复核（回执目录 `longmem-v2-rn85-native-120-0a09dc9-VxIroLQf`，`exit=0`）：

- **主成绩**：计划 **120** 份独立历史、共同有效 **118/120**（2 题无效）。单套统一候选 v2 升级版取得 **107/118（90.68%）**，优于同批基线 `budget.compose` **102/118（86.44%）**，净增 **+4.24 个百分点**（**6 胜、111 平、1 负**，`p=0.1250`，95% 自助区间 `[+0.00, +8.47]` pp，全 120 题最坏至最好缺失界限 **`[+2.50, +5.83]` pp**）。
- **回执 SHA-256**：`native.json` 为 `b2f3241feb5d38ad84a55b54f3faafc2b5b73c9dd5c7809b9939647ee31e4ddb`，`audit-replay.json` 为 `e2909381a036028dee39b314bd422f4ff4dbae0b2f0c01f2b2b6604cddbe6db8`。

### PersonaMem-v2 103 位独立用户完整四层 `unified_v2_dialogue` 结算（2026-12-25，103/103 共同有效）

在 24 上基于主仓提交 `66d5e24` 对与 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 逐项一致的完整四层对话组装链（`session_cohesion(min_opening_ratio=0.4)` → `source_projection(k=60, retain_derived=true, restore_source_rank=true)` → `retained_neighbor(retain_percent=85)` → `session.compose(group_adjacent=true)`）完成全部 103 位独立用户原生配对（回执目录 `persona-103-unified-v2-full-66d5e24-K4jKUKsz`，`exit=0`）：

- **主成绩**：计划 **103** 位独立用户、共同有效 **103/103**（0 无效）。完整四层统一候选 v2 取得 **65/103（63.11%）**，优于同协议复用基线 **61/103（59.22%）**（**+3.88 个百分点**，8 胜、91 平、4 负，`p=0.3877`），优于逐字节同输入原归档基线 **58/103（56.31%）**（**+6.80 个百分点**，10 胜、90 平、3 负，`p=0.0923`，95% 自助区间 **`[+0.00, +13.59]` pp**）。在 102 位原 MemOS 有效交集上（跨批参照单列）：完整四层统一候选 **64/102（62.75%）** 高于原归档 BestMemory **57/102（55.88%）** 与原归档 MemOS OSS **57/102（55.88%，13 胜、83 平、6 负，`p=0.1671`）**。
- **机制与回执**：4/4 道此前因漏交紧邻回复而失分的目标用户（`764`、`25`、`689`、`613`）全部翻正；`run/answers.json` SHA-256 为 `4cd41ec088573ce547f1de40c71a04df72e2ee6714d8b12cb72d89c03c3f8747`。

### 交互轨迹与对话相邻补全冲突定位与分流修复（2026-12-25，提交 `d8fc90b`）

在 24 上对 `66d5e24`（`retained_neighbor(85%)` + `session.compose(group_adjacent=true)` 串接在 `session_cohesion` 外侧）进行 ALFWorld 120 局与 DBBench 151 题全量回归验证时发现明显交互退化：

- **ALFWorld 120 局（`alfworld-v2-full-120-66d5e24-6J0YFndA`，`replay_alfworld.py` 120/120 独立重放通过）**：退化至 **86/120（71.67%）**（相对 `8532980` 的 **95/120** 下降 −7.50 pp，3 胜 12 负；菜单外动作提议由 64 升至 99；与同批原生 `SkillNudge` 86/120 持平）。回执 `run/alfworld.json` SHA-256 为 `8918356dd4f43771dc93e4a671660bf6dd37206fe28cdf980e7ce2f37a50ec0e`，`run/independent-replay.json` 为 `8f22280eb2756c3820b62be7313f5cec1dc8f86a9fa487a997517f341f2aa3e3`。
- **DBBench 151 题（`dbbench-v2-full-151-66d5e24-o2ewtTxW`）**：退化至 **111/151（73.51%）**（相对 `53189c7` 的 **115/151** 下降 −2.65 pp；仍微弱领先同批原生 `SkillNudge + streamICL` 110/151）。
- **根因与通用修复（提交 `d8fc90b`）**：逐局核验 `recall_deliveries` 证实，外层 `retained_neighbor(85%)` 在开场挤占轨迹中强行拉起各局第 1、2 步模板观察（`00000001`/`00000002`），顶替了 `session_cohesion` 选出的高相关关键动作步，并把成功 `example` 从第 0 位挤退至第 3 位。在 [session.py](../python/src/best_memory/plugins/retrieval/session.py) 为 `SessionCohesionComposer` 新增可选 `passthrough` 依赖并在 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 置为最外层：开场挤占轨迹（`opening_ratio >= 0.4`）走同会话聚合直达 `composer`（保住 ALFWorld 95/120 与 DBBench 115/151），普通对话（`opening_ratio < 0.4`）走 `passthrough` 的 `ordered_excerpts` → `retained_neighbors(85%)` → `projected_sources(restore_source_rank=true)`（保住 LoCoMo 104/114、LongMemEval-S 107/118、PersonaMem-v2 65/103）。全套单测 440 项 + 26 Node + 223 评估契约通过，已在 24 启动 `d8fc90b` 的 ALFWorld 120（对照 `SkillNudge + streamICL`）与 EventQA 500 局部窗口扩展（`[-300, +600]`）两项端到端验证。

### EventQA 500 题（5 份独立历史）局部窗口扩展 `[-300, +600]` 结算（2026-12-25，500/500 共同有效）

在 24 上基于主仓提交 `d8fc90b` 对 `cross_encoder.passages` 启用授权边界内局部窗口扩展 `expand_before_chars=300, expand_after_chars=600`（提交 `68b0797`），运行完整 `dev-pool` **500 题（5 份独立历史，每份 100 题）**（回执目录 `eventqa-500-win300-600-d8fc90b-kClx0J7z`），经 `$B/venv/bin/python` `replay_screen_grades.py` 独立复判全部 **1,000/1,000** 项一致（`exit=0`）：

- **主成绩**：共同有效 **500/500** 题。局部窗口扩展版取得 **414/500（82.80%）**，**首次反超同批原生 BM25 基础线 410/500（82.00%）**（**+0.80 个百分点**，50 胜、404 平、46 负，`p=0.7596`），显著超越上一版无扩展 v2 **398/500（79.60%）**（**+3.20 个百分点**，35 胜、446 平、19 负，`p=0.0402`），高度显著超越同题序冻结官方基线 **375/500（75.00%）**（**+7.80 个百分点**，**71 胜、397 平、32 负**，`p=0.0002`），并在 **5/5 份独立历史全胜旧版**（历史 0：82 vs 69、历史 1：85 vs 75、历史 2：81 vs 79、历史 3：83 vs 81、历史 4：83 vs 71）。
- **关键运行指标**：入模中位字符 **13,158.0**（较官方基线 36,131 仍缩减 63.6%）；在线召回 P50／P95／P99 为 **4,496.2 / 6,671.9 / 10,192.0 ms**。
- **原生与独立复判 SHA-256**：`candidate/eventqa-full.json` 为 `7792705a8f2d4c38ce05669979ce9c19505faaa56b6ceefaa4ab4fdf1294c9a0`，`candidate/independent-native.json` 为 `321f3ec6ca2a70dc2d07a9ad62ce887b14c9e9e8cac47545d36c91ec0e3c9e3a`。
- **跨面板结构门控消融（FactCon 262K 单跳）**：在 24 对无门控盲目扩展 `[-300, +600]` 跑完整 FactCon 262K 单跳 100 题（`factcon-sh262k-win300-600-d8fc90b-p8p8t3ym`，`exit=0`），得分由 94/100 骤降至 **52/100**（原因为 FactCon 候选单元是中位 56 字符的独立原子事实行，盲扩 900 字符会扫入大量无关冲突行）。五面板实机实测中位片段长度呈天然双峰分离：长连续叙事 EventQA 为 **256 字符（25/25 ≥150）**，而原子行／短对话 FactCon-32K（56）、FactCon-262K SH（56）、FactCon-262K MH（62）与 ReDial（65）均为 **0/25 ≥150**。据此在 `CrossEncoderPassageConfig` 新增 `expand_min_unit_chars = 150` 写入 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml)，仅对连续长段 prose 做授权区间邻域扩展、原子行零扩展零退化。

### ALFWorld 120 局单套统一候选 v2 分流修复结算（2026-12-25，120/120 独立重放核验）

在 24 上基于主仓提交 `d8fc90b`（`session_cohesion.compose` 通过 `passthrough` 隔离对话邻域与开场挤占轨迹）以单套配置 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 运行完整 120 局公开开发序列并完成 `replay_alfworld.py` 独立环境重放（回执目录 `alfworld-v2-passthrough-120-d8fc90b-iG86rtnL`，`exit=0`，120/120 有效、1,456/1,456 次工具回执核验一致）：

- **主成绩**：单套统一候选 v2 取得 **91/120（75.83%）**，显著优于同题序冻结官方基线 **75/120（62.50%）**（**+13.33 个百分点**，22 胜、92 平、6 负，`p=0.0037`），较此前 `66d5e24` 串接干扰版（86/120）回升 **+4.17 个百分点**（菜单外动作提议由 99 降至 81），并与同批原生 `SkillNudge + streamICL` **93/120（77.50%）**统计持平（8 胜、102 平、10 负，`p=0.8145`）。
- **时延与回执 SHA-256**：在线召回 P50/P95 为 **2,657.1 / 4,756.1 ms**；`run/alfworld.json` 为 `19d3c95e70e756dc5a8b54250292174d0ddd65b1efe2859d409c9ce48902a6be`，`run/independent-replay.json` 为 `120c1b88042cdf86686d848f20712b947e1b9fdd720e396d425b886cdbf0c180`。

### FactCon 262K 单跳终版单套配置 `81212de` 时序恢复结算（2026-12-25，99/100 共同有效）

在发现 `396d0cc` 将 `ordered_excerpts` 改为 `group_adjacent=true` 导致非相邻截断摘录失去时间先后序（FactCon 262K 降至 42/61）后，提交 `81212de` 在 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 中将 `session.compose(projected_sources_only=true)` 叠置于 `session.compose(group_adjacent=true)` 外层（截断摘录恢复时间序、完整原话保持紧邻成对），并在 24 上复用同轮次已核验原生 `agentmemory` 对照完成 FactCon 262K 单跳 100 题端到端实测与 `$B/venv/bin/python` `replay_screen_grades.py --reference-coverage` 独立复判（回执目录 `factcon-sh262k-v2-chrono-81212de-yN6IzC23`，`exit=0`，199/199 项复判一致）：

- **主成绩**：计划 100 题、1 题（第 59 题）因单次网关 `APITimeoutError` 无效、共同有效 **99/100** 题。终版单套配置 `81212de` 取得 **93/99（93.94%）**，与此前历史最佳 `8532980`（94/100，同 99 题同为 **93/99**）**逐题完全一致（0 胜、99 平、0 负）**；显著超越原生 `agentmemory` **69/99**（**+24.24 pp**，27 胜、69 平、3 负，`p=8.43e-6`）与同题官方共享重排基线 **19/99**（**+74.75 pp**，76 胜、21 平、2 负，`p=2.04e-20`）。
- **门控与覆盖核验**：`expand_min_unit_chars=150` 精准抑制原子事实行扩展，中位入模保持 **829.0 字符**，参考字面可见 **99/99（100.0%）**，在线召回 P50/P95 为 **1,919.9 / 3,468.4 ms**。回执 SHA-256：`candidate/factcon-sh262k.json` 为 `d3efc05b86c26640662b782c56aeed2d11030d289635f60e2a2307713b7b3a5c`，`candidate/independent-native.json` 为 `425b3fbd9b2745e1decb3ead5f2803a3e20addaaed4c36377a0bb048f51ddeaa`。

### DBBench 151 与 OSBench 150 终版单套配置独立容器重放结算（2026-12-25，各 100% 有效）

在 `d8fc90b`（`session_cohesion.passthrough`）与 `81212de`（`projected_sources_only=true` + `expand_min_unit_chars=150`）收齐后，在 24 上完成交互两项 ≥150 题公开开发序列的独立容器重放核验：

- **DBBench 151 题（`dbbench-v2-passthrough-151-396d0cc-ddrihNNq`，严格 MySQL 8.0.36 `replay_dbbench.py` 退出 0，302/302 臂、1,232/1,232 次动作、918/918 条执行回执全部一致）**：单套配置取得 **112/151（74.17%）**，领先同批原生 `SkillNudge + streamICL` **110/151（72.85%，+1.32 个百分点，7 胜、139 平、5 负，`p=0.7744`）**，并与同题序冻结官方 `qwen38-27b@1.0.0` 基线 **112/151** 持平（7 胜、137 平、7 负，`p=1.000`，零退化；因与官方基线持平不计入迭代效果对比表）。在线召回 P50/P95 为 **2,113.6 / 2,836.2 ms**；`run/db.json` SHA-256 为 `7c66ed20b67e99069dcd5f08d0ff8eb336bb00410ff0b4e9f3af61ced617551d`，`run/independent-replay.json` 为 `151debf714ac98eeb12267cb5756362f12f82580ab35a2528650ff08557472c6`。
- **OSBench 150 题（`osbench-v2-final-150-81212de-HgvG6w4t`，独立 Docker 容器 `replay_os_interaction.py` 退出 0，300/300 臂、1,225/1,225 次动作全部核验一致）**：终版单套配置取得 **132/150（88.00%）**，领先同批原生 `SkillNudge + streamICL` **130/150（86.67%，+1.33 个百分点，4 胜、144 平、2 负，`p=0.6875`）**，并与同题序冻结官方基线 **132/150** 持平（1 胜、148 平、1 负，`p=1.000`，零退化）。在线召回 P50/P95 为 **2,084.3 / 2,681.0 ms**；`run/os.json` SHA-256 为 `c25697dbcd7f2ae5075f2c263a5dc74acbc300a1e09667fb1f82d4687fe396b8`，`run/independent-replay.json` 为 `5ac494bfdbfe1e63d7310a467c14620ba32ded0108450ca19d0b17e10b25a4f3`。

### PersonaMem-v2 102 位独立用户同批直面 `MemOS OSS` 结算（2026-12-26，102/102 共同有效）

在 24 上基于主仓提交 `3008c96`，在核验全部 102 位独立用户的原基线交付与归档 `memos-oss` 逐字上下文摘要后，于同一原生 Qwen 27B 问答批次中按随机臂序直面配对单套统一候选 v2 终版对话组合与 `MemOS OSS`（回执目录 `persona-102-v2-vs-memos-samebatch-3008c96-7xEqFMLH`，`exit=0`）：

- **主成绩**：计划 **102** 位独立用户、共同有效 **102/102**（0 无效）。单套统一候选 v2 取得 **63/102（61.76%）**，在同批直面对比中严格超越原生 `MemOS OSS` **60/102（58.82%）**（**+2.94 个百分点**，**11 胜、83 平、8 负**，`p=0.6476`，95% 自助区间 `[-5.88, +10.78]` pp），较此前 57/102 持平局实现项目口径 SOTA 净胜。
- **回执 SHA-256**：`run/answers.json` 为 `37506e74292145b9d58a5677d589554e0e61a20557aabe8cc190294f7bbb0ec9`。

### LoCoMo 330 题（2 份完整历史）同批直面 `Counterparts Conan` 结算（2026-12-26，315/330 共同有效）

在 24 上基于主仓提交 `33bfad0`（`score_counterparts.py --composer-config`），对冻结全量开发归档 `locomo-unified-full-public-K174p0HC` 中 `conv-26`（152 题）与 `conv-43`（178 题）共 330 题应用与 [advanced_unified_v2.toml](../examples/advanced_unified_v2.toml) 逐项一致的终版对话组装链，同批直面共用 Qwen 27B 与 Conan 1,792 维向量的原生强对手 `Counterparts Conan`，并经关闭密钥后的 `--audit-only` 独立复核通过（回执目录 `locomo-v2-vs-counterparts-330-33bfad0-JnNaoyGR`，`exit=0`，648 次问答交互全部复核一致）：

- **主成绩**：计划 **330** 题、检索排除 **1** 题（`conv-43:128`）、尝试评分 **329** 题、评分无效 **14** 题、共同有效 **315/330** 对。单套统一候选 v2 取得 **274/315（86.98%）**，严格超越同批强对手 `Counterparts Conan` **267/315（84.76%）**（**+2.22 个百分点**，**22 胜、278 平、15 负**，`p=0.3240`，组级 95% 自助区间 **`[+0.58, +4.20]` pp**，两份完整历史双双净胜：`conv-26` **130/143 对 124/143**、`conv-43` **144/172 对 143/172**）。
- **时延与回执 SHA-256**：候选在线召回 P50/P95/P99 为 **932.5 / 1,593.4 / 1,914.1 ms**（`Counterparts Conan` 为 274 / 506 / 638 ms）；`run/native.json` 为 `af5c297dc404228dad1a33fddf19798c5a84b5801fe728e5008ec4b547908b24`，`run/verification.json` 为 `eaabc714c7f39c503554ce4da699952952ddc3ecc9fa93997d0a2300fbb6ee4a`。

### LongMemEval-S 120 份独立历史同批直面 `MemOS OSS` 结算（2026-12-26，116/120 共同有效）

在 24 上基于主仓提交 `3b46c1b`（`replay_dialogue_composition.py --memos-retrieval`），核验全部 23 段冻结 `retrieval.json`（覆盖 117/120 份独立历史，另 3 份为原 16–25 段 `QdrantNotReady` 排除）的协议与 `context_sha256` 后，于同一原生 Qwen 27B 问答批次中将单套统一候选 v2 终版对话组装链与原生 `MemOS OSS` 按随机臂序直面配对，并经关闭密钥后的 `--audit-native` 独立复核通过（回执目录 `longmem-117-v2-vs-memos-samebatch-3b46c1b-XV2PVLI1`，`exit=0`，233/233 次问答交互复核一致）：

- **主成绩**：计划 **120** 份独立历史、检索排除 **3** 份、尝试评分 **117** 份、评分无效 **1** 份（`memos-oss:answer:EmptyLengthLimitError`）、共同有效 **116/120** 对。单套统一候选 v2 取得 **105/116（90.52%）**，显著超越同批新鲜重答的原生 `MemOS OSS` **89/116（76.72%）**（**+13.79 个百分点**，**19 胜、94 平、3 负**，双侧精确 McNemar **`p=0.000855`**，95% 组级自助区间 **`[+6.90, +21.55]` pp**，全 120 题缺失配对最坏／最好界限 **`[+10.00, +16.67]` pp**）。
- **全 6 类题型分项（6/6 题型全胜或全平，零落后类）**：`single-session-assistant` **18/18 对 9/18（9 胜 0 负）**、`multi-session` **20/25 对 17/25（4 胜 1 负）**、`temporal-reasoning` **27/30 对 25/30（3 胜 1 负）**、`knowledge-update` **18/20 对 17/20（2 胜 1 负）**、`single-session-preference` **9/10 对 8/10（1 胜 0 负）**、`single-session-user` **13/13 对 13/13（0 胜 0 负）**。
- **回执 SHA-256**：`native.json` 为 `4df899bf93aec2aa4d59c0f43bc5cd73182d929bb7da0e6207834de687720b82`，`audit-replay.json` 为 `cd5c66c6fb4d7881be52481582230c34f38157ef2ac2bca169ed780a09940aea`。

### `qwen38-27b@2.0.0` 内置预设零 TOML 首测：FactCon 32K 单跳（2026-12-26，100/100 共同有效）

在 `83483c0` 将跨基准零退化的单套统一配置正式晋升为 Python SDK 官方内置预设 `qwen38-27b@2.0.0` 后，在 24 上直接通过 `--candidate-preset qwen38-27b@2.0.0`（零外置 `--candidate-config`，`examples.evaluation_candidate:advanced_with_shared_reranker`）运行 FactCon 32K 单跳全 100 题，并通过 `$B/venv/bin/python` `replay_screen_grades.py --reference-coverage` 独立复判（回执目录 `factcon-sh32k-qwen200-preset-83483c0-YLW6ulGi`，`exit=0`，200/200 项复判一致）：

- **主成绩**：共同有效 **100/100**（0 无效）。官方内置 `qwen38-27b@2.0.0`（装配 `settings_sha256` 为 `a3295bbdc77e114123468ceccd74055b8c341fe3f9eb9b179326d742a5449f73`）精确复现 **94/100（94.00%）**，显著超越原生 `agentmemory` **83/100（+11.00 pp，14 胜、83 平、3 负，`p=0.0127`）** 与旧版 `qwen38-27b@1.0.0` **38/100（+56.00 pp，57 胜、42 平、1 负，`p=4.09e-16`）**。
- **覆盖与时延**：中位入模 **1,019.5 字符**，参考字面可见 **99/100**，在线召回 P50/P95 为 **573.4 / 845.4 ms**。回执 SHA-256：`candidate/factcon-sh32k.json` 为 `b56a482c3885167c1656c252ec5e9016b58eb26c2c1fc38019c88b75f4d109d5`，`candidate/independent-native.json` 为 `45f97e7334d68074d14e47486ad81ebefa2a390589c406b8aaa5b5bdc8ddc971`。

### `qwen38-27b@2.0.0` 内置预设零 TOML 首测：ALFWorld 120 与 EventQA 500（2026-12-27）

在 24 上直接通过 `--candidate-preset qwen38-27b@2.0.0`（零外置 TOML，`settings_sha256` `a3295bbdc77e1141...`）完成 ALFWorld 120 与 EventQA 500 两项原生端到端实测与独立复判/重放：

- **ALFWorld 120 局（`alfworld-120-qwen200-preset-83483c0-eCJrKiQl`，`replay_alfworld.py` 退出 0，120/120 局、1,436/1,436 条执行回执与 92 条 `example` 形成记录全部核验一致）**：内置预设 `qwen38-27b@2.0.0` 取得 **92/120（76.67%）**，显著优于 `qwen38-27b@1.0.0` 基线 **75/120（+14.17 pp，21 胜、95 平、4 负，`p=0.00091`）**；本批同跑原生 `SkillNudge + streamICL` 波动升至 **100/120（83.33%）**，候选暂落后 **−6.67 pp**（2 胜、108 平、10 负，`p=0.0386`）。在线召回 P50/P95 为 **2,258.5 / 3,538.5 ms**；`run/alfworld.json` SHA-256 为 `fa2190f61fff67866aa2f5bc3c1b8d5ca06b06ee465a3c7acdab9f84cd7eeb42`，`run/independent-replay.json` 为 `463bb871dc68b0e289c4e72447fba40fcf01c50a841201534840121b55056a79`。
- **EventQA 500 题 / 5 份独立历史（`eventqa-500-qwen200-preset-83483c0-y5YaYbe4`，`replay_screen_grades.py` 退出 0，1,000/1,000 项复判一致）**：内置预设 `qwen38-27b@2.0.0` 取得 **403/500（80.60%）**，显著优于 `qwen38-27b@1.0.0` **375/500（+5.60 pp，64 胜、400 平、36 负，`p=0.0066`，5/5 本独立历史全胜）**，对同批原生 BM25 **412/500（82.40%）** 差 **−1.80 pp**（44 胜 53 负，`p=0.4168`）。在线召回 P50/P95 为 **4,078.5 / 5,293.9 ms**；`candidate/eventqa-full.json` SHA-256 为 `d82c42baf5a17ba0f81e00f409a99ca995f919a838460ee7c1fccb48f447d7dc`，`candidate/independent-native.json` 为 `81ef92cdf86a0a9edfa9f014d97ca3eea5d72b4c77ed04f8bec6f7d4c825a97f`。
- **粒度门控诊断与 `qwen38-27b@2.0.1` 通用改进（提交 `b969e9c`）**：逐历史核查发现，EventQA 5 本小说中有 2 本（`dd607ab7`、`b783c42e`）含大量短对白行，未扩展单元中位数仅 127.5 / 75.0 字符，导致 `median >= 150` 将其局部扩展关闭（中位入模仅 2,094 / 2,430 字符，共少拿 9 题），而同 2 本书的上四分位 `p75` 仍达 **201 / 154 字符**；相比之下，FactCon 32K、FactCon 262K SH/MH、ReDial 200 的上四分位 `p75` 仅 **61–66 字符（最高 133）**。因此 `qwen38-27b@2.0.1` 将 `CrossEncoderPassageFilter` 门控改为上四分位 `p75 >= 140`，对原子事实/短对话仍保持 0% 误扩展，同时让全部 5/5 本叙事长文正常触发 `[-300, +600]` 局部扩展。

### `qwen38-27b@2.0.1` 内置预设零 TOML 首测：FactCon 262K 单跳（2026-12-27，100/100 共同有效）

在 24 上直接通过 `--candidate-preset qwen38-27b@2.0.1`（零外置 TOML，`p75 >= 140`，`settings_sha256` `a7d452da26affd49...`）运行 FactCon 262K 单跳全 100 题，并通过 `$B/venv/bin/python` `replay_screen_grades.py --reference-coverage` 独立复判（回执目录 `factcon-sh262k-qwen201-preset-46e36d1-gz4rz6kD`，`exit=0`，200/200 项复判一致）：

- **主成绩**：共同有效 **100/100**（0 无效）。官方内置 `qwen38-27b@2.0.1` 取得 **94/100（94.00%）**，显著超越原生 `agentmemory` **69/100（+25.00 pp，28 胜、69 平、3 负，`p=4.65e-6`）** 与旧版 `qwen38-27b@1.0.0` **19/100（+75.00 pp，77 胜、21 平、2 负，`p=1.05e-20`）**。
- **零误扩展与覆盖核验**：中位入模 **829.0 字符**（对 262K 原子事实行 0% 误扩展），参考字面可见 **100/100（100.0%）**，在线召回 P50/P95 为 **2,109.9 / 3,321.0 ms**。回执 SHA-256：`candidate/factcon-sh262k.json` 为 `ee2bca2bd71117d26a57a6c882dfd7504a3af21bcdbd6471ca0549aefa7e8e0d`，`candidate/independent-native.json` 为 `d0f5664b245420017f232eccbca0646f0feae642412c2664e92dd6402c9c6eec`。

### `qwen38-27b@2.0.1` 内置预设零 TOML 结算：EventQA 500（2026-12-27，500/500，全历史零落后 BM25）

在 24 上直接通过 `--candidate-preset qwen38-27b@2.0.1`（零外置 TOML，`p75 >= 140`，`settings_sha256` `a7d452da26affd49...`）运行 EventQA Full 完整 500 题（5 份独立长篇历史），经 `$B/venv/bin/python` `replay_screen_grades.py` 独立复判全部 **1,000/1,000** 项一致（回执目录 `eventqa-500-qwen201-preset-46e36d1-gtyxLoLh`，`exit=0`）：

- **主成绩**：共同有效 **500/500**（0 无效）。官方内置 `qwen38-27b@2.0.1` 刷新全池最高分 **416/500（83.20%）**，显著超越 `qwen38-27b@1.0.0` **375/500（+8.20 pp，73 胜、395 平、32 负，`p=7.81e-5`，5/5 本全胜）** 与 `2.0.0`（403/500，+2.60 pp），并严格超越同批新鲜重跑的原生 BM25 **412/500（82.40%，+0.80 pp，51 胜、402 平、47 负，`p=0.7620`）**。
- **全部 5 本独立历史分项（5/5 正常扩展、对 BM25 3 胜 2 平 0 负）**：`dd607ab7b24b` **81 vs 79 BM25 vs 69 旧版**（12,798 字符）、`b783c42e93ad` **83 vs 82 vs 75**（12,739 字符）、`4a190b7aec81` **85 vs 85 vs 79**（13,366 字符）、`74109788618f` **85 vs 85 vs 81**（12,940 字符）、`6d16dca33a0c` **82 vs 81 vs 71**（13,960 字符）。
- **时延与回执 SHA-256**：中位入模 **13,153.0 字符**（较 `1.0.0` 36,131 字符压减 63.6%），在线召回 P50/P95 为 **3,791.8 / 5,979.5 ms**；`candidate/eventqa-full.json` 为 `9d0cce62425710445af09fa20f2821eddee1fc2fecc9a57eb7c8e61fd76303b1`，`candidate/independent-native.json` 为 `fda4e2645665c6d2da0ceae38abf4f5d6050eba48f68013bcea72b166cfb4d3f`。

### MemoryArena Shopping 统一候选 v2 与原生 MAGE 共同评分器复算（2026-12-27，3 组含真实成交价 18 步）

在提交 `7a12cb4` 对齐主仓迁移后的适配器文件哈希比对规则后，在 24 上以官方 [audit_mage_webshop.py](audit_mage_webshop.py) 将已结算的 20 组统一候选 v2（`shopping-v2-20grp-0a09dc9-JPOuIZv6/run/shopping.json`）与全部 3 组具备真实结账价回执（`checkout-prices.jsonl`）的原生 MAGE 运行（组 `60`、`6`、`148`，共 18 步）置于同一共享商品目录、同一 `compute_reward` 与同一 Qwen `AttributeJudge` 下重算（回执目录 `shopping-v2-vs-mage-common-7a12cb4-lRyrshyj`，3/3 组 `valid=true`；注意属跨批次独立原生运行在共同官方评分器下复算，非同批并跑）：

- **汇总成绩**：统一候选 v2 均值 **PS = 36.50%**，高于原生 MAGE **PS = 28.70%**（**+7.80 个百分点**，步骤胜平负 **10 胜、3 平、5 负**；组级 2 胜 1 负）。
- **逐组明细与 SHA-256**：组 `148` **42.56% 对 9.72%**（5 胜 1 平 0 负，`2027e04d...`）、组 `6` **41.11% 对 25.00%**（3 胜 1 平 2 负，`b77b6229...`）、组 `60` **25.83% 对 51.39%**（2 胜 1 平 3 负，`e38cc327...`）。

### MemoryArena Travel 20 分片开发池 `qwen38-27b@2.0.1` 直面 Hy-Memory 结算（2026-12-27，5/20 组 38 人共同有效）

在提交 `4e6b082` 支持先冻结全 20 组开发池（145 位旅行者，21 组留出继续封存）再逐组分片故障隔离后，于 24 上执行全部 20 个分片（回执 `travel-20shards-qwen201-vs-hymemory-4e6b082-5hogSyRS`，`progress.json` SHA-256 `0e4a8c7949f755e0b2aae2a2aa2a8de6ffb75ecf5150424a21918a5b498bd966`），每分片启动全新独立状态原生 `Hy-Memory` worker 并与官方内置预设 **`qwen38-27b@2.0.1`**（零外置 TOML，`settings_sha256` `a7d452da26af...`）共享网关、准入、Conan 与 alime 并行执行：

- **共同有效配对（5/20 组、38 位旅行者：组 `137`、`244`、`145`、`1`、`108`；因 `<100` 对门槛严格单列）**：
  - 官方内置 **`qwen38-27b@2.0.1`**：均值 **PS = 29.17%**（逐人通过 **11/38 = 28.95%**）、**SPS = 87.21%**、**SR = 0.00%**；在线召回 P50 / P95 为 **310.9 / 1,138.3 ms**；
  - 同批原生 **`Hy-Memory`**：均值 **PS = 0.00%**（逐人通过 **0/38 = 0.00%**）、**SPS = 82.71%**、**SR = 0.00%**；
  - **配对差值**：**PS +29.17 pp**、**SPS +4.50 pp**、逐人 **11 胜、27 平、0 负**（双侧精确 McNemar **`p=0.000977`**），5 个有效组逐组明细为：组 `137`（8 人，SPS 91.25% vs 87.50%，PS 0% vs 0%，`c3a4a8562bbb`）、组 `244`（6 人，SPS 83.33% vs 66.67%，PS 33.33% vs 0%，2 胜 0 负，`122cb8b29497`）、组 `145`（8 人，SPS 89.58% vs 95.83%，PS 25.00% vs 0%，2 胜 0 负，`6d0a8dafa459`）、组 `1`（8 人，SPS 100.00% vs 66.67%，PS 62.50% vs 0%，5 胜 0 负，`628e8b472623`）、组 `108`（8 人，SPS 71.88% vs 96.88%，PS 25.00% vs 0%，2 胜 0 负，`cef12d2a3fb1`）。
- **双臂完整率与单臂全量官方评分（与共同有效配对严格分列）**：
  - 15 个无效分片中，12 个因 `finish_reason=length`（Qwen 32K 思考链耗尽）、3 个因空 `stop` 中止；按臂拆解为 **仅 `Hy-Memory` 失败 11 组**、**仅 BestMemory 失败 1 组**、**双臂均未完结 3 组**。
  - 经上游 `official_eval.evaluate` 独立评分，**`qwen38-27b@2.0.1` 单臂完整跑完 16/20 组（117 位旅行者）**，得 **PS = 23/117（19.66%）**、**SPS = 86.61%**、**SR = 0/16（0.00%）**；同批 **`Hy-Memory` 仅跑完 6/20 组（44 位旅行者）**，得 **PS = 0/44（0.00%）**、**SPS = 83.28%**、**SR = 0/6（0.00%）**。

### ALFWorld 120 局周期跨轨迹技能归纳（含 `failure_audit`）结算（2026-12-28，120/120 独立重放核验）

在提交 `10dc6f5` / `c5e531e` 新增零领域硬编码的 `WindowedActionSkillProcessor`（`action.skill_window.processor`，每 5 局消费成败轨迹、先输出 `failure_audit` 反证检验再更新 ≤3 条带完整血缘与撤回语义的技能槽位）与 `ActiveSkillRetriever`（`action.skills.active`）并在 `ActionExampleComposer` 增加默认关闭的 `max_skills` 选项后，于 24 上以 [advanced_v2_windowed_skills.toml](../examples/configs/advanced_v2_windowed_skills.toml) 完成完整 120 局公开开发序列同批配对（回执 `alfworld-120-wskills-v3-c5e531e-9z2IY4xi`，`alfworld.json` SHA-256 `adee0159b6e7d105dbd3ff97a58af784d2c7156965d59439cc1274058017d470`），并经 `replay_alfworld.py` 完成全 120 对原生环境独立重放（`valid=120/120`，`independent-replay.json` SHA-256 `dd4b256df4e1680db19c05b48de452980854ba95a4d48f589a229adacae0f610`）：

- **主成绩**：刷新统一配置在 ALFWorld 120 局最高分 **96/120（80.00%）**，高度显著超越 `qwen38-27b@1.0.0` **75/120（+17.50 pp，23 胜、95 平、2 负，`p=1.94e-5`）**，优于无周期技能的 `qwen38-27b@2.0.0` **92/120（+3.33 pp，6 胜、112 平、2 负，`p=0.2891`）**；落后本批波动偏高的同跑原生 **`SkillNudge + streamICL` 103/120（85.83%，−5.83 pp，1 胜、111 平、8 负，`p=0.0391`）**。
- **运行与归因指标**：全 120 局在线召回 P50/P95/P99 为 **2,233.0 / 2,644.9 / 2,799.7 ms**，技能层稳定交付 **115/120** 局（`example` 119 局、`source` 118 局、`skill` 115 局），对无 `action_trace` 的对话/长文档基准零触发、零开销。剩余 8 道负题分析显示，候选首轮入模中位数仍高达 **44,522 字符**（对照 `SkillNudge` 仅 **16,660 字符**），约 39K 字符的原始轨迹背景淹没了前置的 ~2.7K 通用技能（其中多题技能正文已包含正确规则却被尾部原始噪声稀释），下一步测试在**技能与示例同时交付时**适度收紧冗余原始背景预算。

### TypeScript 引擎（Node 24）首项 100 题全史新高结算：FactCon 262K 单跳（2026-12-28，95/100）

自 2026-12-28 全面切换为 TypeScript 引擎（Node v24.11.0 + `node:sqlite`，`--candidate-runtime ts`）主导研发与评测后，经连续三轮真实 24 基准定位与修复（`96ee068` 展示兼容、`bdfbaca` 审计钩子与 `SQLiteVectorIndex` `Float32Array` 缓存 + `pickDiverse` 分支限界、`bba7b8c` 多跳桥接/配额/多样性对齐、`9ede6f6` `PASSAGE_BOUNDARY_RE` 多字母缩略词句界保护及 `memory.node.sqlite3` 独立复判支持），于 24 上完成零外置 TOML `--candidate-runtime ts --candidate-preset qwen38-27b@2.0.1` 全量 100 题实测并通过 `replay_screen_grades.py --reference-coverage` 独立复判（回执 `ts-factcon-sh262k-qwen201-v3-9ede6f6-BMPxbyjw`，`exit=0`）：

- **主成绩（刷新 262K 单跳全史最高分）**：TypeScript 引擎取得 **95/100（95.00%）**，超越 Python 历史峰值 **94/100（+1.00 pp）** 与旧版 `1.0.0` **19/100（+76.00 pp）**，高度显著领先同环境原生 **`agentmemory` 69/100（69.00%）** **+26.00 个百分点**（**28 胜、70 平、2 负**，双侧精确 McNemar **`p=8.68e-7`**）。
- **性能与精确度**：**100/100** 参考字面可见、**0 弃权**（中位 **829.0 字符**，最大 1,108 字符，10-token 输出截断仅 1 题）；在线召回时延 **P50 / P95 / P99 = 1,413.5 / 1,630.9 / 2,079.4 ms**，较 Python 同配置（2,313.6 / 2,918.9 / 4,731.4 ms）**P50 提速 38.9%、P99 提速 56.0%**。
- **回执 SHA-256**：`candidate/factcon-sh262k.json` 为 `17adfede67ffd2d1e76ceeff0923c8af143931eb8293551df26a7f047bee5f76`，`candidate/independent-native.json` 为 `6737af584ff3385bf371bf758b582f807a86f87508a9f362c74d5dbe0d402879`，TS 装配指纹 `f317fc65576ac8bb...`。

### TypeScript EventQA 500 开发池结算（2026-12-28）

在 24 上以提交 `7e51c63` 运行 Node v24.11.0 的内置 `qwen38-27b@2.0.1`，沿用原生答题提示词和 SubEM 判分。开发池包含 5 份独立历史，每份 100 题。本批回执为 `ts-eventqa-500-qwen201-7e51c63-zVcPvVuD`，候选实际装配指纹为 `af2ac5d137b3d7323b099502e5c276fbd9164addd02be7d38b15d9ae9bec09a5`。

| 指标 | 共同有效 / 计划 | BestMemory TS | 同批 BM25 | 差值 | 逐题胜 / 平 / 负 | 按历史胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原生 SubEM | 500 / 500 | 415/500（83.0%） | 414/500（82.8%） | +0.2 个百分点 | 48 / 405 / 47 | 2 / 1 / 2 |

- Python 同名预设历史批次为 416/500，对照 BM25 为 412/500。外部记忆系统的同批对照待补。
- 在线召回 P50 / P95 / P99 为 3,349.37 / 4,564.58 / 5,413.01 ms。独立复判覆盖两臂 1,000/1,000 项。
- 原生回执 `candidate/eventqa-full.json` SHA-256 为 `664d68e99a71d32523f83b1db1c4038ec009d460498b1e98d19b506685f8a1ca`，独立复判 `candidate/independent-native.json` 为 `54c061dee01aab5ad760cfd42bcc78cd6530bfef1947b8ec732bc952dd26296d`。

#### EventQA 首批原生 MemOS 配对

24 从原来冻结的三题 `l2-3` 冒烟中固定最先落盘的两条原生 MemOS OSS 检索。两题来自不同公开开发历史。候选使用上述 TypeScript `qwen38-27b@2.0.1`（`7e51c63`）已归档的入模正文，从 SQLite 版本重新读取全部已交付证据，逐字核对原文和官方请求。MemOS OSS 保留真实出站查询、存储及共享辅助收件。两臂重新在同一 Qwen 网关用原生作答模板、40 token 上限及 SubEM 评分。

**2/2** 对共同有效，两臂均为 **2/2**，逐题 **0 胜、2 平、0 负**。独立复核复算全部 **4** 份原生答题与判分。原冒烟后来完成全部三题，见下文。

回执目录 `ts-eventqa-native-memos-archive-prefix.WyoXBPsT`。检索快照 `retrieval.json` SHA-256 为 `e3ca1580e773f4ad0375c892f9340d65996415408fe43db03c3ae71fab4f7fef`，原生回执 `native.json` 为 `576a7af8abf2864f81873f7a4f3b6bf885479982df0bd01d734f73105bded553`，独立复核 `verified.json` 为 `592cd4fcc38df64ecf38823346fd66c507e3cbb980eb3244cb399f8b9a73b5e8`。

原冻结 `l2-3` 冒烟已在三份公开开发历史上完成。TypeScript `qwen38-27b@2.0.1`（`318cc31`）与同批原生 MemOS OSS 均为 **2/3**，逐题同分。两侧共用 **160** 条检索上限、**48,000** 字符预算及 **40** token 作答上限。独立进程从原生检索回执和候选交付正文重建请求，核对 **3** 份候选入模正文和双方 **6** 个原生 SubEM 判分。这三题与前一阶段的两题来自同一冻结冒烟题单。

事后按官方规范化规则检查字面覆盖，三题的参考字面均在原生题面中出现，在原始分块和双方的实际交付中均无字面命中。候选入模 **10,571–13,901** 字符，MemOS OSS 入模 **47,937–47,991** 字符。这个小样中的字面命中无法评价检索，保留原生判分。诊断 `ts-eventqa-native-smoke-audit.FTbAUl3s/literal-diagnosis.json` SHA-256 为 `50c71505f3413dfed7039c77b13ced906872cb7acd30b4ef2f09bd720226ee1d`。

`ts-mab-native-memos-318cc31-qf0r5XZs/eventqa-full-smoke.json` 的 SHA-256 为 `17132c4425dd4bd3cdcfe92eac00f08de963c3ea404afd884baa337d783773fc`，同目录下 `eventqa-full-smoke.memos/retrieval.json` 为 `5460d8e24602e439400325f5ff7d6bf40951f00b79715c2308e292c6819b74e8`。独立复判 `ts-eventqa-native-smoke-audit.FTbAUl3s/verified.json` 为 `1f532242c60d164cacaf9410235627998d61e9e31bf8613268306227ffbcde63`。

500 题开发池的原生 MemOS OSS 取证已完成首份完整历史的 **100** 条检索。配对使用 TypeScript `7e51c63` 的 500 题开发池候选归档和评估器 `4d08303`。预检逐字核对首份历史的 **100/100** 份入模正文及原生请求，沿用 W53 冻结题序、原生模板、**40** token 上限和 SubEM。首份历史进入原生双臂作答，另四份继续按原计划取证。

回执目录 `ts-eventqa-native-memos-archive-dev-prefix-fixed.zcan3NBB` 的 `plan.json` SHA-256 为 `3fe408b9d1e0d7cc3a23bfb6581a67405dea9cdd3b212808343c0149468235be`，检索快照 `retrieval.json` 为 `c98dfca2ab86cc85dbdecd6bea790832a31d511e83c5518169c186ad030965c6`。

24 已启动后续四份历史的顺序队列。队列沿用原候选归档和原生检索 worker，在首份历史完成复判后，对后续每份历史的 **100** 条检索固定快照，验证原题序和入模正文后作答、复判。队列的离线预检逐字复现首份历史的原始 `plan.json`。队列 `ts-eventqa-native-memos-frozen-history-queue.jW0uSMoM/plan.json` 的 SHA-256 为 `1c50707f4b139dd5b65cf7aa147e7a7cd43ade3a5035dfbfc6a01eb1b103924f`。

同一首份历史的前 **8/100** 对已经评分并通过独立复判，前 **6** 对与上次快照逐条一致。复核按整个 **500** 题题单算双臂先行顺序，保留首份历史的 **100** 题原检索与评分计划，复算已落盘配对的 **16** 份原生判分。**8/8** 对共同有效，TypeScript **7/8（87.50%）**，原生 MemOS OSS **8/8（100%）**，差 **−12.50** 个百分点（0 胜、7 平、1 负）。复判 `ts-eventqa-native-completed-prefix-verified.j8eBIDf0/verified.json` 的 SHA-256 为 `a409956581a588cac253a44f222bc0df24afa1dc77bbde1798ba2021601286d9`。

扩展到首份历史 **12/100** 题后，前 **8** 对原始回执保持逐条相同，全部 **24** 份原生判分已复算。**12/12** 对共同有效，TypeScript **11/12（91.67%）**，原生 MemOS OSS **10/12（83.33%）**，按未舍入分数相差 **+8.33** 个百分点（2 胜、9 平、1 负）。复核 `ts-eventqa-native-completed-prefix-expanded.9ByZm4Xl/verified.json` 的 SHA-256 为 `39251af5d9a2f341abce352005df74e82754441f541a8b86d16d2ee3655708e8`。首份历史其余题及后四份历史继续按原计划执行。

首份历史继续复判至 **17/100** 题，前 **12** 对回执逐条相同，复算双方 **34** 份原生判分。**17/17** 对共同有效，TypeScript **16/17（94.12%）**，原生 MemOS OSS **13/17（76.47%）**，差 **+17.65** 个百分点（4 胜、12 平、1 负）。回执 `ts-eventqa-native-completed-prefix-expanded.YOP0Ln8V/verified.json` 的 SHA-256 为 `082e08fedec61027e029daec73cf929ba471c28b1ea0002e0c713ed0342df6b3`。

同一首份历史已复判 **24/100** 题，前 **17** 对原始回执保持逐条一致。双方 **48** 份原生 SubEM 判分全部复算。**24/24** 对共同有效，TypeScript **22/24（91.67%）**，同批原生 MemOS OSS **19/24（79.17%）**，相差 **+12.50** 个百分点（5 胜、17 平、2 负）。复核 `ts-eventqa-native-completed-prefix-expanded.XB8AdsEN/verified.json` 的 SHA-256 为 `0ef0ce23f7e0412d743d26c295f4e3a57c86e9c2228adc5c7d62e30120511f48`。

首份历史继续复判至 **40/100** 题，前 **24** 对原始记录逐条一致。双方 **80** 份原生 SubEM 判分已复算。**40/40** 对共同有效，TypeScript **35/40（87.50%）**，同批原生 MemOS OSS **32/40（80.00%）**，相差 **+7.50** 个百分点（7 胜、29 平、4 负）。独立复核 `ts-eventqa-native-completed-prefix-expanded.g4VKGUiK/verified.json` 的 SHA-256 为 `f24969ebb27515ec16e5ea78c3ea9a8fdc72abeb2f8671913c3165f619b67efe`。

MemoryAgentBench 的 `--completed-prefix` 复判保留原评分窗口并验证整个窗口的冻结检索收件，仅对连续落盘的配对重新计分。24 上还将 InfBench 第 **7–8** 题的两题窗口取第 **7** 题待复判，保留原偏移、原两题窗口、完整 **100** 题题单和原生检索快照。新入口复算双方两项原生判分，与原独立回执一致。复核 `ts-mab-native-completed-prefix-verified.yMpu3X6n/infbench-verified.json` 的 SHA-256 为 `7128b658112788cfca5c1ad46c02496fc5986ce6f436afe5fbf03870c53f8b4f`。

首份完整历史现已结算 **100/100** 题，占 500 题开发池的五分之一。前 **40** 对原始回执逐字一致，复算两臂全部 **200** 个原生判分。TypeScript `7e51c63` **80/100**，同批原生 MemOS OSS **82/100**，相差 **−2.00** 个百分点（11 胜、76 平、13 负）。原生配对回执 `ts-eventqa-native-memos-archive-dev-prefix-fixed.zcan3NBB/verified.json` 的 SHA-256 为 `b6661f88b2badf68c57da5fc652dc01d881f108fc7e962f6308ff71d24567c3c`。

在该完整配对上离线核验原候选装配与 **100** 个冻结请求。相同 TypeScript 入模请求的两轮作答 **99/100** 逐字一致，有一题由对变错，SubEM **81/100→80/100**。TypeScript 与 MemOS 的入模正文中位数分别为 **12,798** 和 **47,950** 字符。按原生规范化核对，参考字面 **100/100** 已出现在题面，**2/100** 也在原始历史分块出现。两侧实际交付命中参考字面为 **1/100 对 0/100**。这份历史没有可用于判断检索覆盖的历史独有参考字面。离线诊断 `ts-eventqa-native-reference-coverage.w2RQh5OO/diagnostic.json` 的 SHA-256 为 `ffcfd42cdb3cdf67d71e4a08abb06344d09835da45678cd27cd378e447d389b8`。

第二份历史按原 **500** 题顺序复判前 **92/100** 题（原题单第 **101–192** 题）。从 TypeScript `7e51c63` 冻结归档复原全窗 **100** 份候选请求，核对原生检索、题序和计划，复算已落盘的 **184** 项原生判分。**92/92** 对有效，原生 SubEM 为 **77/92（83.70%）**，同批原生 MemOS OSS 为 **74/92（80.43%）**，按未舍入分数相差 **+3.26** 个百分点（8 胜、79 平、5 负）。与首份历史已复判题合计为 **157/192 对 156/192**。独立复核 `ts-eventqa-second-history-prefix-audit.kzLnthTa/verified.json` 的 SHA-256 为 `c62bf54cdc779785775ec1ae5a900ed251137933d88f23df7685116975a6a830`，同目录 `snapshot.json` 为 `1cd1c13d1104b46c20a58d672b3b8931aede34310426662f4aa2a5fe9832c44e`。

第二份历史独立复判扩展至 **98/100** 题。冻结全窗计划、候选调用归档与原生检索已复核，前 **92** 对原始记录逐条一致。已复算双方 **196** 项原生判分，**98/98** 对共同有效。TypeScript SubEM 为 **82/98（83.67%）**，同批原生 MemOS OSS 为 **80/98（81.63%）**，相差 **+2.04** 个百分点（8 胜、84 平、6 负）。两份历史已复判部分合计双方各 **162/198**。回执 `ts-eventqa-second-history-extended-audit.2n9uysxi/verified.json` 的 SHA-256 为 `dd29f2bd52557ec77e56b3073caf74895bf916b74436cd5d80d2d5d5e2ff51f7`，对应 `prefix-check.json` 为 `d5cd2e769dbf459e7f128173793ce644922f500037827d47acfa0fbf8fd4070f`。

第二份历史的 **100/100** 题已全量结算并独立复判。前 **98** 对原始记录逐条一致，双方 **200** 项原生判分全部重算。TypeScript `7e51c63` **83/100**，同批原生 MemOS OSS **82/100**，差 **+1.00** 个百分点（8 胜、85 平、7 负）。与首份历史合计 **163/200 对 164/200**（**−0.50** 个百分点）。第三份历史等待同一原生工作进程完成冻结检索。原批次 `ts-eventqa-native-memos-frozen-history-queue.jW0uSMoM.history-01/verified.json` 的 SHA-256 为 `c2c04d3fa640e564674beeed9255b6d39d97a2433e233bd1039f8b445693fca6`。独立回执 `ts-eventqa-second-history-complete-audit.e_nltw_d/verified.json` 为 `eb6e7c67ba8ff32d10f357250c7a3f9b9b30266a92f4f31e4bfebd7ea14ad2c5`，原始快照逐字一致，判分汇总逐字段一致。

第二份历史进一步复核 **100/100** 份固定 TypeScript 请求。逐题与候选原档的入模正文、实际答案和判分相同，两轮均为 **83/100**。该份历史的两臂 **200** 次配对作答均正常 `stop`。TypeScript 与 MemOS OSS 入模正文中位数分别为 **12,739** 和 **47,949** 字符。按官方字面规范化，**100/100** 题的参考已在题面出现，原始历史和两臂实际入模正文均为 **0/100**。两份已结算历史都缺少历史独有参考字面，故这项覆盖不能区分检索效果。离线复核 `ts-eventqa-second-history-coverage._ooakggd/diagnostic.json` 的 SHA-256 为 `089bdc86c468ef10209a62b90b06b31f4192db4478910d40a80e70e8a80c4d4c`，无新增模型调用。

EventQA 的原生检索停在已验证的 **200/500** 条，第三份历史未写入检索回执。原工作进程存活，日志反复记录 Neo4j 本机连接被拒，独立核验确认原 Neo4j 容器已不在且端口无监听，原 Qdrant 仍在运行。前两份历史的所有检索与评分原件保持完整。

恢复使用相同的原生 MemOS OSS SDK、原镜像、辅助模型、工作进程契约以及冻结的 **500** 题顺序。第 3–5 份历史各使用独立存储，按顺序把已核验的结果追加至派生回执。首次隔离预检因冻结评估器不支持较新的前置检索参数而退出，未写入检索回执。修正后第三份历史已在 `ts-eventqa-storage-recovery-after200.9hwaxVqA` 开始原生检索。该目录 `plan.json` 的 SHA-256 为 `e0c70874db171a722ed4c51adec999858bdec8856f98c045a3d7d80033e128a6`，重新核验的 `history-02/worker-contract.json` 为 `43b4b3a326b77763ca4425a9dfc67f68d82d8af0100127b7a516016475ec9a7b`。独立评分控制器 `ts-eventqa-storage-score-after200.E4QWYBEl` 已通过原题序、候选归档及前两份历史的回执核验，等待第三份历史恢复。该目录 `plan.json` 为 `bb3e157c05d468e3e27f562ff824c8d41b2309ae39cdecbd9327ebbf787faef6`。

原工作进程后来发布了第三份历史的 **100** 条出站查询收件。冻结检查器核对题序、历史、主机与查询溯源，全部对齐。**100** 条检索的正文为空，各有一份嵌入收件，均无重排收件。严格原生预检将这 **100** 条全部归为 `unverified_model_receipt`，可计分条数为 **0/100**。原评分控制器在作答前退出，已结算的前 **200** 对保留。诊断 `ts-eventqa-original-third-retrieval-audit.CbcCcgeW/proof-v3.json` 的 SHA-256 为 `e225ea54e7817ef7874e97df8feb98cf4733a8e091a9140f424ca77c5845c686`。后续控制器先等前置评分进程退出，再按同一严格校验规则选取完整历史的原生检索，以原题序和原生提示评分。它已核对前两份成绩并排队。计划 `ts-eventqa-storage-score-strict.aX5uqQ1i/plan.json` 的 SHA-256 为 `ca05de03e2dcb4d0aacc33d254d315a4aae58bed54a1b07275e13871a81e23cb`。

隔离第三份历史在原生 MemOS 写入阶段触及本机 HTTP **1,800 秒**读取时限。回执锁定 **148** 条来源、**304** 条生成和 **798** 条辅助收件，写入阶段没有完成签章，**0/100** 条检索通过。失败复核 `ts-eventqa-storage-recovery-after200.9hwaxVqA/history-02/verified.json` SHA-256 为 `b6c3ed8b14247c152eb5906ab38643f1abda579a77a1faad95c1063cb9ed5eef`。已从原先复判的 **200** 条检索快照启动隔离补跑，只对 `/product/add` 将读取时限调至 **5,400 秒**。远端模拟传输核对写入、检索及存储探针各自的限制，原生 worker 契约通过逐字段核验。取证计划 `ts-eventqa-native-add-read-recovery.2Nx75T7g/plan.json` 为 `4fc9208a202f4d4f1f722a6d29eaf230e47ff1e52cb938901066ed301bb7525e`。新版评分控制器保留已结算的两份历史，并等待前置控制器退出和新检索通过严格核验。其计划 `ts-eventqa-native-add-score.yD8UofSy/plan.json` 为 `be525b9afe4c3fb6bcda667121e6d80ff058ae7492de77f9dfcf172d5faab9a1`。

该评分控制器在离线检索预检中退出。评分脚本按结果目录的父级定位生成闸门。增加隔离层后，算出的路径指纹与原生检索回执不符。重新从评估机的回执根目录定位原共享闸门，核对闸门指纹、候选归档、前 **200** 条检索及两份原评分回执后，`ts-eventqa-native-add-score-gate.LkRF532m` 通过离线预检。旧第三份历史依然是 **0/100** 条可用检索，控制器等候隔离取证完成。失败发生在评分开始前。修复后计划 `plan.json` SHA-256 为 `28dc9b9ae320f4a44b6f9a8918bfbde848edefebe8d07cffe02f24c10830cf5d`，第三份历史的离线预检回执 `check-02-a31b10da574e/reference-check.json` 为 `3a327e1721a07cf3e6fd33934f1e7603388a092bbe382a2b17f3a799cf3e5bc0`。

原生 EventQA 检索原队列已归档 **400** 行。前两份历史各有 **100/100** 条非空检索。第三、四份历史各有 **100** 条实际出站查询摘要，每条只有一次辅助收件，全部返回空检索正文。原生检索和复判分母按已核验历史结算。隔离恢复计划已覆盖偏移 **200、300、400**，沿用原题序。离线回执 `ts-eventqa-original-native-prefix-400.ryy6q6ht/verified.json` SHA-256 为 `16e52d619198dd694bf398d623f3a9eabb4f51e5d8511371dbfa9256575a4c36`，原始快照为 `3f354a7e8a0dcd2028f8c80200c47f5da452a82344d4637e12ce537e463b81de`。

隔离恢复的第三份历史已补齐 **100/100** 条原生检索，前 **200** 行逐项一致。原工作进程契约、出站查询和共享模型收件继续核验。使用同一评分控制器的严格检索检查器对完整 **300** 行快照做独立配对预检，第三份历史 **100/100** 条就绪，模型调用数为 **0**。现有评分控制器等待接续第三份历史，隔离取证已进入第四份历史。恢复回执 `ts-eventqa-native-add-read-recovery.2Nx75T7g/history-02/verified.json` 的 SHA-256 为 `2af03439af5f1d6cc5905f4df550b9ec33672228dee5f7dc28d1a37d8fadfcca`，`candidate-derived-reference.json` 为 `1cf1632fb030deb9f3dac4ff3769ce7f51d026d111cca93ada873c06b98af4cf`。独立预检 `ts-eventqa-third-recovered-pair-preflight.2381v59a/reference-check.json` 的 SHA-256 为 `1cc3346162d502ee98f5e7540b5c6bc4b68705ea64dbf79fbf600b2db470df4e`。

原检索队列随后发布了 **500/500** 条记录。独立严格预检确认前 **400** 条原始行逐条一致，五份历史的实际出站查询均有摘要。前两份历史各 **100/100** 条可计分，第三至第五份历史各 **0/100** 条可计分，全部归为 `unverified_model_receipt`。隔离恢复的第三份历史仍按已验证的 **100/100** 条单独登记。零模型调用复核 `ts-eventqa-original-native-full-retrieval-audit.6dy89iv8/verified.json` SHA-256 为 `38bcb2018aa30871d2f5a0ae1f16bebafa502c1adafa2703b4f34d759b4d224e`，`retrieval-original.json` 为 `f7e213390e9a7e458f926a377378be1ecd3e7eb69c80e33d1a5833fb5cceb4e1`。

第三份历史的 **100/100** 题已独立复判，全部共同有效。逐题核验冻结候选入模摘要、隔离恢复的原生检索及前两份历史的回执。TypeScript `7e51c63` 的原生 SubEM 为 **85/100**，同批原生 MemOS OSS **80/100**（**+5.00** 个百分点，12 胜、81 平、7 负）。前三份历史合计 **300/500** 题共同有效，TypeScript **248/300（82.67%）**、同批原生 MemOS OSS **244/300（81.33%）**，按未舍入分数领先 **1.33** 个百分点（31 胜、242 平、27 负）。控制器等待第四份历史原生检索。

第三份历史在 `ts-eventqa-native-add-score-gate.LkRF532m/history-02` 的 `verified.json` SHA-256 为 `c1d7a44c435d760185227e94350a21badfc10b31a84dc4784ec6a4c11da031ed`，同目录 `native.json` 为 `c28a446aeb9097c2191511f784ce6405ff579ee62ec319cc5bf6af7c15da58f6`，原生检索 `retrieval.json` 为 `1cf1632fb030deb9f3dac4ff3769ce7f51d026d111cca93ada873c06b98af4cf`。前三份历史重新汇总新增模型调用为 **0**。

隔离恢复的第四份历史已补齐 **100/100** 条原生 MemOS OSS 检索，累计可用 **400/500** 条。前 **300** 行检索逐条一致，第三、四份历史使用相同的原生工作进程契约。独立评分预检在完整 **400** 行快照上确认第四份历史 **100/100** 条就绪、排除 **0** 条，新增模型调用 **0** 次。既有控制器已开始第四份历史的双臂作答，隔离取证已进入第五份历史。

第四份历史恢复回执 `ts-eventqa-native-add-read-recovery.2Nx75T7g/history-03/verified.json` SHA-256 为 `94ea71e2a1501a261ada5ccfd480516a56fd45bdabbe1708a1407986a83ae9f8`，同目录 `candidate-derived-reference.json` 为 `0707bd39233ed0ee809b5c634f17ab266466e0c897289f972ed003f6501adb0a`。独立预检 `ts-eventqa-fourth-recovered-pair-preflight.QBaXpeX6/reference-check.json` 为 `e52f9df84f6e01b507adc92d45d5937e314a706eae18b244ac6b092c753a2afe`。

第四份历史前 **25/100** 题已独立复判，**25/25** 对有效，复算两侧原生判分 **50** 项。TypeScript **21/25（84.00%）**，同批原生 MemOS OSS **22/25（88.00%）**（**−4.00** 个百分点，1 胜、22 平、2 负）。合计复判 **325/500** 题，全部共同有效。TypeScript **269/325（82.77%）**，同批原生 MemOS OSS **266/325（81.85%）**，相差 **+0.92** 个百分点（32 胜、264 平、29 负）。前 **300** 份配对复用原独立复判并核对原始行。第四份历史快照使用既有的冻结开发前缀核验器，新增模型调用为 **0**。

目录 `ts-eventqa-fourth-native-prefix25.e2bgHuKo` 的 `verified.json` SHA-256 为 `cc77d45acc301ddf5a03066845867f4eea5508cbb4ecd2353e28f9a6a2e9dc10`，`native.json` 为 `56274bce986f877829b23388c8dae2e3fce29b0a42493f21ff716fb53496b139`，复核 `summary.json` 为 `b07d0c3f7a62e0a2091ab108cce4d6bfb86206c26f93fe011e2393da6bd26f33`。

第四份历史继续独立复判至 **50/100** 题，前 **25** 份原始回执逐项一致，新增 **25/25** 对共同有效。该段 **50/50** 对有效，TypeScript **41/50（82.00%）**，同批原生 MemOS OSS **45/50（90.00%）**（**−8.00** 个百分点，2 胜、42 平、6 负）。前三段及本段前缀累计 **350/500** 题共同有效，两侧均为 **289/350（82.57%）**（33 胜、284 平、33 负）。第四份历史的 **100** 项原生判分均已复算，新增模型调用为 **0**。

目录 `ts-eventqa-fourth-native-prefix50.JyKvoeNy` 的 `verified.json` SHA-256 为 `dc4c5c242cc3cb39169590199d3069c68c942272253f56db24a7872ca6a6c331`，`native.json` 为 `afc2a4659cb598463d90cec7a74146d22f3a298cecc9d8856fa4acf7df296caf`，`summary.json` 为 `f2e5d56f346309eda6f6fd81128e5b3c9b36a9bfc940e029f7261d57d72e7a31`。

第四份历史独立复判至 **75/100** 题，原 **50** 题逐项一致，新增 **25/25** 对共同有效。该段 TypeScript **62/75（82.67%）**，同批原生 MemOS OSS **65/75（86.67%）**（**−4.00** 个百分点，6 胜、60 平、9 负）。累计 **375/500** 对共同有效，TypeScript **310/375（82.67%）**，同批原生 MemOS OSS **309/375（82.40%）**（**+0.27** 个百分点，37 胜、302 平、36 负）。第四份历史前缀的 **150** 项原始判分均已复算，新增模型调用 **0**。

`ts-eventqa-fourth-native-prefix75.1Z14H1fj/verified.json` 的 SHA-256 为 `48e11082139862e2c1765cdcebbf2704cd49a483e4084bcf76d8a389f0d9ae0e`，`native.json` 为 `c4e9200a79b2ae5c3f0f6ab538d004374238e87a6151e129511fbe7d81545fa1`，`summary.json` 为 `6d81637a03d15a9e1379530a10a3da4ec22fee9f77fc2aba22147b194a18d1d2`。

第四份历史独立复判完成 **100/100** 题，前 **75** 题原始回执逐项一致，新增 **25/25** 对共同有效。该段 TypeScript **86/100（86.00%）**，同批原生 MemOS OSS **88/100（88.00%）**（**−2.00** 个百分点，8 胜、82 平、10 负）。四份历史累计 **400/500** 题共同有效，TypeScript **334/400（83.50%）**、同批原生 MemOS OSS **332/400（83.00%）**（**+0.50** 个百分点，39 胜、324 平、37 负）。第四份历史全部 **200** 项原生判分均已复算，轨迹与原评分队列一致，新增模型调用为 **0**。第五份历史等待隔离取证。

`ts-eventqa-fourth-native-prefix100.34BOtfp8` 的 `verified.json` SHA-256 为 `a64aed03cedac3cd6418cb155fc8745cdffa0e1f178cce8e10b0a2f692ae55e7`，`native.json` 为 `62f1676d54ec71089a0290d7d781b54a153752697411a36266f955ba4700846a`，`summary.json` 为 `e7dc787628e3a7ea92ffd0831e547f88f414b27f31fe676e2bdba9ab38fb2639`。原控制器 `ts-eventqa-native-add-score-gate.LkRF532m/history-03/verified.json` 为 `bd5e73593ec540134c8057a07ca67914be2b69c96e82a952ac64b2349be2e1f3`。

#### EventQA 窗口长度阈值的历史消融复核

用原生配置和历史文件复建 EventQA 五份公开开发历史共 **500** 题的题面，在 Python `2.0.0`（中位数门控 150）、Python `2.0.1`（上四分位门控 140）与 TypeScript `2.0.1` 的已独立复判归档中核对 **3,000** 份请求。三批共用逐字相同的原生系统提示和逐题题面。保存的模型、思考开关、输出上限及完整请求响应摘要均与各批归档逐项一致。离线复核新增模型调用 **0**。

两批 Python 阈值配置改变 **215/500** 份候选入模正文，SubEM **403/500→416/500**（**+2.60** 个百分点，21 胜、471 平、8 负）。五份历史各 **100** 题，候选分别 **79→81、79→83、85→85、84→85、76→82**。使用相同正文时只有一个回答发生文字变化，判分逐题一致。原生 BM25 两批逐题同分，均为 **412/500**。TypeScript 原批为 **415/500**，单列为跨运行时结果。此处只覆盖已接触的公开开发历史。两个长度版本的比较只验证了被测配置和这些历史，交叉编码器 `min_score_margin=0.12` 仍待使用同一批原始分数消融。回执 `ts-eventqa-threshold-archive-audit.aVFoiRm3/verified.json` SHA-256 为 `457b1a7b8f505baba0276c96a031642c4f29008a107bd391c06eb28df2a3be7e`。

独立阈值复放已启动。固定公开 EventQA 的五份历史各前 **2** 个冻结问题，复制历史数据库与正文，使用同一共享嵌入和重排服务。固定长度门控 **140**，比较分差门控 **0、0.12、0.24**；固定分差 **0.12**，比较长度门控 **0、140、200**。对逐字相同的重排输入复用同一批原始分数，并与原归档交付逐题比对。该试验仅重放证据交付，计划中的生成调用为 **0**。控制器 `ts-eventqa-passage-gate-grid.OKCIUVTM/plan.json` SHA-256 为 `1422da3e56835aa83f278eab9d3dd54a1d9e1b8d244e25bf734ebcc4ce79a61b`。

五份历史的 **10/10** 个基准配置复放逐字复现原归档交付。每题每个变体的名次重排与片段重排输入、长度统计及原始分数摘要均一致。共核验 **10** 次嵌入、**20** 次重排收件，新增作答和裁判调用为 **0**。

| 分差门控 | 长度门控（上四分位字符） | 相对基准改动交付 |
| ---: | ---: | ---: |
| 0.12 | 140 | 0/10 |
| 0 | 140 | 0/10 |
| 0.24 | 140 | 1/10，涉及 1/5 份历史 |
| 0.12 | 0 | 0/10 |
| 0.12 | 200 | 5/10，涉及 4/5 份历史 |

此次复验覆盖阈值对实际交付的敏感性。质量比较须用冻结题单复跑原生作答和判分。两项阈值继续使用现有配置。复核 `ts-eventqa-passage-gate-grid.OKCIUVTM/verified.json` SHA-256 为 `d64777e109de5f38019488a7298b2b7ada60ba4cb3b0e69a0fcdf6c70652dd3c`。

#### FactCon 与 ReDial 的跨任务阈值复放

冻结 FactCon 32K 单跳、262K 单跳、262K 多跳和 ReDial 共 **4** 份公开开发历史各前 **10** 个问题。以 TypeScript `1437923` 和 `2.0.2` 内置预设复放原 EventQA 阈值组合，每次仅改变一个阈值。对每题逐项核对重排输入和原始分数摘要，共 **40** 次嵌入、**80** 次重排，新增作答及评分调用为 **0**。

| 开发面板 | 基准逐字匹配历史归档 | 分差 0 | 分差 0.24 | 长度 0 | 长度 200 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 10/10 | 0/10 | 0/10 | 10/10 | 0/10 |
| FactCon 262K 单跳 | 10/10 | 0/10 | 0/10 | 10/10 | 0/10 |
| FactCon 262K 多跳 | 10/10 | 2/10 | 1/10 | 8/10 | 0/10 |
| ReDial | 0/10 | 0/10 | 0/10 | 10/10 | 0/10 |

各变体列统计相对本轮基准的交付变化。FactCon **30/30** 份基准逐字匹配原归档。ReDial 原批使用段落选配，**0/10** 匹配，表中 ReDial 变化仅对应本轮统一预设。取消长度门控改变了四份短来源历史中的 **38/40** 份交付。取消分差门控在三份 FactCon 历史共改变 **2/30** 份，均来自多跳历史。结果只覆盖公开开发题单的交付变化，仍需原生作答衡量质量影响。

目录 `ts-qwen202-cross-panel-gate.7ldBe8a1` 下各面板 `verified.json` 的 SHA-256 为 `dcdbef32c75a2802074f84d088cf158aeaab97ee4329beca7f832787db179a03`、`acb4db1c12c103105d240dc8feaa09231dfb2ded4c8fb595ca241274bf126735`、`5a4d4e41b9165a9e80326fdb5efb6c39a877f5e26a15bfe3361d776e1b772a53`、`a1928bcd6693a37536832837f6e257f90baa26a91b32144aae5b55723e68e662`，顺序与表格一致。

FactCon 262K 多跳沿原冻结顺序取同一组 **10** 道公开开发题，比较统一预设、取消分差门控和取消长度门控三臂。先逐字复现原先的阈值复放及基准作答请求，再冻结 **30** 份原生作答请求，三臂轮换先答顺序。原生模板、问题、模型、共享准入、关闭思考、**10** 个作答 token 及官方 SubEM 判分保持一致。已通过预检并进入评分。目录 `ts-factcon-qwen202-gate-native-ablation.zHNjgUxh/factcon-mh262k` 的 `answer-plan.json` SHA-256 为 `1d78d589283f9e82ad075974c115a21fc7268f5fd4b47d247ab9d6886e808649`。

三臂 **10/10** 题共同有效，已用官方 SubEM 复算 **30** 项原生判分。统一预设及取消长度门控均为 **0/10**，逐题同分。取消分差门控为 **1/10**，较统一预设 **+10.00** 个百分点（1 胜、9 平、0 负）。该试验覆盖十题公开开发前缀，统一预设继续采用现有阈值。同目录 `answer-verified.json` SHA-256 为 `06e654a71afb517781169af2d4dfce83ea9b1df3bf67c044ef5dfd11b4bde51e`。

全历史分差门槛复验已用 TypeScript `1437923` 派发。冻结范围为 262K 多跳原生配对的 **100** 道开发题。装配只改变 `min_score_margin`（**0.12→0**），两臂共享逐字相同输入的重排分数。先核对原归档、原生提示、题序与独立复核中的 **200** 份原生请求，再使用 SQLite 与正文的隔离副本重建交付。正文导致请求变化时，两臂轮换先答，使用原模型、**10** 个作答 token 及共享生成限流。两臂请求完全一致时，共用已验证的原作答。用原 SubEM 判分器独立复算。目录 `ts-factcon-mh262k-margin-full.m26TqCyx` 的 `plan.json` SHA-256 为 `a10e87cef9aa1d51130fc5c95f2298a0edaaf4bceed20c331d7887877595afcc`。

**100/100** 份基准交付逐字复现原归档。两臂的重排输入与分数摘要逐题一致，去掉分差门槛改变 **9/100** 份正文。前 **10** 题的两臂正文、引用和重排摘要与原消融逐字一致，其中 **2/10** 题正文改变，其后 **7/90** 题改变。实际执行 **100** 次嵌入和 **200** 次重排。检索报告 `verified.json` 的 SHA-256 为 `12fb7eb0b0f65a59e051e7a7c6ba18374391dca41d2f4ea25f77c742b35ffc6d`，逐题交付 `deliveries.json` 为 `76bc346171719511d947f5c933f7b7053a519a8cd9e4e9d7ea90e1174baa4c5f`。

首次评分入口遗漏原生环境的依赖目录，在核对 `rouge-score` 时退出，新增作答调用 **0**。在 `ts-factcon-mh-margin-scores.GzqWmkMN` 使用原复判环境续跑，逐字复用两份交付文件。已冻结 **100** 题双臂原生作答请求，其中 **91** 题两臂输入完全一致，**9** 题进入双臂重答。`answer-plan.json` 的 SHA-256 为 `163cdeabb99625814c537f328b967cc35d2e08a54436a5508fe828f76196d247`。

全历史消融已独立复判，**100/100** 题共同有效。原分差门槛和去门槛的 SubEM 均为 **4/100（4.00%）**，差 **0.00** 个百分点（去门槛 1 胜、98 平、1 负）。前 **10** 题为 **0/10→1/10**，其余 **90** 题为 **4/90→3/90**。**9** 道请求变化题两臂各 **1/9**，实际新增作答 **18** 次。其余 **91** 道同请求题共用经复核的原作答。评分报告与独立复算逐字相同，`answer-verified.json` 和 `independent-verified.json` 的 SHA-256 均为 `ce2154a2b22da3f4b48e3d16d7dc5ad2ba8c126362dd4237a05ecdbcffbd078b`。

同题原生 agentmemory 归档为 **2/100**，两种消融配置分别领先 **2.00** 个百分点（各 4 胜、94 平、2 负）。本次原门槛重答相对原正式批次在完全相同的请求下多答对 **1** 道。正式批次仍按原回执记录 **3/100 对同批原生 agentmemory 2/100**，重答分数单独标记。全历史结果两臂持平。统一预设仍采用分差门槛 **0.12**，两臂的跨历史质量差异仍待验证。

| 开发面板 | 统一预设 `2.0.2`，TypeScript `1437923` | 当前阈值实验 | 历史配置或选配 |
| --- | --- | --- | --- |
| EventQA | **415/500 对原生 MemOS OSS 415/500**，同批持平 | 五份历史 **10/10** 交付复放中，分差 **0** 改变 **0/10**，长度 **200** 改变 **5/10** | Python `2.0.0`、`2.0.1` 分别 **403/500**、**416/500**，各批原生 BM25 **412/500** |
| FactCon 262K 多跳 | **3/100 对原生 agentmemory 2/100**，同批领先 **1.00** 个百分点 | 全历史 **9/100** 份正文变化，**100/100** 对共同有效，原门槛与去门槛均为 **4/100** | 整链选配 `eb831f9` 的历史独立批次 **30/100 对原生 agentmemory 2/100** |

#### 统一预设实际交付量与扩展门槛复放

用 `1437923` 的冻结回执逐字核验 MemoryAgentBench 三项已复判前缀的 **400** 份实际入模正文，并核对 LoCoMo **1,307** 份已独立复核的候选归档。四项使用同一预设和 **48,000** 字符预算。

| 开发面板 | 覆盖范围 | 候选入模字符中位数 | 同题原生对照入模字符中位数 |
| --- | ---: | ---: | ---: |
| ReDial | 50/200 配对 | 748 | MemOS OSS 47,917 |
| EventQA | 100/500 配对 | 12,798 | MemOS OSS 47,950 |
| FactCon 32K 单跳 | 50/100 配对 | 1,022 | agentmemory 6,418 |
| LoCoMo | 1,307/1,307 候选归档 | 30,480 | 原生配对继续评分 |

ReDial 的 50 份候选正文均低于四分之一预算，同批 Recall@5 落后 **2.00** 个百分点。FactCon 32K 同样有 50 份低于四分之一预算，同批 SubEM 领先 **6.00** 个百分点。LoCoMo 的候选交付条数中位数已达到 **160** 条上限。归档诊断无需生成或判分，回执 `ts-qwen202-cross-panel-delivery-budget.skXC82KI/verified.json` SHA-256 为 `3c4069c1e3629313ea6cd2f2096ceeb9218d5944256c3259f8d49bf5a36101d2`。

随后用同一预设复放四份公开开发历史各前五题。每次只将段落扩展的长度门槛 `expand_min_unit_chars` 从 **140** 改为 **0**。**20/20** 份基准交付逐字复现归档，重排输入和原始分数逐题一致。

| 开发面板 | 历史数 | 入模正文改变 | 入模字符中位数（基准 → 门槛 0） |
| --- | ---: | ---: | ---: |
| EventQA | 2 | 0/10 | 12,321.5 → 12,321.5 |
| FactCon 32K 单跳 | 1 | 5/5 | 1,053 → 11,062 |
| ReDial | 1 | 5/5 | 847 → 11,369 |

本次复放执行 **20** 次嵌入和 **40** 次重排，作答及判分调用均为 **0**。回执 `ts-qwen202-context-expansion-replay.iEIiyRq8/verified.json` SHA-256 为 `a399cd6c593a50754375161f759eef7743de7a7c4104db29cd506f7e81cd6f8e`，同目录 `plan.json` SHA-256 为 `e86b4430408d245bd8955f82c72772d718fc1a9a81ff41ab39578eebf1eeb301`。

将 FactCon 32K 单跳和 ReDial 的全部 **10** 道复放题按冻结顺序做两臂新作答。作答前逐字验证基准请求与原归档一致。两臂轮换先答顺序，使用相同原生模板、问题、Qwen 模型、共享准入和关闭思考设置。作答上限沿用 FactCon 的 **10** 个 token 与 ReDial 的 **300** 个 token。变体只使用去掉长度门槛后实际组装的正文。

| 开发面板 | 官方指标 | 共同有效 / 计划 | 统一预设 | 长度门槛 0 | 差值（百分点） | 变体胜 / 平 / 负 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | SubEM | 5/5 | 80.00%（4/5） | 60.00%（3/5） | −20.00 | 0 / 4 / 1 |
| ReDial | Recall@5 | 5/5 | 0.00% | 10.00% | +10.00 | 1 / 4 / 0 |

独立进程从 **20** 份作答收件复算原生分数。两个面板分别只在一题上出现差异，方向相反，统一预设沿用 **140**。此次为阈值消融，完整原生竞品配对各自继续结算。回执 `ts-qwen202-context-expansion-native-ab.5zL9eAZ9/answer-verified.json` SHA-256 为 `1fa605fcff048550053b4a6156e2a783cd5281b1408c530a21482de628465afb`，同目录 `answer-plan.json` 为 `1e2e65ef364b0a4dd7f4f23224541eb6b0b0163f2550eb343660344b31b2d657`。

长度 **140** 来自已接触开发历史的来源长度分布，分差 **0.12** 也接受开发集消融。以现有统一预设为基线，关闭长度门控在 FactCon 32K 与 ReDial 上的质量方向相反，关闭分差门控在 FactCon 262K 多跳全历史上持平。两项继续使用现行数值，现阶段的证据只覆盖公开开发范围。统一预设成绩、阈值消融和历史选配均按各自实际装配与题单报告。

跨语言回归复现了长度门控的计量差异。固定重排分数，在门槛两侧提供含汉字或补充平面字符的 **139**、**140** 码点片段。旧 TypeScript 按 UTF-16 码元计长，使含补充平面字符的 **139** 码点样本提前触发扩展。现行 TypeScript 与 Python 都按 Unicode 码点统计上四分位，四种输入均按门槛交付相同的正文。评估仍以各批冻结的引擎提交区分实现，等待原生回放核验修复对实际配对的影响。

#### 跨历史短名单参数复放

在统一预设 `qwen38-27b@2.0.2`、TypeScript `1437923` 的八份公开开发历史上，按冻结题序各取第 **11–15** 题，ReDial 同时取第 **111–115** 题。对这 **45** 道题分别只改短名单上限、分差门槛或扩展长度门槛。**45/45** 份统一预设正文逐字复现原归档，四臂的重排输入与原始分数摘要逐题一致。复算八份分片并核对全部题序与计划摘要，实际发生 **45** 次嵌入、**90** 次重排，作答与判分 **0** 次。

| 开发面板 | 历史数 | 短名单 12→24 的正文变化 | 分差 0.12→0 的正文变化 | 长度 140→0 的正文变化 | 入模字符中位数（统一预设 / 宽度 24 / 长度 0） |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA | 5 | 25/25 | 0/25 | 3/25，涉及 2 份历史 | 12,623 / 25,498 / 12,751 |
| FactCon 32K 单跳 | 1 | 5/5 | 0/5 | 5/5 | 1,023 / 1,788 / 11,425 |
| FactCon 262K 单跳 | 1 | 5/5 | 0/5 | 5/5 | 892 / 1,754 / 11,270 |
| ReDial | 1 | 10/10 | 0/10 | 10/10 | 777.5 / 1,694.5 / 11,492 |

本轮继续将三种改动保留为选配对照，统一预设使用原配置。分差门槛对本批交付无可观察影响。此前 262K 多跳原生消融中的分差收益仍归属该十题开发前缀。长度门槛的效果随历史变化，已完成的去门槛原生消融在 FactCon 32K 单跳和 ReDial 方向相反。

`ts-qwen202-cross-history-passage-options.tWFo1u0l/verified.json` 的 SHA-256 为 `e1102d48688c4388beec1440021ed8df3c44dc38105ee63ff52d1f10c9cfbba3`，同目录 `plan.json` 为 `e00dc03bfa6cbdcb0b7e155e154cb9ae71dddeadfe7a62ae30686b414df4e90c`。

短名单宽度选配的原生作答复验覆盖上述全部 **45** 道题。基准的 **45** 份作答请求逐字复建，宽度 **24** 的正文摘要逐题匹配交付消融回执。两侧复用同一原生模板、题面、模型、预算和共享生成准入，按冻结题序轮换先答。预检阶段新增作答调用 **0**。目录 `ts-qwen202-shortlist24-native.Wl5oUGJr/answer-plan.json` 的 SHA-256 为 `32e64f0457a6583c27c39eeea2395eac6adfd69b2ab82eb8f6bfb1d95f433f66`。

全部 **45** 道题已完成原生作答，两臂 **45/45** 对共同有效。使用 **90** 份实际作答收件独立复算原生判分，作答总调用 **92** 次，独立复算新增模型调用 **0**。

| 开发面板 | 官方指标 | 共同有效 / 计划 | 统一预设（宽度 12） | 宽度 24 | 差值（百分点） | 宽度 24 胜 / 平 / 负 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| EventQA | SubEM | 25/25 | 84.00%（21/25） | 72.00%（18/25） | −12.00 | 1 / 20 / 4 |
| FactCon 32K 单跳 | SubEM | 5/5 | 100.00%（5/5） | 100.00%（5/5） | 0.00 | 0 / 5 / 0 |
| FactCon 262K 单跳 | SubEM | 5/5 | 100.00%（5/5） | 100.00%（5/5） | 0.00 | 0 / 5 / 0 |
| ReDial | Recall@5 | 10/10 | 10.00% | 10.00% | 0.00 | 0 / 10 / 0 |

当前统一预设沿用宽度 **12**。试验与各面板的原生外部竞品配对单独结算。该题单包含 FactCon 新的两项单跳位置，262K 多跳的宽度 **24** 观察仍限于前述交付消融。

按同一冻结题号查阅已复判的原生竞品归档，EventQA 的 MemOS OSS 为 **20/25（80.00%）**，两项 FactCon 单跳的 agentmemory 分别为 **5/5（100.00%）**、**4/5（80.00%）**，ReDial 的 MemOS OSS 为 **20.00%**（**10** 题）。归档中的统一预设均值分别为 **84.00%、100.00%、100.00%、10.00%**，与本次基准一致。竞品分数来自各自原批，未计入宽度消融的双臂统计。

`ts-qwen202-shortlist24-native.Wl5oUGJr/verified.json` SHA-256 为 `f388c12d50d38e11fcab3f2bfec37b2ab2ecd7b80f686c13de026bcbd9dd5e80`，同目录独立复算 `independent-stdout.json` 为 `ecb56609f4867e9d87f2d5e2bc8fab10511de552ed3d93fe4f8dfe244cd469af`。

使用上述 **45** 道冻结公开开发题扩展长度门槛的原生作答复验，单独比较 `expand_min_unit_chars=140` 与 `0`。预检核对八份历史的原归档、题序和逐题重排分数摘要，并确认前次消融中 **23/45** 份正文改变（EventQA **3/25**、两项 FactCon 单跳各 **5/5**、ReDial **10/10**）。预检新增模型调用 **0**。目录 `ts-qwen202-cross-history-length-native.JQ3XgENH` 的 `origin-preflight.json` SHA-256 为 `ce9633110213d1fb294d266d7de690329e7e40505cf479193cfb88d2d34fcb94`。

隔离控制器等待原辅助模型服务。复放须逐字匹配两臂原消融正文和统一预设原生请求，随后沿用固定模板、题面、模型、预算、共享准入及官方判分。正文改变的 **23** 题轮换两臂先答，**22** 道同请求题在本批每题发一次请求，两臂共用该收件。计划共 **68** 份唯一原生作答请求，结束后按子任务及独立历史复算共同有效结果。

#### 固定宽度的题面词项覆盖试验

在已有交叉编码重排的同一批候选及分数上测试 `improve_query_coverage`。选配保留排名靠前的全部已选片段，只允许换掉末位。替代片段须来自同一批已获准并已打分的候选，字符数不超过原末位，保留原短名单已覆盖的题面词项，并至少增加一个题面词项。满足条件时优先选重排分数最高的替代片段。短名单仍为最多 **12** 段，原置信门槛、候选输入、精排次数及原生问答协议沿用统一预设。条件只读取本次查询与已获准片段。

实现提交为 `96170bc9`，基于冻结 `1437923` 的评测分支提交为 `93177e71`。主线版本的 SDK 回归通过 **82** 项 TypeScript、**453** 项 Python／跨语言测试及 **79** 个子测试。冻结回移植的双端定向用例也通过，覆盖固定短名单宽度、保留原查询覆盖、跳过过长替代片段和两臂重排输入一致。选配仍在试验分支。

冻结公开开发题按历史取第 **31–35** 题，ReDial 另取第 **131–135** 题。覆盖 EventQA 五份历史 **25** 题、FactCon 三项各 **5** 题、ReDial **10** 题，合计九份历史、**50** 题。对照使用原已核验的 MemOS OSS 与 agentmemory 原生归档。已独立逐字核对原候选和同题竞品的 **100** 份原生请求及原判分，新增模型调用 **0**。两臂新请求逐字相同的题复用已核验原作答。正文改变时，按题序轮换先答，沿用原生模板、模型、输出上限和共享生成准入，再独立复判。

回放计划 `ts-qwen202-query-coverage-shortlist.shcXoS62/plan.json` SHA-256 为 `a64253a50e25ecf35a8ce1c39442be0046ae6496c2f8a668156417aab8655728`。原生作答核查 `ts-qwen202-query-coverage-shortlist-native.QrK2Vxj3/origin-preflight.json` 为 `05ebe1486b6eb449f210609b4435c744efc3ed51a082794f15d6a11ede3cbdac`。两个控制器已运行，回放在等原辅助模型目录恢复，原生评分在等已核验的新交付。当前试验分数仍待结算，最终留出继续封存。

#### TypeScript 交付后补查复放

`780768e` 补齐 TypeScript 召回链对 `delivery_expander`、`supplement_filters` 和 `supplement_ranker` 的执行。新增来源绑定本次已交付的证据，必须通过授权、过滤、排序和剩余预算检查。最终交付时仍需保有至少一个可见的关联证据。SDK 回归覆盖原交付顺序、名单收窄、段落坐标、预算及补查时撤回。

在上节相同的八份冻结公开开发历史上复放全部 **45** 题，统一预设 **45/45** 题正文、引用顺序及重排输入和分数均与归档一致。选配启用 `source.adjacent`，按来源位置前后各查一条，再以 `term.window` 定位并裁剪补查段落。EventQA **0/25**、FactCon 32K 单跳 **0/5**、FactCon 262K 单跳 **0/5**、ReDial **0/10** 份交付正文或引用发生变化，最终追加来源为 **0**。两臂共执行 **45** 次嵌入和 **90** 次重排，生成和判分调用均为 **0**。继续作为 SDK 选配。

回执 `ts-qwen202-adjacent-source-supplement.ni6l6K1D/verified.json` SHA-256 为 `b59051c9897410efe7c039d389a0e36f3adc2d45b1c3c8e105930e9917f0ca6c`，同目录 `plan.json` 为 `94ede9309d107b192324bf3e9b755c34408118865f6e629584060ad93f7c220f`。

#### 可选段落分段复放

提交 `926ed32` 为 `relevant.section` 增加按空行确定段落边界的选项。复放使用 `boundary = "paragraph"` 和 BM25，按每份来源选一段，随后走同一长文精排。沿用四份冻结公开开发历史各前五题、同一嵌入与重排服务和原预算。实验关闭了作答与判分。**20/20** 份基准交付逐字复现 `1437923` 的原归档。

| 开发面板 | 独立历史 | 入模正文改变 | 入模字符中位数（统一预设 → 段落选配） |
| --- | ---: | ---: | ---: |
| EventQA | 2 | 0/10 | 12,321.5 → 12,321.5 |
| FactCon 32K 单跳 | 1 | 0/5 | 1,053 → 1,053 |
| ReDial | 1 | 5/5 | 847 → 47,850 |

复放记录 **20** 次嵌入和 **40** 次重排。回执 `ts-qwen202-paragraph-sections-replay.ebf5AqNR/verified.json` SHA-256 为 `e5544aac64b6dbd3bde6c3c9dba48767976acc0f90e8013e14146f5e17ff445f`，同目录 `plan.json` 为 `167210e05b29d23a2717ad3015874e7436c63d91ab87a89621a7bfc3d08a69bb`。

从原冻结题序取该回放的全部五题，两臂轮换先作答。预检逐字复建统一预设的原生请求，两臂使用相同原生模板、问题、Qwen 模型、关闭思考、**300** 个作答 token 和共享生成准入。唯一变化是入模正文。**5/5** 对共同有效，两臂 Recall@5 均为 **0.00%**，差 **0.00** 个百分点（0 胜、5 平、0 负）。同题已复判的原生 MemOS OSS 归档为 **0.00%**，归属原统一预设原生配对批次。

实验 `ts-qwen202-paragraph-sections-native-ab.PuBeYwuw` 的 `answer-plan.json` SHA-256 为 `99a4c7924f44e2f0690b1f1354ee1477579d0450ba0628e52e6adceb2c0d57b6`，`answer-verified.json` 为 `5f69a12f6d189fa71db94cf89cdd469658bf252b204423c0efe4b814ea40911d`。独立进程复算 **10** 项原生判分追加生成调用 **0**，`independent-verified.json` SHA-256 为 `a71b99b21706dbc046586dbb9ad24f78eac0d7f72b408e9ae2496b51e2b6b0d8`。

#### 短名单去重复放

TypeScript 选配 `52f4c94` 在同一来源的高分交付区间已完整覆盖某个候选片段时，使用冻结重排结果中的下一段补足短名单。统一预设的分差、长度、预算和选材参数保持原值。

按每份历史的冻结题序取第 **21–25** 题，ReDial 同时取第 **121–125** 题。覆盖 EventQA 五份历史、FactCon 32K 单跳、262K 单跳、262K 多跳及 ReDial 共九份公开开发历史、**50** 道题。统一预设 **50/50** 份正文逐字复现原归档。两臂逐题共享嵌入、重排输入和原始分数。EventQA **5/25** 份正文和引用变化，FactCon 三个子任务和 ReDial 各为 **0/5、0/5、0/5、0/10**。两臂共 **50** 次嵌入和 **100** 次重排，新增生成与判分调用 **0**。

逐份复算 `ts-qwen202-distinct-passage-shortlist.UcpBO495/verified.json`，SHA-256 为 `0c75601f6302247478ef6b41191dd71b626b40d31d8e0ac092a7528e75f3ea00`，同目录 `plan.json` 为 `a2c7203fb744589d9c4d019471ee56768149a9837a4aec6bf32f787918e7db51`。全部 **50** 道题已派发至原生作答对照 `ts-qwen202-distinct-passage-native.ivWjIxlS`。对照沿用每道题的原生提示和作答预算，候选和基准交付逐题重建并核对摘要。

全部 **50/50** 题已完成原生作答与独立复判，**50/50** 对共同有效、逐题持平。EventQA 两臂 SubEM 均为 **21/25（84.00%）**，FactCon 32K 单跳及 262K 单跳各 **5/5**，262K 多跳各 **0/5**，ReDial 的 Recall@5 各 **20.00%**（**10** 题）。预检对 **50** 份基准原生请求逐字核对，选配使用相同原生提示和作答预算。**5** 道题需分别重答两臂，其余 **45** 题复用同题完全相同的请求，共有 **55** 份实际作答收件。独立复判新增模型调用 **0**，统一预设继续使用原装配。

回执 `ts-qwen202-distinct-passage-native.ivWjIxlS/verified.json` SHA-256 为 `cc686b1a2e82366a7106ab71e2867d2be17eccdfccfdd3dcaaefdbcfb9106f66`，同目录 `answer-plan.json` 为 `c745da589984fae22d834b39d689bc47890c255f37a2427346521589f5c790b3`，独立复算输出为 `c24d7462d7afec6789c0e079c3f1eecceed6756b80ac86874f8c8559439e3c21`。

#### 统一预设交付正文重复核查

在 TypeScript `1437923` 的五个冻结公开开发面板逐字核对 **1,000/1,000** 份候选交付。按实际交付顺序，分别统计在此前片段中完全重复、被此前片段完整包含和跨片段重复行的情况。核查只使用原归档的入模正文、证据引用与摘要，读取的答案和新增模型调用均为 **0**。前两类互斥，重复行可能与前两类重叠。

| 开发面板 | 历史 | 题数 | 片段全文重复的题数 | 片段被完整包含的题数 | 全文重复或完整包含的字符占交付正文 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA | 5 | 500 | 3 | 1 | 104 / 7,941,895（0.0013%） |
| FactCon 32K 单跳 | 1 | 100 | 0 | 1 | 14 / 133,959（0.010%） |
| FactCon 262K 单跳 | 1 | 100 | 1 | 15 | 854 / 84,850（1.01%） |
| FactCon 262K 多跳 | 1 | 100 | 1 | 1 | 72 / 450,923（0.016%） |
| ReDial | 1 | 200 | 13 | 30 | 1,661 / 260,913（0.64%） |

重复正文在五个面板中均低于 **1.1%**。这次核查度量的是最终交付的字面重复，不能估计语义重复或短名单丢失的证据。结合上面的 **50/50** 道配对同分，统一预设沿用现有装配。回执 `ts-qwen202-delivery-repetition.kNwUguFD/verified.json` 的 SHA-256 为 `d0ad5c61a7e782f09daa72ee200421acdeed649ae8fcbab6c750781a2f040a9e`。

#### 统一预设交付来源分布

对同一 TypeScript `1437923` 的 **1,000** 题归档逐题复核实际交付正文摘要、授权来源版本与摘录坐标。独立统计含显式摘录的请求、每题不同来源数、片段数和同来源多个片段出现率。按来源版本合计不同摘录区间，全文交付和派生记忆分别计数。统计只用已交付的来源与区间，新增模型调用 **0**。

| 冻结公开开发面板 | 含摘录请求 / 全部 | 每题摘录片段中位数 | 每题摘录来源中位数 | 含同源多个片段的请求 |
| --- | ---: | ---: | ---: | ---: |
| EventQA | 444/500 | 12 | 11 | 309/444 |
| FactCon 32K 单跳 | 99/100 | 12 | 6 | 99/99 |
| FactCon 262K 单跳 | 100/100 | 12 | 11 | 73/100 |
| FactCon 262K 多跳 | 91/100 | 12 | 11 | 56/91 |
| ReDial | 198/200 | 12 | 12 | 51/198 |

FactCon 32K 用多个同源片段占据较多短名单名额，EventQA 和 ReDial 的典型请求已经覆盖接近名额总量的独立来源。该诊断用于比较来源分配的影响，质量须用冻结题序下的原生作答验证。`ts-qwen202-delivery-source-concentration.lMHzoptq/verified.json` 的 SHA-256 为 `7e38ce8bdde1e2abeec860392ea9d5872956ceccbfa6c2de7f6e5238f2f917d7`。


#### EventQA 第五份历史的分段离线复判

第五份历史的原生 MemOS OSS 检索恢复 **100/100** 条。前 **400** 条和第四份历史的冻结快照逐条一致。隔离检索恢复回执 `ts-eventqa-native-add-read-recovery.2Nx75T7g/history-04/verified.json` SHA-256 为 `6839eef384a6e779ba2103cd539181e74985075b9c827811ba99c518df9a9cc6`，评分沿用该回执对应的 **500** 条检索快照，SHA-256 为 `0880d7e7450fa0f31ec106d64a6adc97a401475c8d37e42916ee497f8b31ea24`。

独立控制器以 **25、50、75、100** 个双臂已落盘题为检查点。预检确认题序、候选归档、原生 MemOS OSS 收件、共享限流和前四份历史的累计分数，从原作答快照离线复算第一个配对的两侧原生判分。预检时原评分队列已落盘 **13** 题，复判控制器在等待首个固定节点，模型调用为 **0**。目录 `ts-eventqa-fifth-native-milestones.ihyNeU0J` 的 `plan.json` SHA-256 为 `6deebe54bafbc9fe4a0e6d5b05704499b633b725030d2193835eb366f4d3e35a`，`preflight.json` 为 `5df505e031ec637bc23f03a2771eac855839b7e0dc5358b0c16f899060ca50e2`。

第五份历史的首 **25/100** 题已独立复判，原评分协议与逐题回执一致。双方 **50** 项原生判分独立复算，新增生成调用为 **0**。**25/25** 对共同有效，TypeScript `7e51c63` **19/25（76.00%）**，同批原生 MemOS OSS **18/25（72.00%）**（**+4.00** 个百分点，4 胜、18 平、3 负）。五份历史累计 **425/500** 对有效，TypeScript **353/425（83.06%）**、原生 MemOS OSS **350/425（82.35%）**（**+0.71** 个百分点，43 胜、342 平、40 负）。目录 `ts-eventqa-fifth-native-milestones.ihyNeU0J/milestone-025` 中，`summary.json` SHA-256 为 `7c273843c8bbc7ba98da2ca45eee24ab7065d6d6e86464f13cb146ce62a81373`，`verified.json` 为 `20b46c3e20586e807d2cc24c6a730d8286c0fe2988b23f1ba985376a4447a1d7`。

第五份历史首 **50/100** 题已独立复判，前 **25** 份逐题回执完全一致，新增 **25/25** 对共同有效。TypeScript `7e51c63` **43/50（86.00%）**，同批原生 MemOS OSS **39/50（78.00%）**（**+8.00** 个百分点，8 胜、38 平、4 负）。五份历史累计 **450/500** 对有效，**377/450（83.78%）对 371/450（82.44%）**（**+1.33** 个百分点，47 胜、362 平、41 负）。目录 `ts-eventqa-fifth-native-milestones.ihyNeU0J/milestone-050` 中，`summary.json` SHA-256 为 `e7b60735d163abda8691d16ba11dd679d023cfa862615fc937e5b4008dd90802`，`verified.json` 为 `6e9763df673f889901af0cb59085d96b7d05424354062e9857c9fcd7dbfb4df5`，`native.json` 为 `ef6ae2c3cc3d75ded4bdb62b0597f7a3079868df30c12695e15646c4a5d0eb55`。

旧冻结批次 `7e51c63` 已完成五份公开开发历史的原生配对。第五份历史复判 **200** 项原生判分，前 **75** 份题的原始配对与上一检查点一致，**100/100** 对有效。TypeScript **81/100（81.00%）**，同批原生 MemOS OSS **83/100（83.00%）**，差 **−2.00** 个百分点（9 胜、80 平、11 负）。五份历史合计 **500/500** 对共同有效，两侧均为 **415/500（83.00%）**，差 **0.00** 个百分点（48 胜、404 平、48 负）。五份历史两侧成绩依次为 **80 对 82、83 对 82、85 对 80、86 对 88、81 对 83**。

总账 `ts-eventqa-native-add-score-gate.LkRF532m/verified.json` SHA-256 为 `25e57e364806b34b28ce1e9645aad07b1de7e1d292de1f6c12ef108028cc4a4d`。独立复核 `ts-eventqa-fifth-native-milestones.ihyNeU0J/milestone-100` 中，`summary.json` SHA-256 为 `cf4a6af28ca6b09c841f6ef7353b60a876df5f3d1fc9d8e82b501f8879490325`，`verified.json` 为 `492f02f5954c06294534e7cbfef82589382478a4ca72ec5956540d58828b99fd`。该成绩属于 `7e51c63` 的公开开发对照。当前 `2.0.2` 原生复验继续评分。

#### EventQA 两轮完整原生配对的请求等价复核

按五份公开开发历史的原冻结题序对齐 TypeScript `7e51c63` 与 `1437923` 的两轮 EventQA 原生配对，共 **500/500** 题。逐份核对旧版原生请求计划、原答复与请求绑定摘要、新版真实请求归档及逐题判分。两轮使用同一官方题单、模板、模型、采样、输出上限和共享限流。比对检查了原生请求中的消息和设置，运行产生的用量另计。

| 同题、同侧 | 请求完全相同 | 回答正文变化 | 判分升 / 平 / 降 | 两轮原生 SubEM |
| --- | ---: | ---: | ---: | ---: |
| TypeScript `7e51c63` → `1437923` | 500/500 | 3 | 1 / 498 / 1 | 415/500 → 415/500 |
| MemOS OSS | 500/500 | 3 | 0 / 500 / 0 | 415/500 → 415/500 |

六次文本变化均发生在完全相同的请求上。在这批 EventQA 数据中，会话组装修复后的候选与旧候选实际送答内容一致。原生 SubEM 净分相同，候选的两次逐题判分翻转归入重复调用波动。该核查只覆盖 EventQA 的五份冻结公开开发历史，新增模型调用为 **0**。

`ts-eventqa-qwen201-202-request-matched-v2.5l2b6ZIl/verified.json` 的 SHA-256 为 `109d71a03defef79cf5260d00a4da02eb6addb2c17765d84962a2bf8fb745a48`，同目录 `audit.py` 为 `63b121021324fda119f1c9abd5805643c163b5ef0c7eb1d0174378342daefdbc`。首次核查将第二份历史的原评分回执路径与独立复判回执摘要配对，因摘要不符而退出。续跑按各自路径校验两份回执，确认原始评分文件摘要和逐项分数一致。

两轮 **2,000/2,000** 份作答均由网关报告为 `stop`，涵盖每个版本两侧各 **85** 份判错作答。按题对齐，两轮均由候选领先 **47** 题、均由 MemOS OSS 领先 **47** 题、均持平 **404** 题。另 **2** 题分别由候选领先和 MemOS OSS 领先转为平分。五份历史分别有 **23、15、19、17、20** 道跨轮次稳定的单侧独胜题。冻结的 **40** token 上限未出现 `length` 终止。此复核沿用官方判分和真实原生请求摘要，新增模型调用 **0**。

`ts-eventqa-completion-stability.Fu2dZUWw/verified.json` 的 SHA-256 为 `ea8dd86adec4e42b21c72d0b00497c69546891cfb6e48e18db0bfd67cc761b12`，同目录 `audit.py` 为 `5c0a36670a755a4af618b8e3a31d06c47ecf325323eeb61711ecc475656b5e3d`。

#### EventQA 题面低频词项的交付与来源追溯

复用 TypeScript `1437923` 与原生 MemOS OSS 在公开开发集的 **500/500** 对有效原生回执，逐字重建 **1,000** 份实际作答请求及 **500** 条原始召回查询。每题从原始召回查询中选全文出现频次最低的 **6** 个词，词频相同依次按词长和字序确定。用官方作答题面独立重算后，**500/500** 题选出的词项集合完全一致。计算使用原题、公开原文和已交付正文，官方分数只用于事后按胜负分组。两侧均有 **415/500（83.00%）** 道正确作答。

| 公开开发题分组 | 题数 | 候选出现的词项 | MemOS OSS 出现的词项 | 候选较多 / 同数 / MemOS OSS 较多 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 500 | 396/3,000 | 928/3,000 | 65 / 98 / 337 |
| 候选独胜 | 47 | 39/282 | 88/282 | 8 / 9 / 30 |
| MemOS OSS 独胜 | 47 | 39/282 | 101/282 | 1 / 13 / 33 |
| 双侧答对 | 368 | 287/2,208 | 672/2,208 | 51 / 65 / 252 |
| 双侧答错 | 38 | 31/228 | 67/228 | 5 / 11 / 22 |

按 **4,931** 条候选实际交付证据的精确版本和区间逐字重建正文，核对该版本正文为公开历史原分块，共 **671** 个分块。候选缺失的 **2,604** 个逐题词项中，**261（10.02%）** 个出现在已交付来源的全文，涉及 **204** 题。其余 **2,343（89.98%）** 个都在此次最终交付未包含的来源中，五份历史均出现这一现象。候选与 MemOS OSS 的实际正文中位数分别为 **13,158** 和 **47,955** 字符。词项命中描述了交付覆盖，单纯增加命中数能否提高原生分数仍需同题消融。该核查优先定位源于重排候选和最终选材的缺口。两份核查新增模型调用均为 **0**。

请求覆盖回执 `ts-eventqa-query-anchor-audit.kiGObfdS/verified.json` 的 SHA-256 为 `58c4ff85d0ebef733e821f5eee2c3073bb8fc3313b2038ab5a1fb5f7afe93b36`，同目录 `plan.json` 为 `6300974363f104c37713068938c6a7477be83bdf1b96eb33f4c1f0d90998ac00`。 原始召回查询复核 `ts-eventqa-raw-query-anchor-audit.PjqowrQJ/verified.json` 为 `f3a4349b8b123004360fa75b9c9dd626f2dec71912e8baee8c3578222161311a`。来源追溯回执 `ts-eventqa-query-anchor-source-audit-v2.pBhjjnp8/verified.json` 为 `3a7d0761146dca15073c28119144074fede233ed30d80a1fb8f6774b1eb6517d`，同目录 `plan.json` 为 `829b28348764c0082f768dd08a94496f0e87c84a34ccbb2242aaa402b6e1252f`。首次追溯因把归档目录当作文件路径再次取父目录而退出，修正后复跑全部 **500** 题，保留首次回执。

冻结五份开发历史各第 **16–20** 道题，用原始召回查询和冻结的 TypeScript 版本回放正常召回入口。**25/25** 份正文与证据顺序逐字复现。**150** 个逐题词项中有 **11** 个最终可见。其余 **139** 个中，**90** 个仅见于第一次重排输入，**47** 个见于两次重排输入，**2** 个在两次输入均未出现。第一次重排累计 **3,245** 对文本，第二次重排累计 **1,600** 对。后续优先检查两次重排间的片段选择，再用原生作答判定是否改善。此次回放执行 **25** 次嵌入、**50** 次重排，新增作答和裁判调用 **0**。

`ts-eventqa-anchor-rerank-audit-v2.4IYIhFkZ/verified.json` 的 SHA-256 为 `16ca2af4ebfd0aefd76fa46576d65ae88488115ed20f54a4a7dcc0add8ea38d7`，同目录 `plan.json` 为 `e3a0039a9401d59d6ea2e4e63ad32a5ff0aec3c133f685fa9fc6aa18353bb39b`。核对 **5** 份回放检查点和汇总逐项一致。

#### 直接片段与关联片段的等额配额

基于第一次与第二次重排之间的词项覆盖差，固定 TypeScript `1437923` 和 `qwen38-27b@2.0.2`，仅用 TOML 覆盖 `ranked_passage_links`。直接命中片段与关联片段的配额从 **12 / 52** 改为 **32 / 32**，同样最多向第二次重排提交 **64** 对文本。相同配置分别用于 EventQA 五份历史、FactCon 三个子任务和 ReDial。每份历史都在运行前按原题序固定第 **21–30** 题，共 **90** 题。回放采用冻结入库历史、原始召回查询和同一组辅助模型，第一次重排的输入与分数逐题比对。

前置复核从原生请求归档独立复算原配置与外部记忆对照的 **180** 份实际作答请求及判分。EventQA 和 ReDial 沿用原生 MemOS OSS 对照，FactCon 三项沿用原生 agentmemory。与原配置请求完全一致的题沿用同一已核验收件，其余题用原生模板、原模型、原输出上限和共享准入重新作答。选材只接收原问题和有权读取的历史。回放和复核新增作答及裁判调用为 **0**。

回执目录 `ts-qwen202-balanced-linked-passages.kqK61siN`，`materialization-plan.json` 的 SHA-256 为 `a8eb8a7cd81906a6916ea482bc1a657cc3bda6ec393076e9dd42b8d9885cf244`，原生请求预检 `origin-requests-verified.json` 为 `2cc7eecea0b270b1468fc1ed40be1637718c3bb337067d5388fea15e9aed6188`。

交付回放 **90/90** 题完成，原配置正文逐字复现，第一次重排的实际输入和分数两臂逐题相同。第二次重排每题仍至多 **64** 对。两臂共执行 **90** 次嵌入及 **270** 次重排。独立复核核对了九份交付分片、正文摘要、实际字符预算及全部题号，新增模型调用 **0**。

| 公开开发面板 | 最终入模改变 | 第二次重排输入题面词项覆盖增加 / 相同 / 减少 | 最终入模题面词项覆盖增加 / 相同 / 减少 |
| --- | ---: | ---: | ---: |
| EventQA | 50/50 | 49 / 0 / 1 | 20 / 6 / 24 |
| FactCon 32K 单跳 | 10/10 | 0 / 10 / 0 | 0 / 10 / 0 |
| FactCon 262K 单跳 | 10/10 | 0 / 10 / 0 | 0 / 10 / 0 |
| FactCon 262K 多跳 | 9/10 | 0 / 10 / 0 | 3 / 7 / 0 |
| ReDial | 10/10 | 7 / 3 / 0 | 6 / 3 / 1 |

覆盖按每题实际出现的不同查询词项数比较。EventQA 的第二次重排覆盖增加在最终交付中只体现于部分题。上述数字用于定位变化，原生作答和官方判分独立结算。`delivery-verified.json` SHA-256 为 `7b9cb508937b953993900350f0ad3d07b001e0d1a497fc1f384ab482cd8ff98e`，`delivery-independent.json` 为 `e9e2ce508719d04dca6ac728b5b4facf6b28b14812c5630d17afb4a85123d759`。

原生评分计划已逐题复建 **90** 份候选变体请求。其中 **1** 份与原候选请求逐字相同，另外 **89** 份按冻结题序调用原模型。按九份历史设立 **10、20、30、40、50、60、70、80、90** 道的离线复判检查点，最终一批等待评分及其独立复核全部退出再结算。`answer-plan.json` SHA-256 为 `c49e5e04e1610ec3ca44267218fcf807d758bd8f3c53e56bc7abaac5b3898fc7`。评分进程已启动，实测当时共享生成准入上限 **1**、在途 **1**，本批在继续排队。 独立检查点目录 `ts-qwen202-balanced-linked-passages-milestones-v2.9C7Kt7JN` 的 `plan.json` SHA-256 为 `05c0c33b02b06788f3aab9231449f311a71f959cb3c7c727dc07501668178241`。新控制器接续同一计划，并明确等待最终独立复判的退出回执。

首 **30/50** 道 EventQA 题已按冻结顺序复判，覆盖前三份开发历史。三侧 **30/30** 题共同有效。等额配额为 **23/30（76.67%）**，原统一预设为 **24/30（80.00%）**（2 胜、25 平、3 负），同环境同题的已核验原生 MemOS OSS 为 **27/30（90.00%）**（相对 MemOS OSS 为 3 胜、20 平、7 负）。按未舍入分数，等额配额分别落后 **3.33** 和 **13.33** 个百分点。等额配额臂的 **30** 份作答使用原提示、原输出上限和共享准入，独立复判新增模型调用为 **0**。前 **10、20** 道回执逐条一致。`ts-qwen202-balanced-linked-passages-milestones-v2.9C7Kt7JN/prefix-030.json` SHA-256 为 `0cd5237a0d383785bf731964b8d63af655c0242b9ca5dce0dde76d805117b49d`。

前 **40/50** 道 EventQA 题已独立复判，覆盖四份公开开发历史。三侧 **40/40** 题共同有效。等额配额和原统一预设均为 **32/40（80.00%）**（3 胜、34 平、3 负），同环境同题原生 MemOS OSS 为 **36/40（90.00%）**（4 胜、28 平、8 负；等额配额相差 **−10.00** 个百分点）。前 30 道的逐题数据和回执与前一批一致。等额配额作答 **40** 次，独立复判新增模型调用 **0** 次。`ts-qwen202-balanced-linked-passages-milestones-v2.9C7Kt7JN/prefix-040.json` SHA-256 为 `b6660013e1a936a50af5f80c0961d28d5365835b2df2fb5774d98e5eaf967e57`。

EventQA 已复判全 **50/50** 道开发题，覆盖五份公开历史，三侧均有效。等额配额 **39/50（78.00%）**，原统一预设 **40/50（80.00%）**（−2.00 个百分点，3 胜、43 平、4 负），同环境同题原生 MemOS OSS **41/50（82.00%）**（−4.00 个百分点，6 胜、36 平、8 负）。前 **40** 题的作答收件和逐题判分均与此前回执一致。等额配额臂沿原生提示作答 **50** 次，独立复判新增模型调用 **0**。`ts-qwen202-balanced-linked-passages-milestones-v2.9C7Kt7JN/prefix-050.json` SHA-256 为 `a48d9de54228e43f625902bfadd07fd3e97eca40246af31d1b8a68ab42e445f3`。其余四项沿原计划结算。

第 **60** 个独立复判节点覆盖原 **50** 道 EventQA 与 FactCon 32K 单跳新增 **10** 道，前 **50** 份逐题回执保持一致。FactCon 32K 单跳三侧 **10/10** 有效。等额配额 SubEM **10/10**，原统一预设 **9/10**（**+10.00** 个百分点，1 胜、9 平、0 负），同环境同题原生 agentmemory **7/10**（**+30.00** 个百分点，3 胜、7 平、0 负）。独立复判新增模型调用 **0**。`ts-qwen202-balanced-linked-passages-milestones-v2.9C7Kt7JN/prefix-060.json` SHA-256 为 `e08023549d92d1a2a681d7d2df7f9e90655ec90fb7156fe76b31da3f7e095a1c`。

九份历史全部完成离线独立复判，计划 **90/90** 题三侧共同有效。最终复判控制器把含数据集日志的标准输出当作单个 JSON 读入，在校验最后一个节点时退出。隔离复核固定原独立日志摘要，只允许原生加载器的八条 100 题和一条 200 题诊断，随后解析末行结构化收件。冻结计划和前八个节点逐字一致，最终 **90** 份逐题收件与原评分产物一致。此次独立复判新增模型调用为 **0**。

| 开发面板 | 指标 | 三侧有效 / 计划 | 等额配额 | 原统一预设 | 同环境原生对照 | 等额配额对统一预设 / 原生（百分点） |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| EventQA（五份历史） | SubEM | 50/50 | 39/50（78.00%） | 40/50（80.00%） | MemOS OSS 41/50（82.00%） | −2.00 / −4.00 |
| FactCon 32K 单跳 | SubEM | 10/10 | 10/10（100.00%） | 9/10（90.00%） | agentmemory 7/10（70.00%） | +10.00 / +30.00 |
| FactCon 262K 单跳 | SubEM | 10/10 | 10/10（100.00%） | 10/10（100.00%） | agentmemory 6/10（60.00%） | 0.00 / +40.00 |
| FactCon 262K 多跳 | SubEM | 10/10 | 0/10（0.00%） | 0/10（0.00%） | agentmemory 0/10（0.00%） | 0.00 / 0.00 |
| ReDial | Recall@5 | 10/10 | 15.00% | 15.00% | MemOS OSS 15.00% | 0.00 / 0.00 |

等额配额在上述四项各十题的开发比较中只在 FactCon 32K 单跳超过原统一预设，在五份 EventQA 历史合计落后。统一预设保留 **12** 个直接名额与 **52** 个关联名额。原评分回执 `ts-qwen202-balanced-linked-passages.kqK61siN/verified.json` SHA-256 为 `567e7da1894f86eb17d719df6a83dc60da51e153f85b00be26fa3c32907e7bb1`。最终独立复判 `ts-qwen202-balanced-linked-passages-final-audit-v2.a933id9e/prefix-090.json` 为 `9f92ea4f485a0b7d753f660ea932c94737ced979841b82a83beb16afe7c66ea4`，同目录 `verified.json` 为 `7e5805c361378ee28a9c0d9bde44be5f798ad7590fd811c05efbb0443d487271`。

#### TypeScript 关联路径评分的跨任务复放

TypeScript `b9335878` 接通 `linked.passages` 的 `path_scorer`。补充片段与尚未入选的前序片段共享路径名额，超出文字预算的路径按当前原句打分。原生回归验证同一召回入口的授权收窄和来源撤回。配置仍由宿主显式选择。TypeScript 同步 Python 的可选 `line_context_chars`，按选定区间所在原文行扩窗，受原获准片段边界约束。回归固定评分调用、所选来源和原文区间，确认扩窗仅影响最终交付。

冻结 EventQA 五份公开开发历史各第 **31–34** 题，以及 FactCon 262K 多跳第 **31–40** 题。候选沿用原有 **12** 个直接名额、**52** 个关联名额、**2** 跳和 **48,000** 字符交付预算。路径变体使用既有开发配置的 **12** 个交付片段及 **768** 字符评分上限，在长来源筛选处使用现有共享重排服务。两臂 **30/30** 份第一次重排输入和分数相同，基准入模正文全部逐字复现。候选变体的 **30/30** 份正文变化。EventQA 的字符中位数 **12,895→2,160**，FactCon 多跳 **937.5→857**。交付复放完成 **30** 次嵌入和 **90** 次重排，新增作答或判分调用为 **0**。

原统一预设和指定原生对照的 **60** 份作答及原生判分均通过逐题核验。EventQA 使用同环境原生 MemOS OSS，FactCon 多跳使用同环境原生 agentmemory。变体按原生提示、原输出上限和共享准入开始作答。回执目录 `ts-linked-path-scoring-development.yllTRy9N` 的 `materialization-plan.json` SHA-256 为 `c300d845fc5a3aca6c5fcf5541da0870b67ce43631924b917a47d886b7d2bab5`，`delivery-verified.json` 为 `f2df577987e79d4f6d43fbb4f25aaa255148b51e9857a8fa1c917e7fcb91c6ad`，`answer-plan.json` 为 `24c729249bf65f9f1223dff65413c54250d0fc0078e7779aa6723054b20d81df`。

原路径评分选配已结算。以下均为冻结公开开发题的 SubEM，候选、统一预设与指定原生对照逐题共同有效。路径评分选配新增 **30** 次原生作答，沿用已核验的 **60** 份对照作答。独立复判新增模型调用 **0**。

| 开发任务 | 共同有效／计划 | 路径评分选配 | 原统一预设 | 同环境原生对照 | 相对统一预设 | 相对原生对照 |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| EventQA | 20/20 | 17/20（85.00%） | 17/20（85.00%） | MemOS OSS 18/20（90.00%） | 0.00 个百分点（1 胜、18 平、1 负） | −5.00 个百分点（0 胜、19 平、1 负） |
| FactCon 262K 多跳 | 10/10 | 1/10（10.00%） | 2/10（20.00%） | agentmemory 0/10（0.00%） | −10.00 个百分点（0 胜、9 平、1 负） | +10.00 个百分点（1 胜、9 平、0 负） |

回执 `ts-linked-path-scoring-development.yllTRy9N/verified.json` SHA-256 为 `3f8e761b174240457a577453c714f0d7125ded3a05abef4d049763e61e8b21b4`。已核对逐题作答收件及独立复盘汇总。

TypeScript `e5edb7b1` 固定上述 **30** 道公开开发题，复放统一预设、原路径选配及路径评分后扩窗三种交付。第三臂只设置 `line_context_chars = 900`，上限沿用既有局部扩窗的前后字符总额。统一预设与原路径的正文、引用及重排回执逐题复现。路径评分和路径评分加扩窗的所有重排输入与分数逐题相同，最终来源引用 **30/30** 道相同。EventQA 的 **16/20** 份正文改变，入模字符中位数 **2,160→2,492.5**。FactCon 262K 多跳 **2/10** 份改变，中位数 **857→900**。共享服务执行 **30** 次嵌入和 **90** 次重排，作答和原生判分的模型调用为 **0**。

独立核对原生作答模板、采样、关闭思考、输出上限及共享准入。复核 **60** 份既有作答与判分，原路径臂 **30/30** 份实际请求摘要逐字复现。扩窗臂有 **12/30** 份与原路径请求完全相同，余下 **18** 份须原生作答。`ts-linked-path-context-development.4SWToQXf` 下的 `materialization-plan.json` SHA-256 为 `ea371189f61f34454d3a7e1407261a393f433f8e485d0b9d6515dde2650e31b7`，`delivery-verified.json` 为 `7310c27129044c98510f48bab8b20b12ab88ba1ae5e7692419110c851e1749cf`，`native-preflight.json` 为 `f71bb543a622b305d6705dd718f395f4f241d32babf1ed7603afb3414cbcd5c1`。原路径评分独立复判通过后，扩窗臂已启动按原题序作答，只提交变化的 **18** 份请求。

扩窗的 **30/30** 道公开开发题已完成原生作答和独立复判，**12** 题复用同题路径作答，新增 **18** 次作答。扩窗与原路径在 **30/30** 题逐题同分。EventQA 的 **20/20** 对共同有效，扩窗与原路径和统一预设均为 **17/20（85.00%）**，同题原生 MemOS OSS 为 **18/20（90.00%）**，差 **−5.00** 个百分点（0 胜、19 平、1 负）。FactCon 262K 多跳的 **10/10** 对共同有效，扩窗与原路径均 **1/10（10.00%）**，统一预设 **2/10（20.00%）**，同题原生 agentmemory **0/10**（**+10.00** 个百分点，1 胜、9 平、0 负）。独立复判新增模型调用 **0**。回执 `ts-linked-path-context-development.4SWToQXf/line-verified.json` SHA-256 为 `9cb6eedfbb56c8ed45980d1c31e423cdffa2f503d83ca2a3558c5c648e054741`，`line-score-plan.json` 为 `c1baded3d6649f367bbaa1b8f61b0271fd661e710f22ee8fbaa44290c819a438`。扩窗继续作为显式选配。


#### EventQA 第三、四份历史的字面覆盖与作答诊断

按官方归一化规则复查第三份历史与第四份前缀的 **150** 道已复判开发题，逐字重建两臂的交付正文并复算 **300** 项原生判分。两段中 **150/150** 道题面包含至少一项参考字面，历史独有的参考字面计数为 **0/150**。有两道题的历史及候选交付也包含该字面，原生 MemOS OSS 的这两份交付未命中该字面。两臂共 **300/300** 份作答以 `stop` 结束。第三段的候选与原生 MemOS OSS 的入模字符数中位数分别为 **13,365.5** 和 **47,966**，第四段分别为 **12,570** 和 **47,962.5**。字面只用于作答后的归档诊断，新增模型调用 **0** 次。

`ts-eventqa-third-fourth-reference-diagnostic.a70mSjxM/verified.json` 的 SHA-256 为 `36cfdd7bfcd37352a5629115206448ce1cbabe79edf99c225f07cf4b17d8c410`，两段独立复算的 `diagnostic.json` 分别为 `642ce5bf228003dd0f8995b54eedfa2f07d474a5741dfd744e1bfd0b60486686` 与 `aab0e6c9ebaca7a293e031fe245de10caa3d7c91e4581c346f3ee28ec81b18f5`。

对第三、四份历史分别按冻结题序取首 **10** 道开发题开展必要性诊断，比较冻结 TypeScript 候选的实际入模正文与空记忆。两臂使用逐字相同的原生系统提示和问题，沿用原模型、采样、关闭思考、**40** token 作答上限、共享限流及官方判分。两臂各有 **10** 题先作答。预检重建 **40** 份请求并保存指纹，预检模型调用为 **0**。原生配对完成 **20/20** 题，独立复算 **40** 项判分，**40/40** 份作答均以 `stop` 结束。

`ts-eventqa-native-empty-memory.LCJ2Gwqq/plan.json` 的 SHA-256 为 `243093a2edd7a08f3ed256241597dbc08d7d5f3964e31509de61923dbe1a8383`，同目录 `run.py` 为 `4daad4b4c31af859d795f232dc7c585d75511961d95c9942c9d6951a236e54c5`。

配置记忆 SubEM **17/20（85.00%）**，本次空记忆 **15/20（75.00%）**，差 **+10.00** 个百分点（5 胜、12 平、3 负）。第三份历史 **10/10 对 6/10**（4 胜、6 平、0 负），第四份历史 **7/10 对 9/10**（1 胜、6 平、3 负）。归档 MemOS OSS 在同题上合计 **17/20**（两段分别 **9/10** 与 **8/10**）。本次消融沿用既有交付策略。

`ts-eventqa-native-empty-memory.LCJ2Gwqq/native.json` 的 SHA-256 为 `2e59c166b544a7d25b6fca44efe1a0832efb6b05ca7d556c34951c305b8b5e34`，独立核验 `verified.json` 为 `ab24876c5cd4e2ace2d61b7c88e5fd57ad5fe5b0ef252ab20203929d5d2b553c`。

### InfBench 摘要树归档与原生检索的分块复核（2026-12-28）

24 用 TypeScript `29901d2` 的原始依赖复算了与本轮 MemOS OSS 前缀重合的三份公开开发历史，六份历史原生判分均一致。该树归档对应检索上限 **10** 条、裁判输出上限 **4,096** token。本轮同环境 MemOS 配对冻结上限为 **160** 条和 **8,192** token。

使用同一套官方分块代码、相同数据和 tokenizer 资源，分别用两批各自的依赖重建三份历史。归档环境 `nltk 3.10.4` 的分块内容与本轮 MemOS 取证在 **2/3** 份历史上不同，三个历史的分块条数仍分别为 **95、22、58**。本轮取证环境 `nltk 3.9.1` 重建的 **3/3** 份历史 SHA-256 与实际写入收件相同。本轮继续使用单独形成的摘要树进行原生评分。

`ts-infbench-native-tree-archive-validated.As7oU5OJ/original-verified.json` SHA-256 为 `e17917ccc365e5541edd3c318d9e7fe16abb8bf72441fac0af89e41a56c3945c`。同目录的 `archived-chunks.json` 为 `0182f105059f97db0d7b38a9ee9c235e964263e1a7a61e5c383e8cd9dcaa7959`，`native-chunks.json` 为 `6fa75059ff66f51c159528c740f618f1f91c044ba7c24cb3f5ec4b44657a72d6`。

#### InfBench 前三题原生配对

原冻结题单的前三题用 `c78836a` 的 TypeScript 摘要树与同环境原生 MemOS OSS 完成配对。**2/3** 对共同有效，摘要树平均 F1 为 **5.48%**，MemOS OSS 为 **9.56%**（**−4.08** 个百分点，0 胜、0 平、2 负）。首题的原摘要树在形成时失败，保留为无效。独立进程离线复判全部 **5** 个原生分数。首题形成修复后另行补评。

`ts-infbench-memos-verified-prefix.bnRA3zBA/infbench.json` 的 SHA-256 为 `831ee649eaf1f351772f5f92347f90eac6844bdefa3e7e31db7bae092b87e3d7`，同目录 `graded.json` 为 `6f2dfc152f3f5955b7ef995166077335b5bc7f404bec66f0b2fcb262c4e10bd7`。

#### InfBench 第 4 题原生配对

24 按原 100 题冻结开发题序单独提交第 4 题。TypeScript 摘要树与原生 MemOS OSS 共享 Qwen、160 条检索上限、48,000 字符预算、原生答题模板和判分。该题 **1/1** 对有效，两份原生判分均独立复算。

| 交付 | F1 | 精确率 | 召回率 | 实际入模字符 | 答题终止原因 |
| --- | ---: | ---: | ---: | ---: | --- |
| TypeScript 摘要树 | 4.32% | 2.33% | 30.30% | 30,932 | `length` |
| 原生 MemOS OSS | 14.74% | 8.33% | 63.64% | 47,990 | `stop` |

摘要树相差 **−10.42** 个百分点。离线用已记录的 11 次摘要响应复原了实际入模，证据链覆盖全部 **23** 个原始分块，其中 **1** 块直接以原文交付。依次尝试将每个摘要节点完整替换为对应原文，所有替换都超出剩余预算。复核未发出额外模型请求。

`ts-infbench-native-window04.beslRK97/independent-native.json` SHA-256 为 `0a0242a4a17c990aea278ca312f5a659f1b98f9c15f27fce971bef4138d8e731`，同目录 `delivery-diagnostic.json` 为 `feaf488eaacdcaf84d19cad575c877cf5fa086f3d2adb6273576e9887f8631a0`。

#### InfBench 摘要节点的原文摘录消融

在 24 上沿用 `29901d2` 的 TypeScript 摘要树及原有生成、原生答题与判分配置。候选按冻结种子散列，从已归档的公开开发历史里依序取四份有摘要的历史，和上节同环境 MemOS 配对的前四份历史没有重叠。两臂共享同一份已形成的摘要树。摘录臂把交付后剩下的 **48,000** 字符预算均分给交付摘要覆盖的原始分块，依原顺序在相应摘要后附上原文开头，保留证据引用及位置顺序。选材仅使用分块正文、摘要证据链和预算。答题和原生裁判的提示词保持原样。

| 交付 | 共同有效 / 计划 | 平均原生 F1 | 实际入模字符范围 |
| --- | ---: | ---: | ---: |
| 摘要树 | 4 / 4 | 7.59% | 28,512–36,252 |
| 摘要树加原文摘录 | 4 / 4 | 19.13% | 47,952–47,980 |

摘录臂高 **11.54** 个百分点，逐题 **3 胜、1 平、0 负**。共 **8** 个回答到达同一生成上限，仍取得完整官方判分。独立复核按固定摘要响应及官方分块复原 8 份入模请求，并逐份重放原生判分。这个小样回答的是原文摘录相对摘要树的收益。另取散列顺序的后续八份独立开发历史沿用原协议复测，默认交付仍使用摘要树，正式留出保持封存。

原生试验目录为 `ts-infbench-tree-source-excerpts-screen.VvnFzYkr`。离线独立复核见 `ts-infbench-source-excerpts-verified.chrThOVz/verified.json`，原始计划 `plan.json` SHA-256 为 `6d10095c7459adddde0030995427e8e337edbd0130fef2437f05fd18047540f7`，`native.json` 为 `93de64a19517545062f5b6753effd79398d689bc50cef7a399a71e92cd9331c0`。八份开发历史的复测目录为 `ts-infbench-source-excerpts-transfer.Sa4CCLnH`。

按同一冻结散列顺序取后续八份历史，用同一摘录规则和原生评估协议重答。**8/8** 对共同有效，离线复核重新构建 **16** 份入模请求并逐份复算原生判分。平均 F1 **44.06%→45.59%**，增加 **1.53** 个百分点，逐题 **4 胜、0 平、4 负**。入模字符范围分别为 **28,105–45,145** 和 **47,869–47,997**。摘要树的 **7/8** 个回答和摘录方案的 **8/8** 个回答到达同一生成上限。八份历史的平均收益低于首轮四份历史。

`ts-infbench-source-excerpts-transfer.Sa4CCLnH/verified.json` 的 SHA-256 为 `c2bb5049d75e94da462be858b8f6b73362f78acbd778e5bf87063f983e17abd0`，同目录的 `plan.json` 为 `43beab78ce41cd33f751dc4bd2db1cc6ffedc81f7451c635640c228738e8a307`，`native.json` 为 `273ef53c37f5dd8a24780c5d39cfde060b4bddf80a8aec3cf5cc8a061f3a95a9`。

#### InfBench 第 5 题原文摘录与原生 MemOS 配对

在 `50f0d98` 上通过正式评估入口选择 `ts-ordered-tree-with-excerpts`。离线核对确认这个入口逐字复现前述四份公开开发历史中的摘录交付。配对按原 100 题冻结开发题序取第 5 题，两臂共享 Qwen、160 条检索上限、48,000 字符交付预算、1,200 token 作答上限和原生裁判。候选用有序摘要及来源原文开头重新构建交付，沿用原生作答提示词。

| 交付 | F1 | 精确率 | 召回率 | 实际入模字符 | 答题终止原因 |
| --- | ---: | ---: | ---: | ---: | --- |
| TypeScript 摘要树加原文摘录 | 51.66% | 38.89% | 76.92% | 47,999 | `length` |
| 原生 MemOS OSS | 18.18% | 11.11% | 50.00% | 47,967 | `stop` |

**1/1** 对共同有效，摘录方案高 **33.48** 个百分点。独立复核重建两臂的实际入模并逐份复算两次原生判分。当前结论限于这道公开开发题与该配置。第 **6–8** 题以同一策略按原冻结题序排队，待对应检索落盘。八份开发历史的摘要树内部复测已完成。

回执目录 `ts-infbench-native-window05-excerpts.RDOiIqrN` 中 `verified-inputs.json` 的 SHA-256 为 `b2793716f16f1081311752987643a959aa4521c2b001041997e1775996bc576a`，`infbench.json` 为 `bf50f35957492a72c4c56e4b2eb9774f73e1b2cc5f8e56372283772a531b7c7f`，`independent-native.json` 为 `f152f225db552cfb794389ea55a3bc8cd05d8e6325d243ec7a53f1f0b2e54aca`。原第 6–8 题队列在评分前拆分，允许已完成原生取证的第 6 题先行评分。第 7–8 题继续按原冻结顺序等待原生检索。

第 **6** 题使用已修正证据链顺序的 `4d08303`，按同一原生评估协议独立配对。**1/1** 对有效，双方 **2** 项原生判分均已复算。摘要树加原文摘录 **F1 50.00%**，MemOS OSS **36.92%**，差 **+13.08** 个百分点。两侧实际交付为 **47,948** 与 **47,988** 字符。摘录臂达到生成上限，MemOS OSS 正常停止。

`ts-infbench-native-window06-fixed.3dY1BjOa/independent-native.json` SHA-256 为 `80d3a901aaad47cbc4c659d8a375f30d7676354c0d3e115a47593022aa1c583d`，同目录 `infbench.json` 为 `e791fe111f6dc3885f8b46d0856cc57621c9615254be763238b4e6789178f25b`。第 7–8 题队列为 `ts-infbench-native-window07-08-fixed.mHY4ZcDe`。

第 **7–8** 题同批取得 **1/2** 个共同有效配对，独立复算 **3** 个原生分数。第 **8** 题的 TypeScript 摘要树加摘录 **F1 39.44%**，MemOS OSS **0%**，相差 **+39.44** 个百分点。第 **7** 题候选在形成时报错，MemOS OSS 的单侧 F1 为 **14.37%**。回放第 7 题已保存的 **10** 个摘要响应后，下一次摘要输入长 **34,758** 字符，归档中无该次响应。已在独立目录按原协议恢复第 7 题，保留已有的第 8 题有效配对。

第 **7** 题按 `4d08303` 的同一配置补齐形成，摘要树构建共记录 **25** 份摘要响应。恢复配对 F1 为 **19.96% 对 14.97%**（**+4.98** 个百分点）。第 **8** 题两臂与原有效记录逐字段相同，第 **7** 题最初的失败配对仍保存在尝试记录。独立复判覆盖 **2/2** 个共同有效配对、**4** 份原生分数，平均 F1 **29.70% 对 7.49%**（**+22.21** 个百分点，2 胜、0 平、0 负）。第 **9–10** 题沿用同一冻结题单、`4d08303` 运行器和 160 条上限。第 **9** 题取证完成后，调度从同时等待两题改为按原题序逐题启动。第 **9** 题的预检验证了前八条原生检索逐条一致、原生预算与判分参数一致，并确认本题无检索排除。原等待进程在尚未派发评分时完成交接，第 **9** 题已启动原生配对，第 **10** 题在其原生检索落盘后启动。新目录 `ts-infbench-ready-native-window09-10.HJbXODbt` 的 `plan.json` SHA-256 为 `90f6f62a3ed55acb24dd789f0b36b2ddb3dcce516e59427282a7a56d80135f3f`，第 9 题的 `verified-inputs.json` 为 `f0ba8604883dcabad494c0c93010d0f20828ab455b34242c616451084814c88e`。

恢复目录 `ts-infbench-window07-formation-resume.ixniKIev` 的 `resume-verified.json` SHA-256 为 `a5fe9bf624b3942f4ee8880af5dad0174fdc2b41e89302e82b4dbab0bbd0a1d2`，`independent-native.json` 为 `62d1b4cce735ef2aa04e34abda466c43bd06f737402325516e372f0cf6c756fa`。

`ts-infbench-native-window07-08-fixed.mHY4ZcDe/independent-native.json` SHA-256 为 `b0daaaae5effc2781ab0b364c6d7bf2cf9171b03f53bc7f2ddaa1e8c75d6a3ff`。形成回放 `ts-infbench-formation-diagnosis-window07.SLzZAkL5/verified.json` 为 `a33be540848e5b1e68a77bb168b6bc882bd9e27d4e3a834b582bb93f6a3ab5e4`。恢复目录为 `ts-infbench-window07-formation-resume.ixniKIev`。

第 **9** 题首次运行在候选形成阶段终止，**0/1** 对共同有效。原生 MemOS OSS 的单侧 F1 **15.46%** 已独立复判。用同一依赖从 **62** 个原始分块离线复放，核验了已保存的 **1** 次摘要响应。后续首个未保存响应的摘要请求长 **31,451** 字符。恢复在新目录 `ts-infbench-window09-formation-resume.8b0SSQ0N` 按原协议复用已有响应并继续评估。该目录 `verified.json` SHA-256 为 `b0a0946fea02bb0803334b4e85422f7f568c77c2ef6bb4d12c9b0d295e05339b`，`recovery-plan.json` 为 `67e393be0df6e75d942287cc2903eba9b697ddade4f76a25f1075b2f05d492fe`。第 10 题继续等待原生检索。

第 **9** 题第二次运行在形成阶段退出，仍为 **0/1** 对共同有效。该次原生 MemOS OSS 单侧 F1 **16.22%**，独立复算回执 `ts-infbench-window09-formation-resume.8b0SSQ0N/question-009/independent-native.json` SHA-256 为 `4a0d226e3cc8dc823034ecc66a59dfa32fe5304bd0e2cd5086bf5455d38e6489`。最新离线复放逐一核验 **19** 次已保存摘要响应，定位下一条尚无响应、长 **32,069** 字符的原摘要请求。复核 `ts-infbench-window09-second-replay.8RZDyeav/verified.json` SHA-256 为 `de0501bbc3506c57751511bf4715b726824b3f2f8d24179ebcfcbb2977e9282a`。从该断点按原冻结协议在 `ts-infbench-window09-verified-continuation.Y2yWY5QG` 启动续跑，保留此前两次尝试。

第 **9** 题续跑完成，形成日志共保存 **46** 份摘要响应。独立复判 **1/1** 对有效，TypeScript 摘要树加原文摘录 F1 **59.73%**，同批原生 MemOS OSS **17.31%**（**+42.42** 个百分点）。双方生成终止原因均为 `stop`，使用原冻结模型、48,000 字符预算和 160 条检索上限。`ts-infbench-window09-verified-continuation.Y2yWY5QG/question-009` 内 `infbench.json` 的 SHA-256 为 `8deb0da1c774ad6dd719a032b5ac6ec06e0ff383022c17875177c3e3b4ec2e70`，`independent-native.json` 为 `932abd230077c05bb6b5ca9c5f036dae336e3f196e8968d146c852f1df4c4f00`。该回执保留两次形成失败的尝试。

第 **10** 题完成原生检索后的首轮配对，在候选生成答案前因形成阶段 `RuntimeError` 中止。**0/1** 对共同有效，同批原生 MemOS OSS 单侧 F1 **5.97%**，生成终止原因是 `length`。以原分块依赖和冻结协议离线回放 **131** 个原始分块，核验了现有 **107** 份摘要响应。下一条摘要请求的输入为 **4,467** 字符，记录中缺失响应。按同一评估协议、原生提示、模型、48,000 字符预算和 160 条检索上限，已从该断点在 `ts-infbench-window10-verified-continuation.5JL2DW4a` 启动续跑。

本次续跑保留原 **107** 份摘要响应并新增 **12** 份，随后再次在形成阶段收到 `RuntimeError`，共同有效仍为 **0/1**。同批原生 MemOS OSS 正常结束，独立复判单侧 F1 **12.24%**。离线按原分块和请求顺序重建 **119** 份已保存交换，下一条未完成的摘要请求输入为 **11,517** 字符。独立判分 `ts-infbench-window10-verified-continuation.5JL2DW4a/question-010/independent-native.json` 的 SHA-256 为 `9774965ba544a045db7987f54cc89765ef9af0f1df7d1a01dc1018b2707adbb4`。断点复判 `ts-infbench-window10-formation-replay-after119.ZrLfAmEq/verified.json` 为 `c59351c4e18130c2ac41bd361814417d8620f11345b92221ca700bb8c155449e`。续跑目录为 `ts-infbench-window10-verified-after119.eqq2SCLr`。

首次作答回执 `ts-infbench-ready-native-window09-10.HJbXODbt/question-010/infbench.json` 的 SHA-256 为 `53dc2a9164b8ad5a1ac301cdf22d09b8fb6efe7b3f6ff13698c583f674e59ad3`。离线回放 `ts-infbench-window10-formation-replay.QvaBY4xD/verified.json` 的 SHA-256 为 `d8e334f09f8fd1eb0c3c22b8b2748cc119d798add961eaa07f74524aa5b30260`。

#### InfBench 摘要传输重试与第 11 题原生配对

摘要树评估入口复用配置候选的共享生成重试。连接错误和 HTTP **502／503／504** 允许原请求最多以 **3** 次传输尝试完成，沿用每次请求的共享生成准入。模型、摘要请求、初次 **1,024** token 和 TypeScript 文本截断后 **2,048** token 的原上限均沿用。失败请求不写入摘要检查点。新协议记录重试设置，旧批次仍按原检出复判。

原第 **10** 题延续批次复判 **0/1** 对有效，TypeScript 形成返回 `RuntimeError`，摘要检查点仍有原来的 **119** 份响应。独立复核 `ts-infbench-window10-verified-after119.eqq2SCLr/question-010/independent-native.json` 的 SHA-256 为 `67c495a12d87297cee4e8663a4c733fd92d0d8091e587ceb1db2607462d1129b`。在传输重试回移植 `2128ddf` 上用原 **131** 个输入分块复跑全部 **119** 份已保存响应，首个待生成请求的指纹及 **11,517** 字符长度仍与原离线回放一致。回放的模型调用数为零。完成核验后，在新目录绑定摘要检查点，沿用原生检索、提示、题序和共享限流开始配对。首次预检因旧版与新版使用的运行器摘要字段未登记而退出，没有模型调用。第二次按两个实际运行器文件摘要完成核验。

回执 `ts-infbench-window10-summary-transport.B7Rnovae/plan.json` 的 SHA-256 为 `ae044ab1949bb5a511d43143489cc3647cd7c736411159f2554c8a9f2da15dc6`，同目录 `verified-inputs.json` 为 `f9b442c2d19740b0301d488bbad4f8b5cb897da015552d8027a4c34451c29f2e`。

主线候选 `598f253` 及基于原 InfBench 评估提交 `4d08303` 的回移植 `2128ddf` 在 24 的 Node **24.11.0** 验证。**14** 条合成原始来源的同一形成请求在注入一次连接失败后由 **2→3** 次传输尝试完成，仍只保存 **2** 份响应。正常与故障恢复后的正文、来源链、请求参数均一致，离线重放结果一致。项目相关测试 **19** 项通过。扩展本地回归比基线增加 **3** 项通过，双方有相同的 **17** 项失败。远端复核回执分别为 `ts-infbench-summary-transport-verify.MZ9Mt8K5/verified.json`（SHA-256 `c8bc290fb7135d9ba688835836322765556a7737e62946a5cf318b2bd754801e`）和 `ts-infbench-summary-transport-verify.FjSvH4MV/verified.json`（`4168405472cdcf061f59ea06d009fe22ed95fec6ce1c3375130fa14d95b43ef0`）。

原生取证主队列已落盘原冻结题序的前 **12** 条检索回执，原先 **10** 条和对应历史逐字段一致。第 **11** 条通过原生出站查询摘要、完整历史和存储核验，`2128ddf` 按原题序、同批原生 MemOS OSS、原生提示及共享限流开始配对。复核目录 `ts-infbench-window11-summary-transport.LfqnhUW8` 中，`plan.json` SHA-256 为 `23026d1bc84f0d57b280b58a64231de9fb13d547de1feeeca290784fa7cd5a49`，`verified-inputs.json` 为 `8f0e158e0e62d7258cf1c37e60a3d096f8b2670e4955c6cdaf3b8c6114faa805`。当前独立预检覆盖原 **100** 题冻结题单中的第 **11** 题。

第 **11** 题此次配对在 TypeScript 形成阶段以 `RuntimeError` 中止，**0/1** 对有效。原生 MemOS OSS 单侧 F1 **5.13%**。用原评估器和题单离线重放该历史的 **89** 个输入分块，逐一核验归档中的 **64** 份摘要响应，并定位下一条请求。离线回放发起 **0** 次新模型调用。独立复判 `ts-infbench-window11-summary-transport.LfqnhUW8/independent-native.json` SHA-256 为 `263cbbe51f2262af88466fccff6a24776f241c57e796e7241508c0e196316a4a`，恢复边界 `ts-infbench-window11-formation-replay.lbb3r416/verified.json` 为 `1256f5407717de95d55d29919550b60eab864369ed260e6bff6d2a3366ef2c8c`。

第 **11** 题在同网关复测下一条摘要请求，**1,024** 与 **2,048** token 两档均以 `length` 结束，请求指纹一致。按第 **10** 题已通过验证的 `ecdec27` 路径，隔离补跑仅在原两档截断后重试 **4,096** token。原 **64** 份摘要响应和冻结原生检索完全复用。远端使用确定性回归夹具核对输出上限、摘要提交与断点回读，预检通过后已开始原生配对。复测 `ts-infbench-window11-summary-boundary.Joc8tWRs/verified.json` SHA-256 为 `c10c277073ae29e6a3bc940e378d4e53bfa0b9825d7ccfdea95bbcc26bd3482e`，补跑 `ts-infbench-window11-length-recovery-v2.2fXUyIYZ/verified-inputs.json` 为 `d3eff2c4ae56e8b02a8371f18fce114e810b39a0de11bad593e714443085713f`。

补跑已越过原 **64** 份摘要之后的断点。固定快照逐条核验 **68** 份摘要请求与响应摘要，前 **64** 份逐份一致，原来未完成的请求现已落盘。此时原生配对仍在执行。断点回执 `ts-infbench-position11-boundary-confirmed._xhowp5l/verified.json` 的 SHA-256 为 `0afd8c62b269991c6678cd9d8454154d498a300ce76027b807013d1447a16142`。

第 **11** 题补跑累计保存 **84** 份摘要响应后完成形成和原生配对。**1/1** 对共同有效，TypeScript 与原生 MemOS OSS 的 F1 均为 **0%**，两臂作答均以 `stop` 结束。双方两项原生分数已复算。原始失败尝试保留独立回执。复核 `ts-infbench-window11-length-recovery-v2.2fXUyIYZ/independent-native.json` 的 SHA-256 为 `0f2609ef72b53f097256ad0567647498f355efc9f9ca268e5579fe4e00245412`，原生评分 `infbench.json` 为 `62f7d37d0050691100d5bd37794576c6ad4c5dc0ff0691e5c2121308d7babaf7`。

第 **12** 题的原生 MemOS OSS 通过形成前存储探针，写入 **22** 条原文期间保存 **46** 份生成和 **185** 份辅助模型收件，随后遇到 `ReadTimeout`。单题原生取证已在 `ts-infbench-window12-native-timeout.w2ZrZNMd` 启动，沿用实际取证提交 `8a599b1`、MemOS OSS 2.0.36、原镜像和共享生成限流，核对原工作进程契约后进入形成。前两次预检因队列声明提交、基础检出与实际取证提交不同而退出，退出时均未发起模型请求。新计划分别绑定三者和实际入口源码。补跑 `plan.json` 的 SHA-256 为 `17232d030e01f2ca1cb7c7afa540a134100e4416bb4beb3f22ec61c25186f746`，`worker-contract.json` 为 `43b4b3a326b77763ca4425a9dfc67f68d82d8af0100127b7a516016475ec9a7b`。

第 **10** 题的 `2128ddf` 补跑已结算 **0/1** 对有效。预检重放原 **119** 份摘要响应，首个待生成请求与先前一致。实际配对的候选仍在该处返回形成 `RuntimeError`，摘要检查点停在 **119** 份，候选作答和判分调用均为 **0**。原生 MemOS OSS 单臂 F1 为 **12.24%**。配对复判 `ts-infbench-window10-summary-transport.B7Rnovae/independent-native.json` SHA-256 为 `78ba1376aea2384c50975f0b45fde4c606d2e305b471bc8e01e4f0755aa018c9`。隔离诊断 `ts-infbench-window10-generation-probe.RsanBR7w` 已按同一请求与共享限流进入生成，记录响应状态和原生异常类别。

第 **10** 题的隔离诊断重放原 **119** 份响应后，对同一条 **11,517** 字符的摘要请求使用原模型和共享限流。**1,024** 和 **2,048** token 两次都返回 `finish_reason=length`，收到 **4,965** 和 **9,967** 字符的截断正文，最终抛出 `TruncatedTextError`。诊断未接受摘要，也未执行作答或判分。回执 `ts-infbench-window10-generation-probe.RsanBR7w/verified.json` 的 SHA-256 为 `9e77634c3fead93e6dd0639113dd6bd121e4891c327993a131ca9e93fb44a1a8`。

评估适配器 `99d2be5` 的选配 `--summary-retry-truncated-text` 只在两档 TypeScript 摘要输出均因长度截断时，使用 **4,096** token 上限再执行同一请求。评估沿用原摘要提示、模型、传输重试及准入、检索和交付预算、答题与原生判分。该选配写入评估协议，检查点只保留成功摘要。主线候选的本地回归 **25** 项通过，冻结回移植 `ecdec27` 的本地回归 **22** 项通过。首次远端预检因隔离环境缺少 `pytest` 退出，退出前没有运行模型。改用标准库进行远端离线回归后，`ts-infbench-window10-length-recovery.a1C0zLEU` 已通过 **119** 份原请求重放和首个待生成请求指纹核验，进入原生配对。`plan.json` SHA-256 为 `25bfde3a2a98e174dd38eb0c7489ec64858f27f695b1096b0a31d72dd5f3d23c`，`verified-inputs.json` 为 `0dadfd8e6cd8ab37ba58aeb7f44ce994519db9dfc1d71f6e883504cb3b13dcb8`。

第 **10** 题在冻结回移植 `ecdec27` 上完成配对。候选使用 **119** 份已核验摘要从断点继续，最终保存 **125** 份有效摘要。**1/1** 对共同有效，独立复算双方两项原生判分，TypeScript 摘要树加原文摘录 **F1 47.06%**，同题原生 MemOS OSS **0%**。两臂作答都以 `length` 结束，均返回可评分正文。补跑原生评分 `ts-infbench-window10-length-recovery.a1C0zLEU/infbench.json` 的 SHA-256 为 `494ffcc9ae003958120336b4f7a7a961aff0ac47f4b9dff513e83c5866cd08b0`，独立复判 `independent-native.json` 为 `47aa2ae47bac609ce5461a3ab9b2accefa85de4cbc833577fc8fff515dd5d96d`。

第 **12** 题的 MemOS OSS 检索补跑已核验通过。新检索保留原题和历史，派生检索回执中前 **11** 题与原快照逐条一致。独立取证 `ts-infbench-window12-native-timeout.w2ZrZNMd/verified.json` SHA-256 为 `a9243c1381d2a73d91a0f70c0d69aa88f2afc566ada82da551c6e73ee2eef7c6`，派生 `derived-reference.json` 为 `268aafda96da006303efd84a4c97782fe1306b6fe0b45d7abe92770a3b2aacae`。TypeScript `2128ddf` 和同题原生 MemOS OSS 已进入配对。配对目录 `ts-infbench-window12-summary-transport.uR2ZRipV` 的 `plan.json` 为 `289098e30094b18baed9099ef01cbd6f3bdb847dc99a3def3e1ddc3c9a8df46a`，`verified-inputs.json` 为 `18c08cbbd44327ccb9d609e94e998f837a48e2c46d5727ca0f925ef812c5893d`。

第 **12** 题使用冻结的 TypeScript `2128ddf` 和已核验的原生 MemOS OSS 取证回执完成配对。候选摘要树保存 **11** 份有效摘要，双方均正常 `stop`。**1/1** 对共同有效，TypeScript 摘要树加原文摘录 **F1 19.92%**，同期原生 MemOS OSS **13.70%**，差 **+6.22** 个百分点，两个原生分数均已独立复算。`ts-infbench-window12-summary-transport.uR2ZRipV/infbench.json` 的 SHA-256 为 `040983a15c410f55f0d2fd9121d0a7b00a1a534463a768137ed0a11ddd4114a5`，同目录 `independent-native.json` 为 `9f820ee3619a2fea5173476c26a33c822f9ca3e8eb3c3498b67485cedcec8d64`。

#### InfBench 按字符预算组织摘要分组

当来源条数已达标而正文仍过长时，按条数分组会频繁合并两个相邻节点。TypeScript 选配 `groupByCharacterBudget` 用交付字符量与字符上限共同确定每轮分组宽度，同时继续核对相邻顺序、访问范围、每次生成前的精确来源和最大输入。评估入口通过 `--summary-group-by-character-budget` 记录装配，摘要请求模板及预算沿用原协议。

24 在第 **9–11** 题的三份冻结公开开发历史上，使用固定合成摘要比较默认分组和字符预算分组。每份历史的完整来源依次为 **62、131、89** 个原始分块。摘要请求数分别 **30→6、65→13、83→9**，合计 **178→28**。最大单次输入由 **66,357** 增至 **179,583** 字符，在既有 **180,000** 字符容量内。两种分组均通过完整来源链和交付预算核验，复放无模型调用。真实作答质量及端到端时延继续用原生配对衡量。

主线试验提交 `4f88e46` 和基于 InfBench 冻结引擎的回移植 `50915e4` 得到一致回放结果。24 的原件 `ts-infbench-summary-character-replay.gB7KGs6v/verified.json` SHA-256 为 `8ffda8770b90c33798a70c3d40261f9a0f821d659ddc64deb3bbc75861c394b2`，回移植复核 `ts-infbench-frozen-character-candidate.XzgvfHpZ/verified.json` 为 `0ff5ba32912e6f8f65ec4634e66efd1d5c988114cf7717c326defbdc78347552`。本地 TypeScript **57** 项测试、Python SDK 和跨端集成 **451** 项测试（含 **80** 项子测试）及 MemoryAgentBench **21** 项评估测试通过。

原生配对队列 `ts-infbench-native-character-13-15.VdMLequv` 固定原 `2026-W53/dev-pool` 的第 **13–15** 题。默认分组和字符预算分组均使用同一冻结 TypeScript 检出，按相同题序分别和原生 MemOS OSS 配对。原生检索收件、提示、模型、官方判分、交付预算和共享生成限流沿用原协议。两种分组的运行先后按题序交替。控制器已确认启动，等待第 **13** 题原生检索。其 `plan.json` SHA-256 为 `b300fb7abda86215b4fb08f9cad89b260195c27469279ed2a3eef73d0c4ab2bb`。

第 **13** 题两种分组使用同一份原生 MemOS OSS 检索和原题。字符预算分组 **1/1** 对有效，候选 **48.42% F1**、同批原生 MemOS OSS **11.76%**，相差 **+36.66** 个百分点（1 胜、0 平、0 负）。默认分组在候选形成阶段发生 `RuntimeError`，**0/1** 对有效，原生 MemOS OSS 单侧 F1 **11.76%**。字符预算配对与默认配对的独立复核分别为 `ts-infbench-native-character-13-15.VdMLequv/question-013/character_budget/independent-native.json`（`704cf10a72ce497d12336d73f3a7e67e94f3c3552804847f87630735ccf3baa1`）及同题 `default/independent-native.json`（`5fa600419869a71008a35b12f22a6bb2ae27d74ba32df8d2f7ee5f64788b9442`）。

第 **14** 题的两种分组均独立复判为 **1/1** 对有效。字符预算分组在 **5** 次摘要后取得 **42.78% F1**，同次原生 MemOS OSS **17.48%**（**+25.31** 个百分点）。默认分组在 **33** 次摘要后取得 **5.71% F1**，同次原生 MemOS OSS **19.63%**（**−13.91** 个百分点）。两次配对的原生检索与输入核验均一致，作答各自生成。字符预算分组的候选作答以 `length` 结束，官方判分使用实际归档正文。检索 SHA-256 为 `37e290d92b659c85e6542dfba86110991b5d38fef89be3dc576a366225f53c57`。独立复核 `ts-infbench-native-character-13-15.VdMLequv/question-014` 下 `character_budget/independent-native.json` 为 `909f791224ed4b772540ba42e5d0df8eea97615bef5ecac18e41a7f03978bb8f`，`default/independent-native.json` 为 `3ce8ff00a523bb30f5679890f8a9785a069131f75abc1ec15d811b28cc606294`。

第 **15** 题字符预算分组取得 **1/1** 对有效配对，候选在 **26** 次摘要后作答，原生 F1 为 **60.55%**，同批原生 MemOS OSS 为 **5.32%**（按未舍入分数 **+55.24** 个百分点）。默认分组在形成阶段触发 `RuntimeError`，**0/1** 对有效，原生 MemOS OSS 单侧 F1 为 **11.24%**。两次配对使用同一原生检索归档，检索 SHA-256 为 `780004a30a4e927e89514ec1b16e8ee075663ebf602535865ebc389cbc17c62b`。

第 **13–15** 题原批字符预算分组 **3/3** 对共同有效，平均 F1 **50.59% 对同批原生 MemOS OSS 11.52%**（**+39.07** 个百分点，3 胜、0 平、0 负）。原批默认分组 **1/3** 对有效，第 **13** 题的隔离形成重试另行报告。控制器 `ts-infbench-native-character-13-15.VdMLequv/progress.json` 的 SHA-256 为 `8e9a9f11ea4c36d629cf9d65139ceef7abdbd9a50191fc743fceacfb0adb88c1`。同目录 `question-015` 下 `character_budget/independent-native.json` 为 `f28de922f1f6fc58fed2c1f4ffb5dc1b378c98afe33c151d70eccfbe91d4bd3a`，`default/independent-native.json` 为 `3c13d2f53853e250d607bb96f4939b15fecaf9b322eb3b7fba482aacba576c5d`。

第 **15** 题的默认分组形成回执已离线重建。对 **182** 个冻结原始分块逐条回放 **171** 份已保存的摘要响应，定位首个未完成摘要请求，输入 **12,567** 字符，请求摘要为 `d7f0d6144a14e2333bc4d695f1ecf65110bc4dc0f9ea44c07fca2278d391971b`。零新增模型调用复核 `ts-infbench-window15-default-formation-replay.OEZqSkDi/verified.json` 的 SHA-256 为 `0536afb39082e60f02b94c4bb023ce9c7b35b590bd951f9c41b737b5df09115d`。

第 **15** 题第 **172** 次摘要请求按冻结模型、原提示和共享限流隔离复验。两次请求的消息摘要一致，**1,024** 和 **2,048** token 均以 `length` 结束，分别返回 **4,160** 与 **8,415** 个字符。形成入口拒绝这两份被截断的摘要。此次复验只调用 **2** 次摘要生成。目录 `ts-infbench-window15-default-summary-boundary.xzocb0Z0` 的 `verified.json` SHA-256 为 `ed874dd15be728c61a516345f98f7b01ae25bba797fc29de4cd77cd49e509dfb`，`generation.json` 为 `5e80207deb92c6f036308ec652c8f2d45cf64d036ee2a92418a1e2dd7826e647`。

第 **15** 题默认分组以回移植 `274ff2e` 隔离补跑。预检复放原检查点的 **171** 份摘要并再次定位同一条未完成请求，原生检索归档、题序、提示、评判与共享限流均核验通过。回归验证前两档均遇到长度错误时才按原请求尝试 **4,096** token。预检与回归的新增模型调用为 **0**，补跑已进入原生配对。目录 `ts-infbench-window15-default-length-recovery.KiJ4FNlv` 的 `plan.json` SHA-256 为 `7cb1f87afa0755da4bfd1501fbf3dafec5f9ec0bba59d43a2818acdeea1fa76f`，`verified-inputs.json` 为 `28f48a0e68bebbeb7e792b7c3d052a474c40195c749b1e1cb3bfb3aaab163c4c`，`remote-regression.log` 为 `43760fb288e7120cbedd57dcecf0597d61daab47636cd76e531ba8bc19dfa7bf`。

第 **15** 题默认分组的隔离补跑已完成 **1/1** 对有效配对。冻结检查点的 **171** 份摘要逐条保持一致，本次在累计 **175** 份摘要时完成形成。候选 F1 **63.16%**，同次重答的原生 MemOS OSS **17.69%**，按未舍入分数相差 **+45.46** 个百分点。候选以 `length` 结束，保存的文本和对照的原生作答均通过逐题判分复核。两种分组各自的同期对照分数见相应回执。

`ts-infbench-window15-default-length-recovery.KiJ4FNlv/independent-native.json` SHA-256 为 `00b01fa2d1c07741d960241db3a5613e62ae28e35ecf17c32a38dabbff1c50d1`，同目录 `infbench.json` 为 `0cf333de3cf5121f7c708020ca1e3aaf92a5689ce38de5a4beea94a53eea0e4d`，完成后的摘要检查点为 `45180f0291bb3d1735a24de8f38103a147d2548ecebb7e77695c73b5ee8e2a07`。

继续冻结原题序第 **16–20** 题，两种分组均使用同一 `274ff2e` 检出与有条件的 **4,096** token 摘要重试。试验保持原生提示、模型、检索协议、交付预算、评分和共享限流，按题序奇偶交替两个分组的先行顺序。控制器 `ts-infbench-characters-16-20.WsB5z6js` 已启动，等待第 **13–15** 题控制器终态以及后续各题原生检索。计划 SHA-256 为 `7fc8dfdf711485d7275f8d13a2c8d58ee981b18f0ed28efddce6e3b120fb704a`。

第 **16** 题字符预算分组完成 **1/1** 对有效配对。TypeScript `274ff2e` 的 F1 为 **48.98%**，同批原生 MemOS OSS 为 **18.25%**，差 **+30.73** 个百分点。候选作答以 `length` 结束，归档正文与对照作答均通过官方 F1 复判。两种分组的离线输入核验逐字段一致。目录 `ts-infbench-characters-16-20.WsB5z6js/question-016/character_budget` 下，`independent-native.json` 的 SHA-256 为 `befed48cee0877b11eaff20025cc6875b8f62bf47a894e1cf6c3a9df811dd0a3`，原始 `infbench.json` 为 `f3c6938dba64645a567f8aa1e248682af5e79aa236aba81dae3b01103cad6434`，`verified-inputs.json` 为 `7728231becf0bfe39f81d9b61c3df17e952846920b8bb315e7fdb7d63f6eafa1`。

第 **16** 题默认分组也完成 **1/1** 对有效配对。TypeScript `274ff2e` 的 F1 为 **19.83%**，同批原生 MemOS OSS 为 **19.35%**，相差 **+0.48** 个百分点。两臂以 `stop` 结束，归档作答各自通过官方判分复核。默认分组与字符预算分组分别完成 **138、18** 次摘要生成。两次配对复用同一检索回执，各自生成候选和原生对照的答案。控制器已开始第 **17** 题。目录 `ts-infbench-characters-16-20.WsB5z6js/question-016/default` 下，`independent-native.json` 的 SHA-256 为 `8ec3a750830711416e811f4b923e56c7a5dbb70a02a88a7dac6cbd36b3ecbbc0`，原始 `infbench.json` 为 `97b65bedab0f89de3a38e880e0f80d9aa69cc3236348d5ff961ed2df605b5f67`。

第 **17–18** 题续用 TypeScript `274ff2e`。两种分组在这两题各 **2/2** 对共同有效。逐题核对原始评分、原生检索 SHA-256 以及两种分组的预检回执。每次配对各自生成候选及 MemOS OSS 答案。

| 题序 | 分组 | TypeScript F1 | 同批原生 MemOS OSS F1 | 差（百分点） | 候选摘要次数 | 候选停止原因 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 17 | 默认 | 0.00% | 0.00% | 0.00 | 10 | `length` |
| 17 | 字符预算 | 8.62% | 10.47% | −1.86 | 3 | `length` |
| 18 | 默认 | 7.93% | 17.14% | −9.21 | 19 | `stop` |
| 18 | 字符预算 | 26.67% | 21.33% | +5.33 | 4 | `stop` |
| 19 | 默认 | 52.61% | 50.00% | +2.61 | 58 | `length` |
| 19 | 字符预算 | 48.74% | 60.00% | −11.26 | 7 | `length` |
| 20 | 字符预算 | 46.34% | 0.00% | +46.34 | 10 | `length` |

差值按未舍入分数计算。第 **19** 题的两种分组各 **1/1** 对有效，沿用相同的原生检索和预检回执，原生 MemOS OSS 两次均以 `stop` 结束。第 **20** 题字符预算分组 **1/1** 对有效，原生 MemOS OSS 以 `length` 结束，由官方 F1 计为 **0.00%**。

第 **20** 题的默认分组已完成双臂复判，**1/1** 对有效，TypeScript **48.94%**、同次原生 MemOS OSS **0.00%**。对原冻结第 **16–20** 题，两种分组各 **5/5** 对有效，共核对 **20** 项原生判分。字符预算分组平均 F1 **35.87% 对同次原生 MemOS OSS 22.01%**（**+13.86** 个百分点，3 胜、0 平、2 负）。默认分组 **25.86% 对同次原生 MemOS OSS 17.30%**（**+8.56** 个百分点，3 胜、1 平、1 负）。两个 TypeScript 配置的直接逐题比较为 **+10.01** 个百分点（3 胜、0 平、2 负）。两次原生对照分别重新作答。

同目录 `progress.json` SHA-256 为 `7ef9f23c365855e24f70e9095f4f3910d4df01d6fdf2bd0380c1840a22318852`，`question-020/default/independent-native.json` 为 `2d585627ead41f463378163ee9f5dccf006f19103fada3e4ca38867e2ec39d04`，该臂的 `infbench.json` 为 `03952d069e334b8430c59254a440e31f2c4a839ca78e18605068717c265787e6`。

`ts-infbench-characters-16-20.WsB5z6js` 下的回执 SHA-256 如下。

| 回执子目录 | `independent-native.json` | `infbench.json` |
| --- | --- | --- |
| `question-017/default` | `b20a29ea8564d85f4aee2af25ef2cec65f43a89e9ddd0b69395c3d247b0b0cd1` | `a5bfc39993397aafbbeeff31eb181881f25ff8551aa1ce4d5c3ab74278b89f85` |
| `question-017/character_budget` | `c966ee3fe7abe80a9b12c4a948a68c5a15e83056470c64d2a69bf1afcbed9107` | `74f406c13d47d96125038ca559cce521b0b76fad6ca620007311b23624eefb9c` |
| `question-018/default` | `0c74726dcc25df9a32ab098557672e58913a2ca1970ab38b2ec956d53d79356d` | `5ac0a6fb19aa963c4b7124bf99d61e52196f6d8b1c4abc6aa0087b5f139e0b02` |
| `question-018/character_budget` | `3ab15311748a878afe1ff47873ef7e8a310321c24272fd03e807a628423b0681` | `091c28a941ad504508ead0b16db0cf578250f8d77d254cf28775a9fce5dec1b2` |
| `question-019/default` | `dbaf0d4eee02d8b4a043e6892f6fabffac543e081ae9def6d7977e33ec84ca50` | `e6a87265be4431443ad5eb2d58f1ab4ef63c2afa32ff81c46285523b3fbfebfc` |
| `question-019/character_budget` | `47d9b183f2c42cf14d31851fd085714b1931119931741b382a1e0cc0dd835a63` | `f0bf50ee8cba4fb45567b960f30a9ac8e819d2f411dc588757c5ac045d90e3d4` |
| `question-020/character_budget` | `14a493ba1ae864addff9b8703474b8b2823acc55c2a3d1bc92821d1180c21f3a` | `f31e16bf1fdfbceb9aa13101b6756cdb74bba8b732db02d56121e3f687870aec` |

同一字符预算配置 `274ff2e` 已按原 `2026-W53/dev-pool` 顺序启动完整 **100** 题原生配对。候选继续使用 **48,000** 字符交付预算、原生提示和有条件的 **4,096** token 摘要重试。同批 MemOS OSS 使用通过实际出站查询、存储和模型收件核验的原生检索回执。两臂沿用冻结模型、共享生成限流和官方 F1 判分。第 **1** 题通过零作答调用的输入预检，控制器已进入原生评分，逐题保留独立复判和检索排除原因。到达第 **16** 题时等待同窗口的分组消融结算，再继续全池题序。

原生目录 `ts-infbench-character-frozen-dev.vrlxNsLr` 的 `plan.json` SHA-256 为 `fb687f588fb8550f9bf972ab0529872ae64d2585ee71a970ce28080bd9d92513`，同目录 `native.py` 为 `14ab5dcfa9e8e941ef5e46f454a65056d09dfc2b2ab55290747c74f7de700cac`，首题 `question-001/verified-inputs.json` 为 `70c9daa6686a7b4a6548dae15d3f264bfdeeb305507705ac3a2221f82696e5fd`。全池分数待结算。

全池第 **1–3** 题均已独立复判，**3/3** 对共同有效。TypeScript `274ff2e` 的平均 F1 为 **23.60%**，同批原生 MemOS OSS 为 **17.21%**，差 **+6.39** 个百分点（2 胜、0 平、1 负）。三题逐条核对冻结顺序、原生检索及共同有效作答。复判绑定 **6** 项原生判分，复算未新增模型调用。目录 `ts-infbench-character-frozen-prefix03.Z3kjL3Gv` 下，`verified.json` SHA-256 为 `becb20b3ad3bcd7d946e9366eae4d5f4e7fe070e37929af34b4fee2d8f3269b8`，`audit.py` 为 `ea5614a9d95cf1647d8a0a7408ecba23f6fe3010d6217935b38f87013d6a77d0`。控制器按原顺序进入第 **4** 题。

全池继续独立复判至 **10/100** 题，前 **3** 题的输入、原生评分及复判摘要逐项一致，新增 **7/7** 对有效。TypeScript `274ff2e` 平均 F1 **36.30%**，同批原生 MemOS OSS **15.09%**（**+21.21** 个百分点，8 胜、0 平、2 负）。复算核验 **20** 项原生判分，新增模型调用为 **0**。目录 `ts-infbench-character-frozen-prefix10.1VxGNqXK` 中，`verified.json` SHA-256 为 `510b334b0e588a2c068687edc0e00105af68453ce3d84ad4141ff60c625fbb7e`，`audit.py` 为 `9715e9b9e36d80f056f528476519459ae9ddff60e902994c1234f3d66fbce06e`。

全池第 **11** 题通过两臂原生判分复算，TypeScript `274ff2e` F1 为 **19.83%**，同批原生 MemOS OSS 为 **0.00%**。原始协议与前十题一致，前十题的作答、检索和预检回执逐项核对。累计 **11/100** 题已复判，**11/11** 对共同有效，平均 F1 **34.80% 对 13.72%**（按未舍入分数 **+21.09** 个百分点，9 胜、0 平、2 负）。新增模型调用 **0**。目录 `ts-infbench-character-frozen-prefix11.2emhkAFi` 的 `verified.json` SHA-256 为 `09441a341b10bcb9061757d06a3ca56acd3771ce2a7ddaef6ab85a6907a995e9`，第 **11** 题独立原生回执为 `3b2f56d8a610b8462c401d61134868b52d3bc380976ee38232e68918e93b615d`，原始检索为 `d0d1b51af96f53a867ad39d8b8cc7366e67c49f9c636f1f3f50e4b34702263af`。

第 **12** 题的原生检索原因 `formation:ReadTimeout` 归档为排除。隔离恢复后沿用同一模型、题单、候选装配、共享限流和判分，核对该题的个例摘要与原排除回执一致。隔离批 **1/1** 对共同有效，TypeScript `274ff2e` F1 **18.99%**，同批原生 MemOS OSS **13.70%**（按未舍入分数 **+5.30** 个百分点）。第 **13** 题按原队列复判 **1/1** 对共同有效，F1 **5.68% 对 5.42%**（按未舍入分数 **+0.25** 个百分点）。

前 **11** 对的原生评分、实际检索和预检摘要逐项一致。累计 **13/100** 题复判，**13/13** 对共同有效，平均 F1 **31.35% 对 13.08%**（**+18.27** 个百分点，11 胜、0 平、2 负）。合并复核新增模型调用 **0**。`ts-infbench-character-frozen-prefix13.HCvmqtnF/verified.json` SHA-256 为 `f0f92c59409565a9d6e6b1655a6e10adcb0a41e6237e4ec08fcd554ef1af14b8`。第 **12** 题独立原生复判为 `1fe7000899b6b125f70a6f73e0a830ee10f5175a8b9076888536f0361b952cbb`，归档的原排除回执为 `a91d786b2f1cd38da9e499d12702b5deff1b46574276128073dc17679f0e5618`；第 **13** 题独立原生复判为 `b320788a58c42004fba3ecd5060b302fbb66d72911e603e786609f9130bcbfb0`。

字符预算全池第 **14** 题已独立复判，**1/1** 对共同有效。TypeScript `274ff2e` F1 **5.10%**，同批原生 MemOS OSS **21.57%**（**−16.47** 个百分点）。前 **13** 对的判分与输入回执均一致，累计 **14/100** 题复判，**14/14** 对有效，平均 F1 **29.47% 对 13.68%**（**+15.79** 个百分点，11 胜、0 平、3 负）。本次汇总新增模型调用为 **0**。回执 `ts-infbench-character-frozen-prefix14.xiLfeVxj/verified.json` SHA-256 为 `f644b4ebe848482fa68453f37345872f821f064af8490f0f56a9f7b28f0cc9df`，第 **14** 题独立复判为 `0c7bac5d695988ffd03386545b0c3b2357f93dd96c55399b8b16843766455688`。

全池第 **15** 题已独立复判，共同有效 **1/1**，TypeScript `274ff2e` F1 **50.00%**，同批原生 MemOS OSS **13.82%**（**+36.18** 个百分点）。核对前 **14** 对的作答、检索及预检摘要一致。累计 **15/100** 题复判，**15/15** 对共同有效，平均 F1 **30.84% 对 13.69%**（**+17.15** 个百分点，12 胜、0 平、3 负）。汇总新增模型调用为 **0**。原队列在第 **16** 题等待重叠的分组消融。回执 `ts-infbench-character-frozen-prefix15.wwKd5rgx/verified.json` SHA-256 为 `9a56a0cecf9e85bb557c68cc80dd961ac3d9f7958c657f8123d53cdb1c36a114`，第 **15** 题独立复判为 `c22f7386a905286de5899a8d35a5703c2317402ae5f0825fab416d8458966bf7`。

另做同配置汇总，将全池原队列的第 **1–15** 题与分组消融的第 **16–20** 题字符预算臂按原题序合并。逐题核对两批的引擎、装配、完整题单、切片、共享生成限流、原生检索、双臂作答与公开题身份，纳入固定窗口内的全部字符预算配对。**20/100** 道位置已覆盖，**20/20** 对有效。TypeScript `274ff2e` 平均 F1 **32.10%**，各题同批原生 MemOS OSS **15.77%**，差 **+16.33** 个百分点（15 胜、0 平、5 负）。汇总新增模型调用 **0**，全池原队列的独立进度仍为 **15/100**。复核 `ts-infbench-character-matched-prefix20.0JIOa3QO/verified.json` SHA-256 为 `b06d3faaf6bb43ce8221a9dab78d467742b2bafffad4baf85e35876b4e6b91c5`。

全池原队列第 **16–20** 题均已独立复判。前 **15** 对原生回执、检索及输入核验逐项一致，第 **12** 题沿用已验证的隔离恢复。新增 **5/5** 对共同有效，候选 **4** 胜、**1** 负。原队列累计 **20/100** 题已复判，**20/20** 对共同有效，TypeScript `274ff2e` 平均 F1 **31.90%**，同期原生 MemOS OSS **12.63%**，按未舍入分数相差 **+19.26** 个百分点（16 胜、0 平、4 负）。本次汇总新增模型调用 **0**。目录 `ts-infbench-character-frozen-prefix20.HSFgN2Qx` 的 `verified.json` SHA-256 为 `04ae83a04f6975d94e7e6ffd7e7300a720ac9bd9afb5983121f752ed210d5f5c`，`audit.py` 为 `56ab7cd26cce5ca575166e8faae2e3067a306ee8173b1b3c178ffc6cde687b99`。原队列继续处理第 **21** 题。

全池原队列第 **21–23** 题新增 **3/3** 个有效配对，前 **20** 题的检索、原生判分和预检摘要一致。累计前 **23/100** 题均已独立复判，**23/23** 对有效，TypeScript `274ff2e` 的平均 F1 **32.09%**，同批原生 MemOS OSS **14.75%**（**+17.34** 个百分点，18 胜、0 平、5 负）。回执 `ts-infbench-character-frozen-prefix23.Om5J1FGv/verified.json` 的 SHA-256 为 `38b6f31b07fd75a9ff45c3f6b205a4ca3c37acd65bfb681d440214492bf5de91`。

原第 **24–30** 题的 **7/7** 份对照检索均返回空正文，逐题只有嵌入收件，缺少重排收件。候选及原生作答调用为 **0**。原工作进程仍在运行，Qdrant 正常监听，原 Neo4j 容器和对应端口监听均缺失。隔离恢复核对这七题的原始排除回执，使用新的回环 Neo4j 和 Qdrant，从空状态重新形成与检索。工作进程契约与原批一致，题单、模型、共享限流和评判入口沿用原冻结配置。配对控制器已启动，每题在隔离检索通过原预检后才作答。恢复计划 `ts-infbench-native-neo4j-recovery-24-30.Jcn7BMCx/plan.json` 的 SHA-256 为 `a987708125c8d0f45d2fef574755faab01fd581cc880aa01aaf74476d0e69d79`，同目录 `worker-contract.json` 为 `43b4b3a326b77763ca4425a9dfc67f68d82d8af0100127b7a516016475ec9a7b`，`pairing/plan.json` 为 `c1b8ca5b2c1999381d6ab47bd3fdb28ef85b0415371031ba4966d520603f81d2`。

第 **24** 题取得隔离原生 MemOS OSS 检索。独立进程重建了 **30** 条原输入，核验实际出站查询、存储状态、形成阶段 **181** 条生成收件、**403** 条辅助收件和查询阶段 **2** 条辅助收件。原生正文为 **47,949** 字符。该位置 **1/1** 条恢复检索可供原生配对，独立复核新增模型调用 **0**，作答与 F1 待原队列结算。回执 `ts-infbench-storage-recovery-position24-check.HV3Ua7Fp/verified.json` 的 SHA-256 为 `2fcebd8054a291e3e468ce30f6d0a22943c48529fe9294c4268477ef64ca0c33`，对应的隔离检索快照为 `5ffceb0e61707f8edfd4beea2f84be32ce26e9948636286d1068add3c295960f`。

第 **24、25** 题的隔离恢复新增 **2/2** 对有效结果。TypeScript `274ff2e` 对同批原生 MemOS OSS 的官方 F1 分别为 **7.33% 对 18.71%**、**5.71% 对 21.57%**，候选两题均落后。逐题核对恢复前后的历史、实际出站查询、原生工作进程契约、检索快照和候选协议，并复核 **4** 项原生判分回执。累计前 **25/100** 题均已独立复判，**25/25** 对共同有效，平均 F1 **30.04% 对 15.18%**（**+14.86** 个百分点，18 胜、0 平、7 负）。前 **23** 题回执保持一致，此次汇总新增模型调用 **0**。

汇总回执 `ts-infbench-character-frozen-prefix25.pYtwx4ME/verified.json` 的 SHA-256 为 `2ba586934283e152797869bedcabe23e306be9dc1d2ff6cb9a810f724f7d1ae9`。隔离批次 `ts-infbench-native-neo4j-recovery-24-30.Jcn7BMCx/pairing` 下 `question-024/independent-native.json` 为 `d091b30435b13ab3726cf43644b412cde530914148fb9598685621c125a04f40`，`question-025/independent-native.json` 为 `f11026617e0c76d89a5de51802a3a01c702e0032b498d9b45db4213cf4da762a`。

第 **26** 题的隔离恢复已按原生协议独立复判，新增 **1/1** 对有效。TypeScript `274ff2e` 的官方 F1 为 **49.48%**，同批原生 MemOS OSS 为 **19.89%**，按未舍入分数差 **+29.60** 个百分点。累计 **26/100** 题，**26/26** 对共同有效，平均 F1 **30.79% 对 15.36%**（**+15.43** 个百分点，19 胜、0 平、7 负）。前 **25** 对回执逐项一致。第 **26** 题核对原始历史摘要、实际出站查询、隔离检索和模型判分，新增汇总模型调用 **0**。

汇总回执 `ts-infbench-character-frozen-prefix26.nYFyWG4h/verified.json` 的 SHA-256 为 `d133ef8939816d7370b6366920d14c128c1ad0dcb2c1c205feeb4b7d8cdbe421`。独立原生判分 `ts-infbench-native-neo4j-recovery-24-30.Jcn7BMCx/pairing/question-026/independent-native.json` 的 SHA-256 为 `f2848f83b2785b6be49c434b9a0eb65f6f45117f1aa5df16a77a6938f5bf2cea`。

第 **27** 题经原生独立复判，官方 F1 为 TypeScript `274ff2e` **4.24%** 对同批原生 MemOS OSS **20.00%**，候选返回 `length`。第 **28** 题的隔离 MemOS OSS 在已保存 **81** 份生成和 **281** 份嵌入收件后报形成读取超时，只留下形成前的存储收件，未进入原生作答。累计 **28/100** 题已核对，**27/28** 对共同有效，平均 F1 **29.81% 对 15.53%**（按未舍入分数 **+14.27** 个百分点，19 胜、0 平、8 负）。前 **26** 对回执逐项一致，新增复判模型调用 **0**。`ts-infbench-character-frozen-prefix28-mixed.6ImyxmET/verified.json` SHA-256 为 `2f229337e0435e9a2ad0abbecc42bfa3074d5f0cbd1a9971d34c48b93ed19608`。

冻结题序的第 **28、31–36** 题已通过原失败回执核对，早先成功的原生检索继续沿用。新恢复从空的隔离 Neo4j 和 Qdrant 开始，原生 MemOS 工作进程契约与上一批一致。只有 `/product/add` 的客户端读取时限由 **1,800→3,600** 秒；已用固定载荷对照验证写入正文、检索请求及其时限逐项一致。第 **28** 题已开始恢复，评分控制器仅在对应原生检索通过原冻结审计后启动该题作答。目录 `ts-infbench-native-recovery-28-36.gR2KGUAq` 的 `plan.json` SHA-256 为 `f9f382989a2315b5389d367393c14abc68cc05ea5897cafcdf9cbfb6cdb74fd8`，工作进程契约为 `43b4b3a326b77763ca4425a9dfc67f68d82d8af0100127b7a516016475ec9a7b`。


原冻结调度继续核对到第 **37/100** 题。按已复判的前序恢复回执合计，**27/37** 对共同有效，原生 F1 仍为 **29.81% 对 15.53%**（**+14.27** 个百分点，19 胜、0 平、8 负）。原队列第 **28–35、37** 题仅留下召回嵌入收件，交付为空且未进入原生重排或作答。第 **36** 题为形成读取超时。第 **37** 题原形成阶段保存 **106** 份生成与 **285** 份嵌入收件，对应 `unverified_model_receipt` 排除，沿用该题原履历和查询安排隔离恢复。冻结题序、原生工作进程及评分协议继续生效。补跑控制器等待前两批隔离原生检索结束，随后为第 **37** 题单独启动存储和取证；评分控制器等待可核验检索。补跑排队回执 `ts-infbench-native-recovery-37.Ur4b6PuO/queue-receipt.json` SHA-256 为 `261f62b3f571fd1ce370eac0419da7b7b1f56c0f2a6a5eb9ea122fb8b6912ccb`，同目录原批次核验 `prefix-037-original-audit.json` 为 `c80ad6f22ab1a784b105329b68038d81fc6dec2f640ab06aabec93cbb22328fd`。

InfBench 第 **24–30** 题的隔离原生检索及配对已结算。逐一核对 **7** 个冻结位置，**5/7** 份原生检索可进入配对并全部独立复判。第 **28、30** 题原生 MemOS OSS 在形成读取阶段超时。新结算的第 **29** 题 **1/1** 对有效，TypeScript `274ff2e` F1 **49.48%**，同批原生 MemOS OSS **12.29%**，按未舍入分数差 **+37.19** 个百分点。检索复核 `ts-infbench-native-neo4j-recovery-24-30.Jcn7BMCx/verified.json` SHA-256 为 `c7cef5a1424c101d266ac93a215e8677cf69adfdbf74cba49481bc9b7a9712f7`，同批 `pairing/verified.json` 为 `8bb4a40f68c45bc3144924965961013da27394adafaf32ad901f1ef38f96d681`。

第二次隔离批覆盖冻结位置 **28、31–36**，逐题核对检索、输入预检和隔离快照。第 **28** 题通过预检及原生作答独立复判，**1/1** 对有效。TypeScript `274ff2e` F1 **45.00%**，同批原生 MemOS OSS **47.83%**，差 **−2.83** 个百分点（0 胜、0 平、1 负）。第 **31–36** 题的原生模型收件均未通过核验，排除 **6** 对。本次恢复批 **1/7** 对共同有效，按自身分母单列。目录 `ts-infbench-native-recovery-28-36.gR2KGUAq/pairing` 的 `verified.json` SHA-256 为 `9d7c2466ef9f43e5b1e4097cec42d2acab96e43a99a505855c5b6c3b763a8831`，第 **28** 题 `question-028/independent-native.json` 为 `56bb85885bb8777a73e696d5b5a9d24a01c42bae27d4f066effec273cf049cf2`。

第 **37** 题的独立原生补跑已退出。MemOS OSS 从空库写入 **19** 条来源，召回只有一份未验证的嵌入收件，错误为 `APIConnectionError`，未调用作答模型。补跑 **0/1** 对共同有效，排除原因 `unverified_model_receipt`。检索和排除回执 `ts-infbench-native-recovery-37.Ur4b6PuO/verified.json` SHA-256 为 `5b8d18e2c0d50e0587cf8dc2983f0a3b9fa292c5effac42c225ebae8939a6673`。 配对独立复核同样判定第 **37** 题在原生检索阶段排除，复核 `pairing/verified.json` SHA-256 为 `5eb70dc41a9566d7e4b3b737a425257edce1f5dddb2035efa2daa848cbf0c9b0`。

字符预算分组的冻结队列已核对前 **47/100** 题。按原题序核对 **47** 份取证快照及预检摘要，保留前 **27** 对独立复判结果，合入已复判的第 **28、29** 题隔离配对，并核验两题的历史摘要、原生查询与入模正文摘要、判分指标和共享生成限流。**29/47** 对共同有效，TypeScript `274ff2e` 官方 F1 **31.01%**，同批原生 MemOS OSS **16.54%**，按未舍入分数差 **+14.47** 个百分点（20 胜、0 平、9 负）。离线对账新增模型调用 **0**。

前 47 题剩余 **18** 道排除，其中 **3** 道形成读超时，**15** 道原生模型收件未通过核验。第 **38、39** 题是形成读超时。第 **40–47** 题已在形成阶段保存合计 **1,648** 份生成收件及 **6,373** 份辅助模型收件，每题随后仅留下一个嵌入请求的 `APIConnectionError`，原生交付为空，重排收件为 **0**。评估机从同一冻结清单对原辅助服务端口进行单次连接检查，收到 `ECONNREFUSED`。对账目录 `ts-infbench-frozen-prefix47-reconciled.4XSYbxmr` 的 `verified.json` SHA-256 为 `893e3a937c37164241e023830afe53267ab968dd3727d64211fee0b779f94173`。

第 **38–47** 题用原冻结题序派发原生隔离恢复。取证控制器已核对原工作进程契约、失败快照和原共享限流，要求原辅助服务目录与冻结清单一致，并用合成文本分别验证嵌入和重排后才启动独立原生存储。继续沿用先前隔离批的 **3,600 秒**写入客户端读取时限，其余原生调用协议沿用各自冻结值。评分控制器只在对应检索通过独立输入校验后发起原生作答和判分。两进程已确认存活，仍等待原辅助服务恢复。目录 `ts-infbench-native-recovery-38-47.e3ocz8IM/plan.json` 的 SHA-256 为 `7dfa37d9a246960f26126ad96787707fe0154dadec19a52bb2b919ab57eb602e`。

#### InfBench 前 49 题与原生续跑

前 **49/100** 个冻结位置完成离线对账，前 **47** 项原进度快照和 **29** 个已复判配对逐项一致。TypeScript `274ff2e` 与同批原生 MemOS OSS 保持 **29/49** 对共同有效，官方平均 F1 为 **31.01% 对 16.54%**（**+14.47** 个百分点，20 胜、0 平、9 负）。未结算的 **20** 题中，**3** 题形成读取超时，**17** 题原生模型收件未通过校验。第 **48、49** 题的原生 MemOS OSS 已分别写入 **49、57** 条来源，形成合计保存 **602** 份生成和 **2,181** 份辅助收件。两题在召回阶段均仅有一条嵌入 `APIConnectionError`，原生正文为空、重排和作答调用为 **0**。对账新增模型调用 **0**。`ts-infbench-frozen-prefix49-reconciled.FbMno0uL/verified.json` SHA-256 为 `2cdac49f5293d504de3c42a49ac643a2a331add8146d9aea8f7d1209367b50d0`。

第 **48、49** 题的恢复计划沿用原冻结顺序、Worker 契约、模型、共享准入以及同一 **3,600** 秒写入读取时限。取证控制器等待第 **38–47** 题恢复批结束，随后先验证原嵌入和重排，再启动独立回环存储。评分控制器等待通过原生预检的检索。首个启动器误把前批的 Bash 包装进程识别为缺失，在取证前退出。修正后同时核对包装进程和 Python 子进程，两侧控制器已确认存活。计划 `ts-infbench-native-recovery-48-49-v2.khPrsHLL/plan.json` SHA-256 为 `d575df121f04be8ff9a54857ea0a525988b999b6d5f43210398b8ed86d639055`。

#### InfBench 前 93 题对账与原生续跑

前 **93/100** 个冻结位置已完成离线对账。前 **49** 项进度及已有 **29** 个有效配对逐项一致。TypeScript `274ff2e` 的官方平均 F1 为 **31.01%**，同批原生 MemOS OSS 为 **16.54%**，差 **+14.47** 个百分点（20 胜、0 平、9 负）。**64** 个未配对位置中，**3** 个因原生形成读取超时排除，**61** 个因原生模型收件未通过校验排除。此次对账新增模型调用 **0**。

第 **50–93** 题的原生 MemOS OSS 均通过形成后的存储检查，共写入 **1,376** 条来源，形成回执包含 **7,948** 份生成和 **29,662** 份辅助模型收件。每题的原生出站查询可核验，召回只留下 **1** 条未验证的嵌入 `APIConnectionError`。这 **44** 道题的原生交付均为空，重排和作答调用均为 **0**。对账 `ts-infbench-frozen-prefix93-reconciled.ib11F4Lc/verified.json` 的 SHA-256 为 `8b485b852e1ff58bf3ccb689132bc76ee85024ee9ca8f6bce4091d8737c5c883`，绑定原进度前缀 `24be30e91815392ad63386df96c417e99ba3295fba2ff18197ad27748cfbc060` 与第 **93** 题检索快照 `9a815f4358c299d22da5fe24a0b04440e246975af862ee84dd505b86a8f448fb`。

隔离取证与评分控制器已启动，覆盖第 **50–93** 题的全部 **44** 个位置。取证排在第 **48、49** 题原生恢复之后，先核验原共享模型目录、嵌入和重排，再启动独立回环存储。沿用同一 MemOS worker 契约、原模型、共享限流与 **3,600 秒**写入读取时限。评分逐题核对原文摘要、原生出站查询、冻结题序与作答协议，通过预检后才进入配对。隔离目录 `ts-infbench-native-recovery-50-93.Gznhnlk9` 的 `plan.json` SHA-256 为 `d586fadecf7c60aae7a1bbe7927c26f0f3df0399921b9d6544ce26e2579f6f98`，`pairing/plan.json` 为 `442b404809b5ded4a9f0dcbfb3307b3b51c7e8c30ee69d9bb6a3506dce733b84`。已有检索和配对回执均保留。

前 **95/100** 个冻结位置已离线对账，前 **93** 项进度与原生检索记录逐项一致。第 **94、95** 题的原生 MemOS OSS 已写入 **179** 条来源，形成保留 **1,089** 份生成、**4,438** 份辅助收件。两题原生出站查询可核验，每题在召回只留下 **1** 条嵌入 `APIConnectionError`，交付为空，重排和作答调用均为 **0**。累计 **29/95** 对共同有效，TypeScript `274ff2e` F1 **31.01%**，同批原生 MemOS OSS **16.54%**（**+14.47** 个百分点，20 胜、0 平、9 负）。对账未新增模型调用。`ts-infbench-frozen-prefix95-reconciled.JyCyydSn/verified.json` SHA-256 为 `ef8217fd65a98e70c0731fb22c5f05b3efaf19ca8aee1705b0e0b2308c658645`。

第 **94、95** 题的隔离取证与配对控制器已启动。取证绑定原 **100** 题计划、截至第 **95** 题的检索快照及两条原始排除回执，等待第 **50–93** 题恢复结束。随后核验原辅助服务和原生 MemOS OSS 工作进程契约，再按原 **3,600** 秒写入读取时限和共享限流取证。评分控制器等候检索，通过原生提示、题序、来源摘要及出站查询预检后才进入配对。当前新增有效配对 **0/2**。目录 `ts-infbench-native-recovery-94-95.7h1FT1DQ` 的 `plan.json` SHA-256 为 `88ce02fe882d0cedc1e41e50f2e681f0f5c321f9b995c9ac1ae33f27f1638671`，`pairing/plan.json` 为 `ae21d797dc120d63c7c2ea415d56717881c60332e5a41fa0520f3e65be385203`，原排除快照为 `440bae74638864bcbdaf2c6f7eefec2ccea2d627a3b332b02912047e7fcceaf9`。

InfBench 已对账前 **96/100** 个冻结位置，前 **95** 项进度与原生检索记录逐项一致。第 **96** 题原生 MemOS OSS 已写入 **60** 条来源，形成保留 **364** 份生成和 **998** 份辅助收件。该题已核验原生出站查询，召回只留下一个嵌入 `APIConnectionError`，交付为空，重排和作答调用均为 **0**。候选 TypeScript `274ff2e` 与原生 MemOS OSS 累计 **29/96** 对共同有效，F1 仍为 **31.01% 对 16.54%**，差 **+14.47** 个百分点。`ts-infbench-frozen-prefix96-reconciled.Q140e5oM/verified.json` SHA-256 为 `d00c124b609c2869801d1f1480537f7d763f12161d2d4c2d06b9d8110c8326d2`。

第 **96** 题的隔离取证与配对控制器已通过预检，取证排在第 **94、95** 题之后。控制器绑定原题单、该题失败原件、原生 MemOS OSS 工作进程及共享限流。正式配对等待通过原生预检的检索，当前 **0/1** 对有效。目录 `ts-infbench-native-recovery-96.r3FeXY6x` 的 `plan.json` SHA-256 为 `ca37d6c5b01d75bcc79c116eaa13369b286fbb14c7994e796aefc2039acbdfe9`，`pairing/plan.json` 为 `edb57a23285142c12b07411b33937509c98b4acdb8a7536ddf94e47bb7e100f6`。

离线复核已推进至 **97/100** 个位置。前 **96** 项原题序、进度与检索记录逐项一致。第 **97** 题原生 MemOS OSS 形成已提交 **37** 条来源，保留 **224** 份生成和 **982** 份辅助收件。原生出站查询已核验。召回只记录一次嵌入 `APIConnectionError`，实际交付为空，重排与作答均未发起。候选 TypeScript `274ff2e` 与同批原生 MemOS OSS 有 **29/97** 对共同有效，官方 F1 为 **31.01% 对 16.54%**，差 **+14.47** 个百分点（20 胜、0 平、9 负）。`ts-infbench-frozen-prefix97-reconciled.FO43d8bH/verified.json` 的 SHA-256 为 `ba4f4effa54ffcaf25f4591b3212e418f23f79e917fc11ab297291210d4c51a3`。

第 **97** 题的隔离取证排在第 **96** 题之后，配对控制器等待新的原生检索收件。计划继续绑定原生工作进程、原题单、共享生成限流、辅助模型清单及该题原失败回执。正确启动目录 `ts-infbench-native-recovery-97.sKwgMa9D` 的 `plan.json` SHA-256 为 `83a83f02a64876b017062db1ca7adcc805e0b756e261e69f80820b57f85a68e0`，`pairing/plan.json` 为 `771428e7ed04712fa8a85d0ecd9e2120a24e394ccc0286b332471bcb42d654c7`。首个启动目录误加载第 **96** 题参数，确认仍在排队后已终止并保留作废记录，未启动检索、打分或新存储。

InfBench 的前 **98/100** 个冻结位置已完成离线对账，前 **97** 条原进度及原生检索记录保持一致。第 **98** 题原生 MemOS OSS 写入 **55** 条来源，形成保留 **306** 份生成和 **1,080** 份嵌入收件。原生出站查询可核验，召回只有一份未核验的嵌入 `APIConnectionError`，正文为空，重排和作答调用均为 **0**。累计 **29/98** 对共同有效，TypeScript `274ff2e` 对同批原生 MemOS OSS 的官方 F1 为 **31.01% 对 16.54%**（**+14.47** 个百分点，20 胜、0 平、9 负）。回执 `ts-infbench-frozen-prefix98-reconciled.yipbc7dY/verified.json` 的 SHA-256 为 `2493aeabc999231929b56b7747ca95aa9952ea8c41cf90e0b1f61e64312d2482`。

逐题查验 **69** 个原排除位置的形成回执。**59** 个位置已通过当时的形成后存储检查，但其形成归档含未核验的嵌入收件，包含第 **50–98** 题的 **49/49** 个位置。第 **98** 题的 **1,080** 份形成嵌入收件均记录 `APIConnectionError`。对这 **59** 个位置，只恢复召回仍无法通过原生配对的形成收件校验。另有 **3** 个位置形成未完整提交，余下 **7** 个位置需进一步验证形成的完整性。对账与形成复核新增模型调用 **0**。同目录 `formation-verification.json` 的 SHA-256 为 `e8ceeeb1f9610b986ebd4b01d5cf36b5cc78ac12fafa540cabbde7179e0940e1`。

第 **98** 题的隔离取证和配对控制器已确认存活，依次等待第 **97** 题恢复终态及第 **98** 题可核验的隔离检索。计划绑定原生 MemOS OSS 工作进程、原题单、原提示、共享生成限流及原辅助模型，并沿用 **3,600** 秒形成客户端读取时限。目录 `ts-infbench-native-recovery-98.VfW4nFCv` 的 `plan.json` SHA-256 为 `eb7d46a22c7b87a5cdb230c1c7b5e2b9b23b8e1501dbe6829b18a91c044d2efd`，`pairing/plan.json` 为 `105f340d9935e931520cfa663f187b8f36e6f86c1735b3d9b8845df3ef6595ce`。

第 **99** 题前置检索已落盘。原评分入口使用冻结公开开发题单、数据、共享准入和同一 TypeScript `274ff2e` 做离线预检。前 **98** 条检索和写入历史逐项一致。第 **99** 题写入 **32** 条来源，形成保留 **194** 份生成收件，**1,030** 份嵌入收件均为 `APIConnectionError`。召回的唯一嵌入请求同样连接失败，正文为空。原生预检判定 `unverified_model_receipt`，新增作答调用 **0**。目录 `ts-infbench-frozen-prefix99-native-preflight.xrtwn31g` 的 `verified-inputs.json` SHA-256 为 `cd8a4338c2d970e2adf14876f53313cf46f04bf9c33947055362b009c19f9cf3`，`retrieval.json` 为 `5ea2cfe7a9fb3d0dadaeddbbc3d9ac7805ee8e5dd63e6ddb43509136ee6a7143`。

独立对账已核实原批第 **99** 题的排除记录，与前置检索的前 **99** 条记录、写入历史、工作进程契约及排除原因逐项一致。累计已核对 **99/100** 道题，**29/99** 对共同有效。TypeScript `274ff2e` 的官方 F1 为 **31.01%**，同批原生 MemOS OSS 为 **16.54%**，差 **+14.47** 个百分点（20 胜、0 平、9 负）。对账新增模型调用 **0**。目录 `ts-infbench-frozen-prefix99-reconciled.21yxBhc4` 的 `verified.json` SHA-256 为 `093b0833a84a21487724c8c642c8bffc93b949b10171bd5b7dab45cba2549648`，`progress-prefix99.json` 为 `ba4aa1761295cd61ae12211e7dfdfaf64d2548b559533017b8347ddd628c8d31`。

第 **99** 题的隔离形成和配对控制器已启动，依次等待第 **98** 题恢复终态及第 **99** 题可核验的隔离检索。控制器锁定所有形成嵌入失败收件，并沿用原生 MemOS OSS 工作进程、原题单、原提示、共享生成限流及原辅助模型。目录 `ts-infbench-native-recovery-99.dCNsAXt5` 的 `plan.json` SHA-256 为 `27d448320963de97caa428909bf1959b6556b3c5035c4ab303f0c0ba24cc732f`，`pairing/plan.json` 为 `0e2ea258e21483dacf59af2cefe453905db757ab5e158f71456ce8b4d73fdf1b`。

第 **100** 题的原生检索亦因 `unverified_model_receipt` 排除。前 **99** 个位置的状态、检索记录及写入历史逐项一致。最后一题写入 **57** 条来源，保留 **348** 份形成生成收件，全部 **1,202** 份形成嵌入收件和唯一的召回嵌入收件均为 `APIConnectionError`。召回为空，重排与作答调用均为 **0**。原队列正常关闭，原始共同有效 **22/100**，候选 F1 **32.68%**、原生 MemOS OSS **14.80%**（**+17.89** 个百分点，17 胜、0 平、5 负）。原闭合回执的 SHA-256 为 `a3d2681378b057dd4bac515ee1e8c73a4e7f0ca84f4eec8afa0dcdc12e62c77b`。

纳入此前逐题核验的隔离配对后，**100/100** 道已对账，**29/100** 对共同有效。TypeScript 字符预算选配 `274ff2e` F1 **31.01%**、各题同批原生 MemOS OSS **16.54%**（**+14.47** 个百分点，20 胜、0 平、9 负）。余下 **71** 道中，**68** 道缺可核验原生模型收件，**3** 道原生形成读超时。对账新增模型调用 **0**。目录 `ts-infbench-frozen-full-reconciled.8Ots4olS` 的 `verified.json` SHA-256 为 `3df6ab8e6c5a648f2361a383395e6367d56b3f6b3b69551b7a86747e242920d2`，`progress-full.json` 为 `94ad1cefe82c51d4f8da8d2cc24f568f2c161016fb7501a49f96275dd41f316c`。

第 **100** 题隔离恢复及配对已入队，等待第 **99** 题恢复终态。首次启动时，原模型连接参数所属进程已退出，未开始形成或作答。新控制器已核对授权运行进程持有的同一模型端点摘要，并沿用原工作进程契约、题序、原生提示、共享准入及辅助模型配置。隔离写入客户端时限沿用前序恢复的 **3,600** 秒。目录 `ts-infbench-native-recovery-100.9IlgF2p1` 的 `plan.json` SHA-256 为 `062039a71667695037ea0f43d65656dc55aa811d82b02ed9bebc9562d6d4709d`。

2027-01-02 复查相同辅助清单时，24、参考评估机和已知运维入口三处访问原模型目录均在 TCP 连接阶段收到拒绝。工作站能完成 TCP 握手，目录请求在返回 HTTP 响应前被关闭。运维入口上未发现与该端口匹配的本地监听，服务实际部署归属仍待确认。LongMemEval-S 后续索引和 LoCoMo 冻结阶段复放绑定同一份辅助清单，SHA-256 为 `dd5b35e1ba708788812592d0577262b0b6017b5f84b7041d98cc747b45cb2ea3`。

#### 原生 MemOS 的 Neo4j 就绪检查

复核第 **28、31–36** 题的原始失败收件。第 **28、31–35** 题的形成前后与召回后均通过当时的 Qdrant 检查，检索正文为空。第 **36** 题原本因形成读取超时排除。这批原始工作进程曾在 Neo4j 容器和监听均缺失时继续提供 API，而 Qdrant 仍可访问。

新版评估 worker 使用 `qdrant-collections-neo4j-v2`，在回环地址上以实际配置的身份和库名执行只读查询，同时核验 Qdrant 集合与优化器。形成与召回前后的健康收件逐阶段入档。Neo4j 不就绪时，评估器记录 `Neo4jNotReady` 并终止该题后续原生调用，保留冻结计划分母。LoCoMo、LongMemEval-S、PersonaMem-v2 与 MemoryAgentBench 的复判入口继续接受旧存储协议。原生提示、历史、模型、共享准入及判分继续按各批冻结契约执行。模拟回归覆盖形成前不可用、形成后召回前失联、回执缺失及旧版兼容。完整离线评估协议回归为 **303** 项测试及 **44** 个子测试通过。

24 在隔离的原生 MemOS worker 上核对实际 `/benchmark-contract` 和 `/benchmark-storage` 响应。连接使用原运行时的 Neo4j 驱动 **5.28.1**，健康阶段两种存储均通过。停止该轮独立 Neo4j 后，Qdrant 集合仍健康，worker 记录图数据库不可用，复判拒绝该存储收件。工作进程和两个存储容器已回收，模型调用 **0**。实机回执 `ts-memos-worker-graph-readiness-v2.IYNmJQR6/verified.json` SHA-256 为 `512725cb9817ec7f2632eb7d15390547d2ebaab65aec047c806de679f2c9d8f4`。

#### InfBench 作答容量消融

固定字符预算分组 `274ff2e` 的前 **25** 道公开开发题。两臂实际入模字符中位数分别为 **47,978** 和 **47,976**。在官方 **1,200** token 作答上限下，TypeScript 有 **20/25** 题返回 `length`，同批原生 MemOS OSS 有 **6/25** 题返回 `length`。逐题使用原摘要收件及原生检索快照重建 **50** 份实际作答请求，核验原生模板、完整正文和答题交互摘要，并使用已保存的裁判响应复算 **50** 项官方判分。新增模型调用 **0**。

在两套已冻结交付上比较 **1,200** 和 **2,400** 两档作答上限。每题两侧各自保留同一入模正文及原生提示，四个请求按原冻结题序轮换先答。采用原模型、原生 F1 评分、**8,192** token 裁判上限和原共享生成限流。正式开发配对沿用官方作答上限。交付预检 `ts-infbench-answer-length-preflight.qebFxv2D/plan.json` 的 SHA-256 为 `d07d47e150ce29a9269b1e709c87baa8a679efd0541c2958d14f8710fdcf6ae5`。

已逐题核对四种配置的请求摘要及先答计划，冻结 **25** 道题、**100** 份诊断请求。四种配置分别有 **7、6、6、6** 次先答。独立控制器等待正在评分的短名单宽度消融结束后再进入在线作答，沿用共享生成准入。作答计划 `ts-infbench-answer-length-native.qfb3Z7tp/answer-plan.json` 的 SHA-256 为 `d929af4b96bd3eab9c282f7675a23e1fe077fc1bb43c1a3f7c3d409dd5f680f1`。

冻结序列的前 **10/25** 题已完成独立复判，**10/10** 题四臂共同有效。使用原生裁判响应复算 **40** 项 F1，核验 **40** 次作答和 **122** 次裁判调用，新增模型调用 **0**。

| 两侧共同作答上限 | TypeScript `274ff2e` F1 | 同批原生 MemOS OSS F1 | 相差百分点 | TypeScript 胜 / 平 / 负 | 两侧以 `length` 结束 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,200 token | 36.08% | 17.44% | +18.64 | 9 / 0 / 1 | 7 / 2 |
| 2,400 token | 34.85% | 22.09% | +12.76 | 7 / 0 / 3 | 0 / 0 |

本阶段两侧延长作答后均按正常结束返回，候选平均 F1 下降 **1.23** 个百分点，原生对照提升 **4.65** 个百分点。四臂均按冻结序列继续评分，正式开发配对使用原生 **1,200** token 作答上限。复核 `ts-infbench-answer-length-prefix10.gGSR6B2b/verified.json` SHA-256 为 `8e8ca96e686964b2244c4ab518add291c41fa137b4b4179a76575789ad53658c`，同目录 `audit.py` 为 `8d1ced7dee8b51dc9b59d283224303dd880ca548ac7331e259ee7538fa3c1aaa`。

冻结序列已独立复判前 **12/25** 题，**12/12** 题四臂共同有效，前 **10** 题的请求、响应、裁判收件与判分逐项一致。累计核验 **48** 次作答和 **146** 次裁判调用，独立复核新增模型调用 **0**。

| 两侧共同作答上限 | TypeScript `274ff2e` F1 | 同批原生 MemOS OSS F1 | 差值（百分点） | TypeScript 胜 / 平 / 负 | 两侧以 `length` 结束 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,200 token | 37.90% | 16.45% | +21.45 | 11 / 0 / 1 | 9 / 2 |
| 2,400 token | 37.29% | 20.07% | +17.22 | 9 / 0 / 3 | 0 / 0 |

提高上限后双方都正常结束，候选平均 F1 下降 **0.61** 个百分点，原生对照提高 **3.62** 个百分点。正式开发配对沿用原生 **1,200** token 上限。`ts-infbench-answer-length-prefix12.olSIhTZr/verified.json` 的 SHA-256 为 `9ee2f7ea73b9c13882b8b719bdcf746ba33ef1749ec12d18f1e6b89eb0cdcc42`，同目录 `audit.py` 为 `4cbf8441ce4adde30bade3752adf6cd4f57a10552535e3f2608687e79a91f6c4`。

冻结序列前 **17/25** 题独立复判完成，**17/17** 对四臂共同有效，前 **12** 题的逐题作答、裁判收件和判分一致。累计核验 **68** 次作答和 **207** 次裁判调用，独立复判新增模型调用 **0**。

| 两侧共同作答上限 | TypeScript `274ff2e` F1 | 同批原生 MemOS OSS F1 | 差值（百分点） | TypeScript 胜 / 平 / 负 | 两侧以 `length` 结束 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,200 token | 36.81% | 16.41% | +20.40 | 14 / 0 / 3 | 13 / 2 |
| 2,400 token | 38.26% | 18.35% | +19.92 | 13 / 0 / 4 | 0 / 0 |

按未舍入分数，提高作答上限使候选和原生对照分别提升 **1.46** 和 **1.94** 个百分点。候选平均 F1 的变化方向与前 **12** 题不同，继续按冻结顺序结算剩余题。正式开发配对沿用 **1,200** token。目录 `ts-infbench-answer-length-prefix17.LGMohKjF` 的 `verified.json` SHA-256 为 `058de73ca5dbaf876bae80d8083a2ca95ff9bf530ebe086ca1e2322570e5b8a7`，`audit.py` 为 `97251fb6d73f768c08de0286b45d2772b1a2d6593728735494e37ea734299198`。

冻结序列前 **19/25** 题已独立复判，**19/19** 题四臂共同有效。前 **17** 题的原请求、作答、裁判和判分逐项一致。使用归档复核 **77** 次作答调用和 **231** 次裁判调用，复算 **76** 个 F1，新增模型调用 **0**。

| 两侧共同作答上限 | TypeScript `274ff2e` F1 | 同批原生 MemOS OSS F1 | 差值（百分点） | TypeScript 胜 / 平 / 负 | 两侧以 `length` 结束 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,200 token | 35.76% | 18.44% | +17.31 | 14 / 0 / 5 | 15 / 2 |
| 2,400 token | 36.52% | 19.24% | +17.27 | 14 / 0 / 5 | 0 / 0 |

提高上限使候选 F1 增加 **0.76** 个百分点，原生对照增加 **0.80** 个百分点。比较两档实际答案，候选 **15** 份触顶回答中有 **5** 份是高上限回答的逐字前缀，MemOS OSS 的 **2** 份触顶回答均校验为不同文本。候选触顶的 **15** 题中，延长作答后分数 **8** 题上升、**1** 题持平、**6** 题下降。正式开发配对沿用原生 **1,200** token 上限。

回执 `ts-infbench-answer-length-prefix19-25.SuiVFY4X/prefix-19/verified.json` SHA-256 为 `7ab56b84ebf1965f26364fb7885dd0236c5630429f2a124598ac2c0e8bd87ce2`，逐字比较 `ts-infbench-answer-length-continuation19.n3b36Iza/verified.json` 为 `b21a4b23ff0f00ed27bf24c4f823f762ab4d1e5c74d78ad4a8f47bf6bb8e0db9`。同一离线控制器等待第 **25** 题落盘，按原作答计划复建全部裁判并逐项比对本次 **19** 道归档。

第 **12** 题的原生检索已有经核验的隔离恢复归档。字符预算全池批次为该题准备了独立配对，使用相同 `274ff2e`、模型和评分。新入口以原生检索复核器重新验证该归档，**1/1** 题可用，作答调用为 **0**。控制器等待主批次确认原第 **12** 题因检索失败被排除，再按恢复归档完成同题两臂作答。原始排除回执继续保留。目录 `ts-infbench-character-frozen-position12-recovery.D03eiIcU` 的 `plan.json` SHA-256 为 `de5240ce5bd48cfa947b7687ef23c7f1859fe05c78be7161c169bcdd672b1ca9`，`verified-inputs.json` 为 `1ec76463a88a362907dbbf6d5c44a5f907c61880de9b3423e7a231e3e801ba3c`。

默认分组离线复放了 **56** 次逐请求核验的摘要，在第 **57** 次请求定位到 **11,385** 字符的原输入。按冻结模型和相同请求摘要隔离复验，**1,024** 和 **2,048** token 两档都以 `length` 结束。用回移植 `274ff2e` 启用条件式 **4,096** token 重试，保留原分组、提示、原生检索、限流及判分。该补跑经远端模拟回归和 **56** 次零模型重建通过预检，已进入原生配对。离线复放 `ts-infbench-window13-default-formation-replay.cxavy649/verified.json` SHA-256 为 `8035b09f0d4f99af89df429d858a7924a3b7dc66e412d710ad87699f10104f19`。边界复验 `ts-infbench-window13-default-summary-boundary.Q63dQw2X/verified.json` 为 `1aa6ffc7f7f4400079f4518fee6858146006321b72041722f781f0e25f6bde14`，补跑 `ts-infbench-window13-default-length-recovery.Dz9o6uqq/plan.json` 为 `76e3db14525ebeab20075272ed1c37938b4efb8241b92dc76a432b3a620d3ebd`。

默认分组隔离补跑已独立复判，形成共提交 **58** 个成功摘要请求，重用了先前逐条核验的 **56** 份摘要。完成 **1/1** 对有效配对，TypeScript F1 **47.83%**，同次原生 MemOS OSS **5.42%**，差 **+42.40** 个百分点。补跑沿用原生检索归档并重新生成双臂答案；原生对照与先前字符预算组分别报告。候选作答以 `length` 结束，其归档文本通过原生判分复算。补跑 `ts-infbench-window13-default-length-recovery.Dz9o6uqq/independent-native.json` 的 SHA-256 为 `8749dfee284d5f7385f2d18b8c2b3fa64d80a1bb7526479f84d073bd41c128ac`，输入核验 `verified-inputs.json` 为 `1fa28249f6899190932327a48ec452f98564e699516df882124b5ab42b9a501c`。

评估入口 `9a7796c` 在写入原生成失败回执时附带失败摘要的请求指纹、输入字符数、已完成摘要数、回调异常类型和可用的 HTTP 状态码，供后续运行重建中断位置。 24 的模拟故障验证第 **2** 次请求失败时，第 **1** 份成功摘要可逐字复用，既有检查点摘要一致。验证 `ts-summary-failure-provenance-test.hesLVIlO/verified.json` 的 SHA-256 为 `8f3adaa54affd225326a02a21e60bd4f5bfc20cef1de131094724ae2456c9e1c`。本地 **25** 项 MemoryAgentBench 原生收件测试通过。

完整容量消融 **25/25** 道冻结题均已独立复判，四臂全部共同有效。TypeScript `274ff2e` 对同批原生 MemOS OSS 的平均 F1 在 **1,200** token 上限下为 **35.64% 对 19.33%**（**+16.31** 个百分点），在 **2,400** token 上限下为 **34.56% 对 19.79%**（**+14.77** 个百分点）。两档各 **18 胜、0 平、7 负**。较高上限让两侧触顶次数分别由 **21、3** 降至 **0、0**，候选平均 F1 下降 **1.08** 个百分点。独立验证覆盖两档合计 **101** 次原生作答和 **304** 次裁判调用，新增模型调用 **0**。原生主配对仍沿用冻结的 **1,200** token 上限。回执 `ts-infbench-answer-length-prefix19-25.SuiVFY4X/prefix-25/verified.json` SHA-256 为 `50c492af921e39448e84fb000e8e6071da825c7643f02f47e4d435846e9db6f4`。

#### InfBench 首题形成恢复

原冻结首题在 TypeScript `c78836a` 的原生对照中登记为形成失败。用同一分块依赖和保存的 **88** 个摘要请求及响应离线复放，复现了来源顺序校验错误。SDK 读取证据时先提供节点直接引用的来源，再提供父节点派生的来源。摘要合并跨越原始块和已形成摘要节点时，节点内的来源遍历顺序可偏离原始输入顺序。

评估入口现在按原始分块位置恢复每个节点内部的证据来源顺序，再检查所有节点完全覆盖原顺序。缺失、重复和跨节点错序都会使校验失败。按原协议复用同一批 **88** 个响应，无新增模型调用，恢复 **7** 条实际交付证据、**44,525** 字符，按原序覆盖全部 **95** 个分块。首题按原始设置完成补评，**1/1** 对有效。TypeScript 摘要树重新作答得 **F1 50.00%**，复用同题原生 MemOS OSS 已落盘回答得 **13.73%**，差 **+36.27** 个百分点。两侧均正常停止。离线独立重建两臂的请求和官方判分。

`ts-infbench-formation-checkpoint-diagnosis.LHAsXbeQ/verified.json` 的 SHA-256 为 `98cc4472a94300c588abe641d93d457e828b87d81930ad148bb71c1fb45a0dc0`，同目录的 `verified-lineage-fix.json` 为 `3af35aabe5081b1d417bc47ae04992a4919158631de9330cc57324ff7578735e`。补评目录 `ts-infbench-recovered-native-first.KlUJOHCV` 的 `plan.json` SHA-256 为 `0befff12bc7737c54ae2a060db849b77f0b8a04aa26c19e05034e347e51e8b30`，`native.json` 为 `8a0a7eeb536703371f227d2cf06042a3ee3e92d83befafbd521a6280a2f0d27f`，`verified.json` 为 `42a006e3147b2d89098214ac3a276630b702bee181c4130cb66dca389a0e109b`。

### TypeScript FactCon 32K 单跳开发池结算（2026-12-28）

在 24 上以提交 `7ef2424` 运行 Node v24.11.0 上的内置 `qwen38-27b@2.0.1`。同批原生 agentmemory 与候选共享辅助模型、生成限流、冻结题单和原生 SubEM 判分。100 道题来自一份公开开发历史。候选设置指纹为 `03f954c199f8375233e930350b2ba508031e01419988216bd447c6d565ba249f`。

| 指标 | 共同有效 / 计划 | BestMemory TS | 同批原生 agentmemory | 差值 | 逐题胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生 SubEM | 100 / 100 | 94/100（94%） | 82/100（82%） | +12 个百分点 | 15 / 82 / 3 |

- 本轮达到项目内 SOTA。双侧精确 McNemar `p=0.00754`。历史 Python `2.0.0` 是另一批次的 94/100，对照为 83/100。
- 参考字面在候选实际入模中可见 99/100。在线召回 P50 / P95 / P99 为 528.42 / 764.93 / 861.71 ms。独立复判覆盖双方 200/200 项。
- 回执目录 `ts-factcon-32k-mh262k-qwen201-7ef2424-w7nfyjc0/factcon-sh32k`。原生回执 `factcon-sh32k.json` SHA-256 为 `1c17f38f79f3ed048d59529a456882c2bbbe736f4413a1e7016b71b97e0c0538`，独立复判 `independent-native.json` 为 `401712a22f52efe8ea6049f4438540c098c145ea7238188cab64ff0f7082d3bd`。

### TypeScript Travel 分片恢复与独立复核

24 上的 `ecb9f19` 已启动针对原生 Hy-Memory 的 **20 组**公开开发配对。首组 `70` 的 Hy-Memory 在一次 Agent 请求和原样补发中均返回无正文、无工具调用的 `stop`。TypeScript 侧有完整原生行程，原组共同有效人数为 **0/7**。原始失败记录保留在 `ts-travel-hymemory-qwen201-ecb9f19-oebj0q1z/shard-00`。一次补跑启动时遗漏候选冻结指纹，在产生配对行之前终止。当前补跑 `ts-travel-native-frozen-retry-shard00.3r61aaio` 与原组逐字段核对，唯一区别为原生日志目录。两臂继续使用原先冻结的模型、题序、原生模板和工具。

单组分片完成后直接退出，整批聚合继续要求 **100 位共同有效旅行者**。合并前按冻结题序独立复算每个已完成分片的原生计划、双方网关收件、外部记忆和官方 PS、SPS、SR。24 已用新核验器复算既有 **5 个历史分片、38 位旅客、76 个判分**。同一核验还对比了当前两份原始分片和一份新补跑的冻结协议。`ts-travel-shard-merger-verification.KZat3pkB/verified.json` SHA-256 为 `5d6cf6f75a000432762502c63ae51b95505213262af8a5d41d052e996aaf718c`。当前批次继续运行，独立复核器接收相同协议的完整回执。

当前批次组 **137** 的 **8/8** 位旅行者已通过独立复判。TypeScript 对 Hy-Memory 的原生 **PS 为 12.50% 对 0%**，**SPS 为 87.50% 对 93.75%**，**SR 均为 0%**。复核双方 **16** 项官方判分及 **51** 次实际网关响应。`ts-travel-shard-merger-verification.KZat3pkB/screened-native-checkpoints/shard-01-50fcb74b90f0.json` 的 SHA-256 为 `1eeb06e50baf25b46887649091691da269ce99448f13e5beaf0d5358950699da`。

组 70 的同设置补跑已结束，**0/7** 位旅行者共同有效。Hy-Memory 的最后一个请求用完 **32,768** token 上限，回执记录的终止原因为 `length`，正文及工具调用均为空。该次结果 `ts-travel-native-frozen-retry-shard00.3r61aaio/shard-00/travel.json` 的 SHA-256 为 `6a283018ef8dc18c4b66a8e201085944e2e8adee6f14886457542d5479e1fe33`。实验分支 `7b2b339` 为两臂提供可选的一次同请求补发，保持原始模板、生成参数与工具。新分片使用原冻结 TypeScript SDK、VFS 和工厂树，在干净的适配器提交 `2d47847` 上运行。队列为 `ts-travel-empty-length-retry-clean-group70.mQ1CbHcA`。

新分片的网关前缀经 `audit_agent_generation` 独立复核。Hy-Memory 的一次 `length` 响应无正文且无工具调用。补发请求摘要相同，响应返回 **10** 个工具调用和 **215** 字符正文。TypeScript 臂有一次既有 `stop` 空回包补发，恢复后返回 **2,051** 字符正文。两侧分别核验了 **15** 和 **16** 条网关记录。此时组 70 暂无完整配对行。复核回执 `ts-travel-empty-length-gateway-audit.K8l6Yva4/verified.json` 的 SHA-256 为 `10b9d7deb3c2ce8b27a6425630557adfd4a91ad8cc6c4c78af620c99d499342e`。

该分片最终退出，组 70 为 **0/7** 个共同有效配对。Hy-Memory 在已恢复的空响应之后又收到了一次正常工具响应，随后两个同摘要的请求都报 `APITimeoutError`。两次实际等待网关响应均约 **300 秒**，共享准入另耗约 **42** 和 **359 秒**。保留 TypeScript 的原生提交和 Hy-Memory 的失败收件。`ts-travel-group70-transport900.bp1j0oYm` 使用同一 `2d47847` 运行器和 `ecb9f19` 候选冻结，保留空回包补发，双方单次传输时限统一改为 **900 秒**。新分片从相同起始行程重新开始。旧终态证明 `prior-terminal.json` 的 SHA-256 为 `7c4ed9a054f748a7e4045faa3ff360e295618156faa5d297e023b10ee2cfeda5`。

原批次组 **145** 有 **8/8** 位旅行者共同有效，原生 **PS 25.00% 对 0%**、**SPS 92.71% 对 95.83%**、**SR 均为 0%**。双方 **16** 项官方判分和 **39** 次实际网关响应已核验。与组 **137** 按官方方法重算后，合计 **2/20** 组、**16/16** 位旅行者，**PS 18.75% 对 0%**、**SPS 90.10% 对 94.79%**、**SR 均为 0%**。按旅行者为 **3 胜、13 平、0 负**。`ts-travel-shard-merger-verification.KZat3pkB/screened-native-checkpoints/shard-08-42c19bc128d6.json` 的 SHA-256 为 `98c285c0693536132ded030d791b9091dc4b436840495b5b16460916a0e36047`，同目录 `checkpoint-02-1eeb06e50b/verified.json` 为 `0217dd81ec7358a31e3a2341f3d7c141f4521c9c3a88a7450b0c9ad47a41d565`。

组 **70** 的 900 秒补跑与原批次分片 **3、4** 均在候选索引处报向量窗口上限错误。用三份原始 SQLite 和正文归档离线复放，**61,299、45,340、51,396** 字符的原文分别触发 **96、71、81** 个窗口的拒绝。`71c0d5e` 在同一输入下每份均将向量窗口控制在 **64** 个，分别覆盖 **51,200、45,340、51,200** 字符。原文按授权可完整读取，收窄权限后拒绝读取。`ts-travel-bounded-vector-replay.kZeBu526/verified.json` 的 SHA-256 为 `94565cf3682a6075d2331509f997df454cbe0ac88cac4505ed0ab467960b86d1`。

`71c0d5e` 已在 `ts-travel-bounded-vector-full-dev.6a5mEw7u` 启动原冻结 **20** 组的新配对，从首组 **70** 开始。新候选清单绑定修复后的 SDK，实际装配、工厂、VFS、模型和预算通过原清单对照。两臂沿用原提示、工具、外部对照、共享限流、一次空回包补发和 **900** 秒单次传输时限。`plan.json` 的 SHA-256 为 `5dffdf134f5d649b8f8bab235215cb5283e29b7ca40bf721373d75dd9c7f98fd`，`frozen-ts.json` 为 `64b5377a7245506f510cbbdeef0ab9d5860d1d2559b866224f5fa1ebdc6821ec`。修复版的分片独立复判目录为 `ts-travel-bounded-vector-native-audit.bpccEQUl`。

修复批次首组 **70** 未形成有效配对（**0/7** 位旅行者）。候选原生行程文件已落盘，原生 Hy-Memory 最后一个请求及同摘要的补发均以 `stop` 结束，正文和工具调用均为空。保留该组的原始终态，队列继续按原顺序运行组 **137**。目录 `ts-travel-bounded-vector-full-dev.6a5mEw7u/shard-00` 的 `travel.json` SHA-256 为 `d543ba999cb66d899441a0ed582f868911a982c867b8ff2d315ac98e0e9e7410`，`travel-native-logs/hy-memory-gateway.jsonl` 为 `a04e59d097d92ec5290c7616e2d4c6521d284e4d5957ce87de84a6326200e259`。

独立审计已从候选原生轨迹重建 **7** 位旅行者的交付及官方提交，核验 **16** 步原生交互和 **17** 份网关收件。中断时未签发候选侧辅助模型审计，原组继续计为 **0/7** 对有效。24 已以同一 `71c0d5e` 检出、原分片和冻结清单从空状态补跑双方，并挂接原生复判器。原轨迹独立复核 `ts-travel-group70-candidate-verification.VeyT40Pj/verified.json` 的 SHA-256 为 `a610606704e7e12a3de4e9f1ef1189c4fb16b8595e41ea00adc20bd9f304787f`，补跑 `ts-travel-group70-71c0d5e-frozen-retry.GesflSLc/plan.json` 为 `3ad43060a54dab2fa5c8d9b734cf229eb7aa63c73097821dd55c939e6dbed15b`。

组 **70** 的补跑已终止，仍为 **0/7** 位旅行者共同有效。Hy-Memory 先从一次空回包补发恢复，随后另一个相同摘要的请求及其补发均返回无正文、无工具调用的 `length`。补跑 `shard-00/travel.json` 的 SHA-256 为 `2c625ba9ca92099a44f6ca963a3d338304a06cc38e1c1ed0d8c71b8371031ab4`。

修复队列的组 **137** 原轮在 Hy-Memory 本机 `/memory/add` 等待 **300 秒**后以 `ReadTimeout` 退出，**0/8** 位旅行者共同有效。该轮双方 Agent 网关时限已为 **900 秒**。冻结的 20 组队列继续执行后续分片。原故障日志 `ts-travel-bounded-vector-full-dev.6a5mEw7u/shard-01/travel.log` 的 SHA-256 为 `5c1990c3c70e7f96991ea0dc59a387b45f6b18b19c1733cf7df6ab9a21268cd1`。

评估入口现可单独设置两臂本机记忆 HTTP 时限。24 的 **165** 项评估契约通过。使用上游原生客户端的无模型回放确认，双方的初始化、写入及召回均按预期使用默认 **300 秒**或配置的 **1,800 秒**。组 **137** 由 `8f8416f` 开始独立补跑，使用原 `71c0d5e` 的 TypeScript SDK、VFS、工厂与冻结装配。两臂本机记忆时限为 **1,800 秒**，Agent 仍为 **900 秒**。已重算新控制指纹，题单、原生提示、模型、网关参数、共享限流及评分协议与原轮一致。补跑 `ts-travel-memory-transport.PQkEywY6/plan.json` 的 SHA-256 为 `8aa41b6f63babe5e9b3156890710b91e07b9ae0d6daa8115fccc4517be5d96a1`，`launch-verified.json` 为 `44d9b36c392f90dfeb6b87d5228e552c2eb5c2d02e01bc5ef5c07a10ab80b5f8`。

组 **137** 的补跑已独立复判 **8/8** 对，复算双方 **16** 项原生判分。TypeScript 对同批原生 Hy-Memory 的 **PS 为 25.00% 对 0%**（+25.00 个百分点），**SPS 为 85.00% 对 87.50%**（−2.50 个百分点），**SR 均为 0%**。原补跑评分已正常结束，离线脚本在重算控制指纹和加载核验函数时先后退出。后续审计在冻结检出中重算协议，再用主线 `55285ed` 核验原生轨迹与判分。原始 `shard-01/travel.json` 的 SHA-256 为 `de234fc97f25686a856fc2643ee6c455b2a399fef34cb474b49a6aaf460f535f`，独立复判 `ts-travel-memory-transport-final-audit.tVcSoVzn/verified.json` 为 `4c9ff7b8e824944e52f6dfabcaaf92d422e9be34217da7a0727659a480102a5b`。

向量窗口修复队列的前 **7/20** 个分片均以退出码 `1` 结束，独立审计累计 **0** 个共同有效配对。组 **237** 的 TypeScript 候选在读取记忆时达到本机 HTTP **300 秒**上限，组 **35** 的原生 Hy-Memory 在写入时达到同一上限。两组失败日志 SHA-256 分别为 `cf329d791e94374704b5b9a3111fa30f4279dff3edcd64f38425fd124e269306` 和 `854b7950bdd4fd607e3c974bd3928735900552711bacd6fd9ec2c633434f1134`。组 **70、244、85、96** 的失败日志记录了空生成终态，另保留组 **137** 的原批次超时记录及已复判结果。

组 **237、35** 已在单独队列按原冻结顺序启动补跑。复用组 **137** 成功采用的 `8f8416f` 运行器，双臂本机记忆 HTTP 时限 **1,800 秒**，Agent 时限 **900 秒**，保持原 TypeScript SDK、原生 Hy-Memory、题单、提示、工具及共享生成限流。补跑计划 `ts-travel-timeout-recovery-237-035.P91rOzaM/plan.json` 的 SHA-256 为 `47947dad062027ff1d4ffa6ddc635f1884a019fe7818f3f49c5475aaee7b745f`。评分回执待 `55285ed` 独立复算。原队列继续运行。

该补跑队列已结束，双方分片均与各自冻结协议一致。组 **35** 独立复算 **6/6** 个有效配对，TypeScript 对原生 Hy-Memory 的官方 **PS 为 16.67% 对 0%**，**SPS 为 72.22% 对 88.89%**，**SR 均为 0%**。组 **237** 的 Hy-Memory 在一条相同摘要的请求和补发中均返回无正文、无工具调用的 `length`，**0/8** 对共同有效。候选留下 **8** 轮原生行程和 **20** 份网关记录。当前没有该组两臂配对成绩。

同一补跑目录下，`status.json` SHA-256 为 `f0c26250245e983f20bb43e9987e0e95d5e655443955a218c29b5398035534b1`，组 **35** 的 `shard-05/independent-native.json` 为 `2a9c116d641226249c2b8c46ccd8bc19fcb9af7a56d1cb3c9a02ab7ad1f5852e`，组 **237** 的 `shard-03/travel-native-logs/hy-memory-gateway.jsonl` 为 `819a976ed95264415828fdb7e358f4f7ca865af562ca6015adca7837ee863a56`。

配置候选的单组公开开发分片现可保存完整候选臂检查点。回执在等待 Hy-Memory 前绑定候选原生行程、交付日志、网关收件、辅助模型收件和实际装配。收件齐全且与原冻结协议一致时，续跑复制已完成候选臂的原生提交，重跑 Hy-Memory，并由原生评分器结算两臂。历史失败分片缺少这一检查点，继续按各自冻结队列运行。

24 用组 **137** 已复核的原件构造中断场景，离线还原了 **8** 份记忆交付、**16** 条网关记录、**28** 条辅助模型收件，并核对恢复后的原生行程摘要。修改网关文件后恢复按预期拒绝。该演练不调用模型，未新增评分。复核 `ts-travel-candidate-arm-restore-rehearsal.O5M1U4n0/verified.json` SHA-256 为 `221098bfe4bed5abf1b5f669c2952f6e306594054a186cb1d23f8ecd5d0505bc`。本地 **167** 项评估契约与 **27** 项子测试通过。

原分片 **244** 已结束，旧候选原生文件有 **6** 轮行程，Hy-Memory 同一请求及其补发均收到未验证的空 `stop`，共同有效配对为 **0**。以已验证的 `8f8416f` 检出回移植候选臂检查点，得到 `fcd5f8d`。相对冻结检出只有 Travel 评估入口文件改变，原 TypeScript SDK、VFS、工厂、模型、题单、提示和共享生成限流均沿用。两臂采用已有补跑设置的 **1,800 秒**本机记忆 HTTP 时限和 **900 秒** Agent 时限。新候选运行时已在 24 编译通过，试跑等待组 **237、35** 的现有队列结算。若新一轮完整保存候选臂，且同期原生对照仍在同一请求及补发中返回空响应，按同一冻结协议只补跑原生对照一次，再独立复算官方判分。

试跑 `ts-travel-244-checkpoint-pilot.VFaroYsf/plan.json` 的 SHA-256 为 `24ea3082a9cf2a759897fa95ae6f675602c12c21edc396689f6719de9662a093`。本轮预检确认原始分片已退出、错误类型与两次网关收件一致，补跑计划尚无新增判分。

组 **244** 首次试跑在 Hy-Memory 侧中止，候选原生轨迹已写入检查点。对照补跑退出码为 **0**。离线核对候选的行程计划、提交和网关回执与首跑逐字相同，并从候选原生目录读回恢复时遗漏的用量文件。独立复算 **12** 份原生判分，**6/6** 位旅行者共同有效。TypeScript 对同批原生 Hy-Memory 的 **PS 为 50.00% 对 0%**、**SPS 为 91.67% 对 83.33%**、**SR 均为 0%**。本次复核零模型调用。回执 `ts-travel-244-restored-arm-audit.htlvsqfk/verified.json` 的 SHA-256 为 `3be730d061d5cedff66a1d01a11d64880e7190580344545213929e31cd255b35`，绑定恢复原件 `8fe949699dc7afbfeb886fee3da2b40aec41a30319d7ca65d9a785090b08fc1e`。

`e35be49` 在候选臂检查点中加入原生用量回执摘要，恢复时复制原始字节，独立复判校验复制后的用量摘要。旧检查点沿用原候选目录中的用量回执。**278** 项评估协议测试和 **27** 个子测试通过。

组 **129** 原分片在 Hy-Memory 作答时中止，首发及同摘要补发均以 `length` 结束且无正文、无工具调用。该组 **0** 对共同有效。原始网关回执 SHA-256 为 `b183ca4a75136cf3314971b0b51b84298fa92f7dc771793e2285a21e9412594c`。隔离运行器 `aaf6190` 回移植用量回执修复，冻结原候选配置、题序、提示、共享限流及 **900 秒** Agent 时限，两臂本机记忆时限为 **1,800 秒**。计划 `ts-travel-129-checkpoint-recovery.KB14Zwik/plan.json` SHA-256 为 `f6885b412f61fda7a08ce8cd9a42d3d85d194de0a0bfbf0a29150ffd31a5a360`，队列已通过预检并等待组 **217** 结束。

组 **129** 的隔离运行保存了完整候选检查点。仅补跑 Hy-Memory 时，候选网关收件按字节复用，SHA-256 为 `9501a7f1b7f5138fd3c57ca3d448b2fd581b2eaf1b491813778f8d0d6bbc5ae9`。两次 Hy-Memory 尝试各在一次请求及同载荷补发中先收到空 `stop`、再收到空 `length`。两轮均无共同有效配对。补跑回执 `ts-travel-129-checkpoint-recovery.KB14Zwik/resume-control/shard-11/travel.json` SHA-256 为 `fbabb08847eecc586ecf70b173c26dc8e75deab27375a9183c1159fd6608d8072`，补跑 Hy-Memory 网关记录为 `de077cdaa42eab7ce261fa8b37f25644bc841899bda39f863e9c9a86c8cb8538`。

组 **1** 的原分片退出码为 **1**。Hy-Memory 在交互后的原生 `add(memory_entry)` 调用达到本机 HTTP **300 秒**时限，**0/8** 位旅行者共同有效。原 `shard-12/travel.log` SHA-256 为 `9d3a2e1aa599bd0ebab7ad35bfb74cf24abfa3f63ebe38db19a5be4a3f6a19eb`，原分片收件 `travel.json` 为 `0911b25790b801778a1401ad46e21b5684fc836450fbddb4168b6d0d468577e1`。同一冻结 SDK、原生提示、原题序和共享限流已通过隔离补跑预检，沿用双臂本机记忆 **1,800 秒**及 Agent **900 秒**时限。组 **129** 结束后，组 **1** 的首轮隔离运行已启动。控制器 `ts-travel-1-checkpoint-recovery.NM4UD289/plan.json` SHA-256 为 `4d2c9113ac4ad6ad3ed8142a3a97ca53a016678dee848c9af98b2f88c1c05e1c`。

组 **1** 的隔离补跑按预期协议结算，首轮即有 **8/8** 位旅行者共同有效，双方 **16** 项原生判分已独立复算。TypeScript 对同批原生 Hy-Memory 的 **PS 为 100.00% 对 0.00%**、**SPS 为 100.00% 对 66.67%**、**SR 为 100.00% 对 0.00%**。成绩归属该冻结装配、对称时限和单组公开开发题单。`ts-travel-1-checkpoint-recovery.NM4UD289/first/shard-12/verified.json` SHA-256 为 `2dfc93ccc3ebcb5895ee3cd29b473d019930c87882a7cb9c3aa6bfe1b3cf5df5`，同目录的 `travel.json` 为 `0c7f819b3d4a127c987a95b9739a56853081f5ff212cc93a848ef6fb32740f0a`。

向量窗口修复队列前 **10/20** 个分片均已终止且各有 **0** 个共同有效配对。新增三组 **40、145、155** 的回执均显示原生 Hy-Memory 在本机 HTTP **300 秒**处超时。组 **40、155** 中断于初始历史写入，组 **145** 中断于交互后写入，三个分片的退出码均为 `1`。同批候选臂留存 **13、17、17** 份网关收件。原故障日志 `ts-travel-bounded-vector-full-dev.6a5mEw7u/shard-07/travel.log`、`shard-08/travel.log`、`shard-09/travel.log` 的 SHA-256 分别为 `2a54f2f596955cdc4ae70ae8c5b8eb14c0c60e64759ed5f8bc11935d142c44a1`、`fceb3b2fabca29dd6187caae2df154352875e9d04117e54792f1d006aadb1ab9`、`9fea584a9f19107228f24e2af46673ae189004dc524aed514c6053189aaf0c71`。

使用已验证的 `8f8416f` 评估入口和原 `71c0d5e` TypeScript 装配，在独立存储中按 **40、145、155** 顺序补跑。两臂本机记忆 HTTP 时限为 **1,800 秒**，Agent 为 **900 秒**，沿用原题单、原生提示、工具、共享生成限流及 Hy-Memory 对照。三个分片已按原始终态、运行器和冻结装配回执完成预检，首组已启动。补跑目录 `ts-travel-native-write-timeouts-40-145-155.DZglTQrH` 的 `plan.json` SHA-256 为 `44f403c44754ec2088f49357984d7a44ed22193bb5445bab21bbfd8b08ddf290`，`expected-protocols.json` 为 `eaca97a27c878ff292088f35512e1e93879f6b15fe72d37b0b27c07c1f949071`。

组 **145** 的隔离补跑通过冻结协议逐字段核验。双方 **16** 份原生判分独立重算，**8/8** 位旅行者共同有效。TypeScript **PS 37.50%**、**SPS 96.88%**，同批原生 Hy-Memory **PS 0%**、**SPS 83.33%**，双方 **SR 均为 0%**。本组使用复跑后的双臂收件。原生回执 `ts-travel-native-write-timeouts-40-145-155.DZglTQrH/shard-08/travel.json` SHA-256 为 `35851e053fae0b3d15b086185b651d9137a83ec2a9555e8ea8f2e5bc5d56c85b`，独立复核 `ts-travel-145-write-timeout-native-audit.SxA5niKG/verified.json` 为 `5942c0a583325a496e50ef01a5d6a7b304f8f98cb859ea48b796cfe944bd4d3e`。同队列首组 **40** 为 **0** 对有效，第 **155** 组仍在补跑。

组 **40** 的隔离补跑已从初始写入推进到原生 Hy-Memory Agent 作答，随后同一请求及补发均在 **900 秒**的网关时限处以 `APITimeoutError` 结束。该组以退出码 **1** 收件，**0** 对共同有效，队列继续执行组 **145**。补跑 `shard-07/travel.log` SHA-256 为 `b0575aa50fee8466167dadf989f4dd4348d29de8660fe3ffd6a370f0ecd3e549`，`shard-07/travel-native-logs/hy-memory-gateway.jsonl` 为 `74aea7f15dfd39dab780a2e3d246bc212cd1da187464d9ac474502a2162d1137`。

原队列第 **11** 个分片为组 **217**，已以退出码 `1` 结束，**0** 个共同有效配对。故障出现在原生 Hy-Memory 写入初始历史时，本机请求达到 **300 秒**时限。原日志 `ts-travel-bounded-vector-full-dev.6a5mEw7u/shard-10/travel.log` 的 SHA-256 为 `6145e87095b3c501e0748ef2de3aaf65b6bc40220e683024b7f5f92779b28289`。单组回执已绑定原冻结 SDK、双方 **1,800 秒**本机时限、**900 秒** Agent 时限和前置三组补跑，队列等待其释放评估环境。隔离补跑 `ts-travel-native-write-timeout-217.90MrckFA/plan.json` 的 SHA-256 为 `965622261c706f035a68df39e2af1c1069adea7c1052812c01d08bae275b8450`，预期协议 `expected-protocols.json` 为 `247a1aa70f48829d9874983afc014597994d44c6462a044dbc2150e49140686c`。

组 **155** 的隔离补跑已独立复判 **8/8** 位旅行者，双方 **16** 项原生判分经核验。TypeScript **SPS 89.29%** 对原生 Hy-Memory **0%**，**PS、SR 均为 0%**。回执 `ts-travel-native-write-timeouts-40-145-155.DZglTQrH/shard-09/independent-native.json` SHA-256 为 `547330728de3ff8ba6a9e80b7695dfdb17c1546441d609b93bfaa44c25afdf25`。组 **217** 的隔离补跑进入双臂作答，候选与对照各有一次请求和同载荷补发收到空 `stop`，当轮 **0** 对有效。补跑原件 `ts-travel-native-write-timeout-217.90MrckFA/shard-10/travel.json` SHA-256 为 `9a653ac0fcdbbf22d611df2a604f1b67f62eb48603ead1781d55c5c1424e45e0`，两臂网关收件分别为 `cd2c8eb7520b297eb867bbe0d3e7d5f426805ddacc9ebeec52d85132568fab98`、`c1ca3152ffe78e70dda9b9568b4d8efdc6aa71bdf57c6b483a66f8449ef57955`。

原向量窗口修复队列第 **16** 个分片为组 **176**，退出码为 `1`，**0** 对共同有效。候选同一请求两次收到空 `length`，原生 Hy-Memory 的请求与补发分别收到空 `stop` 和空 `length`。未发布完整原生配对。原回执 `ts-travel-bounded-vector-full-dev.6a5mEw7u/shard-15/travel.json` SHA-256 为 `9af4e35771687424d29510bd4409d2c728156c599a6629e5042deccdb17e3c72`，候选与对照网关收件分别为 `5b31473e1d04a2d57202205f7e303c392413cec4efed2d8ad58df5f242756aaf`、`9d6206a49a09306aaf1c2f556baa28ab466eb965df2326d9deb8cab12f09ccb3`。

向量窗口修复队列已有 **18/20** 个分片退出。第 **17** 个分片（组 **108**）已写出完整原生评分，旧入口随后对单组分片执行整批 **100** 位共同有效旅行者的检查，以退出码 `1` 结束。主线入口已经只在未分片的正式运行结束时执行该检查，分片合并继续要求整批达到该分母。

以 `55285ed` 的独立核验器在 24 上根据原冻结开发题序、原生轨迹及网关和辅助收件重新计算 **16** 项官方判分。本次复判使用原始收件，模型新增调用为 **0**。组 **108** 有 **8/8** 位旅行者共同有效，TypeScript 对同批原生 Hy-Memory 的 **PS 为 12.50% 对 0.00%**（+12.50 个百分点）、**SPS 为 83.33% 对 71.88%**（+11.46 个百分点），**SR 均为 0.00%**。这组分数来自原队列的冻结设置，既有隔离补跑仍按各自设置记录。

原队列 `ts-travel-bounded-vector-full-dev.6a5mEw7u` 的 `shard-16/travel.json` SHA-256 为 `6129a0425eb7416fbc8eba1f06ef45c2821421efe2150642dee787302a1518d7`，`shard-16/travel.log` 为 `b774e834a40416a77e50db137ada9fb90a65e28b97784532e39e1e28c5ed30a8`，`plan.json` 为 `5dffdf134f5d649b8f8bab235215cb5283e29b7ca40bf721373d75dd9c7f98fd`。独立复判 `ts-travel-108-frozen-audit.ulQy6u7M/verified.json` 的 SHA-256 为 `3e8b1588cae3c3da98a36a2d903e04cd18b05613a40ce187827191c26864641f`。

第 **18** 个分片（组 **228**）在原生 Hy-Memory Agent 作答时退出。同一请求及补发均以 `stop` 结束，正文和工具调用均为空。候选留下原生行程，`shard-17/travel.json` 的配对评分行数为 **0**。该原生回执的 SHA-256 为 `a05790a6664fdba146fab41615aff656e6a76f44698dc34c0ca6ced0eb6645d7`，`shard-17/travel-native-logs/hy-memory-gateway.jsonl` 为 `8b5b39799293ed29a5cf1c2c1bf795ee0a21f27cb40df551ffca188697b707bd`。

组 **228** 的原分片未生成候选臂恢复检查点。隔离队列将从原起始状态评估两臂，再按完整候选检查点决定是否补跑一次对照。沿用 `71c0d5e` 的冻结装配、原题序、原生提示、工具和共享限流，双方使用 **1,800 秒**本机记忆时限和 **900 秒** Agent 时限。控制器通过预检后等待组 **1** 收件，组 **1** 结算后已启动第 **228** 组的首轮。`ts-travel-228-checkpoint-recovery.9QdVm3Ll/plan.json` SHA-256 为 `3eda273d178c501a6b6e01e84b2c51afa2f52b68480c65db657ee1cced898e82`，`expected-protocols.json` 为 `7c1963b26b80650fe434e506d8244c837f9a5c3be8b707f4ed6ed2cb3a80dcd6`。

组 **228** 的隔离补跑已结束。候选在同一请求及补发中均返回空 `stop`，Hy-Memory 在同一请求及补发中均返回空 `length`。**0/7** 对有效，未形成可供续跑的完整候选检查点。隔离终止状态 `ts-travel-228-checkpoint-recovery.9QdVm3Ll/status.json` 的 SHA-256 为 `8531906b722b1dbd53a9fed3a2d08de15efb76e1c0cad3127d7b1cef322e3582`，原生回执为 `3fb604a5a9b3f51917f56f02722b32189bf00ce24332c630fe564ab0b89be491`。

第 **19** 个分片（组 **13**）在原生 Hy-Memory 本机记忆写入等待 **300 秒**后以 `ReadTimeout` 退出，**0/6** 位旅行者有配对评分，未产生候选检查点。原队列 `shard-18/travel.json` SHA-256 为 `efe9077dc1d871015fe0bf9402a3ebc7da1b6a1bb0fe0595a63068b4446e9c5a`，`shard-18/travel.log` 为 `46776a6ce7e9009c042ed4569a09cfdd2fd1553c7c7b5dc5dfe3f9df02135102`。

组 **13** 的隔离控制器已核验原候选装配、原题序、原生提示、工具和共享生成限流。两臂沿用 **1,800 秒**本机记忆时限和 **900 秒** Agent 时限，从原起始状态执行，当前等待组 **228** 退出。回执 `ts-travel-13-checkpoint-recovery.a0JtEVgY/plan.json` 的 SHA-256 为 `f1b6733d5edeeddc0dd34764ddcfd9c4d44c53cad11e05efabd269b8bb74168e`，`expected-protocols.json` 为 `fdeb523d7f04e32fb9c9927d2335cbb8d54399c4cfa3a6d916ca25b6058eeb43`。

组 **13** 的首轮隔离补跑已保存完整候选检查点。Hy-Memory 同一请求的首次与补发均为空 `stop`。控制器随后从该检查点只续跑原生对照，候选的 **17** 条网关收件逐字一致。续跑中 Hy-Memory 又有同一请求的首发和补发均为空 `length`，两轮各 **0/6** 位旅行者共同有效。终态 `ts-travel-13-checkpoint-recovery.a0JtEVgY/status.json` SHA-256 为 `cda25de0465049082416bf19d2da8096d7a61ad31d6d713cbc99c3bb41514ced`，两轮原生回执摘要分别为 `42bad9f2b6d93b1bb507537daac69777a062965d62618ab1033aa51e10836fa6` 与 `1a76bf33384b3e60de344c9960f4ba384730407fa1463cb6523c1564965ef31d`。

向量窗口修复 `71c0d5e` 的原始 **20/20** 个分片均已退出。仅第 **17** 个分片（组 **108**）留下已独立复判的 **8** 对。末组 **204** 的 Hy-Memory Agent 先后对同一请求返回两次空 `length`，**0/8** 对有配对评分，未生成候选恢复检查点。原队列的 `progress.json` SHA-256 为 `0e421033314a9d4fcc382ca14e239087d3bea1e6a4a534767cf6717d34095272`，`shard-19/travel.json` 为 `f7c5d11b345c030d7b2f1ba3201e02094d5d317c761b6d71550e7c672561b155`，同分片 Hy-Memory 网关收件为 `fe34911ee94065cce5968af906d4048c26bdb1351ae8a409cdb0f18ca8c27ca2`。

组 **204** 的隔离补跑保留原候选装配、原题序、原生提示、工具和共享生成限流。两臂从空状态开始，沿用其他隔离补跑的 **1,800 秒**本机记忆时限与 **900 秒** Agent 时限。控制器已通过预检，等待组 **13** 退出。运行 `ts-travel-204-checkpoint-recovery.dbDKutx4/plan.json` 的 SHA-256 为 `a0041dc6a0f622d98224360cb41910a3a67a4a5e24e55c95dfe30400cc54cdca`，`expected-protocols.json` 为 `bcc7b9c7a66a9a0cd586928ae8e032003ab32c97c2b385d2f1018730317ab607`。

组 **204** 的隔离补跑已结束，**0/8** 位旅行者有配对评分。候选 Agent 同一请求首发和补发均返回空 `length`。原生 Hy-Memory Agent 的另一请求首发返回空 `stop`、补发返回空 `length`。原生评分行为空，候选检查点未生成。终态 `ts-travel-204-checkpoint-recovery.dbDKutx4/status.json` SHA-256 为 `8ab0a23b96c791e5282c1b6cb865d7ea3a5b0d55dbb6a03bc7a72fd01e4e5f1a`，隔离原生回执 `first/shard-19/travel.json` 为 `a5392cbac52d9f7d6a8041091da1b317920a3c74441b3f722d47a25f294f8c95`，两臂网关收件分别为 `975e26d68b48c23ba01593872b21a9b3f84f7283f4101ebfbe7212a572784ff4` 与 `f56fe10b695ff1708434ba958028ede88aa7d69cd122846749168f0fca01cd38`。

#### Travel 冻结开发题单覆盖与续跑

对 `71c0d5e` 的 **20** 组原始题单逐组核对候选冻结摘要、题序、同批 Hy-Memory 对照和官方复判回执。题单共 **145** 位旅行者，当前有 **7** 个不同组、**52** 位旅行者共同有效，覆盖 **104** 项经独立复算的官方判分。原始 **300** 秒本机记忆时限的已验证组为 **108**（**8** 人）。两臂均使用 **1,800** 秒时限的隔离补跑组为 **137、244、35、145、155、1**（**44** 人）。这次复核只统计覆盖，各组分数归属各自协议。

在剩余组中，**85、96、222** 的原生 Hy-Memory 在同一请求补发后仍收到空响应。**160** 在初始记忆写入达到本机 HTTP **300** 秒时限。**176** 两臂各有一次请求及同载荷补发均收到空响应。以上 **5** 组此前没有隔离补跑，合计 **37** 位旅行者。已按上述冻结顺序通过预检，控制器等待此前的组 **204** 退出。两臂继续使用相同的原生提示、工具、模型和共享限流，沿用 **1,800** 秒本机记忆时限与 **900** 秒 Agent 时限。当候选检查点完整且原生对照再次出现可核验的空响应时，可续跑一次对照臂，再用原生评分器结算。

初次预检在读取失败回执时要求显式出现 `jointly_valid`，原回执只有空评分行，因此提前退出。修正后逐组交叉核对空评分行、退出码及原队列的零有效数。两次预检新增模型调用均为 **0**。

覆盖复核 `ts-travel-frozen-development-coverage.ZGyBOmDI/verified.json` 的 SHA-256 为 `7f8d7525c4217ee310f8d1a433cb4043ae389c6600998a65d7a7f87219c94ae0`。续跑 `ts-travel-unattempted-frozen-recovery.B4oWiA1B/plan.json` 为 `36bd1a9909bf61a0af89b98523cc75059ac6af560a05836ec48848df2cfc8594`，`expected-protocols.json` 为 `02d7b3750ced295bbd2a7f829ae2f1bb4d86f0d447c36e00f8a1225af5e0a118`。

组 **204** 退出后，五组补跑的首个控制器在写入组 **85** 的阶段状态时触发 `TypeError`。状态函数的位置参数和关键字参数都绑定到 `phase`，异常发生在创建原生日志和启动评分子进程之前。核验了退出码、调用栈和空的首轮目录，首个控制器发出的模型请求为 **0**。原控制器 `ts-travel-unattempted-frozen-recovery.B4oWiA1B/status.json` SHA-256 为 `7cb918b429c2800a1fd9f1215bf41b199d91fb636f0a7fff24d622144bb0c2c8`，`run.log` 为 `77e2c9f2b3bf6ecc6e21f49f4ba0d9f83ed3a70790251352735f31d5dff51e83`。

修正状态参数后，在新的隔离目录逐项核对五组冻结题单、候选装配、原生提示、工具、模型、限流及双方超时设置。新旧协议在归一化各自的日志目录后逐字段一致。组 **85** 的冻结原生驱动已开始运行。续跑目录 `ts-travel-unattempted-frozen-recovery-v2.k1HN11bq` 中，`plan.json` SHA-256 为 `47de86f94d058e559a77bfe4a301a9d1bc45a6206ebbb427605b35ea9bc78384`，`launch-recovery.json` 为 `09a7725d1f6e2af53edf4ff6d9a4403930487795d8dc5b017c5edfe536770197`，`run.py` 为 `fbc1071cff2d04e76265606d059faa458705481977320e7b2b83ae8c9481fe63`。

组 **85** 与 **96** 的首轮及接续回执已独立核对，两个组各 **0/7** 对共同有效。组 **85** 的 TypeScript 在同一请求上两次返回空 `length`，Hy-Memory 先后返回空 `length` 和空 `stop`，候选检查点未生成。组 **96** 两次运行的候选生成收件逐字一致，原生 Hy-Memory 在每次运行各有一份请求两次返回空 `length`。两组的原生 Agent 输出上限均为 **32,768** token，开启思考，传输时限为 **900** 秒。第 **222** 组的首轮与对照续跑另行记录。

独立核对 `ts-travel-85-96-frozen-failure-audit.ZN6hPVAc/verified.json` 的 SHA-256 为 `9910bc2dadd43cccd6a1ddb8f7a03b19584ccb622b46ca82d20b8e57bba3d9d7`，绑定首两组的原始回执、各臂最后两次生成收件及第 **96** 组的候选检查点，新增模型调用为 **0**。

组 **222** 首轮 **0/7** 对有效。TypeScript 已完成作答并保存检查点；原生 Hy-Memory 对同一请求先后返回空 `length` 和空 `stop`。已核对首轮的冻结协议和两次请求摘要。控制器已进入对照续跑阶段，载入首轮候选检查点。原始目录 `ts-travel-unattempted-frozen-recovery-v2.k1HN11bq/group-222/first` 的分片 `travel.json` SHA-256 为 `62e1d7112c2d6345579f97bea84ea8fa7ab183cf3a03e38994cdc56cde1676ad`，`candidate-arm.json` 为 `79bf7be1528ee10ecf035d657c2881a6ef8b55fb51c982a562c089a59b5c9aa8`，Hy-Memory 网关日志为 `45350476f83eca3a624ab7eb731c70612f1c717e5b0b5d6e069f974eeac14539`。

组 **160** 同样以 **0/8** 对结束，两次原生运行均退出码 **1**。两次评估协议分别与冻结首轮、续跑计划逐字段一致。TypeScript 候选复用同一 **17** 条已核验的生成回执，候选装配与辅助模型回执一致。Hy-Memory 首跑 **9** 次调用、续跑 **23** 次调用，分别 **6** 次与 **18** 次响应核验成功，两次各记录 **3** 次无可见正文或工具调用的 `length`。两次终止的请求摘要不同。该组仍无可计分原生配对，队列已进入组 **176**。原始目录 `ts-travel-unattempted-frozen-recovery-v2.k1HN11bq/group-160` 下，`first/shard-14/travel.json` SHA-256 为 `05756d0bc980ea1177a92b3d91f4a56c451e8830d9bdfcf0718c66f5f41cf2f1`，`resume-control/shard-14/travel.json` 为 `e5c557b3d721a4937167c6f8591bc9b89bde2a16149b5e183829d6cad86b4f11`。

组 **222** 对照续跑的候选网关收件逐字一致。原生 Hy-Memory 对同一请求先后两次返回空 `length`，该组最终 **0/7** 对有效。续跑分片 `travel.json` 的 SHA-256 为 `c22df668024994f9f89eab675965aa63f7859fb286ceb4b71ff097e1afb384e7`，原生对照网关日志为 `562b32715f645b48d86d3ea78f4c22dc47a4dc5f9bae839bd3c4582f5dfda97a`。

五组补跑已结束。终态冻结了五组共八次原生尝试的回执，**0/5** 组、**0/37** 位旅行者形成共同有效配对。组 **176** 的原生首轮退出码为 **1**，回执 SHA-256 为 `ffbfa45a675585bd70615d89b064867b5def8bd2ed212b0c71c0428113bbbe98`。整批 `ts-travel-unattempted-frozen-recovery-v2.k1HN11bq/summary.json` SHA-256 为 `26de7b1386e096a7112344933d5820810df4d47859be6f9fadcd9ebc8503f9f0`。同一冻结开发题单按组去重后的有效分母仍为 **7/20** 组、**52/145** 位旅行者。独立的两臂关闭 Agent 思考试验已进入执行。

使用冻结的上游评分器合并复算 **1,800** 秒记忆时限下已有有效双臂的 **6/20** 组、**44/145** 位旅行者。组为 **137、244、35、145、155、1**。候选 `71c0d5e` 装配、原生 Hy-Memory、模型、工具、提示、共享限流及 Agent 超时一致。恢复运行器版本按收件记录，独立逐人复算 **88** 项原生判分，无新增模型调用。等组 SPS 的 **+20.89** 个百分点由 **4** 组领先、**2** 组落后构成。原 **300** 秒批次组 **108** 的 **8** 人单列。

| 原生指标 | TypeScript | 同环境 Hy-Memory | 差值 |
| --- | ---: | ---: | ---: |
| PS | 38.64% | 0.00% | +38.64 个百分点 |
| SPS | 89.17% | 68.29% | +20.89 个百分点 |
| SR | 16.67% | 0.00% | +16.67 个百分点 |

逐人全项通过 **17/44 对 0/44**，两侧均未通过 **27** 人。整组完成 **1/6 对 0/6**。`ts-travel-frozen-recovery-native-rollup.IXwkFzHF/verified.json` SHA-256 为 `bcb58d0a7fb7532a5d7f40935708a7e454b7257b2c51d5174e73ad5ab9b63fcb`，共用协议摘要为 `e969a304c3a1ee4beabfbb1c7c11d98b9a592fa1fab4050fd6516776cd279689`。

#### Travel 两臂关闭 Agent 思考的完整开发试验

关闭思考的对照试验已在隔离目录完成预检，覆盖公开开发题单 `2026-W52` 的全部 **20** 组、**145** 位旅行者，以原生 Hy-Memory 配对。候选沿用冻结装配及引擎，执行器沿用已核验的候选检查点修复版本。两臂从空状态运行，使用原生提示、同一工具和共享限流，Agent 输出上限 **32,768** token、Agent 时限 **900** 秒、记忆时限 **1,800** 秒。协议逐组核对题单、模型、环境、原生对照和原评分器。此试验单独结算，原思考开启批次保留自己的有效分母。

预检及排队均未产生模型调用。运行 `ts-travel-thinking-disabled-dev.oZhGbp1N/plan.json` 的 SHA-256 为 `169ac2d4f2aeb42caec0a90cb4768d0f6cfa03b30ea6787bbc8339876a5b5bbd`，`expected-protocols.json` 为 `f86eeb4a3219c7e17c8b2e831e4d213d2388e9a76a5065f18dfc363f010e9403`，`run-frozen-travel.py` 为 `f523378ea18df421d620b306bea1a84aea689b617216c94a133f625e8b122a6a`。控制器等待 `ts-travel-unattempted-frozen-recovery-v2.k1HN11bq` 结算。

关闭思考试验的首组 **70** 已独立复判。原生评估器正常退出并保存 **7/7** 位旅行者的双臂回执。外层控制器在比对路径时退出，预期日志路径漏掉了组目录。续跑按首组原始回执所在的分片目录验证日志路径，其余协议字段逐项一致。TypeScript `aaf6190` 的 `qwen38-27b@2.0.1` 与同批原生 Hy-Memory 的官方 **PS、SPS、SR 均为 0.00%**，两臂各核验 **210** 次成功的工具调用响应，独立复算 **14** 次原生判分。复判新增模型调用 **0**，原始首组无须重新作答。

首组原始 `group-70/shard-00/travel.json` 的 SHA-256 为 `2e23962137aa7986e32ccf83e557ec4080ba4da09ad6bc3c5f10a41d8222b333`。续跑 `ts-travel-thinking-disabled-native-continuation.oTSCcdl2/group-70-verified.json` 为 `1a87dc85660d2c19185707450d54a906ab4aa545e5ec5638a22b72c69a60d634`，同目录 `plan.json` 为 `3ab4b310162529edfe9db9290469cd4f5358c6e758d7b18ca4f61ee9206fbac0`。续跑按原题序进入组 **137**，剩余 **19** 组继续结算。

关闭思考批次已核对原题序前 **4/20** 组（70、137、244、237）。**3/4** 组、**21/29** 位旅行者共同有效。候选与同批原生 Hy-Memory 的等组 **SPS 为 8.33% 对 0.00%**（**+8.33** 个百分点，1 胜、2 平、0 负），**PS、SR 均为 0.00%**。组 **137** 的 SPS 为 **25.00% 对 0.00%**，其余有效组逐项为 0。组 **237** 无共同有效配对。核对 **42** 项原生判分，新增模型调用 **0**。`completed.json` 前四组的观察摘要为 `45f39e4cf1cc7fbd5cd25930138cc3277800af1e1d68da2cb0a57c036165d2ab`，组 **137**、**244** 的独立回执摘要分别为 `4b90bd1eb48d853c5c923ba8a7ee0c1c544d40b407c7bdd9872e630cfb86c146` 和 `42080a0b6a0562a9c579576efd748476a2b83d085e4a6dd14df5abf15dd4cf45`。

组 **85** 的首轮原生补跑退出码为 **1**，**0/1** 组共同有效。原生 Hy-Memory 的 **7** 份网关收件有 **4** 份验证通过，另两次为空 `length`、一次为空 `stop`。最后同一出站请求的两次尝试分别为空 `length` 和空 `stop`，本组未产生可配对原生轨迹。隔离队列已接续组 **96**。`ts-travel-unattempted-frozen-recovery-v2.k1HN11bq/group-85/first/shard-04/travel.json` SHA-256 为 `b49fc9589c2bf0ab508121408193240e6082f0679be3c498a3738f749331f1dc`，同分片 `travel-native-logs/hy-memory-gateway.jsonl` 为 `5355b053b8d58f7b6a4ae2810e68e548e433366484bcd8d3e615e399c20d9447`。

关闭思考批次的终态核对覆盖全部 **20** 个冻结开发组、**145** 位旅行者。组 **70、137、244** 的 **3/20** 组、**21/145** 位旅行者共同有效。离线再次复算 **42** 项原生判分，三份复判回执与原件逐字一致。TypeScript `aaf6190` 与同批原生 Hy-Memory 的等组 SPS 为 **8.33% 对 0.00%**（**+8.33** 个百分点，1 胜、2 平、0 负），PS 和 SR 两侧均 **0.00%**。终态 `ts-travel-thinking-disabled-native-continuation.oTSCcdl2/summary.json` 的 SHA-256 为 `504725889171cd1e1ed2440924ea21d10f5e1903e88dd3956fa16187f23b535c`。

逐组核对其余 **17** 组的原始退出记录。组 **237**（**8** 人）在原生 Agent 请求时超时，组 **85**（**7** 人）在候选写入记忆时触发连接错误。后续 **15** 组（**109** 人）在原生 Hy-Memory 启动时查询冻结辅助模型目录，收到相同的 `ConnectError` 并在写出原生评分回执前退出。对应 **15** 份工作进程日志 SHA-256 均为 `0c58d84d21b667c8b7e390038452eea17c595aa8bf434ee99fbd6f83279344c2`。

隔离补跑逐项绑定 **17** 组的原生轨迹缺口、冻结题序、候选装配和运行协议。保留三组已验证结果，两臂沿用原生提示、关闭 Agent 思考、原模型与共享限流。从组 **237** 开始，每组启动前用合成文本实测原嵌入和重排服务。预检和既有结果复判新增模型调用 **0**。控制器正在等待原辅助服务，计划 `ts-travel-thinking-disabled-recovery.931GdWLP/plan.json` 的 SHA-256 为 `79480fcfbb0adce67e82c87a6d9309c82064bcdbb93f3bb0ca76e96dca6e0cb9`。

### MemoryArena Search 共享生成限流

Search 原生入口将 Agent、官方裁判和 TypeScript SDK 的模型调用接入同一个共享限流。参考原队列冻结的公开开发池、`2026-W52` 轮换和 `qwen38-27b@2.0.1` 预设，在保留 `950d17e` SDK、VFS、工厂树的干净运行器 `0dd3f12` 上开始与原生 BM25 配对。计划 **110 组**。首个网关快照有 **11/11** 个请求正常返回，当时的共享上限为 **2** 个在途请求。题单、答题模板、原生裁判与取证预算沿用原计划。

`ts-memoryarena-search-gated-dev.v7vDw12b/generation-gate-verified.json` 的 SHA-256 为 `c04ec228b2ec3b95eb7b02b7476d609e27e90524e970ad25640037ad78798f73`。原队列在发起评分前完成交接。Math 与 Physics 的冻结批次继续等待原有前置进程和新 Search 批次结算，调度目录为 `ts-memoryarena-reasoning-frozen-queue.DM6n1443`。

原批次首组 **371** 的候选临时归档包含一条 **131,065** 字符记录。离线复放用同一旧引擎得到 **205** 个向量窗口并复现上限拒绝。修复 `0e01829` 用 **64** 个窗口覆盖分布在原文中的 **51,200** 字符，原文按权限可完整读取。`ts-search-bounded-vector-replay.pQ84vy7n/verified.json` 的 SHA-256 为 `fc88d48e4b98d1d7f3b4d1669fb92db93b47bea2a3991061397a62bdbd409e86`。

首组原生 BM25 的 **10** 步均已独立复判，单侧 PS **0%**，末题未通过，**0/1** 组共同有效。`ts-search-first-native-bm25-audit.lbWRWBjW/verified.json` 的 SHA-256 为 `8f16c36b833fc22860a0a10aee0c79b52edca276112cb73f266048b7b6e67dd7`。修复版 `0e01829` 在 `ts-search-bounded-vector-full-dev.zjHT2FgQ` 启动整池 **110** 组，沿用相同 `2026-W52` 题序、原生 BM25、原生提示及共享限流。`plan.json` 的 SHA-256 为 `854798358a46ebc11ce695eaec63e1a7409e03774d266a6751fd906dbe7e2f2b`。

修复版首组 **371** 已完成候选与同批原生 BM25 的配对。按冻结题单、原生日志及裁判回执离线复核了双方各 **10** 步，**1/1** 组共同有效，双方各 **0/10** 步正确，官方 **PS、SR 均为 0%**。复核绑定原候选提交、题单、共享生成限流、原生答案提取规则和 tokenizer。其余组继续按同一计划评分。

独立复核 `ts-search-bounded-vector-first-pair-audit.bk7DS9bg/verified.json` 的 SHA-256 为 `18bf100eccd034964aec1c6458921d95ad0e9f44d36d8017f53f894386d7f62b`，同目录的原始快照 `raw-snapshot.json` 为 `d04d5f5f510acaf57dae79d6a68c79377c3961522e5089cb0aa839dcf1f05c35`。

首组归档的离线诊断核对了 **20** 条原生步骤日志和有效裁判结果。候选与 BM25 分别发起 **170／147** 次 Agent 请求、**260／238** 次搜索，两臂各有 **22** 次请求因输入预算省略早先工具观察。候选 **9/10** 步交付了记忆正文。两臂各 **7/10** 步的末次模型响应标为 `stop`，候选另 **3** 步、BM25 另 **2** 步用完 **35** 轮且仍停在工具调用，BM25 剩余 **1** 步末次响应为 `length`。两臂各 **10** 步均从最后一段文本提交裁判。结论限于这一个公开开发组，沿用原生提示及迭代上限。取证未发起模型调用，传输与结束状态复核分别为 `ts-search-group371-transport-diagnostic.3gmolz9v/verified.json`（`dc2c8410cb8401c613f8176899c406c2844cd06b3923f071d95b3a71d3ed766b`）与 `ts-search-group371-completion-diagnostic.9t6suq4h/verified.json`（`a3f9e3a75eaf3661ae006c9bacfd391a19a1c1ba5daa1ff80141e1cc67beb31f`）。

第二组 **599** 已独立复核。原生 BM25 的 **8** 步均有可复算判分。候选第二步在 **35** 轮内只发起工具调用，原生答案提取回退为完整结果，共 **7,543,537** token，记录 `SearchAnswerTooLong`。前两组 **1/2** 共同有效，候选与同批原生 BM25 的 **PS、SR 均为 0%**。复核 `ts-search-bounded-vector-after-first-pair.SMrPV57G/verified.json` SHA-256 为 `2f38aa03f5fd41ff435d44a6dce38173b878acf470fc2a876ce293b04389b5e5`。

第三组 **1176** 两臂均完成 **5** 步，各有 **3/5** 步正确，TypeScript 在第三步胜出，原生 BM25 在末题胜出。累计 **3/110** 组已复判，其中 **2** 组共同有效。两臂等组 **PS 均为 30.00%**，TypeScript **SR 0%**、同批原生 BM25 **50.00%**（末题 0 胜、1 平、1 负）。前两组原始记录逐条一致。复核 `ts-search-bounded-vector-after-two-pairs.AawqZJwG/verified.json` SHA-256 为 `4a550e013a0c5f9b1b1d9f9009f1216203bac81baf94ea94ae2c4a24777cdca7`，同目录 `raw-snapshot.json` 为 `b5453859310d0558ad2524dee596726e1387fb5ca2a19a88c784d5b97d843cbf`。

原配置的第 **4** 个开发组 **50** 已独立复判，前 **3** 组原始回执逐条一致。候选第 **4** 步和原生 BM25 第 **1** 步遇到无作答文本，原生回退分别为 **4,967,295** 和 **8,890,042** token，超过裁判上下文。累计 **4/110** 组复判、**2/4** 组共同有效，已有效组的分数保持一致。回执 `ts-search-bounded-vector-after-three-groups.CCnpbTNW/verified.json` SHA-256 为 `90490177cd10df0a2f45abe7713936d6bfe1fe01e2e0a0ac3954c7491682142c`，原始快照为 `288158559a528581ed40e1b1057ba6e1dfbdf3e0dbf14158c089106a85267b1c`。

第五个开发组 **294** 已独立复判，前四组原始回执逐条一致。新增组的 **10** 项双臂原生判分一致，两臂在 **5** 步中各答对 **4** 步，末题均答对。累计复核 **5/110** 组，**3/5** 组共同有效，两臂 PS 均为 **46.67%**，TypeScript SR **33.33%**，同批原生 BM25 **66.67%**（末题 0 胜、2 平、1 负）。复判零新增模型调用。回执 `ts-search-bounded-vector-after-four-groups.qStUz6zY/verified.json` SHA-256 为 `1b3baaa24d32a561e04e0bc1535174a8240d4c6b5caa23939af24a5287c7f5d1`，原始快照为 `ef8ea2af47e05f937d91ec4d480e48e0ef7b1042b036e50c0afaaa7d6b39ce76`。

第六个公开开发组 **1238** 已独立复判，前五组原始记录逐条一致。新增组两个原生臂各完成 **8** 步，双方末题均未通过。累计复核 **6/110** 组，**4/6** 组共同有效。两臂 **PS 均为 35.00%**，TypeScript **SR 25.00%**、原生 BM25 **50.00%**（末题 0 胜、3 平、1 负）。累计重验 TypeScript **28** 步、BM25 **36** 步的原生回执，零新增模型调用。回执 `ts-search-bounded-vector-after-five-groups.dm7xtlYs/verified.json` SHA-256 为 `073e7d600e3d7fb5b60aaa270ec9a263744e1c2061a0c40552ddbb72143897a1`，原始快照为 `a2de91e4bfd47ad730ed0084db40a2ab13d33bf059de84d5dc52e1f464166893`。

第七个公开开发组 **1065** 已独立复判，前 **6** 组原始记录逐条一致。候选第 **1** 步的实际入模请求使用空记忆，**35** 次模型调用产生 **69** 个工具调用块，无输出文本。原生回退结果为 **7,064,920** token，超过裁判上下文。同批原生 BM25 完成 **6** 步，**PS 0%**、末题未通过。累计复判 **7/110** 组，**4/7** 组共同有效，两臂 **PS 均为 35.00%**，TypeScript **SR 25.00%**、同批原生 BM25 **50.00%**。复判和入模复核均为零新增模型调用。

目录 `ts-search-bounded-vector-after-six-groups.TfGyv6Fh` 中，`verified.json` SHA-256 为 `f7bd1ae304b61e1ec9b26151e2464173118113164801cf17f78012551a50f7ae`，`raw-snapshot.json` 为 `b2b9900d9355a7a6c906ea5d2f01ac1f17f5af50a7556d9109a8c650570499f1`，首步空记忆核验 `initial-context-verified.json` 为 `e88f769accce8f26e6ddfc979a0f94d2a318a3bf305dc9d133185db4825b6823`。

原 **110** 组批次已启动离线分段复判，固定在 **8、10、25、50、75、100、110** 个双臂收件齐全的组上结算。预检绑定原候选、冻结题序、原生 BM25、分词器和共享限流，核对前 **7** 组归档及已有复判。后续每个节点独立复判新增组并复算累计分母，完整节点同时核对原批次的官方汇总。检查间隔在无新增收件时按批次逐步延长至 **1** 小时，新增模型调用为 **0**。控制器已开始等待第 **8** 组的第二臂收件。目录 `ts-search-bounded-vector-milestones.ZJJ80BYS` 中，`plan.json` SHA-256 为 `dba0190d2b4f3618d4088645d5af4313eaaf9eb79b881c55d4fdb165e2ecd942`，`preflight.json` 为 `dafbcb78654be13852ef49c539f9319006c620e49f800a64673aa737de056d8f`。

第 **8** 组 **497** 独立复判完成，复核此前 **7** 组的原始条目逐项一致。新增组的双方各完成 **8** 步，TypeScript `0e01829` 的官方 PS 为 **12.50%**，同批原生 BM25 为 **0.00%**，双方末题均未通过。累计 **8/110** 组已复判，**5/8** 组共同有效。等组 PS 为 **30.50% 对 28.00%**（**+2.50** 个百分点），SR 为 **20.00% 对 40.00%**（**−20.00** 个百分点）。本次复判新增模型调用 **0**。目录 `ts-search-bounded-vector-milestones.ZJJ80BYS/milestone-008` 的 `verified.json` SHA-256 为 `534e78c2790c39797a4b5992087f8b232ca179a06f8a0ab8a8d3653d3e9d294d`，`snapshot.json` 为 `4c2badf25e7176b3179f2b668d6992455263e27dbdb69b259f904296f0e01722`。

Search 的第 **10** 组节点已独立复判，前 **8** 组原始记录逐条一致。新增组 **427** 的 TypeScript 完成 **6** 步，原生 BM25 遇到 `SearchAnswerTooLong`。新增组 **1099** 的原生 BM25 完成 **7** 步，TypeScript 遇到同类失败。累计 **10/110** 组已复判、**5/10** 组共同有效。等组 PS 为 **30.50% 对 28.00%**（**+2.50** 个百分点），SR 为 **20.00% 对 40.00%**（**−20.00** 个百分点）。新复判无模型调用。目录 `ts-search-bounded-vector-milestones.ZJJ80BYS/milestone-010` 的 `verified.json` SHA-256 为 `2dae0c4a0757cfc6a79801de1fdc62808eb8121aa4865f03add7421895f2b7d8`，`snapshot.json` 为 `404444d45613818a853c9d9d1d3a45bc298d8a5fdb76d58f50b875dfbaacbf0d`。

原队列已落盘的 **14/110** 组按原序独立复判，前 **10** 组原始记录和协议逐项一致。新增的 **669、787** 都是候选因 `SearchAnswerTooLong` 失效；**107、726** 双臂完整，组 **107** 原生 BM25 末题通过，组 **726** 双方末题均未通过。累计 **7/14** 组、**53** 步共同有效。TypeScript `0e01829` 对同批原生 BM25 的 **PS 21.79% 对 24.08%**（**−2.30** 个百分点），**SR 14.29% 对 42.86%**（**−28.57** 个百分点，末题 0 胜、5 平、2 负）。新增模型调用 **0**。`ts-search-closed-prefix-audit.AOE9np6n/verified.json` SHA-256 为 `c41ad671fdba03410a9c70f52078c862087d0d1c4edf2c2267d6b6c0e24da166`，`snapshot.json` 为 `ddf4ddd98400625a6d78f126bd8e607f13d7ef515dfaf53ac8032e250ebc5dc3`。

#### Search 第 17 组复判

TypeScript `0e01829` 与同批原生 BM25 已按冻结题序独立复判前 **17/110** 组。前 **14** 组的原始行和评估协议逐项一致。新增的组 **209、716、774** 共 **22** 步全部共同有效，组 **716** 只有候选通过末题，其余两组末题均未通过。累计 **10/17** 组、**75** 步共同有效。候选等组 PS **16.68%**、原生 BM25 **16.86%**（**−0.18** 个百分点），SR **20.00% 对 30.00%**（**−10.00** 个百分点，末题 1 胜、7 平、2 负）。复判从原生请求、工具轨迹和裁判收件复算，新增模型调用 **0**。目录 `ts-search-closed-prefix17.zm62eovh` 中，`verified.json` SHA-256 为 `b3a23c772cdec5cb1b9f21bc802c52ad44699f7740c8b2bdb406407ea3bb193d`，`snapshot.json` 为 `41e7a7281d60cd4a991a9b05ef80cc20649a7ff6f76ac9c9aa1fef6da10d4e89`。

#### Search 第 32 组复判

原冻结 TypeScript `0e01829` 批次已用原生轨迹及裁判回执独立复判前 **32/110** 组。前 **17** 组的原始回执及协议逐项一致，新增 **15** 组中 **9** 组共同有效。累计 **19/32** 组、**143** 步共同有效。候选对同批原生 BM25 的等组 PS 为 **14.05% 对 16.16%**（**−2.11** 个百分点，3 胜、13 平、3 负），SR 为 **31.58% 对 42.11%**（**−10.53** 个百分点，末题 1 胜、15 平、3 负）。

累计复核候选 **155** 步、原生 BM25 **197** 步。**13** 组至少一侧原生答案提取的回退结果超出裁判上下文，候选和对照分别有 **11**、**6** 个无效侧。本次复判新增模型调用为 **0**。回执 `ts-search-bounded-prefix32.PoKPkWVn/verified.json` SHA-256 为 `11f482a419f4097c1f793ed836d7016f51c3b193edb17d562151149d41d68345`，同目录 `snapshot.json` 为 `42d638f657ca1b71ca9ada44ddff6300fa9ef7ccec960f87b8bedef9cd84b084`。

#### Search 第 34 组复判

原冻结 TypeScript `0e01829` 批次的前 **34/110** 组已独立复判，前 **32** 组原回执和协议逐项一致。第 **33** 组（原生 ID **520**）双方 **10/10** 步均可核验，PS 和 SR 均为 **0**。第 **34** 组（原生 ID **487**）候选 **16/16** 步可核验，原生 BM25 第 **14** 步的答案超出裁判容量。累计 **20/34** 组、**153** 步共同有效。候选与同批原生 BM25 的等组 PS 为 **13.35% 对 15.35%**（**−2.00** 个百分点，3 胜、14 平、3 负），SR 为 **30.00% 对 40.00%**（**−10.00** 个百分点，1 胜、16 平、3 负）。累计独立复核候选 **181** 步与原生 BM25 **207** 步，新增模型调用 **0**。目录 `ts-search-bounded-prefix34.P40JWSKY` 的 `verified.json` SHA-256 为 `6518ee02eae82ddc66e9d8f7e613a6acc839bc2cc9890cf522590ea9ab73c98b`，`snapshot.json` 为 `0c738b7fce6edb40a8a8a091a4f44d5e22d9bb5118d24cd33ae247e234bfe027`。

第 **34** 组在共享模型批 `bc17d2b` 已取得完整原生 BM25 归档。独立核对题单、原生 BM25 源码与依赖、检索索引、网关、模型参数、工具和判分协议。两批首条原生归档请求逐项相同。用两批冻结运行器复算对照的 **226** 次请求，其中 **46** 次裁剪过工具结果，实际入模消息及裁剪回执均一致。独立复核两侧各 **16** 步，PS 和 SR 均为 **0**。计入该归档对照后，诊断口径有 **21/34** 组、**169** 步共同有效。PS **12.71% 对 14.62%**（**−1.91** 个百分点），SR **28.57% 对 38.10%**（按未舍入分数差 **−9.52** 个百分点）。复核新增模型调用 **0**，原批按同批分母 **20/34** 组结算。回执 `ts-search-bounded-group487-control-transfer.87YGTX3n/verified.json` SHA-256 为 `ff6481015e7c5fe92ab42a15a45609ebb65d954858aaa0f7291713cffbb1f104`。

#### Search 超长作答归因

对前 **14** 组中全部 **8** 个答案超限侧按原轨迹核验最后一轮请求，包含候选 **6** 侧和 BM25 **2** 侧。8 侧都用完 **35** 轮，各发出 **69** 次工具调用，其中 **46–56** 次是相同名称和参数的重复调用。候选的 **6** 份末轮请求均无记忆正文。一个失败发生在首步，其余 **5** 份归档共 **12** 条历史，原文长度 **68,713–1,114,450** 字符，均超过单次 **48,000** 字符交付预算。原生 BM25 的两个失败侧中，一个末轮记忆正文为空。冻结末轮诊断只把实际重建请求的 `tool_choice` 从 `auto` 改为 `none`，原生消息、模型、工具定义、输出上限和共享限流逐项一致。这批诊断按受影响的单步作答并沿用官方裁判。计划 `ts-search-closed-terminal-choice.E8Uwn3kY/plan.json` SHA-256 为 `768eef9f2ab40c050ed56738678b17f4294ac794e3589ba4de92c0b5721a53c1`，预检生成调用 **0**。


以回移植 `cf29ff9` 在原历史数据库隔离副本重放全部 **6** 份候选空交付，逐题复现原交付摘要。只启用已有的预算余量选配（窗口 **768** 字符，每次预算组装最多新增 **2** 个补窗），有历史的 **5/5** 份恢复 **9** 条授权原文摘录，首步空历史仍为零。按组 **599、50、1065、1099、669、787** 的顺序，实际交付 **1、3、0、1、1、3** 条，含分隔符为 **769、2,307、0、769、769、2,307** 字符。逐条校验了原文坐标和来源权限，生成及裁判调用均为 **0**。复放 `ts-search-overflow-empty-delivery-v2.69JS2W1l/verified.json` SHA-256 为 `1c4e6b7e1d91d58fc8b5f850c80061258328b0b9b0eaa55f20518be1074544e9`，选配文件为 `55e8ecf3fb8b4823b7794a5985da80937921dbe551e6343dcfeecb5d5a09e386`。该离线结果只计证据交付。末轮作答诊断独立运行，使用的是原始冻结交付。


在组 **50** 和 **787** 的隔离复放里记录组装调用，最终交付摘要与首次复放逐题一致。两组均先由预算组装补入 **2** 条，随后 `retained_neighbor.compose` 保留其中 **1** 条参与重排，第二次调用预算组装时保留该摘录并补入 **2** 条。每次调用均遵守 **2** 个新增补窗的限制，最终各交付 **3** 条。调用回执 `ts-search-empty-delivery-composition-trace.2OQ5aCat/verified.json` SHA-256 为 `e83310fa5c162769bbcf8567ad04ab568347c0765a579f08cff18014aa3c60c4`。


在原末轮诊断的冻结请求上复放上述补窗正文。全部 **6** 个候选侧逐一核对其原历史副本、原问题和选材摘要。有历史的 **5/5** 侧，**9** 条原文摘录按原生记忆包装进入现有用户消息。每侧的题面、原生提示、工具定义、原末轮出站请求保留的工具观察和 `tool_choice=none` 逐项一致。实际正文 **768–2,306** 字符，总输入估算 **220,660–223,352** token，均低于原 **224,000** token 输入预算，**0** 侧需要再省略工具结果。首步冷启动的原生请求逐字一致，复用原诊断作答。预检新增生成和裁判调用均为 **0**，`ts-search-closed-terminal-remainder-preflight.B47jAVK8/verified.json` SHA-256 为 `35851d6d9dbb8ff6f06ec615f3fbfd6ef07e89af2a6fef5882ee1ed9a6bc6a3f`。补窗的 **5** 个单步请求已通过原生评分入口预检。评分控制器等待原空记忆末轮诊断及独立复判结束，随后沿用相同模型、限流、原生提示和裁判，按双侧有有效判分的单步比较。计划 `ts-search-closed-terminal-remainder-native.sQDIF4yW/plan.json` SHA-256 为 `99a5d081b79cb022e41f72e6ae6c8d491fbafae0af8fc05a29509d94fcb18620`。


原始冻结请求的末轮工具选择诊断已完成并独立核验。候选 **6** 侧和原生 BM25 **2** 侧各提交原冻结末轮请求，保留工具定义，只设置 `tool_choice=none`。**8/8** 个响应均正常以 `stop` 结束，正文只有一个换行符，工具调用为 **0**，因此有效作答为 **0/8**，没有触发官方裁判。该结果来自曾耗尽循环的冻结单步请求。补窗的 **5** 个候选请求已开始作答。前批 `ts-search-closed-terminal-choice.E8Uwn3kY/verified.json` SHA-256 为 `35dcfa6118b47573899b813f0a270a05519177d8ed1010c2627022910d74be06`，原生收件汇总 `native-diagnostic.json` 为 `14981ef85a934e25fccc79911390031b12a95aa35a3d319ad8a5e965dd274444`。



补回记忆的 **5** 个单步已完成并独立复判。沿用关闭工具调用的原末轮请求，补回 **9** 条可追溯原文。**5/5** 份响应均以 `stop` 正常结束，工具调用为 **0**，正文只有一个空白字符。空记忆对照同样没有有效正文，两侧共同可判分为 **0/5**，裁判调用为 **0**。本次补回内容未改变这些末轮请求的有效作答情况。回执 `ts-search-closed-terminal-remainder-native.sQDIF4yW/verified.json` SHA-256 为 `8bbe9301d8f2b1d9c90360345d1cddd55a4ce74d0e4b82c78902ed07eae727e9`，同目录 `scored.json` 为 `f3c6179d0b17f54b5ad5358b9d9a5a8d7c76b7153e454bac7ae4b278c5ac77e6`。

另冻结 Search 网关工具定义兼容性诊断。三个合成请求先检验普通文本、带工具定义的已完成工具交互，以及同一交互去掉工具定义后的输出。真实开发请求预先从原 **8** 个失败侧中按冻结顺序各取两臂的首个请求，保留题面、原有消息、工具观察、模型设置及输出上限，只移除出站的 `tools` 和 `tool_choice` 字段。合成工具交互在无工具定义时能返回有效正文，才执行这两个冻结请求的单步原生作答和独立复判。选择请求和读入答案数据的阶段沿用此前诊断的隔离。方案 `ts-search-terminal-tool-schema-canary.Azkx9YUt/plan.json` SHA-256 为 `b05906f1962e9efeb644563dc16be7a68ea632abf9098f0e6e667bbcede0b8db`。

独立复判确认三个合成请求均返回可见正文，工具调用均为 **0**。保留真实轨迹并移除工具字段的两个预先冻结请求，BestMemory **599** 组第 **2** 步和原生 BM25 **50** 组第 **1** 步，仍均无可见正文。单步诊断 **0/2** 份可判分。复核 `ts-search-terminal-tool-schema-canary.Azkx9YUt/verified.json` SHA-256 为 `851955f4637a4645cebebe5d18e3d26a1c51a8b36ed4a0b0c129629c63fdc193`。

组 **1176** 的末题原生轨迹中，TypeScript 发起 **30** 次 Agent 请求和 **60** 次搜索，**14** 次请求省略了较早的工具观察。原生 BM25 对应 **7** 次请求、**11** 次搜索和 **0** 次省略。候选末次响应仍请求调用工具，官方裁判使用此前的最后文本块。候选这一组的 **5** 步记忆交付均为空，末题前已有 **4** 条公开历史。传输复核 `ts-search-native-prefix-transport-audit.0qtkoj3e/verified.json` SHA-256 为 `56f204900875b3882046693660cf3b7686a49c5c8b8fa0bf8f192245db77b8b4`。

组 **1176** 的四条原文长 **79,243–219,665** 字符，均超过 **48,000** 字符的原预算。沿用原末题查询、SQLite、向量索引、E5 及已冻结的两个选配，以回移植 `cf29ff9` 离线复现基线空交付。向量摘录取得 **4** 条、共 **3,204** 字符，余量补窗取得 **3** 条、共 **2,307** 字符，均含分隔符开销。每条摘录都能按来源区间逐字复建。生成和裁判调用数均为 **0**，两种选配的原生答题实验仍在运行。复核 `ts-search-group1176-frozen-replay.3n45jYci/verified.json` 的 SHA-256 为 `53ed16f0438eb3c847ff0f066025805ab47e4d11cf959f4f7a5e9592e91f64fd`。

从组 **599** 的逐步归档验证了第二步原查询、已写入历史和空交付摘要。同一版本和本地 E5 的离线复放中，原候选在 **48,000** 字符预算选择零条，放宽到 **69,713** 字符时交付该 **68,713** 字符原文。仅启用现有 `vector.options.project_matches` 后，在原 **48,000** 字符预算交付一条具有原文区间的摘录，含分隔符 **801** 字符。复放有零生成或裁判调用。复核 `ts-search-archived-source-budget.KCZ8y23n/verified.json` SHA-256 为 `0f9811335a05545d6467a8a58717299f82901ce0347b65dcab64b614a06bab70`。

TypeScript `d40481a` 使 `budget.compose` 的 `fit_min_chars`、`remainder_window_chars` 和 `remainder_limit` 参与实际组装。回归一开始复现两个已注册选项均不生效，修复后验证排名截窗、已有原文投影、渲染开销、来源配额及发言者配额。**64** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试通过。

在原 Search 候选 `0e01829` 上仅回移植截窗坐标和预算功能（`cf29ff9`），完成同一份冻结公开历史的离线比较。组 **599** 第 **2** 步仍用原来的查询、文档版本、本地 E5、**48,000** 字符预算和原候选上下文摘要。基线两档预算复放与原回执一致。仅开启余量窗口（**768** 字符，至多 **2** 条），从之前未交付的 **68,713** 字符来源取得一条 **768** 字符摘录，含开销共 **769** 字符。区间可逐字重建原文，新增作答和裁判调用均为零。复核 `ts-search-frozen-remainder-window.md1POQX3/verified.json` SHA-256 为 `ce2d38f023629e4507f71bdaef40c954cbdc2ea597f10709a09e9d1352c1fea0`。

余量补窗的原生配对按预定的 `2027-W04/quick` 抽取完整公开开发组 **50**。第一次预检使用的 Python 路径缺少 `rank-bm25` 包元数据，作答前退出。补齐上一批使用的依赖目录，核对 `rank-bm25 0.2.2` 与 `tiktoken 0.12.0` 和原生对照一致后复用同一冻结抽样、候选、配置、原生提示及共享限流。新进程已进入评分，计划 `ts-search-remainder-quick-W04-retry.RIVShGE6/plan.json` 的 SHA-256 为 `1eaa3bbf76580573e79cbcb9f287ba6282dc1f4cb7d690f6d2fa4aa450977f39`，首份预检计划为 `181feed7c0ef49b55c23d1bec188d2b23f9dd631f5d22d8a03e5167bc0a74c5c`。

第 **50** 组的原生回执已离线复判。原控制器比较题单的元组与 JSON 数组时退出，独立入口用同一规范化题序重放并核对原装配仅改变预算组装选项。候选第 **6** 步和原生 BM25 第 **1** 步均只有工具调用，官方原生回退结果分别为 **2,559,032** 和 **9,037,027** token，超过裁判上下文，**0/1** 组共同有效。原回执 SHA-256 为 `a9123bfe71981b2cd7379b9cb8f16027f4c1e2accebdf7da302d08c9171b48c3`，独立复判 `ts-search-remainder-W04-audit.Zp7s4zhH/verified.json` 为 `57657efbdd2b7c4918c7b1d3bcd5375e3e97e2bf30524196fccb231cc02514d2`，新增模型调用数为零。

将两次组 **50** 的原生协议与已实现装配对齐，唯一变更为预算组装选项，前 **4** 个候选查询摘要逐一一致。原候选前四步的交付均为空，余量补窗在第 **2–4** 步分别交付 **769、1,538、2,307** 字符，随后继续至第 **6** 步。两轮均因同类原生回退过长而无有效配对。联合复核 `ts-search-50-matched-failures.z3658g_c/verified.json` SHA-256 为 `c41e6349dbfcaeadc4ea3432581fe150aab1c79e996701687c2092c55037f87d`。

现有向量摘录配置已在 `02f94dd` 上走原生 `2027-W03/quick`，按已登记抽样器固定公开开发组 **865**，与同批原生 BM25 配对。沿用原生提示、判分、模型、预算和共享生成限流。控制器 `ts-search-vector-projection-quick-W03.Ox55onUE` 已启动评分，`plan.json` SHA-256 为 `4c05587523222b047ff7191c4d4bd3d559ae81f4f2f768412a24c7a035593494`。原 **110** 组开发批次继续执行。

该组两臂完成 **7** 步，独立复判 **1/1** 组有效。TypeScript **PS 0%、SR 0%**，同批原生 BM25 **PS 14.29%、SR 100%**。原控制器比较内存中的元组与已序列化 JSON 数组时提前退出。核对序列化后的题单、原生协议和实际向量配置后，直接使用留存原件离线复判，新增模型调用数为零。原生配对 SHA-256 为 `9ac5cd2633dc8721bedc9f9b72d3c246fa57c8173d70bcacf8fe915ad04fdfc3`，独立复判 `ts-search-vector-projection-W03-audit.sfRpXzaH/verified.json` 为 `e9f07125c7d34e16cf31a4d5de2735b64af87636b023e50dc6865cb17c2ee471`。

同一组的逐步收件显示，候选第 2 至第 7 步都有历史交付，分别包含 **801、1,602、2,403、3,204、4,005、4,806** 字符。候选请求共 **85** 次，原生 BM25 共 **55** 次。候选第 4 步在 **35** 次调用中有 **11** 次因输入预算省略工具结果，累计省略 **135** 次，其他步骤未触发省略；原生 BM25 全组未触发。最终一步两臂各调用 **8** 次且均未触发省略，只有原生 BM25 答对。该回执保留步骤、预算和判分，模型调用数为零。离线诊断 `ts-search-vector-projection-W03-transport-audit.vUx9ywy0/diagnostics.json` SHA-256 为 `426be8bfbb1bbf84c747e5bc4b8b2565c6aa5c1619e7afc992e2459161ed21fa`。

全文命中优先的同一冻结回移植 `b16b108` 已转到 Search。既有抽样器在 `2027-W05/quick` 固定完整公开开发组 **1185**。沿用原生 BM25、同一搜索索引、原生提示和判分、共享模型与生成限流。两臂已开始配对。计划 `ts-search-whole-source-match-W05.OU5ER9Tz/plan.json` SHA-256 为 `3c758322e13358f08780eeed968429a27e9cc19cd2a8049eb18981fdf41bb817`，题序摘要为 `c75802f902c335f2f5f145d579bff4f4e3667a9d5384a9fe05e2976d6e879d88`。

组 **1185** 的全文命中优先试验已独立复判。原生 BM25 完成 **11** 步，候选在第 **5** 步的 **35** 次模型调用中产生 **69** 个工具调用块和 **0** 个输出文本块。按原生答案提取回退到整份结果，共 **8,071,291** token，超过原裁判 **262,144** token 上下文，记录 `SearchAnswerTooLong`。**0/1** 组共同有效。

复核 `ts-search-whole-source-match-W05.OU5ER9Tz/verified.json` SHA-256 为 `e51f7dbec109b85d7d59e723adc75b5cb0eea300518a1d0e7e72adbc8072960e`，同目录 `native/search.json` 为 `a2a1e049efd772584edff895ec72cf3409599bfc2b5c124a24f8f947b0237466`，第 **5** 步原始轨迹为 `ebeda57d02c5dbcd9c2c526c7f9da127a6ca3464e636f915ede555e44433c0be`。

对三轮已复判的 Search 归档做了零模型调用的溢出复核。原配置的第 **599、50** 组、余量补窗的第 **50** 组、全文命中优先的第 **1185** 组共出现 **6** 个溢出侧。每侧均用完 **35** 轮，最后一轮仍是工具调用，原生轨迹始终没有文本输出。网关报告的实际输入峰值为 **99,208–208,513** token。原生工具轨迹的参数字段为空，复核用网关原始响应中参数的规范化摘要统计重复请求，并逐条与原生工具名称和顺序核对。

六条溢出轨迹每条有 **18–57** 次完全重复的工具请求，重复工具输出占序列化字节的 **22.5%–83.3%**。同组同一步有原生 BM25 文本回执的两组分别为 **599** 第 **2** 步和 **1185** 第 **5** 步。两份对照也分别有 **56** 和 **50** 次重复工具请求，仍产生了 **35** 和 **25** 个文本块。观察到的失败发生在答案提取回退到整份结果时，原生计分沿用各批次结果。诊断 `ts-search-frozen-oversize-tool-diagnostic-v2.xsyjI3FZ/diagnostic.json` SHA-256 为 `fcca14e4ac94269e3d253f16750fef2aa45c4e162059d2e4cab6809d5b987ae7`，同目录 `diagnose.py` 为 `a04df82690c72689cf9162360f87748562738a260d46fac8e37998f30fdf2f6f`。

#### 搜索工具的精确前 K 排名

公共工具保留每个分片的余弦分数，并按第 K 位分数选出候选，只排序高于边界的命中。在边界同分时保留原始行序，再沿用原来的跨分片合并顺序。24 取已冻结的 **8** 个公开开发组每侧首个已归档的搜索请求，共 **16** 份查询。在同一 **100,195** 文档索引上，`k=5、10` 的 **32/32** 个结果列表的文档、分数、正文和顺序逐项一致。相同 **224** 次分片排序的累计用时 **0.310→0.078** 秒。模型调用为 **0**。本地评估回归 **296** 项及 **42** 个子测试通过，另有 **2,688** 次含并列及非有限值的随机排序比较通过。复核 `ts-search-exact-top-k.ZlS4RLkM/verified.json` SHA-256 为 `7fd830199992c352f68bf93b5c4c1629fdee6f954235ef99cd7e78b3ffa29e90`。

#### Search 候选使用共享向量与重排服务

Search 的公开语料工具使用固定 E5 索引，同题对照使用原生 BM25。配置 `--auxiliary-config` 和共享生成限流后，候选记忆使用冻结清单指定的向量、重排和 Qwen 生成服务，可接入 `qwen38-27b@2.0.2` 的通用装配。候选回执按开发组保存辅助服务收件，续跑与离线复核校验清单摘要、模型身份及候选归属。新评估使用原生任务序列、提示、工具和裁判协议。

实现 `bc17d2b` 通过离线评估协议回归 **298** 项及 **42** 个子测试。新批次使用 `1437923` 的冻结引擎和同一 `2026-W52/dev-pool` 的 **110** 个公开开发组。零模型调用预检逐项匹配原组序和 **35** 个原生协议字段，包括 BM25 实现和依赖、固定 E5 索引、分词器、预算及共享生成限流。另核对候选组装清单、共享辅助模型摘要、正式留出标志和原工具返回省略策略。控制器已启动评分进程，两臂从空状态重跑。

首轮预检误导入评估机旧版 Python 包，后续预检按配置清单的 `configured` 轨道核对已绑定的 `development` 记录而退出。修正导入路径优先级与轨道校验后，候选配置摘要和原生协议的逐项检查通过。失败回执留存，三个失败预检均未发出模型调用。派发目录 `ts-search-qwen202-shared-native110.iH9wyZJK` 的 `plan.json` SHA-256 为 `8f813934054436017a658c80432a96a3db5f59149759cd33a74a9c9ab92dbe6a`，`run.py` 为 `73a068058f50de2fad55acf1f74a3f8b5c2ea166b32f86c7a1892a877e16a246`。原批次继续按各自冻结协议运行。

冻结题序前 **5/110** 组已独立复判，组 **1176**、**294** 共同有效，各有 **5** 个步骤。TypeScript `1437923` 和同批原生 BM25 的等组 **PS 为 80.00% 对 70.00%**，差 **+10.00** 个百分点，**SR 均为 100.00%**。组 **371**、**599**、**50** 的两臂均因原生答案提取的回退结果超出裁判容量，无共同有效分数。六份失败原件逐一核验，按原分词器复算超限长度 **2,541,319–7,542,670** token。另核验双臂各 **10** 项官方判分和实际辅助模型收件，独立复判新增模型调用 **0**。复判后原队列前五组及冻结协议逐项一致。

目录 `ts-search-qwen202-prefix5.PN5WOME0` 的 `verified.json` SHA-256 为 `4b10d271c85b547da679542f74b1dd91c86b02d2b8f2f90954fa8954db1c348f`，同目录原始快照 `snapshot.json` 为 `a45d7239e52a3690ec8520a66e33cfeee3c9f4f37bb692efe83c1e3ef5e9fcef`。

第六组 **1238** 已用原生作答和裁判收件复判，**8/8** 步共同有效，两侧各 **0/8** 步通过。前五组与原冻结快照逐项一致。前 **6/110** 组累计 **3/6** 对共同有效，覆盖 **18** 个同题步骤，复算两侧共 **36** 份判分。TypeScript `1437923` 的等组 PS 为 **53.33%**，同批原生 BM25 为 **46.67%**（按未舍入分数差 **+6.67** 个百分点，1 胜、2 平），SR 均为 **66.67%（2/3）**。

三组无效组的 **6** 条超限轨迹均发生在第 **2–9** 步。每次 **35/35** 个模型响应均以工具调用结束，文本输出块为 **0**。原提取器回退到整份轨迹，按原分词器复算为 **2,541,319–7,542,670** token。失败侧没有可复判的完整组判分。新增模型调用为 **0**。`ts-search-qwen202-prefix6.jwwoslsm/verified.json` 的 SHA-256 为 `5fa380acfdcdbf6cf0c82a8fcf2a0f00c7ab44ef7ab0be767fe6653e2623c005`，`snapshot.json` 为 `573b8a03112db0015f7b5b489c358926ed49da61252f86a1652e8d2ac22157c1`。

新增第七组 **1065** 已独立复判，两侧都在首步因原生回退答案超限而失效。前六组的冻结协议及轨迹逐项一致。累计 **7/110** 组完成复判，**3/7** 组、**18** 步共同有效。TypeScript `1437923` 的 PS **53.33%**，同批原生 BM25 **46.67%**（按未舍入分数差 **+6.67** 个百分点），两侧 SR 均为 **66.67%**。独立复判新增模型调用 **0**。

该组两侧首个原生请求逐字一致，SHA-256 为 `5027392b3a179b91a998bacc5cb2ffc154249dcce801990bdfd1695b2ab82d7e`。两侧各执行 **35** 次模型请求，每个响应均以工具调用结束，无可见作答。各 **69** 个工具调用中，规范化后不同的工具名与参数组合分别为候选 **11**、原生 BM25 **10**。回退的整份轨迹分别为 **5,206,399** 和 **8,425,495** token。回执 `ts-search-qwen202-prefix7-v2.JnTssGmL/verified.json` SHA-256 为 `be9ec1738369ca403b8f7efec63d44c15b60b1c1f2e76e10e8ce870b7578b9af`，同目录 `snapshot.json` 为 `c421a536d6bcae53df8a9ae67ebb39f07008d5bf781cf6e02c79e3bffe593b28`。

为检查空作答在第一次工具交互后是否已出现，冻结上述七组全部 **8** 个超限侧。对每侧取第一轮工具返回后的下一份原生请求，按原传输逻辑复原工具对象与预算，再仅把 `tool_choice` 从 `auto` 改为 `none`。预检核对 **8** 份不同请求的题面、工具观察、模型、输出上限及原生提示，入模估算 **6,735–26,560** token，预检新增模型调用 **0**。首次预检发现归档按字段名排序，按复判回执冻结的臂序重建后进入原生作答。后续使用原生裁判和独立复判检查单步有效回答，实验按诊断分母结算。目录 `ts-search-qwen202-early-terminal-v2.pVtx6F1X/plan.json` SHA-256 为 `635e0b42de2a0538e6630f7c66a53a01655ccf8b214aebe43f7973f35927e174`。

独立复核了候选及原生 BM25 各 **4** 份响应，八份均以 `stop` 结束，双方均为 **0/4** 份含可见正文。八份作答均未进入原生裁判，正确性字段保持缺失。离线复核重新读取原前缀及请求方案，模型调用为 **0**。同目录 `scored.json` 的 SHA-256 为 `c2a312509c3361ea5a901492fafe8fe4064a21f53552492c52d4ecf2c1806a65`，`verified.json` 为 `1e9543e1a017f9796b23f0693fce5729c9e192bf2276207ab3371497af46d005`。原七组快照和复判摘要一致，单步诊断单列，原同环境配对仍为 **3/7** 组、**18** 步有效。

冻结队列的前 **14/110** 组已独立复判，前 **7** 组的协议和逐组回执保持一致。新增第 **8–14** 组的原生 BM25 完整交付 **55** 步，均通过原生轨迹和裁判复算。七组候选都在评估桥接层等待 TypeScript 响应时抛出 `RuntimeError`，没有完整组评分。第一组失败前有 **7** 份成功辅助模型收件，后六组的成功辅助收件为 **0**。错误回执没有保存原始异常类型，七组的底层故障尚待复现。

前 **14** 组累计 **3/14** 组、**18** 步共同有效，候选与原生 BM25 分别核验 **18** 和 **73** 步裁判。等组 PS 为 **53.33% 对 46.67%**（**+6.67** 个百分点，1 胜、2 平、0 负），SR 两侧均为 **66.67%**。独立复判新增模型调用 **0**。`ts-search-qwen202-prefix14.RJqFQClS/verified.json` 的 SHA-256 为 `3b37f02c80b19a5d8b9a631d855605fa6b2f98a5cb88cb345d4022f47e5254d1`，冻结快照 `snapshot.json` 为 `40586e71e6feac2e879b9a86cbec4f6ed0f8384e04d5ba0547b089daa7c37719`。

第 **8–14** 组的候选隔离补跑已按冻结顺序派发。预检逐项重建原生协议，校验同环境原生 BM25 的 **55** 步原始日志摘要，绑定原 TypeScript `1437923`、评估器 `bc17d2b`、冻结装配、原生提示及共享准入。两种原生臂顺序的离线校验均确认只触发候选臂，逐步核对复用的 BM25 回执，任何原生对照变动均会退出。预检新增模型调用 **0**。

控制器先用合成文本在原端点核验嵌入和重排收件。候选重跑后，从原目录复核 BM25 轨迹，从隔离目录复核候选轨迹和官方判分，按共同有效组单独汇总。若桥接或辅助调用再次中断，回执记录运行阶段和错误类型。当前等待原辅助服务，`ts-search-qwen202-bridge-recovery.hej3thbU/plan.json` 的 SHA-256 为 `8e078bb88c5e4cd7bf840b82f208543926bea73e3db398ce07337a43b57aacd4`。

24 在同一冻结 TypeScript 桥接上用合成来源和模拟 HTTP 收件注入一次嵌入 `ConnectError`。新取证同时记录到嵌入阶段的 `ConnectError` 与召回阶段的 `ts_candidate.py:720` `RuntimeError`。桥接读取器始终存活，恢复模拟嵌入后在同一进程用同一查询重新召回原来源。真实网络和模型调用均为 **0**。故障注入复现了一种能产生历史记录的路径，历史七组的底层错误仍待实际补跑取证。`ts-search-bridge-transport-replay.XVQ9NJkV/verified.json` 的 SHA-256 为 `61c4ca0bfa1ed10e7bd5376b0fde3b853df524eddff192ccc80e03d2bfa90219`。

#### Search 桥接失败的结构化回执

Search 对 TypeScript 失败保留已有的 `RuntimeError` 分类，并写入 `bridge_failure`。该字段包含桥接操作和失败阶段。Node 引擎返回异常时可记录异常类型。宿主回调失败时还记录具体操作，例如 `embedding.embed_query`。帧解析失败和进程断开记为传输阶段，原始异常正文仅供调用侧诊断。

真实 Node 24 离线回归在已完成索引的来源上注入宿主嵌入 `ConnectError`，核对 Search 归档标记为 `recall`、`host_callback` 和 `embedding.embed_query`。解除故障后在同一桥接进程召回原来源。另核对 Node 未知操作和损坏帧分别落入引擎与传输阶段。评估协议回归 **309** 项及 **54** 个子测试通过。Memory SDK 回归 **81** 项 TypeScript、**452** 项 Python／跨语言及 **79** 个子测试通过。故障注入新增在线模型调用 **0**。冻结批次中已存在的中断原因仍需通过原协议补跑取证。

#### Search 共享模型批次第 45 组复判

在 24 用冻结评估器 `bc17d2b` 独立核验 TypeScript `1437923` 和同批原生 BM25 的前 **45/110** 组。前 **14** 组的原始回执、题序及评估协议逐项一致。仍为 **3/45** 组、**18** 步共同有效，候选等组 PS **53.33%**、原生 BM25 **46.67%**（按未舍入分数差 **+6.67** 个百分点），两侧 SR 均为 **66.67%**。累计核验候选 **18** 步与原生 BM25 **260** 步，复判新增模型调用为 **0**。

第 **15–45** 组的 **31** 个候选臂全部在评估桥接处报 `RuntimeError`。失败回执只定位到 `ts_candidate.py:720`，这些组未保存任何辅助模型收件，底层错误仍待补跑取证。该段 **24** 个原生 BM25 臂完整，共 **187** 步通过原生轨迹及裁判核验。其余 **7** 个原生 BM25 臂的答案提取回退结果超出裁判上下文。本段新增共同有效组 **0**。

隔离控制器已按原冻结顺序安排 **24** 个有完整对照的候选臂，沿用原 SDK、原生提示、共享限流和裁判。预检逐步核对旧 BM25 轨迹及收件摘要，新增生成调用 **0**。控制器等待第 **8–14** 组候选恢复结束，再验证原辅助服务的嵌入和重排。原队列及回执保留。

复判 `ts-search-qwen202-prefix45.NV6k4OXL/verified.json` 的 SHA-256 为 `6ea149b67067196a581cf3af46e1f0911e9e551790f131b21e4ce882e26df639`，`snapshot.json` 为 `11e06ec82cb759b4f33c267bf24e0dd3309e8fe9b258398742e27084b3a5b842`。恢复 `ts-search-qwen202-bridge-recovery-15-45.3eLZUgSk/plan.json` 为 `fc3771e050376e69392e8bc4dc3baf947bb581c8a953c955d4c7bedc976015e1`。

#### Search 共享模型批次第 46 组复判

24 以冻结 TypeScript `1437923` 和评估器 `bc17d2b` 核对前 **46/110** 个已闭合组，前 **45** 组的原始行及协议逐项一致。第 **46** 组原生 ID 为 **190**，新增原生 BM25 **10/10** 步均通过原生轨迹与裁判回放。该候选臂记录 `ts_candidate.py:720` 的 `RuntimeError`，辅助模型收件 **0** 份，原异常类型缺失。累计 **3/46** 组、**18** 步共同有效，等组 PS 为 **53.33% 对 46.67%**，双方 SR 均为 **66.67%**。累计独立核验候选 **18** 步、BM25 **270** 步。复判新增模型调用 **0**。

第 **46** 组已单独完成候选恢复预检。控制器沿用原冻结题序、提示、模型、预算与共享准入，核对并复用原生 BM25 的 **10** 步收件。在第 **15–45** 组恢复批之后，验证原辅助服务并重跑候选臂。复判目录 `ts-search-qwen202-closed-prefix-extension.4M90fLe6/verified.json` 的 SHA-256 为 `4a90a3b1e15c66c5b919cab362a5f54e105cab7a2a052e1a6cd5c1d1d2f5c614`，隔离恢复 `ts-search-qwen202-bridge-recovery-46.j1JT1Iaj/plan.json` 为 `44da941b57c53e889bb7020adfb927ba1cfdf95dad137cb90fbbd4b72d327ff4`。

对前 **46** 组全部 **15** 个超限侧从原生目录复建失败前历史。TypeScript 的 **4** 个超限侧中，**3** 侧保留 **11** 个子题、**146** 个 Agent 响应，归档原话与 SQLite 写入逐条相符。原生 BM25 的 **11** 个超限侧中，**6** 侧保留 **24** 个子题、**327** 个 Agent 响应，由各可见答复和工具轨迹重建原生 BM25 历史。每份中断前的原生用户请求与归档逐字一致。其余 **6** 个超限侧均在第一步中断。

失败步合计 **525** 个响应，全部使用工具调用，**15/15** 侧跑满各自 **35** 轮。TypeScript 的 **242** 次工具调用中 **184** 次重复，原生 BM25 的 **628** 次中 **481** 次重复。重复按同一步中的工具名和规范化参数核验。失败步没有可见作答，原提取器回退到整份轨迹，原生计数范围为 **2,541,319–8,704,270** token。复核只验证前缀和失败证据，新增模型调用与官方判分各 **0**。回执 `ts-search-qwen202-overflow-prefix46.i33fXayB/verified.json` 的 SHA-256 为 `2dfe0ca16b0b9d4b5730daf0b0fd798e3379f5216510d5529cb04892ef7a0f5d`。

#### Search 共享模型批次第 47 组复判

原前 **46** 组逐项保持一致。新增第 **47** 组原生 ID **470**，原生 BM25 **6/6** 步通过原生轨迹与官方裁判回放。候选臂在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助模型收件 **0**，底层异常类型未保存。累计 **3/47** 组、**18** 步共同有效，候选与原生 BM25 的等组 PS 为 **53.33% 对 46.67%**，SR 同为 **66.67%**。累计独立核验候选 **18** 步、原生 BM25 **276** 步，新增模型调用 **0**。已派发第 **47** 组的候选单臂恢复，按原题序等待第 **46** 组候选补跑。

复判 `ts-search-qwen202-closed-prefix-after46.4wYkPGof/verified.json` 的 SHA-256 为 `3cbaf65c8ec954c636170e28e1e455ee6220aa5adcd66de3d841c9135f4ffb69`，原生快照为 `ced8158922f6d0450468c64736a7650d4f475a0587400a2128a1572fed7af0d6`。第 **47** 组恢复计划 `ts-search-qwen202-bridge-recovery-47.kPOkVTWl/plan.json` 为 `4bb06150814cbc8246eaf30b9710055c6668be4d44df5172dab9f186406dd35b`。

#### Search 共享模型批次第 48–50 组复判

按原冻结题序独立复判第 **48–50** 组，原前 **47** 组的协议和原生行逐项一致。三组候选均在 `ts_candidate.py:720` 记录 `RuntimeError`，三组辅助模型收件均为 **0**。第 **48、50** 组原生 BM25 分别有 **7/7、8/8** 步通过原生轨迹与官方裁判回放。第 **49** 组在第二步跑满 **35** 轮工具调用，没有输出正文。原生提取结果 **3,816,581** token，超过裁判上下文容量，保留失败证据。

累计 **3/50** 组、**18** 步共同有效。TypeScript `1437923` 和原生 BM25 的等组 PS 仍为 **53.33% 对 46.67%**，差 **+6.67** 个百分点。SR 均为 **66.67%**。复判生成调用 **0**。目录 `ts-search-qwen202-closed-prefix-after47.KJ81zEes` 的 `verified.json` SHA-256 为 `80dac0723fe2725fe07254b3e995717649440eabb0ae73c799a8df8e9af30a0e`，原生快照为 `abf00b6a0ea2237fb240148bdbd5df43faaa82b0f425b018a6ca7eb6cca6adc1`。

隔离控制器已通过第 **48、50** 组候选补跑预检，复用已核验的 **15** 步原生 BM25。首次控制器在前一批尚未生成状态文件时退出。修复后，先核对前一批的实际进程身份，允许该进程完成冻结回执复核并发布状态。已核验续跑控制器在等待前批，题目、原生提示与裁判设置保持冻结。首次计划 `ts-search-qwen202-bridge-recovery-48-50.1Xbvm3v5/plan.json` SHA-256 为 `ed96e7459497013eef349c0b21f2b3b9e32b5f99f37f88e2007c958b0aa05c5d`。续跑计划 `ts-search-qwen202-bridge-recovery-48-50-v2.OATP0Pmr/plan.json` 为 `31628c55a562724c2b72b03c98c517242268865a9b58aecafd30af10de33b9d4`，两计划只有新隔离归档协议的摘要不同。

#### Search 共享模型批次第 51 组复判

第 **51** 组（原生 ID **1240**）的原生 BM25 **7/7** 步已用实际原生轨迹和官方裁判回放复判。前 **50** 组的冻结协议与评分行逐项一致。新组候选在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助模型收件 **0**，原因待补跑核验。累计 **3/51** 组、**18** 步共同有效。TypeScript `1437923` 对原生 BM25 的等组 PS **53.33% 对 46.67%**（**+6.67** 个百分点），SR 均为 **66.67%**。此次复判未新增模型调用。

第 **51** 组候选单臂恢复通过预检并已入队，复用本组 **7** 步原生 BM25，排在第 **48、50** 组补跑之后。复判目录 `ts-search-qwen202-closed-prefix-after50.niMLNyFg` 的 `verified.json` SHA-256 为 `fdad3b997d67a4c1f304ad5ddb8f950fb734ee8813c2bbcc95949b144e6e82c7`，`snapshot.json` 为 `f36cfb0f53a93264dad5bdd601ee7f4602b18e6e00210174798aa11ec2d7c921`。续跑目录 `ts-search-qwen202-bridge-recovery-51.hbEX0p6b` 的 `plan.json` 为 `a104a6e86dc63ed00db9a09bacf07a8e8cc965441f41bfe5e8dbc2ff079643e8`。

#### Search 第 52 组复判与两组 BM25 续跑

第 **52** 组（原生 ID **1196**）的双臂收件已独立复核，前 **51** 组的冻结协议与原评分行逐项一致。TypeScript `1437923` 候选在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助收件 **0**。原生 BM25 第三步用满 **35** 轮工具调用，没有正文。原生提取器回退到 **3,749,732** token 的轨迹文本，超过裁判容量。累计 **3/52** 组、**18** 步共同有效，等组 PS **53.33% 对 46.67%**（**+6.67** 个百分点），SR 均为 **66.67%**。回执 `ts-search-qwen202-closed-prefix-after51.4xSu591y/verified.json` SHA-256 为 `1f7598172543edc98b711122b15b88b5ff6078897580736e3d7d7cec59afd66f`，`snapshot.json` 为 `35f6047c509c1f745d497f92b86441b02391e811020b2495e41bba358071fa05`。

冻结第 **49、52** 组所有原生 BM25 失败前缀，离线重建 **3** 个子题的 **74** 次模型响应及原生记忆写入。第 **49** 组（原生 ID **130**）复用首步，第 **52** 组复用前两步。两组失败步的 **70** 个响应皆为工具调用，其中 **43** 次重复。两组均通过原失败步前的原生重放预检，预检与复判新增模型调用 **0**。随后在隔离目录续跑两组的对照侧，沿用原任务、原生提示、模型、共享限流和裁判，保留两组的候选失败收件。控制器已进入 `resuming_native_bm25`，待原生收件独立复判。前缀核验 `ts-search-qwen202-bm25-overflow49-52-prefix.RujtUIYQ/verified.json` SHA-256 为 `35ed1466b1e16f011be5d0c2f0bdf1161dd6d9018f2cc2647f4f39ecc696e028`。恢复目录 `ts-search-qwen202-native-bm25-resume49-52.DP1HZq05` 的 `plan.json` 为 `89450c6fde3fdc335c97c6430003dca47d48a2abc87dfab658b4b48c417235ed`，`offline-verified.json` 为 `1b5da6b9cf9ebb0fff5e798fbee32d26aaed8d4fe8bdda4d8a21362012af43e0`。

第 **49、52** 组的 TypeScript 候选单臂恢复已通过离线预检。原候选两组均无已完成子题及辅助收件。预检核对两组原始失败行、补跑 BM25 的离线前缀收件、原冻结候选 `1437923`、评估器 `bc17d2b`、题单、模型、原生提示和共享限流，新增模型调用 **0**。控制器已在 24 等待 BM25 隔离续跑的独立复判终态，只对取得完整原生对照的组补跑候选，并在第 **51** 组候选恢复结束后使用原生评分器核验。若两组仍无有效原生对照，候选不会发起调用。离线验证覆盖单组可恢复、两组均不可恢复及原生轨迹摘要变化。目录 `ts-search-qwen202-bridge-recovery-49-52.TDxDwIXM` 的 `plan.json` SHA-256 为 `dfb783b3ba233b0ad55e6de2a567857a42fa24f7bfe7cf3570977a00c62904ae`，同目录 `recover.py` 为 `95b84c90312b20d1123da9cc1c75ce33a9613522904143f2086a4a2628ae99b1`。

两组原生 BM25 的隔离续跑已完成独立复判。第 **49** 组复用 **1** 步，第 **52** 组复用 **2** 步，两组均再次记录 `SearchAnswerTooLong`，完整原生对照 **0/2**。逐组核对两条候选失败行与原冻结前缀一致。候选调用、复判新增模型调用及新增共同有效配对均为 **0**。同目录 `verified.json` SHA-256 为 `cf644e7d8e54ebdff6e3228fedda259f9cf9cb40613a0daa891c6aa5642939a2`，`native/search.json` 为 `73020399547285c0782e06309c2946a55c7a60aefe125dbda4f102c921e8656d`。

#### Search 第 53 至 54 组复判与候选续跑

按同一冻结题序独立复判第 **53–54** 组，前 **52** 组的协议与原评分行逐项一致。TypeScript `1437923` 候选两组均在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助收件 **0**。第 **53** 组（原生 ID **827**）中，原生 BM25 的 **7/7** 步已按原轨迹与官方判分复算。第 **54** 组（原生 ID **11**）中，原生 BM25 首步用满 **35** 轮，全部是工具调用，原生提取器回退至 **6,454,385** token 的轨迹文本，超出裁判容量。累计 **3/54** 组、**18** 步共同有效。等组 PS 为候选 **53.33%**、同批原生 BM25 **46.67%**，差 **+6.67** 个百分点，SR 两侧均为 **66.67%**。复判新增模型调用 **0**。回执 `ts-search-qwen202-closed-prefix-after52.hJpcf7wn/verified.json` SHA-256 为 `f0874cc8ad379c6f321f464a6c42e929e1e8a236edc2a2eb90a0c60da62e0f7d`，`snapshot.json` 为 `ce4f00ae162325a436d6ce3b96cfa0b373c51368ddf39fdc7e7ab667c9f728c8`。

第 **53** 组候选单臂恢复已通过离线预检并排在第 **51** 组之后，复用本组原生 BM25 的 **7** 步，沿用原 SDK、原生提示、共享模型和限流。目录 `ts-search-qwen202-bridge-recovery-53.M84CYnJC` 的 `plan.json` SHA-256 为 `ed13f9ca50c13fde445b0f4b79e44dce6d308a0ab828127b0cade9b03d6b6bd2`。

#### Search 第 54 至 55 组原生首步恢复

第 **55** 组（原生 ID **1037**）已独立复判，前 **54** 组原评分行和协议逐项一致。TypeScript `1437923` 候选在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助收件 **0**。原生 BM25 首步 **35** 轮均为工具调用，原生提取器回退至 **4,343,031** token 的轨迹文本，超出裁判容量。累计 **3/55** 组、**18** 步共同有效。候选对同批原生 BM25 的等组 PS **53.33% 对 46.67%**（**+6.67** 个百分点），两侧 SR 均为 **66.67%**。回执 `ts-search-qwen202-closed-prefix-after54.cLAWUvwB/verified.json` SHA-256 为 `96bff352e801943b881015c548a6a4f5240b504bbcc641e6699668ce0c865f93`，`snapshot.json` 为 `0b66754f8265904453d6974eb865bff6426d215d347e78f6b31ce082620d4540`。

逐组验证第 **54、55** 组首步请求、原生模型收件及原始失败记录。两组都在首次记忆写入前触及答案容量，保留的已完成子题为 **0**。**70** 轮原生响应均为工具调用，合计 **104** 次工具调用，其中 **76** 次重复。离线复核新增模型调用 **0**。目录 `ts-search-qwen202-bm25-overflow54-55-prefix.Oce8l9Th` 的 `verified.json` SHA-256 为 `2f1f95d5abb9d2ee4d615c627cf75f6732c77dfeabdc47f41d3346509e1da6d7`。

两个原生 BM25 侧已通过隔离预检。使用固定原生入口和空记忆重建首个请求，逐项匹配原始出站请求，并核对两组 **35** 轮上限。断网预检在发送前结束，生成和辅助模型调用均为 **0**。原生补跑沿用原提示、模型、共享准入、工具及判分，已进入原生作答。目录 `ts-search-qwen202-native-bm25-retry54-55.EXC6pQEY` 的 `plan.json` SHA-256 为 `453d353066a51b650a2a1d52b8befef1bcf4e9d906241a1e6db6dc8e81dbf9ef`，`offline-verified.json` 为 `4fc8b71ab12b50cf8650c0afa7ba4d450524ddd0305fd747d4eb26d3baecbe39`。

第 **54、55** 组原生补跑已独立复判。第 **54** 组（ID **11**）仍为 `SearchAnswerTooLong`，第 **55** 组（ID **1037**）恢复完整 **6/6** 步原生 BM25 判分。两条原候选失败记录逐项一致，候选作答、远程辅助调用及独立复判新增模型调用均为 **0**。目录 `ts-search-qwen202-native-bm25-retry54-55.EXC6pQEY` 的 `verified.json` SHA-256 为 `881c4dd99e184678aed59dcf898044e39896a31665ca6fed45ded82e372b94dd`，`native/search.json` 为 `dfcaf5bf6a06fb5b3dcd03ae54562dc3ac9b228cbc1f27a23a4e52af9289fe48`。

第 **55** 组候选单臂补跑已通过原生输入、角色和轨迹预检，复用这 **6** 步原生 BM25，已排入候选恢复队列。续跑目录 `ts-search-qwen202-bridge-recovery-55.gRzKu4tG` 的 `plan.json` SHA-256 为 `26a27ee356ea4ccb8cc10dda34fbc0ab37a055ad0ccd102c9d0d8065ac339ff1`。

#### Search 第 56 组复判与候选续跑

第 **56** 组（原生 ID **709**）已独立复判，前 **55** 组的协议与原评分行逐项一致。TypeScript `1437923` 候选在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助收件 **0**。原生 BM25 的 **7/7** 步均由原生轨迹和官方裁判收件复算确认。累计 **3/56** 组、**18** 步共同有效。候选对同批原生 BM25 的等组 PS 为 **53.33% 对 46.67%**（**+6.67** 个百分点），两侧 SR 均为 **66.67%**。复判新增模型调用 **0**。

第 **56** 组的候选单臂补跑已通过原生协议和参考轨迹预检，等待第 **53** 组结束。候选沿用同一 SDK、原生提示、模型、裁判与共享限流，复用同题已核验的 **7** 步原生 BM25。预检新增生成调用 **0**，暂未取得候选成绩。

目录 `ts-search-qwen202-closed-prefix-after55.0cktGuA3` 的 `verified.json` SHA-256 为 `b3676c7cc2e351b429d2134e7ee1317a95a74ebe10a1bc910ba1262499e3f8e9`，`snapshot.json` 为 `1e75e0d7b33f7d324584b33243a7be6ead4ad7fc9ff256136881cd5af511b993`。续跑目录 `ts-search-qwen202-bridge-recovery-56.1aspxscm` 的 `plan.json` 为 `11677274c2d8496915ec147326c1b6491c612acc355f2ddddc97d31b2155723c`。

#### Search 第 57 至 60 组复判与候选续跑

第 **57–60** 组的原生收件已独立复判，前 **56** 组原评分行和协议逐项一致。四组候选均在 `ts_candidate.py:720` 记录 `RuntimeError`，辅助收件均为 **0**。第 **57、58** 组的原生 BM25 分别在第 **1、2** 步用完 **35** 轮工具调用且无输出正文，原生回退结果分别为 **7,224,071** 和 **5,675,730** token，超过裁判容量。第 **59、60** 组原生 BM25 的 **8/8、6/6** 步均已复核。累计 **3/60** 组、**18** 步共同有效。TypeScript `1437923` 等组 PS **53.33% 对同批原生 BM25 46.67%**（**+6.67** 个百分点），两侧 SR 均为 **66.67%**。

第 **59–60** 组按原生协议和固定轨迹通过候选单臂补跑预检，等待第 **55** 组候选恢复终态。随后只重答这两组的候选臂，复用 **14** 步已核验的原生 BM25。复判与预检新增模型调用均为 **0**。目录 `ts-search-qwen202-closed-prefix-after56.QWESc72L` 的 `verified.json` SHA-256 为 `4b874a91e83fcc6917200fd429245a4674f1cfab13acb13ce8204a75068aebef`，`snapshot.json` 为 `dca1075188f7328c4408ada48488d6f72ee4b43ca37a5c0e67a0014050798ab2`。续跑目录 `ts-search-qwen202-bridge-recovery-59-60.A02JX54x` 的 `plan.json` 为 `a1f6fb6115ac9b019c5e34c4afa420a3425ba1a4ced698de46527b82759fcee9`。

第 **57、58** 组随后完成原生 BM25 前缀核验，原失败的 **70** 轮响应均为工具调用。其中 **139** 次实际工具调用有 **118** 次重复。第 **57** 组从原首步继续，第 **58** 组复用已核验的第一步及 **4** 份 Agent 响应，从第二步继续。两组的原生提示、记录的出站请求、共享模型、工具及裁判保持原冻结协议。隔离预演到达两组原失败位置，新增模型和在线辅助调用均为 **0**，目前已入队补跑原生 BM25 侧。原候选失败记录保留，配对分母等待复判。

原生前缀 `ts-search-qwen202-bm25-overflow57-58-prefix.n0ShSheQ/verified.json` 的 SHA-256 为 `0575f83299e15b3e820380d5cd26da6427900f8052e59707fb353dcc5a59e586`。续跑目录 `ts-search-qwen202-native-bm25-resume57-58.7VggtBrR` 的 `plan.json` 为 `7cddb26387bb94bda45cec237dfa95450ba669a2d81cd4da16d4ff749f22f2ea`，`offline-verified.json` 为 `16d92d64f980ffb16dba2a5ec8922b208f352666a535d245a0f5a6ade3015209`。

第 **57、58** 组隔离补跑均已独立复判，原生 ID 分别为 **1061、362**。两组均仍报 `SearchAnswerTooLong`，完整 BM25 臂及新增共同有效组均为 **0/2**。第 **58** 组第一步沿用原复判结果，候选、辅助模型与独立复判调用均为 **0**。补跑目录 `verified.json` 的 SHA-256 为 `f9fb5ffcd3c447ba01eb631e9157f6fe846badecb0e9e233472704bbf999715e`，原生归档摘要为 `7d6199f1b066da4115f3dbd817c632760cf0576ba3bf675b39a9fa84180ba3ef`。

#### Search 原生 BM25 超限臂续跑

冻结第 **15–45** 组中全部原生 BM25 超限臂，共 **7** 组。先用已有前缀核验从原生目录重建各组 BM25 历史，按冻结题序复用 **10** 个子题和实际工具结果，完整复原每个前缀的原生请求、历史写入与原中断位置。初次离线演练的 JSON 对象键排序改变了三组写入记忆时的工具轨迹文本。修正后按原日志的键顺序落盘，**7/7** 组离线演练到达原失败步，生成和在线辅助调用为 **0**。

24 在同一 **7** 组进入仅运行原生 BM25 的在线续跑。沿用原生任务、提示、工具、模型、生成限流和裁判，候选侧原失败行保持原归档。预检 `ts-search-qwen202-native-bm25-overflow-15-45.DiBszFOf/offline-verified.json` 的 SHA-256 为 `ff0a5337d6800334ef3a471195fa5d5a4d9943877b41731c5447d8d3f9533bf4`，计划为 `1aa800b478959434795357bd9d0c07a7528f51ea36dfcf9431743a75ea15b867`。

七组已全部结算。第 **16** 组（原生 ID **716**）的 BM25 复用首个子题，从第二步继续，取得 **7/7** 步可核验判分。另 **6** 组仍出现 `SearchAnswerTooLong`。离线使用原生核验器复算所有新回执、原生轨迹及裁判结果，候选失败行保留原件。此轮候选模型调用、辅助模型调用及新增共同有效配对均为 **0**。同目录 `verified.json` SHA-256 为 `32904cadcbeeb8d2891b11b849c5f2e63d3b117d088bc8325a7127cb519741d1`，`native/search.json` 为 `dcffdf2a23880d20981c4c6c341df1fe1fa5b50f7ccd954d7c135822e98f612c`。

第 **16** 组的候选单臂补跑已完成预检，以已复判的 **7** 步 BM25 作为对照，保持原冻结候选、评估器、原生提示、预算和共享准入。控制器接入第 **47** 组之后的恢复队列。目录 `ts-search-qwen202-native-recovered-group16.yRxZhcKx` 的 `plan.json` SHA-256 为 `53b3056ed527e28fbf709fdd2496396a57334d6aee73ee487aaad4063efe5f70`，预检新增生成调用 **0**。

#### Search 中断前缀与候选存储恢复预检

使用前六组的签发回执核对组 **371、599、50** 的六条失败臂。中断前 TypeScript `1437923` 侧共完成 **11** 个子题、取得 **146** 次 Agent 响应，同环境原生 BM25 侧共完成 **14** 个子题、取得 **154** 次响应。逐步用原生模板核对 **25** 个先前子题和 **6** 个失败子题的实际用户消息。候选侧逐字核对 **11** 条已经写入 SQLite 的来源，BM25 侧重新装配原生实现并以本臂原答复和工具轨迹重建历史。预检新增模型调用和判分均为 **0**。

三份候选的语义库与向量库已隔离封存。用原冻结装配 `5ad9e7a5…` 重开验证副本，按原空间、来源版本和序号读回 **7、1、3** 条来源，对应原失败第 **8、2、4** 步。双库完整性核验通过，SDK 启动与读回调用在线服务为 **0** 次。从失败步重新作答及完整组判分仍待运行。

前缀核验 `ts-search-qwen202-prefix-recovery.h7cKSoMI/verified.json` 的 SHA-256 为 `53c6f0b2279e8ec7392cd73e4af7f463243dd4a4bc984e45491a255dd039b54e`。封存核验 `ts-search-qwen202-prefix-seal.5VaLfDqz/verified.json` 为 `e111fe2cf9a445eb6f38e5bce59e45ea41952cc38c626fe91263c524571ea7fb`。

首组 **371** 在原 `bc17d2b` 评估器上完成一次隔离离线演练。经原生环境顺序重放候选 **7** 步和原生 BM25 **8** 步，分别对应 **97** 和 **90** 份旧 Agent 响应。两侧每个重放子题的首个原生请求与旧归档逐字一致。候选从封存库恢复已有来源，引擎没有重复写入前七步。BM25 用本臂原生答案和工具返回重新构建历史。两臂都到达各自原中断步，新增模型调用及判分均为 **0**。

原冻结题单首组的隔离在线补跑已启动。它在复用已核验前缀后由原生 Agent 继续运行，完整回答用原生裁判重新计分。原批次与补跑分别保留。`ts-search-qwen202-native-prefix-pilot.odH0dwoz/offline-verified.json` 的 SHA-256 为 `8b642c3b146a0ba150a7f03f488b87d8991512f60513be16715beb4bd217c518`。首次在线状态核验确认补跑进程在运行，尚未发布新的共同有效分数。

冻结组 **371** 的原生在线续跑已复判。候选与同环境原生 BM25 分别复用 **7、8** 个已完成子题，均到达并执行各自的中断步；两侧再次发生 `SearchAnswerTooLong`，该组 **0/1** 共同有效。原队列成绩与先前的已完成子题回执继续按冻结协议核算。原生续跑 `ts-search-qwen202-native-prefix-pilot.odH0dwoz/verified.json` SHA-256 为 `4e9427a13c7db1a16653137fa8f05c10f74e4b407509dfb287e75a19be22837b`。

#### 输入超限时优先省略重复工具返回

Search 评估器提供 `--duplicate-first-tool-omission`。触及既定输入预算时，先省略有较新完全相同正文和工具名称的旧返回，再按原先从旧到新的顺序省略。最近一轮工具调用和完整返回优先保留。选项仅用于使用共享生成限流的原生开发配对，两臂共用。默认保持原顺序。原生提示、工具、取最后文本的答案提取及裁判协议沿用原版。

24 使用原 Qwen 分词器重放此前独立复判的 **7** 组公开开发题的已存轨迹，两臂合计 **960** 份 Agent 请求。这些轨迹来自完整侧和有留存的超长失败步骤。上游用文本序列化工具调用对象，复放从同一轨迹的前序原始响应恢复对象，并与存档表示核对。原有预算记录与原策略回放完全一致。**175** 次触及上限的请求全部保留更多不同工具正文。按请求计数，候选端 **89** 次，从 **553** 增至 **1,426**，原生 BM25 **86** 次，从 **377** 增至 **1,066**，合计 **930→2,492**。各请求中原策略保留的正文都仍可见，最新工具轮逐条一致。新增模型调用为 **0**。

复放目录 `ts-search-duplicate-tool-transport-replay-v2.ThdhYKlN` 的 `verified.json` SHA-256 为 `ca4ac9244caa2d9ce446d8a90e4bd7f833ae8b9349e056b400b4284d4098828a`，同目录 `replay.py` 为 `904fa653ecf5f178bfc22797e65b52d57d6ca25c039f50e5ac2623cd2521958b`。首次复放 `ts-search-duplicate-tool-transport-replay.LpS68j3U` 因存档工具对象的文本序列化与运行时表示不同而中止，原失败日志已保留。新回执记录裁剪策略，完整侧和原生答案过长的步骤均可独立重建省略位置和输入计数。离线评估回归通过 **172** 项测试及 **27** 个子测试。

原生开发对照采用已登记抽样器的 `2027-W07/quick`，冻结完整开发组 **487**。回移植 `fd7cfa4` 在原 `0e01829` 提交上只修改 Search 评估器和回归用例。先用原省略顺序，再用重复优先顺序，每轮从空状态运行相同的 TypeScript SDK 与原生 BM25。使用相同题序、原生提示、模型、裁判、索引和共享生成限流。零模型调用预检运行原生 CLI 的协议装配，核对候选配置、分词器和题序，并确认两种裁剪方式有各自的原生对照指纹。前序 `W06` 结算后已启动原顺序评分。首个等待进程在作答前退出，留下原计划。新计划 `ts-search-duplicate-tool-W07-v2.zJTJSK53/plan.json` 的 SHA-256 为 `6ce5c9efd2795dcc044636ae0659602e1cadb7b442b2f142925e0b2ac66f33b2`，同目录 `launch.py` 为 `1237b5d63b776fec358c37bc8737d396d5e1ec12573fc14d0bb4e2dddb439321`。两种方式均已独立复判。组 **487** 原顺序 **1/1** 对有效，候选 **PS 6.25%、SR 100.00%**，同批原生 BM25 **PS、SR 均为 0.00%**。重复优先顺序 **0/1** 对有效，原生 BM25 第 **14** 步没有文本作答，原生答案回退为 **4,133,087** token，超过裁判容量。复判 `ts-search-duplicate-tool-W07-v2.zJTJSK53/independent-regrade.json` SHA-256 为 `04b13bce04c60d3b1155d559c030a9805378e8a8ce14575d58454e11768c7a80`，新增模型调用 **0**。

Search 的原生恢复入口此前直接比较 Python 运行时协议和落盘 JSON。冻结题单的 `screening` 字段把元组落盘为数组，直接比较会拒绝同一批次。现改为按规范化 JSON 摘要校验，复现用例在旧代码失败，修复后通过，题序实际变化仍被拒绝。本地 Search 相关用例 **12** 项和 **10** 个子测试通过。

重复优先顺序的 BM25 只在独立目录补跑原失效臂。前置启动在重建环境、检查协议表示和验证旧轨迹原始路径时退出，均未新增评分。当前补跑用原 Search Python 环境、原题序、提示、分词器、依赖、模型和裁判，并让原候选通过原生复核读取原位置的轨迹文件。候选与原对照的原始收件保持不变。补跑 `ts-search-duplicate-W07-bm25-recovery-v5.PDyN3Kzp/plan.json` SHA-256 为 `508820b82f2dba91ab483446e1de715d50a74f7a4b844ee2f2313108bbfdb073`，同目录协议复核 `resume-protocol.json` 为 `f8aa16d7380f42cb21a0d94ec86b9ca357b8eb90df97bb00d1bb62c3ce4e6d96`。该补跑已完成独立复判。重复优先顺序的原生 BM25 臂补齐后，**1/1** 组、**16/16** 步共同有效。原候选逐字复用，两臂官方 **PS、SR 均为 0.00%**。原顺序批次的 BestMemory **PS 6.25%、SR 100.00%**，同批原生 BM25 两项均为 **0.00%**。默认沿用原顺序，两种传输策略的实测质量比较目前只覆盖一个公开开发组。复核 `ts-search-duplicate-W07-bm25-recovery-v5.PDyN3Kzp/verified.json` SHA-256 为 `254f601209ae9754af231381760d11b8d2a06444dc169aadc22326b754709469`，同目录 `search.json` 为 `af731b503f7dd7c2d6fdb679f5900e84e8657fc1eda6dfcb61e7e7fdcb9d6020`。

#### 复用同一子题的精确输入计数

Search 评估器在每个原生子题内复用逐字相同的序列化消息与工具定义的 token 数。首个计数由原 Qwen 分词器给出，每个子题重新开始计数缓存，缓存上限为 **256** 项和 **2,000,000** 个字符。两种工具返回省略顺序复用同一计数机制。回归逐项比较裁剪结果、计数与省略位置，并覆盖多字节输入、逐出和超过缓存容量的单个输入。评估协议套件通过 **295** 项及 **32** 个子测试。

已在 24 启动此前 **7** 组、**960** 份原生 Agent 请求的无模型回放，比较预算回执和实际分词次数。目录 `ts-search-exact-token-count-audit.fBZpgMkK` 的审核脚本 SHA-256 为 `f78924196d575e8a50cde5c089b8aa135ebdfa665144d490d877cc75ffafb36e`，离线使用的评估入口为 `0ed49a9b209c2a83e65243f57106f78c5c8e131008a9e1582f1766bb51473616`。回放已完成，**820** 份带原预算记录的请求逐项一致。全量 **960** 份请求的分词调用为 **2,970**，无缓存的保守下界为 **33,166**。固定取每组每臂的首个可用轨迹，共 **14** 次子题执行、**194** 份请求，旧顺序和重复优先顺序在缓存与无缓存时分别产生相同的逐项预算回执和消息。原顺序的实测分词调用由 **8,730** 降至 **667**，离线输入预算计算累计 **72.96→6.18** 秒，新增模型调用为 **0**。同目录 `verified.json` 的 SHA-256 为 `ce6b29c25ffd41fbd88c02a3ff21bd3d55667d232b4cc7e4d3e41de73ff8fd97`。

#### 从已摘录来源补入连续原文

TypeScript 的 `budget.compose` 新增 `remainder_include_projected`，默认关闭。启用后，因总字符预算落选的已摘录来源可参加余量补窗。窗口只在已选片段内部取连续区间，原文坐标、来源配额、条数和实际渲染费用沿用原组装入口。保留已交付证据的顺序。SDK 用例验证跨过原文间隔的摘录、带补充平面字符的来源、引用白名单和撤回。

24 用真实 TypeScript 组装器回放 Search 组 **865** 已归档的 **6** 份非空入模，固定原候选顺序、原问题和 **21** 条实际摘录，补窗上限固定为 **384** 字符。容量分别为 **512、1,024、2,048、48,000** 字符时，两臂交付条数为 **0→6、6→6、11→15、21→21**。每条新补窗均从原始来源版本和范围逐字重建，实际渲染未超空间，已交付前缀逐条一致。回放模型调用数为零，原生任务胜率尚待实际配对。回执 `ts-search-projected-remainder-replay.8d5hvlE8/result.json` SHA-256 为 `d3d1f43ac175d2e27d4e5d77e57aaccb5f7913de4837c0af3c76aee48eaf5dc5`。回归通过 **67** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试。

#### 按命中区间补入相邻原文

TypeScript `2cc72e4` 为 `recall.pipeline` 加入 `match_span_context_chars`。管线已读取完整授权原文时，先扩展召回命中区间，再走原过滤器、重排与组装。合并重叠区间并保留完整 Unicode 字符。如果扩展后连同渲染开销无法放入预算，沿用原命中区间。默认值为 `0`。本地 **70** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试通过。

评估机沿用已归档的 Search 公开开发组 **865、1176** 的末题查询、候选库及本地 E5。使用实际 TypeScript 召回入口逐字复现已有向量摘录，再只启用区间两侧各 **1,600** 个 UTF-16 字符位置的扩展。实际入模分别从 **4,806、3,204** 字符增至 **17,606、14,404**，全部 **10** 个原命中区间仍在同一来源版本中，扩展后的交付可按所记原文区间逐字重建。两次回放均在原 **48,000** 字符预算内，无新增作答或判分调用。`ts-search-match-context-replay.CmSdBU5t/verified.json` 的 SHA-256 为 `e249c51ead29c57a753b4d4ae4b07ae10c280d95f1fd0b302ad94cc7d36bff62`。

冻结开发轮次 `2027-W06/quick` 按原抽样器选到完整组 **520**。TypeScript `2cc72e4` 已与原生 BM25 开始配对，使用原生任务顺序、提示、模型、裁判及共享生成限流。计划 `ts-search-match-context-W06.JUs6qgFB/plan.json` 的 SHA-256 为 `1c5db2a9098fde1652199e6b8509288af41176c5faba0a674d522e8019bc12ae`。

组 **520** 已独立复判，**1/1** 组共同有效。两臂各完成 **10** 步，**PS 与 SR 均为 0%**。TypeScript **170** 次 Agent 请求中 **41** 次省略工具返回，原生 BM25 **189** 次中 **27** 次。`verified.json` 的 SHA-256 为 `49e2ef56792edea72b3938e97025c69a412ae9d318988a7f7bc6ed987280e995`，原始 `native/search.json` 为 `d2a77f6dd13dfe83b49509f694bcf917eee2e57fb0d5864bfb863267464ffaf5`。

### MemoryArena Math 与 Physics 共享生成限流

原生推理入口的 `--generation-gate` 为 Agent、推理工具、原生裁判和已配置 SDK 的模型调用使用同一个在途上限。本轮准入最长等待 **900 秒**。裁判环境和记忆 HTTP 客户端的外层时限包含准入等待，模型请求的参数、时限和重试次数沿用原运行配置。准入超时属于运行错误。按论文保留完整历史，回执绑定限流目录身份，原生题序和裁判提示保持冻结。

评估机使用只改动限流和推理入口的 `52b3b4a`，其 TypeScript 记忆引擎、VFS 和评估桥接与原队列 `950d17e` 的 Git 对象一致。开发面板有 Math **20 篇／172 题**、Physics **10 篇／45 题**。新队列 `ts-memoryarena-reasoning-gated-dev.2l5tI3t8` 按每篇论文分片，两类各运行一篇，与原生长上下文配对。旧队列在启动评分前退出，Search 沿原批次运行。首批回执已验证共享限流身份和运行配置，论文配对尚未结算。

独立快照核对 Math 和 Physics 各有 **2** 个请求正常返回，取证时共享上限为 **4**。队列的 `generation-gate-verified.json` SHA-256 为 `25d68ae21d0705567ed2e7903d333cb41cabdea41930c0c59d98c3c141d4122d`，`frozen-panel.json` 为 `5fb6f2fd0bc80ab9c6821bb37b24ad13b6b8f9580bcddfb085852f04d2abb25d`，`handoff.json` 为 `bd89728d27c410e011b5d3d5b5f4f59760267a7a205d205968954270fce915f3`。

Physics 首篇论文（分片 **20**）有 **3/3** 个共同有效会话。TypeScript 与原生长上下文均答对 **3/3**，原生 **PS、SR 均为 100%**。沿用冻结题序核对 **6** 条原生动作、实际入模指纹和评分，然后从原始日志独立复算两项指标。复核目录 `ts-memoryarena-physics-first-paper-audit.H07uiFNy` 的 `reasoning-snapshot.json` SHA-256 为 `4238d0f678390f8c1f03f80d9cbed1eee839eeef77e12037901c856bca9439e2`，`verified.json` 为 `13e658a23fbd083078c66484d459f1e2f3a1070b6d22034acccc7b51c6806908`。

Physics 第二篇论文（分片 **21**）有 **5/5** 个共同有效会话。TypeScript **5/5**，同批原生长上下文 **4/5**，官方 PS **100% 对 80%**（**+20.00** 个百分点），双方 SR **100%**。第一、二篇合计复核 **16** 条原生动作；候选 **8/8**，同批原生长上下文 **7/8**（1 胜、7 平、0 负），官方等篇 PS **100% 对 90%**（**+10.00** 个百分点），双方 SR **100%**。当前覆盖冻结开发池 **2/10** 篇、**8/45** 个会话。分片 **21** 的 `ts-memoryarena-physics-second-paper-audit.eHQYfBS9/verified.json` SHA-256 为 `87662c21b7d3d3cf230f0cb9e2381baf9d0ac3eb20c3fa4b95fa30d8d08a9cef`。两篇合并复核 `ts-memoryarena-physics-first-two-audit.zg4lea96/verified.json` 为 `f396f4b3cf808c5558ee19f1fef3c12ed54cdffd8e2dfc2548f915a76ffe97e2`。

#### Math 首篇向量容量故障复放

Math 分片 **0** 的两次候选尝试均因 `Vector chunk count exceeds maxChunksPerRef` 中断，原批次 **0/10** 个共同有效会话。两次归档中的同一条 **44,130** 字符记录在 **800** 字符窗口、**160** 字符重叠配置下生成 **69** 个向量窗口，超出 SQLite 向量索引的 **64** 个上限。原始 `ts-memoryarena-reasoning-gated-dev.2l5tI3t8/paper-00/reasoning.json` 的 SHA-256 为 `b3fefd609cc3d51abdb70da2037353e2c06e2b154c8401739730257fc4ecd1f7`。

主线候选 `ab3a610` 将向量索引公布的每条记录容量传给分块器。滑窗优先收窄重叠；容量不足以逐字覆盖时，沿全文分布窗口。分块仍使用原始证据的字符区间，全文继续经过词法索引，持久向量消费进度随向量容量重新绑定。24 在隔离环境以原 SQLite 和正文归档运行 `52b3b4a` 与回移修复的 `5d3268a`。用确定性本地向量复现旧版 **69** 个窗口的拒绝，修复版用 **64** 个窗口连续覆盖 **44,130** 字符，授权读取返回全文，权限收窄后拒绝读取。离线归档复放 `ts-math-bounded-vector-replay.jYLlRVmV/verified.json` 的 SHA-256 为 `2e8f318876c3a36ede70be2106f3b2b192a5232830db56e948d6a9ea2c702609`。

`5d3268a` 已在 `ts-memoryarena-math-shard00-bounded-vector.YYFaKjDQ` 重跑 Math 首篇 **10** 个会话。TypeScript `qwen38-27b@2.0.1` 与原生长上下文沿用原开发题序、配置、答题提示、原生裁判及共享生成限流。`launch.json` 的 SHA-256 为 `dde5b8bf4a13f333feee64aaabf12e59510a00d56770166d267f9ff991ffd709`。评分待复判，最终留出继续封存。

Physics 第三篇（分片 **22**）的原批次也两次触及同一向量容量，该篇 **0/4** 个会话共同有效。原队列推进后，以相同隔离修复版和冻结原生协议重跑该篇的 **4** 个会话。目录 `ts-memoryarena-physics-shard22-bounded-vector.42IVURsp` 的 `launch.json` SHA-256 为 `b8a9381d9a0212a478b29b158c5ad5e9d0dc6782aa31107f6d3e1cc3c73f5297`。原先两篇的得分仍归属 `52b3b4a`。

#### 修复版接管 Math 与 Physics 开发题单

Math 第二篇（分片 **1**）的原批次两次被同一向量容量错误终止，**0/7** 个共同有效会话。经核对，这个故障已出现在 Math 分片 **0、1** 和 Physics 分片 **22**。24 对 `5d3268a` 完成原题单摘要、模型、共享限流和两份在跑修复版收件的预检后，停止原调度器的新派发。交接时已启动的分片 **2** 和 **24** 仍以 `52b3b4a` 继续运行，进程身份已核验。

新队列 `ts-memoryarena-bounded-vector-full-dev.OWjf1ogX` 覆盖原 Math **20 篇／172** 个会话和 Physics **10 篇／45** 个会话。先继续观察同提交的分片 **0、22**，再按各自冻结题序派发其余论文。每篇沿用原生长上下文对照、原答题提示、原生裁判和共享生成限流。整池复判只接收 `5d3268a` 的回执，旧版得分沿原身份保留。该目录 `plan.json` SHA-256 为 `9aff78983115c25f83d4f9cde965c3b103b9311d9fc7e5ced3844fef0a06f669`，`handoff.json` 为 `d3a8fad9d03b936f9b8d095c7afcaf9746f62dab7206d003d1308a29945ee459`。最终留出保持封存。

修复版首份结算为 Physics 第三篇（分片 **22**）。**4/4** 个会话共同有效，TypeScript `5d3268a` 和同批原生长上下文各 **1/4**，逐题 **0 胜、4 平、0 负**，原生 **PS 均为 25%**、**SR 均为 0%**。独立进程核对双方 **8** 条原生动作、实际输入摘要及判分，再用官方聚合器复算。复核快照 `ts-memoryarena-bounded-vector-retry-audit.MYuNqLBc/shard-22/reasoning-snapshot.json` 的 SHA-256 为 `d34f8266773274c41b33361b8dfc5601f4747ad9891671b8e15081d52e0c9a92`，与原生回执逐字一致。

修复版 Physics 第一篇（分片 **20**）完成 **3/3** 个共同有效会话，双方各通过 **3/3**，官方 PS 与 SR 均为 **100%**。同一修复版的分片 **20、22** 合并已独立复判 **2/10** 篇，**7/7** 个会话共同有效，双方各通过 **4/7**，逐题持平。等篇 **PS 62.50%**、**SR 50.00%**，两侧一致。复核双方 **14** 条原生动作及输入摘要。该轮绑定 `5d3268a`，早期 `52b3b4a` 批次成绩仍单列。复核 `ts-physics-repaired-two-paper-audit.4uY7I2y3/verified.json` SHA-256 为 `65ae4f977faf523fb37348671cac331c0b46ffe8d935b83e4c1b260a36a91674`。

新合并模式 `--completed-papers` 从原冻结的 **30** 个分片独立复现两篇论文的原生判分和指标，保留分片 **20、22** 的原始编号。合并产物 `ts-reasoning-completed-papers-verified.oc2AoGNH/verified.json` SHA-256 为 `69226054a1f45e7f08fc69e864b3c1a85a90e2b6641bf10d54fcf77e61fa99e3`。同一目录的离线复判进程随现有调度读取新增完整分片，原有选择、答题、判分及全量验收继续按冻结协议运行。

自动复判已覆盖修复版分片 **0、20、21、22**，先前的 **20、22** 两份快照逐字一致。Math 首篇 **10/10** 个会话有效，TypeScript 与同批原生长上下文均为 **0/10**，等篇 **PS 和 SR 均为 0%**。Physics 前三篇 **12/12** 个会话有效，两臂均为 **9/12**，逐题持平，等篇 **PS 均为 75.00%**、**SR 均为 66.67%**。独立复核覆盖双方 **44** 条原生动作。Math 首篇的候选与长上下文分别在 **9/10** 和 **10/10** 个会话调用原生 reasoning 工具，共 **19** 和 **18** 次。四篇复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-04-4fe7eadb7ac2/verified.json` 的 SHA-256 为 `b6c5cb3beacd44b992eee936db6393d3fc6b1527976f93abcbb98ac896360d66`。

新增 Physics 第四个完整分片 **23**。旧分片 **0、20、21、22** 的快照逐字一致，原有会话判分也一致。新增两个会话两臂均为 **1/2**（第一题通过、第二题失败），该篇 **PS 50.00%**、**SR 0.00%**。累计 **5/30** 篇和 **24** 个有效配对。Math 仍为 **0/10**，等篇 **PS、SR 均为 0%**。Physics 四篇两臂均为 **10/14**，等篇 **PS 68.75%**、**SR 50.00%**。双方 **48** 条原生动作已复核。`ts-reasoning-completed-papers-verified.oc2AoGNH/scored-05-92c8a97e830b/verified.json` 的 SHA-256 为 `ce623f136081515fcd0c529cf6258ff3f1db07000548f070b3289e1046d362e7`，其中 `shard-23.json` 的 SHA-256 为 `4d951145736254148d9b53fba812b09fa2ed7abfed55df4b19bcbbb5b2dd8aec`。

修复版累计独立复判 **10/30** 篇和 **53** 个有效会话，两侧共 **106** 条原生动作。前五份分片摘要及逐篇结果一致。Math 的三篇中，TypeScript **3/24** 对同批原生长上下文 **1/24**（3 胜、20 平、1 负），等篇 **PS 14.29% 对 4.76%**，**SR 均为 0%**。Physics 的七篇中，双方 **13/29 对 14/29**（0 胜、28 平、1 负），等篇 **PS 44.64% 对 48.21%**，**SR 均为 28.57%**。原生回执 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-10-46c641b92f5e/verified.json` 的 SHA-256 为 `4e67896c2ffd69ed7e9ab26270c65b0a94e99fe439dfb32aef8c4d49ca5838b2`。

修复版已独立复判 **13/30** 篇和 **73** 个有效会话，共核对两侧 **146** 条原生动作。前 **10** 份分片快照逐字一致，旧逐篇判分也一致。新增完整论文包括 Math **1** 篇和 Physics **2** 篇。Math 共 **4** 篇，TypeScript **4/37** 对同批原生长上下文 **2/37**（3 胜、33 平、1 负），等篇 **PS 12.64% 对 5.49%**，**SR 均为 0%**。Physics 共 **9** 篇，TypeScript **16/36** 对 **14/36**（3 胜、32 平、1 负），等篇 **PS 46.76% 对 40.28%**，**SR 33.33% 对 22.22%**。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-13-7a4041601aa7/verified.json` 的 SHA-256 为 `8cb3c069a66f8038fedee2f193b85f2c87579ab12abf2aea52cc98c48b162e07`。

修复版独立复判扩展至 **14/30** 篇和 **80** 个共同有效会话。前 **13** 份分片快照逐字一致，逐篇判分及原生动作核验一致。新增 Math 分片 **04** 的 **7** 个会话均有效，双方各 **0/7**。Math 五篇合计 **4/44 对 2/44**（3 胜、40 平、1 负），等篇 **PS 10.11% 对 4.40%**，**SR 均为 0%**。Physics 九篇维持 **16/36 对 14/36**，等篇 **PS 46.76% 对 40.28%**、**SR 33.33% 对 22.22%**。独立回执 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-14-8b95c27f3efb/verified.json` 的 SHA-256 为 `78f41f4ccf203efa1b60079432329a7e3b4c7621e432624b9f04b6036884bc71`，新增 `shard-04.json` 为 `5cf9661d47d784dde8a789c96b98328802886ff4089fefef283a4aa7bd50f7b3`。

新增 Physics 分片 **29** 的 **9/9** 个共同有效会话，双方各通过 **1/9**，逐题持平。修复版累计独立复判 **15/30** 篇、**89** 个有效会话。此前 **14** 份快照、逐篇判分和原生动作核验逐项一致。Physics **10/10** 篇已复判，TypeScript **17/45**，同批原生长上下文 **15/45**（3 胜、41 平、1 负），等篇 **PS 43.19% 对 37.36%**，**SR 30.00% 对 20.00%**。Math 五篇仍为 **4/44 对 2/44**。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-15-48b754ee991c/verified.json` 的 SHA-256 为 `093d3823d3291789024a469a36bdf94082305935f71a4200379f608594fe9b56`，新增 `shard-29.json` 为 `df68cf9d2c305f48fa8171d374dcb154bebab84cff6df8d037f7e8d34e218083`。

新增 Math 分片 **05** 的 **8/8** 个共同有效会话，双方均为 **0/8**。累计独立复判 **16/30** 篇、**97** 个有效会话，前 **15** 份快照、逐篇判分及两侧动作核验逐项一致。Math **6/20** 篇，TypeScript **4/52**，同批原生长上下文 **2/52**（3 胜、48 平、1 负），等篇 **PS 8.42% 对 3.66%**，**SR 均为 0%**。Physics **10/10** 篇、双方 **17/45 对 15/45**。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-16-f8e84f5357ce/verified.json` SHA-256 为 `c51dbcc415321a2555b01d67d60179e5a76422e8b295d747db21002761b4d607`，新增 `shard-05.json` 为 `09072d75ebf7fe779f683eda5641b8771e2c46ef04f77b604f97e128339a12bc`。

新增 Math 分片 **06、07** 的 **17/17** 个共同有效会话，原 **16** 篇的快照逐字一致，逐篇判分保持一致。分片 **06** 的 TypeScript **6/12**、同批原生长上下文 **7/12**，分片 **07** 两臂各 **5/5**。累计独立复判 **18/30** 篇、**114** 个有效会话。Math **8/20** 篇，TypeScript **15/69** 对 **14/69**（5 胜、60 平、4 负），等篇 **PS 25.07% 对 22.54%**（**+2.53** 个百分点），**SR 均为 25.00%**。已完成的 **10** 篇 Physics 回执保持原样。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-18-20b72e65c3bb/verified.json` SHA-256 为 `a5ba1b6a3b3ce175a8f95e5c6952bb52ea17d997b866078bdeb7023b0b4570a1`，新增 `shard-07.json` 为 `d6104760d2865fb3574074d137ef8a3c96a410035d007db68cb042cfa87b3191`。

新增 Math 分片 **08** 的 **12/12** 个共同有效会话，TypeScript **4/12**、同批原生长上下文 **3/12**。前 **18** 篇的原始快照及逐篇判分均保持一致。累计独立复判 **19/30** 篇、**126** 个有效配对。Math **9/20** 篇，**19/81 对 17/81**（7 胜、69 平、5 负），官方等篇 PS **25.99% 对 22.81%**，按未舍入分数领先 **3.17** 个百分点，SR 均为 **22.22%**。Physics 的 **10** 篇已完成回执沿用。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-19-016a1fe6079d/verified.json` SHA-256 为 `524c4ba7be5d2f302e610c82a760d14c6e1cf10153b2b69088b32ab5afc4d26e`，新增 `shard-08.json` 为 `14b27d2fc2ba42d0829720024b068454dca80f5110998a3861e697b5fe6803e1`。

新增 Math 分片 **09** 的 **7/7** 个共同有效会话，双方均为 **0/7**。核验前 **19** 篇的原始快照和逐篇判分均逐字一致。累计独立复判 **20/30** 篇、**133** 个有效配对。Math 已覆盖 **10/20** 篇，TypeScript **19/88**、原生长上下文 **17/88**（7 胜、76 平、5 负）。等篇 **PS 23.39% 对 20.53%**，领先 **2.86** 个百分点，**SR 均为 20.00%**。Physics 的 **10** 篇已完成回执沿用。`ts-reasoning-completed-papers-verified.oc2AoGNH/scored-20-5cf47c828764/verified.json` 的 SHA-256 为 `8f8481695bcb6168c22cfca78e65f7ebec9f64d1fe6fab994f305aa29958485d`，新增 `shard-09.json` 为 `453fa242f511d7dd6f38790ec12d4d7fb8e1b3fa03858a4a183bca7d62e2a5c4`。

新增 Math 分片 **10** 的 **8/8** 个共同有效会话，双方各通过 **1/8**，逐会话同分。前 **20** 份分片快照与逐篇评分逐条一致。累计独立复判 **21/30** 篇、**141** 个有效配对。Math **11/20** 篇，TypeScript **20/96**、同批原生长上下文 **18/96**（7 胜、84 平、5 负）。等篇 **PS 22.40% 对 19.80%**，领先 **2.60** 个百分点，**SR 均为 18.18%**。Physics 的 **10** 篇结果保持一致。回执 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-21-fcef0f576555/verified.json` 的 SHA-256 为 `fb8c9f510168a24774426d792ccf9366a8524371f990bb1a56e53697426aded1`，新增 `shard-10.json` 为 `55ef5c8ab9777911f2a665f0444b090b20eaccdafe934f2fdbeb5fadc3af6168`。

新增 Math 分片 **11** 的 **4/4** 个共同有效会话，TypeScript **1/4**、同批原生长上下文 **0/4**。前 **21** 份分片快照和逐篇评分均核对一致。累计独立复判 **22/30** 篇、**145** 个有效配对。Math **12/20** 篇，**21/100 对 18/100**（8 胜、87 平、5 负），等篇 **PS 22.62% 对 18.15%**，按未舍入分数领先 **4.46** 个百分点，**SR 均为 16.67%**。已完成的 **10** 篇 Physics 得分保持一致。回执 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-22-dcbfd9c70519/verified.json` 的 SHA-256 为 `8ec34834d56cd736691fa5855da14b918d6d4cf5fe61d80d70f1566108f739e3`，新增 `shard-11.json` 为 `7cb160b82582bbf3fa355fae4f44564165cff4490c5c22786dda27dfd8313cb5`。

新增 Math 分片 **12** 的 **13/13** 个共同有效会话，TypeScript **7/13**、同批原生长上下文 **6/13**（2 胜、10 平、1 负）。此前 **22** 份分片快照和逐篇判分逐项一致。累计独立复判 **23/30** 篇、**158** 个有效配对。Math **13/20** 篇，TypeScript **28/113** 对 **24/113**（10 胜、97 平、6 负），等篇 **PS 25.02% 对 20.31%**，按未舍入分数领先 **4.71** 个百分点，**SR 均为 15.38%**。Physics 的 **10** 篇逐篇判分保持一致。回执 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-23-4045a11cc53f/verified.json` SHA-256 为 `a302e6bbf182480b1d0c0ef7d24c7cca2ed6bf7d82277905e87562cac289d671`，新增 `shard-12.json` 为 `4b487f31ec25308c4aa521f6d5b7e74abc715c16805a5913a365c655aa24c9ce`。

新增 Math 分片 **13** 的 **7/7** 个有效会话，TypeScript **3/7**、同批原生长上下文 **0/7**。原 **23** 份分片快照、逐篇判分和原生动作核验逐项一致。累计独立复判 **24/30** 篇、**165** 个有效会话。Math **14/20** 篇，候选 **31/120** 对 **24/120**（13 胜、101 平、6 负），官方等篇 PS **26.29% 对 18.85%**（**+7.44** 个百分点），按末会话是否通过计的 SR **21.43% 对 14.29%**（**+7.14** 个百分点）。Physics 的 **10/10** 篇结果保持一致。原生复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-24-7aa35fd90cc3/verified.json` 的 SHA-256 为 `86e6eb93f520cdb4cf4b73e161516c7144a3b44ba9aed4179e001382efb2ec50`，新增 `shard-13.json` 为 `9735bfc45d38a96a96c126c53fb31e022f247900764b88b45ebee86271486d2d`。

Math 分片 **14** 独立复判新增 **11/11** 个有效会话，TypeScript **1/11**、同批原生长上下文 **0/11**。此前 **24** 篇的原始分片、逐篇判分及原生动作核验保持一致。累计 **25/30** 篇、**176** 个共同有效会话。Math **15/20** 篇，TypeScript **32/131**、同批原生长上下文 **24/131**（14 胜、111 平、6 负），官方等篇 PS **25.15% 对 17.60%**（**+7.55** 个百分点），SR **20.00% 对 13.33%**（**+6.67** 个百分点）。Physics 的 **10/10** 篇结果保持一致。原生复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-25-014d1907eec2/verified.json` SHA-256 为 `907c5992b76955847671a664791d7f770cc1e93984702484f2a80919f29a084d`，新增 `shard-14.json` 为 `f6f7c0f96cde01443147855b3f8be9bb98236e3eb401548f3ef40dfac14eb39a`。独立跨批复算 `ts-reasoning-audit-through25.SdT0Agp2/comparison.json` 为 `d6a2eee2ee66bc1cc82a16debe7c21bf029b65976cd60dff7ffadc63332ffaee`。

Math 分片 **15** 独立复判新增 **8/8** 个共同有效会话，TypeScript **3/8**、同批原生长上下文 **1/8**。此前 **25** 篇的逐篇判分一致。累计 **26/30** 篇、**184** 个共同有效会话。Math **16/20** 篇，TypeScript **35/139**、同批原生长上下文 **25/139**（16 胜、117 平、6 负），官方等篇 PS **25.92% 对 17.28%**（**+8.64** 个百分点），SR **25.00% 对 12.50%**（**+12.50** 个百分点）。原生复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-26-b08d2bd3e4d6/verified.json` SHA-256 为 `7e8c2275bd027cf4e930de67fd66fa3b8d97390ded0d6a8914d79a2fc681b22b`，`shard-15.json` 为 `96510ce003b3d1db19e5b6cd051b4667daf7f6b36112f5d6f7f81e6932d2b01b`。

Math 分片 **16** 独立复判新增 **7/7** 个共同有效会话。TypeScript `5d3268a` 为 **2/7**，同批原生长上下文为 **3/7**。核对原协议、此前 **26** 篇的归档 SHA-256、逐篇判分和动作审计均一致。累计 **27/30** 篇、**191** 个共同有效会话。Math **17/20** 篇，TypeScript **37/146**、原生长上下文 **28/146**（16 胜、123 平、7 负），官方等篇 PS **26.07% 对 18.78%**（**+7.29** 个百分点），SR **23.53% 对 11.76%**（按未舍入分数 **+11.76** 个百分点）。Physics 保持已复判 **10/10** 篇、**17/45 对 15/45**。原生复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-27-3c4dfd6e70c0/verified.json` SHA-256 为 `0ebb04593a7ac9ac030970d8059288e4d7fdc3b7e5761f619f4269a8815dd557`，`shard-16.json` 为 `8a1a085856cb48e268340e428507074da4a10146e071cd0991954c7f00fffdb3`。

Math 分片 **17** 新增 **6/6** 个共同有效会话，TypeScript `5d3268a` **1/6**、同批原生长上下文 **0/6**。此前 **27** 篇的分片快照和逐篇判分一致。累计 **28/30** 篇、**197** 个有效配对。Math **18/20** 篇，双方 **38/152 对 28/152**（17 胜、128 平、7 负），官方等篇 PS **25.55% 对 17.74%**（**+7.81** 个百分点），SR **22.22% 对 11.11%**（**+11.11** 个百分点）。Physics 的逐篇结果及官方指标与上一检查点一致。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-28-506660e92d13/verified.json` SHA-256 为 `1e482ef9bf4f4489ac585241b628ac0d59298b3f7eacc5f69cc2f2d367fd739d`，新增快照 `shard-17.json` 为 `449f3ce82d43cbce753588aed244008ff95d9cbffba1effd1667291520a5c0a1`。

Math 分片 **18** 新增 **15/15** 个共同有效会话，TypeScript `5d3268a` **3/15**、同批原生长上下文 **2/15**。前 **28** 篇的分片快照、逐篇判分和动作回执逐项一致。累计独立复判 **29/30** 篇、**212** 个有效配对。Math **19/20** 篇，**41/167 对 30/167**（19 胜、140 平、8 负），官方等篇 **PS 25.26% 对 17.51%**（**+7.75** 个百分点），**SR 21.05% 对 10.53%**（按未舍入分数 **+10.53** 个百分点）。Physics 的十篇官方指标沿用原回执。复核 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-29-d131dffa2f5d/verified.json` SHA-256 为 `c4799b3db12d70d7677da2556c5556fd66d8409f0a9f9b304eb6737b6b665f43`，新增快照 `shard-18.json` 为 `cb0df61ef0a6d2cbc813641ba99eb80f9693bfc8d5a011cd0c2abfcdae9e6607`。

Math 末篇（分片 **19**）新增 **5/5** 个共同有效会话，TypeScript `5d3268a` **3/5**，同批原生长上下文 **2/5**。此前 **29** 篇的分片快照、逐篇判分和原生动作审计逐项一致。冻结公开开发队列已完成，**30/30** 篇共 **217/217** 个共同有效会话，无排除。

| 子任务 | 篇数 | 两臂共同有效 | TypeScript / 原生长上下文通过 | 胜 / 平 / 负 | 官方等篇 PS（差值） | 官方 SR（差值） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Math | 20/20 | 172/172 | 44/172 对 32/172 | 21 / 142 / 9 | 27.00% 对 18.63%（+8.36 个百分点） | 20.00% 对 10.00%（+10.00 个百分点） |
| Physics | 10/10 | 45/45 | 17/45 对 15/45 | 3 / 41 / 1 | 43.19% 对 37.36%（+5.83 个百分点） | 30.00% 对 20.00%（+10.00 个百分点） |

百分点差按未舍入分数计算。最终独立复判 `ts-reasoning-completed-papers-verified.oc2AoGNH/scored-30-70dd0e65a73e/verified.json` 的 SHA-256 为 `94bb5e1d1d79a22ddf82fedafb1ffc2b0fbed3926ccd22850be30dd60570a827`，新增快照 `shard-19.json` 为 `c6884860bc70e318b671795925597b204397e29f55c15fc12017d7f6727d44ff`。结算归属 `5d3268a` 的 `qwen38-27b@2.0.1` 修复配置。

按这 **20** 个冻结分片的原始回执与 SDK 交付摘要，复核 **133** 份候选入模交付记录。各篇首次会话正文中位数为 **23** 字符。Math 后续会话正文中位数 **43,233.5** 字符，**39/78** 达到 **48,000** 字符预算的九成；该组两臂各 **7/39**，其余后续会话 TypeScript **9/39** 对原生长上下文 **7/39**。Physics 后续会话正文中位数 **27,171** 字符，**8/35** 达到九成；该组两臂各 **0/8**，其余后续会话 **10/27 对 9/27**。这是按实际交付量分组观察，样本题的原生难度和历史长度均可能不同。离线复核无新增模型调用，`ts-reasoning-delivery-diagnostic-20.audoyti3/verified.json` SHA-256 为 `6875ff2c55ce8b71f03c5726dc5d0162c9555c4cfd38daf0b72d08e8ce77856b`。

在相同 `5d3268a` 引擎上启动 **24,000** 字符的候选预算消融。按 `2027-W07`、任务和分片序号的固定摘要，从两类各十篇已复判开发论文中各选一篇，得到 Math 分片 **08**（**12** 个会话）和 Physics 分片 **20**（**3** 个会话）。两篇均从空状态运行，候选预算从 **48,000** 减半，原生长上下文仍为 **120,000** token，原生提示、工具、裁判以及共享生成限流沿用。候选与此次新跑的原生对照同批结算，已核验的 **48,000** 字符原批另列。计划 `ts-reasoning-half-budget-W07.okels4ol/plan.json` SHA-256 为 `312030a0b32d33c77f05702e562b764f234707e865b7da20c0bb1201700e0508`，`preflight.json` 为 `ce11de2b2cfe7d5aad5cd4c6fe05eef8df87251cb389ba5e525ee2a3f90dfc72`，两篇预检零模型调用。

Math 原生评分已启动。启动后核验发现原计划只在顶层比较中登记预算，实际评估清单也记录预算和相应的配置摘要。接续控制器已按实际序列化规则核对这两个字段，等待 Math 原进程退出后复判其原始回执，再启动 Physics。接续计划 `ts-reasoning-half-budget-W07-finish.r1cm588n/plan.json` SHA-256 为 `af2c1bd765a812e42acc574604b34cc1ac1469ff36d96f811e2b5165779eab74`，`preflight.json` 为 `09d83965f85dacfadab8654c50ae200de77b2bb84811550a5db06269f50d85bd`。

Math 分片 **08** 的两臂作答已全部落盘。原控制器退出于预算清单核对，接续控制器随后确认原始协议，并因旧版合并器无法识别 `--completed-papers` 退出。使用开发题单核验器 `5e047426…` 离线复判原始记录，复核原题、提示和 SDK 装配，**12/12** 个会话共同有效，零新增模型调用。候选 **4/12**，同批原生长上下文 **6/12**（0 胜、10 平、2 负），等篇 PS **33.33% 对 50.00%**（**−16.67** 个百分点），SR 均为 **0%**。同一论文原 **48,000** 字符批次为 **4/12 对 3/12**。跨批比较中，候选有 **2** 个会话判定变化，原生对照有 **3** 个会话变化。这一篇的结果不足以支持降低默认预算。

原始作答 `ts-reasoning-half-budget-W07.okels4ol/paper-08/reasoning.json` 的 SHA-256 为 `bf41bd6c3fb76f2b790f40b3de29db99f21a307317ffc55d43c590da79dc0dbf`。独立复判 `ts-reasoning-half-budget-math-regrade.WLwKBYaj/verified.json` 为 `4cff32bc50ec8e13f5bd7b48ac0a0b8cddd273906ee53750ad1bcf59a80ece85`，同目录 `summary.json` 为 `db435e0e244163a07cb03455ca6b0505d1fa8af3e01500001d2ad5e4141b85b1`。

Physics 半预算试验沿用原计划的分片 **20**、**3** 个会话及相同限流。来源窗口原控制器退出后启动评分，经相同的开发题单核验器独立复判，**3/3** 个会话共同有效。候选与同批原生长上下文均为 **3/3**，PS、SR 均为 **100%**（0 胜、3 平、0 负）。同篇原 **48,000** 字符批次两臂各 **3/3**。接续计划 `ts-reasoning-half-budget-physics-continuation.O5dLrOFD/plan.json` 的 SHA-256 为 `c9658ede81c8f3994cda3e3fe2e628c218e14ec472ecd75d1deb91563ba684d6`，原始作答 `paper-20/reasoning.json` 为 `bd7a8b6dee394db523db12cf1586206307faa2f6cfde628fa152d338933ced25`，复判 `paper-20/verified.json` 为 `e5f0a23acb3b158b6b39df3e2cc58b237f2136cedfb087f1e9e8fe89a29229aa`，总核验 `verified.json` 为 `732c6ad534458654e13fbf859be818cb1740e8af3d5bfd116f1a5bb52703e91d`。

逐字重建了这 **133** 份已复判的候选入模正文，并逐条核验来源版本在各会话当时已经写入。**363/363** 条已交付证据为完整原文。Math 的 **78** 道后续题有 **47** 道交付了单条超过 **24,000** 字符的来源，最大单条的入模字符占比中位数为 **83.26%**；Physics 分别为 **4/35** 与 **68.85%**。预算消融选中的 Math 分片 **08** 有 **9/12** 个会话交付过单条超过新预算的来源，Physics 分片 **20** 的原 **3** 份正文都可放入新预算。重建回执 `ts-reasoning-delivery-rebuilt-20.th2oh2vy/verified.json` 的 SHA-256 为 `edc1085ec10df9aed1f75f254d1c8f39b900e5995ddeceac0dbbd70ccadfd3bf`。

用冻结版 TypeScript 词法窗口复放这 **133** 份已交付来源。对每条超过 **24,000** 字符的全文保留一个查询相关的连续原文窗口。Math **47/47** 条与 Physics **4/4** 条长来源均有窗口，**363** 个已交付来源引用全部保留。正文改变的会话中，入模字符中位数从 **45,280** 降至 **30,603**（Math），从 **42,847** 降至 **24,024**（Physics）。这是对实际已交付来源做的过滤回放，未重新召回、组装或评分。复核 `ts-reasoning-source-window-replay-20.sdne7hp8/verified.json` 为 `6b5fc295d16fc894b6ac1cfe066dbb9bbbba84833fbd7a9f6bda22e91d89dc72`，模型调用数为 **0**。

词法窗口定位器对可安全滚动计数的文本复用相邻窗口的查询词统计。其余字符折叠及权重继续使用逐窗口评分。24 在同一 Node 24、冻结引擎和 **133** 份交付上比较，仅回移植定位器改动，所有来源引用、定位区间及交付字符数逐项一致。两次单轮回放的窗口处理累计耗时由 **127.74 秒降至 15.35 秒**，约 **8.3 倍**。这项计时覆盖窗口处理及区间核验。等价复核 `ts-reasoning-term-window-equivalence-20.gg4ki6ub/verified.json` SHA-256 为 `8aeff5444db6564a3a94cff46fdd4069430ec3e698b1aae1f213b168f0a1b024`。本地 TypeScript **71** 项、Python／跨语言 **451** 项及 **80** 个子测试通过。

在完整 TypeScript SDK 上，用相同 SQLite 归档、原始问题及逐次可见来源允许列表复现这两篇论文的 **15/15** 份原入模正文。保持 **48,000** 字符总预算，仅在召回组装前为过长原文选一处最多 **24,000** 字符的词法窗口，随后重新执行正常组装。Math 的 **10/12** 份正文改变，原 **32** 条来源引用均保留，并新交付 **10** 条来源，正文字符中位数 **43,086→47,320**。Physics 的 **3/3** 份正文逐字一致。逐段验证原文区间、权限收窄和预算。整个回放零生成调用，`ts-reasoning-native-source-window-replay.3m0d8g9q/verified.json` 的 SHA-256 为 `b35f8d9718711be9b188c387d6b9379025600ab7ae95c32704edf40570df1d74`，选配文本摘要为 `20951528a7db39bb091713d9b06cf93e4dc8ab2ae0b5de4b11bf47c31e90efc9`。

在相同两篇论文本次原生对照中保留 **48,000** 字符总预算及同一原生提示、工具、评分器和共享限流，候选启用上述长来源窗口。隔离工作树的实际运行提交为 `75a659f`，由冻结 `5d3268a` 回移植已验证的词法窗口优化。两篇已通过题单预检。原半预算批次退出后，控制器已开始 Math 分片 **08** 的原生评分。计划 `ts-reasoning-native-source-window-W07.rr69nkmq/plan.json` SHA-256 为 `a580381e6d6c941d6d944efabae090b600140be780adde06be02b8fd03e75120`，`preflight.json` 为 `63d1eb7e5508981320f7f38c8f525463bcf523935fb93997edb62beaa7f44643`。

来源窗口试验的 Math 分片 **08** 完成 **12** 个会话的两臂作答。原控制器调用的旧合并器因无法识别 `--completed-papers` 退出，Physics 尚未开始评分。后续用核验器 `5e047426…` 离线复判，确认原始作答、题单和窗口版 SDK 装配，零新增模型调用。**12/12** 个会话共同有效，来源窗口候选 **1/12**，同批原生长上下文 **3/12**，PS **8.33% 对 25.00%**（**−16.67** 个百分点），SR 均为 **0%**。同一论文原 **48,000** 字符批次为 **4/12 对 3/12**。跨批次看，原生长上下文逐会话判定一致，候选 **1** 个会话改善、**4** 个退步。该结果覆盖一篇公开开发论文，默认设置沿用原配置。

原始作答 `ts-reasoning-native-source-window-W07.rr69nkmq/paper-08/reasoning.json` 的 SHA-256 为 `f2eda0523db63be9b27425414468e1f5b3574129f6386d8775b2af0dc2b5a879`，原审计失败日志 `audit.log` 为 `039ad013022148b312649c031475cdf4c77e520c0370509a77426ebb83acab2c`。独立复判 `ts-reasoning-source-window-math-regrade.EwXovZZC/verified.json` 为 `86971b2ef42ad8df8cc08364f4480fc26bddefecda72f868b90c347e35cc15ac`，同目录 `summary.json` 为 `99a8791b0cfef8637f218169ddc425d51abeb93f1f5d5ecebb7953ff4d5bf9b9`。

Physics 分片 **20** 的来源窗口接续已通过零模型调用预检，沿用原计划的 **3** 个会话、运行提交、配置和共享限流，待同篇半预算试验退出后启动。接续计划 `ts-reasoning-source-window-physics-continuation.x8YCK758/plan.json` 的 SHA-256 为 `2d4c559a76cadd73218adafc4689d77e088d15769d262352f917c3e0a24860fb`。

Physics 分片 **20** 已用冻结原生评分器复判，**3/3** 个会话共同有效，TypeScript 窗口配置与同批原生长上下文各 **3/3**（0 胜、3 平、0 负），PS 与 SR 均为 **100%**。同篇原配置和半预算配置与各自同批原生长上下文也均为 **3/3**。原目录的 `paper-20/reasoning.json` SHA-256 为 `ec6aabe6acc131c24812fb20dc0d6b684d4c1209f7b30432e7c9f6f76d458b78`，`paper-20/verified.json` 为 `85c2ca3fe5cd062ef374b35edc98e1acd5412228579affba69fa9b0ff557bb68`。两篇窗口试验汇总 `verified.json` 为 `0ee8b85163cf5367fc0fe7980044af155038e7352198781ebfd089a45fb37b90`，其中 Math 复判原件摘要一致。

### TypeScript Shopping 组 72 候选恢复

当前冻结 `950d17e` 批次的 **20** 组候选已保存原始回执，完整有效组为 **0/20**。组 72 的候选臂在第三步遇到原生购物环境连接故障，后续三步均没有交互。原生 MAGE 已完整执行该组并核对 **240** 份网关响应。候选臂按原冻结配置独立补跑，保留有效的原生长上下文臂，之后对双方实际成交执行官方共同评分。

`ts-shopping-mage-qwen201-950d17e-guc_9y2j/shopping.json` 的 SHA-256 为 `fbc45d3868b16ec24c7a1ac67fd87ed2f1133e086dc9599069bc44aaddf1acdb`，同目录的 `mage-072/native-audit.json` 为 `dd3c8b90917284ecacb1025835afb678f50d79fb8d23806dead0f13aa0370dc9`。候选补跑已完成并保留原来有效的长上下文臂。共用原生评分器对 TypeScript 与 MAGE 分别记录的成交结果评分，**6/6** 步共同有效。TypeScript **PS 38.33%**，MAGE **44.44%**，相差 **−6.11** 个百分点，逐步 **3 胜、1 平、2 负**。两侧 **SR 均为 0%**。独立进程使用原始成交与已记录的属性判断复算 **12** 项官方奖励，无新增模型调用。

候选补跑目录 `ts-shopping-candidate-group72-recovery.1macVLkQ` 的 `shopping.json` SHA-256 为 `25174edfef07cf0d1fe31d3df0bf8e05d7a82b165194669b60d5761139add3e8`，`paired-official.json` 为 `ad2c4f4e1050063b4989f61e4e74676fb75c6fb60be239782b7634014fe7e3d3`。独立复核 `ts-shopping-group72-offline-replay.xZrBhZZ5/verified.json` 为 `efed1064a53932fa35fa486069c99a8a071e4b9818dab15631c7bb67e9d61e25`。其余候选组由 `ts-shopping-candidate-frozen-resume.KqmcnJXR` 从已有回执继续，在原生 MAGE 各组落盘后按同一评分器逐组复评。

组 **21** 现有 **6/6** 步共同有效。TypeScript 与原生 MAGE 的 **PS 为 31.67% 对 16.67%**，相差 **+15.00** 个百分点（3 胜、2 平、1 负），两侧 **SR 均为 0%**。独立复核校验了 MAGE 的 **233** 条网关响应，并从成交和已保存的属性判断复算 **12** 项原生奖励。前两组的等权 PS 为 **35.00% 对 30.56%**，逐步 **6 胜、3 平、3 负**，覆盖冻结开发池 **2/20** 组。

组 21 的原始评分 `ts-shopping-candidate-frozen-resume.KqmcnJXR/pair-021/paired-official.json` SHA-256 为 `7de6ea660ff51fbf4cc549a84409cd1efa49f974bb756caeeb53b1d428f69eaf`。`ts-shopping-group21-offline-replay.Z9Xo0ZwZ/verified.json` 为 `97fec4bbd2db463e1aedde93930b99ca1fef44040bd8cb10537a19db50ede103`。

Shopping 评估入口在执行下一臂前和提交整组检查点后确认原生商品服务进程仍在运行。服务退出时记录退出状态，结束当前批次并保留已落盘的检查点，补跑时继续沿用已有完整有效臂。

续跑批次的候选进程在组 **133** 后因商品服务拒绝连接而退出。另起目录 `ts-shopping-candidate-store-recovered.NXn05tkz`，以该进程的终止回执继续相同冻结题单。恢复前逐项核对原调度协议及组 **72、21** 的有效臂。原生 MAGE 沿其既有队列执行。新商品服务已启动，只有确认再次失联时才从最近检查点重启，每次新增有效整组前最多重启一次。恢复计划 `recovery-plan.json` 的 SHA-256 为 `bb1847fae758bd8db166522a3020fb464c370a6555161f23ed2d95f6ce206552`。

原生 MAGE 的组 **133** 在第 **5** 个子任务访问商店时连接被拒绝。组 **60** 的监听地址在写出冻结运行契约约 **97.4** 秒后落盘，原启动器在 **90** 秒的就绪等待窗口附近报失败，尚未调用模型。启动器 `300bc01` 将商店就绪等待延长到 **180** 秒，单独记录就绪耗时、回收前的进程状态和最终退出码。原生提示、动作上限、网关参数、商品资产和判分入口沿用冻结版本。

24 的恢复编排已固定 TypeScript `950d17e` 候选回执，核对两组有效轨迹的文件摘要。**133、60** 两组的 MAGE 预检契约均与原件一致。新队列等待原 MAGE 进程结束后按原顺序重跑两个对照，并将候选快照与新轨迹送入原生评分器和独立复判。补跑 `ts-shopping-mage-failed-controls-recovery.dGoOApnL/plan.json` 的 SHA-256 为 `8b66f2f864d544e155422571780567bfe6889883c4d39e1a42a6487e472b1675`。已有 **2/20** 组的配对成绩继续沿用原回执。

第 **6** 组的 TypeScript 长上下文臂六步完整，记忆候选臂在第六步失去原生商店连接。原生 MAGE 也在此组失去连接，留下两份子任务轨迹、**79** 条生成响应和空成交回执。候选进程已退出，原 MAGE 队列继续处理第 **148** 组。第 6 组的 MAGE 失败日志 `mage-006.log` 的 SHA-256 为 `e60795e3d8514bddc1681207dba48e5673e41056ebc390a7a1a9f93880029acf`。

候选从终止快照 `7fee236f9ef40658ab715b6a7b5e9fdb20297c437a8423020ed6877804d3312e` 继续冻结的 20 组序列，逐臂保留 **9** 份有效轨迹，包括第 6 组的长上下文。启动器额外记录商店进程在清理前的退出状态，便于定位失联。已核对候选协议、原商品资源与共享模型限流，原 MAGE 队列及组 **133、60** 的对照补跑继续按既有调度运行。新候选调度 `ts-shopping-candidate-store-continuation.KwpLqX6W/recovery-plan.json` 的 SHA-256 为 `35d8f2b3b520f4d655af52cfb95ab554d0a7ac91e4585c6f9f67b4cdfd21369c`。

组 **6** 的 MAGE 补跑已用 `300bc01` 通过原契约预检。调度等候该组有效候选轨迹，以及原 MAGE 队列和组 133、60 的补跑释放商品服务资源。配对后沿用共同判分器与独立逐步复算。调度 `ts-shopping-mage-group006-recovery.Xe2RdiGV/intent.json` 的 SHA-256 为 `17a5a95cc71aa55b59c1d07004aa5a0f8d161d76bf2d789fc9911da1ac6acd15`，预检契约与原件的 SHA-256 均为 `f053a6246e553da1c1029f65eae41c7348fb8baeccfca9f97c0924e540763360`。

近期三次候选续跑都在原生商品服务先于候选退出后中止。回收前实测退出状态依次为 `-9`、`143`、`143`。退出原因未确认。最后一次检查点现有 **7/20** 个完整候选组和 **15** 份有效臂，其中组 **17** 已保留有效的记忆候选臂。新调度在 24 启动，等待原 MAGE 队列和既有两条补跑队列释放商品服务后，从同一检查点继续。冻结题序、候选协议、原生提示、共享限流和有效臂逐项绑定。两组已独立复判的原生 MAGE 配对成绩保持可查。

新调度 `ts-shopping-candidate-after-mage.nDL7W0LD/plan.json` 的 SHA-256 为 `b5118ac4f864688462e4c23d6554981cbbc2d054782614a2068ef35e04e62142`，起始候选检查点为 `cab197db5062b4d544c79ed5afe1e9e20cdcb405883dcf39a0cccd15983717ef`。调度已完成校验，进入等待 MAGE 商品服务回收的阶段。


#### 组 85 原生对照预取

串行候选补跑再次在原生商店进程收到 `SIGKILL` 后退出，进程清理前记录退出 **−9**。候选协议和组顺序一致，仍保留 **7/20** 个完整组。终止回执 `ts-shopping-candidate-after-mage.nDL7W0LD/shopping.json` SHA-256 为 `9dc2ca1718c3bfeb0ada8cb8c730f26df21ec16c74e9479884b32f7e5b51ccbe`。组 **85** 的上一补跑在候选退出后结束，未得到新增原生 MAGE 作答。

新的组 **85** 原生 MAGE 控制器已按原生契约、冻结商品资产、题单及共享限流通过预检，新增模型调用 **0**。在前一批商店退出后已进入原生采集，候选恢复后按冻结评分器共同复判。计划 `ts-shopping-mage85-native-prefetch.BYzxfqgr/plan.json` SHA-256 为 `ed735475409874f92c27f597ee42b7639ca33a74255d11d3613d62fdacf7891a`，其原生预检契约与原件同为 `181beac862dc784dbb9e9c4a22841ec26c6a3a3f556716a8529fd02c31eb64bc`。

组 **85** 的候选也已按最后一个终止快照完成零模型调用预检。新调度只补跑该组的 BestMemory 臂，保留其他组和本组长上下文的现有回执。它等待正运行的组 **85** MAGE 对照退出，再以独立回环商品服务从空状态执行冻结六步。继续使用原生提示、资产、模型、共享限流及正式评分入口。计划 `ts-shopping-frozen-group085-candidate-isolated.vwwJLWdf/plan.json` SHA-256 为 `da0f223cfbec67903f02c2e41a5719f56feea57ca57ddec44ee790159e78feec`，运行入口 `run-one-candidate.py` 为 `ca8d5702e98d8cf8dc36e65b6124f1cb5c58e293f0e5c092cb9651cb4927e439`。

隔离原生 MAGE 已正常退出，归档组 **85** 的全部 **6** 步轨迹、成交价格账本和 **256** 份经核验的网关响应。实际原生运行契约与冻结预检逐字一致，候选回执由既有隔离队列补齐后共同复判。对照 `ts-shopping-mage85-native-prefetch.BYzxfqgr/mage-085/native-audit.json` SHA-256 为 `58ab25a4963531bf68610265526e85044ec58ece59508f433fd37190651d84f7`，同目录 `native-run/checkout-prices.jsonl` 为 `d7df537a72b0a7e5ec4f5225c1e3e1c2e3f9bfaf9d53ca8e17f0dd0006046158`。

#### 2.0.2 统一预设的 Math 和 Physics 共享模型复验

原生推理评估器 `8233b97` 增加 `--shared-auxiliary`，读取 `--embedding-dir` 下的冻结服务清单，并记录候选实际向量和重排收件。独立合并器校验服务清单、SDK 交付追踪及实际收件的摘要与身份。评估机 **177** 项评估契约测试通过。

新配对覆盖原冻结公开开发题单的 Math **20 篇／172** 个会话及 Physics **10 篇／45** 个会话，每类按原题序推进。从空状态运行 `qwen38-27b@2.0.2` 与同批原生长上下文。候选使用 **48,000** 字符和 **160** 条证据的统一预算，控制组仍按原生 **120,000** token 预算运行。沿用原生提示、工具、裁判与共享生成限流。实际装配 SHA-256 为 `5ad9e7a532b4ee6369e621067672ee703c41832aaa0a36d1754aa511f1bfe529`，与统一预设冻结清单一致。预检核验 **1** 次嵌入和 **1** 次重排，生成调用为 **0**。

`ts-reasoning-qwen202-shared-native.CVyBMu5o/plan.json` 的 SHA-256 为 `5501c7c77ec158a0aff297c1009dd28992dfbdff053770cee4ae4987f0a4b103`，同目录 `preflight.json` 为 `15cfa6ea2776797f08a1ec6b592335d2a94d7f3c164181908d62583646a18cab`。首篇 Math 的原生评分进程已启动，实际协议与预检及原生配置一致。最终留出保持封存。

首个双任务检查点已独立复判 **2/30** 篇、**13/217** 个会话，**13/13** 个会话共同有效。Math 分片 **06** 的 TypeScript `1437923` **2/10**，同批原生长上下文 **0/10**，官方 PS **20.00% 对 0.00%**（**+20.00** 个百分点），两侧 SR 均为 **0.00%**。Physics 分片 **20** 两臂均为 **3/3**，官方 PS、SR 均为 **100.00%**。独立评分回执 `ts-reasoning-qwen202-shared-native.CVyBMu5o/verified-02.json` SHA-256 为 `05ffd12b168ed5cc0fd863fc5db17f3635950aae9542bc6b1ef19961eadb8794`。

累计 **5/30** 篇、**32/217** 个会话已完成独立复判，**32/32** 个会话共同有效，前两篇原生结果逐项一致。Math **3/20** 篇，候选 **6/24**，同批原生长上下文 **1/24**，等篇 PS **25.71% 对 4.76%**（**+20.95** 个百分点），SR 均为 **0.00%**。Physics **2/10** 篇，候选 **8/8**，同批原生长上下文 **7/8**，等篇 PS **100.00% 对 90.00%**（**+10.00** 个百分点），SR **100.00% 对 50.00%**（**+50.00** 个百分点）。`ts-reasoning-qwen202-shared-native.CVyBMu5o/verified-05.json` SHA-256 为 `f442bd5cfbe82bc7143d2af8dcccd6f78b2fbbcff7e87df6787548f9912183ac`。

新增 Physics 分片 **22**，**4/4** 个会话共同有效，两臂各 **1/4**，逐题同分。累计 **6/30** 篇、**36/217** 个共同有效会话。Math **3/20** 篇，仍为 TypeScript **6/24** 对同批原生长上下文 **1/24**（5 胜、19 平、0 负），等篇 PS **25.71% 对 4.76%**（**+20.95** 个百分点），SR 均为 **0.00%**。Physics **3/10** 篇，TypeScript **9/12** 对同批原生长上下文 **8/12**（1 胜、11 平、0 负），等篇 PS **75.00% 对 68.33%**（**+6.67** 个百分点），SR **66.67% 对 33.33%**（**+33.33** 个百分点）。核对前五篇原始分片摘要、逐篇判分和两臂原生动作，均与上一快照一致。独立复判新增模型调用 **0**。回执 `ts-reasoning-qwen202-offline-checkpoint.8b4ce4W7/verified.json` SHA-256 为 `0c27cec50a2c1a73bd39d325b92864fe63a863914f8469184eaa572f180048fd`，同目录 `independent.json` 为 `05cf39cb8059804362367e75ce87263226efec366545362554619ba8e4bd5961`。

累计 **9/30** 篇、**58/217** 个会话已独立复判，**58/58** 个会话共同有效。新增 Math 分片 **03、04** 的候选和同批原生长上下文分别为 **1 对 3**、**0 对 1**，新增 Physics 分片 **23** 两侧均为 **1/2**。前 **6** 篇的原始分片摘要、逐篇判分及两侧动作核验逐项一致。

| 子任务 | 篇数 | 共同有效 / 计划 | TypeScript `1437923` | 同批原生长上下文 | 等篇 PS | SR | 会话胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | --- | --- | ---: |
| Math | 5/20 | 44/172 | 7/44 | 5/44 | 16.97% 对 10.33%（+6.64 个百分点） | 0.00% 对 0.00% | 5 / 36 / 3 |
| Physics | 4/10 | 14/45 | 10/14 | 9/14 | 68.75% 对 63.75%（+5.00 个百分点） | 50.00% 对 25.00%（+25.00 个百分点） | 1 / 13 / 0 |

独立复判新增模型调用 **0**。目录 `ts-reasoning-qwen202-prefix9.XhvTPuxY` 的 `verified.json` SHA-256 为 `4e36606c0f3642ba6e8e9ea0bb63bc8cb17dfa80f7afda188a9cf6079f3401c9`，同目录 `independent.json` 为 `5684b3cc061db66c25a51570a174e741d46cc2777d69923fa45a95b942902cdc`。

新增 Physics 分片 **24** 的 **4/4** 个会话共同有效，两臂均为 **2/4**，逐题同分。累计独立复判 **10/30** 篇、**62/217** 个共同有效会话。前九篇的原始分片摘要、逐篇判分、冻结协议及两侧动作核验均一致。

| 子任务 | 篇数 | 共同有效 / 计划 | TypeScript `1437923` | 同批原生长上下文 | 等篇 PS | SR | 会话胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | --- | --- | ---: |
| Math | 5/20 | 44/172 | 7/44 | 5/44 | 16.97% 对 10.33%（+6.64 个百分点） | 0.00% 对 0.00% | 5 / 36 / 3 |
| Physics | 5/10 | 18/45 | 12/18 | 11/18 | 65.00% 对 61.00%（+4.00 个百分点） | 40.00% 对 20.00%（+20.00 个百分点） | 1 / 17 / 0 |

`ts-reasoning-qwen202-shared-native.CVyBMu5o/verified-10.json` 的 SHA-256 为 `d4cb07c1cc1da6d19850bdb3a35dd8f17a14378047b97c096f7722b27806aac2`。分片 **24** 原始回执为 `e5821bbc94b0bd436eb338d56c630d498f4b30dd64e60cfb01b3615c430d7208`。

第十一篇为 Math 分片 **05**（论文 **17**），候选报 `HTTPError`，原生长上下文已判分 **0/8**，共同有效 **0/8**。前十篇的冻结协议、原始分片摘要、逐篇判分和原生动作逐项一致，Math 与 Physics 的共同有效分数沿用上表。累计 **11/30** 篇已复判，其中 **10** 篇、**62/217** 个会话共同有效。`ts-reasoning-qwen202-prefix11.5YB8UEue/verified.json` 的 SHA-256 为 `623ebbf452e81af05ee623e468d8e1c0b9ee66da206e8ed2cb58c46722abed33`，同目录 `independent.json` 为 `0c5ef502c26b3284692178f8fa56d795d33f26da1a2c16b5de7966945a3f4b6f`。

原协议的分片 **05** 候选隔离恢复已启动，并落盘首个候选会话判分。预检逐字保留原生长上下文已核验的 **8** 项判分及候选 **8** 份动作。原生执行器仅在实际提示摘要与归档逐条相同时复用先前动作，沿用原共享限流。`ts-reasoning-qwen202-paper05-recovery.rkqVcEWD/plan.json` SHA-256 为 `c20ed8fe7088634d3b1853bb6e945448ab4ee1e4b78ebf8c97e3c847c7bea3b6`。隔离恢复的完整计分另行结算。

分片 **05** 的隔离恢复已完成。候选复用 **8** 份原生提示逐字匹配的动作，长上下文沿用原批经核验判分。**8/8** 会话共同有效，两侧各 **0/8**。单篇回执 `ts-reasoning-qwen202-paper05-recovery.rkqVcEWD/verified.json` SHA-256 为 `43027a63f8eef5c02086afd6912782607ae79d1d29d85ed76406761ee1e1831d`。

计入该隔离恢复后，逐篇复判前 **11/30** 篇，合计 **70/217** 个共同有效会话。前十篇的原始分片、两臂动作和逐会话判分逐项一致。Math 的 **6/20** 篇中，候选 **7/52**、同环境原生长上下文 **5/52**（5 胜、44 平、3 负），等篇 PS 为 **14.14% 对 8.61%**（**+5.53** 个百分点），SR 均为 **0.00%**。Physics 的 **5/10** 篇及各指标沿用上表。合并复判新增模型调用为 **0**。`ts-reasoning-qwen202-prefix11-recovery-combined.k9EowO0D/verified.json` SHA-256 为 `98788b28e1aa5d8146373d3e1702ef377e06e80f3a086748a21f6e0dcf07ff72`，同目录 `independent.json` 为 `0b0b5bfca7fe3146ce63d0476bcd29ae4bc9a2eaa6ab6d0d7434f7bdf3bf39a1`。

第十二篇为 Physics 分片 **25**（`phys:2`）。候选八个会话均完成，原生判分通过 **3/8**。原生长上下文已收录一个可验证动作，随后等待共享生成准入超时，最终无可判分会话，共同有效 **0/8**。原分片回执 SHA-256 为 `ab789faa60e967baa090f6787d0da3321be672ba74d2de1c81415a27537f1539`。累计独立复判 **12/30** 篇，其中 **11** 篇、**70/217** 个会话共同有效。前十一篇的分片、两侧动作及逐会话判分一致。Math **6/20** 篇共同有效，Physics **6/10** 篇已复判、**5** 篇共同有效，两项配对分数沿用前次。离线复算新增模型调用 **0**，`ts-reasoning-qwen202-prefix12-recovery-combined-v3.DJXnoNBo/verified.json` SHA-256 为 `4c11cd747f2e682f9d886e8caa081e1856ca4654047714d8f4c0393d5881e36a`。

分片 **25** 已启动同协议原生长上下文侧补跑。原生首个已验证动作在请求匹配后复用，候选八个会话沿用原作答与动作收件。冻结题单、模型、原生提示、判分和共享准入继续按原批次核验。隔离目录 `ts-reasoning-qwen202-paper25-native-control-recovery.kGem8g7R/plan.json` SHA-256 为 `5e15e48491e79e80afbfe50492f5208c246b57577fb80bc5645d342eb87d5e17`。

分片 **25** 补跑已独立复判，**8/8** 个会话共同有效。候选和原生长上下文各 **3/8**，逐会话同分。两侧等篇 **PS 37.50%**、**SR 0.00%**。核对原生对照首个已存动作的复用、候选原动作和作答摘要，以及此前 **12** 份分片快照和原冻结协议。合计 **12/30** 篇、**78/217** 个共同有效会话。Physics **6/10** 篇，候选 **15/26**、原生长上下文 **14/26**（1 胜、25 平、0 负），官方等篇 **PS 60.42% 对 57.08%**（按未舍入分数 **+3.33** 个百分点）、**SR 33.33% 对 16.67%**（**+16.67** 个百分点）。Math 仍为 **6/20** 篇、**7/52 对 5/52**，合并复核新增模型调用 **0**。单篇 `ts-reasoning-qwen202-paper25-native-control-recovery.kGem8g7R/verified.json` SHA-256 为 `4f1b8aaf296ca5f8fa414fbc3c345ae22674e4f8d9aad21aea8ff16dbdf734a9`，合并 `ts-reasoning-qwen202-paper25-combined-audit.ruHgC7nF/verified.json` 为 `601259a0f8a9779187ab467f468d729a35b06c8bb01a85b07d420db792f3a60e`.

同一 MemoryArena Math 与 Physics 批次已独立复判 **13/30** 篇，前 **12** 篇的原始判分和动作核验一致，沿用两次同协议隔离恢复。新增 Math 分片 **06** 有 **12** 个会话，候选通过 **3/12**，原生长上下文没有可判分会话，新增 **0/12** 对共同有效。合计仍有 **12** 篇、**78/217** 个会话共同有效。Math **7/20** 篇已复判、**6** 篇共同有效，TypeScript **7/52**、原生长上下文 **5/52**，等篇 PS **14.14% 对 8.61%**、SR 均为 **0.00%**。Physics **6/10** 篇的 **26** 对有效会话及判分一致。复判新增模型调用 **0**。回执 `ts-reasoning-qwen202-prefix13-recovered.qe2JbmSX/verified.json` SHA-256 为 `91f43c4443c0d8a5cc124eb36951f7650c20b53925751a1947a88f62ad41a4f7`，同目录 `independent.json` 为 `803d6031776eb2cef9842e1640f13ed64d29a1fb25f8688b1dd6f00f8df0c420`。

原批次的最后两个已关闭分片也已独立复判。Physics 分片 **26** 的 **3/3** 个会话共同有效，TypeScript **3/3**、同批原生长上下文 **2/3**。Math 分片 **07** 的 **5/5** 个会话共同有效，两侧各 **4/5**。此前 **13** 篇的分数与动作收件逐项一致。累计 **15/30** 篇已复判，**14** 篇、**86/217** 个会话共同有效。Math **8/20** 篇已复判，**7** 篇、**57** 个会话共同有效，双方 **11/57 对 9/57**。等篇 **PS 23.55% 对 18.81%**（**+4.74** 个百分点），**SR 0.00% 对 14.29%**（**−14.29** 个百分点）。Physics **7/10** 篇、**29** 个会话共同有效，双方 **18/29 对 16/29**，等篇 **PS 66.07% 对 58.45%**（**+7.62** 个百分点），**SR 42.86% 对 28.57%**（**+14.29** 个百分点）。离线复判无新增模型调用。目录 `ts-reasoning-qwen202-prefix15-recovered.PnrBXv51/verified.json` SHA-256 为 `23667fc1d18b62f1e2cd1ca2b31b4588589c6c418636ee123dc5ca061dd877fd`，`independent.json` 为 `30e42426b7ff6947745cfe2efb35ac0dd3fa3ee3c7b7980ce73df74a19038e48`。

Math 分片 **06** 的 **12** 条原生长上下文动作均已落盘，原判分因共享生成准入超时中断。首次隔离恢复在启动已有有效候选收件的 SDK 服务时，同样遇到辅助目录 `ConnectError`，没有增加原生尝试。随后用隔离启动器在校验候选原动作和评分收件后跳过该候选服务的监听，仅续跑原生长上下文侧。冻结评估器、动作重放、原生提示、模型、判分和共享准入沿用原批次。续跑目录 `ts-reasoning-qwen202-paper06-native-only-recovery.8yEFTPlY/plan.json` 的 SHA-256 为 `e6ca56bc05c73d517eaf2f12ebf43229878f44b44ca57fc83d3bde526fd2a3e0`。

原控制器在进入 Physics 分片 **27** 时因辅助目录无法连接退出，该分片保留空进度原件。其余 **15** 篇已按原顺序排入隔离续跑。续跑计划锁定前 **15** 篇的回执、原题单、候选冻结装配和原生协议，控制器等待原辅助服务验证通过。目录 `ts-reasoning-qwen202-remaining15.AwYXX7Sp/plan.json` 的 SHA-256 为 `f2de8845083394d5319489df047f1e5b4f0bc26ed65c9d31d14be5f658408768`。

Math 分片 **06** 的原生长上下文续跑已复判 **12/12** 个共同有效会话。**12** 个原生动作均在原提示摘要匹配后复用，候选原作答、动作及评分收件逐项一致。候选 **3/12** 对同批原生长上下文 **5/12**，该篇等篇 **PS 25.00% 对 41.67%**，**SR 100.00% 对 0.00%**。单篇 `ts-reasoning-qwen202-paper06-native-only-recovery.8yEFTPlY/verified.json` 的 SHA-256 为 `213f0a6801d27e4a81465182f43981d7b9ae64fa164e1b66e3f04323ba87f5dd`。合并复核确认其他 **14** 篇的原评分与动作收件一致，累计 **15/30** 篇、**98/217** 个会话共同有效。Math **8/20** 篇、**69** 个会话，双方各 **14/69**（7 胜、55 平、7 负），等篇 **PS 23.73% 对 21.66%**，差 **+2.07** 个百分点，**SR 均为 12.50%**。Physics 继续沿用 **29** 个有效会话及原评分。合并复核新增模型调用 **0**。目录 `ts-reasoning-qwen202-prefix15-math06.SrkmiHCj/verified.json` 的 SHA-256 为 `dfd4320f478c1c8a83b5ee8b4ed2fac75a909f70cbe08f70af775b686234d2af`，`independent.json` 为 `693b38b406f01781c56fd99b9231855fa0d90c463ae088bed2a9db986b144a88`。

正式评估入口把 SDK 服务启动推迟到需要实际运行该臂时。继续使用原生逐会话日志和动作摘要校验原收件，既有服务在同轮各篇间复用。评估机从隔离副本复放 Math 分片 **07**，两臂各 **5** 个会话的原生判分、动作和候选辅助收件逐项一致。实际启动一个原生环境监听，SDK 监听与模型调用均为 **0**。回执 `ts-reasoning-lazy-sdk-offline-replay.2ZLVlbiZ/verified.json` 的 SHA-256 为 `49a1aa73eb46f7f61672547ea3e10d12f75313dd94ac44ff0fdd9056f6832948`。离线协议回归 **311** 项、**54** 个子测试通过。

独立合并控制器已用恢复后的第 **06** 分片作基线，复判前 **15** 篇，评分回执与已确认的 **98** 个共同有效会话逐项一致。控制器继续读取原冻结续跑的已关闭分片，在累计 **20、25、30** 篇时用官方合并器复判，并校验此前的动作与判分收件。如果续跑提前结束，也会留存最后一个已关闭前缀。基线目录 `ts-reasoning-qwen202-corrected-rollup.4qWKREed/papers-15/independent.json` 的 SHA-256 为 `a31484ac9cfb5480d805c7c5331b07f4a0988bbea3243b034043ed6c55ef14b2`，同目录 `verified.json` 为 `dfd4320f478c1c8a83b5ee8b4ed2fac75a909f70cbe08f70af775b686234d2af`。

#### 冻结组 1 候选恢复

Shopping 开发题序第 **17** 个位置为组 **1**。原生 MAGE 的六步轨迹、真实成交价和网关收件已完整落盘。原冻结候选和长上下文在既有检查点中均无有效整组回执。接续进程沿用 TypeScript `950d17e` 的原装配、原生提示、工具和共享限流，在独立回环商店只补跑组 **1** 的候选臂，再以同一冻结官方评分器复算两侧购买步骤。原进程继续运行。已核对原冻结调度、候选检查点和原生 MAGE 原件。

`ts-shopping-frozen-group001-candidate.HiUZ564Y` 的 `plan.json` SHA-256 为 `72f2f8cc681c68ad389dc2a1042ce3438a6baaf1a8dc514ec8968de31077841c`，组内候选入口 `run-one-candidate.py` 为 `b9845c5698bcbd778d0732f4a49161f1b9bd4ea242f150a835b85fe211f13156`。原 MAGE 的 `mage-001/native-audit.json` 为 `4ea4e72bcdf59869540ee5f686d8f7564cb6570d70217bee7cd7e7a0099a3727`。

组 **1** 已完成独立复判，**6/6** 步共同有效。TypeScript `950d17e` 的 PS 为 **41.67%**，同环境原生 MAGE 为 **0.00%**，两侧 SR 均为 **0%**。离线复核 **12** 项原生奖励和 **252** 份原生 MAGE 网关响应，逐步 **5 胜、1 平、0 负**。目录 `ts-shopping-frozen-group001-candidate.HiUZ564Y/pair-001` 的 `verified.json` SHA-256 为 `e7fd44cb7d5368be16d14b001dda450ba88dd88c7c7d8dd711885f130a53b1eb`，`paired-official.json` 为 `b76f1c12fc4cd8b80d0892139a3ff5923573174998e004c5856c41fd14565cec`。

按共同官方评分器对已验证的组 **72、21、1** 复算。三组的冻结协议、候选装配与评分环境摘要一致，已覆盖 **3/20** 组、**18/18** 步。等组 PS 为 **37.22% 对原生 MAGE 20.37%**（**+16.85** 个百分点），SR 均为 **0%**，逐步 **11 胜、4 平、3 负**。总账逐步复算 **36** 项奖励，新增模型调用为 **0**。目录 `ts-shopping-frozen-coverage-after001.sC6CB0LD` 中，`verified.json` 的 SHA-256 为 `ccc999b639f16443deb4411c1138976c2d2ba8d30a644a352a049e8d77fbf883`，`audit.py` 为 `77779ab124177d78562383ed9c0530207ee966ecd1a5fbb850328b4669934661`。

组 **133** 已保存有效冻结候选臂。隔离补跑核对候选检查点的 **7** 份原生日志、MAGE 原运行的商店拒绝连接日志及现有冻结题目。独立预检生成与原生 MAGE 原契约逐字一致的回执，新增模型调用为 **0**。接续进程等待组 **1** 的独立商店释放，仅补组 **133** 的原生 MAGE，再按原官方评分器复算同题两臂。原队列继续运行。`ts-shopping-frozen-group133-mage.H8trlwbn/plan.json` SHA-256 为 `db41b1f8ff0dd294aa2aba18d94ef87fcc8aa71948aed34c56da2b49058e1987`，`preflight-133/contract.json` 为 `32abead02976442a368beed80e16d40fdf03042764c30a9bca9546da8f322b07`。

组 **133** 原生 MAGE 和共同评分已成功归档。首个复判启动器把组号以整数交给子进程，复判在启动前退出。从原始评分及网关收件独立复判，**6/6** 步有效，TypeScript **61.67%** 对原生 MAGE **23.61%**，SR 均为 **0%**，逐步 **4 胜、2 平、0 负**。复判核对 **223** 条 MAGE 网关响应和 **12** 项奖励，新增模型调用为 **0**。原评分 `ts-shopping-frozen-group133-mage.H8trlwbn/pair-133/paired-official.json` SHA-256 为 `f8e97ff351c9021ddb5c75b5200dfbb77eb76c68824998110a8b0268fa2473c1`，复判 `ts-shopping-frozen-group133-offline-regrade.btzbtzdl/verified.json` 为 `e2ad131a0f06d91624604fa9b01f7211c97cf17ead3734fbedac91dde5a2ec2c`。

四组累计独立复判 **4/20** 组、**24/24** 步，沿用原冻结候选与共同评分器。等组 PS 为 **43.33% 对原生 MAGE 21.18%**（**+22.15** 个百分点），SR 均为 **0%**，逐步 **15 胜、6 平、3 负**。前三组回执逐项一致，离线复算 **48** 项奖励。总账 `ts-shopping-frozen-coverage-after133.B1mhx6jb/verified.json` SHA-256 为 `65971e8c0ddaf047610305161c414cb873bc45591c2579b886b80018b5a6961e`。

组 **85** 补齐候选后已独立复判，TypeScript `950d17e` 与同批原生 MAGE 的 **6/6** 步共同有效。候选 PS 为 **45.56%**，MAGE 为 **15.00%**（**+30.56** 个百分点，逐步 3 胜、2 平、1 负），两侧 SR 均为 **0%**。复核了 **12** 项官方奖励。配对目录 `ts-shopping-frozen-group085-candidate-isolated.vwwJLWdf/pair-085` 下 `verified.json` SHA-256 为 `fdc20171e3f831acf812f404ce88d1635ef5cf1c58586119fffc187ac313bb79`，`paired-official.json` 为 `1db6e6903208ae79bc42f7b4a078fa0a85ef92490d6820028602bcf6795db64e`。

五组累计独立复判 **5/20** 组、**30/30** 步。等组 PS 为 **43.78% 对原生 MAGE 19.94%**，按未舍入分数差 **+23.83** 个百分点，逐步 18 胜、8 平、4 负。等组 SR 均为 **0%**。前四组回执逐项一致，累计核对 **60** 项官方奖励、**1,204** 份原生 MAGE 网关收件。总账 `ts-shopping-frozen-coverage-after085.qfNEar6i/verified.json` 的 SHA-256 为 `96a3ca4f3ec78ba6531fe45db923c695e2ac73f45c1f3f1de73ca0a1c77c385b`。

组 **64** 的原生 MAGE 补跑已落盘六步和共同评分。原控制器传入整数类型组号，在启动独立复判前退出。使用冻结评估器直接复算既有评分与属性决定，**6/6** 步共同有效，TypeScript `950d17e` 的 PS 为 **33.33%**，同环境原生 MAGE 为 **16.67%**（**+16.67** 个百分点，5 胜、0 平、1 负），SR 均为 **0%**。复核 **234** 份原生 MAGE 网关收件和 **12** 项官方奖励，新增模型调用 **0**。原始配对 `ts-shopping-mage-store-failures-recovery.BwmlTl1I/pair-064/paired-official.json` 的 SHA-256 为 `3321e8c40f18202ff5cfbb03dfc8d9c5ee452c75d1e4839cea6a5299f0a8f868`，独立回执 `ts-shopping-frozen-group064-offline-regrade.5cfntp4j/verified.json` 为 `3a2eb0f797230ae9f73e0f18ee458737acf1b9d5f89cdea734da20649d0e72c9`。

六组累计 **6/20** 组、**36/36** 步共同有效。等组 PS 为 **42.04% 对 19.40%**（按未舍入分数差 **+22.64** 个百分点，逐步 23 胜、8 平、5 负），SR 均为 **0%**。此前五组的逐组核验记录和实际评分环境指纹一致。总账 `ts-shopping-frozen-coverage-after064.KtDw91fa/verified.json` SHA-256 为 `16458767ef0941f3ff17b9f9ed1d3fcd058ff7062cf08485438d4b95f19bc0e3`。

#### 冻结组 131 候选恢复

原 MAGE 队列已成功关闭组 **131**，保存六步原生轨迹、真实成交价和网关审计。冻结候选检查点该组无有效作答。隔离控制器从同一冻结题序、检查点、装配、原生提示、工具和共享限流准备补齐候选，保留其他组的有效回执。控制器先等待组 **133** 的独立商店释放；若主候选队列已保存完整的组 **131** 作答，则核验并使用该归档。预检新增模型调用为 **0**。

目录 `ts-shopping-frozen-group131-candidate.Tp3EgtEq` 的 `plan.json` SHA-256 为 `2455f76fc0a94f43a0d863139c51b7ac0da3eb3fb7dec165330f988d54b199d9`。原队列 `mage-131/native-audit.json` 为 `8931ea68b5b3483e300e6591fb36063db59101baded651b128b697a3dcbe35e9`，`mage-131/contract.json` 为 `8b32218db17b0a87fd466e559dfbbf73ba7290dec6b1bf47a7f1ae9054e26449`。

组 **131** 的独立候选补跑在商店连接被拒绝后退出，商店进程退出状态为 `143`，六步均未完成。已核对 **2** 份候选 Agent 请求，其中 **1** 份响应通过验证。原生双臂共同有效 **0/6** 步。有效的原生 MAGE 归档继续供既有串行候选队列配对。目录 `ts-shopping-frozen-group131-candidate.Tp3EgtEq` 下，`shopping.json` 的 SHA-256 为 `55010c007b35f47a1f6c3204e1a079811327ee87e9d14db7b67a648b3c12d160`，`candidate.log` 为 `8c00f3806450a36df653de5d43dfe3800c18ae55c1b6794e506b6a1236dad2a8`。

在既有 Shopping 进程退出后，组 **131** 启动单独的候选补跑，共用新恢复任务的串行商店锁。采用组 **85** 已验证的原生启动入口，逐项绑定原冻结题序、候选装配、原生提示、共享限流和现有 MAGE 归档。计划 `ts-shopping-frozen-group131-candidate-serialized.IRPcr4gr/plan.json` 的 SHA-256 为 `fc1be94ac017f2a083bbaf23925597e4824946581071a2d76c5d072293ee61f2`。

组 **131** 的串行补跑仍在原生商店提前退出时中止。商店清理前的进程退出状态为 **143**，**0/6** 步共同有效。按原失败回执保留此前原生 MAGE 轨迹。`ts-shopping-frozen-group131-candidate-serialized.IRPcr4gr/status.json` SHA-256 为 `5b4b05ee78dc37fa87592e165b4ee3e50658aa63b285d8eb682ce94ffa804f19`。该轮退出并释放锁后，组 **60** 的 MAGE 已进入原生检索与作答。

组 **60** 的冻结候选已有六步完整轨迹，已逐项核对 **7** 份原生回执。上一轮 MAGE 在商店就绪后访问中断，清理前商店退出状态为 `143`，已有原始失败回执。独立补跑只恢复原生 MAGE，复核新旧运行契约逐字一致后，等待组 **131** 释放同一串行商店锁。预检模型调用为 **0**。计划 `ts-shopping-mage60-serialized.DllTQLZr/plan.json` SHA-256 为 `45b9471d1ee6262886713002912b1273bcb168a7745b3eabef8eb69b6e8155a9`，原生契约摘要为 `e2cb1b6b0cbf2f8b94381bad638a1964c7821f8f26aef46b1c8ff55796c84db2`。

串行补跑的商店在 **165.999** 秒就绪，并返回了成功的页面和查询响应。评估器清理前商店已以状态 **143** 退出，原生请求随后收到连接拒绝。该组 **0/6** 步共同有效，冻结候选仍有六步完整轨迹。终态 `ts-shopping-mage60-serialized.DllTQLZr/status.json` SHA-256 为 `8fac918c5df9dbac18f7bb10172def55b0c5d57cf268ead777a528eed469601b`，同目录 `mage-060/native-run/store-process.json` 为 `9f4343cfb282ad6adf03ba8b71f6d19f7020498c18dce515d0e0e7a0c6a3a639`。

新隔离批次只给原生商店进程增加信号记录。模拟终止预检核验记录可识别发送进程，且保留原退出状态，新增模型调用 **0**。恢复沿用原 MAGE 源、商店实现、商品索引、题单、原生提示、模型、评分入口和共享限流。已按序取得商店锁并启动原生臂与信号记录，冻结候选回执仍可直接用于配对。目录 `ts-shopping-mage60-signal.3eRnflVi` 下，`plan.json` SHA-256 为 `913bc8cf40221abcba84d0296b014a225095ad7f0eb96a6d8182ff6eea6e6f71`，信号记录启动器 `trace-store` 为 `79e7944dd15e5b1a8e610a7392f80623d8c6c6662a833de009d54edca94d37ce`。

该批商店在 **24.616** 秒就绪，随后收到主机 `earlyoom` 发出的 `SIGTERM`（发送者 PID **1285**，UID **0**）。信号记录与存储生命周期回执一致，商店在评估器清理前以 **143** 退出，原生 MAGE 仍为 **0/6** 步共同有效。已核对发送者的进程启动时间早于信号，当前账号可见的系统日志未提供触发时的内存余量。候选六步回执继续保留。终态 `status.json` SHA-256 为 `b50df520d29345c4647aee6c3317fa37c4a3bbb1418f4e19c2dc2d8333734ae7`，信号记录 `mage-060/native-run/store-signals.log` 为 `ea478a5d485ff1327ae0d9a69f926c98116e9329ab2609803763d28577e5addd`，商店进程回执为 `f45375e698b39ee072e42b76cb9701698f961f45b54ec5c48283aef41908d4ad`。

#### Shopping 原生商店冷启动内存测量

复用第 **60** 组冻结的原生 Python 商店、MAGE 源码、完整商品库和索引，在独立目录取得原串行锁。计划从失败批次已成功的请求中按页面、搜索、详情各取首个只读 GET。启动前连续三次采样要求主机可用内存至少 **54 GiB**，运行中每秒采样，低于 **32 GiB** 时仅结束本试验的商店进程。

独立复核 **124** 份样本。启动前主机可用内存最低 **60.25 GiB**。到首次页面加载阶段累计 **126.54** 秒时，主机可用内存为 **30.52 GiB**，商店已观测的常驻内存峰值为 **11.47 GiB**。信号回执确认由本次采样进程发送 `SIGTERM`。本次未取得 GET 响应，未触发模型调用或成交。该测量未覆盖商店加载完成后的占用，也未测出上一批 `earlyoom` 发信号时的主机余量。候选的六步原归档继续用于后续配对。

目录 `ts-shopping-mage60-stock-memory-profile.1xt9e43n` 的 `plan.json` SHA-256 为 `71a6207683a0b5c551deee3dc1822a309d353f32357452edd7d5e33d602bd9f1`，`verified.json` 为 `f2bb8794a1b3255480c552162a075ffe6901926f398b7a128550de5a0e889ac8`，采样 `memory.jsonl` 为 `be172e4f6ed1051c36b31bcfa8080e6e499969af607e08fff4e6b4c6be52032a`。

增量解码选项只作用于 `items_shuffle.json`，保留商品数组的顺序、字段、键共享和原生预处理。使用评估机原生 Python **3.9**，对同一冻结商品库开头 **14,591** 条完整记录逐条比较标准 `json.load` 与增量解码结果。记录和字段的顺序一致，序列化摘要均为 `0891dc23b493d625012a2c659e9a19bf1a8fab8009b0b6261c9cc4305b7b2a00`。回执 `ts-shopping-mage-catalog-equivalence.AK3wS7Yq/verified.json` SHA-256 为 `2e5ed713a54ffb604d5d2243be53b59bf3f7a42e74c8392186922b74c0663fef`。

用增量解码运行完整 **5,479,720,229** 字节商品库及冻结 Lucene 索引。第 **60** 组原归档的页面、搜索和商品详情三条 GET 均返回 HTTP **200**。在同一 **32 GiB** 停止下限下，**271** 次采样的主机可用内存最低 **41.03 GiB**，商店峰值常驻内存 **15.13 GiB**。原读取方式的试验在加载中提前停止，只有停止前采样，因而无法计算两种方式的完整峰值差。此次验证新增模型调用和成交均为 **0**。目录 `ts-shopping-mage60-stream-memory-profile.p6LnLEhJ` 的 `verified.json` SHA-256 为 `3c4c152fa07e79d6ca2775082d9422b3b4aa4d246719d90b8b647c43d9b8c645`，`memory.jsonl` 为 `6865de0701e8777eaa6ef010a119fb32bbb496ad1f1af2e5a0ce06176cdfcacb`。本地离线协议回归 **306** 项及 **54** 个子测试通过。

第 **60** 组原生 MAGE 的增量解码补跑已进入正式开发执行。新契约相较历史失败批次仅增加商品解码模式和商店进程源码摘要，实际契约与预检逐项一致。已核验候选 **6** 步和 **7** 份原生收件，沿原生提示、判分和共享准入执行 MAGE，并记录主机可用内存和商店信号。首次核验确认原生商店进程已被采样，当前尚无新增有效配对。目录 `ts-shopping-mage60-stream-native-recovery.NfDvaUDu` 的 `plan.json` SHA-256 为 `eea6caaac9fe0f5046590ea93fe92a93250826e661ba2bd8b9d259b4a4141ece`，预检和实际契约摘要均为 `effbe816ee8fe658da355070497db209b7b8a0aa0bed06da891a114694874d64`。首次派发因启动脚本仅有读取权限而未进入预检，保留原启动错误，随后由 Bash 读取同一脚本。

组 **131** 的候选使用 MemoryArena 官方 WebShop Lite，补跑使用同一增量解码器。用该商店的冻结原生预处理、完整属性文件和固定随机状态，对同一商品库开头 **3,688** 条完整商品运行标准读取与增量读取。两侧商品内容和顺序、商品索引、价格、属性索引与结束后的随机状态摘要全部一致。预检未发起模型调用。目录 `ts-shopping-lite-catalog-equivalence.9f1VODrH/verified.json` SHA-256 为 `04032f26f1ff5ab4da7a3cf4120ae7b6bf55dd242ebf76731fa5e83f21fd3903`。

候选控制器已经生成并校验组 **131** 的隔离运行入口，使用原候选检查点和带原始成交价格的 MAGE 六步归档。运行入口保持冻结评估器与原生路由，只在 WebShop Lite 进程内选用增量解码并采集内存。已确认控制器在等待组 **60**，取得同一串行商店锁后将依据主机内存余量启动。其他组继续使用各自冻结回执。目录 `ts-shopping-frozen-group131-candidate-stream.VMvSJ09O` 的 `plan.json` SHA-256 为 `353966b51b034a94dc2a405f4788625d419f99a78f1ed759cd4033dcc942eb43`，生成的 `run-one-candidate.py` 为 `23e11a790d5890d90854bcd51c75363c7bd4b069a5f7b8ff0f256b701d1058ef`。候选尚待运行和共同评分。

两组增量解码补跑均在完整商品库加载后因主机可用内存跌破试验下限而结束。第 **60** 组在启动后 **986.78** 秒以 **31.11 GiB** 的主机可用内存触发保护，记录显示本次控制器向商店发送 `SIGTERM`。当时商店峰值常驻内存 **15.16 GiB**，已接收 **3** 份原生网关收件，成交 **0**。第 **131** 组在启动后 **1,656.51** 秒以 **31.58 GiB** 的主机可用内存触发同一保护，WebShop Lite 随后正常退出，触发时商店峰值常驻内存 **24.74 GiB**。冻结候选首步完成，随后 **5** 步的商店交互报错。两组分别继续保留原有的另一臂六步轨迹，共同有效仍均为 **0/6**。

第 **60** 组终态 `status.json` SHA-256 为 `3b9e5edf0538d58c3e8033a6162476fd81f197d946cfc2c7367189311955c779`，采样 `memory.jsonl` 为 `e069e222eb5304a174b53d4379348d6b2f370d37652ceec7dcb2340f68e8135b`。第 **131** 组终态 `status.json` 为 `2957065877fd1617b96b7be917c3e8c967b2b897872e751957fe2f39a7216c52`，原生商店采样 `memory.jsonl` 为 `c8ed485a0ccf9a71ed41d63060db9e78a943a1e20da6d38ad4222adbe09959e2`。

从已冻结的商品库样本估算 **14,591** 条商品的 Python 对象占用。MAGE 和 WebShop Lite 的原生清理函数结构相同，解码后的商品对象在清理前约为 **127.02 MiB**，清理后约为 **87.87 MiB**。这一估算来自对象尺寸统计。样本回执 `ts-shopping-catalog-heap-sample.o7BQYXAJ/verified.json` SHA-256 为 `cd38c696c1bdb51ffdb1003f26f15b5e8d8a732dfed6a7cb264e0b3aeb8c3c40`。

新增 `--preclean-product-catalog`，在每批 **4,096** 条商品解码后执行原生清理，完整商品数组继续交给原生处理链。用同一公开样本和实际属性文件，在两套原生商店中逐项验证处理后的商品内容和顺序、商品索引、价格、属性索引和随机状态均一致。四次测量分别使用独立进程。对比原增量解码，样本峰值常驻内存在 MAGE 从 **1,768.76** 降到 **1,746.59 MiB**，在 Lite 从 **1,775.42** 降到 **1,756.40 MiB**。回执 `ts-shopping-product-preclean-equivalence.hCB572YP/verified.json` SHA-256 为 `8a0f366a5d446471b27d3441c85442abaef049824bc0ca1a05da571af9824af8`，MAGE 原生 CLI 预检契约 SHA-256 为 `b3aa9d7177cf29d50fe71e2b8ddb5d9e5249f280210b8a5b16721b1e8e837675`。预检与样本验证的模型调用为 **0**。本地离线协议回归 **307** 项及 **54** 个子测试通过。

完整商品库首次预检时主机可用内存为 **42.89 GiB**，低于 **54 GiB** 启动下限，原生商店未启动。新控制器 `ts-shopping-mage60-preclean-memory-queued.WPAxwhBj` 按退避等待内存余量，达到原启动下限后再取得商店锁。继续使用冻结的三个只读 GET 请求及 **32 GiB** 运行停止下限。计划 `plan.json` SHA-256 为 `3cc3dc763d81529e0552dcd87e5d80adefbe54ff118e23c79109914e633b5a63`。完整库随后通过三条冻结 GET 路径的实际验证，**3/3** 返回 HTTP 200。商店峰值常驻内存 **12.62 GiB**，期间主机最低可用 **57.44 GiB**，高于 **32 GiB** 停止下限。生成调用及结账次数均为 **0**。回执 `ts-shopping-mage60-preclean-memory-queued.WPAxwhBj/verified.json` SHA-256 为 `7f9b4f0fc5e2d241ca325931b522006452bbbcff9e4b49a6ae902e35ad396df1`。

第 **60** 组原生 MAGE 的分批清理恢复沿用冻结候选六步、原生提示、评分及共享准入。按原 **54 GiB** 启动和 **32 GiB** 停止下限保留商店隔离保护。原生 CLI 预检合同逐项匹配，正式进程已完成商店启动并进入原生运行。新目录 `ts-shopping-mage60-preclean-native-recovery.WpfPRaTi/plan.json` SHA-256 为 `e574e25d6b86978cae90e028ed32066f6017a94bc5adb430c62cc5d918064950`。第 **60** 组本次配对主指标尚未签发。

第 **60** 组的原生 MAGE 补跑已完成。核对候选原冻结轨迹与 MAGE 的实际成交价格、**324** 份原生网关收件，复算 **12** 项官方奖励。**6/6** 步共同有效，TypeScript `950d17e` 的 PS 为 **38.89%**、同批原生 MAGE 为 **30.56%**（**+8.33** 个百分点，4 胜、0 平、2 负），两侧 SR 为 **0%**。独立复算新增模型调用 **0**。`ts-shopping-mage60-preclean-native-recovery.WpfPRaTi/pair-060/verified.json` 的 SHA-256 为 `4d51f03447616f589f670e4dc19ff5e2b5900ee1e63b9f8a097e259b13de0d85`，同目录 `paired-official.json` 为 `49793e41bc58bb109fa83f339f9cb3143f3cf40492440e1faecfb4d5dc832417`。

合并复算确认前六组的候选配置、评分环境和逐组回执一致。现有 **7/20** 组，共 **42/42** 步共同有效。等组 PS **41.59% 对同批原生 MAGE 20.99%**（按未舍入分数差 **+20.60** 个百分点，逐步 27 胜、8 平、7 负），两侧 SR 为 **0%**。累计核验 **84** 项官方奖励及 **1,762** 份原生 MAGE 网关收件。总账 `ts-shopping-frozen-coverage-after060.ON1PLNrU/verified.json` 的 SHA-256 为 `58077a82b5ec7d83e91088d312db9c9992e6604d9aaad822d0a0d1fea6ad96d4`。

第 **131** 组的 WebShop Lite 候选已用同一分批清理方式派发隔离补跑。预检绑定 **14,591** 条 Lite 样本的原生商品、价格、属性索引和随机状态等价性，保留候选 `950d17e` 的题序、检查点、六步原生 MAGE 轨迹、实际成交价格和共享准入。控制器等待第 **60** 组的 MAGE 商店进程退出，随后继续核对原辅助模型目录和主机 **54 GiB** 启动余量，运行中的 **32 GiB** 停止下限沿用原值。预检新增模型调用 **0**，该组目前 **0/6** 步共同有效。目录 `ts-shopping-frozen-group131-candidate-preclean.4LTFcqp8` 的 `plan.json` SHA-256 为 `23b3b80f5420826fde48826263faedd98323e6d9bc862d5b2c751d17cda02df2`，`resume-preflight.json` 为 `839dddae06b8d1032aa5dc569342d33bc146dbf7f18a4b3701bdc1807731acaf`。

### TypeScript ALFWorld 120 局开发池结算（2026-12-28）

在 24 使用提交 `32727c2`、Node v24.11.0 和 `qwen38-27b@2.0.1`，加载 [周期跨轨迹技能归纳配置](../examples/configs/advanced_v2_windowed_skills.toml)。冻结序列为 `dev-pool`、`2026-W52`、`train_valid`，从空状态开始，两臂沿用原生行动提示、任务顺序和环境判分。技能由此前可见的交互轨迹形成。候选设置 SHA-256 为 `f7852569f0c76d267dbfb44462c80bb77d39f4c86feae7d9b0d8279e64ad6e8c`，题序 SHA-256 为 `9dd7471b2b6e62664b46ac30c9cca0c4d3fce7cf231970715b293e3e9703fb2b`。

| 指标 | 共同有效 / 计划 | BestMemory TS | 同批原生 SkillNudge + streamICL | 差值 | 逐局胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生成功率 | 120 / 120 | 94/120（78.33%） | 92/120（76.67%） | +1.67 个百分点 | 9 / 104 / 7 |

本轮装配达到项目内 SOTA。Python 周期技能候选曾在另一批得到 96/120，同批对照为 103/120。本次成绩归属上述 TypeScript 研究配置，正式留出与内置预设的原生配对另行结算。

- 24 原生回执 `ts-alfworld-120-wskills-v2-32727c2-pvq98Voe/run/alfworld.json` 的 SHA-256 为 `196e8ffda159407dfb1f9b4bf62abd40797eaea8562f0400a740173bd5de89c9`。对照侧核验 92 次形成并入索引、119 局召回与注入，共交付 236 条检索结果。
- 独立重放在官方环境中核对 120/120 对、240 条行动轨迹，含候选侧 1,388 条工具执行收件，重新汇总得到相同的成绩与胜平负。审计回执 `ts-alfworld-120-independent.7jaYCo8d/verified.json` 的 SHA-256 为 `4dbbd4ba0cb49c41b655057d12964f28784ca7a37377fe97840f9615d851e4bc`。

TypeScript `8e34ce2` 复用 `32727c2` 的周期技能 TOML 原件、原生任务和共享生成限流。在官方任务进程中离线逐序核对 **120** 个公开开发任务，题序摘要仍为 `9dd7471b2b6e62664b46ac30c9cca0c4d3fce7cf231970715b293e3e9703fb2b`，模型调用为 **0**。新调度在三条在途 ALFWorld 筛选队列退出后，从空记忆启动候选与原生 SkillNudge + streamICL，并以官方环境独立复判。`ts-alfworld-120-periodic-current.MKWt293N/preflight.json` 的 SHA-256 为 `5b22e5c851d88d0764c27ff0e17474afca75682979bb07fd4b856015a6a5800b`。

#### 周期技能形成中的历史轨迹末步观察

从 `32727c2` 的 120 局开发归档读取 **120** 条实际行动轨迹、**1388** 个工具收件，按原版本的行动、观察和轨迹字符限制离线复算。归档配置为 **2400** 字符每条轨迹、**160** 字符每条观察。原策略保留 **1133/1388** 个步骤，省去末步观察的 **44** 条轨迹来自 **19** 个成功局和 **25** 个失败局。TypeScript `7402d5a` 增加可选 `retain_trace_tail`。轨迹超长时按发生顺序保留开头和末段，并标出省略步数。同一归档与预算复算交付 **1133** 个步骤，末步观察覆盖从 **76/120** 增至 **120/120**。独立回归通过 **66** 项 TypeScript、**451** 项 Python／跨语言用例及 **80** 个子测试。离线复算回执在 `ts-alfworld-skill-trace-ends-offline.RuzQQyVc`，原策略和选配的输出 SHA-256 分别为 `ef5a32ceee2b0b9a152062ddb163412f3da16448a0bac4fb2197be89d7fa236d`、`cf1ca27f04ea231702e9b25500b21ad69441ac60dccc6be75abe43f54cfeb09c`。

同一选配在 OSBench 的前 **55** 道已独立复判开发题上做了离线迁移核对。用原生轨迹的用户请求和工具收件数逐题对应 **55** 条存储轨迹，共 **148** 步。在相同 **2400** 字符预算下，两种策略都交付全部步骤，最长轨迹摘要为 **932** 字符，55 份摘要逐字一致。结果 `ts-osbench-skill-trace-ends-parity.0wjXDWjv/result.jsonl` 的 SHA-256 为 `774c3622a808edd44dec077ab71a400b3fd1503468dec50d8a240da71c96df2f`。

把这项选配回移植到已复判的 `fbac37e` 得到 `6a53dcf`。24 上的 `ts-alfworld-skill-trace-ends.FrqoAzWo` 已进入原生执行，使用同一 **20** 局公开开发题序、从空记忆开始、原生 SkillNudge + streamICL、原提示和共享生成限流。此次仅重排历史技能形成阶段提交给模型的实际工具证据，在线成功率待独立重放。冻结计划 SHA-256 为 `dc640f46d9415b3c468c45ed602cfb40c6e54aea1a9b64e37beaf295b047bfe8`。

末步保留试验首 **4/20** 局已独立复判，**4/4** 对共同有效。TypeScript **2/4**，同批原生 SkillNudge + streamICL **3/4**（0 胜、3 平、1 负）。复判核验候选 **68** 条工具执行收件。回执 `ts-alfworld-skill-trace-ends-audit-04.hret7c03/verified.json` SHA-256 为 `f9c54f8b8f957fb3d3237520f5275cf625c58f8e7f2f53ec0b215f223f1e1020`，原始快照为 `760a152c0cdd2a578782c80093c7f7604c3d6ee57ae5e48047be5214202e5988`。

末步保留试验复判至 **8/20** 局，前四局的判分记录逐条一致。**8/8** 对有效，TypeScript **5/8**、同批原生 SkillNudge + streamICL **6/8**（0 胜、7 平、1 负），累计核验候选 **115** 条工具执行收件。回执 `ts-alfworld-skill-trace-ends-audit-08.ty9rx4h8/verified.json` SHA-256 为 `916a9b3933336ca17e3d8c8180ca71b9ca35e3a55ed44cb9b0b2143a2d4fee95`，原始快照为 `9ecca13d5d9f2c68137afe334ec8686b482428e496d0fab8087b1929e17f4164`。

末步保留试验复判至 **16/20** 局，前 **8** 局原始回执逐条一致。**16/16** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **11/16**（1 胜、14 平、1 负）。累计复核 **214** 条候选工具执行收件。回执 `ts-alfworld-skill-trace-ends-audit-16.wvtc7rez/verified.json` 的 SHA-256 为 `c362ee633dd07d8d92c0893778904c05b98c8c7a574c20ffcdaacb1b7e28b49b`，原始快照为 `16807a315ff3558fc25432a91be2a49fa03fdfea363e3328dd826004203e6b6d`。

末步保留试验复判至 **17/20** 局，前 **16** 局原始回执与判分一致，新增一局两臂均未通过。**17/17** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **11/17（64.71%）**（1 胜、15 平、1 负），累计核验 **233** 条候选工具执行收件。同题跨批次对齐旧装配 `fbac37e`，其候选 **10/17**、同期原生对照 **12/17**。末步保留候选较旧候选多通过 **1** 局，原生对照在新批次少通过 **1** 局。回执 `ts-alfworld-trace-and-spare-prefixes.mnopURxd/trace-tail/verified.json` SHA-256 为 `5c7856fd02ff4d8024fab35fcb3b3625b8567121c3728520f8f8a5d91a857790`，原始快照为 `46918c2ea163269b11f18d1dd9dcaf9ff04821a750d4429da6523180d8d5bf0e`。此轮复判及同题比较无新增模型调用。

末步保留试验复判至 **19/20** 局。前 **17** 份原始记录逐条一致，新增两局均为两臂通过。**19/19** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **13/19（68.42%）**（1 胜、17 平、1 负），累计核验 **248** 条候选工具执行收件。同题旧装配 `fbac37e` 为候选 **12/19**、同期原生对照 **14/19**。新候选较旧候选多通过 **1** 局，原生对照在新批次少通过 **1** 局。此轮复判零新增模型调用。

复核目录 `ts-alfworld-trace-tail-audit-19.m5hyedkB/trace-tail` 的 `verified.json` SHA-256 为 `2a39def0691536bc8033f1fbdf2726249e22f06f96e0de35670499228002c09d`，原始快照 `alfworld-snapshot.json` 为 `8421786e67232850b82acf50d4fbe70a047cf6d347ae6e90202d79484f339d42`，同题比较 `summary.json` 为 `3680ecc7b2345843165340254013d1bd2e922813c0f258e616d3a6197e8a7852`。

末步保留试验已完成 **20/20** 局独立复判，前 **19** 局原始回执逐条一致，最后一局只有原生对照通过。**20/20** 对共同有效，TypeScript `6a53dcf` **13/20（65.00%）**，同批原生 SkillNudge + streamICL **14/20（70.00%）**（**−5.00** 个百分点，1 胜、17 平、2 负）。旧装配在同题序的独立批次中为候选 **12/20**、同批原生 **15/20**。官方环境复核共验算 **268** 条候选工具执行收件。

原生目录 `ts-alfworld-skill-trace-ends.FrqoAzWo` 中，`independent-native.json` SHA-256 为 `b6bacb1ab5cdfcd707eb6c5611e0171c825a4d9a909b1536de8f39849a481a10`，原始 `run/alfworld.json` 为 `641ef3c5aeb758002a3ea6d0e0e4c86d91e156cdb25fd304c5df88a2c55435dd`，冻结题序和协议核对 `pair-identity.json` 为 `9a1be32c8a92f8855b98f5fab3c543662eb5127d75ac721aa91e16b3663d62ab`。

#### 周期技能形成读取工具输出前缀

OSBench 已复判的 **55** 条轨迹对应 **148** 条实际工具观察。技能形成原来只看每条观察的首个非空行，这 **148** 行逐字一致。TypeScript 增加可选 `use_observation_prefix`，在原观察字符上限内读入实际工具输出的连续前缀。技能形成指令和原生作答提示沿用原配置。24 用相同归档、每条观察 **160** 字符和每条轨迹 **2400** 字符离线复放，**148/148** 条观察均读入更多正文，仍交付 **148** 步和 **55** 条末步观察。ALFWorld 的同预算对照覆盖 **120** 条轨迹，较长的观察使交付步骤 **1133→909**、末步观察 **76→45**。该选项默认关闭。SDK 回归通过 **66** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试。

首行核对 `ts-action-skill-observation-envelope.frqvMfFR/result.jsonl` SHA-256 为 `5c88869ee0a0c5edfdbbe239a85e8fd83ec56ee1f4bad49b493b6efa4d750312`。双任务复放 `ts-action-skill-observation-prefix-replay.8EwEZE2v/result.jsonl` SHA-256 为 `ef3e790d9c3923afbacbb47cebac4566fb86d410ddb3a30be268196f2cebdff3`。24 按原生检查档 `2027-W05/check-20` 从空状态重跑冻结 OSBench 开发序列的前 **20** 题，这 **20** 题均在上述离线归档里。回移植 `12e02ae` 的装配仅改变周期技能处理器选项，同批对照为原生 SkillNudge + streamICL，沿用共享生成限流。在线作答已启动，官方成绩待独立重放。计划 `ts-osbench-observation-prefix-W05.V9wLh3zE/plan.json` SHA-256 为 `6b6113983397a4a25e4baf9e56ef978ff6443496c765e5c91c7370babe75d692`，`assembly.json` 为 `3e3b5ab30c01654616c18ac156acc98d75a1f2b61e31db85f86f755c424922f8`。

首 **2/20** 题已独立重放，**2/2** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **2/2**（0 胜、2 平、0 负）。回放覆盖 **4** 条轨迹、**14** 次动作。四条轨迹各有一项观察正文摘要变化，原生判分一致。原前缀两行与在线归档逐行相符。复核目录 `ts-osbench-observation-prefix-W05-audit.8uzGef81` 的 `verified.json` SHA-256 为 `3c98300ec9f5a4e5500eb3c4a833d63fbd58a8597da92286eb2a45c3db7b00c9`，`os-snapshot.json` 为 `9f9cbc2afeede18ce1646f97febd04ee595df69cfe4bfc480c65ca253857a419`。复核器生成回执后，外层的摘要脚本因字段名不匹配退出，已直接核对完整回执。

观察前缀试验独立复判至 **4/20** 题。前 **2** 题原始记录逐条一致，新增两题均共同有效且两臂各自通过。累计 **4/4** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **4/4**（0 胜、4 平、0 负）。重放 **8** 条原生轨迹、**31** 次动作，八条轨迹的观察正文摘要均有变化，官方判分与归档一致。复核 `ts-osbench-observation-prefix-W05-audit-after02.RIGO0dCV/verified.json` SHA-256 为 `cbc44806d2947c1e3a04a2356acc088fbbcb460be9cc7f4fdc3b95a058b9ecf6`，同目录 `os-snapshot.json` 为 `b4e3bf54501b345121a7d13dfac3b1532ffe917c23ed64dd0a5147299d9d8d30`。

观察前缀试验独立复判至 **6/20** 题。前 **4** 题原始记录逐条一致，新增两题中一题两臂均通过，另一题两臂均失败。累计 **6/6** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **5/6**，逐题持平。重放 **12** 条轨迹和 **50** 次动作，官方判分与归档一致。复核 `ts-osbench-observation-prefix-W05-audit-after04.DStvihtL/verified.json` SHA-256 为 `2d900b7a8df682ad86a628417d7615d5deb90f35b4cc5eae5d245f3594bd3b5e`，同目录 `os-snapshot.json` 为 `5b07f4336fd92a941708109b59339e8b4fbd64785681cf3f4ca388d70c121a85`。

观察前缀试验独立复判至 **13/20** 题。前 **6** 题原始记录逐条一致。累计 **13/13** 对有效，TypeScript **12/13**，同批原生 SkillNudge + streamICL **11/13**（1 胜、12 平、0 负）。累计核验 **26** 条原生轨迹和 **104** 次动作。复核 `ts-osbench-observation-prefix-W05-audit-after06.fcwTok6s/verified.json` SHA-256 为 `cb5480c2c12c23a5e26c7922e477883c4b26b795445fb0535cf005a1f83262b4`，原始快照为 `0465d6f9e58784c74f2d33e9a710cbdeec986cb99da8aad1814b12a0200b2206`。

观察前缀试验独立复判至 **15/20** 题。前 **13** 题原始记录和判分保持一致。新增两题两臂均通过，累计 **15/15** 对有效，TypeScript **14/15**，同批原生 SkillNudge + streamICL **13/15**（1 胜、14 平、0 负）。累计核验 **30** 条轨迹与 **121** 次动作。复核 `ts-osbench-observation-prefix-W05-audit-after13.Ag9oSYC8/verified.json` SHA-256 为 `1cb9e27a79d7c72ed63614b94776fe6154023bcaab5af9b4f013788802f1ce81`，原始快照为 `e1974a9d953bb6bea4be0cb7df7e193420217229938db9f4efbfd40ec62cdd81`。

观察前缀试验独立复判至 **17/20** 题，前 **15** 题逐条一致，新增两题两侧均通过。**17/17** 对有效，TypeScript **16/17**、同批原生 SkillNudge + streamICL **15/17**（1 胜、16 平、0 负）。累计核验 **34** 条原生轨迹和 **138** 次动作。复核 `ts-osbench-observation-prefix-W05-audit-after15.MxIuAYSN/verified.json` SHA-256 为 `ac1224ffb22233a9741f3d4bc957d3816ee889d08d8878fe9fc22139b4e9d89c`，原始快照为 `3cd42752d7b89d2087d168909894857a9a4b6f14d9e1df686c51a59f94985126`。

观察前缀试验已复判 **19/20** 题，前 **17** 题逐条一致，新增两题均为两侧通过。**19/19** 对有效，TypeScript **18/19**、原生 SkillNudge + streamICL **17/19**（1 胜、18 平、0 负）。累计核验 **38** 条原生轨迹和 **153** 次动作。复核 `ts-osbench-observation-prefix-W05-audit-after17.6xflpOTt/verified.json` SHA-256 为 `d88d047a75292fe4a95af9b0defa36723e05d8ac58a1886adf978a63a86cd0a6`，原始快照为 `a7fb95b996bdba3b257211a2cadf57d17ba16bc68d3c3c5c9ea025bc47321eca`。

观察前缀试验的 **20** 题原生收件全部落盘。控制器在评分完成后用缺少 `initial_state` 和 `sampler_sha256` 的抽样字典核对完整协议，触发断言。独立复判逐项核对这两个字段及原冻结协议，复用前 **19** 题已核验回执，从第 **20** 题额外重放 **2** 条原生轨迹、**10** 次动作。两臂均通过末题。累计 **20/20** 对有效，TypeScript **19/20（95%）**、同批原生 SkillNudge + streamICL **18/20（90%）**，差 **+5.00** 个百分点（1 胜、19 平、0 负）。累计核验 **40** 条原生轨迹与 **163** 次动作。完整 **150** 题的后继队列正在等待原文上限全量批。

`ts-osbench-observation-prefix-W05-audit-after19.Jv0X3kvH/verified.json` SHA-256 为 `833da91cc0fc3b0a5007d057b45af35d50b7846937e760f9208c39719e970464`，原始快照为 `62e56de87ebdc91c75ede027ea310c53bff7201c5ac3e5e7a139236e4d485086`。旧控制器 `ts-osbench-observation-prefix-W05.V9wLh3zE/supervisor.log` SHA-256 为 `d24c85aa5cda30cc70ba0318f6f6fffc5ad927e6fec678b89156fcd965b3608a`。

同一 `12e02ae` 装配的 **150** 题完整开发配对已通过 24 上的预检。完整题序的前 **20** 题与短试验一致，从空记忆按顺序执行。沿用同批原生 SkillNudge + streamICL、原生提示和判分、共享模型与限流。调度进程仍在运行，依次等待短试验和原文条数上限的全量批终止。计划 `ts-osbench-observation-prefix-full.QxSBxq8r/plan.json` SHA-256 为 `f36099de74b3e859d60a39fc55fc7074e5f1e75eb21c765e639a9005bda3c58e`，题序摘要为 `5109e0becb4edfbc7c0dc27ac2e5b7e5102386d38f3facf5f1397a56455c29c3`。

全量队列前 **10/150** 题已独立复判，**10/10** 对共同有效。TypeScript `12e02ae` 和同批原生 SkillNudge + streamICL 的成功率各为 **9/10（90.00%）**，逐题持平。重放了 **20** 条原生轨迹和 **79** 次动作。每条轨迹均有观察正文摘要变化，官方判分与在线结果一致。和短试验的同序十题跨批核对，候选逐题一致，原生竞品从 **8/10** 到 **9/10**。本次复判新增模型调用 **0**。

配对复判 `ts-osbench-observation-full-prefix10.7jMu61dq/verified.json` 的 SHA-256 为 `dcfe3991fd57dfb5ed7e2aebaf072ec22362e60e3b3502c504422b679c52d9d2`，同目录 `native-verified.json` 为 `6f59d136cdbee0f8bac0f2bcc55f92aefffc043aa6ab90db9d392faa8ddf2b19`，原始快照为 `f31fa122a452be3c5d9dee607a8626d4f68ba31dfe843be79d09d861487fcc3e`。

全量队列前 **20/150** 题已独立复判，**20/20** 对共同有效。TypeScript `12e02ae` 和同批原生 SkillNudge + streamICL 均为 **19/20（95.00%）**，差 **0.00** 个百分点，逐题持平。前 **10** 题协议、原始记录和判分一致。额外重放 **20** 条原生轨迹和 **75** 次动作，累计核验 **40** 条轨迹和 **154** 次动作。与短试验的同序 **20** 题跨批核对，候选逐题一致，原生对照为 **18/20→19/20**。独立复判新增模型调用 **0**。

配对复判 `ts-osbench-observation-full-prefix20.6IMj6rjB/verified.json` 的 SHA-256 为 `1ba2fb6def30123ccc94e5e8ac1c4ac8371fcf15da24b7f11194a575a9935690`，同目录 `native-verified.json` 为 `b353be741282d3cac3acf873520e920d65a6d11b1e91a939ad26c12c5e9f18eb`，原始快照为 `8d2f116c38544452983d613db0d3cb4028f95d4a4b3f5ab2e658dd753a81ed8f`。

全量队列前 **25/150** 题已独立复判，**25/25** 对共同有效。TypeScript `12e02ae` 和同批原生 SkillNudge + streamICL 各 **24/25（96.00%）**，差 **0.00** 个百分点，逐题持平。前 **20** 题逐项一致，新增 **5** 题两侧均通过。新增核验 **10** 条原生轨迹和 **37** 次动作，累计为 **50** 条轨迹和 **191** 次动作。独立复判新增模型调用 **0**。

配对复判 `ts-osbench-observation-full-prefix25.q11dl4HT/verified.json` SHA-256 为 `339729ce57d6ae88108de39aea1ef6a4eb7da21f56f1938a6a665c78b84bbb42`，同目录 `native-verified.json` 为 `d626a2f8e6d30f7445608ba947ae1fab2b484d1c6d021f3028dbf50526d6dc55`，原始快照为 `e3844e54839684d989279c30534410f0d1f89c197b7dc573e64ee85d762fad71`。

#### 在剩余轨迹预算内扩展工具观察

`action.skill_window.processor` 新增 TypeScript 选项 `use_spare_observation_budget`，默认关闭。先用每条工具观察的首个非空行选定动作步骤，再在已保留且观察完整的步骤之间分配剩余字符。扩展部分是同一条已授权工具输出的连续前缀，并受单条观察上限约束。选项开启时采用剩余预算分配，可独立搭配 `retain_trace_tail`。技能形成指令和原生作答提示沿用冻结配置。

在 24 用实际 TypeScript SDK 重放 ALFWorld 的 **120** 条和 OSBench 的 **55** 条公开开发轨迹，统一使用 **2400** 字符每条轨迹和 **160** 字符每条观察。ALFWorld 按默认步骤选择仍交付 **1133** 步和 **76** 条末步观察，其中 **941** 条已交付观察增加了正文。搭配末步保留时交付 **1133** 步和 **120/120** 条末步观察，扩展 **961** 条观察。OSBench 保留 **148/148** 步和 **55/55** 条末步观察，扩展 **148** 条。逐条核对动作顺序、观察首行及总长度，原先选定的步骤保持一致。复放模型调用数为零，测量的是历史证据的交付量，原生任务胜率待同环境配对。

实际 SDK 回执 `ts-action-trace-spare-observation-sdk.loaaUrLH/result.jsonl` SHA-256 为 `36c2b9af19156dc92472189980f9cf7a578b1f03ad52648178445749b9d884bd`。SDK 回归 **66** 项 TypeScript、**451** 项 Python／跨语言测试和 **80** 个子测试通过。

冻结回移植 `bf0ff2d` 在 24 启动 **20** 局原生配对。采用既有 `uniform-48k-reflection-public-v1` 连续开发题序，与用于离线回放的 **120** 局无场景交集，两臂从空状态开始，沿用原生 SkillNudge + streamICL、原生提示与共享生成限流。该候选搭配末步保留启用剩余预算选项。运行计划 `ts-alfworld-spare-observation.ejAblnZc/plan.json` SHA-256 为 `18a142043fec0c78c69842534c55fe5b09a5be75d71e0d0a1da0363bfe64d0a6`，题序 SHA-256 为 `b54f0620dff56ae47ee4ecb67d2787a65b4db99f901f0fca4f31d5d555d585c0`。成绩待原生配对与独立复判。

该序列首 **3/20** 局已独立复判，**3/3** 对有效，TypeScript 和同批原生 SkillNudge + streamICL 各 **2/3**，逐局持平。复判核对实际题序、辅助模型和对照协议，并验证 **38** 条候选工具执行收件。实际周期技能处理器的选项 SHA-256 为 `dd7e7e93cbf8e3bf3903611acc3cab09b10a9106365393fb308359a2d06e75c3`，与启用剩余预算选项的冻结 TOML 一致。回执 `ts-alfworld-spare-observation-prefix-audit.p0gWRzD9/verified.json` SHA-256 为 `fe3533eba3e171e690bbdb29137129e37624b1c39ba768caa7913de6aedba8d2`，原始快照为 `2f2f200ad98e047702a4da8a1daeebd45a7d254b68d992a4cefb04b34fe6e65b`。

该序列复判至 **5/20** 局，前三局的原始记录逐条一致，新增两局两臂均通过。**5/5** 对有效，TypeScript 和原生 SkillNudge + streamICL 各 **4/5**，逐局持平。候选累计 **67** 条工具执行收件通过核验。回执 `ts-alfworld-spare-observation-after03.IpdIa5IP/verified.json` SHA-256 为 `69d7a1c5ecc67deec60364698960f2a55899fd8587fa273842c2e15bfef9d777`，原始快照为 `6c5527d117658dba16059b0e0efe6c43f0e8a739bc830811d3a6bc5e14659a35`。

剩余观察预算试验复判至 **6/20** 局，前 **5** 局的原始回执逐条一致。第六局两臂通过，累计 **6/6** 对有效，TypeScript 与原生 SkillNudge + streamICL 各 **5/6**，逐局持平。核验候选 **77** 条工具执行收件。复判 `ts-alfworld-spare-observation-after05.1rn0AKCv/verified.json` SHA-256 为 `6272dfc25cef82922227496fa96b1799df8e041078bebaafab3337e528beb42e`，原始快照为 `b78b4260fce3ba32aa6aca6b8c0ca590e815de2d8036886924592bb9d85b92f0`。

剩余观察预算试验复判至 **13/20** 局，前 **6** 局原始回执逐条一致。**13/13** 对共同有效，TypeScript **10/13**、同批原生 SkillNudge + streamICL **12/13**（**−15.38** 个百分点，0 胜、11 平、2 负）。累计复核 **162** 条候选工具执行收件。回执 `ts-alfworld-spare-observation-after06.dyTuVUca/verified.json` 的 SHA-256 为 `8295c7abf23d0b6c73daa652aac7e51af07e41cc70f467ebaf33060875e51001`，原始快照为 `37e914c8536576f8ccb908b3ef75ef4eac51af7401a592edb6221829e078633a`。

剩余观察预算试验复判至 **15/20** 局。前 **13** 局原始回执与已复判结果逐条一致，新增两局在原生环境重放，两臂均通过。**15/15** 对共同有效，TypeScript **12/15（80.00%）**、同批原生 SkillNudge + streamICL **14/15（93.33%）**（**−13.33** 个百分点，0 胜、13 平、2 负）。累计核验 **174** 条候选工具执行收件，新增模型调用为零。回执目录 `ts-alfworld-spare-observation-after13.lU5Kv4hf` 的 `verified.json` SHA-256 为 `7495eb137558066e9c18e871d9d470badb45ed901e828f935a6f5eb05bebe470`，原始快照为 `cee5c89c81a1d28b21732885119e6899501a221957bae7885997820a8120ca18`。

剩余观察预算试验复判至 **16/20** 局，前 **15** 局原始回执与判分一致，新增一局两臂均通过。**16/16** 对共同有效，TypeScript **13/16（81.25%）**、同批原生 SkillNudge + streamICL **15/16（93.75%）**（**−12.50** 个百分点，0 胜、14 平、2 负），累计核验 **183** 条候选工具执行收件。回执 `ts-alfworld-trace-and-spare-prefixes.mnopURxd/spare-observation/verified.json` SHA-256 为 `84ac344a610e567a676027be44df666b297b622593ab6c00fc870d2d9c779891`，原始快照为 `f2025458e6336c0127c1b49e8c8ffdd0a55ff6d38ae7ab3c9950ce6b43a718a7`。两份不重叠题单的复判与同题对比汇总至该目录的 `comparison.json`，SHA-256 为 `f626957572ed6bdba2742e3889d74d5f39e83e8ffad5ef04ad826e1850e603d8`，新增模型调用为零。

剩余观察预算试验复判至 **17/20** 局，前 **16** 局原始记录逐条一致，第 **17** 局两臂均通过。**17/17** 对有效，TypeScript **14/17（82.35%）**，同批原生 SkillNudge + streamICL **16/17（94.12%）**，相差 **−11.76** 个百分点（0 胜、15 平、2 负）。累计复核 **198** 条候选工具执行收件，零新增模型调用。回执 `ts-alfworld-spare-observation-audit-after16.B5AAg7o9/spare-observation/verified.json` 的 SHA-256 为 `f4857a02efd9482783bf2fc8b970f33fe825ef10e21fc12d6ba11a18cc9d6f78`，原始快照为 `c5be3932c28e22b46856356e321ad6ad61fb384ee370ee0143bff97f2bf45031`。

剩余观察预算试验已完成 **20/20** 局独立复判，全部共同有效。前 **17** 局的原始记录和复判行逐条一致，新增两局两臂均通过，最后一局仅 TypeScript 通过。TypeScript `bf0ff2d` **17/20（85.00%）**，同批原生 SkillNudge + streamICL **18/20（90.00%）**（**−5.00** 个百分点，1 胜、17 平、2 负）。原生环境复核 **226** 条候选工具执行收件。

原生目录 `ts-alfworld-spare-observation.ejAblnZc` 中，`independent-native.json` SHA-256 为 `85dfd6372a5e1a3da3319a4f4a0ed8d8da5d0ab5a3cb2e188fb02e02eb1e73ab`，原始 `run/alfworld.json` 为 `30ee52e67041256de3f41d0aaac2e6fad810d7d1acd42674b2bce808d37ea88f`。

短观察留下的字符现在会继续补给之前截短的观察，仍按原轨迹顺序交付相同工具输出的正文前缀。正常技能形成入口的回归用例在原实现只交付 **166/200** 字符，修复后交付 **200/200** 字符。TypeScript **68** 项、Python／跨语言 **451** 项和 **80** 个子测试通过。

24 用同一 TypeScript 回放入口复用上一轮已核验的 **120** 条 ALFWorld 和 **55** 条 OSBench 开发轨迹，原配置仍为每条轨迹 **2400** 字符、每条观察 **160** 字符。ALFWorld 在默认动作选择下补齐 **20** 条轨迹中 **30** 条观察的 **155** 个原文字符。搭配末步保留时，**20** 条轨迹中 **31** 条观察多交付 **160** 个原文字符，仍交付 **1133** 步和 **120/120** 条末步观察。OSBench 两种动作选择均逐轨迹一致。回执 `ts-action-trace-unused-spare-replay.c4ZbfNpC/result.jsonl` 的 SHA-256 为 `3cce33622cfbc1aa5d486a79ac80df8c83bc136e14a06fdf6423ce4994164353`。

24 在 `bf0ff2d` 冻结回移植上只替换历史工具观察的预算分配方法，得到 `7bcada8`。使用相同 **20** 局公开开发题序、原生 SkillNudge + streamICL、原生提示和共享生成限流。新进程已通过预检，等待原剩余预算对照完成后开始。计划 `ts-alfworld-unused-spare-native.uyEroSh9/plan.json` 的 SHA-256 为 `bdad638fe5ee6f8a3dee028fb23d1153fa6d196679c2484fa31acb0c6d82e0e2`。

剩余额度再分配候选 `7bcada8` 已复判 **5/20** 局。直接使用原生检查点重放 **65** 份工具收件，新增模型调用为 **0**。**5/5** 局共同有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **4/5（80.00%）**（0 胜、5 平、0 负）。上次剩余观察预算配置在同题五局的两侧成绩均为 **4/5**，两批候选和各自原生对照的判分逐局一致。完整冻结题单继续评分。

目录 `ts-alfworld-unused-spare-prefix5.GBA4JSga` 的 `verified.json` SHA-256 为 `8dcbebd970236c3d805248285617aaf303af6faaee48208a1a4e25f267d60f04`，原生检查点 `alfworld-snapshot.json` 为 `23851512be055d43abb94555cab0a3ce20cdf1c369807b0302b3b68da0b8343b`，同题复算 `summary.json` 为 `38f48b75b7ec218339cdb701bbbe3c1bbd47c30928d7dab60777333ce5b181df`。

剩余额度再分配候选 `7bcada8` 继续复判至 **12/20** 局，前 **5** 局原始回执及题序逐项一致。**12/12** 局共同有效，TypeScript **10/12（83.33%）**，同批原生 SkillNudge + streamICL **11/12（91.67%）**（**−8.33** 个百分点，0 胜、11 平、1 负）。上一轮剩余观察预算配置在相同十二局也是 **10/12 对 11/12**。两轮原生对照逐局同分，候选一局改善、一局退步。本次离线重放核对 **124** 份候选工具收件，新增模型调用 **0** 次。

`ts-alfworld-unused-spare-after12.LkOtCc0O` 的 `verified.json` SHA-256 为 `a3947c8454f6a480e82098846bd036aa9c29d9d7addeb99caeee2f2809ad3109`，`alfworld-snapshot.json` 为 `1e9957089d932352728730ad31b6f4df8a2321c0ce8ac30c3eb05e44404386fd`，同题汇总 `summary.json` 为 `9b5e14ca2a7563547dc15bb6369f7c48638b364cc09c8e9fa763c1db8610910e`。

剩余额度再分配候选 `7bcada8` 继续复判至 **15/20** 局。前 **12** 局原始回执及题序逐项一致，新增 **3** 局双方都通过。累计 **15/15** 对有效，TypeScript **13/15（86.67%）**、同批原生 SkillNudge + streamICL **14/15（93.33%）**（**−6.67** 个百分点，0 胜、14 平、1 负）。上轮剩余观察预算配置在同题上为 **12/15 对 14/15**。两个候选跨批比较为 2 胜、12 平、1 负，两个原生对照逐局同分。离线复判核对 **151** 份候选工具收件，新增模型调用为 **0**。

`ts-alfworld-unused-spare-after15.uzxKAZOF` 的 `verified.json` SHA-256 为 `ddb04f9867243229d4810eda5fe8b8a78ac4136c658dbc24936a3fba71e8ec56`，`alfworld-snapshot.json` 为 `b533240574f5d9aae1f5859b1742afb37949cce47e89badf0b95451010d5e606`，`summary.json` 为 `2f1a76580ca8de200c87ccefd39c1ab36a48bdeef253653bfa25459675466e97`。

剩余额度再分配配置 `7bcada8` 已完成全部 **20/20** 局独立复判，均共同有效。前 **15** 局原始回执逐条一致，离线复判共核对 **207** 份候选工具收件。TypeScript 与同批原生 SkillNudge + streamICL 各 **18/20（90.00%）**（1 胜、18 平、1 负）。在同题跨批复算中，候选由 **17/20** 升至 **18/20**（2 胜、17 平、1 负），两批原生对照逐局一致。目录 `ts-alfworld-unused-spare-native.uyEroSh9` 的 `independent-native.json` SHA-256 为 `e1504c4cd5299c4df6075ce8a5aa1ee570ab7de6c15fc74f86e5dcfec98fe999`，`run/alfworld.json` 为 `adcfc9973a44759a815f3daa22a75ef34bb03145d24d2520eb33ada5da9b29a7`。

对相同的 **120** 条 ALFWorld 和 **55** 条 OSBench 冻结轨迹，用实际 TypeScript 周期技能处理器复放逐字重复的工具观察。只替换原文与已交付片段均相同的后续观察，引用同一轨迹内仍完整显示的先前步骤，保留末步观察。逐条从引用还原，结果与原交付完全一致。ALFWorld 保留首尾时 **7/120** 条轨迹可压缩 **17** 处观察，累计节省 **1,442/263,537** 字符（**0.55%**）；其中 **5** 条轨迹还有未交付的动作。只保留前段时为 **9/120** 条、**16** 处、**1,353/263,535** 字符（**0.51%**）。OSBench 的 **55** 条轨迹、**148** 步无逐字重复观察。复放保持动作选材，新增模型调用为 **0**。此次测量用于优先选择能覆盖更多历史动作的选材方法。

目录 `ts-action-trace-repeat-audit.SGCMD2oM` 中，`result.jsonl` 与独立复跑的 `replay-result.jsonl` 逐字一致，SHA-256 均为 `475edf0e13430d19b20e4135345e3355104aae572ab3cae698f42f02829d1928`。复放代码 `audit.mts` 为 `59dd489bf0d3dcbefb0aae65c57b6d34e566ab6e105388677dd4b2426a24482c`。

#### 在固定预算内保留轨迹中段

TypeScript `action.skill_window.processor` 新增选配 `distribute_trace_steps`。当轨迹超出字符预算时，先保留首尾，再选取最大空档的中点。输出仍按动作发生顺序，原有工具观察截取规则继续生效。如果分布选材可容纳的步数更少，则使用首尾选材。完整可容纳的轨迹沿用原序。回归覆盖读取范围收窄和工具观察撤回。

24 用相同的 **120** 条 ALFWorld 和 **55** 条 OSBench 冻结轨迹，对照首尾选材与新选配。ALFWorld 更改 **43/120** 条轨迹，保留 **120/120** 条首步与末步。**168** 个此前未交付的步骤进入技能形成上下文，**149** 个此前已交付的步骤被替换，总计 **1,133→1,152** 步。每条轨迹最长内部缺口的总和由 **255** 步减至 **52** 步，三段均有入模动作的轨迹由 **113/120** 增至 **120/120**。字符总量 **263,537→263,531**。OSBench 两臂 **55** 条轨迹及 **148** 步逐字一致。此处测量技能形成输入，原生成功率待配对评估，新增模型调用为 **0**。

实验脚本与实际 SDK 的回放统计逐字一致。实际 SDK 回执 `ts-action-trace-span-sdk-replay.sZvT3p9k/result.jsonl` SHA-256 为 `7b365e872a60cb6df70707cf40860fc096b42e2135f925f3a5f5c2d4b8cc1706`，编译模块 `memory/plugins/experience.mjs` 为 `20ee213e0fdfb2a2ba0d43d4aa8b89f061678fc715e382e96d2d3a744e4fa4eb`。TypeScript **72** 项、Python／跨语言集成 **451** 项及 **80** 个子测试通过。

ALFWorld 原生配对在先前配置 `7bcada8` 上只回移植本策略和开启选配，冻结候选为 `ac106b4`。预检核对训练验证集摘要，确认此次 **20** 局的场景索引与用于回放的 **120** 条历史无交集。题序、同批原生 SkillNudge + streamICL、原生提示、模型、工具和共享限流沿用既有协议。控制器已通过零作答调用的准备检查，等待余量观察批次和周期技能复验完成。目录 `ts-alfworld-distributed-skill-traces.G1UNONxA` 下，`plan.json` SHA-256 为 `54013972f463275e45a41a926031efc4043bc0febdad82fe968aef32e0d0b24d`，`source.patch` 为 `c9e566512edf11e21d34381cd8a1732eefbde6f37b6b065727963b4a5c811b36`，`preflight.log` 为 `de139da8a1078165a8617adc26a3d17cdc0d15081ab8eb56d84b0ffb5b69682c`。

按轨迹区间选材的 ALFWorld 首次排队在余量观察批次退出后发现其前序目录引用错误，当时尚未发出原生作答。更正后以相同 `ac106b4`、原冻结协议和预检启动，已绑定周期技能复验的真实回执与进程。恢复目录 `ts-alfworld-distributed-skill-traces-v3.4lbEtzZn/plan.json` 的 SHA-256 为 `d10f506bd27a09202c0e0848d2bda995f655a4debfbec88fa021ad25dc58d83e`。

#### ALFWorld 原生评估收官对账

24 已启动收官对账，等待末步保留、剩余观察预算、剩余额度再分配三条 **20** 局队列及周期技能 **120** 局复验发布最终原生复判。控制器逐批核对实际题序、终态、原生评分行与不可变回执摘要。同题对比覆盖末步保留与原装配、两种观察预算实现，以及新旧 **120** 局周期技能装配。不同题序的成绩只按各自同批原生对照报告。对账复用已完成的原生作答和独立复判，模型调用为 **0**。

计划 `ts-alfworld-native-close-compare.XzaD3X05/plan.json` 的 SHA-256 为 `90b4a29fcd819b708cc683ebe009afdbd66eb13e1ad430a1c60f55166b674735`，同目录 `watch.py` 为 `d8f803b04740d6e7c5493d1feabc48e66539999d0b9d03f1fb441489b59222fd`。

收官对账已核对三项 **20** 局试验的最终原生快照和独立复判。各项使用 24 同环境原生 SkillNudge + streamICL。末步保留与其历史原装配使用同一题序，两种观察预算配置另用同一题序。

| TypeScript 选配 | 共同有效 / 计划 | 候选成功率 | 同批原生成功率 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 末步保留 `6a53dcf` | 20/20 | 13/20（65.00%） | 14/20（70.00%） | −5.00 | 1 / 17 / 2 |
| 剩余观察预算 `bf0ff2d` | 20/20 | 17/20（85.00%） | 18/20（90.00%） | −5.00 | 1 / 17 / 2 |
| 剩余额度再分配 `7bcada8` | 20/20 | 18/20（90.00%） | 18/20（90.00%） | 0.00 | 1 / 18 / 1 |

末步保留相对同题历史装配多通过 **1** 局，其原生对照少通过 **1** 局。剩余额度再分配较剩余观察预算多通过 **1** 局，两批原生对照 **20/20** 局逐题同分。对账新增模型调用 **0**。`ts-alfworld-native-close-compare.XzaD3X05/verified.json` SHA-256 为 `0f99150fc541a23806432133bc182a39c4749b21efe285ac4b896f9b944ba3b0`。

周期技能候选 `8e34ce2` 的 **120** 局批次已退出。原检查点保留 **44** 局提交，第 **45** 局（任务 **2091**）的双臂均已通过原生判分。该局更新候选记忆的 `sync_index` 抛出嵌入连接错误，双臂结果留在待提交记录。原始 `ts-alfworld-120-periodic-current.MKWt293N/run/alfworld.json` 的 SHA-256 为 `5520f22f27c91faefc1c30ec645a17e8592fc49ca6624571f710ff2c8edb0244`，同目录的 `run/alfworld.log` 为 `0c159f987a91097564766c38c55840b8ad076ee8b8b034a95f192bc1e20b23d6`。

隔离续跑已核对原候选提交、配置、任务序列、原生运行入口、辅助模型和共享准入，逐字复制检查点。续跑按原生恢复逻辑从前 **44** 局的形成归档重建候选记忆，复用第 **45** 局双臂作答，随后完成该局发布并继续原冻结题序。控制器正在等待原嵌入和重排服务通过合成输入检查，预检新增模型调用 **0**。`ts-alfworld-periodic-resume.HVm8xw7Q/plan.json` SHA-256 为 `3394d8f693571156a6461ba4181da3300e1c85248f9dc11e385fbd8db4786d8a`。

第 **1–44** 局已通过原生环境离线复判，逐局校验已提交双臂的行动、终局结果及 **579** 条候选工具执行收件。候选 **32/44（72.73%）**，同批原生 SkillNudge + streamICL **33/44（75.00%）**，差 **−2.27** 个百分点（3 胜、37 平、4 负）。第 **45** 局仍为待提交状态。本次复判新增模型调用 **0**，`ts-alfworld-periodic44-audit.NcWCJ9x5/independent-native.json` 的 SHA-256 为 `d3737fa08625dc3d13748ce8a407d513087430aa785cb5bcf3642802e5d16af2`。

跨轮次对账起初把两套采样器的源码摘要当作同一字段。修订后分别从原提交核验两个采样器摘要，再逐项核对冻结面板、任务顺序及原生协议。旧 `32727c2` 同题前缀候选和原生均为 **35/44**。相对旧轮次，当前候选为 **1 胜、39 平、4 负**，原生对照为 **0 胜、42 平、2 负**。修订对账 `ts-alfworld-periodic44-reconcile.QtSNHg3T/verified.json` 的 SHA-256 为 `52cfa5fd2612808af562a3706ef0582a4817598787e24e6a602035787fd6b440`。独立控制器 `ts-alfworld-periodic-final-audit.wqRpiyeF` 已绑定修订对账和原生复判，等待续跑完成，届时验证前 **44** 局和第 **45** 局双臂作答的承接关系，再从原生环境重放后 **76** 局。

### TypeScript DBBench 开发前缀独立复核（2026-12-28）

24 上以 `ecb9f19` 的 TypeScript 内置 `qwen38-27b@2.0.1` 运行冻结的 151 题公开开发序列。独立 MySQL 重放已审计先落盘的 **137/137** 个共同有效配对，涵盖 **274** 条轨迹、**1,126** 次动作和 **845** 条执行收件。候选 **106/137（77.37%）**，同批原生 SkillNudge + streamICL **102/137（74.45%）**，差 **+2.92 个百分点**，逐题 **8 胜、125 平、4 负**。下节记录同一序列的全量结算。

回执目录 `ts-dbbench-prefix-audit.8VwGmCQ6`。已复核的 `prefix.json` SHA-256 为 `323457e8e30d0f34b3b5dbe1e56436524027bb907267f61392604af1a01ea6cf`，`independent-prefix.json` 为 `80fb6b7748663cdf5870595a0c203219e68604aee3f12da67ee4dd0a6e08f2a2`。复核器 `0a538ca` 已确认这 137 对轨迹与继续写入后的原回执逐条一致。全量收尾使用同一复核器和前缀回执。

### TypeScript DBBench 151 题开发池结算（2026-12-28）

24 上的同环境配对完成全部 **151/151** 题，排除 **0** 对。候选为 `ecb9f19` 的 TypeScript 内置 `qwen38-27b@2.0.1`（Node v24.11.0）。两臂以 `2026-W53` 冻结开发序列从空状态运行，沿用原生行动提示和 MySQL 8.0.44 环境判分。

| 指标 | 共同有效 / 计划 | BestMemory TS | 同批原生 SkillNudge + streamICL | 差值 | 逐题胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生成功率 | 151 / 151 | 116/151（76.82%） | 113/151（74.83%） | +1.99 个百分点 | 8 / 138 / 5 |

本轮内置预设达到项目内 SOTA。两侧差异的双侧精确 McNemar 检验 `p=0.5811`。候选的 151 次召回 P50／P95 为 **2.57／3.89 秒**。正式留出保持封存。

- 独立重放核对了 **302** 条行动轨迹、**1,258** 次动作和 **945** 条执行收件。复核器先核对 137 个冻结配对与全量快照逐条一致，再从同一 MySQL 夹具复核剩余 14 对。全量复核没有触发结果行顺序重试。
- 全量文件 `ts-dbbench-prefix-audit.8VwGmCQ6/full.json` 的 SHA-256 为 `dd7c34934c521a45863a36511f66123e7c426b20e584cc9fad9395876807ed64`，独立复核 `independent-full.json` 为 `cc8bb73ade6332517ed0698b443977f4dbd6b4ff63ccf9e15a4d54142ad8b251`。实际装配摘要为 `03f954c199f8375233e930350b2ba508031e01419988216bd447c6d565ba249f`。

原调度的自动复判使用 Omni Python 环境，因缺少 AgentRL 导入失败。单独使用已固定的 DBBench Python 环境和原 MySQL 镜像，从头复判同一份 SHA-256 的全量快照，通过 **302** 条轨迹、**1,258** 次动作和 **945** 条执行收件复核。再次得到 **116/151 对 113/151**、**8 胜、138 平、5 负**。两份复判对应同一批 **151** 个配对。`ts-dbbench-native-audit-frozen-env.XZN9hHWD/verified.json` SHA-256 为 `7f2a4c2fe39ad506d57aaf85a0e03a78c17e2daf191691bd89f5ca3dfb94b46f`。

组 **85** 的原生 MAGE 完成第一步后遇到本机商品服务拒绝连接，原生运行退出码为 **1**，没有共同评分回执。故障前保留 **33** 份网关收件。组 **85** 的隔离补跑已使用原冻结题、模型、预算与共享限流通过预检，原生运行契约逐字一致。目前等待候选臂有效回执，原队列及前置补跑释放商店后再运行。

原故障 `ts-shopping-mage-qwen201-950d17e-guc_9y2j/mage-085.log` 的 SHA-256 为 `a0bc835cff6694a5224ed04b3696011d796f1fb782235a422c9c845bafe3dcef`。补跑 `ts-shopping-mage-group085-recovery.tap1sjj8/intent.json` 为 `843cd2f28f70297c59a8ce29f0dd30923abbd681ea6c003df1a47253ba1161b3`，同目录 `preflight-085/contract.json` 为 `181beac862dc784dbb9e9c4a22841ec26c6a3a3f556716a8529fd02c31eb64bc`。

原生 MAGE 的组 **148、64、17、134、29** 在本机商店交互中均以 `Connection refused` 退出，五组原始原生收件均无完整可计分配对。隔离控制器按原开发题序核对每组终态日志及契约摘要，五组预检契约与原件逐项一致。调度等待现有商店任务和候选恢复收尾，随后对具有有效冻结候选归档的组重新运行原生 MAGE。使用带商店进程退出记录的原生入口。调度 `ts-shopping-mage-store-failures-recovery.BwmlTl1I/intent.json` 的 SHA-256 为 `0a7762d9cd1cd96b435026f11d8f5a18c23d4baec94372e37077ba44467ab288`。

### TypeScript OSBench 冻结前缀独立复核

24 在 `ecb9f19` 上运行 TypeScript 内置 `qwen38-27b@2.0.1`。从 150 道冻结开发题中固定最先落盘的 **21** 道，按同一 `2026-W53` 题序在离线 Docker 环境重放 **42** 条原生轨迹，核对 **180** 次动作及全部官方判分。**21/21** 对共同有效，TypeScript 和同批原生 SkillNudge + streamICL 均为 **20/21（95.24%）**，逐题 **0 胜、21 平、0 负**。

逐字复现 **1/42** 条轨迹。其余 41 条的工具观察正文有变化，工具消息边界、终局状态和环境奖励均与原回执一致。全量 150 题继续运行。

`ts-osbench-native-prefix-audit.y29NMBrv/os-snapshot.json` 的 SHA-256 为 `a325e2014d7d43b6b2cdc7035a9fe203a2dc34f089327834bd5245dec5f3f4d1`，独立复核 `verified.json` 为 `c82c191712037be3d39c5441af78443f10bc345c052e06c5be27c01768b1d11b`。

将原冻结前缀扩至 **26/150** 题，使用同一复核器在离线 Docker 环境重放 **52** 条轨迹与 **219** 次动作。**26/26** 题均共同有效，TypeScript 与 SkillNudge + streamICL 均为 **25/26（96.15%）**，逐题同分。**1/52** 条轨迹逐字复现，其余轨迹的工具观察正文有变化，工具消息边界、终局状态和环境奖励复算一致。

`ts-osbench-native-prefix-expanded.vzunGTDx/os-snapshot.json` SHA-256 为 `a721a1a99b906405a3aab868ce470675d24875b70513d706992daa633fd05d80`，同目录的 `verified.json` 为 `65b22205eb130fc0bdc69cc565277765fef8a1bd8d0962f1b3e7f32a6b641225`。

扩大到 **42/150** 题后，离线 Docker 重放覆盖 **84** 条轨迹、**342** 次动作，**42/42** 对共同有效。TypeScript **40/42（95.24%）**，SkillNudge + streamICL **41/42（97.62%）**，相差 **−2.38** 个百分点，逐题 **0 胜、41 平、1 负**。**2/84** 条轨迹逐字复现，两侧所有任务的终局与环境分数均和原回执一致。唯一差异出现在第 35 题，起始记忆分别为 **42,557** 和 **9,410** 字符。

`ts-osbench-native-prefix-42.QEjeFhYk/os-snapshot.json` 的 SHA-256 为 `57e781ee0b739100c53af807c3181b1744d9f7e7fce5a0bb5eafb20521c67e5b`，同目录的 `verified.json` 为 `0289e3803f805d4524df59d44edd84ecb38cbb0dae6f58e4b53abf2d06324821`。

同一冻结前缀扩大到 **48/150** 题，前 42 对原始记录逐条一致。离线 Docker 重放了 **96** 条轨迹和 **394** 次动作，两侧终局与原生环境评分均一致。**48/48** 对共同有效，TypeScript **45/48（93.75%）**，SkillNudge + streamICL **46/48（95.83%）**，相差 **−2.08** 个百分点，逐题 **0 胜、47 平、1 负**。**2/96** 条轨迹逐字复现。

`ts-osbench-native-prefix-next.0yBYxkzh/os-snapshot.json` 的 SHA-256 为 `001fcec94eaa27acaac58baa6319f112ae3d7af923fa9e544c64f9fc95dff614`，同目录的 `verified.json` 为 `0076b7db1e63050d374551ed132e54df708943938beb1bc416f48ca4ec45cdb6`。

冻结前缀扩大到 **62/150** 题，前 48 条原始记录逐条一致。沿用评估原件绑定的 AgentRL Docker 运行时及依赖版本，离线重放 **124** 条轨迹和 **508** 次动作，**4** 条轨迹的工具观察逐字一致，所有终局状态和原生环境奖励一致。**62/62** 对共同有效，TypeScript **58/62（93.55%）**，SkillNudge + streamICL **59/62（95.16%）**，相差 **−1.61** 个百分点（0 胜、61 平、1 负）。`ts-osbench-native-audit-frozen-env.WNPEFYmi/os-snapshot.json` 的 SHA-256 为 `2f5106506918db1a97e5497aa63855eb92308cb9de97a8fcdcbd011b4501288f`，同目录 `verified.json` 为 `667039588c94a1476307469c1e54aeda1960e1a9904baec918b169ce1921be47`。

24 已挂载全量复判进程 `ts-osbench-full-frozen-audit-watch.PsHXozvV`。进程核对前 62 条轨迹逐条一致，在记录完整 **150** 题后使用同一 AgentRL 环境离线复判。启动核验时原评分进程仍在运行，已落盘 **63/150** 题。

同一冻结前缀继续扩至 **65/150**，前 62 条原始记录逐条一致。离线 Docker 重放 **130** 条轨迹和 **531** 次动作，全部终局与环境评分一致，**4** 条轨迹逐字复现。**65/65** 对共同有效，TypeScript **59/65（90.77%）**，SkillNudge + streamICL **60/65（92.31%）**，差 **−1.54** 个百分点，逐题 **0 胜、64 平、1 负**。复核目录 `ts-osbench-native-prefix-followup.irsZUr4j` 的 `os-snapshot.json` SHA-256 为 `d9e04b156c1881bc08d5e4cd492ae4418f960e4aa8e49f4826073bada9461924`，`verified.json` 为 `c4befd01b5da4fd046c23cb11c2fb7bc4ed2d31e0c94b90f9afdf2e1b4ccaa41`。

同一冻结前缀复判至 **69/150** 题，前 **65** 条原始记录逐条一致。离线重放 **138** 条轨迹、**559** 次动作，**5** 条轨迹逐字复现。**69/69** 对共同有效，TypeScript **63/69（91.30%）**，同批原生 SkillNudge + streamICL **64/69（92.75%）**，相差 **−1.45** 个百分点（0 胜、68 平、1 负）。独立复核 `ts-osbench-native-prefix-followup.n7QaWkPG/verified.json` 的 SHA-256 为 `2db64f533a28a38007cf64307cbc665b9a639e982dfaee336d3da2cb953a97f9`。

#### 周期技能向 OSBench 迁移

24 在与内置预设批次相同的 SDK 提交 `ecb9f19` 上，加载 ALFWorld 开发池 **94/120 对 92/120** 一轮使用的周期技能配置。配置文件和实际装配 settings SHA-256 均与 ALFWorld 批次一致。周期处理器每五条有环境反馈的轨迹归纳技能，候选使用此前可见的轨迹和环境反馈。两臂从空状态执行原 `2026-W53` **150** 道冻结开发题，对照为同期原生 SkillNudge + streamICL。原生提示、环境、共享模型、**48,000** 字符预算和 **160** 条证据上限沿用内置预设批次。

周期技能配置转移批次首 **4/150** 题已复核，同批候选与原生 SkillNudge + streamICL 均为 **4/4**（0 胜、4 平、0 负）。用原镜像重放 **8** 条原生轨迹、**33** 次动作，终局和环境判分一致，工具观察正文均有变化。复核 `ts-osbench-windowed-skills-prefix-audit.mmxajWEB/verified.json` 的 SHA-256 为 `a813605945908d3b064add85de50596cda07a08cd78bc5bb0cd426bd84d9f748`。

本地通过 **3** 项 TypeScript Bridge 测试和 **1** 项周期技能形成、召回及交付测试。24 在离线预检中核对了全量题序、实际 TypeScript 装配和原生协议。真实运行首份检查点已写出，装配通过同一校验。首个达到 **20** 道已提交题的快照及整批完成后的回执分别进入独立原生重放。

回执目录 `ts-osbench-windowed-skills-transfer.3SVMEZAd` 的 `plan.json` SHA-256 为 `76404397d9e8cb554b86aa0c24c610f6877d0a85730e81cc5b98c4dfc8d7dcba`，`assembly.json` 为 `389a0c66bf85f70b5b6bc72f5313012bdce0ba0f40ee1f7d755c06b2acbfd0da`。SDK 默认成绩继续归属各自批次。

周期技能批次首 **20/150** 题完成独立复判。**20/20** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 均为 **18/20（90.00%）**，逐题 **0 胜、20 平、0 负**。以原 Docker 镜像重放 **40** 条轨迹和 **172** 次动作，终局及环境判分一致。默认装配批次的同序前 20 题两臂各 **19/20**，两个批次的原生对照独立作答。周期技能复核 `ts-osbench-windowed-skills-transfer.3SVMEZAd/prefix/verified.json` 的 SHA-256 为 `bb8dc65675057b7e28b0cb3dddda042cbf12e041704dba0ef17cc3e931b70433`。

OSBench 复判器现支持从同一冻结协议继承已经复核的连续前缀。它核对先前回执和复判器摘要、逐题的轨迹原件与判分、双臂动作总数，随后在原隔离环境重放新增轨迹。新审计 `ts-osbench-incremental-audit.DXYC5BL8` 已固定默认装配 **92/150** 与周期技能 **29/150** 的已落盘前缀，分别核对此前 **69** 和 **20** 题，随后只重放新增 **23** 和 **9** 个配对。计划 `plan.json` SHA-256 为 `38e238e1da62ba55b80cda73e701c5746e3d0e594fbec2ec847bbd978cd592f4`。评估契约 **166** 项测试与 **27** 项子测试通过。

复判已完成。默认装配前 **92/150** 题有 **91** 对共同有效，候选 **83/91（91.21%）**，同批原生 SkillNudge + streamICL **85/91（93.41%）**，差 **−2.20** 个百分点（0 胜、89 平、2 负）。复用原 **138** 条已复核轨迹，新增重放 **45** 条有效轨迹和 **177** 次动作。另 **1** 对缺少一侧有效判分，保留在计划和已提交分母内。周期技能前 **29/150** 题全部有效，候选和同批原生对照均为 **27/29（93.10%）**，逐题持平。复用原 **40** 条轨迹，新增重放 **18** 条轨迹和 **74** 次动作。

独立复判目录 `ts-osbench-incremental-audit.DXYC5BL8` 中，`default/verified.json` SHA-256 为 `14adc77a0578f6a7a7c2a8cc600e83fff84e1a1f69bb783ba57fe9b4c286f797`，`windowed-skills/verified.json` 为 `2315785f45154bb1fe4fac705c9815e410658fbdc6907dfdb60fa7c9e793eed5`。

两套冻结队列继续推进后，默认装配复判至 **94/150** 题，**93** 对有效，候选 **85/93（91.40%）**，同批原生 SkillNudge + streamICL **87/93（93.55%）**，差 **−2.15** 个百分点（0 胜、91 平、2 负）。另 **1** 对缺少一侧有效判分。周期技能批次至 **31/150** 题，**31/31** 对有效，两臂均为 **29/31（93.55%）**，逐题持平。默认装配复用前 92 题已验证回执，新重放 **4** 臂及 **18** 次动作。周期技能复用前 29 题，新重放 **4** 臂及 **16** 次动作。两批新增的 4 对中，候选和原生对照均成功。

本轮独立复判目录为 `ts-osbench-incremental-after092-029.xlutlpqh`。`plan.json` SHA-256 为 `79738009be4ddeea1f596910ec3426bee4404bdad76ba509f71b977dbe9d6f22`，`default/verified.json` 为 `b3b9c167747e6d6a953687c6f2341c4cdcec3595c4d1822647095ac6cab7808d`，`windowed-skills/verified.json` 为 `491a58bba38770b85634a7c5babfab944817ccc8db5e10694cb8729d49e1a3eb`。

下一次增量复判对默认装配前 **94** 题和周期技能前 **31** 题逐条核对回执，再用原 Docker 环境分别重放 **10／8** 条新增轨迹和 **33／34** 次动作。默认装配复判至 **99/150** 题，**98** 对共同有效，TypeScript **90/98（91.84%）**，同批原生 SkillNudge + streamICL **92/98（93.88%）**，相差 **−2.04** 个百分点（0 胜、96 平、2 负）。原先一对无效记录仍计入计划分母。周期技能复判至 **35/150** 题，**35/35** 对有效，TypeScript **32/35（91.43%）**，同批原生对照 **33/35（94.29%）**，相差 **−2.86** 个百分点（0 胜、34 平、1 负）。

独立复判目录 `ts-osbench-incremental-after094-031.OzSbMzm0` 中，`plan.json` SHA-256 为 `62beb9e298749c6445d4354b883a707756d268ce8fe586089e375570d23603fb`，`default/verified.json` 为 `8cdd96055f4a49cdf3c6dd3744db06974fc425ad39fcd332e4e890a8c3458bb3`，`windowed-skills/verified.json` 为 `9658ffb26fa17fb4801ac25ecc820f9ac614508c190db7884cdf2684a37035af`。

默认装配进一步复判至 **102/150** 题，**101** 对共同有效，TypeScript **92/101（91.09%）**，同批原生 SkillNudge + streamICL **94/101（93.07%）**，相差 **−1.98** 个百分点（0 胜、99 平、2 负）。周期技能批次至 **37/150** 题，**37/37** 对有效，TypeScript **34/37（91.89%）**，同批原生对照 **35/37（94.59%）**，相差 **−2.70** 个百分点（0 胜、36 平、1 负）。在核对原 **99／35** 题的回执后，用原 Docker 环境复放 **6／4** 条新增轨迹和 **26／18** 次动作。

独立复判 `ts-osbench-incremental-after099-035.gRP4pqyK/plan.json` 的 SHA-256 为 `6707ba5179e8182b80b89514f8f5664d7fb627dc8a73e7fb364cfc6d8a44def2`，`default/verified.json` 为 `a34658a3f77b0652c46faaa5fee84c6494841cbc76e88c9b29268d217982db0e`，`windowed-skills/verified.json` 为 `662c159db36735df7aa20085b5f49053b2e42e4a6be06053645eb644197913b7`。

周期技能批次独立复判至 **42/150** 题，前 **37** 题的原生轨迹和判分逐条一致。新增 **5** 对均共同有效且两臂都成功。在原 Docker 环境重放新增 **10** 条轨迹和 **41** 次动作。累计 **42/42** 对有效，TypeScript **39/42（92.86%）**，原生 SkillNudge + streamICL **40/42（95.24%）**，差 **−2.38** 个百分点（0 胜、41 平、1 负）。

复核目录 `ts-osbench-skills-audit-after037.egxBHDDt` 中，`plan.json` 的 SHA-256 为 `ef8604933dc489beb5510079968bc5612df379edb7f42d110b8aa2428c9155f4`，`windowed-skills/verified.json` 为 `efeb4dd19dd9387424c1737ae6594dc11294a5b49d65b905b73dbbf666f670b3`，原始快照 `windowed-skills/os-snapshot.json` 为 `fefcffa08baf856c32b8d704e271840fd1a16474339e73c785da6e4e86f7d540`。

默认装配已独立复判 **106/150** 题。原 **102** 题回执逐条一致，新增 **4/4** 对共同有效且两臂均通过。原 Docker 环境重放新增 **8** 条轨迹和 **34** 次动作。累计 **105** 对共同有效，TypeScript **96/105（91.43%）**，同批原生 SkillNudge + streamICL **98/105（93.33%）**，差 **−1.90** 个百分点（**0 胜、103 平、2 负**）。另 **1** 对无效。

复核目录 `ts-osbench-default-audit-after102.T6L802vj` 中，`plan.json` 的 SHA-256 为 `161fb8e3027ea1109a8ca956d99fce41b2e2dbedcb228896b707a36e0b8d16d0`，`default/verified.json` 为 `a3f3d05aa2e85d4e8de2528cadb083445af0bfc44532474e76f85f4d820def31`，`default/os-snapshot.json` 为 `dca6c638d7caa0cee6eb0d9b3a8180cd3a84c64f4dbfba299f0296d8863e1484`。

默认装配随后独立复判至 **107/150** 题，前 **106** 题原始轨迹逐条一致。新增一对均通过，重放了两条原生轨迹的 **8** 次动作。累计 **106** 对共同有效，TypeScript **97/106（91.51%）**，同批原生 SkillNudge + streamICL **99/106（93.40%）**，差 **−1.89** 个百分点（0 胜、104 平、2 负）。复核 `ts-osbench-default-audit-after106.0EEMF7Hp/default/verified.json` 的 SHA-256 为 `536504ff3d60737ee343a528ddc9b452d8f6efd8718046d68114cee0fa5f4672`。

周期技能批次已复判 **43/150** 题，前 **42** 题的原始快照和判分沿用已核验版本。新增一对两臂均通过，原 Docker 环境重放 **2** 条轨迹和 **9** 次动作。累计 **43/43** 对共同有效，TypeScript **40/43（93.02%）**，同批原生 SkillNudge + streamICL **41/43（95.35%）**，差 **−2.33** 个百分点（0 胜、42 平、1 负）。复核 `ts-osbench-skills-audit-after042.vvwHWQ9R/windowed-skills/verified.json` 的 SHA-256 为 `9287e73d5cca3691d7b015c65016c7a48762a6e150d247f6c3256f722155f724`，对应分片快照为 `e121f65c3f2d355786b627cf9c9072d28e04739e86d0b968af45ff5f91b30750`。

周期技能再复判一对，前 **43** 题的原生轨迹逐条一致。第 **44** 对两臂均通过，重放 **2** 条轨迹及 **9** 次动作。累计 **44/44** 对共同有效，双方为 **41/44（93.18%）对 42/44（95.45%）**，差 **−2.27** 个百分点（0 胜、43 平、1 负）。复核 `ts-osbench-skills-audit-after043.uRwiZBjL/windowed-skills/verified.json` 的 SHA-256 为 `bd356253789f821225efd21beda058371f5df502bfdec63a9e509839e48f7c4e`，对应快照为 `58e12c3d417efccfca02cb9a1e2ed069bd23c6239fa35f531841ae023d60481c`。

默认装配进一步复判前 **109/150** 题，原 **107** 对原始轨迹逐条一致。新增两对两臂均通过，原 Docker 环境重放 **4** 条轨迹和 **12** 次动作。累计 **108** 对共同有效，双方为 **99/108（91.67%）对 101/108（93.52%）**，差 **−1.85** 个百分点（0 胜、106 平、2 负）。复核 `ts-osbench-default-audit-after107.Qw6hHrUg/default/verified.json` 的 SHA-256 为 `8296fa464776080865c6162028d0d077d4358005b7636c0ef987f35676ae9f26`，对应快照为 `d8b21c24cd15bc497da594bf9dca231b6027cdf1902db9e15e1ca560439eae80`。

默认装配已复判前 **110/150** 题，前 **109** 题原始轨迹逐条一致。新增一对均通过，重放 **2** 条原生轨迹和 **7** 次动作。累计 **109** 对共同有效，TypeScript **100/109（91.74%）**，同批原生 SkillNudge + streamICL **102/109（93.58%）**，按未舍入分数相差 **−1.83** 个百分点（0 胜、107 平、2 负）。独立复核 `ts-osbench-default-audit-after109.cmwcnyKJ/default/verified.json` 的 SHA-256 为 `6b550db9e106e464c1f5f669e8a3203f8543f8f13d14bb1330fd8dc0fdd059d5`，对应快照为 `44d67f5e1199d6df89f8b77230a8e7ef437ad5f25c5f9d792e29211f0da3ebc2`。

默认装配前 **111/150** 题已独立复判。前 **110** 条轨迹逐条一致，新增 **1** 对两臂均通过，重放了 **2** 条轨迹和 **8** 次动作。**110** 对共同有效，TypeScript **101/110（91.82%）**，同批原生 SkillNudge + streamICL **103/110（93.64%）**，差 **−1.82** 个百分点（0 胜、108 平、2 负）。复核 `ts-osbench-default-audit-after110.evbdpsaN/default/verified.json` SHA-256 为 `d464bb9524800d1d5278ac1ac771002ed38472aec8597ae247e85e5d605452a6`。

默认装配前 **112/150** 题已独立复判，前 **111** 题的冻结前缀回执逐条一致。新增一对两臂均通过，重放 **2** 条轨迹和 **5** 次动作。**111** 对共同有效，TypeScript **102/111（91.89%）**，原生 SkillNudge + streamICL **104/111（93.69%）**，差 **−1.80** 个百分点（0 胜、109 平、2 负）。复核 `ts-osbench-default-audit-after111.I8o8sgme/default/verified.json` SHA-256 为 `83ad009eb517ca4427f7eccd90e4f97fc23622a91d37ff12217808b73436f18f`。

默认装配前 **115/150** 题已独立复判，前 **112** 题的冻结前缀回执逐条一致。新增三对两臂均通过，重放 **6** 条轨迹和 **25** 次动作。**114** 对共同有效，TypeScript **105/114（92.11%）**，原生 SkillNudge + streamICL **107/114（93.86%）**，差 **−1.75** 个百分点（0 胜、112 平、2 负）。复核 `ts-osbench-default-audit-after112.r25zq3u3/default/verified.json` 的 SHA-256 为 `defe79b399f4051ccc25d231941bae94ce5d60e661569c84efe41f6c9b6c1d06`。

默认装配已独立复判 **117/150** 题，前 **115** 题原始回执逐条一致，新增重放 **4** 条轨迹和 **16** 次动作。**116** 对共同有效，TypeScript **106/116（91.38%）**，原生 SkillNudge + streamICL **108/116（93.10%）**，差 **−1.72** 个百分点（0 胜、114 平、2 负）。周期技能装配复判至 **54/150** 题，前 **53** 题一致，新增重放 **2** 条轨迹和 **9** 次动作。**54/54** 对共同有效，双方 **50/54 对 51/54**，差 **−1.85** 个百分点（0 胜、53 平、1 负）。默认复核 `ts-osbench-default-audit-after115.wjWs5HaP/default/verified.json` SHA-256 为 `4188c349096187e99f7ffc6cc615c2cb9125cb1dfb495bbab4d7be2612298344`，周期技能复核 `ts-osbench-skills-audit-after053.bomJ6ERv/windowed-skills/verified.json` 为 `59eadef68443549e01dd4f1bc420ba1f2fca154a084d74cb6de75abdd46a17b1`。

默认装配复判至 **118/150** 题，前 **117** 题原始回执逐条一致。**117** 对共同有效，TypeScript **107/117（91.45%）**，原生 SkillNudge + streamICL **109/117（93.16%）**，差 **−1.71** 个百分点（0 胜、115 平、2 负）。周期技能装配复判至 **55/150** 题，前 **54** 题一致，**55/55** 对有效，双方 **51/55 对 52/55**，差 **−1.82** 个百分点（0 胜、54 平、1 负）。两批各新增重放 **2** 条轨迹和 **8** 次动作。默认复核 `ts-osbench-default-audit-after117.qYmolMwz/default/verified.json` 的 SHA-256 为 `1e13e4981da87daa36da7c22d936f577ed0ce8d9f45272e62cca39dfbaa80d88`，周期技能复核 `ts-osbench-skills-audit-after054.js1lVURL/windowed-skills/verified.json` 为 `f28a05bfa3efb8e77e5c2b20a0d54226d3439c4fad663c2ece3db3c6d2116f9f`。

默认装配复判至 **119/150** 题，前 **118** 题原始回执逐条一致，新增重放 **2** 条轨迹及 **7** 次动作。**118** 对共同有效，TypeScript **108/118（91.53%）**，原生 SkillNudge + streamICL **110/118（93.22%）**，差 **−1.69** 个百分点（0 胜、116 平、2 负）。复核 `ts-osbench-default-audit-after118.vyVcY9rJ/default/verified.json` 的 SHA-256 为 `0a70e45fca3cdd2e3a3e46f13c8138ea153fda9425d4941a29f0b021982da9a3`。

默认装配复判至 **123/150** 题，前 **119** 题原始回执逐条一致，新增重放 **8** 条轨迹及 **29** 次动作。**122** 对共同有效，TypeScript **110/122（90.16%）**，原生 SkillNudge + streamICL **113/122（92.62%）**，差 **−2.46** 个百分点（0 胜、119 平、3 负）。复核 `ts-osbench-default-audit-after119.ffPY8VAo/default/verified.json` SHA-256 为 `b59b4bceddf90ad51948378a08bf57479fe93874f6421a2ba88c10caba06a5e5`。

默认装配复判至 **125/150** 题。前 **123** 题原始回执逐条一致，新增两题两侧均通过，重放 **4** 条轨迹、**16** 次动作。累计 **124** 对共同有效，TypeScript **112/124（90.32%）**，同批原生 SkillNudge + streamICL **115/124（92.74%）**，差 **−2.42** 个百分点（0 胜、121 平、3 负）。复核 `ts-osbench-audit-after123-060.WvcTzSrb/default/verified.json` SHA-256 为 `536e916dc192c3621a3821f9774b85bc307ba47d3ad3ae21032e7e1d894e3125`。

周期技能装配复判至 **56/150** 题。前 **55** 题原始回执一致，新增重放 **2** 条执行轨迹和 **6** 次动作，两臂均答对。**56/56** 对共同有效，TypeScript **52/56（92.86%）**，同批原生 SkillNudge + streamICL **53/56（94.64%）**，差 **−1.79** 个百分点（0 胜、55 平、1 负）。复核 `ts-osbench-skills-audit-after055.IL6sxT67/windowed-skills/verified.json` 的 SHA-256 为 `f999681517a1d2bc156446dddf6d22f065c9a05c29203449e3bf0a0d6312f7f4`。

周期技能装配复判至 **58/150** 题。前 **56** 题原始回执一致，新增两对双方通过，重放 **4** 条轨迹和 **17** 次动作。**58/58** 对共同有效，TypeScript **54/58（93.10%）**，同批原生 SkillNudge + streamICL **55/58（94.83%）**，按未舍入分数差 **−1.72** 个百分点（0 胜、57 平、1 负）。复核 `ts-osbench-skills-audit-after056.zXHACkNc/windowed-skills/verified.json` 的 SHA-256 为 `db3eac5c0a414ed4ae5452e89047f78840463e041478ada208136ff56f1c6912`。

周期技能装配复判至 **60/150** 题，前 **58** 题回执逐条一致，新重放 **4** 条轨迹和 **19** 次动作。**60/60** 对有效，候选 **55/60（91.67%）**、原生 SkillNudge + streamICL **56/60（93.33%）**，差 **−1.67** 个百分点（0 胜、59 平、1 负）。复核 `ts-osbench-skills-audit-after058.gIoi5N9T/windowed-skills/verified.json` SHA-256 为 `f699f63e06c572147dfc67199a9ef18fd82bf233fc36cc0f4c16894ba7f8cdaa`。

周期技能装配复判至 **63/150** 题。前 **60** 题原始回执逐条一致，新增三题逐题持平，重放 **6** 条轨迹、**24** 次动作。**63/63** 对有效，TypeScript **57/63（90.48%）**，同批原生 SkillNudge + streamICL **58/63（92.06%）**，差 **−1.59** 个百分点（0 胜、62 平、1 负）。复核 `ts-osbench-audit-after123-060.WvcTzSrb/windowed-skills/verified.json` SHA-256 为 `3b87d7d320fef6e7c6336513bac5edc025c220add186aa37f1892876408e736c`。

默认装配已独立复判 **134/150** 题，前 **125** 题原始记录逐条一致。新增重放 **18** 条轨迹和 **77** 次动作，累计 **133** 个有效配对，TypeScript **119/133**，同批原生 SkillNudge + streamICL **120/133**（2 胜、128 平、3 负）。周期技能装配已独立复判 **73/150** 题，前 **63** 题逐条一致，新增重放 **20** 条轨迹和 **73** 次动作。**73/73** 对有效，TypeScript **65/73**，同批原生对照 **66/73**（1 胜、70 平、2 负）。复核目录 `ts-osbench-audit-after125-063.z7nBQ1P8` 中，`default/verified.json` SHA-256 为 `d3b1157da3bd01e72029ce64be00671af32b12924d911681e1b60b43607d2875`，`windowed-skills/verified.json` 为 `db79818a35ca365a425d64c4b8e1932407a69d3e85a71f0369897335be445c7e`。

默认装配复判至 **138/150** 题，前 **134** 份记录保持一致，新增重放 **8** 条轨迹与 **34** 次动作。共同有效 **137** 对，TypeScript **121/137** 对原生 SkillNudge + streamICL **122/137**。周期技能装配复判至 **77/150**，前 **73** 份记录保持一致，新增重放 **8** 条轨迹与 **35** 次动作。**77/77** 对有效，**69/77 对 70/77**。复核目录 `ts-osbench-audit-after134-073.QGB8m01f` 的 `default/verified.json` SHA-256 为 `eac672fb8422fb68999c5c784946de59563281be200f4e4a5b62418254585b0b`，`windowed-skills/verified.json` 为 `17c06706ae6a8fc0d99b02c80145fb3022c88e3e989257a79944a63d0d0a0ba9`。

默认装配复判至 **140/150** 题，前 **138** 份记录保持一致，新重放 **4** 条轨迹和 **16** 次动作。**139** 对共同有效，TypeScript 与原生 SkillNudge + streamICL 各 **123/139**（3 胜、133 平、3 负）。周期技能装配复判至 **78/150**，前 **77** 份记录保持一致，新重放 **2** 条轨迹与 **7** 次动作。**78/78** 对有效，**70/78 对 71/78**（1 胜、75 平、2 负）。复核目录 `ts-osbench-audit-after138-077.cagQXzhN` 的 `default/verified.json` SHA-256 为 `eebaa904f31c430073d60151271c033b7517217ade54ad609b422847a2c87d15`，`windowed-skills/verified.json` 为 `4fc8b36d0f61ff4c3bbbca0b7abeebf91c010835c4347640ce6fb5fe56f081e2`。

周期技能批次前 **45/150** 题已复判。前 **44** 条轨迹逐条一致，新增 **1** 对两臂均通过，重放了 **2** 条轨迹和 **9** 次动作。**45/45** 对共同有效，TypeScript **42/45（93.33%）**，原生对照 **43/45（95.56%）**，按未舍入分数相差 **−2.22** 个百分点（0 胜、44 平、1 负）。复核 `ts-osbench-skills-audit-after044.lnHvnDQw/windowed-skills/verified.json` SHA-256 为 `a4c85e6a9ce66e46bb326593f351b8203f0a875d0038b6b09f0398b76ccd4c66`。

周期技能批次独立复判至 **46/150** 题，前 **45** 题的冻结前缀回执逐条一致。新增一对两臂均未通过，重放 **2** 条轨迹和 **12** 次动作。**46/46** 对共同有效，TypeScript **42/46（91.30%）**，原生对照 **43/46（93.48%）**，差 **−2.17** 个百分点（0 胜、45 平、1 负）。复核 `ts-osbench-skills-audit-after045.Y1JI60o6/windowed-skills/verified.json` SHA-256 为 `7b51f0f8b23c895a7073031871bcad1ed130bbfcedd0d7f588d46ab028f1b75b`。

周期技能批次独立复判至 **48/150** 题，前 **46** 题的冻结前缀回执逐条一致。新增两对两臂均通过，重放 **4** 条轨迹和 **15** 次动作。**48/48** 对共同有效，TypeScript **44/48（91.67%）**，原生对照 **45/48（93.75%）**，差 **−2.08** 个百分点（0 胜、47 平、1 负）。复核 `ts-osbench-skills-audit-after046.gQ8NQglG/windowed-skills/verified.json` SHA-256 为 `5818068ec2e4e147462d853a5dc48a9784e2e853abf4dcd69663a069bc85da92`。

周期技能批次独立复判至 **49/150** 题，前 **48** 题的冻结前缀回执逐条一致。新增一对两臂均通过，重放 **2** 条轨迹和 **9** 次动作。**49/49** 对共同有效，TypeScript **45/49（91.84%）**，原生对照 **46/49（93.88%）**，差 **−2.04** 个百分点（0 胜、48 平、1 负）。复核 `ts-osbench-skills-audit-after048.LaXsJ2hr/windowed-skills/verified.json` 的 SHA-256 为 `c06685bd7a8c13b6db6fde16ba0da7e1b7413380f17d3d3e2b62b28f7d00d089`。

周期技能批次独立复判至 **51/150** 题，前 **49** 题的冻结前缀回执逐条一致。新增两对两臂均通过，重放 **4** 条轨迹和 **16** 次动作。**51/51** 对共同有效，TypeScript **47/51（92.16%）**，原生对照 **48/51（94.12%）**，差 **−1.96** 个百分点（0 胜、50 平、1 负）。复核 `ts-osbench-skills-audit-after049.cXtvyxuE/windowed-skills/verified.json` 的 SHA-256 为 `d40e2e3e1f52fe0b4e3a753238d529ffaa438e2fa0c5f52a0a0ee45174b9199f`。

周期技能批次独立复判至 **53/150** 题，前 **51** 题的冻结前缀回执逐条一致。新增两对两臂均通过，重放 **4** 条轨迹和 **17** 次动作。**53/53** 对共同有效，TypeScript **49/53（92.45%）**，原生对照 **50/53（94.34%）**，差 **−1.89** 个百分点（0 胜、52 平、1 负）。复核 `ts-osbench-skills-audit-after051.CTiTLWwI/windowed-skills/verified.json` 的 SHA-256 为 `f4928ab821ace751348f88c4186aebadb6c63bc65f2c6ecb6ab057856ba64d5d`。

默认装配复判已覆盖 **142/150** 题，沿用核验过的前 **140** 份记录并离线重放新增 **4** 条轨迹与 **16** 次动作。**141** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **124/141**（3 胜、135 平、3 负）。周期技能装配复判至 **79/150** 题，沿用前 **78** 份记录，离线重放 **2** 条轨迹与 **11** 次动作。**79/79** 对有效，**71/79 对 72/79**（1 胜、76 平、2 负）。两条原评估继续按各自冻结配置运行。

复核目录 `ts-osbench-audit-after140-078.KexLkohS` 的 `default/verified.json` SHA-256 为 `f9f8a28db2cb65031cc7e632974f88581b38dae3cb9022438f7dabad789c7e56`，`windowed-skills/verified.json` 为 `b4ee71c2546a8db9c73f43b9ba53c9d0ad08a98569a7a2d37e46418d08d11fc7`。两份 `os-snapshot.json` 的 SHA-256 分别为 `245214b0809eaee3ff853d17ee34fe6ffe59f69992606b61db46a416f241272b` 与 `fbcad661ce2e127a99b99aefce5484ddf2771573b0485afd6f8197acece2a9b9`。

默认装配复判至 **143/150** 题，沿用前 **142** 份记录，新增 **2** 条轨迹和 **5** 次动作通过离线复核。**142** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **125/142**（3 胜、136 平、3 负）。周期技能装配复判至 **81/150** 题，沿用前 **79** 份记录，新增 **4** 条轨迹与 **17** 次动作通过复核。**81/81** 对有效，**73/81 对 74/81**（1 胜、78 平、2 负）。

`ts-osbench-audit-after142-079.9G3otKVN/default/verified.json` SHA-256 为 `0e364bae03feb00c886c1694b436c56c1083c926e1cd7b081ee527fadfc540ac`，`windowed-skills/verified.json` 为 `ca0a4db91958a5bd423630a8804576fa4a0cbfae5098bf253a0d29590d1aa4b0`。两份原始快照 `os-snapshot.json` 的 SHA-256 分别为 `f1d2877c4ae6d1b597aefef6996b9dba38509c61171cab32a330935de158b8e4` 与 `b39961df8b64cc107eea4ce28bb59a71b7f76924c88acbdf4edde3e5b454a9a5`。

默认装配复判至 **146/150** 题，沿用前 **143** 份记录，新增 **6** 条轨迹与 **21** 次动作通过复核。**145** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **127/145（87.59%）**（3 胜、139 平、3 负）。周期技能装配复判至 **84/150** 题，沿用前 **81** 份记录，新增 **6** 条轨迹与 **28** 次动作通过复核。**84/84** 对有效，**76/84（90.48%）对 77/84（91.67%）**，差 **−1.19** 个百分点（1 胜、81 平、2 负）。

`ts-osbench-audit-after143-081.lygmg8_g/default/verified.json` SHA-256 为 `d137e3baea5dab96527ae563b4dc5bd4c112760397b717d1e82801b9ce67102f`，`windowed-skills/verified.json` 为 `2c1af11db0241cf3a2395b9074b076fb705dafde64ecc4b9399fa4cb583b71bc`。对应原始快照 `os-snapshot.json` 的 SHA-256 分别为 `e908cde721b78510945173566d657b6c8b678c533f20f1ad096f0e3e6649e776` 与 `e9112823092be640c23b1c5d0759352d25e98c5843790895bf23cdef1f6e9f9d`。

默认装配独立复判至 **147/150** 题，前 **146** 份回执逐条一致，新增 **2** 条轨迹和 **6** 次动作核验通过。**146** 对共同有效，TypeScript 和同期原生 SkillNudge + streamICL 各 **128/146（87.67%）**（3 胜、140 平、3 负）。周期技能复判至 **85/150** 题，前 **84** 份回执逐条一致，新增 **2** 条轨迹和 **10** 次动作核验通过。**85/85** 对有效，**77/85（90.59%）对 78/85（91.76%）**，差 **−1.18** 个百分点（1 胜、82 平、2 负）。

`ts-osbench-audit-after146-084.312f56jb/default/verified.json` SHA-256 为 `a769cf7b6cc8fc4047d9e2ef25a86c104b49db721a60d6e8f8668b729ac5d7cf`，`windowed-skills/verified.json` 为 `3ab3f4de3ccd8983c94d17a96f9cecc88cb5650944e57ec475d96f658228f380`。对应原始快照 SHA-256 分别为 `2088bb911b5dd61cb5cc3285cb789440bb5e039938573c88872b15576d44bc16` 与 `33de36f583d6916dd7ff214a9db207566fed6e282e375c7507f13d3f2d9fec7f`。

默认装配已完成全 **150** 题的独立复判，原审计的前 **147** 题逐条一致，末 **3** 题两臂均答对。两臂共核验 **299** 条轨迹与 **1,183** 次动作，**149** 对共同有效，双方各 **131/149（87.92%）**（3 胜、143 平、3 负）。原文条数上限装配已按同一冻结题序、原生对照和共享限流启动完整 **150** 题配对。默认装配复核 `ts-osbench-full-frozen-audit-watch.PsHXozvV/verified.json` 的 SHA-256 为 `0d6db80636b68e8013a71e287f0ba937809075890a007270560b005e6b58b6cb`，原生回执 SHA-256 为 `22ed84f577edba31310b2e9545d77f2bf158d0f05f258c644fb424da063f51d4`。

周期技能装配（TypeScript `ecb9f19`）独立复判至 **101/150** 题。前 **85** 条原始回执已经核对一致，新增 **32** 条轨迹和 **134** 次动作在原生离线容器复放。**101/101** 对共同有效，候选与同批原生 SkillNudge + streamICL 各 **92/101（91.09%）**（2 胜、97 平、2 负）。

另与已结算的默认装配对齐前 **101** 道冻结题，题序、原生运行时、模型、预算、共享生成限流一致。默认批次有 **1** 对无效。共同有效的 **100** 题中，周期技能装配 **91/100**、默认装配 **92/100**（**−1.00** 个百分点，1 胜、97 平、2 负）。两批原生 SkillNudge + streamICL 分别为 **91/100** 和 **94/100**，有 **3** 道同题的原生得分变化。周期技能继续保留选配，原批次继续按冻结题序评分。

复核目录 `ts-osbench-windowed-skills-milestone101.FFNcnVSg` 的 `verified.json` SHA-256 为 `0f4b8c5ab4c88e5a177b24b06603426a5670ce23e95f96cdf592f3285e663f9d`，冻结快照 `os-snapshot.json` 为 `9c40c5b97c2f6d5f1fe94c905b674aae5db9d3628ae0abfdc1cde6c70167cef0`，同题比较 `paired-comparison.json` 为 `ad6f3582d7c7eebe797800b85c0b2df7672f87da69fab5ffb26b3ee0fd355411`。复判与同题对齐均无新增模型调用。

周期技能装配独立复判至 **104/150** 题，前 **101** 题原始回执逐条一致，新增重放 **6** 条原生轨迹与 **24** 次动作。**104/104** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **94/104（90.38%）**（2 胜、100 平、2 负）。相同前缀中，默认装配与其同期原生对照有 **103** 对有效，分别为 **94/103** 与 **96/103**。在两个批次共同有效的 **103** 道同题上，周期技能候选 **93/103**，比默认候选少一题（1 胜、100 平、2 负），两个批次的原生对照为 **93/103** 与 **96/103**。

复核 `ts-osbench-windowed-skills-milestone104.DjByj5Nl/verified.json` 的 SHA-256 为 `7c3596c47af6d97969f1dd89f8133f58c9d374d23e9558caa2102182b4d87d9e`，冻结快照 `os-snapshot.json` 为 `1bec185c62c445656acaf3a667b14fa37a564fb19dc7cda37c00c800a367d45c`，同题比较 `paired-comparison.json` 为 `fcad7514815560e5716891917593ca7f60ec22fd7e9e053de321a714dcdc0842`。两项核验均无新增模型调用。

周期技能装配继续复判至 **109/150** 题，前 **104** 题原生回执逐条一致。新增 **5** 题两臂均通过，隔离重放 **10** 条原生轨迹与 **39** 次动作。**109/109** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **99/109（90.83%）**（2 胜、105 平、2 负）。

在相同题序的 **108** 个四臂有效配对上，周期技能候选 **98/108**，默认候选 **99/108**（1 胜、105 平、2 负）。两批各自的原生对照为 **98/108** 和 **101/108**。复核目录 `ts-osbench-windowed-skills-interim109.kdYJ2gjM` 的 `verified.json` SHA-256 为 `f41db4c46750d551ad843e5235d64406e82d28f4d45c6a891cd980e67405461d`，冻结快照 `os-snapshot.json` 为 `85453351c0afd989df7fb36354c6a41a55d4af1d9a2b20ac99006988eab2a237`，同题比较 `paired-comparison.json` 为 `80f84d0e312a7193515ea96bffe720a07404aa239c048f454f96f3befe902c22`。复判和同题对齐均为零新增模型调用。

周期技能配置累计独立复判 **119/150** 题，前 **109** 份原始回执逐条一致。新增 **10** 道均有效，双方在其中各通过 **9/10**，逐题同分。总计 **119/119** 对有效，TypeScript 与同批原生 SkillNudge + streamICL 各 **108/119（90.76%）**（2 胜、115 平、2 负）。

与默认装配对齐的 **118** 个四臂有效同题上，周期技能候选 **107/118**、默认候选 **108/118**（**−0.85** 个百分点，1 胜、115 平、2 负），两批的原生对照分别为 **107/118** 和 **110/118**。隔离复判新增 **20** 条原生轨迹、**84** 次动作，无新增模型调用。

目录 `ts-osbench-windowed-skills-interim119.HvuTQPvr` 的 `verified.json` SHA-256 为 `52b1d128df3df9ff9b96be5ff564f48a5be7b399ef09191c2b24d4f70ebdad30`，冻结快照 `os-snapshot.json` 为 `214bcf464c2726743fb441b9851e9ce4b5ac0363f547153810ee42c6d3c8dace`，同题比较 `paired-comparison.json` 为 `eab5cd0f8100d28df3cf63844dc86e230673c1344542748a7ec8d93761f09634`。

周期技能配置独立复判至 **125/150** 题，前 **119** 份原始回执逐条一致，新增六题均有效。总计 **125/125** 对有效，TypeScript **112/125（89.60%）**，同批原生 SkillNudge + streamICL **113/125（90.40%）**（**−0.80** 个百分点，2 胜、120 平、3 负）。

与默认装配对齐的 **124** 个四臂有效同题上，周期技能候选 **111/124**，默认候选 **112/124**（**−0.81** 个百分点，1 胜、121 平、2 负），两批的原生对照分别为 **112/124** 和 **115/124**。隔离复判新增 **12** 条原生轨迹与 **46** 次动作，模型调用 **0** 次。

目录 `ts-osbench-windowed-skills-interim125.O4xXyCSW` 的 `verified.json` SHA-256 为 `0d5004731ac2c4d777ba497c9b1a3f8a7eb1ef67418948d4270a3cd09ff236da`，冻结快照 `os-snapshot.json` 为 `4dfe78977ffe169f256f21ff10f8038cd51380639af3189e10cc207357b5d47a`，同题比较 `paired-comparison.json` 为 `7a2476bef95ccdbed206fd6099384825ba84f408e0a7e994f50d1543ac7548aa`。

周期技能配置继续复判至 **133/150** 题，前 **125** 份原始回执逐条一致。新增 **8** 题全部有效，复放双方 **16** 条原生轨迹与 **70** 次动作，模型调用 **0** 次。当前 **133/133** 对有效，TypeScript **119/133（89.47%）**、同批原生 SkillNudge + streamICL **118/133（88.72%）**（**+0.75** 个百分点，4 胜、126 平、3 负）。全量冻结队列继续运行。

与默认装配的 **132** 个四臂有效同题上，周期技能候选 **118/132**、默认候选 **119/132**（**−0.76** 个百分点，1 胜、129 平、2 负），两批的原生对照分别为 **117/132**、**120/132**。目录 `ts-osbench-windowed-skills-interim133.11jBYaE9` 的 `verified.json` SHA-256 为 `c1fc5307c2c781e4b07be1f94d7828045c26e1c1aaedcc4702e484496b06c551`，`os-snapshot.json` 为 `48d2e1bae59d9948c5c93e632deb56880c315fb29e2643646f58df981466956e`，同题比较 `paired-comparison.json` 为 `1eb168fc00d297f3dda30bead5a83a4cf3b0e318d741801db6dfa10ccda8deb3`。

周期技能配置继续复判至 **137/150** 题。前 **133** 份回执逐条一致，新增 **4** 题全部有效，离线复放 **8** 条原生轨迹和 **42** 次动作，新增模型调用为 **0**。TypeScript **120/137（87.59%）**，同批原生 SkillNudge + streamICL **119/137（86.86%）**（**+0.73** 个百分点，4 胜、130 平、3 负）。在 **136** 个四臂有效同题上，周期技能候选 **119/136**、默认候选 **120/136**（**−0.74** 个百分点，1 胜、133 平、2 负），两批原生对照分别为 **118/136**、**121/136**。

`ts-osbench-windowed-skills-interim137.mlUpaqaZ` 的 `verified.json` SHA-256 为 `901d9e29982f23e527b2d06c4055e5cf03ec6430bb9cacb9fed2ee63543786dd`，`os-snapshot.json` 为 `50a792d43f611ac9d57c2157bef6035917b9c4bd3cc0e9807c1c44e608d613d1`，`paired-comparison.json` 为 `1bf866e58c2d2ce8522501ef3b85a2fd6fd14cd427b2a16e80dc054324c1c16d`。

周期技能配置已完成全部 **150/150** 题独立复判，前 **137** 份原始回执逐条一致。TypeScript 与同批原生 SkillNudge + streamICL 各 **130/150（86.67%）**（4 胜、142 平、4 负）。原生复判核对 **300** 条轨迹和 **1,254** 次动作。在 **149** 个四臂有效同题上，周期技能候选 **129/149**、默认候选 **131/149**（**−1.34** 个百分点，1 胜、145 平、3 负）。两批原生对照在这 **149** 题上也分别为 **129/149**、**131/149**。目录 `ts-osbench-windowed-skills-transfer.3SVMEZAd` 的 `independent-native.json` SHA-256 为 `ee3bed2a7fb27452558af6e5b82322ef4382070e48f4213bdc5641cfdce0ba6e`，`run/os.json` 为 `b52cca3f1d7dfaa32b7dede83be732ac315f7ac00295cfd93dc4f72649c9236f`。

#### OSBench 已复判负题的工具观察与最终选择

从默认装配前 **94** 题的独立复判快照核对两道竞品独胜题。第 **35** 题的双方工具输出均包含文件字节数与实际磁盘占用。TypeScript 提交按字节换算的大小，原生对照提交磁盘占用并通过官方判分。第 **71** 题的双方均获得区分大小写和忽略大小写的日志计数。TypeScript 提交前者，原生对照提交后者并通过官方判分。两道题都能在候选最近的可见工具输出中找到判分接受的值。

候选两题首轮注入 **42,557／41,429** 字符，分别含 **103／95** 条原文和两条示例。原生对照注入 **9,410／13,664** 字符。在已复判前缀上，候选和对照的首轮注入字符中位数为 **41,930／9,691**。该观察用于定位最终动作分歧，尚未测量缩减记忆对官方成功率的影响。使用的默认装配原始快照 `default/os-snapshot.json` SHA-256 为 `b0c05b58ee0effc16f59bdd832e58658f34b655d7724c6c608464efca7101939`。

在 24 将 [ALFWorld 开发轮已使用的原文条数上限](action-formation.md#按原文条数消融组装) 转移至 OSBench，使用 [独立实验配置](../examples/configs/advanced_v2_action_source_limit.toml)。冻结 SDK 仍为 `ecb9f19`。装配只增加 `composer.options.source_limit = 12`。同一 TypeScript 引擎的合成全链路验证中，原文交付 **24→12** 条。实验固定原 `2026-W53` 公开开发题序的前 **20** 题，从空状态运行，沿用原生提示、模型、SkillNudge + streamICL 对照、共享生成限流、**48,000** 字符预算与 **160** 条总上限。试验已经进入原生评分。

回执目录为 `ts-osbench-original-source-cap.1Bev00UO`。`plan.json` SHA-256 为 `43a48d8623ec8ea2ec6569b0db868a00371abe88d0ebba978ed732cacbfd554b`，`assembly.json` 为 `aa834ceabaec638ed4682f489936cc6369ce2b64817220ea2024ab5ca35798fb`。前两次预检在旧版桥接元数据与配置摘要核验处退出，均未调用原生生成。最终启动按冻结桥接的字段和序列化顺序完成核验。

原文条数上限试验的前 **10/20** 题已独立复判。原 Docker 环境重放双方 **20** 条轨迹、**77** 次动作，**10/10** 对共同有效，TypeScript 与同批原生 SkillNudge + streamICL 均为 **9/10**，逐题同分。另与冻结默认装配的相同 **10** 题对齐，四臂都有效且各得 **9/10**。候选首轮入模记忆字符数中位数由 **7,690.5** 降为 **3,830**，本批实际交付原文每次最多 **10** 条。两批原生对照的首轮记忆也有差异，中位数分别为 **4,776.5** 和 **3,538.5**。受控试验继续按原计划评分。

独立回执 `ts-osbench-original-source-cap-prefix-audit.1ewrdJH6/verified.json` 的 SHA-256 为 `4eabc41b1706c773909bbb377978e26745e497557b1218fddb0af90fac68b144`，同题比较 `comparison.json` 为 `9b477fcc8830b3fc41355dd5d44e1e0af98ccc4b34b7499f9579fb5780088978`，固定前缀原收件 `prefix.json` 为 `61c63f0325a9dcf62b2d820649b6098e40aa1884332c5faa8acbf595cb68264c`。首次独立复判使用了冻结计划中不存在的选择字段，退出时尚未启动重放。修订版以原计划的题目序列和实际筛选协议完成预检与复判。

原文条数上限试验独立复判至 **14/20** 题，前 **10** 题回执逐条一致，新增重放 **8** 条轨迹和 **25** 次动作。**14/14** 对共同有效，候选和同期原生 SkillNudge + streamICL 均为 **13/14**，逐题同分。默认装配与该批原生对照在相同 **14** 题也各得 **13/14**，候选首轮入模记忆字符数中位数为默认 **13,090.5**、本试验 **3,710.5**。复核 `ts-osbench-original-source-cap-prefix-audit-after010.4CLMQ49N/verified.json` 的 SHA-256 为 `9da3dfae11ac9808a6deff65faee30c69cb1067b118b5395d31ef52b4299c9dc`，同题比较 `comparison.json` 为 `e27f4c296f8ad29f4e424a926749fefe10ed9cb9d0ac17b873f6bd708f554e31`。

原文条数上限试验独立复判至 **18/20** 题，前 **14** 题回执逐条一致，新增重放 **8** 条轨迹和 **28** 次动作。**18/18** 对共同有效，候选和同期原生 SkillNudge + streamICL 均为 **17/18**，逐题同分。默认装配与该批原生对照在相同 **18** 题也各得 **17/18**，两批候选逐题同分。首轮入模记忆字符数中位数为默认 **19,669**、本试验 **3,036**。复核 `ts-osbench-original-source-cap-prefix-audit-after014.BL3klx0V/verified.json` 的 SHA-256 为 `2196a5838ec46d2b41a2db967717b2db0266faa3d1d86616fb632e9533e6ca7b`，同题比较 `comparison.json` 为 `949edcde9e836d96b21a4d51e1efab39f41e40c2b9d7a4502e959ea4e8ee0df5`。

原文条数上限试验的 **20/20** 对已独立复判，前 **18** 题回执一致，新增重放 **4** 条轨迹和 **17** 次动作。**20/20** 对共同有效，候选与同期原生 SkillNudge + streamICL 各 **19/20**，逐题同分。默认装配与该批原生对照在相同 **20** 题也各得 **19/20**，两批候选逐题同分。候选首轮入模记忆字符数中位数由 **23,441** 降至 **2,936.5**。候选单次召回实际最多交付 **10** 条原文。复核 `ts-osbench-original-source-cap-prefix-audit-after018.yLlKLj7I/verified.json` SHA-256 为 `10f8a4fc11230b82ecba12c2a60315700767e75474f713892fe601178510fd98`，同题比较 `comparison.json` 为 `0e00352a3f7bec71bc28f7b64555be6cdce79491a72bb339103543e2ecdc7d6b`。

默认装配第 **123** 题新增一对原生对照独胜。候选的末次工具观察同时给出了区分大小写和忽略大小写的计数。候选提交后者，原生对照提交前者并通过官方判分。这是默认装配第三道工具输出包含判分接受值的独负题。该题首轮记忆为候选 **41,964** 字符、对照 **6,533** 字符，已复判 **123** 题的首轮记忆中位数分别为 **42,002** 和 **10,935** 字符。诊断 `ts-osbench-third-native-loss-diagnostic.zjp7bipz/verified.json` SHA-256 为 `439d9cf9dea031dc95a829feb48b91d774095b2911640c82dd3551a34a1abe06`，无新增模型调用。

保留既有 `source_limit = 12`，在同一冻结 **150** 题开发序列上登记全量配对。预检核对冻结 SDK `ecb9f19`、两套实际装配和原始题序，沿用原生 SkillNudge + streamICL、原提示和共享生成限流。控制器等待默认装配队列终态，再从空记忆开始跑完整序列。计划 `ts-osbench-source-limit-full.sjtLDQRc/plan.json` SHA-256 为 `6c5f252f52cbfdd48a30c7512a002cfac2808cae5d83dd0237e7cf25fa6315d3`。

原文条数上限 **12** 的全量批次已隔离复判冻结前缀的 **30/150** 题，**30/30** 对共同有效，双方各通过 **29/30（96.67%）**（0 胜、30 平、0 负）。同题对齐默认装配的完整原生批，两种候选与两批原生 SkillNudge + streamICL 的判分逐题一致。离线复判重放 **60** 条原生轨迹、**232** 次动作，新增模型调用为 **0**。

目录 `ts-osbench-source-limit-full-prefix30.ImuxxbKM` 的 `verified.json` SHA-256 为 `4f442a2e017c7eff96b26d69be9cd4f3207bd42b99dff68a2697190a56ff04ac`，`os-snapshot.json` 为 `b0f263f39868c4d94f90bf64e08a2588a897bb0041a676266d3255ec6c07940d`，同题复算 `paired-comparison-recovered.json` 为 `5843e7eca62c0444d1b7b38731e68b56bf7a736ee395c5f7150c40853c195b8c`。

原文上限 **12** 继续独立复判至 **37/150** 题，前 **30** 份原始回执逐条一致。新增 **7/7** 对有效，隔离重放 **14** 条原生轨迹及 **53** 次动作，新增模型调用 **0**。总计 **37/37** 对有效，TypeScript **35/37（94.59%）**，同批原生 SkillNudge + streamICL **36/37（97.30%）**（**−2.70** 个百分点，0 胜、36 平、1 负）。与默认装配相同的 **37** 道题上，两批候选逐题同分，两批原生对照也逐题同分。

目录 `ts-osbench-source-limit-full-prefix37.5ShmqKL9` 的 `verified.json` SHA-256 为 `b5bbec4a33ffca8fced32b6ffe9763e09264c1c31117faeb8484f97330965939`，冻结快照 `os-snapshot.json` 为 `9a38293988b70021f808b12eba62f564381c8abe17722f797e97e82609b1a070`，同题复算 `paired-comparison.json` 为 `6971cc99fab2a2d9a00d3b7941d413cc1a96b7fccf2a2943ddeb696c0c0d3c0d`。

对同一冻结前缀的 **37** 个候选配对复算实际交付和用量。默认配置与原文上限配置的首轮记忆字符中位数分别为 **41,343** 和 **1,931**，配对差值中位数为 **−39,009** 字符。最终原文条数中位数从 **96** 降至 **0**，总证据条数从 **98** 降至 **2**，**36/37** 份首轮请求摘要改变。两侧所有请求均有用量回执的 **35** 个配对中，整题累计输入 token 中位数分别为 **44,109** 与 **5,444**，有 **32/35** 题减少，配对差值中位数为 **−37,492** token。两次候选的原生判分逐题一致。用量差值包含两次原生轨迹的行为变化。

复算目录 `ts-osbench-source-cap-delivery37.YS7BX1uK` 的 `verified.json` SHA-256 为 `29dad0b9cc130754158dc64e933152443e17580b017d3168330f799aed73aa72`，逐题数值 `measurements.json` 为 `6645ad50e51d3795d1b1499f26dcea583e585244f514500df54ec8ba849c4148`，新增模型调用为 **0**。

原文条数上限 **12** 的全量配对独立复判至 **50/150** 题。前 **37** 份回执逐条一致，新增 **13** 题均有效，重放 **26** 条轨迹和 **94** 次动作，模型调用为 **0**。**50/50** 对有效，TypeScript **47/50（94.00%）**、同批原生 SkillNudge + streamICL **48/50（96.00%）**（**−2.00** 个百分点，0 胜、49 平、1 负）。与同题默认批次比较，两批候选逐题同分，两批原生对照也逐题同分。用量复算仍为此前的 **37** 题前缀。

`ts-osbench-source-limit-full-prefix50.DSdQ5nMS` 的 `verified.json` SHA-256 为 `d7dd8fa704a816a6c92587d31f47115c2d19bc60c8893dd3e1ebbd9c6cab28be`，同目录 `os-snapshot.json` 为 `5713c1c2fdfc3052a1883bb9be32cd9560389b00cfda944eacb165b4e999e973`，`paired-comparison.json` 为 `0c57cd5152fc4ceff32c8536a2731f8dafc3461110df72600c07ae5b5b875bd3`。

同一全量批次已独立复判 **53/150** 题。前 **50** 份回执逐条一致，新增 **3** 题均有效，重放 **6** 条轨迹和 **23** 次动作，新增模型调用为 **0**。**53/53** 对共同有效，TypeScript `ecb9f19` **50/53（94.34%）**，同批原生 SkillNudge + streamICL **51/53（96.23%）**（**−1.89** 个百分点，0 胜、52 平、1 负）。对齐同题默认批次，两个候选和两个原生对照各自逐题同分。已启动后续固定节点 **75、100、125、150** 的离线复判，沿用原批次及独立回执。

目录 `ts-osbench-source-limit-milestones.eXfESPbl` 的 `plan.json` SHA-256 为 `e755fa520570bcb46d97e4dc3e2f7de3b0f08127c6ce9dd4bf515e1e1cbad60c`。同目录 `milestone-053` 的 `verified.json` 为 `3b104b7e02f0f07ddd423240f7c3a12ce7ef0234c483c3131b0d3257de9363a7`，`os-snapshot.json` 为 `4e440022ab5e1130d9a4f6cbc6214ff49ae2d6c4da9716c87df90a60b8bf3a7c`，`paired-comparison.json` 为 `fa2c17489b206fc38162bdc7ec40f94e87f376a2495b2c1b1fb4db6f51401404`。

第 **75/150** 题固定节点已复判。沿用前 **53** 题的核验结果，重放新增 **44** 条双臂轨迹和 **161** 次动作。**75/75** 对有效，TypeScript `ecb9f19` 的原文上限实验与同批原生 SkillNudge + streamICL 均为 **69/75（92.00%）**，差 **0.00** 个百分点（1 胜、73 平、1 负）。同目录 `milestone-075/verified.json` SHA-256 为 `375981382b8fcdd4aaca4fc85e005e859527c7c0b1a5d4efd08f4f1461c56ad2`，冻结输入 SHA-256 为 `07c23ce044ec721a2b4ffa1502ea4b26bd8389acfcae87866e4a6d8e670100e9`。

第 **100/150** 题固定节点已独立复判，前 **75** 题的原始快照逐条一致。新增重放 **50** 条双臂轨迹和 **185** 次动作，模型调用为 **0**。**100/100** 对有效，TypeScript `ecb9f19` 原文上限 **12** 的装配与同批原生 SkillNudge + streamICL 均为 **93/100（93.00%）**（1 胜、98 平、1 负）。默认装配在同一前缀为 **91/99（91.92%）** 对同期原生 **93/99（93.94%）**。在两批共同有效的 **99** 道题中，原文上限与默认候选为 **92/99 对 91/99**（**+1.01** 个百分点，1 胜、98 平、0 负），两批原生对照为 **92/99 对 93/99**。原文上限仍是独立试验。

`ts-osbench-source-limit-milestones.eXfESPbl/milestone-100/verified.json` 的 SHA-256 为 `05fe58e211278a121a8d053a95d5ac0c2fc86c267db101cab681ff019692750d`，同目录 `os-snapshot.json` 为 `3f766458ad8bce70ec711ffccfb9ca6a9aac8184c7a833e96274603bab93bc8b`，`paired-comparison.json` 为 `24411df6be39d92188aa0b4072c1ac212a6ee056374557f0324e2ac0631ac28f`。

第 **125/150** 题检查点已独立复判，前 **100** 题回执及审计摘要均与原件一致。新增重放 **50** 条原生双臂轨迹和 **188** 次动作。**125/125** 对共同有效，TypeScript `ecb9f19` 的原文上限 **12** 选配与同批原生 SkillNudge + streamICL 均为 **115/125（92.00%）**，差 **0.00** 个百分点（2 胜、121 平、2 负）。回执 `ts-osbench-source-limit-milestones.eXfESPbl/milestone-125/verified.json` SHA-256 为 `67cde09d105adeeacb8e036151cc4899742ab3b203a3d01990e0856e5435e0da`。

原文上限 **12** 的全量配对已完成，**150/150** 对共同有效。TypeScript `ecb9f19` 成功率 **132/150（88.00%）**，同批原生 SkillNudge + streamICL **133/150（88.67%）**，差 **−0.67** 个百分点（2 胜、145 平、3 负）。前 **125** 题原始回执逐条一致，新增重放 **50** 条原生轨迹和 **195** 次动作，新增模型调用 **0**。另一轮默认装配在 **149/150** 对中与其原生对照各 **131/149**。对齐两轮共同有效的 **149** 题，原文上限与默认候选各 **131/149**（2 胜、145 平、2 负），两轮原生对照分别为 **132/149** 与 **131/149**。

全量动作复判已写出原生回执，最终汇总器读取全量模式省略的胜平负字段时退出。独立补算按同一原始题序及经复判的逐题状态计算胜平负，并核对考题、原生对照、预算和辅助服务。目录 `ts-osbench-source-limit-milestones.eXfESPbl/milestone-150` 的 `verified.json` SHA-256 为 `ab1be5942366580982e60f459225beed6f5451608787e0a0f8636c419c8197a6`，原始快照 `os-snapshot.json` 为 `87b7ec4a0e95a61acc422d5997bfaacd28336b443630417e1e8dbf0c70e7788f`。独立比较 `ts-osbench-source-limit-full-comparison.cSN7aKQH/verified.json` 为 `7040c1e5218e421678cdcb07e6e502bf0a9e54a2554e3cc5386043860bbbd033`。

#### 在样例替换后限制背景原文

TypeScript 的 `action.example.replace_sources` 增加 `max_background_sources`，在完成样例替换后按原顺序限制普通原文，保留派生记忆、原子交付组与仅本次请求可用的证据。用实际位置重新核对渲染预算。新选项需显式启用。

在 OSBench 公开开发前缀对默认候选和原文上限候选共 **74** 份请求，核对首轮请求摘要、证据版本和顺序，逐字重建原始入模正文。以相同 **12** 条上限在原候选最终交付后保留普通原文，**33/37** 份正文改变，普通原文条数中位数为 **12**。入模记忆正文字符数中位数为默认 **41,330**、原先组装时限制 **1,918**、样例替换后限制 **6,826**。这些正文字符数在计算时去除了宿主追加的标题和外层分隔符。

对 ALFWorld 一整段 **120** 局公开开发序列重复同样的逐字重建与扣减，**118/120** 份正文改变。原配置与最后限制的普通原文条数中位数为 **46** 和 **12**，入模记忆正文字符中位数为 **44,500.5** 和 **14,463**。两项回放的新增模型调用为 **0**。

OSBench 离线复核 `ts-osbench-final-source-cap-replay37.Bhsja2jy/verified.json` 的 SHA-256 为 `c41cecf7e5dc594be04373bbd594f5c986be9f465a32e35f9c840f9dc27afb99`，ALFWorld `ts-alfworld-final-source-cap-replay120-v3.ja8uotw7/verified.json` 为 `81cd0fe7cc68829fb18be0ef6f9bc6bfdbf32d8a358311d0aa0e5fb0f57ff76f`。本地 TypeScript **72** 项、Python／跨语言 **451** 项及 **80** 个子测试通过。

24 用 `a7de2f3` 的实际 TypeScript SDK 预检相同公开顺序的 OSBench **20** 题，强对照为原生 SkillNudge + streamICL。两个配置仅在 `example_delivery.max_background_sources` 不同，合成输入用实际召回入口验证原文数 **24→12**。预检使用原生题单、原提示、原预算、原共享限流，在线模型调用为 **0**。原生评分在原文上限和工具观察前缀的全量运行终态核对后启动。

首次预检按旧桥接字段顺序计算选项摘要，在模型调用前退出。按当前桥接排序规则复核通过。隔离计划 `ts-osbench-final-source-cap-native-v2.pZeP2L3o/plan.json` 的 SHA-256 为 `c35751986898644e571ab750daee0b34276c6e50140714aea49c9c7880acb8a5`，`assembly.json` 为 `1dfccdb1da5b579a70726df1eba667a8a6aa36da5979d007041dcb37714b72e5`，`final-source-limit.toml` 为 `fc5d4a74080b027d59c70024239d55937d21bb139dc86067a492df3cd9b26ed7`。首次日志 `ts-osbench-final-source-cap-native.gFi36GhU/supervisor.log` 为 `4cb74afac607ed3cae7d9b04a7ad0548269a092a0a856b00289e636d50a59c4e`。

原网关凭据来源进程已退出，待运行的控制器改用同主机、同模型、同端点和同共享限流的活动评估进程所使用的网关授权。接续目录 `ts-osbench-final-source-cap-native-v3.ppQn22ID` 的计划、实际装配及 TOML 与上一目录逐字一致。上一控制器在预检通过、尚未发送模型请求时退出。交接 `ts-osbench-final-source-cap-native-v2.pZeP2L3o/handoff.json` 的 SHA-256 为 `92fe80bb264405da084b021c9bb36109336a85a1e6d6e2bd18d948f7ab23ad92`。

### TypeScript FactCon 262K 多跳首 20 对原生诊断（2026-12-28）

24 在 `7ef2424` 的 TypeScript 内置 `qwen38-27b@2.0.1` 运行首批连续落盘的 **20/100** 题，冻结顺序内 **20/20** 对有效。独立复算了 **40** 个官方 SubEM 判分。候选 **0/20**，同批原生 agentmemory **1/20**，差 **−5.00 个百分点**，逐题 **0 胜、19 平、1 负**。完整批次结算见下节。

20 道题的参考字面均可在原始历史中找到。在实际入模正文中，候选覆盖 **9/20**，原生竞品覆盖 **10/20**，交付长度中位数分别为 **935／6,767.5 字符**。候选已有参考字面的 9 题仍全部答错。参考字面只在事后核对。后续用完整路径验证跨事实证据能否共同交付，同时沿用原生答题提示和判分。

快照 `ts-factcon-mh-prefix-evidence.39yzyaq4/source-snapshot.json` 的 SHA-256 为 `ca908aeeadebc9e700a13b84e466a4c04ae2a64f10607c5ec65f957b4aa4a969`，独立复核 `verified.json` 为 `b6babb84b686d7fdeee97afe569e379d47ef24a28c0c81d3cdb5359559e7f3c9`。

### TypeScript FactCon 262K 多跳开发池结算（2026-12-28）

24 的 TypeScript 内置 `qwen38-27b@2.0.1`（`7ef2424`）与同批原生 agentmemory 完成冻结公开开发序列的 **100/100** 个共同有效配对，排除 **0** 对。原生 SubEM 为 **3/100 对 2/100**，差 **+1.00 个百分点**，逐题 **3 胜、95 平、2 负**。这套内置装配达到项目内 SOTA，绝对答对数仍低。全部 **200** 个原生判分已复算。

原始历史中 100 道题均能找到参考字面，候选实际入模覆盖 **41/100**，原生竞品覆盖 **37/100**。覆盖题里分别有 **38** 和 **36** 题答错。实际入模正文长度中位数分别为 **892.5** 和 **6,671.5** 字符。参考答案只在事后复核使用。

- 原生回执 `ts-factcon-mh262k-qwen201-7ef2424-95lwcsvi/factcon-mh262k/factcon-mh262k.json` SHA-256 为 `9bd695e3c814f18907709e078ac0b29804753e2d1959360ef0d151c18b8e57d0`，该目录的独立判分 `independent-native.json` 为 `2853a9abffe73fba06b0dbb130495bd4ecdd99b3ac221176897ef974307012cc`。
- 入模诊断 `ts-factcon-mh-full-evidence.lpBFQl9N/verified.json` SHA-256 为 `ecf04a7fb470f796d276d3270a0ef547b66287eae7a4df0429222f6d9fc1603d`。正式留出仍封存。

### TypeScript 完整事实链重排的 FactCon 多跳筛选（2026-12-28）

`eb831f9` 接通选配的事实链重排。宿主只能提出有向关系计划，SDK 在当前请求的授权范围内读取完整证据，再用同一条查询和各链正文重排。首选路径可交付时沿用首选，首选结论有冲突时沿用普通召回。预算、读权限、来源策略和版本复核贯穿读取与交付。线上答题沿用原生提示与评分。

用同一份公开开发历史中先前独立冻结的 20 道路径筛选题进行配对。单用首选计划时 **3/20** 题交付完整链，加入重排后 **18/20** 题交付完整链。15 次重排由共享模型实际打分，覆盖 184 条核验后的候选路径。

| 同题配置 | 共同有效 / 计划 | 原生 SubEM | 重排相对该侧胜 / 平 / 负 |
| --- | ---: | ---: | ---: |
| 首选路径加整链重排 | 20 / 20 | 7/20 | |
| 首选路径 | 20 / 20 | 2/20 | 5 / 15 / 0 |
| 同题 TypeScript 内置预设 | 20 / 20 | 0/20 | 7 / 13 / 0 |
| 同题原生 agentmemory | 20 / 20 | 0/20 | 7 / 13 / 0 |

逐题独立重建请求与证据，复核 **80** 个判分及 **18** 份不同的新增作答收件。筛选保留为选配，同一配置已用全部 100 道冻结题复跑，完整链覆盖 **32/100 → 93/100**。

- 筛选收件 `ts-fact-ranked-path-screen.gxPoLuMi/verified-native.json` SHA-256 为 `e37bd74f51d62f6d731ceb0418d4730bace0dff7daca59b42009c97ee0ebd8b3`，独立复核 `ts-fact-ranked-path-native-audit.BuoYf8q5/verified.json` 为 `672224e399726e4094308879ecba40b252e4594a5a6ceed7516b8b237d91b697`。
- 全量检索 `ts-fact-ranked-path-full.vIXv4krd/verified-recall.json` SHA-256 为 `76d74181270a6a9e8720cf08c396692367e31dff5c8a208ea974250c7cb7b0ff`，含 61 次评分请求，其中 15 次复用完全相同的冻结请求。

#### FactCon 262K 多跳全量原生配对

24 上的 TypeScript `eb831f9` 在同一份公开开发历史的 **100/100** 道冻结题上完成原生 SubEM 配对。使用原生作答模板、原 Qwen 网关及 10 token 输出上限。两条基线沿用同题、同协议的归档收件。独立复核重建了 **100** 道候选题的交付，校验 **93** 份不同的路径上下文作答，复判了内置预设和原生 agentmemory 的 **200** 个基线判分。共同有效 **100/100** 对。

| 同题配置 | 原生 SubEM | 重排相对该侧差值（百分点） | 重排相对该侧胜 / 平 / 负 |
| --- | ---: | ---: | ---: |
| 首选路径加整链重排 | 30/100 | | |
| 首选路径 | 12/100 | +18.00 | 19 / 80 / 1 |
| TypeScript 内置 `qwen38-27b@2.0.1`（`7ef2424`） | 3/100 | +27.00 | 30 / 67 / 3 |
| 原生 agentmemory | 2/100 | +28.00 | 30 / 68 / 2 |

最初 20 道筛选题之外的 **80/80** 对也有效。整链重排 **23/80**、首选路径 **10/80**、内置预设 **3/80**、原生 agentmemory **2/80**。相对原生 agentmemory 为 **+26.25** 个百分点，逐题 **23 胜、55 平、2 负**。整链重排配置在本轮达到项目口径的 SOTA。80 题仍来自同一公开开发历史，跨历史验证尚未结算。

- 全量原生评分 `ts-fact-ranked-path-full.vIXv4krd/verified-native.json` SHA-256 为 `e9f99f6d49b0a31ae38fc9911b5edbf64e39a058fa32c5373d1dc05f1aad43af`。
- 独立复核 `ts-fact-ranked-path-full-audit.1ZN9u5Zc/verified.json` SHA-256 为 `7a7929e97a621a41c3fbefe51fa3e02955327e2b890ca54bc67add6c365d415b`，同目录 `outside-initial-screen.json` SHA-256 为 `f4a6bdf5f224390e91f9b6fa8af7f3f4c80a1cc60908b3336a741a447e8a0df3`。

对历史整链重排批次做了独立输入复核。从原始题面和已形成事实的谓词频次逐题重建 **100/100** 份关系目录，按冻结图检索回执重建 **100/100** 份路径提案。宿主传给 TypeScript 的提案包含主体、关系和遍历方向。在评分参考值替换为占位值、评分函数禁用的情况下，两个候选臂的 **200/200** 份原生作答请求内容一致。其中 **93** 份实际使用不同召回正文的作答请求已用原网关收件核对。

另从 TypeScript 事实夹具中移除逐题预期出处，以同一冻结 `eb831f9` 从空状态复放 **18,332** 个来源和 **16,841** 条事实。逐一核对并复用 **61** 份原重排收件，**100/100** 题两臂的路径选择、引用和正文均与原回执一致，新增模型调用 **0**。该核查覆盖这次冻结试验的输入和交付，沿用此前单份公开开发历史的分数与选配边界。回执 `ts-fact-ranked-path-input-provenance.tAMi9k5A/verified.json` SHA-256 为 `e40b9f2a8cb652da486b3590bbf1a3a0f8a92b8c315ef2f9bc385d87936867ab`，复放正文和路径 `recall.json` 为 `0e6c6a2dd88b86b9567a2794adf53fe99b1f7da100777200ba1d77c991310c82`。

### TypeScript FactCon 262K 多跳事实路径回放（2026-12-28）

在 24 上以 `26f022c` 启动空的 TypeScript SDK，重新写入同一公开开发历史的 **18,332** 个原始来源版本与 **16,841** 条当前事实。对每条事实核对不可变正文和引用区间，沿用已审计的 100 题路径计划。事实路径读取支持正向和反向关系，同时保留同一空间、访问范围和当前事实的校验。

**100/100** 题的路径选择与原归档相同。归档选择路径的 **32** 题都复现了相同的来源集合，其余 **68** 题均未选择路径。81 道有计划题的读取 P50／P95 为 **0.99／1.43 秒**，空库写入约 **18.03 秒**。本轮没有调用模型，也没有重新形成事实、重新作答或重新判分。原生 agentmemory 配对及独立留出单独结算。

24 原件位于 `$HOME/best-memory-eval/receipts/ts-factcon-path-replay-w9Yf1xXX`。`fixture.json` SHA-256 为 `86fa88a0efa4cf5fa437252fe8a21472547b4650a4f945ff6bae4fa3d254349a`，`replay.json` 为 `2b8ad8ab503bea750f29c7acb6c37c6759ef16e4f5034780f0e7d5a0eb256856`。[历史事实路径与原生对照](evidence-chain.md#新空库复验原生-agentmemory)

#### 缩小路径证据读取范围

`7b2f53b` 先从事实元数据确定可达的事实组，再通过已有证据读取器核验相关版本和来源。反向路径需要同时核验同一主体和谓词下的其他值，防止一个已更正的旧值进入路径。自定义解析器可明确声明按事实组独立处理。其余解析器继续读取完整候选集合。

在 24 对同一冻结输入顺序运行两个空库。两臂 **100/100** 题的选择一致，**32/32** 条选中路径的来源集合相同。81 道带计划的题上，提交给证据读取器的引用数从 **77,360** 减至 **152**，读取 P50 为 **1.85→0.94 秒**，P95 为 **3.01→1.58 秒**。写入耗时单列，本轮零模型调用。回执目录 `ts-factcon-path-reachable-kYpBVfkL`，`comparison-verified.json` SHA-256 为 `2c3490e6087992a931fa06b0e221d7f3c185109d87564b7a3563857ba5e39cfd`。


#### 按谓词索引筛选当前事实

`7fa319b` 为当前事实读取增加 SQLite 谓词索引。带谓词条件的查询从索引取得候选，仍检查同一对象是否已有更新版本，避免谓词发生变更或事实已撤回时返回旧版本。24 的 Node v24.11.0 查询计划确认谓词参与了索引查找。旧 SDK 写入的库可直接由新版打开，新版建好索引后旧版仍可读取。

24 上以 `7b2f53b` 作同批对照，使用相同的冻结输入，顺序运行两臂。两臂的 **100/100** 题路径选择和 **32/32** 个选中来源集合一致，81 道带计划题均沿用原计划，两臂各向证据读取器提交 **152** 个引用。读取 P50 为 **760→364 毫秒**，P95 为 **999→538 毫秒**，空库写入为 **19.43→21.96 秒**。本轮零模型调用，未重跑原生答题和判分。回执目录 `ts-factcon-path-indexed.5PCQhQdv`，`comparison-verified.json` SHA-256 为 `d8964b27a64a0397a406c0556845381a47046eaac6538f828c6791e9baafd4b8`。


#### 直接读取现行使用限制

`023b5cc` 为声明过使用限制的记录增加部分索引。证据读取时只检查命中的现行记录，保留读空间、来源依赖、业务生效时间与模型判定后重新检查的规则。并发回归验证了限制更新会使在途判定失效，撤回限制后原有证据能再次读取。

24 上以 `7fa319b` 作同批对照，顺序重放相同冻结输入。两臂 **100/100** 题的路径选择、**32/32** 个选中来源集合一致，各读取 **152** 个证据引用。81 道有计划题的读取 P50 为 **352→18 毫秒**，P95 为 **454→37 毫秒**。空库写入分别为 **21.49** 和 **19.63 秒**。该历史未声明使用限制，测到的是无有效限制时的路径读取成本。本轮零模型调用，未重跑原生答题和判分。回执目录 `ts-memory-policy-index.qPUBfRVP`，`comparison-verified.json` SHA-256 为 `7c0dafeb12e98e8de8095b34ac3070c17566c046793c1c37cd3d64413bc368e3`。


#### 从 TypeScript 召回入口交付已核验的完整路径

`7dfa8ca` 让选配的 `fact.path.recall` 通过 `engine.recall()` 交付有界完整路径。查询规划沿用已有 Python 关系规划说明，使用宿主声明的入库谓词保留原始拼写。路径经过当前读空间、来源权限、业务时间、完整预算和版本复核。正常召回负责处理回退。

在 24 从空库载入同一份公开开发历史，并把冻结的计划交给正常 TypeScript 召回入口。**100/100** 题的路径选择一致，**32/32** 个选中来源集合一致，提交给证据读取器的引用为 **152**。81 道带计划题的 P50／P95 为 **16.49／32.87 毫秒**。此轮使用固定规划响应和空的回退检索器，未调用模型，未重新形成、答题或评分。回执目录 `ts-live-fact-path-exact.WJHuaETl`，`verified.json` SHA-256 为 `9e116f4abd2810a2dc119379238a14dc8ed4d0c8cffc5a5b7e41773280b7d3f3`。


#### 用正文索引给持久化技能排序

`7db73bf` 的 TypeScript 技能检索按已索引的标题、主体和正文匹配查询。使用外部正文卷时沿用同一份词法索引。读空间、精确引用白名单和当前记录约束继续由 SDK 处理。内联、文件持久化、权限收窄和撤回均有回归用例。

在 24 取 ALFWorld 公开开发评测同一份 115 局回执。110 局实际交付了多条技能。仅比较各局已交付的精确版本与原始检索查询，所涉及的 58 个技能版本均有词法索引且正文在文件卷中。正文索引改变了 79/110 局的技能匹配顺序，其中 67/110 局的首位发生变化。这是排序诊断，最终交付和原生成功率由冻结的 `check-20` 配对检验。诊断回执 `ts-alfworld-indexed-skill-audit.VcR13JCC/verified.json` 的 SHA-256 为 `ddaa0e92310867c6b929e4de89126653c03d6064181040082e9b083abd452dc3`。原生候选预检 `ts-alfworld-skill-body.a3J6mYx4` 已通过，配对 SkillNudge + streamICL。

该轮 `check-20` 采用 `2026-W52` 冻结顺序，从空记忆开始。**20/20** 对共同有效，TypeScript **12/20（60.00%）**，同批 SkillNudge + streamICL **14/20（70.00%）**，相差 **−10.00** 个百分点，逐局 **1 胜、16 平、3 负**。离线重放 **40** 条原生轨迹并核对候选侧 **264** 条工具执行收件。候选在 **15/20** 局实际交付了技能，共 **30** 条。筛选仅包含该排序装配和同期原生竞品。

`ts-alfworld-skill-body-independent.tfIaA70z/alfworld-snapshot.json` 的 SHA-256 为 `ec9e9a6d0a9423199d84bd3ab83340d6ab4ad064db4836afeb2fce82f1a5702b`，同目录 `verified.json` 为 `9510870e62e1b31f4c24600e8608c00e2b606f451bd2bb03ad91b29a8aaa0df8`。实际装配记录的配置摘要为 `7e958a582c753d5d01b51b54c04daa98ffedef8ff47d219fb8141d752cabbfa0`。

TypeScript `f1c3a6f` 修复行动记忆组装的两个证据丢失问题。技能或示例放入预算后才提交对应的来源移除，显式请求证据和关联证据组成员保留。新增两项回归分别复现了被拒绝的技能丢掉已选来源，以及示例替换了关联证据组的成员。修复通过 **53** 项 TypeScript 和 **451** 项 Python／跨语言测试及 **80** 个子测试，记忆与沙盒的 **5** 项集成测试也通过。原生任务收益待新配对验证。

24 上在上一轮 `7db73bf` 的检出只回移植行动证据修复，得到 `fbac37e`。新运行 `ts-alfworld-action-evidence-native.lC2iOaeF` 以同一 `2026-W52` 公开开发顺序从空记忆重新执行 **20** 局，使用原生 SkillNudge + streamICL 同期对照、原候选装配和共享生成限流。相同题序用于检验修复在原生流程中的影响。冻结的 `plan.json` SHA-256 为 `445a86b833a4f4559c91ac741f78b22543e6fb10b4be665f74f034a97d1507f4`。


修复候选 `fbac37e` 的前 **4/20** 局已独立重放 **8** 条原生轨迹，候选的 **68** 次工具执行均通过收件核验。**4/4** 对共同有效，候选 **2/4（50.00%）**、同期 SkillNudge + streamICL **3/4（75.00%）**，相差 **−25.00** 个百分点（0 胜、3 平、1 负）。该分数对应修复批次的已完成前缀。回执目录 `ts-alfworld-action-evidence-prefix-audit.pW5Ft6nC` 的 `alfworld-snapshot.json` SHA-256 为 `2c82d972237425988bff6245e4d0704b06735c84def38d05516653803a45e877`，`verified.json` 为 `14ee34f43952b3845666259cd13d43bcd515c7726fb0453ed4511e0b567c9051`。

同一修复批次复核至 **5/20** 局。原先 **4** 局逐条验证后复用，第 **5** 局两侧原生轨迹重新执行，累计核验候选 **88** 次工具收件。**5/5** 对有效，TypeScript **2/5（40.00%）**，同批原生 SkillNudge + streamICL **3/5（60.00%）**，差 **−20.00** 个百分点（0 胜、4 平、1 负）。验证覆盖已提交配对，当前未完成局单独留在原队列。独立复核 `ts-alfworld-action-evidence-prefix-audit.FcO4fvsU/verified.json` 的 SHA-256 为 `eae270120e5c85901a276a194d782567bb8c154788f6c40ec3115e71c206df1e`。

修复批次 `fbac37e` 已复判前 **17/20** 局。前 **5** 对逐条核对后复用，重放新增 **12** 局的两臂原生轨迹，累计核验候选 **238** 次工具执行收件。**17/17** 对共同有效，候选 **10/17（58.82%）**，同批原生 SkillNudge + streamICL **12/17（70.59%）**，差 **−11.76** 个百分点（0 胜、15 平、2 负）。候选在 **12/17** 局交付过技能，共 **24** 条。同一题序的修复前批次候选也是 **10/17**，逐局相同，原生对照在该批为 **11/17**。三局仍待原队列结算。独立复判 `ts-alfworld-action-evidence-replay-17.fenukqj1/verified.json` SHA-256 为 `d7b1133ccec46b7760760c4a495be2f32fb9d123a3b8130b81879e3832eccb9b`。

同一修复批次 `fbac37e` 已独立复判 **19/20** 局，**19/19** 对有效。TypeScript **12/19（63.16%）**，同批原生 SkillNudge + streamICL **14/19（73.68%）**，相差 **−10.53** 个百分点（0 胜、17 平、2 负）。逐条核对已复判的 **17** 局，并重放新增 **2** 局的双臂原生轨迹，两侧均成功。累计核验候选 **254** 次工具执行收件。候选在 **14/19** 局交付过技能，共 **28** 条。回执目录 `ts-alfworld-action-evidence-replay-19.sn11yk1a`，`alfworld-snapshot.json` SHA-256 为 `3a225d9f44dbf7042f67babae53c16d224e9ede7dd41c1d6fde27b3284fd75af`，`verified.json` 为 `2976ad12ae542f0a283eac60914e85471b2c6db339d74c11561191853d84c7c1`。

修复批次 `fbac37e` 全部 **20/20** 局已独立复判，**20/20** 对共同有效。TypeScript **12/20（60.00%）**，同批原生 SkillNudge + streamICL **15/20（75.00%）**，差 **−15.00** 个百分点（0 胜、17 平、3 负）。原先 **19** 条配对回执逐条一致。最后一局原生对照通过，候选未通过，双臂轨迹在原环境复现判分。累计核验候选 **274** 次工具执行收件，**15/20** 局交付技能，共 **30** 条。末轮回执 `ts-alfworld-action-evidence-replay-20.y3bbd9tp/verified.json` SHA-256 为 `7bae35a6d121701a5974ad74a7380d3a872b7f44fd50c596d50b575bac247e4c`，同目录 `alfworld-snapshot.json` 为 `9b9c9f703337cd56d47d1ccda9bc167360a1c222f41ecd3465ab207a34834531`。

TypeScript `c6a8fca` 在移动单条技能前按新位置试算预算，只在前置成功后替换最终证据。旧实现会先移除所有准备前置的技能，其中一条移动失败时会丢掉它原先可交付的版本。新增用例在旧版复现丢失，修复后保留原已选技能和来源。**60** 项 TypeScript、**451** 项 Python／跨语言用例及 **80** 个子测试和 **5** 项 Memory／Sandbox 集成用例通过。评估机将单文件修复回移植到原 `fbac37e`，得到 `d37f81f`。该候选通过预检并已启动 **20** 局原生配对，沿用原题序、原生提示、原生 SkillNudge + streamICL 和共享生成限流。冻结计划 `ts-alfworld-action-skill-admission.zWxCE5eM/plan.json` 的 SHA-256 为 `a256631fc509030f568868a3a883fe9c056a01d49e8ca221a8ed203469f51d39`。

隔离回移植 `d37f81f` 的首局 **1/1** 对共同有效，两臂均通过。原生复判核验 **8** 条候选工具执行收件。首局从空记忆开始，两臂的首个模型请求逐侧与 `fbac37e` 同局一致，首轮记忆均为 **0** 字符。独立复盘 `ts-alfworld-skill-admission-audit-01.5l4gsx4h/verified.json` 的 SHA-256 为 `fb5849e7bd9e6a6a626898e1b2717fe5565d31d05649d46cf8fb11f49e092143`，首请求核对 `ts-alfworld-skill-admission-first-input.w20_j94s/verified.json` 为 `634041c41550998438d7ed49911236b72ed650ef85c7b4f13ccd01a056308fd3`。

隔离回移植的独立复判扩至 **2/20** 局，首局原始回执逐条一致。**2/2** 对共同有效，候选与同期原生 SkillNudge + streamICL 各 **1/2**（0 胜、2 平、0 负）。第二局候选交付 **1** 个历史样例，两臂均未通过。复判共核验候选两局 **28** 条工具执行收件。复盘 `ts-alfworld-skill-admission-audit-02.7xuhw_4o/verified.json` SHA-256 为 `4a1398cb3d9ae97c6aed61094aad22563ec0cd4b1e5551fafc5b99c04329f8b9`。

隔离回移植已复判 **4/20** 局，前两局原始记录逐条一致。**4/4** 对共同有效，候选 **2/4**，同期原生 SkillNudge + streamICL **3/4**（0 胜、3 平、1 负）。复核核验 **68** 条候选工具执行收件。回执 `ts-alfworld-skill-admission-audit-04.6gtjmbxa/verified.json` SHA-256 为 `1b1cabde8419836e1f017d758233d1bed63c9f6b06cb96db698ad433304d92dd`。

隔离回移植 `d37f81f` 已复判 **6/20** 局，前 **4** 局原始记录逐条一致。第五局两臂均失败，第六局两臂均通过。**6/6** 对共同有效，TypeScript **3/6**、同期原生 SkillNudge + streamICL **4/6**，差 **−16.67** 个百分点（0 胜、5 平、1 负）。候选 **95** 条工具执行收件通过核验。复核 `ts-alfworld-skill-admission-audit-06.1ldhzbf1/verified.json` SHA-256 为 `f4eba317b94deddc126ff88edd4daf68ea2554acd87417f7fb378bc352059c38`，原始快照为 `39f04e4a169c3b576d22060a717c4c8a6cc5a4eb428643e2a46579b20b1e53b7`。

隔离回移植 `d37f81f` 已复判 **8/20** 局，前 **6** 局原始记录逐条一致，新增两局两臂均通过。**8/8** 对共同有效，TypeScript **5/8**、同批原生 SkillNudge + streamICL **6/8**，差 **−12.50** 个百分点（0 胜、7 平、1 负）。候选 **116** 条工具执行收件通过核验。复核 `ts-alfworld-skill-admission-audit-08.1bdiysuc/verified.json` SHA-256 为 `7884d8549af50256176bb266578d74630a42d436eae6bbdafb52446db9b2ede8`，原始快照为 `68df9ab3bec836a70a1568119ea4f01e97536111c2b3fae1c6b1d7000dde6f76`。

隔离回移植 `d37f81f` 已复判 **11/20** 局，前 **8** 局的原始记录逐条一致。**11/11** 对共同有效，TypeScript **6/11**，同批原生 SkillNudge + streamICL **7/11**（**−9.09** 个百分点，0 胜、10 平、1 负）。累计核验 **172** 条候选工具执行收件。回执 `ts-alfworld-skill-admission-audit-11.qbuy7xhr/verified.json` SHA-256 为 `ca31e951754012b7dac92e863c6f5f37aff029484d09cfd1adc5395225fc1f89`，原始快照为 `b1ad49a9f55b70a4a48d8b6d6ec7ca3f256c053dab72238b704d0d321b5e16b2`。

隔离回移植 `d37f81f` 已复判 **13/20** 局。前 **11** 局原始回执保持一致，新增两局由双方共同完成。**13/13** 对有效，TypeScript **8/13**，同批原生 SkillNudge + streamICL **9/13**（**−7.69** 个百分点，0 胜、12 平、1 负）。累计核验 **191** 条候选工具执行收件。复核 `ts-alfworld-skill-admission-audit-13.wr29c2no/verified.json` SHA-256 为 `5a1c3eb9d3c22e42f50c7b0cba02e361f28fdd2c48e0c73b3b22c125ffca0091`，原始快照为 `a960fc1989eedfe7b1f0fdb025286085e393d301a1347012bde4b2cbeffe7859`。

隔离回移植 `d37f81f` 已复判 **17/20** 局。前 **13** 局的原始记录逐条一致，新增四局均同分，其中三局双方通过、一局双方失败。**17/17** 对共同有效，TypeScript **11/17（64.71%）**，同批原生 SkillNudge + streamICL **12/17（70.59%）**（**−5.88** 个百分点，0 胜、16 平、1 负）。累计核验 **238** 条候选工具执行收件。独立复核 `ts-alfworld-skill-admission-audit-17.l_yftzqu/verified.json` SHA-256 为 `371669f49d837143c4e4a7b4e0bd5e66e130ff307a23ce32ee8a36f1ca477d6e`，原始快照为 `5d30d67a504a0158aa91fda8e37c001fe32553d2d66d1231f3e9812ac675a0b8`。

隔离回移植 `d37f81f` 完成 **20/20** 局原生配对，前 **17** 局原始记录和协议逐项一致。**20/20** 对共同有效，TypeScript **14/20（70.00%）**，同批原生 SkillNudge + streamICL **15/20（75.00%）**（**−5.00** 个百分点，0 胜、19 平、1 负）。独立复判验证 **260** 条候选工具执行收件。`ts-alfworld-action-skill-admission.zWxCE5eM/independent-native.json` 的 SHA-256 为 `f99b7cbae65d20b5870bebbb02143d4e40ef2cc8b7253632493ff7fff20821be`，同目录 `run/alfworld.json` 为 `2e4aff9e1ab356ab8be1ff7bc3c176f31a8def7d54aa39fbbad01607c5011321`。

跨批按冻结题序对照 `fbac37e` 的 **20** 局，候选从 **12/20** 到 **14/20**（**+10.00** 个百分点，2 胜、18 平、0 负）。两次运行的原生对照均为 **15/20**，逐局成绩相同。首个请求摘要逐侧核对时，候选 **2/20** 局相同，原生对照 **5/20** 局相同，无法单独归因两局改善。离线核对 `ts-alfworld-skill-admission-final-comparison.kyqdrv7f/verified.json` 的 SHA-256 为 `842235c2d8fd26ebdc537866aaad6c44a3ec6054895c57d054340e9dc0d648a7`。

#### TypeScript 召回阶段归档

TypeScript 评估桥接层把实际召回的通道和阶段计数、组装判断写回逐题归档。开启本地评估归档时，同时记录通过授权回读、扩展、段落筛选、排序、进入组装、组装输出和最终交付等阶段的来源及派生记忆版本和名次。正文长度按 TypeScript 使用的 UTF-16 代码单元记录。组装判断只覆盖组装器实际处理的候选，达到条数上限后未遍历的后缀仍可通过阶段名单定位。

评估归档中的阶段名单仅在存储快照稳定且没有使用限制时采集，受来源保留策略约束。请求里出现仅限本次使用的证据时，整次归档只保留匿名计数和耗时。SDK 的公开召回诊断仍只返回匿名统计与组装判断。桥接端到端回归覆盖开启诊断前后交付一致、授权收窄、撤回、候选在组装阶段落选，以及普通诊断不会请求阶段名单。回放读取旧归档时仍支持原有 Python 组装字段。

两份冻结 LoCoMo 历史中原生 AI-Memory-Book 独有的 **53** 条完整原话尚未按阶段归因。先从 `conv-26` 与 `conv-43` 各取原公开题序前 **5** 题，使用只回移召回诊断的 `79359143`（基于冻结引擎 `1437923`）。回放以独立存储副本运行，沿用原问题、共享辅助服务、**48,000** 字符和 **160** 条预算。只有复现原入模正文摘要、交付引用顺序及证据选择摘要，才接收对应阶段名单。生成调用上限为 **0**。24 的 Node **24.11.0** 已验证实际插件装配和原归档逐项一致，当前等待原辅助服务恢复。首次预检把公开题单误作原数据文件，摘要校验在召回前拦截。更正后分别核对题单文件摘要及其绑定的原数据摘要。

回放目录 `ts-locomo-frozen-recall-trace-v2.Kjex7r5X` 的 `plan.json` SHA-256 为 `1eddab43b831774cf4850da440699f57945798d55fdd5b5ae8c2891bd9b80f28`，`assembly-proof.json` 为 `b1f26ffa21364c31a5257ab91c46affb8d5f587dd917125d00b859a586478d47`。[两份历史覆盖核查](sota-reference.md#第二份-locomo-完整开发历史)

扩展批已冻结其余 **1,297** 道 LoCoMo 公开开发题，覆盖八份历史。与前一批 **10** 道逐题对账，两批合计恰为原冻结 **1,307** 道。新增批按原题序独立运行，使用同一诊断提交 `79359143`、引擎 `1437923`、共享辅助模型和预算。只在最终正文摘要、交付引用顺序及证据选择摘要均复现时接收阶段名单，其他题保留验证状态。回放保持生成调用上限 **0**，不使用作答得分或原话标注取题。24 的隔离进程已通过计划校验，原辅助服务仍报告 `ConnectError`。计划 `ts-locomo-frozen-recall-trace-all.6H3M3IDX/plan.json` 的 SHA-256 为 `5a616dbe7d43d5c5dcdf0e0d86bd4f46833e44e1a7edbc94a9b707c956bdac62`。

#### 提前核验 LongMemEval-S 的 TypeScript 归档与原生对照

同环境独立判分开始前，先在冻结的 120 道公开开发题上核对已归档的 23 个原生 MemOS OSS 检索分片。其中 **107/120** 个对照通过现有收件校验，**10** 个历史收件缺少出站查询证明，另 **3** 个形成时 Qdrant 未就绪。随后从当前已有的 **4/4** 个 TypeScript 逐题归档重建入模正文并按摘要核对。预检未进行新模型调用，107 是对照侧可用数，最终共同有效分母由完整配对确定。

只读核验器统一按归档实际 SQLite 文件选读，TypeScript 保留原生 Unicode 引用键、业务有效区间与文件正文摘要校验。24 上的待评分入口先加载冻结的 Omni 依赖，使用 Hugging Face Hub 0.36.0，复用正在生成的候选归档。候选、题单、取证预算和原生判分入口均沿用冻结版本。预检回执 `ts-longmemeval-memos-control-preflight.GprtJKA1/verified.json` SHA-256 为 `240101f879d112df26894a86e396af95880fef0566759a8b56db8737ed570e7b`。


LongMemEval-S 现可在 120 题候选归档尚未全部完成时，按原冻结顺序独立复核已经完整落盘的历史。24 取第一份带原生出站查询证明且候选全部落盘的分片，即零基偏移 10 起的五份公开开发历史。两轮预检均得到 **4/5** 个可配对上下文。另 1 份缺少通过核验的 TypeScript 入模正文，保留在计划分母。范围只随历史归档与原生检索可用性决定，评分继续使用同一模型和原生协议。

`ts-longmemeval-verified-history-slice.2St70LPc/candidate-snapshot.json` SHA-256 为 `ce56a67ddb445342f25449689c068b6beac073819572f3e8276b7d5945a58a5f`，`pair-plan.json` 为 `e7a9f9de135e8e42fe4f88cc9cbbf990f5b9858544de6f73eea827c61bb147ab`。4 对同环境原生作答已启动，独立判分复核按原快照排队。

首个 LongMemEval-S 分片的原生答题已经收件，独立复核 **8 个**答题交换。五份冻结历史中 **4** 对共同有效，TypeScript 候选 **4/4**，同批原生 MemOS OSS **3/4**，差 **+25.00 个百分点**，逐题 **1 胜、3 平、0 负**。另 1 份在作答前因缺少已核验的候选入模正文排除。这是一份早期分片，原 120 题开发池继续运行。评分完成后的汇总曾因重复的 `formal` 字段退出。离线复核直接读取原生答题回执生成报告，未重复作答。`ts-longmemeval-verified-history-slice.2St70LPc/independent-native.json` SHA-256 为 `fc61be1017bff3353e110620b681cf4fdd9d9b5d4a9523521d10e724a9fb0742`。

#### 对话归档的形成失败隔离

24 核对原冻结 `950d17e` 的 LongMemEval-S 归档，**32/120** 份历史已写出逐题回执。四路工作进程与各自的 SQLite 文件逐一绑定。第 **9、25** 题有存活桥接进程，版本和处理器进度均为 **0**，最近写入分别在约 **33.6** 和 **20.3** 小时前。相同快照中第 **35、36** 题分别已写入 **586、476** 条版本。只读核验 `ts-longmemeval-uncommitted-bridge-bindings.aE4CgeiW/verified.json` 的 SHA-256 为 `a30b32caef12d4f0439195fb2e79859f52868d2336083c50e51bc8dd2e8cf381`。原队列仍在运行。

随后用同一只读核验脚本复查四条原始队列。候选归档仍为同一份 **32/120** 历史快照，四个桥接进程身份保持一致。第 **35、36** 题的已落盘版本由 **586→595**、**476→499**，聚合归档尚未纳入这两份历史。第 **9、25** 题原库仍为 **0** 条版本。这次核验零新增模型调用。回执 `ts-longmemeval-archive-lane-audit.NvblvTAt/verified.json` SHA-256 为 `852583739e6173845845d86a527aa98bd714fa73eee35d383e0d23c24495d3b5`。

并行回归复现了另一个失败路径。形成阶段收到桥接错误后，旧归档入口继续从该进程读取版本目录，第二次错误中止同组工作。新入口把失败历史逐题写入无效回执，保留其已落盘的 SQLite；其余历史正常读取证据、召回和归档。测试以三份合成历史并行运行，一份按原题序留下错误，另外两份完成上下文归档，答题和裁判模型调用均为零。评估回归 **291** 项及 **32** 个子测试通过。24 的隔离回归 **3/3** 项通过，`ts-dialogue-formation-error-regression.krqVk5f9/test.log` SHA-256 为 `ace9e69c68a6bc870e6e566e414cf4416d62debce76fa038056087a2b5892baf`。

评估桥接现在把模型与向量回调绑定到发起该回调的 Node 进程。读取流结束或遇到无法解析的帧时，桥接先通知等待中的调用，再取消并回收该进程尚未完成的宿主回调。回调回复写入失败也会使等待中的请求明确失败。

24 的隔离回归使用实际 `GenerationGate`，先让模拟模型回调占用唯一名额，再让子进程返回无法解析的帧。旧版的等待请求虽已失败，名额仍被回调占用。修复后桥接退出前释放该名额，下一次请求成功取到同一名额。冻结提交 `f27ef61` 在 24 的完整 Git 检出执行桥接和评估协议测试，共 **176** 项通过，包含真实 Node 桥接的写入、召回、执行和 Unicode 正文回读。该试验未发起在线模型调用。

回执 `ts-memory-bridge-callback-cleanup.pdT3AHVV/original.log` SHA-256 为 `5d7678298b3b404343968e6698c169852d500cc27763285d3baf7c73f8eb1dc8`，`fixed.log` 为 `ced9dcc1f8a214e8521b1d0e67ed064276c4b69dbebe1e54448f26e3f3422156`，`frozen-tests.log` 为 `d4c874479a07e6b81dc4a075904e7b891201fdda03d50292951db7689ed8ce96`。

近期只读复查冻结原队列已归档 **34/120** 份历史。四条桥接进程分别绑定第 **9、25、37、38** 题的 SQLite。第 **9、25** 题仍为零版本，距最近库写入约 **36.5、23.2** 小时；第 **37、38** 题分别有 **580、491** 条版本，处理器进度序号 **263、78**，最近写入在核验前 **32、4** 秒。复查包括 WAL 文件，新增模型调用为 **0**。`ts-longmemeval-live-archive-lanes.oLsL8HTa/verified.json` 的 SHA-256 为 `65d1d8307e75c9e34e1605ce91048e4165cc555c04d520e91c53ed940e000255`。

同一原始队列再次只读核验证明第 **37、38** 题的已落盘版本升至 **615、560** 条，处理器进度序号升至 **420、222**。四个桥接进程身份一致，第 **9、25** 题原库仍为零版本。已发布归档仍为 **34/120**，各题是否可计入配对以最终逐题归档和原生复判为准。回执 `ts-longmemeval-live-archive-lanes.XcizGktV/verified.json` 的 SHA-256 为 `4bc5fed579ebfa6111adeb6488aab34af918e48d69bb68a1776c2ce8af14f403`。

#### 对话档案形成请求的传输复核

24 核对了冻结 TypeScript `950d17e` 已落盘的 **32** 份 LongMemEval-S 公开开发历史。按原归档逐历史、逐请求复算，只使用形成请求摘要、响应核验状态及错误类型。**8,017** 次形成调用中，**7,860** 次通过响应模型核验，**157** 次（**1.96%**）为 `APITimeoutError`，涉及 **31/32** 份历史。全部 **157** 次都能在同一历史中找到后续同请求摘要的已核验响应。在全部 **7,860** 次已核验响应中，同历史成功请求的精确重复有 **37** 次（**0.47%**），分布于 **13** 份历史，单份最多 **11** 次。相同 TypeScript 提交的 LoCoMo 冻结开发归档 **8** 份历史、**1,307** 题没有形成模型调用。复核未访问问题答案，也没有新增模型调用。

此批结构化请求的传输时限为 **90** 秒。新原生对话归档沿用已用于原生答题入口的网关计时，分别记录准入排队和 HTTP 耗时。计时沿用原模型、模板、准入及重试。当前在跑的归档继续按冻结版本结算。

回执目录 `ts-dialogue-formation-transport-audit.DUXVJGpV` 的 `verified.json` SHA-256 为 `691b3f0c7e70abcf831ef0e53ff2e28d869c60fdf3741ca1ea7c5f70368715a4`，`audit.py` 为 `853d401fbfe6384934870a9792012c6b8e7941feccb94f311cec86210c94428e`。同时保存两份仅含历史与请求摘要、传输状态的复算输入，LongMemEval-S SHA-256 为 `a08e1d7ea22aa8777cd0cd7f07b4b6332df00828049a0cc0855339d3921e02e8`，LoCoMo 为 `19e80f0f008b9103c6e133094ccf0ef3970c20fb852a855f7d0a94860d6b80d3`。

#### LongMemEval-S 跨版本形成核验

24 只读比较 TypeScript `950d17e`（`2.0.1`）与 `1437923`（`2.0.2`）前 12 个冻结位置中均已完成的 **11** 份公开开发历史。两轮沿用同一 **120** 项题序、语料、模型、辅助服务、预算和共享准入。逐历史复核现有归档，新增模型调用为 **0**。

两轮的 **5,455** 个原始来源版本一致，比较时排除写入时间。各自 **2,714** 次成功形成请求的摘要序列在 **11/11** 份历史上相同。派生版本分别为 **2,132** 和 **2,151** 个，其中 **1,983** 个按历史、层和正文摘要配对一致，排除版本标识与写入时间后，有 **1,932** 个完整存储记录一致。最终上下文逐字一致为 **0/11**。形成收件保留请求摘要及响应核验信息，用同一冻结配置显式封存存储才能复用该次形成。

回执目录 `ts-longmemeval-cross-version-formation-audit.hEbqNsbR` 的 `verified.json` SHA-256 为 `1bd6c4575368c52baabf901b5d9f40d84ef29a91c59e35b54a6894b9b9fad96b`，`plan.json` 为 `cf6edb6f20f1be8edaf993113f0764042828d366ed0d403b31306554dc106f7f`。

#### PersonaMem-v2 冻结 TypeScript 候选的归档读取恢复

24 的 118 历史原生 MemOS OSS 配对首次在复核 TypeScript 入模数据时失败。评估器尝试打开 Python 文件名 `memory.sqlite3`，实际语义库是 `memory.node.sqlite3`。整轮尚无已签发共同有效配对。以候选冻结提交 `ecb9f19` 为父提交，在隔离分支的 `d1872c3` 仅更新原生归档读取器。TypeScript SDK、VFS、候选工厂和模型清单保持原冻结版本。

从原失败任务逐条重建 **86** 条证据和 **47,925** 字符的原入模正文，正文摘要 `1ccfbb3b40f43e7c891aede9a50b67b18db413a398bd7727a50ff482096f6937` 与实际作答收件一致。新批次沿用原题序、模型配置、生成准入及 118 历史计划，`batch.plan.json` 逐字一致（SHA-256 `3d40fdab7d3039b267e7f7b2945fb84aae5c928fa5b13fff99b6fe9af925e423`）。恢复批次为 `ts-persona-frozen-ts-archive-recovery.vvFSv20h`，归档复核 `archived-delivery-verified.json` SHA-256 为 `3debd24bc93572d20157c3dccd73cb04bbb52324283c4b935384e1e67814fb6e`。首次运行的部分交付保留供核验，没有复用其判分。

从恢复批次固定 **22/118** 份已签发历史，在独立进程中按原题单复核实际入模、双方收件和官方判分。共同有效 **21** 对，TypeScript 与原生 MemOS OSS 均为 **11/21（52.38%）**，候选 **1 胜、19 平、1 负**。另 1 对在候选形成阶段失败。候选与竞品的答题前形成 P50 为 **626.46／237.76 秒**，在线召回 P50/P95/P99 分别为 **2.09／2.58／3.06 秒**与 **2.37／3.24／4.45 秒**。

独立复核目录 `ts-persona-recovery-prefix-audit.v4aew9ra` 中，`paired.json` 的 SHA-256 为 `6fc6691c7f781054c3c87d21e92ac3c129cd7fccf431789aea5c1ea6393a68c9`，`snapshot.json` 为 `866d2d7da37bd1f66b13f750b1deb0f6de8f746ce21fcd73ea79edc4f862ef15`，`verified.json` 为 `6ae5ddbb941d86fa4f619db708c2dcd231285f26f208e4a5e40ae1d747addd8b`。

扩展复核覆盖原恢复批次连续签发的 **31/118** 份历史，前 **22** 份回执逐字一致。**29** 对共同有效，TypeScript 与同批原生 MemOS OSS 均为 **15/29（51.72%）**，逐题 **2 胜、25 平、2 负**。第 **20** 位用户的候选形成报 `RuntimeError`，第 **23** 位用户的候选作答报 `EmptyLengthLimitError`。两份继续计入计划分母。扩展审计 `ts-persona-recovery-prefix-audit-extended.SSgaYe8H/verified.json` 的 SHA-256 为 `d9d5f71aa17f0680bfa87d343c7862d35c15e09cfc8d2459e335d6ecb3a95417`，后续历史按原计划评分。

同一恢复批次继续复核 **33/118** 份已签发历史，前 **31** 份原始配对逐字一致，原先的两个失败仍计入计划分母。**31** 对共同有效，TypeScript **17/31（54.84%）**，同批原生 MemOS OSS **16/31（51.61%）**，差 **+3.23** 个百分点（3 胜、26 平、2 负）。相同冻结批次继续运行。独立复核 `ts-persona-recovery-contiguous-audit.3NJoBzan/verified.json` 的 SHA-256 为 `3f7276df13eb6107e801977adb4dd1f608ca013ded4570d10892f708ca631f66`。

恢复批次继续复核至 **35/118** 份已签发历史，前 **33** 份原始配对逐字一致。新增两对双方均答对。**33** 对共同有效，TypeScript **19/33（57.58%）**，同批原生 MemOS OSS **18/33（54.55%）**，差 **+3.03** 个百分点（3 胜、28 平、2 负）。独立复核 `ts-persona-recovery-contiguous-audit.C22bVI97/verified.json` 的 SHA-256 为 `b678358d2d4abca588bcd1d3646679cff7eb4803bbecd49cc63ec93b56c42198`。

恢复批次继续复核至 **37/118** 份已签发历史，前 **35** 份原始配对摘要逐条一致，原先两项候选失败保留。**35** 对共同有效，TypeScript 与同批原生 MemOS OSS 均为 **20/35（57.14%）**，逐题 **3 胜、29 平、3 负**。独立复核 `ts-persona-recovery-contiguous-audit.IHCr2uK5/verified.json` 的 SHA-256 为 `7c20550fb91674c5f076e09c01fb09f1d601e38caea7a47d5fbd5d7676bf4cdb`。

恢复批次继续复判至 **39/118** 份历史，前 **37** 份原始配对摘要逐条一致，两项候选失败保留。**37** 对共同有效，TypeScript 与同批原生 MemOS OSS 均为 **21/37（56.76%）**，逐题 **3 胜、31 平、3 负**。独立复核 `ts-persona-recovery-contiguous-audit.0dXemAfO/verified.json` 的 SHA-256 为 `4a800d07eaace9bcd59f028f8a194d0ee461c7a9bddebdb4be7144be0014a214`。

恢复批次的独立复判推进至 **43/118** 份历史，前 **39** 份配对回执逐字一致。**41** 对共同有效，TypeScript **25/41（60.98%）**，同批原生 MemOS OSS **24/41（58.54%）**，差 **+2.44** 个百分点（4 胜、34 平、3 负）。新增四对为 1 胜、3 平。独立复核 `ts-persona-recovery-next-prefix.Jphbbs2Q/verified.json` 的 SHA-256 为 `9d1aed5772af420b3b785e7dfd3f238652b38d1938d884b507849161bff0ab58`，同目录 `snapshot.json` 的 SHA-256 为 `ffb24b75eef90208fd88b458a3e668162811283e6a4a1eb5cc9297926517e2a9`。

第 **44** 位用户在两臂均答对，前 **43** 份配对回执逐字一致。累计独立复判 **44/118** 位用户，**42** 对共同有效，TypeScript **26/42（61.90%）**，同批原生 MemOS OSS **25/42（59.52%）**，差 **+2.38** 个百分点（4 胜、35 平、3 负）。独立复核 `ts-persona-recovery-next-prefix.eJiFXbFK/verified.json` 的 SHA-256 为 `83db2f3a6f2e4af075fbe882d292b0b315490f3cb35d37281533d1f72f0ddde3`。

恢复批次沿同一冻结题序复判至 **56/118** 位用户，前 **44** 份配对回执逐字一致。**54** 对共同有效，TypeScript **36/54（66.67%）**，同批原生 MemOS OSS **32/54（59.26%）**，差 **+7.41** 个百分点（7 胜、44 平、3 负）。两份原候选失败继续计入计划分母。独立复核目录 `ts-persona-verified-prefix-056.815qs90t` 中，`verified.json` SHA-256 为 `383d9cc18046ff41e692489a143991ae28e7ab1df1a107d3120cd010e612adda`，输入快照 `snapshot.json` 为 `040f8a8e6614b346f5ee47b403d0b8882c67e63704c2255bd430575700d2ec90`。其余用户按冻结顺序评分。

主批次复判到 **60/118** 位用户，前 **56** 份配对回执逐条一致。**58** 对共同有效，TypeScript **39/58（67.24%）**，同批原生 MemOS OSS **35/58（60.34%）**，差 **+6.90** 个百分点（7 胜、48 平、3 负）。原先两份候选失败仍留在计划分母。独立复判 `ts-persona-verified-prefix-060.s59fly2v/verified.json` SHA-256 为 `6883ff4bdbd14e6f7ef587e7bdcecbff2274254dec22878b54509e1fca11d41a`，同目录输入快照 `snapshot.json` 为 `0ef63071086ae974bcae898fda38f098bae28f1b432d3ad8ad82bd632253a13b`。

在相同冻结题序上独立复判至 **62/118** 位用户，并逐条核对前 **60** 份配对回执。**60** 对共同有效，TypeScript **39/60（65.00%）**，同批原生 MemOS OSS **35/60（58.33%）**，差 **+6.67** 个百分点（7 胜、50 平、3 负）。新增两题双方均答错，原先两份候选失败继续计入计划分母。回执 `ts-persona-verified-prefix-062.3hocfw3q/verified.json` SHA-256 为 `3154261f3ebf77cfb7de5d5e4980830e50c27e8223e57f0bc260f10e5a02241f`，`snapshot.json` 为 `43799688975936d0504224dcfcf5f8da9446e72415cfd79cd734c79eca727b52`。

PersonaMem-v2 按同一冻结题序扩至 **65/118** 位用户，前 **62** 份配对回执逐条一致，**63** 对共同有效。TypeScript **41/63（65.08%）**，同批原生 MemOS OSS **37/63（58.73%）**，差 **+6.35** 个百分点（7 胜、53 平、3 负）。新增三题均为平局，其中两题双方答对。复核 `ts-persona-verified-prefix-065.utki9vqq/verified.json` 的 SHA-256 为 `989fbe9cf972cb147ab130313b72ba27174c92975d8bf16915511a8f087df45f`，`snapshot.json` 为 `baa4429cccea45268b7ad410ce956d36f7382a7707940aa8bc94cf61b0961781`。

冻结题序已独立复判 **70/118** 位用户，先前 **65** 份任务回执的 SHA-256 逐份一致。**67** 对共同有效，TypeScript **42/67（62.69%）**，同批原生 MemOS OSS **39/67（58.21%）**，差 **+4.48** 个百分点（**7 胜、56 平、4 负**）。新增五题中 **3** 平、**1** 负、**1** 对因共享模型协议无效。

第 **68** 题的存储和两侧辅助服务核验通过。原生 MemOS OSS 在形成阶段有一项生成操作三次请求均为 `APITimeoutError`，没有同请求、同操作的成功回执，原生判分保留在归档中。该题收件 `tasks/068/paired.json` 的 SHA-256 为 `b7cc015b6eec10e818f002adf4d37be059bb4077359f2feb6b40780c1674e769`。复核目录 `ts-persona-verified-prefix-070.ebera2c_` 中，`verified.json` 为 `85b53a3a210eafe49fd560dc3cb1dd4f329e39a877059537390240324b79410d`，`snapshot.json` 为 `778396876222bf0eebd309cdc04f5a3b9fdb9ebe3d7168c567c4a17d06bd86c7`，`paired.json` 为 `8584a65cc86a361a285d4277ed89671f8eb3efdacd79c8e1c98f80f716918f14`。

第 **68** 题的独立补跑已进入 MemOS OSS 形成。沿用同一公开开发历史、模型、原生提示、共享生成限流和原镜像，使用新的本机存储实例。补跑工作进程契约与原收件逐字段一致，首个快照已记录 **2** 项生成和 **6** 项辅助调用。原生入口通过 `--reuse-advanced-from` 固定原候选交付、作答及模型收件。补跑单独保存，已核验的 **70** 份回执继续作为原批次证据。

调度目录 `ts-persona-position068-native-timeout.LLq48kAF` 中，`plan.json` 的 SHA-256 为 `024767ebd3d99c74662c4996defd0873e52ce062a9cee0f68247078c07797183`，`worker-contract.json` 为 `3f7f4271a3fba496ff4dc2be3f35a755a63939762f2a697bbd0d1367dbd9e78e`，原生配对预检 `paired.plan.json` 为 `0bf652c6ee5e22a14a66d449fd08b82807f250c57b2d1ee3b63b571c54c33f2a`。

第 **68** 题补跑已完成，原生判分、存储与共享模型核验均通过。新 MemOS OSS 形成有 **52** 份生成收件，原候选装配、正文、回答及模型收件逐项一致。此题 **1/1** 对有效，双方同为 **0/1**。独立复核 `ts-persona-position068-native-timeout.LLq48kAF/verified.json` 的 SHA-256 为 `2f616c9f44098e886e7484ce3da47caa9aa0fd3799dbf7f19a8dab7afe09c433`，`paired.json` 为 `8d71de17e8ac97dcdaf493516256ed1947634c39895ac7945072fc690e36b40a`。

从原 **70** 份快照逐份核对任务摘要，按原评分规则复算，并用已复判的补跑回执计入第 **68** 题。修复后前缀 **68/70** 对有效，TypeScript **42/68（61.76%）**，MemOS OSS **39/68（57.35%）**，差 **+4.41** 个百分点（**7 胜、57 平、4 负**）。原快照保持独立。合并复核 `ts-persona-prefix070-recovered-068.as6c6f2s/verified.json` 的 SHA-256 为 `9b1c56317a8b965a8e3ec475ec76bdaab36f41a236f8326e77b188ab7eeb4627`。

原批次已独立复判前 **73/118** 位用户。前 **70** 份原始任务摘要一致，原批次 **70** 对共同有效，TypeScript **43/70**，同批原生 MemOS OSS **42/70**。在同一冻结前缀计入已复判的第 **68** 题补跑后，**71/73** 对有效，双方为 **43/71（60.56%）对 42/71（59.15%）**，相差 **+1.41** 个百分点（7 胜、58 平、6 负）。原始复核 `ts-persona-verified-prefix-073._hilzfzi/verified.json` 的 SHA-256 为 `fc3cc9e3b6f5ac65d8d97b785710ac312d616b94681a39fb4509cd63709692fb`。合并复核 `ts-persona-prefix073-recovered-068.87vpjt6g/verified.json` 为 `15393ae27adb00ddb659bfef82858f8824cb8387057e46a64e8d372a46424261`。

原批次独立复判扩展至 **74/118** 位用户，前 **73** 份原始任务摘要一致。新增一对由候选独胜，原批次 **71** 对共同有效，TypeScript **44/71**，同批原生 MemOS OSS **42/71**。计入已复判的第 **68** 题补跑后，**72/74** 对共同有效，双方为 **44/72（61.11%）对 42/72（58.33%）**，差 **+2.78** 个百分点（8 胜、58 平、6 负）。复核 `ts-persona-verified-prefix-074.jpdmb922/verified.json` 的 SHA-256 为 `7f7a360a5398f28456f04df16bd3aeee6350f6d2f58a0e1b7c93ca838c157304`，合并复核 `ts-persona-prefix074-recovered-068.364225vg/verified.json` 为 `b700262abbebe23ab1a02acd10a74a0ed4b1e8b5318e849bcc0eb50bebf28cdc`。

原批次独立复判扩展至 **75/118** 位用户。前 **74** 份原始任务摘要一致，新增一对候选独胜。原批次 **72** 对共同有效，TypeScript **45/72**，同批原生 MemOS OSS **42/72**。计入第 **68** 题已复判补跑后，**73/75** 对有效，双方为 **45/73（61.64%）对 42/73（57.53%）**，差 **+4.11** 个百分点（9 胜、58 平、6 负）。复核 `ts-persona-verified-prefix-075.ud9y47sb/verified.json` 的 SHA-256 为 `ac43968734194e7504c1159d221838fa2359997c57afec8a335d68a9f4de6934`，合并复核 `ts-persona-prefix075-recovered-068.89avl2zu/verified.json` 为 `223319c0109c02aa9109d11cffb759110c9df574338ed5ceedb567eb6a904543`。

独立复判推进至 **76/118** 位用户。前 **75** 份原始任务摘要一致，第 **76** 题候选独胜。计入已复判的第 **68** 题补跑后，**74/76** 对有效，TypeScript **46/74（62.16%）**，原生 MemOS OSS **42/74（56.76%）**，差 **+5.41** 个百分点（10 胜、58 平、6 负）。原批次复核 `ts-persona-verified-prefix-076.xkxlnoyo/verified.json` 的 SHA-256 为 `08ddd0ecec5c040172de3e0172a7f7b1e3fc2a3aebee2b048e6cde695651240a`，合并复核 `ts-persona-prefix076-recovered-068.vd4jyysa/verified.json` 为 `359a1d882f34e4ef3890d97b96fe1f065fa3ac18fae347cf137c5abf76f6c650`。

独立复判至 **77/118** 位用户。前 **76** 份原始任务摘要逐条一致，新增一对双方均答错。计入已复判的第 **68** 题补跑后，**75/77** 对有效，TypeScript **46/75（61.33%）**，原生 MemOS OSS **42/75（56.00%）**，差 **+5.33** 个百分点（10 胜、59 平、6 负）。原批次复核 `ts-persona-verified-prefix-077.m2xeydgv/verified.json` SHA-256 为 `41db8e7d25c7a227906254b05549b37be6eb6d2dbecab924868bed87965ccd10`，合并复核 `ts-persona-prefix077-recovered-068.u7dtxfmz/verified.json` 为 `6836c9b8dd9ac26b7238491bee5ef5b32f50521839d2f80056690289ae716134`。

独立复判至 **78/118** 位用户。前 **77** 份原始任务摘要逐条一致，第 **78** 题候选独胜。计入已复判的第 **68** 题补跑后，**76/78** 对有效，TypeScript **47/76（61.84%）**，原生 MemOS OSS **42/76（55.26%）**，差 **+6.58** 个百分点（11 胜、59 平、6 负）。原批次复核 `ts-persona-verified-prefix-078.ix8qz9ss/verified.json` SHA-256 为 `f00d78bb8df6e2b25049961b497c69aa84a028ab8a9b36096367e9d5ad96220e`，合并复核 `ts-persona-prefix078-recovered-068.czjixsow/verified.json` 为 `339e4fb6ce36aaec915fea2da1c327f6c806c58b1a004f8df596dda157ba0c01`。

独立复判至 **80/118** 位用户，前 **78** 份原始任务摘要逐条一致。第 **79** 题候选形成失败，第 **80** 题两臂均答对。计入第 **68** 题已复判补跑后，**77/80** 对共同有效，TypeScript **48/77（62.34%）**，同批原生 MemOS OSS **43/77（55.84%）**，差 **+6.49** 个百分点（11 胜、60 平、6 负）。原批次复核 `ts-persona-verified-prefix-080.kq6kxzpx/verified.json` SHA-256 为 `a501fb3a3c277eedc03a4b943b00b264fae8629891bffcf6886d09a4fd7418e1`，合并复核 `ts-persona-prefix080-recovered-068.16fcr9b3/verified.json` 为 `2f8b79ec980922804491313670e33cefa1f885fb67cf67549832a9ca2bc97e2b`。

独立复判至 **81/118** 位用户，前 **80** 份原始任务摘要逐条一致，第 **81** 题两臂均答错。计入第 **68** 题补跑后，**78/81** 对共同有效，TypeScript **48/78（61.54%）**，同批原生 MemOS OSS **43/78（55.13%）**，差 **+6.41** 个百分点（11 胜、61 平、6 负）。原批次复核 `ts-persona-verified-prefix-081.3_kgbved/verified.json` SHA-256 为 `629bede631ed61e89c143049bddbe68c9ce683f96ffadca0e9fb026a3c111c47`，合并复核 `ts-persona-prefix081-recovered-068.7bepz7fl/verified.json` 为 `6b027082be8a5889d9e60aba620287f41c88c6b9ca5fe7d3c6c0847338667fd2`。

独立复判至 **82/118** 位用户，前 **81** 份原始任务摘要逐条一致，第 **82** 题两臂均答错。计入第 **68** 题补跑后，**79/82** 对共同有效，TypeScript **48/79（60.76%）**，同批原生 MemOS OSS **43/79（54.43%）**，差 **+6.33** 个百分点（11 胜、62 平、6 负）。原批次复核 `ts-persona-verified-prefix-082.lax7f1fm/verified.json` SHA-256 为 `992651d369f5b403aa5b25030ab97f33915f903be464d6e81bde8f36f0ff365f`，合并复核 `ts-persona-prefix082-recovered-068.hpsw2uw1/verified.json` 为 `955889b317b5289b43843004e26f202001fbc5bde07e0a7c025df84640d77b68`。

独立复判至 **83/118** 位用户，前 **82** 份原始任务摘要逐条一致。第 **83** 题候选形成失败，原生 MemOS OSS 的判分可复核。计入第 **68** 题的补跑后，**79/83** 对共同有效，TypeScript **48/79（60.76%）**，原生 MemOS OSS **43/79（54.43%）**，差 **+6.33** 个百分点（11 胜、62 平、6 负）。原批次复核 `ts-persona-verified-prefix-083.ymqt36kq/verified.json` 的 SHA-256 为 `2258c3d3f264ad8680a41f004ae4025c5a7b6882a9689986cc45ed84125b47c5`，合并复核 `ts-persona-prefix083-recovered-068.cl0l_k3s/verified.json` 为 `6f14f9dc1f7964c8713a10b16f2ea959eb5e08100581b0173291c0f3c4d5b010`。

冻结前缀中全部 **3** 道候选形成无效题（第 **20、79、83** 题）进入候选补跑，复用已核验的原生 MemOS OSS 交付、模型收件和判分。队列 `ts-persona-candidate-formation-prefix083.9kRCBGfB/plan.json` 的 SHA-256 为 `ab85216ef95183a351c800df2f08617a4e5991e05085c3595d7060441ff60078`。第 **20** 题旧版在一次成功的形成模型调用后再次抛出 `Selector outside source`，新旧配对原件摘要一致。独立复核 `ts-persona-candidate-formation-prefix083.9kRCBGfB/020/verified.json` 的 SHA-256 为 `e09aa128e128b6672ca22842a5e0b751daada41d1b79410efad893c746bb2e8e`。

TypeScript `0bddfe7` 修复模型生成事实和事件时写入原文引用的坐标。JavaScript 字符串位置统一换算到 Unicode 码点，保存前核对引用能逐字重建原话。新回归覆盖画像与事件审核、补充平面字符、权限收窄和来源撤回。旧版在同一回归触发原错误，修复后 **61** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试通过。回移植 `54882ea` 已使用第 **20** 题的原冻结输入启动独立候选补验，原生 MemOS OSS 使用已复核归档。候选新旧形成分别保存。计划 `ts-persona-unicode-citation-backport.refwWJ5Y/plan.json` 的 SHA-256 为 `f2480e2175713b94de2fb0662f08617a4e5991e05085c3595d7060441ff60078`。

第 **20** 题的原生形成中间快照核对两侧 **234/234** 条相同来源。旧版在首个引用校验处退出，提交 **0** 条事实。修复版已提交 **3** 条事实，**3/3** 条引用按 Unicode 码点重建后与持久化正文逐字相同，其中 **1** 条按旧坐标超出原文上限。该回执覆盖形成阶段，原生作答与判分仍在队列中。独立复核 `ts-persona-unicode-live-citation-proof.rlyljfuz/verified.json` 的 SHA-256 为 `9a13b2979bede0f61627df43fc75538208868b93f9f7e570f836791d17bb2cf8`。

第 **79** 题以原冻结引擎重新形成。形成记录包含 **118** 次模型调用和 **3** 次未验证的网关超时记录，配对通过原生判分、模型角色核验和原归档对照验证。候选答对，原生 MemOS OSS 答错，对照新增模型调用数为零。复核 `ts-persona-candidate-formation-prefix083.9kRCBGfB/079/verified.json` 的 SHA-256 为 `a539adc2a04e26cd87dc5633e0e6530ca785abcffd42c6db54233f9cdb8fda1d`。前 **83** 位用户计入第 **68、79** 题的已验证补跑后，**80/83** 对共同有效，TypeScript **49/80（61.25%）**、原生 MemOS OSS **43/80（53.75%）**，差 **+7.50** 个百分点（12 胜、62 平、6 负）。合并复核 `ts-persona-prefix083-recovered-068-079.2f36_kry/verified.json` 为 `82026196e2ba72d26f36116d678ff76603022fb473c6149803e1774fc2236f3e`。

独立复判至 **84/118** 位用户。前 **83** 份原任务摘要逐条一致，新增双方均答对。原批次 **79/84** 对有效，候选 **49/79**、原生 MemOS OSS **44/79**。计入已核验的第 **68、79** 题补跑后，**81/84** 对有效，双方 **50/81 对 44/81**（**+7.41** 个百分点，12 胜、63 平、6 负）。原批次 `ts-persona-verified-prefix-084.zhebtw_a/verified.json` 的 SHA-256 为 `2a31e28bf54b52aee07e96a3d73c4a191021bc1e391007f33fcb75882211b70b`，合并复算 `ts-persona-prefix084-recovered-068-079.t87g03_v/verified.json` 为 `5b4087914a73b123e6112f218b95bc1c6d6fb124bde58a7bbef3a4d19848f5c4`。

独立复判至 **85/118** 位用户。前 **84** 份原任务摘要逐条一致，第 **85** 题双方均答对。原批次 **80/85** 对有效，候选 **50/80**、原生 MemOS OSS **45/80**。计入已核验的第 **68、79** 题补跑后，**82/85** 对有效，双方 **51/82 对 45/82**（**+7.32** 个百分点，12 胜、64 平、6 负）。原批次 `ts-persona-verified-prefix-085.qyj3xi4g/verified.json` 的 SHA-256 为 `fc61cd55c6b130c3d0bcb868605da5df4befe8c34d84b4873a7df0d0d5998d18`，合并复算 `ts-persona-prefix085-recovered-068-079.sdnhp7oc/verified.json` 为 `585c61dba45ef25f70748987ec7622dd748bfd0a1719d78a22b44e5dc763a38a`。

独立复判至 **86/118** 位用户。前 **85** 份原任务摘要逐条一致，第 **86** 题两侧均答错。原批次 **81/86** 对有效，候选 **50/81**、原生 MemOS OSS **45/81**。计入已核验的第 **68、79** 题补跑后，**83/86** 对有效，双方 **51/83 对 45/83**（**+7.23** 个百分点，12 胜、65 平、6 负）。原批次 `ts-persona-verified-prefix-086.5b9uh7f7/verified.json` SHA-256 为 `f399407e869870698b3890989709992b4b0ac2844beff7a9b3ad5b300234fabf`，合并复算 `ts-persona-prefix086-recovered-068-079.n7kfkxzd/verified.json` 为 `fe0b48113a946c74da17136a079fac28c763203741aa9cfdfe4d474955e3596b`。

独立复判至 **87/118** 位用户。前 **86** 份原任务摘要逐条一致，第 **87** 题两侧均答错。原批次 **82/87** 对有效，候选 **50/82**、原生 MemOS OSS **45/82**。计入已核验的第 **68、79** 题补跑后，**84/87** 对有效，双方 **51/84 对 45/84**（**+7.14** 个百分点，12 胜、66 平、6 负）。原批次 `ts-persona-verified-prefix-087.bekauu09/verified.json` SHA-256 为 `2ff1aa3ab58af8ee6809aba4347f067e3e1e833c5d52da0304f5038dc3085354`，合并复算 `ts-persona-prefix087-recovered-068-079.drmvrpue/verified.json` 为 `1c99a1f27c99bf8e6d6176754c52683361dc25ca14b87b7324a76bb846b63a23`。

独立复判至 **88/118** 位用户。前 **87** 份原任务摘要逐条一致，第 **88** 题两侧均答对。原批次 **83/88** 对有效，候选 **51/83**、原生 MemOS OSS **46/83**。计入已核验的第 **68、79** 题补跑后，**85/88** 对有效，双方 **52/85 对 46/85**（**+7.06** 个百分点，12 胜、67 平、6 负）。原批次 `ts-persona-verified-prefix-088._jw1nyeb/verified.json` SHA-256 为 `cfb82da17a12a887b0af4f036c6dc2d3065c10fecf979862e82a7e71fe1da7c4`，合并复算 `ts-persona-prefix088-recovered-068-079.3mp9yt_v/verified.json` 为 `8f2c6b01d5af3c8569dc9450dac4cdb6f193b08f963874db82f54940605825ce`。

独立复判至 **89/118** 位用户。前 **88** 份原任务摘要逐条一致，第 **89** 题两侧均答错。原批次 **84/89** 对有效，候选 **51/84**、原生 MemOS OSS **46/84**。计入已核验的第 **68、79** 题补跑后，**86/89** 对有效，双方 **52/86 对 46/86**（**+6.98** 个百分点，12 胜、68 平、6 负）。原批次 `ts-persona-verified-prefix-089.69f_00ld/verified.json` SHA-256 为 `a8ee9df963e7b4974c9c09e2bda8df66ce3b423066d729ee8df2459129996160`，合并复算 `ts-persona-prefix089-recovered-068-079.z6zwt4oo/verified.json` 为 `86b7cd87bae3c909f3b17e748daa33899468ed94c99493eb59f8d73bf028d2d2`。

独立复判至 **90/118** 位用户。前 **89** 份原任务摘要逐条一致，第 **90** 题候选答对、原生 MemOS OSS 答错。原批次 **85/90** 对有效，候选 **52/85**、原生 MemOS OSS **46/85**。计入已核验的第 **68、79** 题补跑后，**87/90** 对有效，双方 **53/87 对 46/87**（**+8.05** 个百分点，13 胜、68 平、6 负）。原批次 `ts-persona-verified-prefix-090.i51uqqtt/verified.json` SHA-256 为 `838701f3bea23770610d0bb2fc00fc87173f145fb268830d9afab6df6b9b958e`，合并复算 `ts-persona-prefix090-recovered-068-079.ugtj18y3/verified.json` 为 `ef56c029850d41873ba9ed1b3b3164f7d6a722f19b2134b12c57b2224efd0f57`。

独立复判至 **91/118** 位用户。前 **90** 份原任务摘要逐条一致，第 **91** 题两侧均答对。原批次 **86/91** 对有效，候选 **53/86**、原生 MemOS OSS **47/86**。计入第 **68、79** 题已验证补跑后，**88/91** 对有效，双方 **54/88 对 47/88**（**+7.95** 个百分点，13 胜、69 平、6 负）。原批次 `ts-persona-verified-prefix-091.fvh9intw/verified.json` SHA-256 为 `9a8219ac3b5b7bc1bb1fb12d0e25372420df19eed23e0527ef16bdfd160d299a`，合并复算 `ts-persona-prefix091-recovered-068-079.dmi3kbmv/verified.json` 为 `69135d9d1e05706e6550007bddc572696d00cf0c70c89afefa9b27cbf0dce6c1`。

独立复判至 **92/118** 位用户。前 **91** 份原任务摘要逐条一致，第 **92** 题两侧均答错。原批次 **87/92** 对有效，候选 **53/87**、同批原生 MemOS OSS **47/87**。计入第 **68、79** 题已验证补跑后，**89/92** 对有效，双方 **54/89 对 47/89**（**+7.87** 个百分点，13 胜、70 平、6 负）。原批次 `ts-persona-verified-prefix-092.d7usd237/verified.json` SHA-256 为 `bb6967ca9a23b90c7574e98c34fb3b5d3c439aab6ddd500d8e15afa0666a0b54`，合并复算 `ts-persona-prefix092-recovered-068-079.3x2rzw4i/verified.json` 为 `4d56421d605b4c8f3b3777e9baabb5eeacae910cd5e40624e9ce3476450fa3fd`。

独立复判至 **93/118** 位用户。前 **92** 份原任务摘要逐条一致。第 **93** 题共同有效，TypeScript 答对，同批原生 MemOS OSS 答错。原批次 **88/93** 对有效，候选 **54/88**、原生 MemOS OSS **47/88**。计入第 **68、79** 题已验证补跑后，**90/93** 对有效，双方 **55/90 对 47/90**（**+8.89** 个百分点，14 胜、70 平、6 负）。原批次 `ts-persona-verified-prefix-093.wu6_l3f7/verified.json` SHA-256 为 `bfaa923a0900b3a25b5677ea191aef9aa097db4a087f79584123b37dc81b0e65`，合并复算 `ts-persona-prefix093-recovered-068-079.wcq98m3d/verified.json` 为 `6fec1fdc86f5da952026fbd81b0fe90b5195be7162cb186f0992e622bdf4d165`。

独立复判至 **95/118** 位用户，前 **93** 份任务摘要逐条一致。新增第 **94、95** 题均为有效配对，两臂均答错。原批次 **90/95** 对有效，TypeScript **54/90**，同批原生 MemOS OSS **47/90**。计入第 **68、79** 题的已验证补跑，**92/95** 对有效，双方 **55/92 对 47/92**（**+8.70** 个百分点，14 胜、72 平、6 负）。原批次 `ts-persona-verified-prefix-095.e1ci4f27/verified.json` SHA-256 为 `735c091bec08029ad68854e9bdc8f9d0b41b8965fa30fbb2de30bde62887a89a`，合并复算 `ts-persona-prefix095-recovered-068-079.4tapp0q_/verified.json` 为 `6c161221a83daf9641b41fd87662b6ce173ee2a64f7de2eefe89855814162d43`。

独立复判至 **96/118** 位用户，前 **95** 份任务摘要逐条一致。新增第 **96** 题共同有效，两臂均答对。原批次 **91/96** 对有效，TypeScript **55/91**，同批原生 MemOS OSS **48/91**。计入第 **68、79** 题的已验证补跑，**93/96** 对有效，双方 **56/93 对 48/93**（**+8.60** 个百分点，14 胜、73 平、6 负）。原批次 `ts-persona-verified-prefix-096.cupzxl87/verified.json` 的 SHA-256 为 `b9b5a3e8f116b0d7a76a97c298aad13cd904701cb6ddb6c81b77e8e314c50641`，合并复算 `ts-persona-prefix096-recovered-068-079.mwh4k58e/verified.json` 为 `be27aafb19d62c0388092cd7d62f51b10769a4e452a367910269d1bcd157368f`。

独立复判至 **101/118** 位用户，前 **96** 份任务摘要逐条一致。新增五题均有效且逐题持平。原批次 **96/101** 对有效，TypeScript **57/96**，同批原生 MemOS OSS **50/96**。计入两次已验证补跑，**98/101** 对有效，双方 **58/98 对 50/98**，差 **+8.16** 个百分点（14 胜、78 平、6 负）。原批次 `ts-persona-verified-prefix-101.r4dik55s/verified.json` SHA-256 为 `0ffa1a688a6c85e4bb59103030b0c4d92613ca2620d14a62554c73c8f92c089c`，合并复算 `ts-persona-prefix101-recovered-068-079.nfd66n4b/verified.json` 为 `1a22e26e002e7a996acac3a6ce7b829d39c3905231934cbac39a4f02838dea37`。

独立复判至 **103/118** 位用户，前 **101** 份任务回执摘要逐条一致。第 **102** 题两臂均答对，第 **103** 题仅 TypeScript 答对。原批次 **98/103** 对有效，TypeScript **59/98**，同批原生 MemOS OSS **51/98**。计入原冻结协议下第 **68、79** 题的已验证补跑，**100/103** 对有效，双方 **60/100 对 51/100**，差 **+9.00** 个百分点（15 胜、79 平、6 负）。合并复判不新增模型调用。该结果达到冻结开发配置的项目领先与 100 对门槛，完整开发批次仍在运行，最终留出继续封存。原批次 `ts-persona-verified-prefix-103.ho1677al/verified.json` SHA-256 为 `7ffbb7c193d5bb727446aa3e47559f2396787f96a22176cdf336879d25981917`，快照为 `c4f8a024f053f9b836844a7135df4a1b00a3164d7ee73bbdda0e704ee8fd7c5b`。合并复算 `ts-persona-prefix103-recovered-068-079.e38q3k4r/verified.json` 为 `1883d1d41adad5eb94f61a47f65618d49a74c9f4db1e957390daa625e3ed31fd`。

独立复判至 **105/118** 位用户，前 **103** 份任务回执摘要逐条一致。第 **104、105** 题双方均答对。原批次 **100/105** 对有效，TypeScript **61/100**，同批原生 MemOS OSS **53/100**（**+8.00** 个百分点，14 胜、80 平、6 负）。计入原冻结协议下的两题补跑后为 **102/105** 对有效，**62/102 对 53/102**（**+8.82** 个百分点，15 胜、81 平、6 负）。原批次 `ts-persona-verified-prefix-105.u3phem80/verified.json` 的 SHA-256 为 `cb60ab59acb00e128cb9d53f30752fdade3aa920bb5319d0b2c6747448ebe9c1`，快照为 `c4ac6c34db492d248a7c07cab21ae460d8a84ef6b8381d87c1fe71b2f2d41c11`，合并复算 `ts-persona-prefix105-recovered-068-079.v4nk19ov/verified.json` 为 `96fe5b31c716d34bf26a4d708264c8f54a1a53fc78c4c292523e3380ef29b033`。独立复判和合并复算无新增模型调用。

独立复判至 **112/118** 位用户，前 **105** 份任务回执摘要逐条一致。原批次 **107/112** 对有效，TypeScript **67/107**，同批原生 MemOS OSS **58/107**（**+8.41** 个百分点，15 胜、86 平、6 负）。计入同一冻结协议下第 **68、79** 题的已核验补跑，**109/112** 对有效，双方 **68/109（62.39%）对 58/109（53.21%）**，按未舍入分数差 **+9.17** 个百分点（16 胜、87 平、6 负）。独立复判与合并复算均零新增模型调用。

原批次 `ts-persona-verified-prefix-112.odgyn2yh/verified.json` 的 SHA-256 为 `f6e067cf2b2e19d7b195cb157947954ea31e1ec89fa8b0fa4317af2b19094aa1`，`snapshot.json` 为 `80f780af6c16858eb96da6d3b14ad8d6f179036e2e24323ef078df16aee0e012`。合并复核 `ts-persona-prefix112-recovered-068-079.1z9tx935/verified.json` 为 `4bda566be40c658eecb8f22397d4804db8f74cc0c5c46b49f90edd4d8b54cc0a`。

完整开发批 **118/118** 位用户已独立复判，前 **112** 份原任务快照逐条一致。原批次 **113/118** 对有效，TypeScript **72/113**、同批原生 MemOS OSS **64/113**（**+7.08** 个百分点，15 胜、91 平、7 负）。计入同一冻结协议下第 **68、79** 题的两次已核验补跑后，**115/118** 对有效，TypeScript **73/115（63.48%）**、原生 MemOS OSS **64/115（55.65%）**（**+7.83** 个百分点，16 胜、92 平、7 负）。该配置达到项目内领先和 100 对门槛。两份复判均无新增模型调用，正式留出继续封存。

`ts-persona-verified-prefix-118.rh21_znr/verified.json` 的 SHA-256 为 `edeff4d6af0cfe9fad67819174d97a12d7356cb462734cdb7bee11ff315987aa`，同目录 `snapshot.json` 为 `4d602cdc99cbfc576200a119287004742afb29bdb4490bcf9da14a4ac327c7f1`。合并复核 `ts-persona-prefix118-recovered-068-079.sfnrvotj/verified.json` 为 `65b53eb37d8c6a340aa46ef5b97adde1cf6b0a1c5b4f8d103b9955af31b9393f`。

第 **20** 题已完成修复版 `54882ea` 的首个原生配对。候选完成 **117** 次形成模型调用，模型收件及同一历史下两侧原生判分均通过复核。**1/1** 对有效，两臂均答错，复用的原生 MemOS OSS 对照新增模型调用数为零。回执 `ts-persona-unicode-citation-backport.refwWJ5Y/020/verified.json` 的 SHA-256 为 `42c201403da0c07ef2c8ec8133b44d8fe5ac0bfaddb445bd43040b88bc807c83`。

第 **83** 题在原冻结引擎的 **11** 次形成调用均有验证结果，随后复现与第 **20** 题摘要完全一致的 `Selector outside source`。复核 `ts-persona-candidate-formation-prefix083.9kRCBGfB/083/verified.json` 的 SHA-256 为 `8ab14b9b19d629cdf1b9aa0c3cb9d7e0e02357caa75122ef6bf8a73089b26495`。该题按形成错误选入补验，使用与第 **20** 题完全相同的候选冻结清单、共享限流和辅助模型，在原公开开发历史进行形成和作答。原生 MemOS OSS 复用原已核验配对臂。新进程已通过预检并进入候选形成。计划 `ts-persona-unicode-citation-backport-083.B98lTLMJ/plan.json` 为 `ed183b6851fe48279ba0f052853fd9990a7117d991c29337822d349d44987277`。

第 **83** 题候选形成补验正常完成并通过配对复核。候选 **128** 次形成调用通过核验，原生对照复用归档。该题 **1/1** 对共同有效，两臂均答对。修复版累计独立验证第 **20、83** 两题，两臂各 **1/2**。回执 `ts-persona-unicode-citation-backport-083.B98lTLMJ/083/verified.json` 的 SHA-256 为 `cf8983218b82c6c1171a7e6857519df580b277c737c8ba0fd11cf81ad9dc8e85`。

#### 为已完成的历史提前执行原生配对

前十题的第 **2** 题已按相同原生工作进程契约和冻结题序取得 MemOS OSS 检索。原生出站查询、候选入模正文和完整历史均通过预检，已开始双臂作答。计划 `ts-longmemeval-first-ten-score-02.YCxtZ00O/plan.json` SHA-256 为 `0db71f96200218d76dd1ea1db2f3f4a234040dac04790b96aedff9490a0506d4`。

第 **2** 题已完成原生双臂作答。离线复判核验了 **2** 份原生作答交换、两臂各 **2** 份模型响应及官方判分。**1/1** 对共同有效，TypeScript **1/1**，原生 MemOS OSS **0/1**。同目录 `scoring/native.json` 的 SHA-256 为 `c4ee9eafb9a82704acf63ae1f70f45c27fa365b4e80de23d6904a15879578ce4`，`scoring/verification.json` 为 `e0031e380b0544dce915b04e61f2ee3b81e24c746175285aa9f23bb65d1c0e41`。

已使用补齐的前 **10** 份候选归档启动第 **3–10** 题的原生配对控制器。第 **1、2** 题沿用独立复判原件。控制器按原题序截取同批已完成的原生 MemOS OSS 检索，各题在原生出站查询和候选入模正文预检通过后，沿用原生提示、辅助模型和共享生成限流评分。第 **3** 题预检为 **1/1** 对就绪，并已进入双臂作答。`ts-longmemeval-first-ten-ready-pairs.q0rq5d78/plan.json` 的 SHA-256 为 `c59a31f33e09b8dbebe5c28e84c8b4f0fe5b505bb97f1d85fe9712f04d504f2a`，同目录 `position-03/preflight.log` 为 `e4d5d1782f720c6585b4c2e8130e1e4c03350f096851f5264441ebc7f2a56742`。

第 **3** 题已独立复判，**1/1** 对有效，TypeScript 与同批原生 MemOS OSS 均为 **0/1**。核验双方 **2** 份作答交换与各臂 **2** 份模型响应。第 **1–3** 题合计 **3/3** 对有效，**2/3 对 1/3**（1 胜、2 平、0 负）。控制器已等待第 **4** 题原生检索。复核 `ts-longmemeval-first-ten-ready-pairs.q0rq5d78/position-03/scoring/verification.json` SHA-256 为 `cd354ae27c6c588aa7d916c7d938595fb70718efd69135a98ddb38ea62e1e3bd`，同目录 `native.json` 为 `581595c96afc5e5e6de168e44aa54866881ae5cb9a05f6fe6e70bc0b901bc0db`。

第 **4** 题已独立复判，**1/1** 对有效，两臂均答对。核验 **2** 份作答交换及逐臂 **2** 份模型响应。前 **4** 题累计 **4/4** 对有效，TypeScript **3/4**、原生 MemOS OSS **2/4**（1 胜、3 平、0 负）。`ts-longmemeval-first-ten-ready-pairs.q0rq5d78/position-04/scoring/verification.json` 的 SHA-256 为 `8b5e43d9d2e87e78bd8b729579a8cb8b0568211a55d91ac0c5831ba397f2770a`，同目录 `native.json` 为 `7be95d4186077abcb0882c361e4610c6384f5127b8d6864b550ca5a1a1cd7278`。

第 **5** 题经独立复判 **1/1** 对有效，双方均答对。前 **5** 题原生配对累计 **5/5** 有效，TypeScript **4/5**、原生 MemOS OSS **3/5**（1 胜、4 平、0 负）。第 **1–4** 题验证回执摘要逐份一致。控制器等待第 **6** 题原生检索。第 **5** 题的回执目录 `ts-longmemeval-first-ten-ready-pairs.q0rq5d78/position-05/scoring` 中，`verification.json` SHA-256 为 `c1c38dd67fc5638538a58d0455ea4a489774af25a28c730156483633b2291755`，`native.json` 为 `bbe91fc620f0dfe3c9741807ba7cb2e6c460850c967d228853e7da02ef3f4ccb`，`retrieval.json` 为 `a88d4fcd28e9237eaeb95337ffa9eed1a46d03460f8e276f01c784b2b81c5a4e`。

按同一 TypeScript 候选 `950d17e` 的冻结题序，第 **26–31** 题已完成候选归档。将之前的两份原生 MemOS OSS 检索原件按完整历史截取，本轮核对历史摘要、出站查询、原生存储和辅助模型收件、共享限流及候选入模。**6/6** 对通过预检，已开始原生作答。后续离线复判沿用源协议及原生判分。计划 `ts-longmemeval-26-31-ready.rY3r0qsH/plan.json` SHA-256 为 `0421ace884976fc89baf7d8db01e263d2bec79648a05475c8baca55aa02b23e2`。

第 **26–31** 题的原生配对已全部独立复判。核验双方 **12** 份作答交换和各 **12** 份模型响应，**6/6** 对共同有效。TypeScript **5/6**、同批原生 MemOS OSS **4/6**，差 **+16.67** 个百分点（1 胜、5 平、0 负）。第 **28** 题只有 TypeScript 通过，第 **30** 题两臂均未通过。`ts-longmemeval-26-31-ready.rY3r0qsH/wave-026-031/independent-native.json` 的 SHA-256 为 `f52f257046d94da6dab089e100aca4b4c61768b3a78c05f354e9f3921fcb4e23`，同目录 `native.json` 为 `06308b19dbf82e2596bd33786a460ec37571f0b081fd969ae7b0d1867c699761`。

第 **32** 题沿用冻结候选 `950d17e` 的完整归档，从同批已核验的原生 MemOS OSS 第 **31–35** 题检索中按原题序取出一条。候选入模和原生出站查询均通过检查，**1/1** 对就绪并开始双臂作答。运行 `ts-longmemeval-32-ready.o_x3411e/plan.json` SHA-256 为 `dc01064dcf92adc9ff279f4c32d48b4325acd204621411614b9cdfc6177ef58a`，`wave-032-032/preflight.log` 为 `67cd0357848f1b9d749539c2bc70af8e999493a4a097af4f0906a503a533d360`。

第 **32** 题的双臂作答完成并通过独立复判。核验 **2** 份作答交换，逐臂核验 **2** 份模型响应。**1/1** 对共同有效，TypeScript **1/1**、同期原生 MemOS OSS **0/1**。冻结题序第 **26–32** 题合计 **7/7** 对有效，TypeScript **6/7**、同期原生 MemOS OSS **4/7**（**+28.57** 个百分点，2 胜、5 平、0 负）。`ts-longmemeval-32-ready.o_x3411e/wave-032-032/independent-native.json` 的 SHA-256 为 `93039af3daff19d2ef1133527e70f706a3e6804b09058715801508a3dc074e83`，同目录 `native.json` 为 `27848c8364893d1abe02a0d2ab3782bfd7e4542ca55df1021827dd96dd70e6e8`。

第 **33–35** 题复用原冻结顺序和已核验的 MemOS OSS 原生检索，逐题等待候选归档闭合。首次调度的预检因嵌套运行目录推导错误，未找到冻结数据集，模型调用数为 **0**。失败预检收件 SHA-256 为 `97a11dfc075d242e8d47b215c62aa21c1c735d5fe9766c5097759e7f5fe333df`。校正资产寻址后，第 **33** 题的候选与原生检索已通过预检并开始双臂作答。`ts-longmemeval-33-35-ready-v2.0pr4q9zy/plan.json` 的 SHA-256 为 `427267cd6167d6869f4cbf4cab3ebaba678087b9084a11a946f49d3c423aba7f`。

第 **33** 题已独立复判，**1/1** 对共同有效，两臂均答对。核验 **2** 份作答交换及逐臂 **2** 份模型响应。冻结题序第 **26–33** 题合计 **8/8** 对有效，TypeScript **7/8**、同期原生 MemOS OSS **5/8**（**+25.00** 个百分点，2 胜、6 平、0 负）。`ts-longmemeval-33-35-ready-v2.0pr4q9zy/position-33/wave-033-033/independent-native.json` 的 SHA-256 为 `f4fead322209995fae2a96230c9251a8f80988df35a70d1ba4efbd6540f31296`，同目录 `native.json` 为 `029059cdd4ba76bc5387e4e81ea935c310e4495044e3a0f1a9a2eb60dcb5b1c6`。

第 **34** 题已独立复判，**1/1** 对共同有效，两臂均答对。核验 **2** 份作答交换和逐臂 **2** 份模型响应。第 **26–34** 题的四份回执已按原题序合并核对，**9/9** 对有效，TypeScript **8/9**、同批原生 MemOS OSS **6/9**（**+22.22** 个百分点，2 胜、7 平、0 负）。合并核对共享模型、预算、原生评分器和生成限流摘要，保留各次驱动及分片身份。第 **34** 题的 `ts-longmemeval-33-35-ready-v2.0pr4q9zy/position-34/wave-034-034/independent-native.json` SHA-256 为 `b6f6ae998627e909afa96aeeaa9f941047fe9b15b15fd7b4db0c6cf5c433a919`，同目录 `native.json` 为 `c26cc7a59da6d9dec4be9a56f4bc7b4fa37da128ed6952b371613835d07769d3`。合并复算 `ts-longmemeval-native-26-34-joint.LehhLw95/verified.json` 为 `b2c553140aab9638635ecfb0a2b61afad2f2646b3b82eb571d7bac08910a96ec`，零新增模型调用。控制器继续等待第 **35** 题。

原冻结候选归档新增第 **35** 题，已有 **33/120** 份闭合历史。与第 **34** 题评分使用的候选快照核对，之前 **32** 份历史逐条一致。第 **35** 题实际候选入模正文和原生 MemOS OSS 检索通过同一评分入口离线预检，**1/1** 对就绪，新增模型调用 **0** 次。现有控制器按原题序负责原生作答。本次候选快照 SHA-256 为 `93556f06081093e5b76265ac0c15adcecedf3329d8e0386e863ff5fdc57c6b45`，`ts-longmemeval-position35-offline-preflight.xD51Lhke/position-35/verified.json` 为 `22898eb2687fe896f77cd170aedfd49a7706f3c97584b831d28a7bfab7ad4f40`，同目录 `wave-035-035/preflight.log` 为 `67cd0357848f1b9d749539c2bc70af8e999493a4a097af4f0906a503a533d360`。

#### LongMemEval-S 冻结候选覆盖复核

对同一 `950d17e` TypeScript 候选已归档的配对做逐题对账。**13** 份原生配对回执覆盖冻结公开开发题单的第 **1–4、11–24、26–34** 题，共 **27/120** 个位置。复核锁定逐臂配置、候选归档内的实际入模正文、原生 MemOS OSS 的实际出站查询和入模正文，并核验 **52** 份已归档作答交换。**26** 题完成并共同有效。候选 **24/26（92.31%）**，原生 MemOS OSS **20/26（76.92%）**，按未舍入分数计算为 **+15.38** 个百分点（4 胜、22 平、0 负）。

原批第 **13** 题因缺少通过核验的候选上下文未进入配对，第 **13** 题向量修复版和第 **25** 题形成重试版的评分各自保留。原冻结批次已有 **32/120** 份闭合候选历史，题单中其余 **93** 个位置尚未进入本次原生配对汇总。复核零新增模型调用，留出题单继续封存。

`ts-longmemeval-frozen-coverage.77WrVM3R/verified.json` 的 SHA-256 为 `5594ebef032baa619eb9adeb5d94018c0dc977f177983b8fc7e63d40ab7092d9`，候选归档快照为 `ba3c1464d84d4e827d435db72de34d826a5f3a0ba48405514354baeaa259a8ee`，同目录复算脚本 `aggregate.py` 为 `416e43e597d882342ed868506a1718f4ce9cf1c688f6d10ccfc7a2650f437388`。

纳入第 **5** 题后再次逐题对账。前次的 **13** 份原生回执及其逐题结果一致。现有 **14** 份回执覆盖第 **1–5、11–24、26–34** 题，共 **28/120** 个位置。**27** 对共同有效，核验 **54** 份原生作答交换。TypeScript **25/27（92.59%）**、同批原生 MemOS OSS **21/27（77.78%）**（**+14.81** 个百分点，4 胜、23 平、0 负）。候选归档快照摘要一致，**92** 个位置尚未纳入，复算零新增模型调用。新增覆盖回执 `ts-longmemeval-frozen-coverage-after05.OlRJCxOz/verified.json` SHA-256 为 `33941d630a307e77363355397495422714729207f7e73809d8c56948627052e7`，同目录 `aggregate.py` 为 `418a2045823bc33c7cd537b69e80968b60c790472d9920a0e60450aca4a907fb`。

第 **35、36** 题均已独立复判，**2/2** 对共同有效且两臂均答对。第 **35** 题回执 `ts-longmemeval-33-35-ready-v2.0pr4q9zy/position-35/wave-035-035/independent-native.json` SHA-256 为 `26a68888fd1dfcfa369351a553fd5046fa5b08293e05e4cfd95d1c75d04d3a44`，同目录原始 `native.json` 为 `a9dd393639ca7552b1eeedd96a4a779d3dc8a646a5963c3535e07955a9a70a46`。第 **36** 题回执 `ts-longmemeval-36-45-ready.f7XQc81l/position-36/wave-036-036/independent-native.json` 为 `01eb15689e3a871bb42e61bc76cbac78e15a602f916577be71a147daeffb1cc1`，同目录原始 `native.json` 为 `2a9e36b3558cece8fdb4d488c6e72e5d7a551f459d4128190a3f13255992cc75`。

合并复算核对前次 **14** 份回执和逐题结果均保持一致。现有 **16** 份回执覆盖第 **1–5、11–24、26–36** 题，共 **30/120** 个位置、**29** 个有效配对。核验 **58** 份作答交换，TypeScript **27/29（93.10%）**、原生 MemOS OSS **23/29（79.31%）**（**+13.79** 个百分点，4 胜、25 平、0 负）。汇总零新增模型调用，回执 `ts-longmemeval-frozen-coverage-after36.XFTr8db8/verified.json` SHA-256 为 `2c6cfdb859478555696a5202dc08b354a057bfae96d98f067844d04c01a3a906`，同目录 `aggregate.py` 为 `84b2b984cdba831396406b04a80bc9500785c2259ac03aa8b8a39e9852e75fec`。

第 **6** 题已独立复判，**1/1** 对共同有效，仅 TypeScript 答对。前 **6** 题共 **6/6** 对有效，TypeScript **5/6**、原生 MemOS OSS **3/6**（2 胜、4 平、0 负）。前 **5** 题原生回执摘要一致。第 **6** 题目录 `ts-longmemeval-first-ten-ready-pairs.q0rq5d78/position-06/scoring` 下 `verification.json` SHA-256 为 `56249ef30ae606eeaf412324c65c32c210c978689beb5407b9d4c821bec89fde`，`native.json` 为 `e67f0e6268267d67d1404fb8b864af1630088876e498a0a4674fcf84a44ef6e3`，`retrieval.json` 为 `aac380fa4927b5acbadcf16ca16bbb54ed8c80b7b791215a92a2b6632669bffe`。

原冻结候选的总账核对前次的 **16** 份配对回执与逐题结果一致。纳入第 **6** 题后，**17** 份回执覆盖第 **1–6、11–24、26–36** 题，共 **31/120** 个位置、**30** 对有效，核验 **60** 份作答交换。候选 **28/30（93.33%）**，同批原生 MemOS OSS **23/30（76.67%）**（**+16.67** 个百分点，5 胜、25 平、0 负）。零模型调用复核 `ts-longmemeval-frozen-coverage-after06.MGoShhh9/verified.json` SHA-256 为 `bbbf510f139430f60abf0203d211d7d5f6b617a4738e6455fe66ea035bf5ce29`，同目录 `aggregate.py` 为 `43a00ec7183c6c9cfe9498e624ac900e80e11b0a8871911a94349c56aa77926c`。

第 **7** 题已独立复判，**1/1** 对有效且两臂均答对。前 **7** 题 **7/7** 对有效，TypeScript **6/7**、原生 MemOS OSS **4/7**（2 胜、5 平、0 负）。`ts-longmemeval-first-ten-ready-pairs.q0rq5d78/position-07/scoring` 的 `verification.json` SHA-256 为 `f2cdeec8a07cdf99e290f96b9e0d865cd536d0f8d85c46d1327429fb668dd235`，`native.json` 为 `c602f1b54cb723d7927af51021d592d12852ea89101f32cb548e2615497c4d8e`，`retrieval.json` 为 `cbde319ecdeabc313d50a4cfd118e9876a734217b58598da7b0293e8962bb812`。

总账核对前次 **17** 份回执与逐题结果一致。现有 **18** 份回执覆盖第 **1–7、11–24、26–36** 题，共 **32/120** 个位置、**31** 对有效，复核 **62** 份作答交换。TypeScript **29/31（93.55%）**、同批原生 MemOS OSS **24/31（77.42%）**（**+16.13** 个百分点，5 胜、26 平、0 负）。另 **88** 个位置尚未计入。汇总新增模型调用为 **0**，`ts-longmemeval-frozen-coverage-after07.uQEnrulx/verified.json` SHA-256 为 `8373422c76766aaf9916ab5b86ab075755105811d4a6f19e1a6c1369bee389d9`，同目录 `aggregate.py` 为 `8cbfb2378f011adf4b4c962ca5e5e035fcd04d4c06a02950340216208d2e88a5`。

第 **8** 题的原生配对已独立复判，**1/1** 对有效，仅原生 MemOS OSS 答对。前八题累计 **8/8** 对有效，TypeScript **6/8**、同批原生 MemOS OSS **5/8**（2 胜、5 平、1 负）。`ts-longmemeval-first-ten-ready-pairs.q0rq5d78/position-08/scoring` 的 `verification.json` SHA-256 为 `5b209f54a450f81e302d2310782f42767c28978dd14102da6ccfc1b1996c5b1f`，`native.json` 为 `635afff06c322b8a3e42b4abf3e0cf37956e0364da2fc56593fbf7d6d2dd36c1`，`retrieval.json` 为 `55a99a899fbdacb43d0790b26a1e5c6cf089d5067f7e7dd86243a2283f11b0ff`。

总账核对前次 **18** 份回执与逐题结果一致。**19** 份回执覆盖第 **1–8、11–24、26–36** 题，共 **33/120** 个位置。**32** 对有效，复核 **64** 份作答交换。TypeScript **29/32（90.63%）**、同批原生 MemOS OSS **25/32（78.13%）**（**+12.50** 个百分点，5 胜、26 平、1 负），另 **87** 个位置尚未计入。复算新增模型调用 **0**。`ts-longmemeval-frozen-coverage-after08.L33O23pq/verified.json` SHA-256 为 `fc608ec3f6c4c8d60c73152ea63abeb9bc0b068f839010a669e5fce911e1eb60`，同目录 `aggregate.py` 为 `94c0603d0771a007f965159a6288f5b739cfc70526adaf44647f15e409197a35`。

#### LongMemEval-S 后续原生配对调度

第 **36–45** 题的两批原生 MemOS OSS 检索共 **10/10** 条已核对冻结题序、实际出站查询摘要和共享生成限流。按原顺序逐题等待候选归档，并沿用原生双臂作答和离线复判。控制器已进入第 **36** 题候选归档等待，`ts-longmemeval-36-45-ready.f7XQc81l/plan.json` SHA-256 为 `34565f220c86f30174887b5d8fef700b062a7f9027db56730607c850801ca125`。

第 **36** 题已新增至原冻结候选归档，累计 **34/120** 份闭合历史。与第 **35** 题预检快照核对，之前 **33** 行逐条一致。实际候选入模正文和同题原生 MemOS OSS 检索通过原评分器的离线预检，**1/1** 对就绪，新增模型调用 **0** 次。候选快照 SHA-256 为 `262bbe75f3fbcaf2dabab609996736650f7975f50a31fad6d3524fed150e4906`，预检回执 `ts-longmemeval-position36-offline-preflight.v6k5Siq6/position-36/verified.json` 为 `3a89c634c9daea4b9c2012428bcbe6fe5622365400e0c43067e39e366812180f`。原控制器继续按原题序评分。

第 **37、38** 题已由原冻结队列完成归档，累计 **36/120** 份闭合历史。前 **34** 行与第 **36** 题的独立快照逐条一致。沿用原冻结候选和 **36–40** 题原生 MemOS OSS 检索，用同一评分器核对两题的实际入模及原生检索，**2/2** 对就绪，新增模型调用 **0**。候选快照 SHA-256 为 `e0d6ef325d49377ca70fc5992e211567f5c3d88df859ac1bf1b9309ad85840b2`。`ts-longmemeval-37-38-offline-preflight.DOWxHe5I/positions-37-38/verified.json` 的 SHA-256 为 `bfc69d58be85e064155e840ddea2c8093e6e5eab06f6581e358b1dc7e59afd47`。原生评分仍由既有控制器执行。

第 **37、38** 题均已独立复判，**2/2** 对共同有效。第 **37** 题双方均答错，第 **38** 题双方均答对。各题各核验 **2** 份作答交换和 **4** 份模型响应。目录 `ts-longmemeval-36-45-ready.f7XQc81l` 下，`position-37/wave-037-037/independent-native.json` 的 SHA-256 为 `074e8954e00228c3d111e76f9a38f5a2210544de04e1d829a093c5ba677157b6`，`position-38/wave-038-038/independent-native.json` 为 `d8f198a9a5ac365727d09ad77a17fb6d323925bdb280be2a7b55eb90bbc99fbc`。

总账核对既有 **19** 份回执及逐题结果一致。累计 **21** 份回执覆盖第 **1–8、11–24、26–38** 题，共 **35/120** 个位置，**34** 对共同有效，核验 **68** 份作答交换。TypeScript `950d17e` **30/34（88.24%）**、同期原生 MemOS OSS **26/34（76.47%）**，按未舍入分数相差 **+11.76** 个百分点（5 胜、28 平、1 负）。另 **85** 个位置尚未计入。复算新增模型调用为 **0**。目录 `ts-longmemeval-frozen-coverage-after38.92M5SFLZ` 下，`verified.json` 的 SHA-256 为 `65b0d435c9425f4d310839886b7ee40edb554bde55046234e3481c18710ac709`，`audit.py` 为 `9d65af5c5f0b6556a357130f25b5a68833935d9e0e740aaebb188fd39c400d7d`。

第 **39、40** 题已独立复判，**2/2** 对均为双对。目录 `ts-longmemeval-36-45-ready.f7XQc81l` 下，两个位置的 `independent-native.json` SHA-256 依次为 `a742c1dcf297b099c25b7b17f330efdde14274d960f2476cf0ace610607508b6`、`2104f8d7caacd3f8c57b3ec1c7134146f384ff5dcec3c981f6c6910390692cf1`。累计 **23** 份原生配对回执覆盖 **37/120** 个位置、**36** 对共同有效，TypeScript `950d17e` **32/36（88.89%）**、同期原生 MemOS OSS **28/36（77.78%）**（**+11.11** 个百分点，5 胜、30 平、1 负）。此前 **21** 份回执和逐题结果保持一致，总账核验 **72** 份作答交换，新增模型调用为 **0**。目录 `ts-longmemeval-frozen-coverage-after40.k336dgAv` 的 `verified.json` SHA-256 为 `09c535b00b05bc093474c54aa9a54bd8d9da34475d5e936ee6b33ef0478e76c2`，`audit.py` 为 `994698a473a80dba1a47682e6a51d2aa9a6762bbd5973c82eb6c08f3463f1a3b`。

第 **41、42** 题新增 **2/2** 对有效。第 41 题仅 TypeScript 答对，第 42 题两臂均答对。沿原题序核对之前 **23** 份回执及逐题结果一致后，总账覆盖 **39/120** 个开发位置，**38** 对共同有效，TypeScript `950d17e` **34/38（89.47%）**，同批原生 MemOS OSS **29/38（76.32%）**（按未舍入分数 **+13.16** 个百分点，6 胜、31 平、1 负）。累计核验 **76** 份作答交换，新增模型调用 **0**。目录 `ts-longmemeval-frozen-coverage-after42.gHGafbOn` 的 `verified.json` SHA-256 为 `2a19283d828e281476772dcf798b332d04baac6f42e1de5d15563be5bad1254a`。两题独立复判的 SHA-256 依次为 `58b6d8e9da0611b96c4cd06b3869bf1f31583af5d6cb799e99dd24c899c4412f`、`a3efa6a2e30fbfa347567cbf6d9564450d4c0c9a90c56aae43c8d620b702a6ca`。

前十题的既有配对控制器已终止，原 **8** 道有效题有独立复判。位置 **9、10** 因原生检索错误列为排除，评分分母继续按两侧均有效计算。终态 `ts-longmemeval-first-ten-ready-pairs.q0rq5d78/verified.json` SHA-256 为 `57a5d631c0de16dfc012cc3029a4b2d93fb1d2d5e5c1b1fe00112bdb7085c8ba`。

独立核对回执，隔离原生第 **9** 题的 **506** 条来源在写入前集合健康，写入后的存储探针记录集合 `red` 与优化器异常。第 **10** 题的 **467** 条计划来源在写入前即被同一探针拦截。Qdrant 日志记录 RocksDB 写入和刷盘均出现 `No file descriptors available`。原检索 `ts-longmemeval-native-first-ten-query-recovery-v2.Z7lvtEKp/prefetch/retrieval.json` SHA-256 为 `66049d3329bee3cc41b6753aba06d3037781359b1bf4051e19a8f1b7927899da`，同目录上一级的 `backends/qdrant.log` 为 `7f7b1c4f9f39bb789603b49387770677987be031e79cd3cadc1f474458f95819`。

只对第 **9–10** 题启动新的隔离原生对照。Qdrant 子进程的文件描述符软上限设为 **65,536**，父进程实测仍为 **1,024**。补跑使用同版本 Qdrant、同一原生 MemOS OSS worker 契约、原模型与共享限流，以及已验证的前十题候选归档。已取得原生形成收件。新目录 `ts-longmemeval-native-09-10-nofile.SSb2GqnN` 的 `plan.json` SHA-256 为 `8debbcbd2925acf8a742236713f4ead59d5c3f2922e40f5954508c3ce8c496ba`，`qdrant-process-limit.json` 为 `a252a7464bf5c238d117f1ce3ef5ba9c5fed9f4b557d2c826eb15815c65e9633`，逐字相同的 `worker-contract.json` 为 `a0cb7e931102e324ff8ba4142d4ab463eba3cda4544bfb64aff1142d24726085`。

第 **9、10** 题恢复原生检索，实际出站查询和两侧交付均通过核验。**2/2** 对共同有效，TypeScript `950d17e` 与原生 MemOS OSS 各 **2/2**。前十题合计 **10/10** 对有效，TypeScript **8/10（80.00%）**、原生 MemOS OSS **7/10（70.00%）**（**+10.00** 个百分点，2 胜、7 平、1 负）。恢复批次 `ts-longmemeval-native-09-10-nofile.SSb2GqnN` 的 `prefetch/retrieval.json` SHA-256 为 `8a222e56075dcdb04247c09cfc940aaa901e2d83c6dd033eb00a7a92c63a3248`，`scoring/verification.json` 为 `8f64b7a57e62c930fc2d13aaa09f985afb8b65934ef95d988c487b5feb0de8f8`。

离线总账核对旧 **25** 份评分回执与逐题结果一致，并将两题新增配对绑定到已独立核验的候选入模快照。累计 **41/120** 个开发位置、**40** 对共同有效，TypeScript **36/40（90.00%）**、原生 MemOS OSS **31/40（77.50%）**（**+12.50** 个百分点，6 胜、33 平、1 负）。总账核验 **80** 份作答交换，新增模型调用 **0**。目录 `ts-longmemeval-frozen-coverage-after09-10-bound.8rnUESNV` 的 `verified.json` SHA-256 为 `f45efbd8decfada7f2efbe1ee2d4c28d1a1dac60dad3f9d465816781a211823c`，`audit.py` 为 `1e55df5fadb9e20dc3779ba671c55e94bee64ff4a3d5d06b57ad61961de2f745`。

标准对话评分入口新增显式历史检索复用模式。它按候选的冻结开发题序核对原始父分片和连续子区间，用已有校验器逐题核对实际出站查询、历史、存储与模型收件，并将父分片原始字节绑定到评分回执。使用与候选归档匹配的冻结读取器，`50091ca` 在 24 对第 **13、33** 题分别通过 **1/1** 对离线预检，保留原始分片摘要，未创建评分目录或调用模型。`ts-longmemeval-legacy-slice-frozen-reader.1JLAgzTo/position-13.json` 的 SHA-256 为 `d05ecf6d82cf12fa18df1e19687fa6cc1d8dd2a2721d3be1b2d766ff5cc464aa`，`position-33.json` 为 `428ae1af5d43c225d822e4d60b0e25a9e7a5ef855bc440683540c5f8b48f79d5`。 按仓库说明补齐评估依赖并构建 TypeScript 后，在 `46f91ed` 的隔离工作树运行完整离线评估协议测试，**290** 项测试及 **32** 项子测试全部通过。

第 **46–55** 题的两份原生检索均已核对冻结顺序、共享限流和 **10/10** 条出站查询摘要。标准入口的逐题控制器正等待第 **46** 题候选归档闭合。计划 `ts-longmemeval-46-55-standard.nd2sPbWC/plan.json` 的 SHA-256 为 `e002094ee946f17a5b4a93d4918aabf8fab29539bd3720758d2ce523faaa083e`。

计划覆盖第 **46–55** 题的队列中，第 **46–50** 题已独立复判，**5/5** 对共同有效，TypeScript `950d17e` **5/5（100.00%）**，同批原生 MemOS OSS **3/5（60.00%）**，差 **+40.00** 个百分点（2 胜、3 平、0 负）。复核 **10** 份原生作答。第 **50** 题 `position-050/scoring/verification.json` 的 SHA-256 为 `def8f7413e2fae7fe3ba29a5deb3f89604dd52fea673d2d607314d8f4ec6b8ee`，五题检查点 `checkpoint.json` 为 `feee25f4aed16651d2e647d7440438204ddbfb28bf5b7ed485df4fe3eaa99a1f`。第 **51** 题等待候选归档。

零模型调用合并前 **41** 个位置与新增五题。逐项核对旧 **26** 份复判回执摘要、五题候选快照、原生检索溯源及双臂判分，确认五个位置此前均未计入。候选装配、辅助模型、原生评估版本、作答和裁判协议、预算及共享生成限流与原队列一致。累计覆盖 **46/120** 个位置，**45** 对共同有效，TypeScript **41/45（91.11%）** 对同批原生 MemOS OSS **34/45（75.56%）**（**+15.56** 个百分点，8 胜、36 平、1 负）。保留第 **13** 题的原排除记录。总账 `ts-longmemeval-coverage-through50.mFTcq6Z7/verified.json` 的 SHA-256 为 `ebb5b4708e921752eac0a8c72c0d80814bd16bc456169d020b60f52d7a5c09ad`，同目录 `audit.py` 为 `c82754d4d3a860c9d27af8f434cb80dd5cd64fa19755d7d3a977c351a116d460`。

第 **56–60** 题的原生 MemOS OSS 检索已用标准分片入口核对原公开开发题序。**5/5** 份历史、出站查询、Qdrant 存储、共享模型收件及实际交付摘要全部通过，预检模型调用为 **0**。接续控制器已在 24 等待候选逐题归档，准备就绪后使用相同模型、预算、原生提示、共享限流及裁判。第 **58** 题接入同装配的隔离归档，先核对恢复回执和实际入模摘要；其他位置使用原候选归档。两臂原生作答后依次独立复判。当前候选侧有效配对为 **0/5**。

调度目录 `ts-longmemeval-56-60-standard.7wq0uUEZ` 的 `plan.json` SHA-256 为 `9167517880cd84533140efbb3d4f755af5eeacda840cd2c08738e8267048368f`，`control-preflight.json` 为 `f4c0aed96a992c5dbc493b6b33a1238cf1dc28f66582ff89b3a6f84e02ee7dea`，冻结原生检索 `native-control-56-60.json` 为 `92d6d87f908f51b1d6d4226460a611e50f9d44c32c37bd19d47630d285fe0a5c`。

LongMemEval-S 的第 **16–25** 题仍使用原冻结题序与同环境原生 MemOS OSS 检索。新调度在第 **16–19** 位用户的完整 TypeScript 历史落盘后，逐题核验 **4/4** 份候选正文和对照出站检索，已开始原生双臂评分。第 **20–22** 位用户另作下一段。第 **23–25** 位用户的原生 MemOS OSS 形成失败仍计入原计划分母。新队列 `ts-longmemeval-ready-slices-16-25.I9KytCAP` 的 `plan.json` SHA-256 为 `2ba5269924f302ed5922efc3612f81a0b5e23f134af4edf480219c216b35d3ce`。

第 **16–19** 题的汇总在原生作答全部落盘后因重复的 `formal` 字段退出。离线恢复汇总后，第二个进程按原评估器与题单复判已保存的 **8** 份作答，两臂均为 **4/4**（0 胜、4 平、0 负），无新增模型调用。`ts-longmemeval-ready-slices-resume.W2AjDpfn/wave-016-019-independent-native.json` SHA-256 为 `b7cc89da5c50c71f1e2723c7bcaf89fafaf99bbf8279191a8e7077bbf8c0e193`。原冻结分片第 **20、21** 题已备齐候选历史并通过 **2/2** 预检。新调度接管后开始原生双臂作答，第 **22** 题继续等待候选归档，第 **23–25** 题保留原对照形成失败。接管回执 `ts-longmemeval-ready-20-21-first.ud7Zv9z1/handoff.json` 的 SHA-256 为 `99f9feec85daf5d2f806280893f474654499a169d0041c4e5c49e7b4881c0b35`。

第 **20–21** 题的 **4** 份原生作答已独立复判，**2/2** 对共同有效，TypeScript 与同批原生 MemOS OSS 各 **2/2**，逐题持平。该轮 `ts-longmemeval-ready-20-21-first.ud7Zv9z1/wave-020-021/independent-native.json` 的 SHA-256 为 `671890a905f37422ea90f00d470beaf3f87cf01fd835cf4798499180859e968e`。调度已进入第 **22** 题，继续等待完整的候选归档。

第 **22** 题的完整 TypeScript 归档已落盘，双方 **2** 份原生作答通过独立复判，**1/1** 对有效且两侧均答对。按原冻结题序，第 **16–22** 题合计 **7/7** 对共同有效，双方各 **7/7**（0 胜、7 平、0 负）。第 **23–25** 题的原生 MemOS OSS 形成失败 `QdrantNotReady` 保留在本段计划中。复核 `ts-longmemeval-ready-20-21-first.ud7Zv9z1/wave-022-022/independent-native.json` 的 SHA-256 为 `4fb7f8038aa26833bc04d4c6b1e8e1bb072eaad850e6d6c13cd321c10aec6770`。

原生 MemOS OSS 的三个 `QdrantNotReady` 来自存储探针的 `ReadTimeout`。第 **23** 题写入 **556** 条来源记录，形成后调用 `/benchmark-storage` 超时。第 **24、25** 题在形成前超时，模型调用数均为 **0**。原失败回执 `longmem-native-history-16-25-frozen-EAGJxAq7/pilot/retrieval.json` 的 SHA-256 为 `b31c72c4891ac85e5d7ec4b729791009b25b2b6d9b386c782fabd08ac5f53b13`。

恢复批次 `ts-longmemeval-native-storage-recovery.1rrEbuVa` 仅选原冻结题序第 **23–25** 题，使用独立的 Qdrant **1.15.3** 和 Neo4j **5.26.6**。MemOS OSS **2.0.36**、原生工作进程提交 `cc376fc`、**60 秒** Qdrant 客户端时限、共享生成限流、模型及题单均沿用原轮。已逐项核对原生工作进程契约，检索入口 `4756c8a` 已进入形成并产生实际模型收件。原队列与前七对的回执照常保留。恢复计划 `plan.json` 的 SHA-256 为 `a2e406a93b4d0af940a39fd7606dbb427bba61971d724fd86fe0ae25a50aef9d`，`worker-contract.json` 的 SHA-256 为 `a0cb7e931102e324ff8ba4142d4ab463eba3cda4544bfb64aff1142d24726085`。

`4756c8a` 的部分归档评分入口仅支持 LoCoMo。LongMemEval-S 补跑的双臂作答与离线复判已交给 `c0c90a5`，该入口已从第 **22** 题的真实部分快照复建候选入模正文。调度 `ts-longmemeval-native-recovery-scoring.bguaXkPQ` 等待第 **23–25** 题的两侧归档闭合，复核原生检索出站查询摘要后再调用模型。评分计划 `plan.json` 的 SHA-256 为 `bb7bf92fcf5d207877793eb9f0abfde87b1b457f14399397b01336bc78b58ce0`。

恢复批次的冻结检索回执已核对三题身份、历史摘要、来源条数、工作进程契约和共享生成准入。第 **23、24** 题已取得原生检索及存储回执。第 **25** 题的 **477** 条来源通过形成前存储探针，写入期间取得 **29** 份生成和 **85** 份辅助模型回执，随后在写入请求中收到 `ReadTimeout`，形成后探针尚未执行。原生恢复快照 `ts-longmemeval-native-recovery-scoring.bguaXkPQ/retrieval-snapshot.json` 的 SHA-256 为 `c833ed00dc62c09396f6a5ced722dac567405fe9b977b1fd926151b6bf1f7994`。第 **23、24** 题仍等待候选归档，尚无新增配对分数。

新批次 `ts-longmemeval-native-position25-retry.eTT6yMtH` 只补跑第 **25** 题。使用新的隔离存储，沿用原生工作进程契约、模型、题单、客户端时限和共享生成准入。原生检索由 `4756c8a` 采集，完整候选历史齐备后由 `c0c90a5` 核对并判分。控制器已核对工作进程契约并进入原生形成。该批 `plan.json` SHA-256 为 `cc1a5ad2066e6b8ceee9d75f53297c9cf6e8fdf1132053dc3efe4637758ea6a0`，`worker-contract.json` 为 `a0cb7e931102e324ff8ba4142d4ab463eba3cda4544bfb64aff1142d24726085`。

LongMemEval-S 第 **25** 题已在相同原生 MemOS OSS 工作进程契约下完成单题隔离检索，**1/1** 条通过核验，候选归档齐备后执行配对。原生检索 `ts-longmemeval-native-position25-retry.eTT6yMtH/prefetch/retrieval.json` 的 SHA-256 为 `a725526ac75ea7008eca24a3e0644239c62d04bcd62fcd418a87f62bdfcea0e4`，同目录 `worker-contract.json` 为 `a0cb7e931102e324ff8ba4142d4ab463eba3cda4544bfb64aff1142d24726085`。

归档中已确认第 **23、24** 题完整落盘，第 **25** 题尚未落盘。新批次 `ts-longmemeval-positions23-24-ready.LaBrJNPS` 只派生前两题的连续切片，原生检索正文、调用收件和工作进程契约逐项保留。使用 `c0c90a5` 重建候选入模正文并核对原题的出站查询摘要，**2/2** 对通过预检。新的双臂作答开始前，旧三题评分等待器已在尚无作答进程和评分文件时完成交接。原取证回执及第 **25** 题补跑仍按各自批次留存。新批 `plan.json` 的 SHA-256 为 `17c109cd3d2bced52f7340d6c2ee68d6bc1eb710307aed4217898e208d3229e4`，`pairing-preflight.log` 为 `b38be92a025fb4e0b9d5cb353db95ca04f4c0de8ca05fc6247ca4fe014ea9c2d`，原评分等待器的 `handoff.json` 为 `77fac7c23ddd0ad39c0e0449254a19d8a65b0bebd962e110fbfd6eac523831f1`。

第 **23、24** 题已完成两臂原生作答，独立复算 **4** 份判分。**2/2** 对共同有效，TypeScript 与原生 MemOS OSS 各 **2/2**，逐题持平。与原先已复核的 **7** 对合计，第 **16–24** 题 **9/9** 对共同有效，两臂各 **9/9**（0 胜、9 平、0 负）。原生评分目录 `ts-longmemeval-positions23-24-ready.LaBrJNPS/scoring` 中，`verification.json` SHA-256 为 `5f4bcf9c7f7afc913de4c6c28c6e2f8f3ab81dd206119999de71034ae8db4603`，`native.json` 为 `3e03fe4b929309cfa16cdad49dfc34132c9c1ee328eed094702c896e3141014b`。

12 月 29 日 12:03 UTC，冻结 TypeScript 候选 `950d17e` 已落盘 **27/120** 份历史。四个活跃桥接进程中，第 **30、31** 题的候选库当时各有来源和事实记录正在写入，第 **9、25** 题的候选库持续逾 12 小时无版本记录。第 **25** 题的原生 MemOS OSS 检索已经核验，仍等待候选归档。

评估桥接单独复现了一个可能造成无期限等待的故障。Node 子进程输出畸形响应且继续运行时，Python 读取器等到标准错误流结束才通知待处理请求。修复后，标准错误持续排空并只保留末尾诊断，读取失败即时通知待处理请求。已通过本地 **4** 项桥接测试及 24 上的隔离回归，覆盖无效 JSON、非对象响应和畸形错误响应。隔离回执 `ts-bridge-reader-regression.gNfQgKpR/verification.log` 的 SHA-256 为 `0a6629b2cba570ccf278f70e99295dc9af3293a03b19a9669e830b7e93587fb9`。第 **9、25** 题的停滞原因仍待确认。原运行继续使用冻结版本。

24 上的独立 Node 进程也验证了反向的请求帧故障。Node 在无法解析 Python 请求时返回保留的响应编号 `0`。原 Python 评估桥接在测试时限内一直等待，修复版收到该响应即报错并清理子进程。该回归使用实际运行版本的 Node 桥接构建，模型调用数为 **0**。回执 `ts-bridge-real-frame-regression.MXacw79e/verification.log` SHA-256 为 `4d578347927bd4b5146121e0bba5cf6359efd67e5971b2a48276b8334e3e6a01`。

第 **25** 题在隔离重跑中以相同的候选装配复现了真实请求帧故障。初始化完成后，首次 `observe` 收到帧拒绝，候选库仍有 **0** 条版本。第 **9、25** 题的冻结原历史各含一个 **U+2028**。Node `readline` 将原始 **U+2028** 和 **U+2029** 识别为行边界，Python 在 JSON 字符串中直接发送这两个字符时，会把一份合法 JSON 请求截成多帧。评估桥接在发送前将两个字符编码成 JSON 转义，Node 解码后保留原文。隔离重跑 `ts-longmemeval-position25-candidate-recovery.sybytxt0` 的预检已核对原冻结协议、候选装配及 **477** 条来源的历史摘要，`preflight.json` SHA-256 为 `134bbee12c30a1a26f97c98665dbbfcde8bb767fe46b3e2b7bfe2c9f97536706`。

修复版在 24 使用原冻结 TypeScript 引擎离线写入第 **9** 题 **506** 条、第 **25** 题 **477** 条真实来源。两个分隔符所在的原文均逐字读回，模型调用数为 **0**。第 **25** 题随后以相同装配和共享生成闸门启动隔离在线形成，配对沿用已验证的原生 MemOS OSS 检索。运行 `ts-longmemeval-position25-candidate-recovery.mxZ03roA` 的 `plan.json` SHA-256 为 `8fae9f5ac815b4ffc410fc0b01ef0d608c4ab4f9da4ef7ff8b31c572e8386d19`，`preflight.json` 为 `063c76b303687209b011ddf3f21c8647803811f41c4be2760b6882e0e84ec7aa`。第 **25** 题帧拒绝原件 `ts-longmemeval-position25-candidate-recovery.sybytxt0/candidate.log` 为 `9116e00bc57f88adcc1eb6482aafe63e40b0ff24e820dee9fa2a8ea128d20e14`。

第 **25** 题的隔离候选写入原始来源后，在 **176** 次形成调用后以 `RuntimeError` 落盘。原始行中的 `formation_error` 记录了故障，`recall_calls` 为 **0**。成形异常原文未留存在归档中。该题仍为 **0/1** 对共同有效，候选归档未进入配对。`ts-longmemeval-position25-candidate-recovery.mxZ03roA/archive/longmemeval-s.json` 的 SHA-256 为 `13dbb94e6c8105dc989cd6ffcab63b9428754ede6a5ae0fb79662ce44a9e0ae8`，同目录上一级的 `run.log` 为 `4560506a9b0f9d6c493cabfc8e7f9f39d1f7a7fa3f87b6d00e27222926682bfc`。

第 **25** 题的形成回执记录 **176** 次出站请求，其中 **171** 份响应通过核验。5 次 `APITimeoutError` 后均有请求摘要相同的成功补发。原候选库存有 **477** 条原始来源、**137** 条派生版本以及 **343** 的画像消费进度。24 按文件摘要把 SQLite 和正文复制到隔离目录，使用原冻结 TypeScript `950d17e` 装配逐字读回全部 **477** 条来源，再通过正常 `observe` 入口重放写入。离线预检模型调用数为 **0**，**614** 条历史版本、**614** 条写入操作及消费进度保持一致。

同一候选已从核验后的检查点继续形成。隔离进程保留原冻结开发历史、共享生成限流、原生提示及已核验的 MemOS OSS 对照检索。完整候选交付通过核对后才进入双臂评分。`ts-longmemeval-position25-checkpoint.9fcfz8UD/plan.json` SHA-256 为 `2d630fdafe3725b33d96d90d08e19e0a45cf04a682c0a265733237299660a304`，`checkpoint.json` 为 `443c05f6b8721e71d3c15120e5af85955cb92328a50f50508271ac340fbd1a23`，`preflight.json` 为 `229c7831824d5786cd04b14dc6f87f566395e7ccd5495da82635a7c69938aa56`。

检查点续跑完成 **1** 次形成请求后再次以 `RuntimeError` 结束。该请求通过网关响应核验，请求摘要与原失败前最后一条请求相同，均为 `15a9ecbc13a98a7cbed4195d6df6d6d09669b56748a7a40460bba146381a05b7`。续跑后仍有 **614** 条版本，召回调用为 **0**。`ts-longmemeval-position25-checkpoint.9fcfz8UD/archive/longmemeval-s.json` SHA-256 为 `515b61e3fe26675924a0d2d38ffa4b135a3877cae3d7f0f3e0ffb8494fbd6af2`。后续隔离诊断在宿主结构化响应入口记录异常类型、结束原因和输出字符数。

结构化响应诊断再次发出同一请求。模型在 **2,048** token 上限处返回 `length`，其 **7,096** 字符正文无法解析为完整 JSON，宿主抛出 `TruncatedJSONError`。诊断回执 `ts-longmemeval-position25-checkpoint-diagnostic.Q0InrIva/structured-errors.jsonl` SHA-256 为 `fdd697d89f3ad83e0423e85fab8561e8d7759b840688447fd2f62400305f9b2d`，原生候选归档 `archive/longmemeval-s.json` 为 `4aa937d23501bfc8897c1dc07d34cce4f1f981efc01809e864e5a814364540a0`。

`ts-longmemeval-position25-checkpoint-retry.GAROxoLx` 从同一已核验检查点启动隔离诊断。首发仍使用同一结构化提示和 **2,048** token，模型输出因触及上限而截断时，使用适配器已有的 **4,096** token 选配重试一次。输出回执显式记录诊断策略，冻结原生评分队列继续以原配置运行。 诊断 `plan.json` SHA-256 为 `b2fc82cecca088e921e0a8015a0730f02786c644be20f2376c105d7bf45952e1`。

首次隔离重试按 **2,048** token 首发，响应以 `length` 结束。按 **4,096** token 复发后，响应以 `stop` 结束并成功解析。24 从只读 SQLite 快照复核原 **614** 条版本记录及全部 **477** 条来源，确认画像消费进度从 **343** 推进到 **361**，候选累计 **659** 条版本。`ts-longmemeval-position25-retry-advance-audit.zjk8dx_t/verified.json` SHA-256 为 `9eb19e13e40350429bb68cb76a6fc3d6f1a9b1db5c003074a23d85a6c68ddac1`，首条重试回执摘要为 `e830f1e5f3882e378d8c2d667e01603aa2abeefa6149a906f819b543556b14f1`。该历史的隔离形成继续运行。

隔离形成重试候选完成第 **25** 题的形成与召回，落盘 **708** 条版本。源归档 `ts-longmemeval-position25-checkpoint-retry.GAROxoLx/archive/longmemeval-s.json` 的 SHA-256 为 `b2b60ef074085768de81ff770b9d444842ae96ac552b6d895730701b2bc8089c`，`checkpoint-continuation.json` 为 `48a99cc2489a3b11dddb396f8bf4b9ad0d08ed4c6fdca9aaac5ad7b35dd697ba`。使用已验证且含实际出站查询摘要的同题原生 MemOS OSS 检索，在同模型与共享限流下完成双臂原生作答。**1/1** 对有效，双方各 **1/1**，已独立核验两份作答交换及每臂两份模型响应。该形成重试配置单独结算。复核 `ts-longmemeval-position25-retry-diagnostic-pair.7p7mykuj/scoring/verification.json` 的 SHA-256 为 `88f3f026e0f1b44904e85a9bcc72649da377328fe9c7389bf9211613c92db3a9`，同目录 `native.json` 为 `65ff2a89a1641fd80203ec59719775c5a4c458f48ccce3ab69589b0dfe351f57`。

LoCoMo 和 LongMemEval-S 的原生开发上下文归档已接通 `--candidate-json-retry-max-tokens`，由已有结构化适配器处理。冻结清单、原生运行和评估重跑同样携带该选项，带选配的宿主配置产生独立摘要。本地评估及模型适配器回归 **290** 项与 **38** 个子测试通过，含真实 TypeScript 桥接。 24 用 `b70b6f1` 和 Node **24.11.0** 生成默认与重试两份清单，实际引擎装配一致。匹配的新清单通过校验，使用旧清单启用重试与使用重试清单省略选项均被拒绝。预检模型调用数为 **0**。`ts-dialogue-json-retry-freeze.BDHzIEhH/verified.json` SHA-256 为 `7345bc5ad68255b39a88e0bbafec175b6500f20ce403da70eab63360d8953a55`。

全 **120** 份冻结公开开发历史的离线检查只在第 **9、25、58** 题找到该分隔符。第 **58** 题有 **495** 条来源，扫描时尚无候选归档。检查依据原历史字符，模型调用数为 **0**。回执 `ts-longmemeval-development-unicode-audit.f3l530st/verified.json` SHA-256 为 `ec6336cac993b818d0c33326e5a36826e3fa57b6c3c49108418bc6986ae1f4df`。第 **25** 题的候选库已写入 **477** 条原始来源。配对评分等待完整候选归档。

第 **58** 题随后在 24 用同一 Node 运行时及原冻结装配进行前后对照。旧编码器复现请求帧拒绝。修复版完整写入 **495/495** 条真实来源，含分隔符的原文可逐字读回，模型调用数为 **0**。复核 `ts-longmemeval-position58-wire-preflight.RkZh3T4y/verified.json` SHA-256 为 `11057c842b7c92bf7bb36af1184b7ca7f4cefc6a820b5a4a7d87476270d30637`。

第 **58** 题已从原公开开发题单抽出单独归档，继续使用 `950d17e` 的实际装配和共享生成限流，沿用第 **9** 题验证过的宿主传输修复。隔离预检核对源历史与装配，并逐字读回含分隔符的来源，模型调用数为 **0**。在线候选库已写入全部 **495** 条来源并继续形成。原完整队列仍按冻结配置运行。运行 `ts-longmemeval-position58-candidate-recovery.s901ayg2/plan.json` 的 SHA-256 为 `1944b0273b7ae944a4ff5da84dd91400c2e165304df2b08c10f7863781edb408`，`preflight.json` 为 `53315d9ea419c42812cf6865f5a2f26cc5618a25b80f2f7bca51c9ab3c4e216b`。

第 **58** 题的隔离候选归档已完成，实际入模摘要通过核验。使用原生第 **56–60** 题检索快照评分，**1/1** 对共同有效，两臂均答对。该题继续单列为宿主传输修复的恢复结果。候选归档复核 `ts-longmemeval-position58-candidate-recovery.s901ayg2/archive-verification.json` SHA-256 为 `47caff8c66fa914e990baaaf6e7499d0c57468cf59c083c6d0b4ac8f68888ada`。独立评分位于 `ts-longmemeval-56-60-standard.7wq0uUEZ/position-058/scoring`，`verification.json` 为 `f89c7a6db6b6ca32ef74c8ed79822c4e69a03d4468edfe1bfddfd81ecb2857b5`，`native.json` 为 `8fe8292a53bac453695a48663300488e82d106ab44b7cd95dbbe5a390bb77865`。

第 **9** 题也已通过原冻结协议、插件装配和 **506** 条来源的离线预检，隔离在线形成开始后，核验时已写入 **166** 条版本。该批只补候选归档。原生 MemOS OSS 对照由第 **1–10** 题的隔离检索继续补齐实际出站查询回执。候选恢复运行 `ts-longmemeval-position09-candidate-recovery.lh4VEr4m` 的 `plan.json` SHA-256 为 `420158a9efa3471b28c3cd1da4e709524acfb356021d3ed846903f876b4b552b`，`preflight.json` 为 `64fec21ee84c645a4de531e97d4d9c08fc80469f59ea2da413809f47e7e81615`。

归档拼接入口 [snapshot_dialogue_candidates.py](snapshot_dialogue_candidates.py) 按原冻结题序从一致协议、装配及辅助模型下的候选归档选择完整历史。派生目录保留输入回执字节、每份历史的归属和内容摘要，并从复制后的候选版本重建入模正文。24 用第 **23、24** 题各自的真实候选快照测试拼接，再运行现有原生评分预检。**2/2** 对候选正文摘要与原回执一致，MemOS OSS 的实际出站查询、检索版本及有效分母均一致，模型调用为 **0**。新旧预检时的共享限流容量分别为 **2** 和 **8**。派生验证 `ts-longmemeval-derived-archive-preflight.n8N4EHln/verified.json` 的 SHA-256 为 `9378546a451cc51433154f341539fdf68b18eef294d7c0c5bcd578586f3d89cf`，同目录 `combined/provenance.json` 为 `4ae1339cafff5bf4c9e263c7d73b8b889b6bee1049dd029924143f1de4e5c8d0`。

第 **1–10** 题已封存并独立复建第 **1–8、10** 题的 **9/10** 份候选入模正文。九条逐题记录与原冻结归档一致，辅助模型收件通过核验，本次准备的模型调用数为 **0**。第 **9** 题仍在独立形成，前十题的同批原生 MemOS OSS 出站查询回执正在重新采集。候选准备回执 `ts-longmemeval-first-ten-candidate-prepared.0vbOQZXr/verified.json` 的 SHA-256 为 `ae3817081bd6d1228bc8575f96f7d4939db86c50d0fc0ca914f0cd07d0f22cad`。

第 **9** 题的隔离在线形成和召回已完成，候选库落盘 **711** 条版本。第 **9** 题出具可复建入模正文的候选回执，`ts-longmemeval-position09-candidate-recovery.lh4VEr4m/archive-verification.json` 的 SHA-256 为 `8231b7f4e609932589d44c915c8720f917fc7ca19efc7ad397483b2644d1495b`，`archive/longmemeval-s.json` 为 `379dd7c579b0f1cd44b87e98a6ebb457274fc42554b01c357d0c2e9023d82d0d`。

将第 **9** 题加入已复核的九份候选回执后，已按原冻结题序和同一装配复建前 **10/10** 题的候选入模正文，原九份逐题记录保持一致，补齐归档与复建均未触发额外模型调用。补齐复核 `ts-longmemeval-first-ten-complete-candidate.f9l3e_3w/verified.json` 的 SHA-256 为 `d94319f3774bdbb1d9e6634d7c20838b3c070627bb9fada7649c2e79b2c31a1d`，`first-ten/longmemeval-s.json` 为 `fd5bd20c0653c3be92c6e0b4534717ccfb701e4dceaf3a650fd1b16ad45feeea`，`first-ten/provenance.json` 为 `786abaca9a881874c9777d7d890916459fb796e40c6c52bfa0be354fd70b4e1c`。配对按同批原生 MemOS OSS 检索的可用进度结算。

第 **1** 题的原生 MemOS OSS 已取得完整检索及实际出站查询回执。按原题序将其从在途的前十题检索归档切出，保留原生 worker 契约及检索正文，复用已经核验的候选归档。**1/1** 对通过原生预检，已有独立进程按原冻结的作答与评分流程运行。前十题的原生取证进程继续运行。配对 `ts-longmemeval-first-ten-score-01.Mfu1JAMd` 的 `plan.json` SHA-256 为 `79488a751f69e6c265828f927a53147bb54b7c44cfdc1140f60fd6fe82746003`，`pairing-preflight.log` 为 `3458688c9a86644177cd01947d537b83645ee1614d7ab798fa96ff8dd85cb2fd`，`retrieval-snapshot.json` 为 `58bfbbc481c21026767869a125cf9aadaf82a521e8347b4ba1dc5eed99148fc9`。

第 **1** 题已完成隔离双臂原生评分及独立复判。**1/1** 对共同有效，TypeScript `950d17e` 和同批原生 MemOS OSS 各 **1/1**（0 胜、1 平、0 负）。核验双方 **2** 份作答交换及 **4** 份模型响应，后续原生检索沿已冻结的前十题题序继续。复核 `ts-longmemeval-first-ten-score-01.Mfu1JAMd/scoring/verification.json` SHA-256 为 `91e0defb4bb5cec55094c5f102dd199d6ba97f5827d84b9e7d28ed48d38b1575`，同目录 `native.json` 为 `acbb885a3faddaf9df3b2ce17fd5ab1879d2b17469a02ee6c48c6246984c71eb`。

`snapshot_dialogue_retrieval.py` 在 24 从第 **1** 题的原始前置检索文件重新切出整份历史，派生检索与已评分快照的解析内容逐项一致，原始检索文件按字节保留。冻结候选与实际出站查询通过原生严格预检，计划 **1**、待评分 **1**、排除 **0**。预检复用历史原件，模型调用数为零。回执 `ts-longmemeval-prefetch-slice-check.VQEXXiHF/pairing-preflight.log` SHA-256 为 `7f7fe1e8949ea7d7881a1219ef0ac87d9269fedffcc31de2291fc947abfea7e5`，`snapshot/provenance.json` 为 `03dd2500565e48790449e6895a13720d7eddc461e3e56356ae6a793701c42d9b`。

第 **1–10** 题的两份历史原生检索均有原始历史摘要和形成收件，实际出站查询摘要缺失。当前 TypeScript 原生主对照按协议排除这 **10** 题的旧检索。补跑沿用相同冻结公开开发题序、同一 MemOS 工作进程契约及共享生成闸门，用隔离的本地向量库和图数据库重新形成并检索。控制器 `ts-longmemeval-native-first-ten-query-recovery-v2.Z7lvtEKp` 已进入原生检索，开始写入辅助模型收件。`plan.json` SHA-256 为 `11267b442fa1ce1e0309d1f4e0bb25b65bd5a84554bd10ee41a5527576730c53`，`worker-contract.json` 为 `a0cb7e931102e324ff8ba4142d4ab463eba3cda4544bfb64aff1142d24726085`。第一次调度在校验既有回执的抄录摘要时退出，退出前未启动存储或调用模型。第 **11–15** 题的早期分片包含 **4** 对独立复判，第 **13** 题因当时缺少候选归档排除。

第 **13** 题的冻结候选原回执记录形成阶段 `RuntimeError`，候选未执行召回。检查点保留 **500** 条来源与 **148** 条派生版本，画像消费已到 **648**，向量消费停在 **163**。用实际 TypeScript 引擎和隔离检查点复放，序号 **164** 的 **41,855** 字符来源产生 **66** 块，复现 `Vector chunk count exceeds maxChunksPerRef`。从原冻结引擎回移植现有分块上限修复得到 `a095b2e`。同一输入写入 **64** 块，向量消费推进到 **164**。来源和派生版本及操作记录逐条一致，装配相同，合成向量仅用于这一离线复放，模型调用为 **0**。回执 `ts-longmemeval-position13-vector-replay.HFUvxwIK/verified.json` 的 SHA-256 为 `385d49a0df57e3e8432f0c6d2eb570a1c968de4f7e7129b18f423fe4911167a2`。

第 **13** 题的首个在线恢复启动器误用了第 **58** 题的来源计数断言，在离线预检退出。失败收件 SHA-256 为 `4605c062cca6932971f96308a72957155ae7d04883572ac9e4f4dfa812eba2d7`。校正后以未经合成向量写入的原检查点启动，逐字核对 **500** 条来源、**648** 条既有版本与消费进度，确认候选装配一致。真实向量服务已接管后续索引，沿用原生提示和共享限流。隔离运行 `ts-longmemeval-position13-vector-resume-v2.igSkXO3H/plan.json` 的 SHA-256 为 `8a094a6930edee6d2a45a73a5ef26f30653ee9464425bef0d895f7fbf84736c6`，`preflight.json` 为 `bf8f2df7987e38a2eb559b04bb0f54c8536034fed6d5b7f57601e3c6639a06a3`。原生复判调度 `ts-longmemeval-position13-vector-pair.MnXf4tZT` 等待候选归档关闭。

第 **13** 题的隔离候选已用真实向量服务完成索引并落盘，归档 SHA-256 为 `589b354e58bc113a53e88ccafa803411acd27aa7304d19703b8d37e1a001d209`。通用前置检索入口在预检中拒绝历史格式，对照尚未调用模型。它先发现历史回执含候选快照和并发参数，随后确认该格式缺少新版冻结协议摘要。两次失败预检 SHA-256 分别为 `1fe0544e2de2508757d6c393b771b551e899be87957f93cf012d4d1aededa22f` 和 `a6352547bd4a3ef14f5e48639b46601213b02562e953d52707662f0248b3348f`。改用已验证的历史分片读入器，直接绑定原始检索字节并复验候选入模、实际出站查询、原生存储与模型收件。计划 `ts-longmemeval-position13-legacy-native-pair.GiXohPjD/plan.json` 的 SHA-256 为 `f59e81f98c982100f229a012bf73fd91d859f96fc76f3d43f4abf474093522a9`。 **1/1** 对通过预检，原生双臂已开始作答。预检收件 SHA-256 为 `67cd0357848f1b9d749539c2bc70af8e999493a4a097af4f0906a503a533d360`。

第 **13** 题的隔离回移植版 `a095b2e` 完成在线索引。与原检查点逐条交集实测 **648/648** 条版本一致，画像和向量消费进度均为 **648**。原生双臂作答已独立复判，**1/1** 对有效，TypeScript 与同批原生 MemOS OSS 各 **1/1**。核验双方 **2** 份作答交换与逐臂 **2** 份模型响应。配对归属回移植修复版，原候选失败回执保留。收件 `ts-longmemeval-position13-legacy-native-pair.GiXohPjD/position-13/wave-013-013/independent-native.json` SHA-256 为 `11907f8bd3b65978606d9a75ee8ec82768cd12477000c909fa951091222ec4f1`，同目录 `native.json` 为 `62f36c6eae717ae203b38c3a4f033facead6e31fb0c7fcdc8f12b1dfa0242031`。

对同一冻结公开开发池的 **120** 份历史、**59,084** 条原始来源做向量容量普查。仅第 **13** 题的一条来源超过冻结滑窗配置的 **64** 块上限。用原版和回移植版实际 TypeScript 分块器逐区间验证，原版为 **66** 块，修复版为 **64** 块，首尾区间及每段原文均核对一致。普查只使用公开开发来源，模型调用为 **0**。`ts-longmemeval-development-vector-scan.ItAiX0wZ/verified.json` 的 SHA-256 为 `5107c5d28d76a39a49c97e1f5beba83aefa5e979eb485146c05cb70a1e4ebe2b`。

#### LongMemEval-S 后半题单原生配对调度

24 已用标准分片模式核验同一公开开发题单后半段的 **12** 份原生 MemOS OSS 检索回执。**60/60** 份历史的题序、原文摘要、实际出站查询、存储收件、辅助模型收件及入模正文摘要均核对通过。原生检索来自已冻结的历史分片，预检新增模型调用为 **0**。

接续控制器使用原冻结 TypeScript 候选 `950d17e`、评分入口 `50091ca` 和原共享限流。每份候选历史落盘后先冻结其归档快照，核验实际入模正文，再执行同题两臂原生作答和离线复判。控制器已进入候选归档等待，首个待配对位置为 **61**，当前完成 **0/60** 对。原候选队列继续运行，留出题单继续封存。

计划 `ts-longmemeval-61-120-standard.p1GmP26o/plan.json` 的 SHA-256 为 `c25f31fd7d018bc83c987abb97cef4082c7695e88c2b0639f5d1337d34d2cb5e`，绑定全部 **12** 份原始检索和预检回执。控制器 `run.py` 为 `98bf17224d76ab6222972740ad970c3087e944df3a85faec96dbdb17a9d62657`，预检器 `preflight.py` 为 `cb2553dee9b398e68bfd87dc39f85764f35b882dee86b437e6e373828aae9fec`。

原始候选队列仍在处理更早位置。按冻结题序取后半段首个待配对位置 **61**，以同一 TypeScript `950d17e` 和原宿主桥接启动单题隔离归档。离线预检逐项核对原运行协议、原候选装配及 **542** 条来源的历史摘要；在真实 SDK 上接收全部来源并逐字读回首、中、尾三条，新增模型调用为 **0**。确认原候选队列尚未开始该题后，隔离归档使用同一共享生成限流进入形成。

同题原生检索沿用已经验证的 **61–65** 分片，SHA-256 为 `c1b859c5cf83d647128e698d9df794486bb51639355df908753579f6edcaecc9`。独立评分进程 `ts-longmemeval-position61-native-pair.Dl6uYaC6` 等待隔离候选原生入模归档通过复验，再执行双臂作答和独立复判。隔离数据库首次进度核验已写入 **550** 个版本，仍在形成。若原队列先形成可用归档，则由原接续评分进程处理该题。

`ts-longmemeval-position61-candidate-archive.CBG7X0N8/plan.json` SHA-256 为 `8738ab41c67b316bd4b5bd76bc607e6045ea43d43048350581136e4c75db08a5`，同目录 `preflight.json` 为 `9ec0458b814858bfc83ed0588bc0ef2535af734830861b7b3a4dbb7b979f869e`。

第 **61** 题隔离归档已闭合。候选实际入模 SHA-256 为 `d49db16ac651da07a83ecb0609e4a57113bf7d3c46647a9cc0f2305c9220676c`，**272** 份形成请求中记录 **268** 份核验响应。归档证明 `ts-longmemeval-position61-candidate-archive.CBG7X0N8/archive-verification.json` 的 SHA-256 为 `e6665b1c9d57fe6737b77fa77d3428473f13be646feef6a81b597795559fb571`。第 **62** 题已进入独立形成。两题的原生作答和判分继续按各自回执结算。

第 **61** 题随后完成 **1/1** 对共同有效的双臂原生复判。TypeScript `950d17e` 答对，原生 MemOS OSS 答错。隔离归档和评分结果归入第 **61–120** 题配对进度，当前为 **1/60**。目录 `ts-longmemeval-position61-native-pair.Dl6uYaC6` 的 `verified.json` SHA-256 为 `780e4165c82ebe7a7be8ca75dfa7405bd1a4eb62707a0c1b2ec2f3081691bbc3`，`scoring/verification.json` 为 `1f0101b70d1a98d7c890902b9e0fc8812854b88db065f61e46758837494d08d9`。

独立串行接续已冻结第 **62–120** 题。使用同一 `950d17e` TypeScript 候选、宿主桥接、冻结题序、原生 MemOS OSS 检索和 `50091ca` 评分入口。控制器重新核对标准尾段的 **12** 份检索及其独立预检摘要。第 **62** 题实际 SDK 接收 **454** 条来源，抽读首、中、尾三条逐字一致，原协议、装配和历史摘要一致，模型调用为 **0**。控制器等待第 **61** 题的独立归档到达终态，再处理原队列尚未认领的历史。独立完成的历史逐题核验候选入模、原生双臂作答及判分。原队列及现有评分继续运行。

接续目录 `ts-longmemeval-frozen-isolated-tail.719sjTHi/plan.json` SHA-256 为 `eb8c9237f183a5d096cb402a86eb2bfb640e0532dcc2f286877b525740500e6e`，控制器 `run.py` 为 `2ba36046761d4ba25e2ad7eecfe3f7cd7f5e016eeec59980d4f44b694fbcb6ed`，第 **62** 题预检 `preflight-062/preflight.json` 为 `a32e1eee2bf6c1fb4a980575400ae7d707150286334e3b1f0c8ced2741deebf8`。

第 **62** 题已闭合候选归档，并完成 **1/1** 对共同有效的双臂原生复判。TypeScript `950d17e` 答对，原生 MemOS OSS 答错。已核对两题标识独立、冻结题序、数据集、共享限流及两份原生评分原件摘要。该段累计 **2/60** 对有效，TypeScript **2/2（100%）**、原生 MemOS OSS **0/2（0%）**，差 **+100.00** 个百分点。接续控制器已开始第 **63** 题的形成。`position-062/archive-verification.json` 的 SHA-256 为 `5693153e3be5f8211a2c85fe1cc083b0cd0cf74a93ebbbea27ddec502a5a23bf`，`position-062/scoring/verification.json` 为 `2229282b3fe4f583004dc038e0235c813a7cb3c8860f3ef34e22c70206a649a3`。

新增第 **63–66** 题的隔离原生配对均已独立复判，**4/4** 对共同有效，TypeScript `950d17e` **4/4**、同批原生 MemOS OSS **3/4**（**+25.00** 个百分点，1 胜、3 平、0 负）。第 **61–66** 题合计 **6/60** 对共同有效，候选 **6/6（100.00%）**、原生 MemOS OSS **3/6（50.00%）**（**+50.00** 个百分点，3 胜、3 平、0 负），双臂核验 **12** 份原生作答。新增四题的位置、候选快照、实际入模摘要、原生出站检索和判分回执均已绑定。第 **62–66** 题的 `checkpoint.json` SHA-256 为 `cc3c6fdf393040dabd9086400c759e70221f7533115ac97118100ef587a1db15`。

零模型调用复核把这六题并入此前覆盖 **46** 个位置的台账。六个位置与原记录均无重叠，冻结题序、候选装配、模型、预算、原生作答和裁判协议及共享生成限流逐项一致。累计 **52/120** 个位置、**51** 个共同有效配对，TypeScript **47/51（92.16%）**、原生 MemOS OSS **37/51（72.55%）**（**+19.61** 个百分点，11 胜、39 平、1 负）。保留第 **13** 题原排除记录。总账 `ts-longmemeval-coverage-through66.8r6K2I5i/verified.json` 的 SHA-256 为 `592e73001f635c8861a54c256f7f4a29263787c9c409d69606af5186a880b933`，同目录 `audit.py` 为 `3294911c46d575871ff4b2eea303814c4a93f897ff8eac632b64534d971075ea`。

第 **67** 题的原生配对两臂均答对。第 **61–67** 题合计 **7/60** 个计划位置共同有效，TypeScript `950d17e` **7/7（100.00%）**，同批原生 MemOS OSS **4/7（57.14%）**，差 **+42.86** 个百分点（3 胜、4 平、0 负）。离线复核核对了原六题的逐题收件和比分，并校验第 **67** 题的冻结位置、候选入模正文、原生出站检索和两侧判分。纳入新增配对后，独立覆盖台账为 **53/120** 个位置、**52** 对共同有效，候选 **48/52（92.31%）**、原生对照 **38/52（73.08%）**，差 **+19.23** 个百分点（11 胜、40 平、1 负）。

隔离接续在遍历到第 **120** 题后终止。第 **68** 题的 SDK 已完成初始化，`observe` 已开始并写入 **851** 个版本，归档记录 **308** 次形成请求，随后报 `RuntimeError`，召回请求为 **0**。第 **69–120** 题均通过各自离线预检，向原辅助端点请求模型目录时均报 `ConnectError`，均未进入 SDK 初始化。此隔离队列的 **53** 个归档失败位置没有配对评分。原始归档及独立的标准接续队列已有后续进展，继续使用其冻结回执逐题验收。

隔离接续终态 `ts-longmemeval-frozen-isolated-tail.719sjTHi/verified.json` 的 SHA-256 为 `c0a795679b2ab2fd629ab6a308714f0faa2c759f90c4d40d1c4de3ead64cc374`，第 **67** 题 `position-067/scoring/verification.json` 为 `a995ec2396ce1ea170c7a346a3a8577d894910750f1813cc6826659baaef844e`。对账目录 `ts-longmemeval-tail-terminal-audit.f19iywa7` 的 `verified.json` 为 `30bcaff16e3292e407b8fee8c2695f40e292c0f5f007cdd7c0e27fae2df51745`。本次对账新增模型调用为 **0**。

#### LongMemEval-S 已完成形成归档的索引续跑

标准批第 **56、57、59、60、68–77** 题已关闭候选归档，且均无有效候选交付。逐题记录均是在画像处理进度到达已写入的最后一个版本后，向相同共享嵌入服务连续两次连接失败。该批共 **7,038** 条来源、**2,712** 条派生记忆、**9,750** 个版本，原向量索引和召回请求均为 **0**。第 **58、61–67** 题已有独立配对，未列入此续跑。

14 份库及正文已复制到隔离目录。续跑使用原冻结 TypeScript **`950d17e`**、Node **24.11.0**、`qwen38-27b@2.0.1`、原辅助服务清单、共享生成限流和评分入口 **`50091ca`**。按冻结顺序核对四份原生 MemOS OSS 分片，逐条绑定原生出站查询、写入及检索回执。恢复前保留原候选失败行、SQLite、正文和原生分片的摘要。隔离预检已逐条读回 **7,038** 条来源，验证 **14/14** 份无授权读回请求均为空。测试向量索引共写入 **9,750** 个版本的 **16,850** 个向量区间，第二次同步未发出嵌入请求。预检新增远端辅助和生成请求均为 **0**。真实续跑副本保留未索引状态，原辅助服务的目录探针仍返回 `ConnectError`。控制器在退避等待，通过原目录、嵌入和重排探针后才开始在线索引、召回和独立评分。当前暂无新增有效配对。

恢复目录 `ts-longmemeval-qwen201-index-recovery.4BZgf6mc` 的 `plan.json` SHA-256 为 `4339d5f7e73a9a5c347a116ed39111cfa8f026cae286491e9d0e4d673555332e`，`offline/verified.json` 为 `8cfca982f54dff6a08e4c24bd4067d98ccebc0fad8d0a904c2456969429e6c6d`，`recover.py` 为 `adc96d0167454f38d15c55fb68e4c914337c9636c9efb3ba3ec4363f0f71c117`。标准批与既有配对回执保留。

同一原冻结候选 `950d17e` 的第 **78–80** 题也已关闭候选归档。三个画像游标均到达最新版本，原索引均在嵌入连接失败后结束。新增隔离批与前 **14** 个恢复位置无重叠。原生 MemOS OSS 对照使用已核对出站查询和存储回执的原分片，继续沿用评分入口 `50091ca`。

离线预检读回 **1,424** 条来源，用测试向量覆盖该批全部 **2,005** 个版本的 **3,518** 个分块。其中 **581** 个版本为派生记忆。**3/3** 份无权限读回探针均为空，第二次同步未发出嵌入请求。新增在线辅助及生成调用均为 **0**。恢复控制器已启动并等待原辅助服务，本批暂无新增有效配对。目录 `ts-longmemeval-qwen201-index-recovery-78-80.ajI7NfYo` 的 `plan.json` SHA-256 为 `4281eff53666e7b413fa55a872ba332741f683f6d19d33fbb5698cf7eb1c65e5`，`offline/verified.json` 为 `8af0f17f42320adb6e0902ee84ae6c16036b11851d4cd980bdc8c92c0866094a`。

原冻结候选 `950d17e` 的第 **81–82** 题已归档。隔离计划核对前 **77** 个已封存候选行及装配逐项一致，并确认与前两批索引续跑无重叠。新增两题的画像游标分别达到 **791、684**，嵌入请求均在两次连接失败后终止，原索引分块及召回调用均为 **0**。第 **81–85** 题的原生 MemOS OSS 分片预检已核对题序、出站检索和存储回执，其中本批 **2/2** 条可用。对应预检 SHA-256 为 `996a3fb44f30d1ea714ece57b00cb5a95063eca360ef6e117fb0fcded21ab981`。

隔离预检逐条读回 **1,073** 条来源，用测试向量覆盖 **1,475** 个版本的 **2,475** 个分块。两个授权收窄探针均通过，重复同步新增嵌入调用为 **0**。预检生成及在线辅助调用均为 **0**。控制器须核对原批第 **81–82** 题的排除记录及原辅助服务就绪后才开始真实索引和配对。目录 `ts-longmemeval-qwen201-index-recovery-81-82.QkT1fQzA` 的 `plan.json` SHA-256 为 `9785e1c6cbfda6275620f16cee37628337f2c341e01aee1e9c2d4fe8afe7d789`，`offline/verified.json` 为 `c6517e96c406ffc85668aca43ec907c42d320f78404eb082457fbb5efe31f341`，冻结候选原快照为 `806626651e161e9a8e197b6c2171e5fb197529f1ca2cdc6ee687c555ef4a15a5`。

原评分控制器已将第 **81、82** 题均登记为 `candidate_failed`。独立复核从原检查点绑定两条排除记录，核对候选提交、冻结开发题序、数据、共享限流和隔离预检回执。第 **82** 题排除收件的候选快照与隔离恢复所用快照逐字一致。核对新增模型调用 **0**。目录 `ts-longmemeval-qwen201-exclusions81-82.u8KYJHtM` 的 `verified.json` SHA-256 为 `c427694fa837fd3f09bf1694a1605292b863344f28dd8ba243df35b353bdde26`，所核对原检查点 SHA-256 为 `a0e6e9d3bff7f835e3600fd9e5420574b49f29a57afacb04d81db34edbae842a`。

#### PersonaMem-v2 常驻事实交付回放与原生配对

在 24 为上述 **22** 份真实 TypeScript 历史各复制两份 SQLite 与正文。用 Node v24.11.0、同一官方应用预设及 `assembleContext` 比较记忆层候选 `1366e2c` 和其父提交 `deedbc0`。21 份历史共有 **781** 个事实版本。两版交付的 **578** 条常驻事实，其正文、顺序及来源版本逐项一致。两版各有 **22/22** 份历史通过空授权范围与空引用名单检查。一次回放中的组装 P50 为 **73.24／74.30 毫秒**。复核目录 `ts-persona-fact-delivery-replay.ERnNh78q` 的 `verified.json` SHA-256 为 `b695496660cc08c979c9f238c6a8ee781b0cf376eccd3524ba8d2b9043996b10`。

原生配对按原冻结题单取前 **5** 位开发用户，交替运行原召回与原召回加常驻事实。五题原召回均与归档入模摘要一致。增强臂将实际 `assembleContext` 交付、且原召回未交付的事实放在前面，再在原字符数和条数预算内按原顺序保留召回结果及完整证据组。两臂沿用同一官方模板、Qwen 参数、生成准入和判分器，另保留已复核的同题原生 MemOS OSS 归档参照。五题均产生了不同的入模正文，运行目录为 `ts-persona-native-fact-delivery-ab.QgBwmrpI`，`plan.json` SHA-256 为 `dcf63145b5bc2af355b526ee776994901f435f9368aed16dee81551cd02d2c6a`。

独立进程复核 **5/5** 个共同有效配对和两臂全部 **10** 个新判分。原召回、加入常驻事实、同题原生 MemOS OSS 归档均为 **3/5（60.00%）**，三者逐题同分。该目录 `summary.json` SHA-256 为 `bd9057ea224d6cd73bfd1c3db7818d5d1c02387c62155cdd3b231aa658e97cef`，`verified.json` 为 `10980f4bac4bd5bfaf95d226a409e660a3a5601c71e6c36fd2913e39bb54315b`。第 **6–20** 位用户沿原冻结顺序扩测同一策略，其中 14 份已有可重建的候选交付，1 份保留原形成失败。扩测目录 `ts-persona-native-fact-delivery-ab-expansion.exwWOO9W` 的 `plan.json` SHA-256 为 `5792a552bc6ddfe66ead1c5898a18a7a2a7f4f4586c22e209a72c007fc57cc35`。

扩测已独立复核 **14/15** 对和 **28** 个新判分。合计前 20 位开发用户有 **19** 对共同有效，加入常驻事实 **11/19（57.89%）**，同批原召回与同题原生 MemOS OSS 归档各 **10/19（52.63%）**。候选对同批原召回 **2 胜、16 平、1 负**，对原生 MemOS OSS 归档 **1 胜、18 平、0 负**，两项差值均为 **+5.26** 个百分点。扩测目录中 `summary.json` 的 SHA-256 为 `5d5e296f628ee4bb78addb7046a3d0ff602abf36545eba0aa891816629f8818c`，`verified.json` 为 `7604618127d3b4bf349d204aa9e581b0432d990eabb53664b772fe6a0fe8c4ac`。

后续固定原开发题单第 **21–40** 位用户，候选归档逐份落盘后按原题序重建入模、重答两臂并独立复判。调度沿用已核验的交付规则和共享模型准入，保留同题原生 MemOS OSS 归档作参照。队列 `ts-persona-native-fact-delivery-unseen-cohort.yaCY8bnI` 的 `plan.json` SHA-256 为 `0400b5ee5aa8e709ddec32bc1d2e22b057723ada7d02079a141416d50752aed5`。第 21 位用户已入队。

第 **21–28** 位用户的逐题复判回执已落盘。固定这八份连续记录，复核原计划、两臂作答回执、原生 MemOS OSS 同题归档比较和独立复判日志的摘要。三侧共同有效 **7/8**。常驻事实与同批原召回各 **5/7**（0 胜、7 平、0 负），相对同题原生 MemOS OSS 归档 **4/7**，两臂各领先 **14.29** 个百分点（1 胜、6 平、0 负）。常驻事实改变全部 **7** 道有效题的入模正文。后续仍按原策略和题序执行。汇总 `ts-persona-fact-delivery-independent-prefix.hfboi8pl/verified.json` 的 SHA-256 为 `97e2a520ab2400f0dd9af80bd8ab558e311ec8d3815c3eea4a9694a18cf42aad`。

扩展复核固定第 **21–32** 位用户的 **12** 份连续回执。前 **8** 份配对和复判证明逐字一致。重新核对原冻结题序、每次作答回执和同题原生 MemOS OSS 的归档成绩。三侧共同有效 **11** 对，常驻事实改变全部 **11** 题的入模正文。常驻事实 **5/11（45.45%）**，原召回 **7/11（63.64%）**，同题原生 MemOS OSS 归档 **5/11（45.45%）**。常驻事实相对同批原召回 **−18.18** 个百分点（0 胜、9 平、2 负），相对原生 MemOS OSS 归档 **1 胜、9 平、1 负**。常驻事实继续作为开发消融，后续按原策略和题序执行。

扩展复核 `ts-persona-fact-delivery-cohort-progress-audit.vXs0VXaT/verified.json` 的 SHA-256 为 `1a7010d6a30e6fc9f04fca9540b40a7cb68e7355eeb9ea950e654cba1dac36a8`。

续审覆盖第 **21–37** 位用户，前 **12** 份配对摘要和判分与上一轮一致，新增 **5** 份通过独立原生复判。三侧共同有效 **15/17** 对，常驻事实改变其中 **15** 题的入模正文。常驻事实 **8/15（53.33%）**，同批原召回 **11/15（73.33%）**，同题原生 MemOS OSS 归档 **9/15（60.00%）**。分别相差 **−20.00** 和 **−6.67** 个百分点，逐题 **0 胜、12 平、3 负** 和 **1 胜、12 平、2 负**。此次运行绑定 `1366e2c`，它与层注册原提交 `8b17958` 的 Git 稳定补丁 ID 相同。第 **38–40** 位用户继续按冻结序列运行。复核 `ts-persona-fact-delivery-cohort-progress-audit.J3VIdiB6/verified-arm-order.json` 的 SHA-256 为 `540f5986fbcb8dfdab83e6c53028edf936fbe3228f85544939f5ba901c3af3c4`。

第 **21–40** 位用户的预定开发组完成复判，前 **17** 份配对的请求、响应摘要与分数逐条一致，追加的 **3** 份已从冻结归档重建交付并复算原生判分。**18/20** 对三侧有效，常驻事实 **10/18（55.56%）**，同批原召回 **13/18（72.22%）**，同题原生 MemOS OSS 归档 **11/18（61.11%）**。按未舍入成绩分别相差 **−16.67** 和 **−5.56** 个百分点，逐题 **0 胜、15 平、3 负** 和 **1 胜、15 平、2 负**。复核 `ts-persona-fact-delivery-cohort-final-audit.n5d8fdLo/verified.json` 的 SHA-256 为 `80f801fa5cdf1a6873ca24d72cd0d4596995e3832eda35c474b1b91c1e79289e`。

在第 **21–37** 位用户已经复判的 **15** 个三侧有效配对中，原先的事实优先交付加入 **336** 条事实并挤掉 **88** 条原召回，**15/15** 题均丢失至少一条原召回。原入模正文的剩余字符中位数为 **49**。此复核将交付截断与作答结果分别核对。回执 `ts-persona-fact-delivery-budget-audit.N1AXByYY/verified.json` 的 SHA-256 为 `ff9bbc31b1f0ad8eb82c1ad3f52a1f42d2303d8f435b2d52dd3c23f240016602`。

同一份归档在 **16** 个可复原的候选原召回上通过离线预检。将授权的整条事实追加到还容得下的原生上下文，正文、顺序和引用均保留原召回。在 **9/16** 道题的剩余预算内追加 **25** 条事实，无新增作答。档案 `ts-persona-non-evicting-fact-delivery-preflight.6zvh8nc6/verified.json` 的 SHA-256 为 `834b8c35a2e12d7a479a8a65bea110816ab9ae9587bdfd569952d5c51485f1f6`。

24 已为只占用剩余预算的事实追加冻结第 **41–60** 位公开开发用户。候选按 `1366e2c` 的实际 `assembleContext` 顺序尝试追加同一授权范围内、原召回未交付的完整事实。两臂沿用相同的原召回证据、正式提示结构、字符和条数上限、网关参数及原生判分。计划 `ts-persona-native-spare-budget-facts-cohort.sHqzKRmd/plan.json` 的 SHA-256 为 `0ce1297408839238deb162742b6deed8d70298ada17e6c82de18af82f62cfdbc`，五个固定预算用例已在本地验证。

第 **41–43** 位用户已通过原生独立复判，**3/20** 道已复判且三侧均有效。入模正文改变 **3/3** 道，追加事实 **3/3**，同批原召回和同题原生 MemOS OSS 归档各 **2/3**。两项差值均为 **+33.33** 个百分点（1 胜、2 平、0 负），第 **42** 位为唯一独赢。第 **44** 位继续等候原归档。第 42 和 43 位的 `summary.json` SHA-256 分别为 `1ad02c4b7234af58929d1353a1a369e139ace1d124bbbe22d8d835fb3738b8db`、`dc861ad3608819626b9356165371bf5314853e87be6b8632e6c7b9d4b0c32fbc`。

第 **44** 位用户的原生复判完成。该题追加策略复用同一入模正文，三侧均答对。累计 **4/20** 道已复判，**4/4** 对三侧有效，入模正文改变 **3/4** 道。追加事实 **4/4**，同批原召回和原生 MemOS OSS 归档各 **3/4**，相差 **+25.00** 个百分点（1 胜、3 平、0 负）。第 **45** 位继续等候原归档。第 44 位的 `summary.json` SHA-256 为 `b357803830ed548bb02899de77957ff6e605f81757f5188019c5cdcfcf41b07f`。

只占用剩余预算的事实追加已复核第 **41–56** 位用户，覆盖 **16/20** 题。**16** 题三侧共同有效，**9** 题改变实际入模。汇总逐题绑定原始配对、评估计划、独立复判日志及判分摘要。追加事实 **13/16（81.25%）**，同批原召回 **12/16（75.00%）**，同题原生 MemOS OSS 归档 **10/16（62.50%）**。追加事实相对原召回 **+6.25** 个百分点（2 胜、13 平、1 负），相对原生 MemOS OSS 归档 **+18.75** 个百分点（3 胜、13 平、0 负）。其余四位继续沿原冻结顺序评分。汇总 `ts-persona-facts-prefix-056.0e3tg_z_/verified.json` SHA-256 为 `4dd5abc6cc5283e741f1876cc13eeb88d0e539063c0cf7fd925b72671864a701`。

第 **41–60** 位的剩余预算事实追加实验已全部结算。先前 **16** 题的原始配对、复判日志与判分摘要均逐条核对一致。**20/20** 题三侧有效，**12/20** 题改变实际入模。追加事实 **16/20（80.00%）**，同批原召回 **15/20（75.00%）**，同题原生 MemOS OSS 归档 **13/20（65.00%）**。相对原召回 **+5.00** 个百分点（2 胜、17 平、1 负），相对 MemOS OSS 归档 **+15.00** 个百分点（3 胜、17 平、0 负）。这轮为公开开发消融。汇总 `ts-persona-facts-prefix-060.dhc_0455/verified.json` SHA-256 为 `9e6ada01c1b9f848691eca4a457726ade7f0a251a4872be1596f7bf0353a4cf0`。

同一装配进一步在原冻结公开开发题序的第 **61–80** 位复验。调度仅改变用户序号，复用完整原召回、同题原生 MemOS OSS 归档、实际事实交付校验、官方提示及判分。队列 `ts-persona-spare-budget-facts-61-80.4bupBn8T` 已启动，等待第 **61** 位的原召回回执。该目录 `plan.json` SHA-256 为 `378d62a585ee92824eee9eadf5eae432e1c628a413ca4006bb73dc0d16ab9409`，调度脚本差异核对 `continuation-verified.json` 为 `7601ae5fd851759bb566348754063e22f7f696e4e94f5501243e9fb16d948820`。

第 **61–74** 位用户的 **14** 份配对已逐份核验原归档摘要、评分回执和独立复判日志。**13/14** 组三侧共同有效，剩余预算追加事实 **5/13**，同批原召回和同题原生 MemOS OSS 归档各 **7/13**。相对原召回为 **1 胜、9 平、3 负**，相对同题原生归档为 **0 胜、11 平、2 负**。汇总 `ts-persona-facts-prefix-074.g3s_c0ck/verified.json` 的 SHA-256 为 `2dca28aa26d5fd8e9c5f2f12b8030c8b61d5618db60cf0b2dcfbc8b7c815db0e`。

进一步核对双方网关请求摘要、模型参数及所有重试收件。实际请求改变的 **4** 对中，追加事实 **1/4**，原召回 **2/4**（0 胜、3 平、1 负）。请求摘要相同的 **9** 对为 **4/9 对 5/9**（1 胜、6 平、2 负）。三道相同请求的结果翻转记录为重答波动。离线分层回执同目录 `request-strata.json` 的 SHA-256 为 `a7edcbf2e1598b6c465ffbc48b6edd8540cae13c0c727f389ec1caaadf47a99b`。

复核扩至第 **61–76** 位用户，前 **14** 份回执绑定逐条一致。**15/16** 组三侧共同有效，**5** 组改变入模正文。追加事实 **7/15**，同批原召回 **9/15**，同题原生 MemOS OSS 归档 **7/15**。新增两题中，追加事实与原召回均答对，原生归档均答错。汇总 `ts-persona-facts-prefix-076.bne68qgk/verified.json` 的 SHA-256 为 `c79b81c8118cf0c1697d87790dc267e3c57e7800757b0117a90c5e22d71b783f`。

同一消融复核扩至第 **61–77** 位用户，前 **16** 份回执绑定逐条一致。**16/17** 组三侧共同有效，**5** 组改变入模正文。追加事实 **7/16**，同批原召回 **9/16**，同题原生 MemOS OSS 归档 **7/16**。第 **77** 题三侧均答错。汇总 `ts-persona-facts-prefix-077.6q44rk6u/verified.json` 的 SHA-256 为 `8420b524790a53c75066e3372cc5b64db8c47ce10481658cb64ffd809847c9de`。

同一消融复核扩至第 **61–78** 位用户，前 **17** 份回执绑定逐条一致。**17/18** 组三侧共同有效，**6** 组改变入模正文。追加事实 **8/17**，同批原召回 **10/17**，同题原生 MemOS OSS 归档 **7/17**。第 **78** 题候选增加事实后仍答对，原召回也答对，原生归档答错。汇总 `ts-persona-facts-prefix-078.9ecabqdm/verified.json` SHA-256 为 `a3743b8b708e6597ff6c4fb5ca2b9b34175088f177d4b7d2bddd5499c14d6df1`。

第 **61–80** 位用户已全部复判，前 **18** 份回执绑定逐条一致。**18/20** 组共同有效，**7** 组改变入模正文。追加事实 **8/18**，同批原召回 **10/18**（**−11.11** 个百分点，1 胜、14 平、3 负），同题原生 MemOS OSS 归档 **8/18**（3 胜、12 平、3 负）。两段相同配置的连续切片第 **41–80** 位用户合计 **38/40** 组有效，追加事实 **24/38**，同批原召回 **25/38**，同题原生归档 **21/38**。第 **61–80** 位复核 `ts-persona-facts-prefix-080.qzldhdwt/verified.json` 的 SHA-256 为 `a70a203d53d8221f912000c9c9bf82517a1bb628d45a99551282ee02474b688d`。

#### LoCoMo 原生竞品取证与评分预检

24 对冻结的 **1,307** 道公开开发题完成对照输入预检。两份完整历史的 **330** 条 Counterparts Conan 检索通过原始会话、写入模型、向量库和实际 Conan 查询摘要校验。既有 MemOS 检索覆盖 **1,307** 道题，缺少出站查询证明。两类对照按各自回执结算。离线预检 `ts-locomo-control-preflight.VNt5eulW/verified.json` SHA-256 为 `e4d53a8ba0976403fc9514600823aafb719be0e8a0dfc4600a0b3c5cbcce620a`。

`dcbc930` 可在候选交付归档完成前对 MemOS 前置检索指定完整历史分片。八份冻结开发历史按原顺序覆盖 **1,307** 题，首分片 **152** 题已启动原生取证。分片计划 `ts-locomo-sharded-memos.dIhDbbbv/verified-shards.json` SHA-256 为 `06bfba91518032879ae19584dbf07fafd41822de2fbca38207d92941043241f6`。Counterparts 恢复入口 `ts-locomo-counterparts-recovery.Exg5YBPJ` 使用冻结的 Omni 依赖及已核验的 TypeScript 归档读取器，候选归档完成后检查主批次回执再启动配对。取证和预检沿用冻结题单及原生提示，配对得分待结算。

首份冻结历史 `conv-26` 的 **152/152** 条原生 MemOS 检索通过离线复核，排除 **0** 条。复核覆盖原始历史、实际出站查询摘要、共享模型及存储收件。原件 `ts-locomo-sharded-memos.dIhDbbbv/history-00/retrieval/retrieval.json` SHA-256 为 `e0b9954163288148c9072d72f72f07dd2b1de10d7391a41803d7ccda501cc01f`，核验摘要 `history-00/native-reference-verified.json` 为 `fc2f217c5cace3c0c5e9a8f560fd572af5bc6c01f0a59c0407a83a61b913fd92`。独立 TypeScript 候选归档 `ts-locomo-archive-independent.xxmubcf0` 已启动，使用 `950d17e` 的内置 `qwen38-27b@2.0.1` 和原 1,307 题冻结序列。每份历史闭合后可用固定快照启动配对和复判。

在候选全量归档写到 **875/1,307** 题时，24 固定了已完成的 `conv-26`（152 题）和 `conv-43`（178 题）及其持久化证据。TypeScript 候选 `950d17e` 与原生 Counterparts Conan 的 **330/330** 对上下文重放通过，排除 **0** 对。复核按原冻结题序检查两臂交付摘要。在线配对已启动，两臂使用原生提示与判分重新作答。回执位于 `ts-locomo-counterparts-closed.zokb8dc1`，`preflight-verified.json` SHA-256 为 `6238e680159e68eb9680926390b847095a204c045719e0cc7986ceb453eef942`。判分覆盖待结算。


#### 复核 LoCoMo 全量 TypeScript 交付归档

TypeScript 内置 `qwen38-27b@2.0.1`（`950d17e`）完成冻结的八份公开开发历史、**1,307** 题候选归档。原评估包装器在离线收尾时仍使用 Python 数据库文件名，导致已落盘的归档被标记为失败。24 改用识别实际 SQLite 文件及外部正文的读取器，按原题序独立重建 **1,307/1,307** 份入模正文。每份正文与已记录的摘要一致，长度 **23,469–37,551 字符**，未发现检索超时、传输或授权排除项。此复核不含新增作答与判分。原生 Counterparts Conan 和 MemOS OSS 的配对继续基于各自通过复核的收件。

`ts-locomo-archive-independent.xxmubcf0/archive/locomo.json` 的 SHA-256 为 `43d42bbbb93b7d6ec927e5a4c3aced001a41599095bccd92361e706128e9c630`。恢复复核 `ts-locomo-full-delivery-audit.ZtR9C21y/verified.json` 的 SHA-256 为 `db8be1abfe54f9588b736bc0ad27c38cd2e6e25f650ef3d57405b1dc31a7c1dc`。


#### 分阶段 MemOS OSS 收件的独立复核

24 上，LoCoMo 冻结历史 `conv-26` 已复核 **152/152** 对检索交付。在原生评分进行中固定首批写出的 **43** 对，逐轮核对了 **75** 份答题收件。**34** 对有效，TypeScript 内置 `qwen38-27b@2.0.1`（`950d17e`）与同环境原生 MemOS OSS 均为 **27/34**，逐题 **4 胜、26 平、4 负**。排除的 9 对涉及答题输出达到上限后无文本，或传输超时。同一历史的评分继续进行。

`audit_dialogue_retrieval.py` 可独立验证前置检索并绑定原始评分使用的候选历史快照。用实际收件重放得到相同分数及逐题胜负。复核 `ts-locomo-prefetched-retrieval-cli.PbEmiZgO/frozen/verification.json` SHA-256 为 `04b4a479f75c4f3eaf2d88177ee2ffdc37ff43190f3d89cef561e3ae6894f195`。复核未重新调用模型或裁判。


候选归档继续追加其他历史后，同一评分快照仍可回到原始 LoCoMo 交付做证据归因。新版入口逐项校验原候选快照的摘要、实际装配、冻结整份历史、原生检索及评分收件。真实回放复现 **34/34** 对有效成绩以及 MemOS 的 **34/34** 条出站查询。候选完整交付 **41/44** 条标注原话。原生 MemOS OSS 独胜 **4** 题，其中 **3** 题在候选侧已有全部标注原话。候选答错的 **7** 题中有 **5** 题已经交付全部标注原话。下一步在其他已核验历史比较上下文组织和证据使用，继续保留冻结的原生问答提示。

三道题的候选交付中存在未覆盖原话，且原归档缺少组装候选轨迹。新版输出将其候选名次及落选原因记为未知。回执 `ts-locomo-native-snapshot-attribution.rbX5OfAs/attribution.json` SHA-256 为 `d6e9323c3a3c3916bfc26be5d97f381f01ea8b77962d162a0e9cc84e2ec81e44`。

#### 复核进行中的两项原生评分

24 对仍在运行的两个冻结 LoCoMo 公开开发批次分别截取已落盘的原生回执。候选均为 TypeScript `qwen38-27b@2.0.1`（`950d17e`）。复核根据冻结历史恢复候选和竞品的实际入模正文，逐题核对两臂请求、网关回执和官方计分。两项分数各使用本批共同有效分母。

| 原生竞品 | 已评分 / 计划 | 共同有效 | 无效 | TypeScript | 原生竞品 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MemOS OSS（项目主对照） | 103 / 152 | 82 | 21 | 72/82（87.80%） | 68/82（82.93%） | +4.88 | 9 / 68 / 5 |
| Counterparts Conan | 197 / 330 | 191 | 6 | 171/191（89.53%） | 163/191（85.34%） | +4.19 | 16 / 167 / 8 |

两项分别核对 **184** 和 **389** 份答题收件。按所有已评分题计算，保留无效配对中单侧已知成绩后，候选净差可落在 **0 至 +23.30**、**+2.03 至 +5.58** 个百分点。这个范围覆盖已评分题中未知判分可能造成的变化。评分沿用各自冻结的题序继续执行。

`ts-locomo-paired-checkpoint-late.3Ujezdkj` 保存两份原始回执快照及复核脚本。`memos-verified.json` SHA-256 为 `e5aed6f171d83ea8d8d9297c78eb8fe94f62159014faccf0a47b7fa6cd4a47bc`，`counterparts-verified.json` 为 `e1c8ab9683990d0a187dc03ec1ce691067faf78229beb69873123953e6cd6859`。上一轮阶段回执见 `ts-locomo-paired-checkpoint-expanded.Jjvgvnxm`。

下一次离线复核确认上表的 **103** 和 **197** 条原始记录逐条保留，分别扩到 **123** 和 **212** 对。两项分别核对 **224** 和 **418** 份答题收件。

| 原生竞品 | 已评分 / 计划 | 共同有效 | 无效 | TypeScript | 原生竞品 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MemOS OSS（项目主对照） | 123 / 152 | 101 | 22 | 89/101（88.12%） | 83/101（82.18%） | +5.94 | 12 / 83 / 6 |
| Counterparts Conan | 212 / 330 | 205 | 7 | 183/205（89.27%） | 173/205（84.39%） | +4.88 | 19 / 177 / 9 |

按已评分题保留单侧已知成绩后，候选净差的可能范围分别为 **+1.63 至 +21.95**、**+2.83 至 +6.60** 个百分点。MemOS OSS 的八段原生检索共 **1,307/1,307** 条已落盘，八个检索文件的摘要与 `ts-locomo-sharded-memos.dIhDbbbv/queue-status.json` 一致。表中的 MemOS OSS 评分来自首段历史 `conv-26`，两项评分继续沿冻结题序运行。

复核目录为 `ts-locomo-paired-checkpoint-next.eT5FAko5`。`memos-verified.json` SHA-256 为 `e4a1c9ade2ea13344ddd161e1782cdd49e7fc17fd872f5f00bb2d6fd7fbfa6b6`，`counterparts-verified.json` 为 `0e5ea70a53575989bcf511279fde402242b2d1f79ae2f63e1ff0d2aa2357065c`。

扩展前缀复核确认，前次 **123** 和 **212** 对原始数据逐题保留。本次按同一题序扩展到 **132** 和 **220** 对，分别核对 **240** 和 **434** 份实际答题收件。

| 原生竞品 | 已评分 / 计划 | 共同有效 | 无效 | TypeScript | 原生竞品 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MemOS OSS（项目主对照） | 132 / 152 | 108 | 24 | 96/108（88.89%） | 89/108（82.41%） | +6.48 | 13 / 89 / 6 |
| Counterparts Conan | 220 / 330 | 213 | 7 | 190/213（89.20%） | 180/213（84.51%） | +4.69 | 19 / 185 / 9 |

保留已评分题中的单侧已知成绩，候选净差的可能范围分别为 **+1.52 至 +21.97**、**+2.73 至 +6.36** 个百分点。两项仍在评分。`ts-locomo-paired-checkpoint-extended.qfyEaNIh/memos-verified.json` 的 SHA-256 为 `af3889e7e94304f9523787d7ed04fe06e68531805fe71ab0753edf9155c2f39b`，同目录 `counterparts-verified.json` 为 `a546361344ec7d12a4522ded437b535026e317359c87a2406062465b714aa686`。

下一次独立复核保留此前 **132** 和 **220** 条原始记录，并分别核对扩展后 **244** 和 **442** 份实际答题收件。两项沿各自冻结题序继续评分。

| 原生竞品 | 已评分 / 计划 | 共同有效 | 无效 | TypeScript | 原生竞品 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MemOS OSS（项目主对照） | 134 / 152 | 110 | 24 | 98/110（89.09%） | 91/110（82.73%） | +6.36 | 13 / 91 / 6 |
| Counterparts Conan | 224 / 330 | 217 | 7 | 194/217（89.40%） | 184/217（84.79%） | +4.61 | 19 / 189 / 9 |

复核目录 `ts-locomo-paired-checkpoint-expanded-late.cHQUYmTz` 中，`memos-verified.json` 的 SHA-256 为 `dd16283d0fb7f40ecafed6f55be42b5d4f4175c2863ba1a5071ba0d631240c08`，`counterparts-verified.json` 为 `5babe24625181953de8f6bcc521c1a9e3ae4c98f6e28b683e89142fa08c147db`。

首段历史 `conv-26` 已全部结算，Counterparts Conan 同时复核到 **242/330** 题。上轮 **134** 和 **224** 条原始记录逐条相同，本轮分别核对 **277** 和 **478** 份作答收件。

| 原生竞品 | 已评分 / 计划 | 共同有效 | 无效 | TypeScript | 原生竞品 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MemOS OSS（项目主对照） | 152 / 152 | 125 | 27 | 110/125（88.00%） | 104/125（83.20%） | +4.80 | 13 / 105 / 7 |
| Counterparts Conan | 242 / 330 | 234 | 8 | 205/234（87.61%） | 195/234（83.33%） | +4.27 | 20 / 204 / 10 |

复核目录 `ts-locomo-paired-first-history-complete.KQKAU8J8` 中，`memos-verified.json` SHA-256 为 `566b9e976ce35c5e1238b4b9ba5e5c33ceb1dc6c32ec1c2666ebd27a63ceadf0`，`counterparts-verified.json` 为 `d6f47d327f0e918900baa9ee95215e438f71702f7cae0999916c83bfc61f07b0`。MemOS OSS 评分已推进至第二段，Counterparts Conan 沿原题序继续评分。

第二份 MemOS OSS 历史 `conv-43` 独立复判了首 **12/178** 题。Counterparts Conan 扩至 **258/330** 题，前 **242** 条原始记录逐条一致。分别核对 **24** 和 **509** 份实际答题收件。

| 原生竞品 | 已评分 / 计划 | 共同有效 | 无效 | TypeScript | 原生竞品 | 差值（百分点） | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MemOS OSS（第二份历史） | 12 / 178 | 12 | 0 | 12/12（100.00%） | 10/12（83.33%） | +16.67 | 2 / 10 / 0 |
| Counterparts Conan | 258 / 330 | 249 | 9 | 216/249（86.75%） | 206/249（82.73%） | +4.02 | 21 / 217 / 11 |

MemOS OSS 复核 `ts-locomo-memos-second-history-audit.pQla5K7f/memos-verified.json` 的 SHA-256 为 `d768375457f071ca181db158c0800eca9d9170e033fd30c83e39cc576495f8f9`。Counterparts Conan 复核 `ts-locomo-conan-contiguous-audit.gDsm2mH7/counterparts-verified.json` 为 `34ca4444c286f1010537d37716b611c7caf101e165c2a3da0aa0bcf29c081891`。

第二份 MemOS OSS 历史 `conv-43` 复判至 **19/178** 题，前 **12** 对原始回执保持逐字相同，双方 **38** 份实际作答收件均已核验。**19/19** 对共同有效，TypeScript **18/19（94.74%）**，同批原生 MemOS OSS **16/19（84.21%）**，差 **+10.53** 个百分点（3 胜、15 平、1 负）。复核 `ts-locomo-memos-second-history-expanded.W3uFIMpT/memos-verified.json` 的 SHA-256 为 `99d42532004b82980c6ec7826e2dea6551efbbb25a9e61dbab739321844363fb`。

同一份 `conv-43` 历史继续复判至 **24/178** 题，前 **19** 对原始回执保持逐条一致，核验 **47** 份原生作答收件。**23** 对共同有效，TypeScript **22/23（95.65%）**，同批原生 MemOS OSS **18/23（78.26%）**，相差 **+17.39** 个百分点（5 胜、17 平、1 负）。另 1 题因 MemOS OSS 作答到达长度上限且未返回答案而无效。复核 `ts-locomo-memos-second-history-expanded.vcMn9eCV/memos-verified.json` 的 SHA-256 为 `3067c7a9bd266fd2736ce75eaac9fdabf7159ebac1e95fb2b5e72aa25bc1e0df`。

第二份 MemOS OSS 历史 `conv-43` 已复判 **32/178** 题，前 **24** 对原始回执逐条一致，累计核验 **62** 份原生作答收件。**30** 对共同有效，TypeScript **28/30（93.33%）**，同批原生 MemOS OSS **24/30（80.00%）**，差 **+13.33** 个百分点（6 胜、22 平、2 负）。另 2 对因原生 MemOS OSS 达到作答上限且未返回答案而无效。独立复核 `ts-locomo-memos-second-history-expanded.mjErPT4U/memos-verified.json` 的 SHA-256 为 `5d0e8f29aa02be2a09427dc3280764e486856bc1bcbafdcd8d10471a96126b48`。

同一份 MemOS OSS 历史 `conv-43` 已复判 **126/178** 题，前 **32** 对原始回执逐条一致，累计核验 **236** 份原生作答收件。**112** 对共同有效，TypeScript `950d17e` **97/112（86.61%）**，同批原生 MemOS OSS **86/112（76.79%）**，相差 **+9.82** 个百分点（16 胜、91 平、5 负）。**14** 对因长度达上限且作答为空而无效，其中有 **2** 对的两臂都为空。复核 `ts-locomo-memos-second-history-next.LhI1YUrg/memos-verified.json` 的 SHA-256 为 `ed06b55599742047eabf72a0544993fbc9c72a16e9efc912a2ea926adac901bb`，同目录 `prefix-check.json` 为 `ce1ab825f57e8d2a48e7f811824fb3c863a18297465bef54fc6994004f35dca5`。

MemOS OSS 第二份历史 `conv-43` 独立复判扩展至 **129/178**，前 **126** 对原始记录逐条一致，累计核验 **242** 份作答收件。**115** 对共同有效，TypeScript **99/115（86.09%）**，原生 MemOS OSS **89/115（77.39%）**，差 **+8.70** 个百分点（16 胜、93 平、6 负）。另 **14** 对因达到作答上限且为空而无效。回执 `ts-locomo-memos-second-history-extended-audit.ttd7848g/memos-verified.json` 的 SHA-256 为 `9782f44898ca30a80d9c6baa1044f8d29e85318a8c0d25ee1b302d1d0ab816ac`，对应 `prefix-check.json` 为 `32cb4c6422a43854e1654869a487b99e4e2c3f68de599cadac165d60a316753d`。

MemOS OSS 第二份历史 `conv-43` 已复判 **132/178** 题，前 **129** 对原始记录逐条一致。新增三对共同有效且逐题持平。累计核验 **248** 份原生作答收件，**118** 对共同有效，TypeScript **100/118（84.75%）**，原生 MemOS OSS **90/118（76.27%）**，差 **+8.47** 个百分点（16 胜、96 平、6 负）。独立回执 `ts-locomo-memos-second-history-after129.8qs8hh1b/memos-verified.json` 的 SHA-256 为 `cf7fd6e19a54e08438e61b737d35d51ae500216c12e94b553ed50bc9ac13319d`，同目录 `prefix-check.json` 为 `9d8cef7de31c8913d6b9a7fbb0fc88b6a49541b266fdd77214f8efb96784e670`。

MemOS OSS 第二份历史 `conv-43` 的独立复判扩展至 **137/178** 题，前 **132** 对原始记录逐条一致。新复判五对均有效，候选独胜 **1** 对。累计核验 **258** 份作答收件，**123** 对共同有效，TypeScript **104/123（84.55%）**，原生 MemOS OSS **93/123（75.61%）**，按未舍入分数相差 **+8.94** 个百分点（17 胜、100 平、6 负）。回执 `ts-locomo-memos-second-history-after132.pf668vqk/memos-verified.json` 的 SHA-256 为 `05c9134fa043b175dfbc49c76314c3b7222a4cb8fd5a48910926e3b527b834c6`，同目录 `prefix-check.json` 为 `62dfadf308fc7bcc992a43a7747397c902fb945cc07661f08778da4b0d4c60f0`。

MemOS OSS 第二份历史 `conv-43` 独立复判扩展至 **140/178** 题，前 **137** 对原始记录逐条一致，新增三对有效且逐题持平。累计核验 **264** 份作答收件，**126** 对共同有效，TypeScript **107/126（84.92%）**，原生 MemOS OSS **96/126（76.19%）**，差 **+8.73** 个百分点（17 胜、103 平、6 负）。复核 `ts-locomo-memos-second-history-after137.jr1okff0/memos-verified.json` 为 `eddddfd93b2af1c2b2846ff2adbfc9611c825ef08f3325a39a1183669f980a37`，同目录 `prefix-check.json` 为 `78e131eeab0087971b3a01831b9783fe301033e7570292be393d4e56cae44621`。

MemOS OSS 第二份历史独立复判至 **141/178** 题。前 **140** 对原始记录逐条一致，新增一对两臂均答对。累计核验 **266** 份作答收件，**127** 对共同有效，TypeScript **108/127（85.04%）**，原生 MemOS OSS **97/127（76.38%）**，差 **+8.66** 个百分点（17 胜、104 平、6 负）。复核 `ts-locomo-memos-second-history-after140.w8_nj8zy/memos-verified.json` 的 SHA-256 为 `49a49a101775e003f6f09a3ea07334991d2476100735277735cd7bdef07ff426`，前缀核对 `prefix-check.json` 为 `75987d55d521590c9720a389c3962a721c930456c7f21278ea19a2f751ece40d`。

MemOS OSS 第二份历史独立复判至 **146/178** 题，前 **141** 对原始记录逐条一致。新增三对有效，双方均答对。另两对分别是原生对照以 `EmptyLengthLimitError` 中止作答、候选判分阶段报 `ValueError`，保留在计划分母。累计核验 **275** 份作答收件，**130** 对共同有效，TypeScript **111/130（85.38%）**，原生 MemOS OSS **100/130（76.92%）**，差 **+8.46** 个百分点（17 胜、107 平、6 负）。复核 `ts-locomo-memos-second-history-after141.zr62hgta/memos-verified.json` SHA-256 为 `b749fea0aee91e7fc23e41062bb8a1eb524bba5ba85d964958255a930f70966c`，同目录 `prefix-check.json` 为 `cf2943e84ad661393e78c4ae92d1af6b30cc5173f5b42dbdab21c7e0131ee112`。

MemOS OSS 第二份历史独立复判至 **150/178** 题，前 **146** 对原始记录逐条一致。新增四对有效，双方均答对。累计核验 **283** 份作答收件，**134** 对共同有效，TypeScript **115/134（85.82%）**，原生 MemOS OSS **104/134（77.61%）**，差 **+8.21** 个百分点（17 胜、111 平、6 负）。复核 `ts-locomo-memos-second-history-after146.zcwg96om/memos-verified.json` 的 SHA-256 为 `58970262e6e6e6f871dd1212009f61e9013a32a02c26e31f7a73be2afd90a354`，同目录 `prefix-check.json` 为 `4a46824ca2aec80cff63530ab163843758338090bdeae1866b0028a04e2f5c80`。

MemOS OSS 第二份历史独立复判至 **153/178** 题，前 **150** 对原始记录逐条一致。新增三对有效，双方均答对。累计核验 **289** 份作答收件，**137** 对共同有效，TypeScript **118/137（86.13%）**，原生 MemOS OSS **107/137（78.10%）**，差 **+8.03** 个百分点（17 胜、114 平、6 负）。复核 `ts-locomo-memos-second-history-after150.dtgvf2ho/memos-verified.json` SHA-256 为 `887690ff0bf0c091f3b43d3cbca27d55f2a1b1a798a02edbd57530189f0d9ced`，同目录 `prefix-check.json` 为 `ee68fde4bce68c267323887e0f475db13c183d52f3f56217360d49e2780e48c1`。

MemOS OSS 第二份历史独立复判至 **156/178** 题，前 **153** 对原始记录逐条一致。新增三对有效，其中候选独胜一题，另两题双方均答对。累计核验 **295** 份作答收件，**140** 对共同有效，TypeScript **121/140（86.43%）**，原生 MemOS OSS **109/140（77.86%）**，差 **+8.57** 个百分点（18 胜、116 平、6 负）。复核 `ts-locomo-memos-second-history-after153.lbsb0hpu/memos-verified.json` 的 SHA-256 为 `9126da430be81fbeac47d79382553f53d56f85e4c9943e00a740dba5d5cd4c35`，同目录 `prefix-check.json` 为 `f59943bb7819663dbf1a0af9c9a7bbbf8fb0e4a71fb3c8124beb7a6ff7709705`。

联合复核前两份冻结开发历史 `conv-26` 与 `conv-43`，逐份核对候选归档、原生检索、角色参数与模型准入，确认两段题目互斥且共用同一评分协议。已尝试评分 **308/330** 题，**265** 对共同有效，TypeScript **231/265（87.17%）**，同批原生 MemOS OSS **213/265（80.38%）**，差 **+6.79** 个百分点（31 胜、221 平、13 负）。以各臂原始判分保留已知单侧结果后，已尝试的 **308** 题净差界限为 **+1.95 至 +17.53** 个百分点，计入尚未评分的 **22** 题为 **−4.85 至 +23.03** 个百分点。这些是缺失结果取上下界的情形范围。本轮零模型调用。联合复核 `ts-locomo-memos-two-history-joint-bounds.yyxv1li0/verified.json` 的 SHA-256 为 `854b0e65adb5dd66c2fa2430f17d84bc0f2f38155fe1f03e5b186e7e6b91f131`。

第二份历史复判至 **158/178** 题，前 **156** 对原始记录逐条一致，新增两对均答对。**142** 对共同有效，TypeScript **123/142（86.62%）**，原生 MemOS OSS **111/142（78.17%）**，差 **+8.45** 个百分点（18 胜、118 平、6 负）。两份历史联合复算 **310/330** 题，**267** 对有效，**233/267 对 215/267**，相差 **+6.74** 个百分点。在已尝试题内保留单侧已知判分，净差范围为 **+1.94 至 +17.42** 个百分点，计入剩余 **20** 题为 **−4.24 至 +22.42** 个百分点。第二份复核 `ts-locomo-memos-second-history-after156.165men8r/memos-verified.json` SHA-256 为 `57afb2c500e3d8b26ec5760e34c95c9f0a89a3d8843121407c604ff4dff31748`，联合复核 `ts-locomo-memos-two-history-joint-bounds.ea3k3f0i/verified.json` 为 `cb9709aa1b782adc8bb840cdfb065c64dca77d64aab606725147b29fe54e65f1`。

第二份历史复判至 **161/178** 题，原 **158** 份记录逐条一致，新增三对由两臂全部答对。**145** 对共同有效，TypeScript **126/145（86.90%）**，同批原生 MemOS OSS **114/145（78.62%）**，差 **+8.28** 个百分点（18 胜、121 平、6 负）。两份历史联合复算 **313/330** 题，**270** 对有效，**236/270 对 218/270**，差 **+6.67** 个百分点（31 胜、226 平、13 负）。在已尝试题内保留单侧已知判分，净差范围为 **+1.92 至 +17.25** 个百分点，计入剩余 **17** 题的范围为 **−3.33 至 +21.52** 个百分点。第二份复核 `ts-locomo-memos-second-history-after158.q0_a09x1/memos-verified.json` SHA-256 为 `355826c39f0479b7a045c78757be7e4408c9dc6ee31d52bfc51f2bb9b348e8ec`，联合复核 `ts-locomo-memos-two-history-joint-bounds.oxl5mkfg/verified.json` 为 `d156aa6293861dbc3a29d362e33690fc8a0be0a0717f7edd652f5c36416915c1`。

第二份历史复判至 **164/178** 题，前 **161** 份记录逐条一致，新增三对为 **1 胜、2 负**。**148** 对共同有效，TypeScript **127/148**，同批原生 MemOS OSS **116/148**，差 **+7.43** 个百分点（19 胜、121 平、8 负）。两份历史联合复算 **316/330** 题，**273** 对有效，双方 **237/273 对 220/273**（**+6.23** 个百分点，32 胜、226 平、15 负）。按单侧已知判分，已尝试题的净差范围为 **+1.58 至 +16.77** 个百分点，计入剩余 **14** 题为 **−2.73 至 +20.30** 个百分点。第二份复核 `ts-locomo-memos-second-history-after161.tvk62vky/memos-verified.json` SHA-256 为 `6f191815170ad9bed356af354cc5d3a3f919a1ebb6cf97a9ffec29b7afd6d730`，联合复核 `ts-locomo-memos-two-history-joint-bounds.tnergcrn/verified.json` 为 `fef27f73107442c1fcd26148fb2a79154a9f4ed5288950bb6ba88f97adc51e8d`。

第二份历史复判至 **166/178** 题，前 **164** 份记录逐条一致，两道新增题为 **1 平、1 负**。**150** 对共同有效，TypeScript **128/150**，同批原生 MemOS OSS **118/150**，差 **+6.67** 个百分点（19 胜、122 平、9 负）。联合复算 **318/330** 题，**275** 对有效，双方 **238/275 对 222/275**（**+5.82** 个百分点，32 胜、227 平、16 负）。按单侧已知判分，已尝试题的净差界限为 **+1.26 至 +16.35** 个百分点，计入剩余 **12** 题为 **−2.42 至 +19.39** 个百分点。第二份复核 `ts-locomo-memos-second-history-after164.bk2ar4v1/memos-verified.json` 的 SHA-256 为 `9043d4e3102c44e3c7552ce19b589db7c7093a9e98f4bbdffd7f1cbcdde1b022`，联合复核 `ts-locomo-memos-two-history-joint-bounds.b4dsp8q8/verified.json` 为 `430b2e4c50b1f881838022e7672f9ec99e8dff36ebcea821f2646cdff2ee0de6`。

第二份历史复判至 **167/178** 题，前 **166** 份原始记录一致，新增一题候选答对且原生 MemOS OSS 答错。**151** 对有效，TypeScript **129/151**、原生 MemOS OSS **118/151**，差 **+7.28** 个百分点（20 胜、122 平、9 负）。两份历史联合复算 **319/330** 题，**276** 对有效，双方 **239/276 对 222/276**（**+6.16** 个百分点，33 胜、227 平、16 负）。保留已知单侧判分后，已尝试题净差界限为 **+1.57 至 +16.61** 个百分点，计入剩余 **11** 题为 **−1.82 至 +19.39** 个百分点。第二份复核 `ts-locomo-memos-second-history-after166.w1p1xw9n/memos-verified.json` 的 SHA-256 为 `ec6b927b0ac633df234e4fce3aa64673d18594cd2d7a01ecbb320490c6be43fa`，联合复核 `ts-locomo-memos-two-history-joint-bounds.rx6wrp0g/verified.json` 为 `b46378ec33268276e602522a5c3ef15e9200ad05c5b0f4a6eb15952b7765f71a`。

第二份历史复判至 **168/178**，前 **167** 份记录一致，第 **168** 题候选答错、原生 MemOS OSS 答对。**152** 对有效，双方 **129/152 对 119/152**（**+6.58** 个百分点，20 胜、122 平、10 负）。两份历史联合复算 **320/330**，**277** 对有效，双方 **239/277 对 223/277**（**+5.78** 个百分点，33 胜、227 平、17 负）。保留已知单侧判分，已尝试题净差范围 **+1.25 至 +16.25** 个百分点，计入剩余 **10** 题为 **−1.82 至 +18.79** 个百分点。第二份复核 `ts-locomo-memos-second-history-after167.n6ws15p4/memos-verified.json` SHA-256 为 `bead63c30418852a7deb003a2a7958a5c7b8b59249f59944c6ab2144e3886a8d`，联合复核 `ts-locomo-memos-two-history-joint-bounds.76_ycibm/verified.json` 为 `8e7a68822b8abe8136125d97929026a1854ab8b31e4d19a9793d433588c98de2`。

第二份历史复判至 **173/178** 题，前 **168** 份记录逐条一致。新增五题有四对共同有效，第二份历史双方 **132/156 对 121/156**（**+7.05** 个百分点，21 胜、125 平、10 负）。两份历史合计 **325/330** 题，**281** 对有效，双方 **242/281 对 225/281**（**+6.05** 个百分点，34 胜、230 平、17 负）。保留单侧判分，已尝试题净差范围 **+1.54 至 +16.62** 个百分点，计入尚未评分的 **5** 题为 **0 至 +17.88** 个百分点。第二份复核 `ts-locomo-memos-second-history-after168.vacifdau/memos-verified.json` SHA-256 为 `fe921a484d9366989efd2b630ec898ee4bd9e4cef7ab4515137bd937b1634026`，联合复核 `ts-locomo-memos-two-history-joint-bounds.fxtwc1l9/verified.json` 为 `77b79a0b70b7dbd525c75dcfe2b23748135c3f1c098c0f5dc135d13c3147269e`。

第二份历史复判至 **176/178** 题。前 **173** 份记录逐条一致，新增三对均有效。第二份历史双方 **134/159 对 123/159**（**+6.92** 个百分点，21 胜、128 平、10 负）。两份历史联合复判 **328/330** 题，**284** 对有效，双方 **244/284 对 227/284**（**+5.99** 个百分点，34 胜、233 平、17 负）。按已知单侧判分和剩余 **2** 题取上下界，完整 **330** 题仍领先 **+0.91 至 +16.97** 个百分点。第二份复核 `ts-locomo-memos-second-history-after173.yvhl26la/memos-verified.json` SHA-256 为 `f1e9d0e1a127083563e030166d481cd3cfe94c1b7c307080f374755aeab29284`，联合复核 `ts-locomo-memos-two-history-joint-bounds.9hknajnd/verified.json` 为 `f28ad95cb01500173f4fa2ee28c3eb7ae27be03745a58b9dfb2beb934f6ed883`。全量复判控制器在第 **178** 题落盘后发起独立复判。

第二份历史 **178/178** 题已完成独立复判。原 **176** 份记录逐条一致，最后两题都共同有效，一题双方答对，另一题双方答错。第二份历史 **161** 对有效，候选 **135/161**、原生 MemOS OSS **124/161**（**+6.83** 个百分点，21 胜、130 平、10 负）。前两份冻结开发历史全部 **330/330** 题已复判，**286** 对共同有效，候选 **245/286（85.66%）**、原生 MemOS OSS **228/286（79.72%）**，按未舍入分数相差 **+5.94** 个百分点（34 胜、235 平、17 负）。保留 **44** 道无效配对的单侧判分，完整题单净差界限为 **+1.52 至 +16.36** 个百分点。第二份复核 `ts-locomo-memos-second-history-complete.psvusea_/memos-verified.json` SHA-256 为 `75a8383de1ff4be3372c480d894f8e344da095c88012addaa69121dd4e1259fb`，联合复核 `ts-locomo-memos-two-history-joint-bounds.kkxn8gk0/verified.json` 为 `ceeb2954781ffd5ae9b7785a95b13d1e17c27e469a99418a9e98218ac2ce3e34`。原配对控制器已进入第三份历史。

第三份历史独立复判首 **7/123** 题。回放验证 **14** 份原生作答和双方 **30** 份有效模型响应。**6** 对共同有效，TypeScript `950d17e` 与同批原生 MemOS OSS 各 **5/6**（1 胜、4 平、1 负）。第七题的候选原生答案和裁判响应都已归档，官方解析器重放返回 `ValueError`，该对保留在计划分母，共同有效计数排除该对。复核 `ts-locomo-memos-third-history-prefix.UkyEUxjt/memos-verified.json` SHA-256 为 `abef97eabfc30bbe745d55edf69630bece7ce3aa3efe647b73d70baff31e9c48`，同目录 `memos-native.json` 为 `690c9c50a551a44d61a7921d77fd3ce4d2b6af37cfe81b20dc1c2db517fef7d4`。

第七题保留原答案，只重发 **1** 次原生裁判请求。请求摘要与第一次逐字一致，新增作答数为 **0**。两次裁判都用完 **512** token，均未返回官方解析器可识别的标签。补判再次独立复判，仍为 **6/7** 对有效。复核 `ts-locomo-memos-third-judge-replay.gNXNdWOw/verified.json` SHA-256 为 `70ef53430c994352f42439de159311093a9f06b11e82c60de9d106b00e1424be`。

前三份历史合计复判 **337/453** 题，**292** 对共同有效，TypeScript **250/292（85.62%）**，同批原生 MemOS OSS **233/292（79.79%）**，差 **+5.82** 个百分点（35 胜、239 平、18 负）。按已尝试题的单侧已知判分，净差界限为 **+1.19 至 +16.02** 个百分点。在归档的 **333** 份候选裁判响应和 **296** 份原生 MemOS OSS 裁判响应中，官方解析错误分别有 **4** 和 **1** 次，五次均达到 **512** token 上限。三份历史的合并、判分及裁判回执核验 `ts-locomo-memos-three-history-joint-bounds.z703fa6v/verified.json` SHA-256 为 `ce211c3cbbc6b1f79357d538985eddba013e71fde98e8991efc87ecc89115273`。

第三份历史已独立复判 **12/123** 题，前 **7** 行原始回执逐条一致。**9** 对共同有效，TypeScript **7/9**，同批原生 MemOS OSS **8/9**（1 胜、6 平、2 负）。新增两道无效题的原生 MemOS OSS 作答达到输出上限且正文为空。复判覆盖 **22** 份双侧作答交换及 **52** 份有效模型响应。复核 `ts-locomo-memos-third-history-after07.UhSw9m74/memos-verified.json` SHA-256 为 `2d7010925e8b917be22c82a03675f895237531cd54e4239d65ac8cb3d04ae00d`，原始快照为 `7c2953f7ebcb11af5f86c66d8c11552cde442b5727ac62fd43ab14922298734d`。前三份历史合计复判 **342/453** 题，**295** 对共同有效，**252/295（85.42%）对 236/295（80.00%）**，差 **+5.42** 个百分点（35 胜、241 平、19 负）。按已尝试题的单侧已知判分，净差界限为 **+0.88 至 +16.08** 个百分点。合并复核 `ts-locomo-memos-three-history-joint-bounds.abrnko87/verified.json` SHA-256 为 `09acdc2fd212ec82331950e0334c9dab02099044f4c11adfa5d9836955234612`。

第三份历史已独立复判 **26/123** 题，前 **12** 条原始回执逐条一致。**19** 对共同有效，TypeScript **15/19**、同批原生 MemOS OSS **14/19**（3 胜、14 平、2 负）。另七道无效题由原生 MemOS OSS 作答空输出六道和候选原生裁判解析失败一道构成。独立复判核对 **46** 份作答交换、**113** 份有效模型响应。回执 `ts-locomo-memos-third-history-after12.U9WO8fQP/memos-verified.json` SHA-256 为 `4d69ed1ae9eaea47e4f20b673f46111ceeb9c974cd435ba88b045dc0585c0edf`，原始快照为 `fc1cb1048e1203038d5475d28f2546358f414fed25402038504df9d9db1e1fdc`。前三份历史合计复判 **356/453** 题，**305** 对有效，候选 **260/305**、同批原生 MemOS OSS **242/305**（**+5.90** 个百分点，37 胜、249 平、19 负）。已尝试题的差值界限为 **+1.40 至 +17.13** 个百分点。合并回执 `ts-locomo-memos-three-history-joint-bounds.hop1il5h/verified.json` 为 `8cee9e2216ed83236ef3260f112672835d9d5fad56975c6da53163c2ff8d5ddd`。

第三份历史已独立复判 **34/123** 题，前 **26** 条原始回执逐条一致，新增 **8/8** 对有效。累计 **27** 对有效，TypeScript **22/27**，同批原生 MemOS OSS **20/27**（4 胜、21 平、2 负）。核对 **62** 份作答交换和 **148** 份有效模型响应。回执 `ts-locomo-memos-third-history-after26.QVCZ2R0x/memos-verified.json` SHA-256 为 `5035e0a876409ea49f1382c6874a32cb551e7cdd1969705713aad02abe984174`，原始快照为 `c72401ac3f4b6d4f96df4915a7196a5a3a335e5ccd89ab395de66958681baedf`。前三份历史合计 **364/453** 题复判，**313** 对有效，**267/313 对 248/313**，相差 **+6.07** 个百分点（38 胜、256 平、19 负）。按已尝试题的单侧已知判分，差值界限为 **+1.65 至 +17.03** 个百分点。合并回执 `ts-locomo-memos-three-history-joint-bounds._2411pf9/verified.json` 为 `73fbd15c068aba8a12b43d1bdcfb5e16bf070462e4b29b41942c6c88b3a4aa67`。

第三份历史复判至 **39/123** 题，前 **34** 份原始回执逐条一致，新 **5** 对均有效。该历史累计 **32** 对有效，TypeScript **26/32**，同批原生 MemOS OSS **23/32**（5 胜、25 平、2 负）。回执 `ts-locomo-memos-third-history-after34.ukP4ktc9/memos-verified.json` SHA-256 为 `86d38b6a92d8bf2cbb5d7b45e38764284ecb8a0cb56a1c72a291243e380beb02`，原始快照为 `7e3954641085277cd6bf48ab375e120bc6b9b42244d377656f3c6883bbaf39e5`。前三份历史合计 **369/453** 题复判、**318** 对有效，**271/318 对 251/318**（**+6.29** 个百分点，39 胜、260 平、19 负）。按已尝试题的单侧已知成绩界定，差值为 **+1.90 至 +17.07** 个百分点。联合复核 `ts-locomo-memos-three-history-joint-bounds.x6yhgv6g/verified.json` SHA-256 为 `6ce5d3fd4274098d89e491130574cfba87b9125358a538bf2c5c3f671ef129bf`。

第三份历史已独立复判 **46/123** 题，前 **39** 份原始回执逐条一致，新增 **7** 对均有效。该历史累计 **39** 对有效，TypeScript **32/39**、同批原生 MemOS OSS **30/39**（5 胜、31 平、3 负）。前三份历史合计复判 **376/453** 题，**325** 对共同有效，**277/325（85.23%）对 258/325（79.38%）**，差 **+5.85** 个百分点（39 胜、266 平、20 负）。计入已尝试题的单侧已知成绩，净差界限为 **+1.60 至 +16.49** 个百分点。第三份历史复判和合并均零新增模型调用。

第三份历史 `ts-locomo-memos-third-history-after39.Dg4b1ISz/memos-verified.json` 的 SHA-256 为 `6494cf57730f4c2ef9b154f1645c6352566fd95978fdc23498b0407a22b01f62`，同目录 `memos-native.json` 为 `183dcb2b0d115f736cd144e0e643db15a2daab55fcdac0522ee295f2db99ccd7`。联合复核 `ts-locomo-memos-three-history-joint-bounds.c95bzdta/verified.json` 的 SHA-256 为 `f91c820162fed2d236c7e3d4a7c1cd843de8723494b5e71009c8278ebd5d3369`。

第三份历史随后独立复判至 **58/123** 题。前 **46** 份原始回执逐条一致，新增 **12** 题中有 **9** 对共同有效。该历史累计 **48** 对共同有效，TypeScript **40/48**、同批原生 MemOS OSS **36/48**（7 胜、38 平、3 负）。前三份历史累计复判 **388/453** 题，**334** 对共同有效，**285/334（85.33%）对 264/334（79.04%）**，差 **+6.29** 个百分点（41 胜、273 平、20 负）。计入已尝试题的单侧已知成绩，净差界限为 **+1.80 至 +17.01** 个百分点。仍有 **65** 题待评分，独立复判与合并均零新增模型调用。

第三份历史 `ts-locomo-memos-third-history-after46.fI1IfjKI/memos-verified.json` 的 SHA-256 为 `4590811fcea9b81623a10bb081dcaf5e6ce5c03fd9d318c9df1e3f226ba06002`，同目录 `memos-native.json` 为 `63a7c41805c8423e5ebd9666bf63770bdadc2432455eef83f54345aafe46b514`。联合复核 `ts-locomo-memos-three-history-joint-bounds.l04n60i2/verified.json` 的 SHA-256 为 `849269e60bf96795802a02924ad16b168e2af5a7ddde26a66ff00071dc8bc693`。

第三份历史独立复判至 **65/123** 题，前 **58** 份回执逐条一致，新增 **7** 题中有 **4** 对共同有效。该历史累计 **52** 对有效，TypeScript **44/52**、同批原生 MemOS OSS **40/52**（7 胜、42 平、3 负）。前三份冻结历史累计复判 **395/453** 题，**338** 对有效，**289/338（85.50%）对 268/338（79.29%）**，差 **+6.21** 个百分点（41 胜、277 平、20 负）。计入已尝试题的单侧已知判分，净差界限为 **+1.52 至 +17.47** 个百分点。复判与合并均零新增模型调用。

第三份历史 `ts-locomo-memos-third-history-after58.ukhxsz79/memos-verified.json` 的 SHA-256 为 `96bbaf77a02fc6496425e479d01cd23bb42b397d758784340b6fcf66c751d6bd`，同目录 `memos-native.json` 为 `995a0a2dd10cc7c19c3db919966906d544990ba1e7aab2c41be2527c73431010`。联合复核 `ts-locomo-memos-three-history-joint-bounds.5ss9unk9/verified.json` 的 SHA-256 为 `5e2f10003fe75bb400649339da6ebdb1f67dff4331fefbf338caf67c57345d63`。

第三份历史独立复判至 **71/123** 题，前 **65** 份原始回执逐条一致。**55** 对共同有效，TypeScript **47/55**、同批原生 MemOS OSS **42/55**（8 胜、44 平、3 负）。前三份冻结历史累计复判 **401/453** 题，**341** 对共同有效，TypeScript **292/341（85.63%）**、原生 MemOS OSS **270/341（79.18%）**（**+6.45** 个百分点，42 胜、279 平、20 负）。计入已尝试题的单侧判分，净差界限为 **+1.50 至 +17.96** 个百分点。回执 `ts-locomo-memos-third-history-after65.v6nQhYgK/memos-verified.json` 的 SHA-256 为 `451329dc2f74d186ef5f27417046108abac32c80a51134dadaa7170926ec0fcd`，原始快照为 `7b540a18f617314e96726a6f46b22632974fe347c66a236855e9eb0d60a27c85`，合并复算 `ts-locomo-memos-three-history-after65-joint.8bpr7mno/verified.json` 为 `29f885c9eb982f479b2ba43dd2246fe17eace0601c04958f74c5b673e56c62c1`。复判与合并均无新增模型调用。

第三份历史独立复判至 **80/123** 题，前 **71** 条原始回执逐条一致。**62** 对共同有效、**18** 对无效，TypeScript **54/62（87.10%）**、同批原生 MemOS OSS **48/62（77.42%）**（**+9.68** 个百分点，9 胜、50 平、3 负）。前三份冻结历史累计复判 **410/453** 题，**348** 对共同有效、**62** 对无效，TypeScript **299/348（85.92%）**、原生 MemOS OSS **276/348（79.31%）**（**+6.61** 个百分点，43 胜、285 平、20 负）。计入已尝试题的单侧判分，净差界限为 **+1.71 至 +18.29** 个百分点。复核目录 `ts-locomo-memos-third-history-milestone80.6Fh94Ejg` 中，`memos-verified.json` 的 SHA-256 为 `3a8392ecfe3227a4eee2dde3319e7bc41a495025121d5338105b7811466be1a0`，原始快照为 `81e020b8017fe73a933a813dd32e4441bda7a13501574d49b548ec6edd36648e`。合并复算 `ts-locomo-memos-three-history-joint-bounds.97m6eb9b/verified.json` 为 `eec403dfdb86be60c3de76f51f656c6fb4469104ca8686bb1134a20aeda337c9`。复判与合并均无新增模型调用。

第三份历史的原生 MemOS OSS 检索 **123/123** 条均已归档。控制器 `ts-locomo-third-native-standard-watch.k3hQhSd2` 已接续原评分进程，在首个达到 **100** 题的冻结前缀及完整 **123** 题回执收齐后独立复判。复判逐题核对前次原始行及出站查询，并合并复算前三份历史的共同有效分母、逐题胜负和缺失界限。完整结算核对原评分进程的终态回执摘要。计划 `plan.json` SHA-256 为 `2f023707d7adf46a5535617302dee82d65daacabf9f3ac511a0933e3ab4fe45b`，接续沿用原题序与原始作答归档，零新增模型调用。

第三份历史 `conv-44` 已独立复判 **94/123** 题，前 **80** 份原始回执逐条一致，新增 **14** 题中 **10** 对共同有效。累计 **72** 对有效、**22** 对无效，TypeScript **62/72（86.11%）**、同期原生 MemOS OSS **54/72（75.00%）**（**+11.11** 个百分点，11 胜、58 平、3 负）。前三份冻结历史累计复判 **424/453** 题，**358** 对有效，双方 **307/358（85.75%）对 282/358（78.77%）**（**+6.98** 个百分点，45 胜、293 平、20 负）。保留已尝试题的单侧判分，净差界限为 **+1.65 至 +19.10** 个百分点。计入尚未评分的 **29** 题为 **−4.86 至 +24.28** 个百分点。

复判目录 `ts-locomo-third-native-interim94.4ukrh8bc` 的 `memos-verified.json` SHA-256 为 `d1a5036bb03c64b55ffc28f63c9c541040da5accbfdc1036ec56b0589527de97`，原始快照 `memos-native.json` 为 `dedd999dbd758b628064b4bc1d9e1fac714b6cd0c04cbe719798e1561cceff81`。合并复算 `ts-locomo-memos-three-history-joint-bounds.iuj9zllb/verified.json` 为 `84a3ff6c70c9969f41530177c94e9be46c452b93a0606aef89a88587a39cd1c8`。复判与合并无新增模型调用。

第三份历史在 **100** 题复判门槛触发时已收齐 **102/123** 题。前 **94** 份原始回执逐条一致，新增 **8/8** 对有效且双方均答对。累计 **80** 对有效，TypeScript **70/80（87.50%）**、同批原生 MemOS OSS **62/80（77.50%）**（**+10.00** 个百分点，11 胜、66 平、3 负）。前三份冻结历史累计复判 **432/453** 题，**366** 对有效，TypeScript **315/366（86.07%）**、同批原生 MemOS OSS **290/366（79.23%）**。按未舍入分数差 **+6.83** 个百分点（45 胜、301 平、20 负）。

目录 `ts-locomo-third-native-milestone102.k0g0mynt` 的 `memos-verified.json` SHA-256 为 `2ff12f617687d5324c709b21d4e6de52871f7e877203c4594d7292c514b13e76`，同目录的 `memos-native.json` 为 `b92e8258cf7681962e317168a5ac17cf1ac1c33aca091f1b3836beb46ec356a5`。三段合并复算 `ts-locomo-memos-three-history-joint-bounds.n1kynxl6/verified.json` 为 `e8c6b85bea87e458315c57ba32ac54ec13f83efda1baa9914e62929d97e51ba4`。两份复核均为零新增模型调用。

第三份历史 **123/123** 题已独立复判，前 **102** 条原始回执与前缀快照逐条一致。新增 **21** 题中 **18** 对共同有效，整段 **98** 对有效、**25** 对无效。TypeScript **86/98（87.76%）**，同批原生 MemOS OSS **77/98（78.57%）**，按未舍入分数相差 **+9.18** 个百分点（13 胜、81 平、4 负）。

前三份历史 **453/453** 题均已复判，**384** 对有效、**69** 对无效。TypeScript **331/384（86.20%）**，同批原生 MemOS OSS **305/384（79.43%）**（**+6.77** 个百分点，47 胜、316 平、21 负）。计入无效对的已知单侧判分后，完整 **453** 题的净差在 **+1.77 至 +18.76** 个百分点。复判和合并均为零新增模型调用。原评分队列已推进至第四份冻结历史。

第三份历史目录 `ts-locomo-third-native-milestone123.lkagtj1j` 的 `memos-verified.json` SHA-256 为 `48446cf0e11d0d045b5cd7e98899b90e9719869dfff5d6e0dd1639ad695999d5`，同目录的 `memos-native.json` 为 `e06f02b35567a48b6d2665893e8dd17b149409f8db90344f9002b24b2d79fe29`。前三段合并复算 `ts-locomo-memos-three-history-joint-bounds.7p1u4ppa/verified.json` 为 `676b3cfa36c8529f12bc68cd5d2ea76be8e55965abb6f9737933e9355c2b9296`，终态控制器 `ts-locomo-third-native-standard-watch.k3hQhSd2/verified.json` 为 `20055dc88e7008a56233f8bdb62251761fb8a56f3f5343281b1bd96da4631903`。

LoCoMo 第四份公开开发历史 `conv-48` 的首 **20/191** 题已独立复判，**18** 对共同有效。TypeScript **14/18（77.78%）**，同批原生 MemOS OSS **13/18（72.22%）**（**+5.56** 个百分点，4 胜、11 平、3 负）。两道无效题的原生 MemOS OSS 作答触及输出上限，正文为空。前四份历史累计复判 **473/644** 题，共同有效 **402** 对，TypeScript **345/402（85.82%）**，原生 MemOS OSS **318/402（79.10%）**（**+6.72** 个百分点，51 胜、327 平、24 负）。将已尝试题的已知单侧判分纳入后，净差界限为 **+1.69 至 +18.39** 个百分点。

复判核对第 **4** 份历史的 **191** 条原生检索证据、候选快照、实际请求与共享限流，新增模型调用为 **0**。`ts-locomo-fourth-native-prefix20-v2.bL8V1zJy/memos-verified.json` 的 SHA-256 为 `57dd18b057f5bdd3a26ee6d7ea7fe0ad1ce060b7f97c0c40d8c6d3e75dc6201b`，原生前缀 `memos-native.json` 为 `161bcf8096213e7e916bd9215071b8bb14faa993883a4c8a313c8a2df10070f3`，四段结算 `aggregate.json` 为 `639ddfe1d020d44024979e7f974bde6b6b4fb4317ad94d5209d0be82342b44fa`。

第四段已独立复判前 **30/191** 题，前 **20** 题原生快照与协议逐项一致，新增模型调用为 **0**。**26/30** 对有效，TypeScript **22/26（84.62%）**、同批原生 MemOS OSS **21/26（80.77%）**（**+3.85** 个百分点，4 胜、19 平、3 负）。前四段合计已尝试 **483/644** 题，**410** 对有效、**73** 对无效。TypeScript **353/410（86.10%）**、原生 MemOS OSS **326/410（79.51%）**（**+6.59** 个百分点，51 胜、335 平、24 负）。计入无效对的已知单侧判分后，**483** 题的净差界限为 **+1.45 至 +18.22** 个百分点。

`ts-locomo-fourth-native-prefix30.pOOjWKCU` 的 `memos-verified.json` SHA-256 为 `c04b770a9df1034ae1406491ba49473f4509ce8df0bd8d82662edef7da7e69ee`，`memos-native.json` 为 `0d217dfbbe35dace37d6fd8ccd65e3c2d8c093f8b96095925acabf399897025e`，`aggregate.json` 为 `ffb616e89350392db4d8f0a936085556390d9243670b9f389a95e5e805f124b9`。

第四份历史后续复判已固定 **50、100、150、191** 题四个连续前缀，沿用原评分检出 `4756c8a`、原生 MemOS OSS 检索和原生评分回执。每次以已验证快照核对前缀，再独立复算对应原生作答及裁判。最后一轮须与第四份历史的原生终态回执一致。控制器已绑定原评分进程并等待首个前缀，新增模型调用为 **0**。`ts-locomo-fourth-milestones.bNCTDyHf/plan.json` 的 SHA-256 为 `d4b8059a8cea7e8fc8d4f2c15790170cd9585bfc7bc8bf22bb0bfcafcc20aab3`，`audit.py` 为 `c576d7cee6abb4eb900e77f59e403f07f7e7ced08f2d836f35ea6f505183b05c`。

第四段首 **50/191** 题已独立复判，前 **30** 份原始快照逐条核对。**43/50** 对有效，TypeScript **38/43（88.37%）** 对同批原生 MemOS OSS **32/43（74.42%）**（**+13.95** 个百分点，9 胜、31 平、3 负）。前四段合计已尝试 **503/644** 题，**427** 对有效，TypeScript **369/427**、原生 MemOS OSS **337/427**（**+7.49** 个百分点，56 胜、347 平、24 负）。回执 `ts-locomo-fourth-milestones.bNCTDyHf/milestone-050/aggregate.json` SHA-256 为 `c6aa0bea22a12d8a845ad8ce5a4c54d5365aefdf07eba207cab80384a075d3c5`，`memos-verified.json` 为 `0388f8f39155bd62883563401dc589875becb1a2fe152690e73eecfda602f05c`。

第四段已独立复判前 **100/191** 题，原协议及前 **50** 份原始回执逐条一致。**86/100** 对有效，TypeScript `950d17e` **77/86（89.53%）**，同批原生 MemOS OSS **61/86（70.93%）**，差 **+18.60** 个百分点（19 胜、64 平、3 负）。前四段累计复判 **553/644** 题，共同有效 **470** 对，双方 **408/470（86.81%）对 366/470（77.87%）**（**+8.94** 个百分点，66 胜、380 平、24 负）。计入无效对已知的单侧判分，**553** 个已尝试题的净差界限为 **+3.44 至 +20.07** 个百分点。零新增模型调用。目录 `ts-locomo-fourth-milestones.bNCTDyHf/milestone-100` 的 `aggregate.json` SHA-256 为 `da88fce939f69b27005cf42d1d4c76e93dc14823043261cbe68498f000cf5037`，`memos-verified.json` 为 `f2d3474171017bf8e2b1f03995577737ca86443337d714da97bfbb07722e1d87`，`memos-native.json` 为 `36361b4320049539ba0e8f3441c4cc0e6cf08b75f0b98bd3166587d6787e312e`。

第四份历史全量 **191/191** 题已完成独立复判，原 **150** 题原始快照逐条一致。**171/191** 对有效、**20** 对无效，TypeScript `950d17e` **151/171（88.30%）**、同批原生 MemOS OSS **118/171（69.01%）**，按未舍入分数差 **+19.30** 个百分点（39 胜、126 平、6 负）。独立复核 **364** 份原生作答，新增模型调用 **0**。前四段累计 **644/644** 题，**555** 对共同有效、**89** 对无效。两侧 **482/555（86.85%）对 423/555（76.22%）**，差 **+10.63** 个百分点（86 胜、442 平、27 负）。全部 **644** 题在已知单侧判分下的差值界限为 **+5.28** 至 **+20.50** 个百分点。

`ts-locomo-fourth-milestones.bNCTDyHf/milestone-191/memos-verified.json` SHA-256 为 `94917b0cd15337730f87426ffa90a963dedafaeee33e100333656a685ca1ee2e`，同目录 `aggregate.json` 为 `74f9368855d952c49ef209d1312f17a51582815f19795319b53971f207ea5cde`。其余四份历史保持原冻结题序。

第五份历史 `conv-42` 的前 **120/199** 题已按原生评分器 `4756c8a` 独立复判。**101/120** 对共同有效、**19** 对无效。TypeScript `950d17e` **88/101（87.13%）**，同批原生 MemOS OSS **79/101（78.22%）**，差 **+8.91** 个百分点（17 胜、76 平、8 负）。复核冻结候选、原生检索及题序，核验 **219** 份原生作答交互和 **515** 份已核验模型响应，新增调用 **0**。

前五份历史累计独立复判 **764/843** 题。**656** 对共同有效、**108** 对无效，双方 **570/656（86.89%）对 502/656（76.52%）**，差 **+10.37** 个百分点（103 胜、518 平、35 负）。沿用前四份独立回执和最新第五段复算，全部 **764** 道已尝试题的差值界限为 **+4.71** 至 **+20.29** 个百分点。目录 `ts-locomo-fifth-native-prefix120.4W6lnFjj` 的 `memos-verified.json` SHA-256 为 `010f2a83efb3257fe5e3ae06099981f327b0303999c443f75be2adaed8de82a4`，`aggregate.json` 为 `c4a1e9e2d3ca9cc81da313fa4dc2ee09c94db38b7a807b6dbdbe7377812b6853`，`memos-native.json` 为 `6b35114f6a9931464e0ac1fcc2c78cd6930562b1944b82b26472a5ddd8337fbb`。

LoCoMo 其余五份冻结历史 `conv-48`、`conv-42`、`conv-47`、`conv-50`、`conv-49` 的 **854/854** 对通过原评分入口 `4756c8a` 的严格预检，检索排除 **0** 对。预检逐段核对冻结候选归档、同环境原生 MemOS OSS 实际出站查询、存储和模型收件及交付正文摘要。每段就绪题数依次为 **191、199、150、158、156**。原在线队列继续按冻结顺序运行，预检零新增模型调用。回执 `ts-locomo-native-tail-preflight.PQl7b1XP/verified.json` 的 SHA-256 为 `82558bbb73f36318ecc524fa18e2fe26a51cb7ca82eed2154c2bd2b5f5a76eb2`，同目录 `preflight.py` 为 `39548617ff0daa04ecb32a05af64d1198c0b9d229142749a565c23fc63c721f2`。

Counterparts Conan 同批配对复判至 **269/330** 题，前 **258** 对原始回执逐条一致，累计核验 **531** 份原生作答收件。**260** 对共同有效，**9** 对无效。TypeScript **226/260（86.92%）**，同批原生 Counterparts Conan **216/260（83.08%）**，按未舍入分数相差 **+3.85** 个百分点（21 胜、228 平、11 负）。复核 `ts-locomo-conan-contiguous-audit.4YwuI3a1/counterparts-verified.json` 的 SHA-256 为 `2612b0f60a0d5380ce4a55a3e88a93cf74fda64a710904573b775bb7623cc31a`。

Counterparts Conan 的两段冻结公开开发历史现已完成 **330/330** 题。前 **269** 条原始记录和评估协议与前次存档一致。离线审计核验 **653** 份作答收件。**318** 对共同有效，**12** 对无效。TypeScript `950d17e` **274/318（86.16%）**，同批原生 Counterparts Conan **262/318（82.39%）**，相差 **+3.77** 个百分点（27 胜、276 平、15 负）。McNemar 精确检验 `p=0.0884`，按历史重抽的探索性 95% 区间为 **0.00 至 +8.22** 个百分点。项目主对照 MemOS OSS 仍按原题序结算，独立留出继续封存。

成对评分目录 `ts-locomo-counterparts-closed.zokb8dc1/paired` 中，`native.json` SHA-256 为 `d40654d83e913ebe16a52de39cea96329136151e08df5cc545568afee2d834d6`，`verification.json` 为 `d05c75781453f7602b797c40285e354d569b26193fbd50ba6b8aff5d6ef00441`。

#### LoCoMo 原生裁判补判

对前三份历史已复判的 **424** 题，按失败阶段核对原始回执。作答阶段有 **68** 个无效侧（TypeScript **7**、原生 MemOS OSS **61**），均已用同一请求尝试三次。其中 **66** 个为空输出，**2** 个为超时；**64** 个空输出侧的三次尝试均达到 **8,192** token。另有 **6** 个裁判解析失败侧，均保存了完整原答案和达到 **512** token 上限的原裁判响应。

三段冻结快照经评分器 `4756c8a` 重新验签。裁判补判的准入条件为原答案可验、原裁判输出解析失败且此前未补判，双侧执行同一条件。第三份历史第 7 题此前已按原请求补判一次，仍解析失败，沿用回执 `ts-locomo-memos-third-judge-replay.gNXNdWOw/verified.json`，SHA-256 为 `70ef53430c994352f42439de159311093a9f06b11e82c60de9d106b00e1424be`。其余 **5** 个裁判请求依次对应第一份历史第 **59、83、111** 题、第二份第 **145** 题和第三份第 **48** 题。补判前比对原出站请求指纹，并使用同一裁判模型、预算和共享生成限流。

补判计划 `ts-locomo-frozen-judge-recovery.hL3UYNut/plan.json` 的 SHA-256 为 `d2dded50064e3e602295604b5c1772e3cc942ea43c0732903bbdb381ae853b78`。计划校验三份原始回执后复算得 **358** 对共同有效，TypeScript **307/358**、原生 MemOS OSS **282/358**（45 胜、293 平、20 负）。补判单独归档。

**5** 次原生裁判补判已全部完成，逐条校验同请求摘要和原作答，新增作答 **0** 次。第一份历史第 **59、111** 题各恢复一对有效配对，分别为 TypeScript 独赢、双方均未通过。第 **83** 题的候选裁判可解析，另一臂仍缺有效作答。第二份历史第 **145** 题和第三份第 **48** 题仍无法解析。三份原始回执摘要、五份补判收件及派生快照均已逐条校验。

在同一 **424** 题范围内，只纳入两对恢复的配对，候选为 **308/360（85.56%）**、同期原生 MemOS OSS 为 **282/360（78.33%）**，按未舍入分数差 **+7.22** 个百分点（46 胜、294 平、20 负）。诊断回执 `ts-locomo-frozen-judge-recovery.hL3UYNut/verified.json` 的 SHA-256 为 `4343d51ddfbe906ba2d46bd93aa92f412eed794641a55d61e62f715c25c34bda`。

#### LoCoMo 原生空作答容量复验

预检重新复判前三份公开开发历史的 **152、178、102** 条原始回执，共 **432** 题。按作答阶段的技术失败筛选，要求同一请求连续三次得到模型身份核验通过的响应、每次消耗 **8,192** 个输出 token，且原生入口均因正文为空而未进入判分。符合条件的配对分别为 **24、15、20** 道。每份历史按冻结题序取首个符合条件的配对，分别为段内第 **2、22、8** 题，三题原来缺正文的一侧均为原生 MemOS OSS。选题只读取技术失败标记与网关收件。

两臂原生请求逐条重建并与原出站请求指纹比对。试验仅将两臂的作答输出上限统一提高至 **16,384** token，沿用原生提示、原入模正文、原模型、思考开关、采样、共享生成限流和 **512** token 的裁判上限。预检新增模型调用 **0** 次，三对已启动原生重答和复判。容量试验按新协议单列，原批成绩继续按原分母报告。

`ts-locomo-native-output-cap.Cvte7phV/plan.json` 的 SHA-256 为 `815b795f1a1c135fc5ef48fb58c32230e598bef9bbea85efd93bdd0b7970ce4d`，同目录 `run.py` 为 `c9f66d71f15939b9d19ba1687cbbcec1883ce2b0dfed8b0ea46d37d442eea57e`。

上述容量诊断已完成独立复判，**3/3** 对共同有效，原生 MemOS OSS 三道均返回可判分正文。其三条作答的网关记录分别消耗 **10,359、7,907、11,473** 个输出 token。TypeScript **3/3**，同次原生 MemOS OSS **0/3**（3 胜、0 平、0 负）。该分母来自三段历史各自的首个技术失败案例，分数按容量诊断单列。诊断 `ts-locomo-native-output-cap.Cvte7phV/verified.json` SHA-256 为 `30450b039a1a0dffd19cb1ef3184d516f7c9961504243550c1955ff236c9852d`。

#### 2.0.2 首份完整历史的作答容量复验

这轮使用 TypeScript `1437923` 与同批原生 MemOS OSS 已独立复判的 `conv-26` 全部 **152** 道公开开发题。按冻结题序纳入全部符合以下条件的题，任一侧同一作答请求连续三次用满 **8,192** token，响应模型身份核验通过、没有可判分正文，也未进入裁判。选题只使用原请求摘要、响应校验、用量和技术失败记录。

两侧使用同一 **16,384** token 作答上限，逐条和原作答请求比较，只有该上限字段不同。沿用原生提示、原始入模证据、共享生成限流、原答题思考设置及 **512** token 裁判上限。独立评分只对这批技术失败题结算，完整 **152** 道的原始主对照成绩按既有回执查阅。

预检找到 **27** 道符合条件的题，TypeScript 有 **3** 侧、原生 MemOS OSS 有 **26** 侧符合，包含两题双侧均符合。第 **83** 题的候选侧只有两次实际耗到上限，该题由对照侧触发纳入。第 **111** 题仅有裁判解析失败，未纳入。**54** 份原生请求的原始指纹及只改变输出上限后的指纹已核对。首次预检读取旧回执未单独保存的平局计数，在模型调用前退出。改为由共同有效数扣减胜负数后，隔离批次已通过预检并进入评分。

`ts-locomo-qwen202-native-cap-complete-v2.PpVDYZPL/plan.json` 的 SHA-256 为 `97a7e9408d8441933736fec2791f42106c6761bfeb7a61131b185fc7b0c7f2d4`，同目录 `run.py` 为 `ab03f032d87654b5b360dae5d5ef2c1b1d3946ebfd035912fbd2c302864d00f3`。预检模型调用数为 **0**，最终留出封存。

原题序前 **10/27** 道已完成独立复判，**9/10** 对共同有效。TypeScript `1437923` **8/9（88.89%）**，同批原生 MemOS OSS **7/9（77.78%）**，差 **+11.11** 个百分点（1 胜、8 平、0 负）。预先判定为空作答的候选 **2/2** 侧、MemOS OSS **8/9** 侧恢复正文。本次核对 **19** 项原生作答交互、**44** 份实际作答和裁判收件，新增模型调用 **0**。这轮使用 **16,384** token 作答上限，正式开发主对照继续按原有 **8,192** token 协议结算。

`ts-locomo-qwen202-native-cap-prefix10-v2.IMkDCUha/verified.json` 的 SHA-256 为 `0461c783bdc1a6115d8e4d0aa46a17465a5293d893642c19db74bc47088d0036`，同目录 `audit.py` 为 `a6e33484ed4dd073ce808643de5e4f3a18158839d4ef10bfea171c4d977fcd20`。复判的首次尝试因计划摘要抄漏两位而退出，原始评分回执保留，修正摘要后从原件离线复算。

冻结检查条件覆盖的 **27/27** 道题均已结算。前 **10** 道实际请求、响应及判分与原快照逐题一致。累计 **22/27** 对共同有效，TypeScript `1437923` **20/22（90.91%）**，同次原生 MemOS OSS **15/22（68.18%）**，差 **+22.73** 个百分点（5 胜、17 平、0 负）。原先为空的候选作答 **2/3**、原生 MemOS OSS **23/26** 恢复正文。剩余五道无效题中，四道的单侧作答仍为空，一道的候选裁判未解析出有效结果。实际核验 **50** 项原生作答交互及 **121** 份生成响应，独立复判新增模型调用 **0**。

输出容量变化的成绩只覆盖满足技术失败条件的题。首份历史的原始 **8,192** token 主对照继续按 **124/152** 对共同有效结算，TypeScript **114/124（91.94%）**，同批原生 MemOS OSS **101/124（81.45%）**，差 **+10.48** 个百分点。容量复验 `ts-locomo-qwen202-native-cap-complete-v2.PpVDYZPL/verified.json` SHA-256 为 `2f8dde5c35c97dda42ccd8e162bbdfed4e05aade490c62896e056dde10b09a3a`，同目录 `native.json` 为 `2d807212b224f42ca114ce2a6e7b70df47e7e9d09ee3035cc3608a4ee28ebd71`。

同一复验在第二份完整公开开发历史 `conv-43` 已通过预检。独立回放原 **178** 道作答与判分，按首份历史原样执行空作答触顶条件，筛入 **17** 题。候选 **4** 侧和原生 MemOS OSS **16** 侧在同一请求连续三次用满 **8,192** token 且无作答正文。将两侧上限统一提高到 **16,384** token，逐字确认 **34** 份新旧请求仅此字段变化。首次预检沿用了首份历史的检索摘要字段，修正为核对第二份历史的检索预检摘要和原生快照后通过。容量复验目录 `ts-locomo-qwen202-second-capacity-v2.naZrcuX1` 的 `plan.json` SHA-256 为 `c6c0d27a811ca7ad44aad346e05534be7145a0bd9bc46902ec37d409bad7bfc2`，已按原题序派发。原 **8,192** token 主对照共同有效 **161/178**，候选 **131/161（81.37%）**、同批原生 MemOS OSS **123/161（76.40%）**，差 **+4.97** 个百分点。

第二份历史的容量复验已独立复判 **17/17** 道入选题。**14** 对共同有效，TypeScript `1437923` **10/14（71.43%）**、同次原生 MemOS OSS **5/14（35.71%）**，按未舍入分数差 **+35.71** 个百分点（5 胜、9 平、0 负）。原先无正文的候选 **4/4** 侧、MemOS OSS **13/16** 侧恢复正文。另 **3** 道仍因原生对照触及上限而无效。复核 **31** 份实际作答交换与 **75** 份有效生成响应，独立复判新增模型调用 **0**。同目录 `verified.json` SHA-256 为 `0f37d5e9fdc561396501cc8a4650e0c32e6addc16a0be0c76951e010cf5963ba`，绑定的 `native.json` 为 `6f651e71ae5861e790f6e4e3080064ebbb80c882282f8cd8ad3f8bda863513fd`。

逐题复算两份历史的同模型、同准入及 **16,384** token 评测。合计 **44** 道符合预先登记的空作答条件，**36** 对共同有效，候选 **30/36（83.33%）**、同次原生 MemOS OSS **20/36（55.56%）**，按未舍入分数差 **+27.78** 个百分点（10 胜、26 平、0 负）。正文恢复率分别为候选 **6/7**、原生 MemOS OSS **36/42**。这批覆盖由空作答故障条件确定，两份完整历史原 **8,192** token 批次的成绩按各自回执结算。

#### 按会话组织已选证据

在 `conv-44` 与 `conv-48` 两份公开开发历史上，用一份冻结种子按题键散列各取十题。两种 TypeScript 交付基于 `950d17e` 的同一份实际证据，使用 `2f15d73` 的会话成组策略重排其中一臂。逐题重建确认已选证据、正文和交付字符数一致，**20/20** 题的实际入模顺序改变。两侧和原生 MemOS OSS 轮换答题先后，共用 Qwen 和原生评分器。

原序与成组 **20/20** 对有效，均为 **19/20**，逐题 **0 胜、20 平、0 负**。与原生 MemOS OSS 的三侧共同有效题为 **15/20**。两种 TypeScript 交付均为 **14/15**，MemOS OSS 为 **10/15**，每种 TypeScript 交付对 MemOS OSS 均为 **5 胜、9 平、1 负**。MemOS OSS 有五次生成到达上限且正文为空。另起进程离线重建全部入模顺序与 **55** 份答题收件，独立复算官方判分并核对保存的网关响应。成组策略作为实验保留。

回执目录为 `ts-locomo-session-block-pair.ggFeny20`。原始 `plan.json` SHA-256 为 `26f6eee0bae9307a8e950ccd0f12715d2415ab21d9862db173fe8efda28a6889`，`native.json` 为 `a24f3d997fd9212304f41d428e7ed341faaf7b804dcd913e59ad78160c1b5ebd`，`verified-native.json` 为 `dcdb33bf8f77563ed76d4b989e923a8de929652f6f0a1f385c44f4f86b425dc6`。 独立复核 `ts-locomo-session-block-audit.bUWbMxcN/verified.json` 为 `bbc2ca83fa0bac34025a71a20521f2fe7a6834b8b42bc68634c1241ac05c0053`。

### TypeScript 多阶段段落筛选的原文坐标

`bc47217` 修复原文已经摘录后再次按原文坐标切取摘录字符串的问题。后续段落筛选从已保留的正文读取候选，保持原文坐标，并把句子扩展限定在当前可见区间内。`passagesFromEvidence` 可接收按引用键保存的原文长度，用于长来源判断。

24 在 Node **24.11.0** 通过 **58** 项 TypeScript 测试。从公开开发题单固定 ReDial **1** 份历史与 EventQA **5** 份历史，每份按原顺序取前三条达到长度要求的原文。**18/18** 条来源通过候选筛选和交付筛选，最终原文片段与区间逐条一致。模型调用数为零。回放 `ts-projected-passage-verification.4CMblUWn/verified.json` 的 SHA-256 为 `b6b5d9c43a401ad043e63d60f45480c3be5d73dd38276fc30a45aec0fc85b961`，同目录 `regression.log` 为 `7d2d5a1dcf16a1415d07cc452bc81f5a23ada7d84ba1654616617a0bbddaeb83`。

随后 `285c818` 修复预算回退截取已投影来源时的坐标。截取范围先与已交付片段逐段相交，再映射回原文，显示分隔符没有引用坐标。新增实际召回回归覆盖跨两段摘录、未选原文间隔和补充平面字符，两个坐标输出模式均可从原文重建交付正文。原版本能输出预期文字，但只报出一个位置错误的区间。修复通过 **62** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试。

`long_source.passages` 的长来源门槛按 Unicode 码点判断完整原文和可用片段，TypeScript 的片段引用仍用 UTF-16 坐标。Node 回归固定相同来源和名次，确认补充平面字符不会让短来源进入重排，摘录后仍可按完整来源长度判断。授权收窄后只见短来源时，筛选器不会调用重排。

在 24 按原 `1437923` 冻结配置只读盘点来源。八份 MemoryAgentBench 开发历史 **1,110** 条现行原文，在 **4,096** 门槛下，两种计量都判定 **1,107** 条合格。八份 LoCoMo 开发历史 **4,850** 条现行原文，其中 **4** 条含补充平面字符，两种计量都没有判定为长来源。两次合计 **0/5,960** 条完整来源跨门槛，未复放召回、重排或作答。回执 `ts-long-source-codepoint-develop-inventory.zon7eb29/verified.json` SHA-256 为 `477171fcffe85bc82d32a354bf1678cdbfe1befa5ac2550af18529723c8c5aa5`，`ts-locomo-long-source-codepoint-inventory.03ac_c_i/verified.json` 为 `c125d33ace2f5c7d88fd72f799048514f8abca08dd3465f9a3ee5ef91b28c005`。

## 下一步

1. LongMemEval-S 完整 1–120 公开开发池已全部收官（23 段）：共同有效 **116/120** 对，BestMemory **99/116（85.34%）**、MemOS OSS **90/116（77.59%）**（**+7.76 个百分点**，16 胜、93 平、7 负，探索性 `p=0.0931`，缺失配对界限 `+4.17` 至 `+10.83` 个百分点）；其中 **106** 对具备逐题匹配原题的出站查询摘要（**91/106 对 82/106，+8.49 个百分点**），双口径均已超过 100 对门槛。以下保留原 1–65 阶段的敏感性分析：当时 61 个共同有效配对之外，3 对因形成失败未评分，1 对因对照答题失败无效。即使把这 4 对全部假设为候选落后，65 个计划题上的净差仍为 +1 题；全部假设为候选领先则为 +9 题（+1.54 至 +13.85 个百分点）。这是缺失配对的最坏／最好情形界限，不是置信区间，也不替代共同有效口径。在 24 核对冻结开发归档：120 个题目键均唯一、每段历史恰好一题，且与归档题目集合一致。续跑从零基 `--history-offset 65` 起沿冻结顺序分片，每段 5 题（66–70、71–75，依此类推至 116–120，对应偏移 65、70、…、115）；已在 24 核对这 55 个题目键与现有原生分片检索回执无重叠。已用原冻结运行器离线重建续跑范围 66–120 的 **55/55** 份候选入模正文：逐题摘要验证通过，长度 47,948–47,999 字符，均未超过 48,000 字符预算。主仓 `c1fecbc` 的 `frozen_inputs` 另以偏移 65、数量 55 核验整个续跑范围，返回 55 个非空上下文与 55 段独立历史；所选题单摘要为 `7c7647ba63f9f27149f1820e4182d1b3c6b3a27ea4f6060574c4937a998f1471`。该复核不调用模型、不运行 MemOS。
2. LoCoMo 优先用已通过离线核验的全量路径：`--count 1307`，不传 `--history-offset`，复用完整 MemOS 检索原件并重新评分。若需独立重建单历史对照，冻结题序中八段历史交错排列；首个整历史分片按首次出现顺序取 `--history-offset 0 --count 152`（`conv-26`），不能把全量检索回执直接传给该分片，也不要用 `--count 100` 截断全局题序。已在 24 用冻结运行器逐题离线重建该段 **152/152** 份候选正文并核对摘要，正文长度 27,955–36,785 字符，均在 48,000 字符预算内。另用主仓 `40a43f9` 的原生评分入口直接离线执行 `frozen_inputs`：显式 `history_offset=0` 得到且只得到 `conv-26` 的 152 个非空上下文，协议保留零偏移；未启动 MemOS 对照或评分。后续各历史依序为 178、123、191、199、150、158、156 题，不按得分选段。每段结算后报告共同有效分母，并将单历史结果与全开发池结果分开。
3. PersonaMem-v2 的历史同环境开发对照已达 100 对门槛：在 24 复核 `public-pair-rollup-ZYXGDgVz/persona.json` 与[历史记录](sota-reference.md#personamem-v2-冻结批次的描述符耗尽恢复)的摘要一致，105 位独立用户中 102 对有效，两臂各 **57/102**（9 胜、84 平、9 负）。主仓 20 题候选轮的对照是 Full Context，不能与这批 MemOS OSS 结果合并。后续主仓新批应以 `--memos-worker-pool` 单独冻结，并与历史成绩分列。
4. MemoryArena Travel：已在 24 核对历史 `03112d1` 的组 40 独立审计摘要（`travel-hy-24-audit-r21AbYe7/native-review.json`），仅覆盖 **1 个行程组、5 位旅客**，两臂共 10 个原生判分。候选 SPS **11.43%**、Hy-Memory **0%**，两侧 PS/SR 均为 0。五位旅客不是五个独立行程组；这份历史结果不计入主仓统一预设的新批次。后续以冻结的完整行程组为运行单元，分别记录组数和旅客配对数。
5. MemoryAgentBench FactCon 单跳 262K：在 24 核对 `manual-CJ7uNQ7L/reference-coverage-reviewed.json` 和 `manual-1m89TIXL/paired-current-advanced.json` 的已登记摘要。100/100 对来自同一份已接触的公开开发历史，冻结 Advanced **18/100**、原生 agentmemory **69/100**，选配会话证据装配 **93/100**。不能把选配成绩转记给统一默认预设，也不能把 100 道题当作 100 份独立历史。另在 24 核对已冻结的 32K 单跳、262K 单跳和 262K 多跳题单：各有 100 个唯一题目键，但各只对应一段历史；两份 262K 题单使用同一历史标识，32K 标识不同，但这不能证明正文或题面不重叠。已在 24 定位旧跨长度开发审计 `phase1-frozen-winners-X21K24gP/factcon-public-transfer-2C4HgC/input-audit.json`：两段完整历史互不包含，仍共享 1 道归一化题面和 1,451 个连续十词片段。因此跨长度分数只作为开发迁移证据；去掉一道重复题的 99 题结果也不能视为完全独立的历史验证。后续在新开发历史验证同一通用策略的迁移表现，保留正式留出。[原生三方复验](advanced.md#当前冻结版在长历史上的原生复验)
6. 各线共用同一冻结装配与准入，不按结果挑题；正式留出保持封存。
