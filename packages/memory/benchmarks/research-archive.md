# 研究成绩归档

[产品能力榜](product-baseline.md)只接受同一冻结版本的回执。本页按原提交保留实验方法。不同模型、协议、样本量和独立程度的结果分别解释，不能把每行较高分拼成产品表现。尚在运行的研究任务按启动时的检出完成，暂停新开面向单个榜单的策略。

开发实验单列 [连续展示相邻原话](contiguous-delivery.md)、[最佳通道名次与相邻发言选材](rank-and-neighbors.md)、[工具请求与响应配对](pair-delivery.md)、[预算选材及答题退化](evaluation-tiers.md#按单位预算得分选材)、[发言人检索](speaker-retrieval.md)和[长查询分段](measured-query.md)。这些实验不并入下表。

另见[全文检索与原文区间](lexical-evidence.md)、[相对分数融合](relative-fusion.md)和[补齐首段与保护用户引用](anchor-delivery.md)。后者按两轮真实前史复核首次生效的时点，单独列出发生在此前的原生分差。

[结构化事实与更正](fact-evolution.md)另列合成检查与 LoCoMo 的两批开发小样。按生效时间消解旧值改善了结构化读取，第一人称事实附注在 10 题、7 份历史中与原文同为 9/10。没有晋升推荐配置。

[FactCon 显式原文关系](memoryagentbench-explicit-relation-dev-report.md) 的逐字谓词版本在 32K 开发历史上将多跳正确数从 30/100 提到 35/100，单跳两侧均为 97/100。冻结方案在另一份 64K 公开历史复测，原文参考文字命中从 43/100 提到 47/100，正确数从 27/100 降到 26/100，路径追加保留为研究配置。64K 历史此前已用于其他实验。

[执行经验与无标签行动记录](action-formation.md)另列 301 条真实轨迹上的合成反馈控制、空提案和 DBBench 的 5 对原生开发复验。增加行动记录从 5/5 降到 4/5，不晋升。

[多跳原文关联](evidence-chain.md)在 FactCon 262K 公开开发前 5 题核对文本路径。只交一条路径丢失了两处原先可见的参考文本，答对数没有提高。停止用单链替换原始依据。

[统一实验装配](advanced.md)还比较了两种可选整理策略。画像变化首批 1/5 对 1/5，轮换 1/5 对 2/5，轮换中全部答题输入相同。ALFWorld 条件技能 3/5 对 3/5，虽提前交付了技能，尚未带来任务收益。两项均未晋升。

[跨会话画像形成](advanced.md#跨会话自述的形成检查)用三份 LongMemEval-S 开发历史复验。单独追加跨会话整理保留原有 7 条会话内关联，新增 1 条跨会话关联。两份原话只确认同一偏好的重复表达，尚未证明新状态。

[固定候选池的交付条数对照](dialogue-delivery-limit.md)在对话开发池上验证 160 与 320 条上限。LoCoMo 完整标注由 142/178 增至 161/178，120 题原生配对中 116 对有效，两侧均为 104/116，各独胜 1 题。LongMemEval-S 的 120 题交付相同。推荐上限为 160 条。 [同预算去重复验](dialogue-delivery-limit.md#longmemeval-s-跨场景复验)在 LongMemEval-S 将完整标注从 211/218 降至 203/218，止于离线筛选。

[相邻发言的词项互补条件](rank-and-neighbors.md#相邻发言的查询词互补条件)在 LoCoMo 与 LongMemEval-S 各 120 道开发题上做离线配对。相较普通相邻策略，LoCoMo 完整覆盖由 99/119 降至 94/119，LongMemEval-S 均为 112/118。未进入原生答题验证。

[旅行历史字段组](memoryarena-travel-fields.md)在 145 次同前史回放中把已有非空计划的交付由 324/554 提到 554/554。在扩大开发配对中，20 个完整组的 145 位旅行者全部有效。推荐版、字段组、官方长上下文分别有 22、31、31 份计划完全通过，变更约束满足率分别为 78.60%、91.75%、93.11%，整组通过均为 0/20。

[旅行事实路径预算](fact-evolution.md#固定前史的原生规划配对)在 3 份不同的冻结开发前史上比较逐条与整条交付。只移除残缺路径，保留相同的完整证据。整条交付的 SPS 为 33.33%，逐条为 25.00%，1 胜 1 负 1 平，双方 PS 都是 0/3。

## 分任务研究结果

以下列出已复核的代表性高分与配对复验。开发、留出和另一协议的分数不作混排。各项预算与执行参数保留在链接的报告和版本对应的回执中。

| 场景 | 方法及范围 | BestMemory 对参照 |
| --- | --- | --- |
| PersonaMem-v2 | [多区间时间线](README.md#多区间时间线完整结果)，独立开发协议 | 73/114 对完整历史 70/114。不同于官方 MCQ 产品面板 |
| PersonaMem-v2 | [OmniMemEval 原生同题重答](omni-persona-maasv-public-dev-v1-report.md)，已暴露的 120 人各一题 | 推荐版 72/120 对 Maasv 发布上下文 70/120，差值区间 [−6.67, +10.00] 个百分点。无法证明稳定优势 |
| LoCoMo | [官方 1,540 题重排复测](omni-locomo-cachly-public-full-v1-report.md)，10 份完整历史 | 固定协议补跑后 1,316/1,514 对 cachly 发布上下文 1,337/1,514。缺共同判分 26 对，按历史重抽区间跨零 |
| LoCoMo | [交叉编码重排](omni-locomo-rerank-holdout-v3-report.md) | 110/118 对混合检索 104/118。[公开上下文比较](omni-locomo-cachly-public-holdout-v1-report.md)为 109/120 对 108/120 |
| LongMemEval-S | [短来源完整交付，120 份开发历史](lexical-evidence.md#修订版在-longmemeval-s-的-120-题原生对照) | 实验版 110/120 对推荐版 109/120。上下文变化的 43 题 40 对 41，两次胜出都来自相同输入，不晋升 |
| LongMemEval-S | [全文优先，120 份开发历史复跑](lexical-evidence.md#longmemeval-s-全池复跑) | 全文优先和推荐版均为 109/119。选材发生变化的 65 题上，全文优先 0 胜 1 负 |
| LongMemEval-S | [500 题混合召回复测](omni-longmemeval-s-maasv-public-full-v1-report.md) | 456/490 对 Maasv 457/490，10 对无效。[隔离复验](omni-longmem-maasv-reserve-v4-report.md)为 96/108 对 102/108。[普通重排和融合重排](omni-longmem-fused-rerank-dev-v1-report.md)为 112/119 对 109/119，先行顺序不均衡 |
| MemoryAgentBench | [EventQA 64K 分批选择](memoryagentbench-model-passages-dev-report.md)，[完整长度全量](memoryagentbench-eventqa-full-500-v1-report.md) | 分批 120/120 对单批 118/120。另一配置全长 407/500 对 BM25 412/500 |
| MemoryAgentBench | [EventQA 全文优先，完整长度](lexical-evidence.md#eventqa-完整长度原生-500-题)，五份公开历史 | 开发插件 453/500，同轮推荐版 410/500、BM25 414/500。五组均有净增益，未独立验证 |
| MemoryAgentBench | [InfBench 摘要](memoryagentbench-infbench-summary-transfer-v1-report.md) | 原生 F1 7.80% 对 BM25 7.38%，100 对，低于公开参考 |
| AgentMemoryBench | [DBBench 动作示例](agentbench-db-examples-dev-report.md)与[常规 Shell 反馈](agentbench-os-feedback-dev-v1-report.md) | DB 开发 113/151 对 106/151。Shell 开发 135/150 对 131/150，[留出](native-holdout-20261212.md)均 82/143 |
| AgentMemoryBench | [ALFWorld 成功示例](agentbench-alfworld-examples-dev-report.md) | 开发 97/120 对 SkillNudge 83/120。冻结复验 84/109 对 75/109 |
| MemoryArena | [Travel 与 WebShop](sota-reference.md#memoryarena) | 旅行逐人 43/145 对 40/145。购物 90 组共 540 步，双方组级 SR 均 0。不能把步数当独立组数 |
| MemoryArena | [渐进搜索区间召回](memoryarena-search-spans-dev-report.md)，108 组、795 步 | 末题 43/108 对 BM25 45/108。两臂有 390 步采用了与官方不同的答案提取规则，不能用于 SOTA 验收 |
| MemoryArena | [推理时仅交付正文](#数学与物理仅交付正文)，30 篇、217 对 | 末题 6/30 对长上下文 7/30，论文等权 PS 0.28014 对 0.30322。平均外层记忆短 88.76%，会话耗时更长 |

## 数学与物理仅交付正文

2026 年 12 月 14 日在 14 服务器结算 [7d1349e](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7d1349e860464f0c746d994ba9e78f4588ffa922) 的 `hybrid-body` 研究轮。**缩短了交付内容，未取得稳定的任务收益。** 保留为可选插件实验。[产品 v1](product-baseline.md#memoryarena-数学与物理开发复核) 使用另一套检索、预算和交付配置，结果分开归档。

双方使用 `qwen38_27b_junlian_tp4`、同一原生环境与裁判。关闭思考，动作温度 0、裁判温度 1，推理工具输出上限 32,768 token。每篇从空历史开始，双方各自执行完整任务链。长上下文和候选的记忆上限均为 120,000 token。候选另限 1,000,000 字符、160 条。按[原始方案](omni-protocol.md#保留任务与回答隔离追加的工具记录)完整写入工具观察、建立索引，在交付时截去追加的工具附录，保留原任务与回答。此轮与[此前的完整来源轮](memoryarena-math-physics-full-dev-report.md)分别生成回答和判分，不能用跨轮分差归因插件。

| 范围 | 论文 / 有效会话 | 长上下文 SR | 候选 SR | 长上下文 PS | 候选 PS | 长上下文 / 候选答对会话 | PS 差的描述性 95% 区间 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 数学 | 20 / 172 | 2/20 | 4/20 | 0.20220 | 0.24272 | 36 / 38 | [−0.04522, +0.13901] |
| 物理 | 10 / 45 | 5/10 | 2/10 | 0.50528 | 0.35500 | 19 / 14 | [−0.40139, +0.05778] |
| 联合 | 30 / 217 | 7/30 | 6/30 | 0.30322 | 0.28014 | 55 / 52 | [−0.13081, +0.07642] |

SR 统计每篇末题是否答对。PS 先计算各篇正确率，再对论文等权平均。以论文为单位，用 [group_interval](product_report.py) 按候选减对照的单篇差重抽 10,000 次，联合 SR 差的区间为 [−0.20000, +0.13333]。末题共同答对 3 篇，候选独胜 3 篇、独负 4 篇，20 篇都没答对。按会话统计，两侧共同答对 35 次，候选独胜 17 次、独负 20 次，均未通过 145 次。无历史的首题已有 5 篇判分不同，后续 187 个会话各答对 42、40 次。未删去首题或分歧轨迹。

| 方法 | 原生平均记忆长度 | 完整外层平均长度 | 正文峰值 | 原生字段截短 | 平均会话秒数 | 推理工具记录 / 带错误字段 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 长上下文 | 14,969.25 | 32,156.84 | 120,000 | 75/217 | 157.48 | 364 / 17 |
| 仅交付正文 | 3,614.31 | 3,614.31 | 16,885 | 0/217 | 183.22 | 394 / 10 |

长度单位为原生分词器 token。完整外层均值取 `action_audit.full_tokens` 每篇均值的平均，正文峰值取 `body_tokens` 最大值。原生字段遇到[嵌套记忆标签](memoryarena-math-physics-full-dev-report.md#嵌套工具历史对长度统计的影响)会提前截断。工具记录按已核验的 `actions.json` 中每条 `action.tool_trace` 计数。带错误字段的记录均有返回值，未丢弃。旧版未记录完整 HTTP 重试和独立召回耗时，工具记录数不能当作总调用量，会话耗时也不能当作检索延迟。

本轮 217/217 对有效，60 次论文单侧运行均一次完成，恢复重放动作 0 个。原生复核验证 434 个动作及判分。沿用已反复开发的面板，物理单项少于 100 对，未打开预留数据。[历史重合](evaluation-tiers.md#不同论文中的重复子题)限制依然存在。

在 14 上按下列命令重放原件。自动复核目录为 `$R-audit`，独立重放为 `$R-replay-X262H6TO`。原始回执 SHA-256 为 `cc2610a64d73b2732e8bfc03eb2da9e5b9f2769e580213098588b267e66b00ba`，两个合并结果均为 `cd04146eed22df4661e5835c82eabc27665d8feb48594b1a24f12cda761898d0`。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-7d1349e860"
R="$B/receipts/memoryarena-math-physics-body-dev-v1"
OUT=$(mktemp -d "$R-replay-XXXXXXXX")
D="$B/data/memoryarena-da1a37c8"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export PYTHONPATH="src:benchmarks:$B/arena-deps" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/omni-venv/bin/python" benchmarks/merge_memoryarena_shards.py \
  --task math --upstream "$B/upstream/MemoryArena" --dataset "$D/formal_reasoning_math/data.jsonl" \
  --physics-dataset "$D/formal_reasoning_phys/data.jsonl" \
  --panel "$B/receipts/memoryarena-math-physics-panels-v1.json" \
  --split dev --receipt "$R.json" --output "$OUT/merge.json"
cmp "$R-audit/merge.json" "$OUT/merge.json"
sha256sum "$R.json" "$OUT/merge.json"
```

## 2026-12-13 原版本补充记录

### 只复核新增片段

运行提交 `cf64e27622ecb952c53b410ad00ed97d1b685038`，两臂为 `hybrid-expanded-compose` 和 `hybrid-additions-compose`。两个 32K 任务复用已调试历史，正式有效题数各为 100。每侧各先行 50 题。每组 200 个原生判分和 200 次检索重建通过，取回 4 个原始超时对的过程由 `fe7afa4` 的补跑审计核对。初选决定共享，额外调用只来自新增片段复核。

| 开发面板 | 保留原对 / 补回 | 初选扩展 → 新增复核 | 候选独赢 / 独输 | 交付改变 | 召回中位数 ms | 额外调用 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FactCon 多跳 | 99 / 1 | 28 → 29 | 2 / 1 | 14 | 456.41 → 996.49 | 98 |
| FactCon 单跳 | 97 / 3 | 97 → 97 | 0 / 0 | 6 | 357.50 → 822.44 | 97 |

精确 McNemar p 均为 1。保留为研究结果。此前预登记的 EventQA 128K 迁移实验只完成面板预检，按统一产品基线优先的决定停止启动。此前[对全部片段复核](memoryagentbench-reviewed-support-dev-report.md)的结果单列。

在 14 上，回执前缀为 `memoryagentbench-factcon-{mh,sh}32k-additions-dev-v1`。原始、初始审计、补跑、补跑审计和恢复核对五份文件均保留。下表列出补跑后的文件 SHA-256。

| 文件 | 多跳 mh | 单跳 sh |
| --- | --- | --- |
| `-retry.json` | `784f48af99734e8bfddc012591fe774ba872285d4de3d3a42fc06fed8ff0a03b` | `811c96f826e65c84416d14f1c46b43f9cf730b472e4463ebab95be9b54853153` |
| `-retry-audit.json` | `e4562af80ef0d935a1ec98d44b12d0e1c6daeb8ce7250bd7066ef9bc098e8f38` | `43b955e6a541169ebe9a10ca9d7debef7f4edc873c9d59617a452a6c261b15d0` |
| `-retry-check.json` | `8979ab2301c72e70c20a1c56491ce6590b91cd3b1a8f9d35af7d6f6195a00b8d` | `45cb8c6c8ac71ce71951071169ef5cef661b7ed7add29228f63f689d2123f98e` |

### 交付实验与任务经验

| 版本与文件 | 原始比较和有效分母 | 回放 |
| --- | --- | --- |
| `6358b2586b`，`omni-locomo-delivery-neighbors-1024-dev-v1.json` | 8 组历史，113/120 对有效。重排 99，邻居交付 100，候选独赢 3、独输 2 | 237 份上下文和 232 个判分 |
| `f2c5eaecd1`，`omni-locomo-delivery-session-paired-dev-v1.json` | 8 组历史，116/120 对有效。邻居交付 102，会话交付 99，候选独赢 2、独输 5 | 236 份上下文和 233 个判分，复核 118 次共享选择 |
| `d7d9491a90`，`omni-longmemeval-s-delivery-rerank-dev-v1.json` | 120 份历史，120/120 对有效。重排 112，追加交付筛选 110 | 240 份上下文和 240 个判分 |
| `alfworld-feedback-examples-holdout-v1.json` | 场景隔离复验 109/109 对有效，冻结开发期记忆，最多三条成功示例，预算 24,000，limit 20。BestMemory 84 对 SkillNudge 75，独赢 22、独输 13 | 官方原生轨迹和 120 次开发形成请求均已重建，核验 109 次查询。该面板曾用于其他实验 |

这里的会话交付含历史研究配置及模型选择。它和仅改变可靠顺序的 SDK 单因素消融不同，后者尚未启动。DBBench 两次跨环境工具正文不一致的回放单独保留，严格复核通过前不计入成绩。原始文件保存在 14 的 `$HOME/best-memory-eval/receipts`。

## DBBench 原生回放的差异与复验

两次实验均使用原有研究配置。保留第一次整轮失败日志、后续隔离回放和原始配对文件，不将局部成功视为整轮复核通过。

- `agentbench-db-support-budget-dev-v1.json` 在 151 张任务记录中有 148 对原始布尔判分，首次严格回放在任务 243 的工具输出处中断。改用每对一次独立 MySQL 实例，整轮在任务 198 的第 7 号消息处中断。单独重放上述两题能逐字复算各自 5 和 6 个动作，只用于说明环境差异。
- `agentbench-db-examples-holdout-v1.json` 记录 149 题，其中 146 对有原始布尔判分。首次回放在任务 76 的第 3 号消息处失败。诊断版本 `36f94db` 对该臂独立重放，发现包含二进制列的 6 行元数据在行内容、列类型和重复次数上相同，行序不同。严格回放拒绝该次观测。[逐对创建独立实例的整轮复验](agentbench-db-examples-dev-report.md#跨表冻结复验)已核验全部 295 条有评分的轨迹和 1,313 个动作。BestMemory 111/146，SkillNudge 116/146。

`replay_dbbench.py` 的行序识别仅对完整、可按原始表示往返解析的结果生效。只允许字节字面量形式的 `bytearray`。不执行表达式，不放行截断、类型变化、重复次数差异，也不通过排序改写回执。产品运行器、模型、官方工具及计分不受此诊断变更影响。

## WebShop 共享首步的研究复验

2026-12-13，14 服务器。[运行与原生复核命令](omni-protocol.md#购物任务中的同起点配对与重复状态)锁定运行提交 `395d849fa0910475f8933555bfba0799dbabc991` 与复核提交 `f74b8f0ae4b409065c83e8579e17f01daf514a05`。38 个 SDK 模块与运行器的摘要均与回执相符。这里的正文上限为 2,000,000 字符，160 条，传输上限 120,000 token，和统一推荐版的预算不同。

90 个完整组来自三个商品类别，全部共同有效，无补跑。首件商品在两侧执行完全相同的交互，90 组输入及动作均一致。此后双方分别执行自己的后五步，共 450 个非共享配对步骤。按官方口径算六步进度，另按预登记协议单独观察后五步。

| 方法 | 整组 SR | 六步 PS | 首步 PS | 后五步 PS | 成功步数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生 long_context | 0 | 0.25395 | 0.46111 | 0.21252 | 117/540 |
| BestMemory 连续操作去重 | 0 | 0.25567 | 0.46111 | 0.21458 | 116/540 |

后五步平均进度差 +0.00207，32 组提高、31 组降低、27 组持平。用 [group_interval](product_report.py) 按完整组等权重抽样 10,000 次，种子 20261213，95% 区间为 [−0.04022, +0.04393]。改按三个类别重抽，区间为 [−0.05544, +0.05733]。两个区间均跨零，不能据此判断得分稳定提高。

复核读取了 1,260 份日志，核对 1,044 条首件动作、1,080 次记忆请求和 1,080 个奖励。用原属性判定复算奖励，未重新采样裁判。只在 BestMemory 本侧的同一历史上重放，450 次后续交付的正文都变短，总字符数从 31,511,503 降至 17,497,419，减少 **44.47%**。该数字只证明正文缩短，不代表端到端延迟或模型调用量同幅减少。原始回执没有完整的召回延迟和请求尝试计数。

本轮达到原研究协议的复验触发条件。按暂停新增专项实验的决定，暂不启用此前已在其他研究中使用过的 60 个类别隔离组。统一推荐版 WebShop 仍按原版本独立运行。

| 14 上的原件（相对于 `$HOME/best-memory-eval/receipts`） | SHA-256 |
| --- | --- |
| `memoryarena-shopping-transitions-dev-v1.json` | `76fd1e482d08a82ec9a1062c477e778655dc0a1a02c99317797cddd1cefddbbf` |
| `memoryarena-shopping-transitions-dev-v1-audit.json` | `b723d61ee76a2070e59168620da9828d943dd23e5592aaab8b5ec50bad189c06` |

## InfBench 摘要分组复测未达到门槛

2026-12-13，研究版本 `45bf387` 在 99 份历史的 100 题上比较 `ordered-tree` 与 `balanced-tree`。两边各有 4 次 API 超时，落在不同题上。原生裁判记录复核了 192 个可判分结果，只有 92 对共同有效。汇总器按预设的 100 对门槛报错退出，不能用各自的 96 个结果分别算分后比较。按原版本结案，不补跑，不纳入研究最佳成绩或产品榜。

原件位于 14 的 `$HOME/best-memory-eval/receipts`。文件 `memoryagentbench-infbench-summary-balanced-grouping-repeat-v1.json` 的 SHA-256 为 `e497d308467fc1577556d3997118962b3661b914c0dd5abd505ab27d6129aaa3`。未通过分母门槛的 `-audit.json` 文件摘要为 `ee6f675bbc80b06bad43f7920a4ded36945cecae0ae263e65b4630010f14bbf9`。
