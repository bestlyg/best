# ALFWorld 独立创建技能开发轮 v2

2026-12-12 在 14 服务器完成 120 个同序在线游戏。BestMemory 使用执行反馈形成新技能，关闭对已有技能的修订。两臂各自根据先前轨迹积累记忆。

| 方法 | 完成游戏 | 成功率 | 每局耗时中位数 | 动作步数中位数 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 91/120 | 75.83% | 21.01 秒 | 10 |
| 原生 SkillNudge | 81/120 | 67.50% | 27.25 秒 | 11 |

两侧都成功 81 局，只有 BestMemory 成功 10 局，只有 SkillNudge 成功 0 局，两侧都失败 29 局。配对差 +8.33 个百分点。双侧精确 McNemar p=0.00195，仅作描述。在线积累使相邻游戏存在依赖，结果还受执行顺序影响。

## 能确认什么

- 按冻结次序核对了 120 个游戏、官方任务文件、基线资源、运行器和 BestMemory 源码摘要。禁用模型生成后依次重放 120 份形成响应，逐次校验请求指纹和消费位置，恢复了 120 条经历及 240 条当前技能，操作均为创建。该重放验证形成路径，游戏成绩取自原始运行。
- 同提交的允许修订组在完成 71 局后遇到无效操作，未达到配对要求。不同轮次即便面板相同，基线也会波动。不能用本轮和[上轮](agentbench-alfworld-layered-dev-v1-report.md)的分差估计修订的效果。
- v3 双臂均使用提交 `642b23575d972da56889a7d11a0af6ed60c17f38` 的结构化生成约束。两个开发回执的协议仅 `allow_revisions` 不同。关闭修订也改变了支持记录可用的名额，比较对象是两套完整策略。本报告不合并 v3 成绩，也不代表独立留出或公开榜单成绩。

## 复现

冻结提交 `9f77bf7511e5e02db8d1b42f2849de28f5e7aa76`。按 [ALFWorld 原生运行说明](README.md) 使用 `qwen38_27b_junlian_tp4`，参数为 `--split train_valid --seed alfworld-online-v1 --count 120 --baseline skill_nudge --memory-profile trajectory-feedback --formation-max-tokens 4096 --no-allow-revisions --budget 24000 --limit 20`。重新运行使用新输出路径。

| 14 服务器 $HOME/best-memory-eval 下的文件 | SHA-256 |
| --- | --- |
| receipts/alfworld-feedback-independent-dev-v2.json | `302cfc6cdd80adde2b6a665792f28781c74b4af5892eb2405f97642be6c2c525` |
| logs/alfworld-feedback-independent-dev-v2.log | `62cffb3249b1a11bc823a40698c7fa8c6bc3c3c799d3a47616d9437716bca070` |

## 独立创建技能 v3

冻结提交 `642b23575d972da56889a7d11a0af6ed60c17f38`。在 14 上使用与 v2 相同的面板与参数，设置 `--no-allow-revisions`。每局双方完成后分别从自己的轨迹学习。BestMemory 始终在同局先执行。顺序依赖和在线记忆积累会影响解释。

| 方法 | 完成游戏 | 成功率 | 每局耗时中位数 | 动作步数中位数 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 93/120 | 77.50% | 18.95 秒 | 9.5 |
| 原生 SkillNudge | 81/120 | 67.50% | 22.73 秒 | 11.5 |

共同成功 78 局，BestMemory 单独成功 15 局，SkillNudge 单独成功 3 局，双方均失败 24 局。差值 +10 个百分点，逐游戏双侧精确 McNemar p=0.00754，仅作描述。失败均为达到任务步数上限。两轮使用同一开发面板，不能累计为 240 个独立游戏，也不能用 v2 和 v3 的分数差单独估计生成约束的作用。

核对了官方任务和基线文件、运行入口、适配器、引擎源码、120 条原生日志及顺序。关闭模型调用后按每局反馈重放 120 份形成响应，请求指纹和消费位置全部匹配，恢复 120 条经历和 284 条当前技能。没有重新执行游戏。

| 14 服务器文件 | SHA-256 |
| --- | --- |
| receipts/alfworld-feedback-independent-dev-v3.json | `2eab78670099f67f19fd63e180c6d10ad5d490da27a6bcb8487bec6e199251e9` |
| logs/alfworld-feedback-independent-dev-v3.log | `ef52e915eb1e7b489268ab4936d2f774932c45558a5975f540846a9436019920` |

同提交的复验使用 `--split new_std --count 109 --training-receipt "$B/receipts/alfworld-feedback-independent-dev-v3.json"`，写入 `alfworld-feedback-independent-holdout-v3.json`。沿用 `PYTHONPATH="src:$B/dbbench-skillnudge-deps"` 与 dbbench-venv。启动前核对训练和留出场景互斥。两侧均冻结训练状态。该面板曾用于其他协议，独立性限于本轮开发与复验之间的场景隔离。

### 场景隔离留出 v3

| 方法 | 成功局数 | 成功率 | 每局耗时中位数 | 动作步数中位数 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 90/109 | 82.57% | 19.83 秒 | 9 |
| 原生 SkillNudge | 83/109 | 76.15% | 22.31 秒 | 9 |

共同成功 82 局，共同失败 18 局，BestMemory 独胜 8 局、独负 1 局。相差 +6.42 个百分点，逐局双侧精确 McNemar p=0.0390625。失败均为达到任务步数上限。两臂使用相同的模型 qwen38_27b_junlian_tp4，BestMemory 在每局先执行，耗时包含在线动作推理，不能解释为纯召回延迟。

在 14 服务器按上节版本核对任务、原生基线、引擎和运行器文件。使用官方路径提取场景编号，训练与留出无交集。重新生成任务顺序，将 109 条按局日志与回执逐条匹配。核对训练回执 SHA-256 和冻结的 SkillNudge 状态，确认留出没有生成新记忆。离线重放训练期 120 份形成响应并核对请求，恢复 120 条经历和 284 条技能。该版本的双臂判分记录包括判定和状态，缺少完整环境结果对象。此次复核未重新执行游戏。

这次结果支持冻结后的独立创建策略在该场景集上优于本轮基线。由于同一面板曾用于其他协议，且同一场景的多局可能相关，逐局 p 值只作描述。该结果不能证明超过公开榜单或跨环境泛化，也不验证下节的修订策略。

| 14 服务器文件 | SHA-256 |
| --- | --- |
| receipts/alfworld-feedback-independent-holdout-v3.json | `98026a70ab852c8ce94481f41e310a109a930455a0649aabe0248977ae9265f6` |
| logs/alfworld-feedback-independent-holdout-v3-run.log | `1310da690fd6998509ead878dc5a6f7b3f38aad7dfe2c6df519840ff2d780ca8` |

## 修订实验中断与新轮次

v3 允许修订组在已完成 55 局后两次遇到未闭合的 JSON 字符串。原始及副本回执 `alfworld-feedback-revisable-dev-v3.json`、`alfworld-feedback-revisable-dev-v3-retry.json` 的 SHA-256 均为 `6938b454f3e61bb04febf6afa692bec8359a797eab2bda25e5bdee0058339f39`。其中 2 次创建、16 次扩写，最长一条正文达 15,193 字符。没有停止原因记录，无法确认截断原因。保留失败回执，不纳入完整比较。

v4 在 `1dbaaf6bf911cc10ffcfeff856ef722812e22a54` 从空记忆开始。沿用本页开发顺序和 SkillNudge 对照，将 `--no-allow-revisions` 替换为 `--allow-revisions --max-revision-target-chars 2048`，输出 `alfworld-feedback-bounded-dev-v4.json`。这是[旧记录参与修订的长度上限](../docs/guides/formation.md#限制单条旧记录参与自动修订的长度)，不改变动作提示和原生评分。该版本保存形成前的游戏检查点。

## 有界修订 v4

| 方法 | 成功局数 | 成功率 | 每局耗时中位数 | 动作步数中位数 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 78/120 | 65.00% | 20.89 秒 | 11 |
| 原生 SkillNudge | 80/120 | 66.67% | 25.25 秒 | 13 |

共同成功 70 局，BestMemory 单独成功 8 局、单独失败 10 局，共同失败 32 局。差值 −1.67 个百分点，双侧精确 McNemar p=0.8145。在线记忆随顺序变化，该统计只作描述。两侧在每局结束后各自学习，BestMemory 在同局先执行。开发结果没有显示本配置优于本轮基线，不将其提升为默认策略。

已对照 120 条成对日志，核对官方文件、基线、运行器、引擎、任务顺序以及 240 份原生结果。官方 `src/server/tasks/alfworld/task.py` 的 `calculate_overall` 按最终 `result == 1` 计成功。第 82 局（索引 2156）出现过无工具调用，环境允许后续继续，最终成功，状态仍为 `AGENT_VALIDATION_FAILED`。若改用 `COMPLETED` 计数，会漏掉这局。

关闭模型后按原顺序重放全部 120 份形成响应，请求指纹及消费位置匹配，恢复 120 条经历、18 条当前技能。99 局没有提案，其余共 18 次创建、6 次扩写、3 次纠正。最长提案正文 1,520 字符，未触及旧记录准入上限 2,048 字符。这轮顺利完成不能证明上限消除了旧版中断，也不能把与 v3 的分差归因于该参数。各轮共用开发面板，不累加样本。

| 14 服务器文件 | SHA-256 |
| --- | --- |
| receipts/alfworld-feedback-bounded-dev-v4.json | `46d8412e1986673b269959c9f01d364fec49c599477b96f7412428fba1a28eee` |
| logs/alfworld-feedback-bounded-dev-v4.log | `a05a2c38d595aa0e1cd944e398d075ef8a1df39c9b624c6dd0b726a6ba760146` |

## 双方平衡先行复测

2026-12-12 在 14 上按[复测协议](omni-protocol.md#alfworld-双方平衡先行)完成 120 局在线开发题。冻结提交 `f27227b77606e77cba46c021f7efb90ad9dbc017`，模型 `qwen38_27b_junlian_tp4`。两边都从空记忆出发，每局使用此前各自的轨迹，双方完成后才更新。BestMemory 只创建新技能。相同的 120 局开发题已用于之前的实验，复测不增加独立样本。

| 方法 | 成功局数 | 成功率 | 每局耗时中位数 | 动作步数中位数 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 93/120 | 77.50% | 20.19 秒 | 10 |
| 原生 SkillNudge | 89/120 | 74.17% | 26.07 秒 | 11.5 |

共同成功 86 局，BestMemory 单独成功 7 局，SkillNudge 单独成功 3 局，共同失败 24 局。双方失败均为达到任务步数上限。相差 +3.33 个百分点，双侧精确 McNemar p=0.34375。耗时包括在线动作推理。由于在线记忆使不同游戏之间存在依赖，统计量仅用于描述。

| 同局先执行的方法 | 局数 | BestMemory 成功 | SkillNudge 成功 |
| --- | ---: | ---: | ---: |
| BestMemory | 60 | 50 | 46 |
| SkillNudge | 60 | 43 | 43 |

领先的四局都来自 BestMemory 先执行的那一组。两组游戏不同，无法由该拆分推断先后顺序的因果效应。相较 v3，BestMemory 同为 93 局，SkillNudge 从 81 局变为 89 局。跨轮比较容易高估策略收益，不能据此宣称稳定领先。

逐局检查执行顺序、原生结果中的 `result`、步数和运行日志。核对任务、基线、运行器、适配器、引擎和资源清单的摘要。禁用生成后重放 120 份形成响应，校验每局请求指纹与消费位置，恢复 120 条经历和 284 条当前技能，均为初版。未重新执行游戏。场景隔离复验使用 `--split new_std --count 109`，用下表的完整开发回执作为 `--training-receipt`，冻结两边记忆。该场景集在其他协议下用过，不能视作从未使用的测试集。

| 14 服务器文件 | SHA-256 |
| --- | --- |
| receipts/alfworld-feedback-independent-balanced-dev-v1.json | `d4e46ede193b2c23326d054a8a1f146a463e75c1fdf4a73bff24915e83006068` |
| logs/alfworld-feedback-independent-balanced-dev-v1.log | `617cf51150ab8260fe19cc372ac283d7f11c5a574937baede35a24f2489ee696` |

### 用官方环境复核历史动作

2026-12-13 在 14 上使用 [ALFWorld 动作回放](omni-protocol.md#alfworld-动作回放)复验上述平衡开发轮。120 对全部完成，240 次原生执行逐条重现了观察、动作日志、结束状态和最终奖励。

| 方法 | 助手输出次数 | 官方动作日志条数 | 重现场景成功数 |
| --- | ---: | ---: | ---: |
| BestMemory | 1361 | 1358 | 93/120 |
| 原生 SkillNudge | 1546 | 1536 | 89/120 |

记录的 2907 次助手输出中，2894 次进入官方动作日志。官方任务允许无可执行工具调用或无效调用后继续，因此两种计数需分开。回放仍为双方共同成功 86 局、单独成功 7 局对 3 局。该复核使用已有输出，不包含新的推理，不增加独立样本量，也不能据此认定换一次模型采样仍有相同收益。

回放脚本冻结在 `8f7cd2475de52b58af086127b1c4fab20cc12668`。输入为上表 `d4e46ede…` 对应的开发回执。输出 `receipts/alfworld-feedback-independent-balanced-dev-v1-replay.json` 的 SHA-256 为 `b043c21f7a3064594710c7e9f091a6539d72f80d84603893512c74aa360011ce`。

### 平衡先行的场景隔离留出

2026-12-13 在 14 服务器完成 109 对。沿用[平衡先行开发轮](#双方平衡先行复测)的提交 `f27227b77606e77cba46c021f7efb90ad9dbc017`、模型和设置，使用 `--split new_std --count 109` 和完整的 120 局开发回执。官方训练和留出场景互斥，两边均冻结记忆。该留出面板在早先实验中用过，不构成新的独立样本。

| 方法 | 成功局数 | 成功率 | 每局耗时中位数 | 原生动作步数中位数 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 87/109 | 79.82% | 17.16 秒 | 9 |
| 原生 SkillNudge | 86/109 | 78.90% | 18.10 秒 | 9 |

双方共同成功 83 局，共同失败 19 局。BestMemory 单独成功 4 局，SkillNudge 单独成功 3 局。配对差 +0.92 个百分点，逐游戏双侧精确 McNemar p=1。BestMemory 失败中有 21 局达到步数上限、1 局原生状态为无效动作。SkillNudge 失败的 23 局均达到步数上限。

| 同局先执行的方法 | 局数 | BestMemory 成功 | SkillNudge 成功 |
| --- | ---: | ---: | ---: |
| BestMemory | 55 | 46 | 44 |
| SkillNudge | 54 | 41 | 42 |

**本次只多成功 1 局，未能确认稳定优势。** 对比[固定顺序的 v3](#场景隔离留出-v3)，差距从 7 局变为 1 局。复测重新运行了开发阶段，回答与训练得到的技能都可能变化。分组也包含不同游戏，不能把差异单独归因于出场顺序。

逐行核对 109 条运行日志的游戏、两侧顺序与结果。训练回执 SHA-256 为 `d4e46ede193b2c23326d054a8a1f146a463e75c1fdf4a73bff24915e83006068`。基线快照与训练终点一致，留出没有新形成输出。核对引擎、适配器、运行器、官方任务、基线和 worker 指纹后，按[动作回放协议](omni-protocol.md#alfworld-动作回放)重新执行 218 条轨迹，原生观察、日志、状态和结果全部一致。BestMemory 的 1200 次助手输出对应 1183 条动作日志，SkillNudge 的 1205 次对应 1205 条。耗时取自在线执行，回放不请求模型。

| 14 服务器文件 | SHA-256 |
| --- | --- |
| receipts/alfworld-feedback-independent-balanced-holdout-v1.json | `601db53d1cb7e957eca076701dec18a911949a6c7d1bb853abdd230618624161` |
| receipts/alfworld-feedback-independent-balanced-holdout-v1-replay.json | `4b2aee471206a97a6ea1def3878753fef26dbfcd07e54a6d1d1cd2dc52c337fa` |
| logs/alfworld-feedback-independent-balanced-holdout-v1.log | `ef2c1d80448c8d037b9a4ca05e1d1495ae8b5412175c11672c92bc7b86910dff` |
