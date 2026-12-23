# 评估与基准

## 2026-12-23 成绩快照 {#scores}

**BestMemory Python · `main` · `qwen38-27b@1.0.0`**。本页汇总截至 [主仓 666e015](https://github.com/bestlyg/best/tree/666e01576443c3df9b10e7434cd71f327725bffd/packages/memory/benchmarks) 可核验的公开开发成绩，**不是该提交的全量重跑**。下表分开标注主仓新增评分、沿用的冻结结果和实验配置。正式留出仍封存，不代表公开榜单排名或 TypeScript 成绩。

在原生 MemOS OSS 对照中，LongMemEval-S 前 65 题有 **61 对有效，领先 8.20 个百分点**；LoCoMo 的 **1,303** 个可评分配对还没有本轮成绩。当前最明显的差距在 FactCon 两项单跳任务，已验证的改进见[实验版对比](#iterations)。

### 主仓评估进度 {#main}

**共同有效 / 计划** 指双方均取得有效判分的同一批样本数与该轮计划数。双方都答错也计入有效样本；只通过输入预检、不具备双侧判分的题不计入。问答成绩为正确数 / 共同有效数。差距按 BestMemory 减去对照计算，单位为百分点（pp）。「未评分」不等于零分。

| 框架 | Benchmark | 共同有效 / 计划 | BestMemory | 竞品或基础线 | 对照成绩 | 差距 (pp) | 状态 |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| OmniMemEval | LongMemEval-S | 61/65 题 | 52/61 · 85.25% | MemOS OSS | 47/61 · 77.05% | +8.20 | 领先，继续扩样 |
| OmniMemEval | LoCoMo 全开发池 | 待评分 / 1,307 题 | 未评分 | MemOS OSS | 未评分 | — | 1,303/1,307 通过预检 |
| OmniMemEval | PersonaMem-v2 候选检查 | 20/20 题 | 10/20 · 50.00% | Full Context | 10/20 · 50.00% | 0.00 | 与基础线持平 |

- **LongMemEval-S**：含迁移前 15 对和主仓续跑，累计 8 胜、50 平、3 负。3 对形成失败，1 对竞品答题失败。净领先的 5 题来自单会话助手信息题，其他题型合计双方各 44/53。距 100 个共同有效配对还差 39 对。第 66–120 题的输入核验不算新成绩。
- **LoCoMo**：8 段历史共 1,307 题，4 题因向量查询超时排除。通过的是历史检索复用预检，不沿用旧判分。[后续核查](https://github.com/bestlyg/best/blob/b453144/packages/memory/benchmarks/monorepo-migration.md#L60)发现历史回执没有记录实际出站查询摘要；若要求验证检索请求与原题逐字一致，须重新采集。下表历史轮计划 120 题，检索排除 3 题，实际尝试 117 题，其中 12 题评分无效，最终 105 对有效。两轮题目重叠，不能相加。
- **PersonaMem-v2**：主仓 `01ae9fc` 的 20 题检查对照不是 MemOS OSS。两轮使用的对照和样本不同，不能据此判断版本退化。

原始记录：[主仓配对与分片复算](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/monorepo-migration.md#L27-L61) · [第 61–65 题结算](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/monorepo-migration.md#L107-L109)

### 统一预设已结算成绩 {#frozen}

以下是主仓收录的冻结开发轮，不覆盖上表的主仓运行状态。LoCoMo、PersonaMem-v2、ALFWorld 使用原仓冻结版本 `cc376fc3` 的统一预设。问答按正确率、ALFWorld 按任务成功率比较。BM25 是检索基础线，并非已验证的最强外部竞品。

| 框架 | Benchmark | 共同有效 / 计划 | BestMemory | 竞品或基础线 | 对照成绩 | 差距 (pp) | 状态 |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| OmniMemEval | LoCoMo | 105/120 题 | 88/105 · 83.81% | MemOS OSS | 79/105 · 75.24% | +8.57 | 领先 |
| OmniMemEval | PersonaMem-v2 | 102/105 位用户 | 57/102 · 55.88% | MemOS OSS | 57/102 · 55.88% | 0.00 | 持平 |
| AgentMemoryBench | ALFWorld | 120/120 局 | 75/120 · 62.50% | SkillNudge + streamICL | 95/120 · 79.17% | −16.67 | 落后 |
| MemoryAgentBench | FactCon 单跳 32K | 100/100 题（1 段历史） | 37/100 · 37.00% | agentmemory | 83/100 · 83.00% | −46.00 | 落后 |
| MemoryAgentBench | FactCon 单跳 262K | 100/100 题（1 段历史） | 18/100 · 18.00% | agentmemory | 69/100 · 69.00% | −51.00 | 落后 |
| MemoryAgentBench | FactCon 多跳 262K | 100/100 题（1 段历史） | 1/100 · 1.00% | agentmemory | 2/100 · 2.00% | −1.00 | 落后，双方正确率均低 |
| MemoryAgentBench | EventQA | 500/500 题 | 375/500 · 75.00% | BM25 | 413/500 · 82.60% | −7.60 | 落后基础线 |

原始记录：[对话与行动任务](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/sota-reference.md#L15-L33) · [ALFWorld 逐局复核](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/action-formation.md#L2336) · [FactCon 与 EventQA](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/advanced.md#L4310-L4318)

### MemoryArena 与其他历史对照 {#arena}

**Travel 有效 1 个行程组、8 位旅客；Shopping 有效 6 个购物组、36 个购买步骤。** Travel 的 SPS、PS 按旅客评估，Shopping 的 PS 按步骤评估，SR 按整组评估。同一批次的多个指标共用样本，不能把各行数量相加。SR 为零表示没有整组成功，不是没有有效样本。

Travel 使用统一预设，覆盖开发组 137。Shopping、DBBench 和 OS 是 **Advanced 历史配置**，当前统一预设在这些任务上的同条件成绩待补。

| 框架 | Benchmark / 指标 | 共同有效 / 计划 | BestMemory | 竞品 | 竞品成绩 | 差距 (pp) | 状态 |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| MemoryArena | Travel · SPS | 1/1 组 · 8/8 位旅客 | 100.00% | Hy-Memory | 87.50% | +12.50 | 领先 |
| MemoryArena | Travel · PS | 1/1 组 · 8/8 位旅客 | 62.50% | Hy-Memory | 0.00% | +62.50 | 领先 |
| MemoryArena | Travel · SR | 1/1 组 · 8/8 位旅客 | 0.00% | Hy-Memory | 0.00% | 0.00 | 均未整组成功 |
| MemoryArena | Shopping · PS | 6/6 组 · 36/36 步 | 36.94% | MAGE | 22.50% | +14.44 | 历史领先 |
| MemoryArena | Shopping · SR | 6/6 组 · 36/36 步 | 0/6 · 0.00% | MAGE | 0/6 · 0.00% | 0.00 | 均未整组成功 |
| AgentMemoryBench | DBBench | 5/5 题 | 4/5 · 80.00% | SkillNudge + streamICL | 4/5 · 80.00% | 0.00 | 历史小样持平 |
| AgentMemoryBench | OS | 20/20 题 | 19/20 · 95.00% | SkillNudge + streamICL | 19/20 · 95.00% | 0.00 | 历史小样持平 |

原始记录：[Travel 组 137](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/omni-protocol.md#L1118-L1122) · [Shopping 六组](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/sota-reference.md#L661) · [DBBench 与 OS](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/sota-reference.md#L43-L44)

## 迭代版效果对比 {#iterations}

以下均为 MemoryAgentBench 的同题实验。每行按该轮自己的基线比较，**不计入统一预设成绩**。EventQA 只取两份历史的 200 题，不能直接和上面的 500 题相减。

| 子任务 / 选配 | 共同有效 / 计划 | 同题基线 | 迭代版 | 较基线 (pp) | 对照成绩 | 较对照 (pp) | 对基线胜 / 平 / 负 |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| FactCon 单跳 32K · 片段精排 | 100/100 题（1 段历史） | 统一预设 37/100 | 95/100 | +58.00 | agentmemory 83/100 | +12.00 | 59 / 40 / 1 |
| FactCon 单跳 262K · 会话证据组装 | 100/100 题（1 段历史） | Advanced 18/100 | 93/100 | +75.00 | agentmemory 69/100 | +24.00 | 76 / 23 / 1 |
| EventQA · 片段精排 | 200/200 题（2 段历史） | 统一预设 144/200 | 148/200 | +2.00 | BM25 161/200 | −6.50 | 31 / 142 / 27 |

两项单跳实验各只覆盖一份已接触的公开历史。片段精排在 EventQA 上仍低于 BM25，不能据此切换默认配置。复核：[片段精排与原始查询](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/advanced.md#L4173-L4185) · [会话证据组装](https://github.com/bestlyg/best/blob/666e015/packages/memory/benchmarks/advanced.md#L5871)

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
