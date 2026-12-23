# 远程开发面板 v1 评估

2026-12-11，远程服务器 T440-14 已完成分块时间线（`chunked-timeline`）与完整上下文的第一轮 240 题配对评估。后续候选使用本轮远程回执作为固定对照。

## 评估协议

- 源码提交 `436ca1b36214993efbecb839958a14ea37ee810b`。
- Ubuntu Linux x86_64，内核 5.15.0-139-generic，Python 3.12.13。
- OpenAI 1.109.1，HTTPX 0.29.0，NumPy 2.4.1，ONNX Runtime 1.20.1，tokenizers 0.22.2。
- 两组答题均使用 `qwen38_27b_junlian_tp4`，原生 thinking，最多 8192 输出 token。LoCoMo 使用同一模型判分，裁判关闭 thinking，最多 256 输出 token。
- 分块时间线使用 InMemory 存储、E5 向量与原始证据区间，滑窗 800 字符、重叠 160 字符，每来源一个最高相关分块，召回预算 90000 字符、最多 400 个证据。
- [固定开发面板](dev-panel-v1.json) 包含 PersonaMem-v2 val 120 道题（44 位独立 val-only 用户）与 AgentMemoryBench LoCoMo 120 道题。两个方法共享可见历史、问题和答案生成设置。PersonaMem 的选项只进入最后答题阶段。
- 在同一远程服务器上，所有历史指纹、面板顺序及模型资产均已校验。31 项单元测试、Ruff 及 MyPy 已通过。第二开发面板的 240 道题及独立用户也已校验，尚未评分。

## 配对结果

| 基准 | 有效配对 | BestMemory | 完整上下文 | 净提升 | 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 117/120 | 76/117（64.96%） | 68/117（58.12%） | +6.84 pp | 13 / 5 |
| LoCoMo | 120/120 | 99/120（82.50%） | 97/120（80.83%） | +1.67 pp | 6 / 4 |

PersonaMem 有三道完整上下文答题发生 RuntimeError，配对统计排除这些题。两个基准均超过 100 道共同有效题。

[Reglos v2 公开表格](https://arxiv.org/html/2611.06049v2) 中同名 Qwen3.8-27B 写入与回答配置的参考分数为 PersonaMem-v2 67.7%、LoCoMo 87.2%。其评判模型、题面和完整评估协议与本轮存在差异。当前结果尚无足够证据宣称达到公开 SOTA。下一步在同一面板依次评估跨来源区间预算、语境分块、Qwen3 Embedding；选型后使用第二开发面板和冻结最终留出独立验证。

## 复现

将本报告附带的 `dev-panel-v1.json` 放到 `$EVAL_ROOT/data/remote-panel-v1.json`，从远程固定源码目录运行以下命令，实际数据及模型目录按部署环境设置。`BEST_MEMORY_API_KEY` 由运行时提供。

```sh
PYTHONPATH=src python benchmarks/compare.py \
  --persona "$EVAL_ROOT/data/persona-v1" \
  --ledger "$EVAL_ROOT/data/official-val-ledger.json" \
  --persona-split val --agentbench "$EVAL_ROOT/data/agentmemorybench" \
  --seed best-memory-val-v1 --count 120 \
  --locomo-panel "$EVAL_ROOT/data/remote-panel-v1.json" \
  --profile chunked-timeline \
  --embedding-dir "$EVAL_ROOT/models/multilingual-e5-small" \
  --budget 90000 --limit 400 --answer-thinking --answer-max-tokens 8192 \
  --concurrency 2 --output "$EVAL_ROOT/receipts/remote-v1-chunked-timeline-native-thinking.json" \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4
```

后续候选增加 `--reuse-baseline "$EVAL_ROOT/receipts/remote-v1-chunked-timeline-native-thinking.json"` 并替换 profile、模型目录和输出文件。评分使用同一有效题集合。使用同源码版本的回执时，可运行附带的 [paired_panel_report.py](paired_panel_report.py)，按顺序传入 baseline 回执、冻结面板和一个或多个候选回执。脚本校验协议与共用对照，要求每个基准至少 100 道共同有效题。实际在远程重放的报告与原统计逐字节一致。原始回执保留逐题结果及证据引用，以下为远程 `$HOME/best-memory-eval` 目录中的可审计文件指纹。

| 文件 | SHA-256 |
| --- | --- |
| `data/remote-panel-v1.json` | `269668178a49caceabe74d1bf2b967e23c50182de5e6f8cdb6ea537af7d9493b` |
| `receipts/remote-environment-v1.json` | `62b8f6329359b46a0fe4cd8b7efe19563a55f1645439ac83e1915db4f2be6270` |
| `receipts/remote-v1-chunked-timeline-native-thinking.json` | `6179ca332b2eebe25338da0e8c46b52d543ffd0d415a20665b23f79bfe8e0952` |
| `receipts/remote-v1-chunked-timeline-summary.json` | `6909a3ff98a65d02106995e95093e706455ae84418359ac5e78d2f5c763d8ac0` |
| `scripts/paired-panel-report.py` | `4490fb2206033e8d79411a4a14066f0af5a039dd47a595c4279c69a737825bf0` |

本轮的其他产品直接对照与官方完整任务覆盖仍待远程运行。此前本地结果保留在历史评估记录中。

## 候选一：跨来源区间预算

2026-12-11，远程运行 `coverage-span-timeline` 完成同一面板 240 道题，和分块时间线有 237 道共同有效题。本轮保留 E5、滑窗和答题协议，每来源最多三个向量命中区间，通过 `CoverageSpanSelector` 优先为各来源分配最高相关区间，再使用剩余预算追加片段。

| 基准 | 共同有效题 | 跨来源区间 | 原分块时间线 | 差值 | 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 117 | 70/117（59.83%） | 76/117（64.96%） | -5.13 pp | 5 / 11 |
| LoCoMo | 120 | 99/120（82.50%） | 99/120（82.50%） | 0.00 pp | 1 / 1 |

与完整上下文相比，该候选 Persona +1.71 pp，LoCoMo +1.67 pp。没有证据支持将它替换为默认方案。

通过开发面板的 `coverage.py` 对已完成回执计算实际可映射的参考原文字符覆盖率。该诊断未参与记忆形成、召回、生成或最终留出。

| 基准 | 可映射题 | 原分块时间线 | 跨来源区间 |
| --- | ---: | ---: | ---: |
| PersonaMem-v2 | 107 | 89.52% | 91.39% |
| LoCoMo | 119 | 99.92% | 100.00% |

两组参考来源的平均命中率相同（Persona 98.83%，LoCoMo 99.17%）。更多原文覆盖没有产生更高的答题准确率，后续仍需检验证据的语境信息与表示质量。下一候选为已实现的 `contextual-timeline`，无需修改回答提示或读取题目标签。

| 文件（远程 `receipts/`） | SHA-256 |
| --- | --- |
| `remote-v1-coverage-span-timeline-native-thinking.json` | `7fdeea4d2684a11bb4591c81c80fda452731c998378f92e0f16e64dcb1efd9c7` |
| `remote-v1-coverage-span-summary.json` | `2d526aa5d9cfcb40a04d33e9eb5161138c640197ea9830ceb488166bbb48c429` |
| `remote-v1-chunked-timeline-coverage.txt` | `44932cbc82cb501443495c275bfbfdea263d63ba0357191e49b9b7d9e9639757` |
| `remote-v1-coverage-span-timeline-coverage.txt` | `0d8b9a3f0a3b9614ae8ab2ba479bfc52050772b55c7bf1e3b5b161de507b5c13` |

## 候选二：语境分块

远程 `contextual-timeline` 已完成同一面板的全部 240 道题，237 道与原分块时间线共同有效。此候选只在分块编码时增加证据自身的说话人、主题、标题与时间信息，召回结果保持原文区间。

| 基准 | 共同有效题 | 语境分块 | 原分块时间线 | 差值 | 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 117 | 75/117（64.10%） | 76/117（64.96%） | -0.85 pp | 4 / 5 |
| LoCoMo | 120 | 99/120（82.50%） | 99/120（82.50%） | 0.00 pp | 3 / 3 |

与完整上下文相比，Persona +5.98 pp，LoCoMo +1.67 pp。开发面板实际原文字符覆盖率为 Persona 89.73%（107 道可映射题），LoCoMo 99.73%（119 道）。当前尚无证据证明语境分块带来稳定收益，保留原分块时间线为参考配置。

| 文件（远程 `receipts/`） | SHA-256 |
| --- | --- |
| `remote-v1-contextual-timeline-native-thinking.json` | `ca47d6473d78138f7801c6b879df0d9335ec43e586594ced88f308c0e2ee7de3` |
| `remote-v1-contextual-summary.json` | `b746a0eacd10d80c8c0fba4b4b5658d76587b8ace0bca67a1b4ed3d39ddebc78` |
| `remote-v1-contextual-timeline-coverage.txt` | `1e8af1da19fd1131ea6b4f7a2daae2ee0786f3af94f5aac06124df0c15ed610a` |

## 候选三：Qwen3 Embedding

远程 `qwen-embedding-timeline` 已完成 240 道题。候选自身有 239 道共同有效答题，其中 237 道同时满足原 E5 分块时间线的有效配对条件。唯一变量为预训练向量模型替换为 [固定 Qwen3 Embedding ONNX 快照](qwen3-embedding-0.6b.json)，模型权重与 tokenizer 的指纹已在远程核验，原生池化与查询指令保持模型卡定义。

| 基准 | 共同有效题 | Qwen3 Embedding | E5 分块时间线 | 差值 | 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 117 | 71/117（60.68%） | 76/117（64.96%） | -4.27 pp | 5 / 10 |
| LoCoMo | 120 | 100/120（83.33%） | 99/120（82.50%） | +0.83 pp | 3 / 2 |

与完整上下文相比，Persona +2.56 pp，LoCoMo +2.50 pp。Persona 实际原文字符覆盖率 89.97%，参考来源命中率 99.53%，高于 E5 的 89.52% 和 98.83%，但没有转化为准确率改善。LoCoMo 实际原文字符覆盖率 99.92%，与 E5 一致。当前不将 Qwen3 Embedding 作为通用默认方案。

| 文件（远程 `receipts/`） | SHA-256 |
| --- | --- |
| `remote-v1-qwen-embedding-timeline-native-thinking.json` | `a662286e7e7455308c5abadf5f95cd6a961c521503294394368faabf3d323268` |
| `remote-v1-qwen-embedding-summary.json` | `948286267ea4d87446954773ede6cbf7cf270f08d4d9f246944974afd0871720` |
| `remote-v1-qwen-embedding-timeline-coverage.txt` | `95e7647e7b1997ff787e8274a372d8106118a97ea4c5a8365c24a6dfd278cd8c` |

结构化派生记忆 `consolidated-timeline` 的单并发远程对照仍在进行。第二面板的独立远程基线已排队，完成 v1 后自动启动。

## 候选四：经历与派生记忆联合召回

远程 `consolidated-timeline` 已完成 240 道题。候选自身有 238 道有效配对，其中 237 道与原分块时间线同时有效。保持原始来源和向量索引，通过 `BatchModelCurator` 从已形成的经历派生知识、技能，补充其来源链及相邻证据。形成阶段只读取授权历史，原始模型形成协议和固定答题协议不因题目发生变化。

| 基准 | 共同有效题 | 联合召回 | 原分块时间线 | 差值 | 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 117 | 70/117（59.83%） | 76/117（64.96%） | -5.13 pp | 3 / 9 |
| LoCoMo | 120 | 95/120（79.17%） | 99/120（82.50%） | -3.33 pp | 6 / 10 |

与完整上下文相比，Persona +1.71 pp，LoCoMo -1.67 pp。实际原文字符覆盖率为 Persona 86.56%、LoCoMo 98.66%，两者均低于原分块时间线。该方案中派生记录占用部分召回预算；当前测试没有证明其补充的信息足以弥补原文覆盖减少。

| 文件（远程 `receipts/`） | SHA-256 |
| --- | --- |
| `remote-v1-consolidated-timeline-native-thinking.json` | `59faa76bf735161d70157daeb84e935827b9d10b4418686e3a992b11634e9e87` |
| `remote-v1-consolidated-summary.json` | `16bc92df8bd193d37336e6f940e2ab56386675853e7652a6e1873594c5e03bc4` |
| `remote-v1-consolidated-timeline-coverage.txt` | `c55acc96a6c317448fa38befec28877ce8f82bb651f87e0639954c6167597036` |

## 第一开发面板总览

以下五轮各执行 240 道题，均按同一 237 道共同有效题集合计算准确率。

| 候选 | PersonaMem-v2 | LoCoMo |
| --- | ---: | ---: |
| 完整上下文 | 58.12% | 80.83% |
| 原分块时间线 | 64.96% | 82.50% |
| 跨来源区间预算 | 59.83% | 82.50% |
| 语境分块 | 64.10% | 82.50% |
| Qwen3 Embedding | 60.68% | 83.33% |
| 经历与派生记忆联合召回 | 59.83% | 79.17% |

原 E5 分块时间线仍是两基准综合参考配置。所有候选保持同一答题与判分协议，未使用参考答案、选项或类别指导记忆形成或召回。五轮实验共计 1200 次问题评估，结果无需通过修改答题提示来解释。最终留出面板仍未评分。

[第二开发面板](dev-panel-v2.json) 的原分块时间线远程基线已启动。面板的 120 道 Persona 题来自 107 位独立 val-only 用户，LoCoMo 为 120 道未用于之前开发的题；第二面板用来验证机制在新样本上的表现。
