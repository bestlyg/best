# 评估与基准

[双端回归测试](./parity)检查接口和权限是否按约定工作。这里的基准评估回答另一个问题：使用真实模型时，记忆能否帮助应用答对问题或完成任务？当前效果研发以 Python 为主，不能把结果直接归到 TypeScript SDK。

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
