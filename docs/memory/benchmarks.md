# 评估与基准

## 2026-12-24 成绩快照 {#scores}

**BestMemory Python · `main` · `qwen38-27b@1.0.0`**。本页汇总截至 [主仓 cf4c849](https://github.com/bestlyg/best/tree/cf4c8497dd1118f59ca2d6cdd9d0d82fc2ff75d6/packages/memory/benchmarks) 可核验的公开开发成绩，**不是该提交的全量重跑**。下表分开标注主仓新增评分、沿用的冻结结果和实验配置。正式留出仍封存，不代表公开榜单排名或 TypeScript 成绩。

[成绩总表](#main) · [样本与版本](#frozen) · [实验版效果](#iterations) · [评估环境](#environment) · [复现方法](#从哪里开始复现)

### 成绩总表 {#main}

**共同有效 / 计划** 指双方均有有效判分的样本数与计划数。双方都答错也算有效。差距为 BestMemory 减去对照，单位是百分点（pp）。分数为答对或成功的比例，MemoryArena 则按各行指定指标计算。

| 框架 | Benchmark / 指标 | 共同有效 / 计划 | BestMemory | 对照 | 对照成绩 | 差距 (pp) | 版本与状态 |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| OmniMemEval | LongMemEval-S | 116/120 题 | 99/116 · 85.34% | MemOS OSS | 90/116 · 77.59% | +7.76 | 累计 · 全开发池收官 |
| OmniMemEval | LoCoMo 全开发池 | 待评分 / 1,307 题 | 未评分 | MemOS OSS | 未评分 | — | 主仓 · 预检通过 1,303 题 |
| OmniMemEval | LoCoMo | 105/120 题 | 88/105 · 83.81% | MemOS OSS | 79/105 · 75.24% | +8.57 | 统一预设 · 领先 |
| OmniMemEval | PersonaMem-v2 候选检查 | 20/20 题 | 10/20 · 50.00% | Full Context | 10/20 · 50.00% | 0.00 | 主仓 · 持平 |
| OmniMemEval | PersonaMem-v2 | 102/105 位用户 | 57/102 · 55.88% | MemOS OSS | 57/102 · 55.88% | 0.00 | 统一预设 · 持平 |
| AgentMemoryBench | ALFWorld | 120/120 局 | 75/120 · 62.50% | SkillNudge + streamICL | 95/120 · 79.17% | −16.67 | 统一预设 · 落后 |
| AgentMemoryBench | DBBench | 5/5 题 | 4/5 · 80.00% | SkillNudge + streamICL | 4/5 · 80.00% | 0.00 | Advanced · 小样持平 |
| AgentMemoryBench | OS | 20/20 题 | 19/20 · 95.00% | SkillNudge + streamICL | 19/20 · 95.00% | 0.00 | Advanced · 小样持平 |
| MemoryAgentBench | FactCon 单跳 32K | 100/100 题（1 段历史） | 37/100 · 37.00% | agentmemory | 83/100 · 83.00% | −46.00 | 统一预设 · 落后 |
| MemoryAgentBench | FactCon 单跳 262K | 100/100 题（1 段历史） | 18/100 · 18.00% | agentmemory | 69/100 · 69.00% | −51.00 | 统一预设 · 落后 |
| MemoryAgentBench | FactCon 多跳 262K | 100/100 题（1 段历史） | 1/100 · 1.00% | agentmemory | 2/100 · 2.00% | −1.00 | 统一预设 · 落后，双方正确率均低 |
| MemoryAgentBench | EventQA | 500/500 题 | 375/500 · 75.00% | BM25 | 413/500 · 82.60% | −7.60 | 统一预设 · 落后基础线 |
| MemoryArena | Travel · SPS | 1/1 组 · 8/8 位旅客 | 100.00% | Hy-Memory | 87.50% | +12.50 | 统一预设 · 领先 |
| MemoryArena | Travel · PS | 1/1 组 · 8/8 位旅客 | 62.50% | Hy-Memory | 0.00% | +62.50 | 统一预设 · 领先 |
| MemoryArena | Travel · SR | 1/1 组 · 8/8 位旅客 | 0.00% | Hy-Memory | 0.00% | 0.00 | 统一预设 · 均未整组成功 |
| MemoryArena | Shopping · PS | 6/6 组 · 36/36 步 | 36.94% | MAGE | 22.50% | +14.44 | Advanced · 领先 |
| MemoryArena | Shopping · SR | 6/6 组 · 36/36 步 | 0/6 · 0.00% | MAGE | 0/6 · 0.00% | 0.00 | Advanced · 均未整组成功 |

### 样本与版本说明 {#frozen}

「主仓」标记迁移后的检查或预检；「累计」合并相同配置的连续分片；「统一预设」是已冻结的公开开发成绩；「Advanced」是旧配置的历史参考。LoCoMo、PersonaMem-v2 和 ALFWorld 的统一预设历史轮采用原仓 `cc376fc3`。**不同批次不能直接相减或合并成总分**。Full Context 和 BM25 是基础线，不代表最强外部竞品。

- **LongMemEval-S**：完整 1–120 公开开发池共 23 段已收官，共同有效 **116/120**（16 胜、93 平、7 负，探索性 `p=0.0931`）；其中 3 题在 16–25 因 `QdrantNotReady` 检索排除，1 题在 61–65 因竞品 `EmptyLengthLimitError` 无效。具备逐题出站查询摘要的严格溯源子集为 **106 对**（91/106 对 82/106，+8.49 pp），双口径均跨过 100 对门槛。净领先集中于单会话助手信息题（17/17 对 9/17），跨会话多证据汇聚（17/25 对 18/25）与知识更新（17/20 持平）为主要缺口。
- **LoCoMo**：8 段历史共 1,307 题，4 题因向量查询超时排除。通过的是历史检索复用预检，不沿用旧判分。[后续核查](https://github.com/bestlyg/best/blob/b453144/packages/memory/benchmarks/monorepo-migration.md#L60)发现历史回执没有记录实际出站查询摘要；若要求验证检索请求与原题逐字一致，须重新采集。上表历史轮计划 120 题，检索排除 3 题，实际尝试 117 题，其中 12 题评分无效，最终 105 对有效。两轮题目重叠，不能相加。
- **PersonaMem-v2**：主仓 `01ae9fc` 的 20 题检查对照不是 MemOS OSS。两轮使用的对照和样本不同，不能据此判断版本退化。
- **ALFWorld**：以整局成功率比较，不把每个工具调用计为一个任务。DBBench 和 OS 只有 Advanced 小样，不代表统一预设效果。
- **FactCon**：每项 100 道题只对应一段完整历史。单跳选配的收益见[迭代版对比](#iterations)，不转记为默认版本成绩。

原始记录：[主仓配对与分片复算](https://github.com/bestlyg/best/blob/cf4c849/packages/memory/benchmarks/monorepo-migration.md#L27-L61) · [完整 120 历史收官结算](https://github.com/bestlyg/best/blob/cf4c849/packages/memory/benchmarks/monorepo-migration.md#L165-L184)

原始记录：[对话与行动任务](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/sota-reference.md#L15-L33) · [ALFWorld 逐局复核](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/action-formation.md#L2336) · [FactCon 与 EventQA](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/advanced.md#L4310-L4318)

### MemoryArena 怎么计数 {#arena}

**Travel 有效 1 个行程组、8 位旅客；Shopping 有效 6 个购物组、36 个购买步骤。** Travel 的 SPS、PS 按旅客评估，Shopping 的 PS 按步骤评估，SR 按整组评估。同一批次的多个指标共用样本，不能把各行数量相加。SR 为零表示没有整组成功，不是没有有效样本。

Travel 使用统一预设，覆盖开发组 137。Shopping、DBBench 和 OS 是 **Advanced 历史配置**，当前统一预设在这些任务上的同条件成绩待补。

原始记录：[Travel 组 137](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/omni-protocol.md#L1118-L1122) · [Shopping 六组](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/sota-reference.md#L661) · [DBBench 与 OS](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/sota-reference.md#L43-L44)

## 迭代版效果对比 {#iterations}

以下均为同题原生对照实验，每行按该轮同提交基线比较，**不计入默认统一预设成绩**。上方三行使用**同一套跨基准统一候选** `examples/advanced_unified_candidate.toml`（不携带基准名或题型分支，通过片段打分置信差自动分流）；下方三行为此前的单面板定向选配历史记录。EventQA 各轮样本不同，不能直接与上面的 500 题相减。

| 子任务 / 选配 | 共同有效 / 计划 | 同题基线 | 迭代版 | 较基线 (pp) | 对照成绩 | 较对照 (pp) | 对基线胜 / 平 / 负 |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| FactCon 单跳 32K · 统一候选（`303757a`） | 100/100 题（1 段历史） | 官方基线 38/100 | 94/100 | +56.00 | agentmemory 83/100 | +11.00 | 58 / 40 / 2 |
| FactCon 单跳 262K · 统一候选（`8532980`） | 100/100 题（1 段历史） | 官方基线 19/100 | 94/100 | +75.00 | agentmemory 69/100 | +25.00 | 77 / 21 / 2 |
| EventQA · 统一候选（`7093dd5`） | 20/20 题 | 官方基线 16/20 | 17/20 | +5.00 | BM25 18/20 | −5.00 | 2 / 17 / 1 |
| FactCon 单跳 32K · 片段精排 | 100/100 题（1 段历史） | 统一预设 37/100 | 95/100 | +58.00 | agentmemory 83/100 | +12.00 | 59 / 40 / 1 |
| FactCon 单跳 262K · 会话证据组装 | 100/100 题（1 段历史） | Advanced 18/100 | 93/100 | +75.00 | agentmemory 69/100 | +24.00 | 76 / 23 / 1 |
| EventQA · 片段精排 | 200/200 题（2 段历史） | 统一预设 144/200 | 148/200 | +2.00 | BM25 161/200 | −6.50 | 31 / 142 / 27 |

补充的跨基准零退化与持平消融（未优于同提交基线，不计入上表）：

- **InfBench（20/20 独立历史，`7093dd5`）**：统一候选 `advanced_unified_candidate.toml` 20/20 触发置信弃权，入模上下文与同提交官方基线逐字节一致，消除此前定向精排导致的摘要退化。
- **ALFWorld 20 局（统一行动候选 `8532980`）**：15/20 与同提交官方基线持平，高于同批原生 `SkillNudge + streamICL`（14/20，+5.00 pp）；20 局前缀尚不足以替代 120 局验证。
- **LongMemEval-S 120 历史 `projected_session_cohesion` 消融（`07e0148`）**：119/120 对共同有效，107/119 与基线持平（5 胜 5 负），归因于 `session_cohesion` 预占预算导致条数膨胀，默认预设暂不切换。

两项 FactCon 单跳实验各只覆盖一份已接触的公开历史。复核：[统一候选跨基准实测](https://github.com/bestlyg/best/blob/cf4c849/packages/memory/benchmarks/monorepo-migration.md#L299-L344) · [片段精排与原始查询](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/advanced.md#L4173-L4185) · [会话证据组装](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/advanced.md#L5871)

## 标准评估环境 {#environment}

下表将 2026-12-23 实测的评估机信息与主仓的运行标准分开列出。评估机负责运行任务、检索和复核；模型通过服务调用，**评估机的 CPU 和内存不是模型推理硬件**。

| 项目 | 配置或取值 |
| --- | --- |
| 评估服务器 | `T440-24` · Ubuntu 20.04.6 LTS · Linux x86_64 |
| 处理器与内存 | 2 × Intel Xeon Silver 4214R @ 2.40 GHz，每颗 12 核，48 个在线逻辑 CPU，系统可见内存约 126 GiB |
| 运行时 | OmniMemEval 环境实测 Python 3.12.13、SQLite 3.53.1；其他框架保留各自原生依赖，不共用这一版本声明 |
| 版本与入口 | `bestlyg/best` · `main` · Python 评估入口 `packages/memory/scripts/eval.py`；迁移基线为原仓 `116c43af` |
| 主候选 | `qwen38-27b@1.0.0`，继承在线 `advanced@1.0.0`；记录实际绑定与配置摘要 |
| 生成与判分 | 共享 Qwen 网关，模型标识 `qwen38_27b_junlian_tp4`；需生成的提取、规划、作答和模型裁判按角色核验。确定性评分保留原生实现 |
| 嵌入 | `Conan-embedding-v1`，响应标识 `Conan-embedding-v1-0`，1,792 维，配置输入上限 512 Token |
| 重排 | `alime-reranker-large-zh`；共享辅助服务配置超时 300 秒，不是每个查询阶段的超时 |
| 证据预算 | 产品基线 48,000 字符、最多 160 条；具体任务按冻结协议执行，不能当成模型上下文 Token 数 |
| 复现约束 | 统一题单、初态、工具和评分协议；分别保存模型收件、请求参数、依赖版本与回执摘要。采样、输出上限和并发以各轮记录为准 |
| 未核实项 | 推理 GPU、模型权重与网关路由版本未独立确认；同一服务名不证明这些条件完全相同 |

共享辅助配置 SHA-256：`b3605e5196cc1df8f98204bbb90722d4d70fcdad36fc217a6edad1c5dcb99f54`。见[基线参数](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/product_baseline.py#L106-L108)和[主对照与环境检查](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/project_sota.py#L11-L33)。

## 按任务找报告

| 任务 | 要检查的问题 | 评估记录 |
| --- | --- | --- |
| LoCoMo、LongMemEval-S | 跨多次会话能否找齐证据、区分新旧事实 | [开发配对与失分分析](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/monorepo-migration.md) |
| PersonaMem-v2 | 用户偏好发生变化后能否正确答题 | [原生竞品对照](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/sota-reference.md) |
| AgentMemoryBench · ALFWorld | 以往的成功经验能否帮助当前行动 | [动作与经验形成](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/action-formation.md) |
| MemoryAgentBench · FactCon、EventQA | 长材料中能否定位原文、串起多段依据 | [证据链](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/evidence-chain.md)、[召回实验](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/advanced.md) |
| MemoryArena · Travel、Shopping | 能否遵循变更后的约束，并完成整组任务 | [原生协议](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/omni-protocol.md)、[竞品复评](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/sota-reference.md) |

## 怎样读成绩

以统一预设 `qwen38-27b@1.0.0` 的 LoCoMo 公开开发轮为例：计划 120 对，双方均有效的有 105 对。BestMemory 答对 88 题，MemOS OSS 答对 79 题。差值是 `(88 − 79) / 105`，即 **8.57 个百分点**。这说明该轮在共同有效题上领先该对照，不能据此断言在完整官方榜单上领先。已准备好的上下文不算已评分题目。

比较两轮时，先看[预设及实际配置](./presets)，再核对以下条件：

- **对照**：原生竞品会自行写入和检索。拿公开检索结果重新作答，只能评价这批上下文的答题表现。Full Context 和 BM25 是基础线。
- **样本**：按子任务报告计划数、无效原因、共同有效数和独立历史数。重复跑同一道题可以观察波动，不能增加独立样本数。
- **指标**：问答看共同题目的正确率，行动任务还要看整局成功率。即使部分步骤得分提高，也可能没有一局完整成功。
- **范围**：日常检查、候选筛选和发布验收分开。发布结论要求每个纳入的子项至少 100 个共同有效配对，并单独核验官方范围与独立留出。

## 从哪里开始复现

在仓库根目录查看 Python 评估入口的参数：

```sh
uv run --no-project packages/memory/scripts/eval.py --help
```

模型、数据集和历史回执不随仓库分发。按[评估运行指南](https://github.com/bestlyg/best/blob/main/packages/memory/benchmarks/README.md)准备所选任务的资产与模型，先用 `--prepare-only` 检查条件。`ready` 表示预检通过，不代表已完成对照。实际运行前固定代码、题单、模型、预算和判分协议，保留两侧回执。

最新分片进度和历史配置见[持续研发记录](https://github.com/bestlyg/best/blob/main/packages/memory/GOAL.md)。对外报告时引用对应提交和具体轮次，避免把历史 Advanced 或单项实验的成绩记到当前默认预设上。
