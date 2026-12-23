# 跨基准配对协议（2026-12-11）

新任务在迁移验收后使用 `liyigang@192.168.110.24`。`scripts/eval.py --remote` 从本机发送已提交 HEAD 的 Git bundle，远端核对提交后检出，模型令牌通过独立 SSH 标准输入注入。评估数据、权重、运行日志和结果仍位于远端 `$HOME/best-memory-eval`。14 上生成的历史回执保留原主机和依赖版本，按原协议复核。

新发起的在线主候选使用 `--candidate-preset qwen38-27b`，首次冻结显式指定 `qwen38-27b@1.0.0`。在支持共享辅助模型的原生面板上，一并冻结 Qwen 27B、Conan、alime、交付预算和实际 SDK 装配。历史命令中的 `advanced` 继续用于复现标注的提交。[当前入口与双框架验证](README.md#qwen-预设的双入口原生验证)

## 基准与评分入口

| 基准 | 上游版本 | 评估入口 |
| --- | --- | --- |
| LoCoMo | [OmniMemEval ff13e4a5](https://github.com/MemTensor/OmniMemEval/tree/ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e) | 官方 LoCoMo 数据、locomo_response、locomo_grader |
| LongMemEval-S | 同一 OmniMemEval 版本 | 官方 S-cleaned 数据、lme_response、lme_grader |
| PersonaMem-v2 | 同一 OmniMemEval 版本 | [已暴露开发题的同环境对照](#personamem-v2-已暴露开发题的同环境对照)，分别使用 Maasv 发布上下文和推荐版召回结果重新答题 |
| MemoryArena | [6cd9de14](https://github.com/ZexueHe/MemoryArena/tree/6cd9de14b71915e39ac742a20dc33785e14b6aab) | 官方 Agent、环境和任务评价，best-memory 通过原生 MemoryClient 接口接入 |
| AgentMemoryBench | [9dfda8de](https://github.com/solomoon313/AgentMemoryBench/tree/9dfda8dede15bf16518524e4614ed89344795413) | 官方离线、在线、重放、迁移和修复任务协议；从已有可复现的数据覆盖推进 |
| MemoryAgentBench | [53802608](https://github.com/HUST-AI-HYZ/MemoryAgentBench/tree/538026089d1a8a8eff05121d0db89b388f360eba) | 官方对话构造、问题格式与评分；首轮为 EventQA |

LoCoMo 的 OmniMemEval 问答评价与 AgentMemoryBench 在线 LoCoMo 评价各自独立记分。

AgentMemoryBench 在线 LoCoMo 的 `official_locomo.py` 可使用 `--memory-profile hybrid-rerank --reranker-dir "$B/models/bge-reranker-base"` 复用通用交叉编码器。索引、候选召回、原文证据预算及原生 Session 的生成和评分配置沿用 [开发轮次 v3](agentbench-native-v3-report.md)。重排仅作用于已召回的可见原文，回执记录 BGE 清单指纹。

### PersonaMem-v2 已暴露开发题的同环境对照

[2026-12-14 结果与离线复算](omni-persona-maasv-public-dev-v1-report.md)覆盖 120 个共同有效用户。推荐版答对 72 题，对照答对 70 题。两侧 240 个判分及 120 次 SDK 交付均已复核。差值区间跨零。

[运行器](omni_persona.py)冻结在 [3d32911](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/3d32911ad37ad0d1c74a6e5242f4b67d40d757c4)。这项补充对照只改变评测协议和对照来源。SDK 保持推荐配置，原有 v1、Quick、Standard 和 Full 的 Persona 面板继续使用官方完整历史对照。不同题表、不同选项顺序的结果分开报告。

- **问题和历史。** 先核对原始 [开发排除表](holdout-exclusions-v1.json)、[留出清单](holdout-panel-v1.json)、官方数据和台账。排除表中能与 benchmark 匹配的 365 题来自 167 位用户。用固定种子为每人选一道已暴露题，再按官方类别、历史长度和问题长度分层取 120 人，每人只取一题。与原留出用户无交集。只代表这些开发题，不能推断 5,000 题排名或独立泛化。
- **检索。** BestMemory 只接收完整可见对话、说话人、来源位置和原问题。按 OmniMemEval 的批次切分，过滤系统消息与空正文，保留其余消息原文。类别、选项、正确答案、对手上下文和抽样信息都不传入 SDK。14 上用上游 `ingest_session` 独立比对 1,461 个批次，共 28,025 条可见消息，角色、顺序和正文一致。对照从 [Maasv 发布归档](sota-reference.md#personamem-v2-公开检索归档)只读取检索记录，按全局题号、用户、问题和选项核对后完整回放。无法验证对端索引的完整输入和实时延迟。
- **答题和评分。** 两侧使用 [OmniMemEval ff13e4a5](https://github.com/MemTensor/OmniMemEval/tree/ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e/scripts/personamem_v2) 的 `build_options`、`pm_response` 与 `extract_choice_answer`。按 CSV 全局行号生成相同选项，调用同一个 Qwen 服务，温度 0，启用思考，输出上限 8,192 token。原生提示不改写。各先答 60 题，同题串行，不同用户并发上限为 4。答题至多请求 3 次，失败留在原分母，禁止单侧补题。
- **判定。** 只在至少 100 个共同有效用户上发布逐题差异。保留两侧已知判分、失败及调用数，按用户重抽 10,000 次，另报双侧精确 McNemar 检验。复核必须在运行提交重建 120 次 SDK 交付，并以原生问题、选项、上下文与保存的回答联合摘要重放评分。公开上下文仅比较回答阶段，不能据此宣称超过在线竞品或公开最高行 MemOS。

在 14 的 GitLab 干净检出中执行。先由宿主注入 `MODEL_ENDPOINT`，仅 `answer` 需要交互输入模型令牌。已有原件时将 `D` 设为原运行父目录，仅执行 `verify` 并把标准输出写到另一份新文件。检索输出不含历史正文，答题原件仅在远程受限目录保存。

```bash
set -eu
umask 077
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-3d32911ad3"
test "$(git rev-parse HEAD)" = 3d32911ad37ad0d1c74a6e5242f4b67d40d757c4
export PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks
P="$B/omni-venv/bin/python"
D=$(mktemp -d "$B/receipts/omni-persona-XXXXXXXX")
"$P" benchmarks/omni_persona.py retrieve --run-dir "$D/run"
"$P" benchmarks/omni_persona.py answer --run-dir "$D/run"
"$P" benchmarks/omni_persona.py verify --run-dir "$D/run" > "$D/report.json"
sha256sum "$D/run/retrieval.json" "$D/run/answers.json" "$D/report.json"
```

| 预先冻结的输入 | SHA-256 |
| --- | --- |
| 历史开发排除表 | `dd60495ff936fa11665ef30505a3bfb7cb63bd3ee35651ef28c04ffad8edf682` |
| 120 道题及历史、选项、对照检索正文和答题次序 | `52b99f25c6e601049c944407a9e02d80f048f7a92ad748b2b6a3155456d3794d` |
| 推荐配置 | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` |

## 冻结与比较

- 对话开发集每基准 120 题，独立留出 120 题。LoCoMo 以完整对话隔离，LongMemEval-S 以独立问题历史隔离。两组从相同数据指纹、固定种子生成。留出集待候选冻结后评分；LoCoMo 的历史运行可能覆盖过部分问题，因此本组留出只代表本协议下的开发分隔。
- 每组仅把实际可见的原始消息交给记忆引擎，排除问答金标、证据标签以及官方生成的事件摘要。两臂使用同一上游生成和评分函数，温度为零、模型一致、字符预算一致，双方必须都有有效布尔判分才计入共同分母。
- 初始候选为默认 SQLite 全文与 E5 混合检索。向量索引使用原始正文和角色、时间元数据，同一查询不改变答题提示。
- 对话准确率不代表 Agent 交互任务表现。MemoryArena 使用完整轨迹和原生成功、过程评价。AgentMemoryBench 各任务和模式遵循原生指标。正式验收每项至少有 100 对共同有效题，交互任务按官方任务单位计数。[Quick 和 Standard](evaluation-tiers.md) 只筛选开发改动。单纯呼叫接口或依赖安装不计入分母。
- 公开分数是方向参照。OmniMemEval 的公开快照报告 LoCoMo 90.71%（cachly）和 LongMemEval 91.20%（Maasv），其主要统一配置使用 GPT-4.1-mini 作答、GPT-4o-mini 判分，贡献者模型配置另有差异。本项目需补同环境复验高分基准及独立留出后才可确认 SOTA。

各任务的参考分数、原论文分母与目前可复现的对照入口见 [公开成绩与同环境对照](sota-reference.md)。

OmniMemEval 配对续跑使用同一冻结提交、面板、参数和回执路径。仅重新执行尚未尝试或有任一臂缺少有效官方判分的问题。重试会保留此前两臂的输出和失败原因，完整有效配对沿用原结果。新回执通过 `error_stage` 区分召回、答题和评分失败，只保存异常类型，不收集异常原文。召回成功后保留上下文指纹和已有的证据区间，评分失败时还会保留已生成答案。缺少判分时两臂仍须一起重跑。旧回执只有异常类型，不能据此判断失败阶段。

LongMemEval-S 的 500 份历史中有 13 份重复使用原始 session ID，冻结开发面板包括其中 4 份。来源适配以原始 session ID、历史内会话出现序号和消息序号共同标识每条来源，避免合并独立的会话出现位置。开发证据诊断仍按原始 session ID 统计。旧适配器的 `omni-longmemeval-s-dev-v1.json` 在 49 道尝试、48 道共同有效时中止，保留作故障记录；修复后以独立回执在同一冻结面板重跑。

LongMemEval-S 的 v1 面板按问题历史隔离。v2 曾把完整消息对象作为会话指纹。官方数据的部分消息包含 `has_answer` 标注，同一段可见对话在不同问题里可能携带不同标注。按实际输入重算后，v2 的 120 题中仅 55 题通过对 v1 全部 240 题的双向检查。v1 自身的 120 道留出中，75 道通过对 v1 开发集的检查。v1 仅作为按问题隔离的对照，v2 已中止，均不能声称通过可见答案证据隔离。

v2 冻结于 `70d1271c76`。题单 `omni-longmemeval-s-evidence-isolated-v2.json` 的 SHA-256 为 `5ccb464a620cbab9d3fa702dd8bc4f6a6e6fbb1f130e398492355774e2b54cd3`，已保存 3 题的 `omni-longmem-maasv-evidence-isolated-holdout-v2.json` 指纹为 `b4c38f6f27678b7f58bf82a4acefb74fa76d51e6da15c6f7cf5ec5094169403e`。评估按历史逐个运行，每份历史只有一题。保守排除前三题和中断时可能在途的第四题，保留既有日志及回执。

v3 在 `dd7475d3fdb0588aa55e601f47b166c8b3ff36eb` 冻结。原题单 v1 共 240 题，另加 v2 前四题。为保留足够样本，候选池扩大到全部未用问题，包括原抽样时未入选的开发池问题。这些问题不再用于后续开发。从 256 道备选中排除重复问题和交叉出现的证据，剩余 110 道，按原种子取前 100 道。保留 v1 原开发集 120 题供比对。选题不读模型回答、判分或参考答案文本。

按会话保留所有非空消息的角色和正文，顺序与导入一致。`answer_session_ids` 仅用于离线定位证据会话。另用原始角色与正文元组逐条核验，100 题与此前 244 题的标注证据均未出现在对方任何历史中。仍共享 968 个普通背景会话。此检查不能识别局部摘录或改写。新题涵盖多会话 32、知识更新 29、用户信息 14、时间推理 12、助手信息 7、偏好 6。最长 Maasv 公开上下文 35,728 字符。

使用下方 LongMemEval-S 启动环境与 `--baseline maasv-public --candidate hybrid --budget 60000 --limit 160 --concurrency 2`，保留官方问答与判分。传入以下面板参数，冻结时加 `--freeze-only`。题单 SHA-256 为 `da37ede633bf9b570911728b40e33dd40e5d768c900329e7c14c2bc62292df45`。只有 100 题全部共同有效才报告本轮分数。

```bash
--reserve-from-panel "$B/receipts/omni-longmemeval-s-panels-v1.json" \
--exclude-prefix "$B/receipts/omni-longmemeval-s-evidence-isolated-v2.json" 4 \
--panels "$B/receipts/omni-longmemeval-s-visible-reserve-v3.json" \
--split holdout --count 100 --output "$B/receipts/omni-longmem-maasv-visible-reserve-holdout-v3.json"
```

### LongMemEval-S v3 失败回执

首次 100 题中有 98 对共同有效。第一轮重试从原始回执复制，只重跑两道无效配对的双臂。核对协议与 98 个有效行完全不变，两道仍缺少完整判分。旧回执只记录 ValueError 和 APITimeoutError，不能从异常类型推断具体失败环节。原文件在 14 服务器的 receipts 目录中保留。

| 文件 | SHA-256 |
| --- | --- |
| omni-longmem-maasv-visible-reserve-holdout-v3.json | `ae54eadf5489c904c62aeb3af24f4c0806edf663060be5ce89478c3f2166cf5a` |
| omni-longmem-maasv-visible-reserve-holdout-v3-retry.json | `8f28671414364c1b4f7065fdc84a73437de0f0f3bd01bdd5198357e09f7551ea` |

再次重试写入独立副本 `omni-longmem-maasv-visible-reserve-holdout-v3-retry2.json`。仅在进程外层启用 Python 异常位置记录，针对 ValueError 输出函数名和行号，不记录错误正文，不改写模型响应或判分。冻结的 dd7475d 仍跨历史复用 E5 原文缓存。续跑跳过先前历史会改变剩余文本的编码批次，不能保证与不中断执行的向量完全一致。该轮不与更新缓存策略后的回执混用。

第二次重试结束后，逐一核对三份协议、题号和历史，98 个原有效行不变，两道失败的历次尝试完整保留。仍缺 2 对，v3 不发布正式成绩。两题均有答题阶段的模型响应校验失败，分别涉及 hybrid、maasv-public，另有一次 hybrid 超时。定位到冻结版 `omni_dialogue.py:202`，此处将模型标识不匹配与缺少正文合并为同一异常。没有证据指向其中某一项，不能按答错记分。

| 14 服务器文件 | SHA-256 |
| --- | --- |
| receipts/omni-longmem-maasv-visible-reserve-holdout-v3-retry2.json | `9b37b29cde8f66c5344a4813eee2e5c9a9f7b3cda1e4d14c94570464b4ad339d` |
| logs/omni-longmem-maasv-visible-reserve-holdout-v3-retry2.log | `9f30f8d63a5ec5e316bedcba6c419cd63e13088f32870640f9606ffd1d59a44c` |

### LongMemEval-S 全部合格题复验 v4

在 `a11b6946fb67333a5874662fe4a7312d8ae85d89` 重新运行同种子、同来源和模型的混合召回对 Maasv 公开上下文。使用 v3 的两个参考面板和相同排除前缀，`--count 110` 覆盖全部合格题，`--panels "$B/receipts/omni-longmemeval-s-full-reserve-v4.json"`，`--output "$B/receipts/omni-longmem-maasv-full-reserve-holdout-v4.json"`。面板 SHA-256 为 `4b7d151b72812fca4705f5927b35e4eda8ff7cc925f449b8c7173b1da5d63fd3`。前 100 题与 v3 完全同序，包括失败的两题，另含 10 道原未选题。全部重新建索引并执行两臂，不能与 v3 合并或称为 110 道从未运行的新题。仍与开发面板执行双向标注证据隔离。

本轮按历史隔离正文缓存。[最终核对](omni-longmem-maasv-reserve-v4-report.md)覆盖 110 题，共同有效 108 对，其中前 100 题有效 98 对。自 cfba9e1 起，响应模型不符记录为 UnexpectedModelError，无正文且长度耗尽记为 EmptyLengthLimitError，其他空结果记为 EmptyCompletionError。响应检查仍保留原本的三次尝试，不修改官方答题或判分内容。

### 官方题集全量复测

以下命令在 `1659f10` 的干净检出复现 14 上归档的 Advanced。LoCoMo 和 LongMemEval-S 各自选择一个面板和一个匹配的公开检索归档。模型地址和密钥从运行环境读取。新主候选按[当前预设接入](README.md#核对本轮预设)。

```bash
B="$HOME/best-memory-eval"
A="$B/assets/omni-top-contexts/maasv-omnimemeval-lme-20261101-r2.tar.gz"
D=$(mktemp -d "$B/receipts/configured-omni-full-XXXXXXXX")
export PYTHONPATH="src:benchmarks"
"$B/venv/bin/python" -P benchmarks/evaluate.py --root "$B" --output "$D/run" \
  --tier full --panels longmemeval-s --jobs 1 --candidate-preset advanced \
  --published-control maasv-public --published-archive "$A"
```

LoCoMo 使用 `--panels locomo --published-control counterparts-public` 和对应发布归档，也可选择已登记的 `cachly-public`。用 `--candidate-factory module:function` 替换预设，必要时附加 `--candidate-config /path/to/memory.toml`。在本机通过 SSH 启动时，可用 `scripts/eval.py --remote liyigang@192.168.110.24` 传入相同评估参数，归档及 TOML 路径填远端绝对路径。统一入口为原生 Omni 进程加入 `$B/omni-deps`，历史评估环境在该目录固定 `huggingface-hub==0.36.0`，配合 `transformers==4.57.6`。直接运行原生预检、答题或复核时，使用 `PYTHONPATH="src:benchmarks:$B/omni-deps"`。每轮保存候选实际装配、阶段调用、完整题单和双方原生结果。结算要求官方覆盖及至少 100 个共同有效配对。随后按[离线核对对话上下文](#离线核对对话上下文)运行原生复核。这是公开题集重答，检索归档代表发布方提供的上下文，独立留出和对照产品的在线写入与召回各需单独验证。

14 在同一提交 `1659f10` 派发 Advanced 的两轮全量公开复测。LoCoMo 对 Counterparts 运行于 `$B/receipts/unified-omni-live-G9Xiqbyg`，LongMemEval-S 对 Maasv 运行于 `$B/receipts/unified-advanced-longmem-MSDhPjzK`。两份预检题单均匹配下方官方 SHA-256。两份启动回执的 SDK 预设、模型及向量资产相同，字符上限分别为 48,000 和 60,000。LoCoMo 已离线复核首 3 个有效配对，复现双方 6 份上下文及 6 次官方判分。该检查只覆盖运行前缀。快照保存为 `prefix-checkpoint.json`，SHA-256 为 `e920b2eb1551fe0dd1db7a6187ce4c7d0ba8980b2f251783877ee000db7f9406`，`prefix-audit.json` 为 `9a7e9995b8993239fe7d4bcfab4b76aa53886237c13098d958f1fe2dd6cfd018`。早先 `f08887b` 的 LongMemEval-S 另用覆盖优先混合召回工厂，继续按原版本单独归档。两个 Advanced 面板仍在运行，整轮回执复核在原生答题与判分结束后执行。

### LoCoMo 固定顺序前 150 题审计

14 从持续写入的运行回执另存静态快照，按冻结官方顺序保留前 150 题，均来自同一份对话历史。**140/150 对共同有效**，Advanced 答对 **124/140**，Counterparts 发布上下文用相同模型重答答对 **129/140**。Advanced 独胜 5 题、独负 10 题，差值 −3.57 个百分点。四次长度用尽和一次空停止发生在 Advanced 答题侧，双方裁判各有三次解析失败，其中一题两侧同时失败。14 离线重建全部 300 份输入，复算 289 次有效判分和 6 次裁判解析故障，新增模型调用为零。该检查服务于诊断答题和裁判故障。题目共享历史，Counterparts 侧使用发布的检索产物，正式结论仍依赖完整 1,540 题和独立验证。

快照和审计程序保存在 `$B/receipts/locomo-counterparts-prefix150-acbWtTjS`。`prefix.json` 的 SHA-256 为 `4e0499aa162e216194c82b2b14072f494b729389bf6fc05885cbd9f31460f041`，`report.json` 为 `030edd20a3406b6318f861bceab20b1bcf5ad78289124f27e8df51e21c402152`。全量回执继续由原进程写入。

### LongMemEval-S 固定顺序前 105 题审计

14 从 `1659f10` 的持续写入回执另存冻结官方顺序的前 105 题，覆盖 105 个问题历史标识。**104/105 对共同有效**，Advanced 正确 **96/104**，Maasv 发布上下文用相同模型重答正确 **95/104**。Advanced 独胜 3 题、独负 2 题，差值 +0.96 个百分点。一题因 Advanced 达到输出上限且未产生有效正文而失效。

官方判分重放复算 209 次有效判分及对照侧 105 份实际答题上下文，新增模型调用为零。候选侧 105 份上下文只保存摘要级回执，无法独立重建正文。本次是 500 题公开复测的顺序前缀，对照侧使用发布方检索产物，需要完整原生复测与独立历史验证才能判断正式差距。

快照、审计脚本和结果位于 `$B/receipts/longmemeval-maasv-prefix105-RZebdTYQ`。`prefix.json` 的 SHA-256 为 `4ff0b4bce8e745f035dd9a0ae8a56476f3578760e6469afbb33242704bf994e4`，`report.json` 为 `2fe443fc558d7e19a9601df7ff08f8a85f39d3abaaa543f9507affc3f6aa7572`。用原生 `$B/omni-venv/bin/python` 及运行器的模块路径执行同目录 `audit.py "$B" "$B/receipts/unified-advanced-longmem-MSDhPjzK" "$D"`。全量回执仍由原进程写入。

本轮使用提交 `f1b049a45a170b3f52ed2c50d6a4c415f12a160b`。按官方数据原顺序冻结各自的 `full` 面板，LoCoMo 保留类别 1–4 在原始对话中的问题编号，LongMemEval-S 保留每道题对应的完整历史。该面板包含曾用于开发和留出的题，不能当作新的独立留出。禁止合并两套基准的分母。[LoCoMo 结算和复算命令](omni-locomo-cachly-public-full-v1-report.md)覆盖 1,499 个共同有效配对及 24 个裁判解析失败。[LongMemEval-S 结算和复算命令](omni-longmemeval-s-maasv-public-full-v1-report.md)列出共同有效 490 对、共享背景与缺失判分的影响。

| 任务 | 总题数 / 历史 | 发布归档 | 候选 | 两臂字符上限 | 最长发布上下文 | 候选先执行 |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| LoCoMo | 1540 / 10 | cachly-public | hybrid-rerank | 48000 | 29984 | 770 |
| LongMemEval-S | 500 / 500 | maasv-public | hybrid | 60000 | 56992 | 250 |

两侧使用相同的 Qwen 模型和官方回答与判分函数。发布上下文按原有去重规则回放，不能用于比较线上搜索耗时。保留原答题上限 8192 token、思考开启，裁判 512 token、思考关闭。两种题单在 14 的 `$HOME/best-memory-eval/receipts` 目录。

| 文件 | SHA-256 |
| --- | --- |
| omni-locomo-official-full-v1.json | `039ac5cf68f7686ec8cd65f94030ec88debf414494a8947a4877ab7332fd7a85` |
| omni-longmemeval-s-official-full-v1.json | `d130cae64e5518f755a6295694a946a82fedc2fceb5b51174a826e1e95b275c8` |

以下命令从冻结检出的根目录执行，按任务选择一行参数。复跑另设 OUT，模型密钥按终端提示输入。正式回执名为 `omni-locomo-cachly-public-full-v1.json` 和 `omni-longmemeval-s-maasv-public-full-v1.json`。

```bash
B="$HOME/best-memory-eval"
OMNI="$B/upstream/OmniMemEval-ff13e4a5"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
V="$B/omni-venv/bin/python"
OUT="$(mktemp -d)"
K=locomo
case "$K" in
  locomo)
    D="$OMNI/data/locomo/locomo10.json"
    A="$B/assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz"
    LEFT=cachly-public
    RIGHT=hybrid-rerank
    EXTRA=(--budget 48000 --concurrency 1 --reranker-dir "$B/models/bge-reranker-base")
    ;;
  longmemeval-s)
    D="$B/data/longmemeval-official/longmemeval_s_cleaned.json"
    A="$B/assets/omni-top-contexts/maasv-omnimemeval-lme-20261101-r2.tar.gz"
    LEFT=maasv-public
    RIGHT=hybrid
    EXTRA=(--budget 60000 --concurrency 2)
    ;;
esac
P="$B/receipts/omni-$K-official-full-v1.json"
R="$OUT/omni-$K-$LEFT-full-v1.json"
"$V" benchmarks/omni_dialogue.py --kind "$K" --dataset "$D" --omni "$OMNI" --panels "$P" --split full \
  --baseline "$LEFT" --published-archive "$A" --candidate "$RIGHT" "${EXTRA[@]}" --limit 160 \
  --embedding-dir "$B/models/multilingual-e5-small" --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$R"
"$V" benchmarks/replay_omni_contexts.py --receipt "$R" --panels "$P" --dataset "$D" --omni "$OMNI" --archive "$A"
"$V" benchmarks/paired_round_report.py "$R" --baseline "$LEFT" --candidate "$RIGHT" --panels "$P"
```

#### 使用 SDK 装配复测官方全量

本节复现 `f08887b` 检出的历史配置。沿用上节的 `B`、`OMNI`、`V`、`K`、`D`、`A`、`LEFT`、`P` 与环境变量。该版本的候选由 `BestMemory` 的生产接口实例化，支持 `--candidate-preset advanced`、`--candidate-factory module:function` 和 `--candidate-config path.toml`。宿主工厂可以同时接收 TOML。各历史只用当时可见的完整来源；工厂只接收 embedding、模型和配置路径。使用请求触发的处理器，带后台调度的装配会在启动时被拒绝。

本例使用覆盖优先的通用混合召回装配。若评估 LoCoMo，取上节的 48,000 字符与相应发布归档。示例以 LongMemEval-S 的 60,000 字符为准。

```bash
export PYTHONPATH=src:benchmarks:.
R="$OUT/longmemeval-configured-full.json"
args=(
  --kind "$K" --dataset "$D" --omni "$OMNI" --panels "$P" --split full
  --baseline "$LEFT" --published-archive "$A" --candidate configured
  --candidate-factory examples.evaluation_candidate:build
  --concurrency 1 --budget 60000 --limit 160
)
"$V" benchmarks/omni_dialogue.py "${args[@]}" --freeze-only
"$V" -u benchmarks/omni_dialogue.py "${args[@]}" \
  --embedding-dir "$B/models/multilingual-e5-small" --base-url "$MODEL_ENDPOINT" \
  --model qwen38_27b_junlian_tp4 --output "$R"
"$V" benchmarks/replay_omni_contexts.py --receipt "$R" --panels "$P" --dataset "$D" \
  --omni "$OMNI" --archive "$A" > "$OUT/audit.json"
"$V" benchmarks/paired_round_report.py "$R" --baseline "$LEFT" --candidate configured \
  --panels "$P" --omni-audit "$OUT/audit.json" --output "$OUT/report.md"
```

预检核对官方题序、发布归档和上下文预算。运行时每份历史核对实际装配和插件摘要，报告列出即时处理器、形成、召回、答题及判分的实际宿主请求数。两侧都用同一模型原生复评。新回执记录实际交付的官方内联原文及内置画像事实的可复原坐标。画像使用固定类别编号、原文版本和区间重建，记录前核对渲染结果与实际答题输入完全一致。仅请求可用的证据、无法从官方历史复原的内容及其他无坐标证明的交付继续保留摘要，报告单列此类上下文及原生判分复核范围。共同有效不足 100 对时不能结算。全量复测覆盖已用历史，独立留出需要另行冻结。

2026 年 12 月 16 日在 14 用 `f08887b` 启动 LongMemEval-S 的 500 题复测，沿用题单 `omni-longmemeval-s-official-full-v1.json` 和 Maasv 发布上下文。冻结检出和运行回执在 `$B/receipts/configured-longmem-full-e8TG2doz`。60,000 字符预算通过预检，48,000 字符因无法完整容纳发布上下文而被拒绝。首两对核验了实际装配、冻结次序、四份答题上下文和四次原生判分。该次核验只覆盖运行前缀。前缀审计 `prefix-audit.json` 的 SHA-256 为 `4b759d52232e05136fdfd186ff6f17adbf1f4531c062bcb8865179d8af8be9f3`。

#### LongMemEval-S 配置候选的前 400 题复核

在 14 上按原题序将同一轮 `f08887b` 静态前缀扩至 400 题，逐条确认与已核验的 300 题前缀一致。覆盖优先候选答对 **357/392**，Maasv 发布上下文同模型重答答对 **358/392**。在 392 份历史、392/400 个共同有效配对中，候选 15 胜、16 负，差 −0.26 个百分点，按历史抽样的描述性 95% 区间为 [−3.06, +2.55] 个百分点。新增的 100 题全部共同有效，候选 90/100，发布上下文 92/100，独胜 3 题、独负 5 题。

候选与发布对照分别有 6 次、2 次触及答题长度上限而未产生正文。上下文字符中位数分别为 59,986 和 16,871.5。候选检索 p50 为 240.614 毫秒。实跑两臂分别记录 423、409 次答题请求和 396、400 次裁判请求。复核重建 800 份上下文，复算 792 个有效原生判分，无新增模型调用。该范围为已接触的公开前缀，Maasv 侧使用公开发布的检索上下文。

对该前缀再按每条标注消息的实际交付区间和可见会话关联复核。392 份历史各不相同。将任意共享会话的题连通后，392 题归为一个连通组，无法按该口径估计组间区间。只按标注会话在各历史中的共享关系连通，得到 123 组，最大组 172 题，描述性 95% 区间为 [−3.38, +2.51] 个百分点。上文逐历史区间因此只能作为参考。候选的 16 道独负题全部有标注，其中 10 道已完整交付所有标注原话，6 道漏交付，合计遗漏 8 条。该检查用时 13.3 秒，未请求模型。

原件在 14 的 `$B/receipts/coverage-longmem-prefix400-OYrZcKh7`。用同目录 `audit.py` 对原运行回执的同一前缀复核。

| 文件 | SHA-256 |
| --- | --- |
| `audit.py` | `08becd4f30c229e95ce298e948ca7ac6094f7afd2cfd62e918f034bfa7aa373e` |
| `prefix.json` | `2e29846a435a509c66e01916b09e10a90e93ffc1dadb3fad3bb7726873344e1e` |
| `report.json` | `d44763acc3dd219a31ee87a3cd5d13ce357e3f6e9b57413b27f927358b3c08fe` |
| `evidence-source-delivery.py` | `d37c99c803dd0f99905689df136105ef707d6ac7aa1d036d0298e39e6d57a771` |
| `evidence-source-delivery.json` | `7681199a9b1022e48d8dc06765e58c15224c2e328c0296d61c1fb9c525ddd757` |

#### LongMemEval-S 配置候选的前 300 题复核

从上述持续运行中按官方顺序另存前 300 题，候选为 `examples.evaluation_candidate:build`，实际装配未启用即时形成处理器。候选和 Maasv 发布上下文同模型重答取得 **292/300 个共同有效配对**。候选答对 **267/292**，Maasv 答对 **266/292**，12 胜、11 负，差值 +0.34 个百分点。按 292 份历史重抽的描述性 95% 区间为 [−2.74, +3.42] 个百分点。两臂分别有 6 次和 2 次触及答题长度上限而未产生正文。候选交付字符中位数为 59,987，发布归档为 16,637.5；候选检索 p50 为 229.46 毫秒，归档侧无需在线检索。

14 核对冻结全量题序和两臂先答顺序，重建前缀的全部 600 份答题上下文并复算 592 次有效原生判分，无新增模型调用。实跑候选和发布归档分别发起 321 和 309 次答题模型请求，调用数包含重试。原件在 `$B/receipts/configured-longmem-prefix300-2U4CeIAT`。快照 `prefix.json` 的 SHA-256 为 `c77c5d2495441d62ae69cff94535a5747b3abd0292ebe87a04d98523d3b38f3c`，`report.json` 为 `1099ce705a57d0cf17fbdd0d695d3392212a9e328892f7e3d089df4b33794580`。该前缀包含已用历史，500 题全量运行仍待结算。

#### LoCoMo Advanced 前 1,200 题复核

从 14 上仍运行的 `1659f10` 候选另存官方题序前 1,200 题，逐条核对其中前 1,000 题与已复核前缀一致。八份历史与 **1,139/1,200 共同有效配对**来自已接触的公开题。Advanced 答对 **978/1,139**，Counterparts 发布上下文同模型重答 **1,015/1,139**，候选 39 胜、76 负，相差 **−3.25 个百分点**。按历史重抽的描述性 95% 区间为 [−5.26, −1.18] 个百分点。新增 200 题中有 190 对有效，候选 164/190，发布上下文 177/190，候选 4 胜、17 负。

两臂的 2,400 份真实答题上下文均可重建，原生判分复算 2,333 个，并复核 26 次原生判分解析失败，无新增模型请求。61 对未取得共同有效判分。候选与对照的答题请求为 1,321 和 1,256 次，裁判请求为 1,172 和 1,197 次，含重试。两侧上下文字符中位数为 29,750 和 13,623.5。候选召回 p50 为 214.64 毫秒。候选装配包含画像处理器，这 1,200 题记录的形成及召回模型请求均为零。

独负的 76 题中，53 题至少遗漏一条标注原话，23 题已交付全部标注原话。按官方位置核对的 1,623 条标注原话中，1,294 条完整交付，4 条无法定位。复核只统计已结束的答题和实际交付，发布对照的在线写入及召回不在此轮范围。原件在 `$B/receipts/locomo-advanced-prefix1200-jTLKBvS7`，`run.sh` 用原冻结检出运行前缀、题序和证据审计。

| 文件 | SHA-256 |
| --- | --- |
| `run.sh` | `03ea217a665403221c7074e824836246f1ea5ead68d9cfb53a76655c862c617e` |
| `locomo-advanced/prefix.json` | `35652a39dd2f3b1a6568934fb95122263df711d3bd476208dbc589c920bcc2a0` |
| `locomo-advanced/audit.json` | `d65acb84c12cd829bc26743d51ec32982f9da71ebba7988e011fcfcba5b849de` |
| `prefix-identity.json` | `30b7f227eb036e932420d9492025f2b08d182e2cc6dd7d55189aa17da924e67e` |
| `evidence.json` | `839662c45e5396d8913e8c211eb36d771144f65f42c71e4e052e4ddeb0d041f4` |

##### 扩大的公开前缀复核

沿用原来冻结的各自提交和官方顺序，14 在独立目录复算三份静态前缀。比较使用相同原生判分及同模型重答的发布上下文，各长任务继续执行原协议。

| 冻结配置 | 共同有效 | BestMemory | 发布上下文重答 | 胜 / 负 | 差值 pp | 重建上下文 / 复算判分 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo Advanced `1659f10` | 1,234/1,300 | 1,057 | Counterparts 1,098 | 45 / 86 | −3.32 | 2,600 / 2,528 |
| LongMemEval-S Advanced `1659f10` | 237/240 | 215 | Maasv 217 | 6 / 8 | −0.84 | 240 / 477 |
| LongMemEval-S 覆盖优先 `f08887b` | 442/450 | 406 | Maasv 407 | 15 / 16 | −0.23 | 900 / 892 |

LoCoMo 有 9 份历史，Advanced 没有触发形成模型，交付字符中位数为 29,650.5，Counterparts 为 13,605。LongMemEval-S Advanced 这段记录了 12,297 次形成模型调用，候选上下文留下摘要，重建的 240 份上下文均来自发布侧。LongMemEval-S Advanced 的 14 次分歧都来自跨会话题，支持继续验证跨会话证据组织。这里是公开前缀及发布上下文重答，独立留出和对方在线召回仍待补。

脚本及原件位于 `$B/receipts/omni-expanded-prefix-audit-mCMwNRYX`。三份 `audit.json` 对应 SHA-256 依次为 `4627e0e64407379a168b8246f9059e97040d2b2fe654202913ab5f5df1c6fa1a`、`322b5841b51aa2debb6485a53785717fcf40dbba38869a404365b0c587620dbf` 和 `fd23fb19a44057263a043737611ba98458e45845e209bace66dd47e8cffbf3ca`。

在同一前缀上逐题重建可精确回读的交付，再对齐官方消息级标注。LoCoMo Advanced 的 86 道独负题中，24 道完整交付全部标注原话，62 道至少遗漏一条。86 道均已交付所有标注会话的其他或对应原话。LongMemEval-S 覆盖优先的 16 道独负题中，10 道原话齐全，6 道有遗漏，6 道中有 4 道已覆盖相关会话。LongMemEval-S 此处使用可重建选材的覆盖优先回执。两面板因此都有理由分别检验同会话内选材和下游读出。诊断使用开发回执的官方标注，不参与召回或模型输入。产物 `$B/receipts/dialogue-complete-evidence-diagnostic-uidkbiFg/diagnosis.json` 的 SHA-256 为 `61756bdd8b58e31129f88932f13905a56ce5496aabeaf584a2423798f5a12e2f`。

`a4d1d60` 的 `examples.evaluation_candidate:joint_evidence_ranking` 在官方 Advanced 中仅替换排序插件。模型查看同一请求的正文、发言人、主体和时间，优先提交能共同支持请求的证据编号。未被提名的证据继续按原有顺序竞争预算。此轮保持双方原始召回、预算、模型、任务选择及评分，评估调用额外计入在线重排耗时。

14 按 `2026-W51-joint-evidence-ranking` 的 L2-3 题单运行。3 个共同有效题各来自一份历史。两侧都答对 3/3，三题的实际交付均改变，标注原话完整交付从 2/4 到 4/4。原组召回 P50 为 242 毫秒，联合重排 P50 为 5,593 毫秒。重排三题各增加一次在线模型请求，两侧形成调用均为 0，答题和裁判各 3 次。两轮共独立复核 12 份上下文及 12 个判分。足以确认策略参与和交付变化，样本没有观察到答题收益。联合重排保留为显式候选。

回执和复现脚本在 `$B/receipts/joint-ranking-locomo-native-7971wHXQ`，`paired-ranking.json` SHA-256 为 `8593f6a0f6158e0b86a0e43d3989f7f9634c1176bba79222b4de94e522ceb453`。该历史消融沿用 `a4d1d60` 的 `benchmarks/evaluate.py --tier l2-3 --panels locomo`，对照用 `--candidate-preset advanced`，重排用 `--candidate-factory examples.evaluation_candidate:joint_evidence_ranking`。两侧使用同一个发布包和轮换种子。

##### 原话遗漏发生在哪个阶段

14 在原 Advanced `1659f10` 上重建 53 道漏交原话的独负题。53 份实际上下文、引用顺序和原文区间逐题与冻结回执一致。**68 条遗漏原话全部进入组装候选**，45 条只出现在向量通道，23 条同时在全文与向量通道。候选中排名 161～613 位，中位数 253。53 题都实际交付了 160 条，正文渲染长度为 23,704～32,625 字符，低于 48,000 字符预算。每条遗漏原话所在会话都已有别的原话交付。后续消融固定条数和字符预算，优先验证排序与候选选材。

耗时 281.533 秒，未调用模型。复算用原配置、原编码器及只读模型替身，若发生任何生成请求即失败。脚本 `audit.py` 和原件 `audit.json` 位于 `$B/receipts/locomo-advanced-missing-stage-resume-iRcq4h6F`，SHA-256 分别为 `1f628e55e5e620508d54ad1904539e1f1debf4ae015a990c412b5b2aa4c4d85c` 和 `a0b5de810a7873fa34ed5751dbc72e85b3f6c128c4af319f32498591038d27e4`。另在同一公开前缀上按每份历史固定哈希选 15 题，共 120 题，仅替换 `rrf.fusion` 与已有 `best_rank.fusion` 做覆盖诊断。题面标注只用于离线计数。

120 对离线重放均已完成，RRF 原交付逐题匹配冻结回执。两种策略逐题改变了实际输入。181 条可定位标注中，RRF 完整覆盖 152 条，最佳名次融合覆盖 154 条。逐题覆盖数量增加 5 题、减少 3 题、持平 112 题。八份历史有三份增加、两份减少、三份持平。8 份完整历史的双臂回放用时 246.142 秒、无生成模型调用。差异仅支持继续保留为选项，实际答题收益尚未验证。回执 `$B/receipts/locomo-advanced-fusion120-pMYOTszA`，题单 `panel.json` SHA-256 为 `2c01d35dad1376284c540d174ad478827c57a147e1eb54cff0358b5dfe7e2199`，`result.json` 为 `a1bcbca3750b4ecdcad7d923150e13c54b10ca1799f87ad479f0d1f222b92423`。

从该开发题单的八份历史各取三题，对照 Advanced 的 RRF 与 BGE 交叉编码器重排。24/24 题的交付发生变化。34 条可定位标注中，RRF 完整覆盖 31 条，重排覆盖 29 条，两侧均有 22/24 题覆盖全部标注。离线墙钟 1,347.1 秒，无生成模型调用，无原生答题成绩。当前保留 RRF。脚本和原件位于 `$B/receipts/locomo-advanced-rerank24-XNVyM0kS`，题单摘要为 `ea0f49720527269ede333f675d0c01fced827956cace542b6d3b3b15618ab674`，`result.json` 摘要为 `aaea8907d007e6637b4ce98c283008feec19eec6458483c1526a37ac33825f6e`。

#### Advanced 与覆盖优先装配的公开题前缀

14 从三份仍在运行的回执另存静态前缀。LongMemEval-S 两轮均按官方顺序取 180 题，LoCoMo 取官方顺序前 1,000 题。题序、先答分派、生效装配及原生判分均按各自冻结检出复查。发布方的上下文以同一答题模型重答，未测量竞品实时写入与召回。前缀属于已接触的公开题。

| 面板与装配 | 有效配对 | SDK 答对 | 发布上下文重答 | SDK 胜 / 负 | 已复原答题上下文 | 原生判分复算 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LongMemEval-S 覆盖优先，`f08887b` | 178/180 | 163 | Maasv 164 | 5 / 6 | 360/360 | 358 |
| LongMemEval-S Advanced，`1659f10` | 179/180 | 163 | Maasv 164 | 5 / 6 | 180/360 | 359 |
| LoCoMo Advanced，`1659f10` | 949/1,000 | 814 | Counterparts 838 | 35 / 59 | 2,000/2,000 | 1,945 |

LongMemEval-S 两个 SDK 装配的跨轮诊断覆盖 179 个共同有效判分，覆盖优先答对 164 题，Advanced 答对 163 题，Advanced 4 胜、5 负。180 份 Maasv 对照的上下文字节一致，重复答题后有 3 题判分翻转。两轮分别记录 0 次和 9,287 次形成模型调用。Advanced 候选的 180 份画像混合交付在该冻结版本只有摘要，已复核的上下文均来自发布对照。跨轮结果包含答题波动，不能单独归因于画像。

LoCoMo 的 949 个共同有效题覆盖 7 份对话历史，Advanced 比发布上下文少答对 24 题，差值 −2.53 个百分点。按历史重抽的描述性 95% 区间为 [−4.64, −0.62] 个百分点。默认画像处理器已装配，实际形成调用为 0。候选与发布对照的交付字符中位数分别为 29,701.5 与 13,625.5。21 次裁判解析失败另行复核。全量与独立留出继续单独结算。

在已核验的 LoCoMo 前缀上，用官方标注的精确位置复核 Advanced 交付。可定位的 1,340 条标注原话中完整交付 1,066 条，另有 4 条标注无法定位。59 道 Advanced 独负题中，41 道缺少至少一条标注原话，18 道原话齐全。35 道 Advanced 独胜题中，26 道原话齐全。这个诊断只统计已经判完的可见证据，无法单凭原话有无给错误定因。复核用时 24.745 秒，无新增模型调用。可在同一冻结检出运行 `advanced_locomo_evidence.py "$B" "$OUT/locomo-evidence.json" locomo`；脚本要求读取同目录的原静态前缀和已通过的原生审计。归档 `locomo-evidence.json` 的 SHA-256 为 `534679d2a57df3db43858ca04b0d3673ba60780f6ad5829965bc0028bc92a850`。

原件及复跑脚本在 14 的 `$B/receipts/omni-frozen-prefix-comparison-3EQoAznu`。通过 `run.sh` 中的覆盖优先命令和 `run-advanced.sh` 中的两条 Advanced 命令对隔离目录复跑。三份原生审计无新增模型调用。跨轮诊断使用同目录 `cross_longmem.py`。

| 原件 | SHA-256 |
| --- | --- |
| `longmem-coverage/audit.json` | `59b3030f5f8a2a04cfc8f166c47cee7e90e186bace687fa02319d24fa7cd3e37` |
| `longmem-advanced/audit.json` | `02df140c24a87966efea97326a74ff9aa6f18bca73593a79c29b127f15ce606c` |
| `locomo-advanced/audit.json` | `4dcc86ea6f3ab6c79b24d4af87fa87fa62396aa469290944eefccd5cee93cd8d` |
| `longmem-assembly-diagnostic.json` | `71bd5c5e5e780d0b7f78c55536b1a6b2d18b81b1583e68605fce490a0012b0e4` |


冻结时只运行第一条 Python 命令，加 `--freeze-only`。全量模式不接受 `--count` 或留出排除参数。运行结束后先核验完整覆盖，原生评分核对通过才计入报告。有效数不足总题数时单列无效项，不能将有效子集分数称作全题集成绩。已有失败记录保留，恢复时仅重新执行无效配对。

#### 公开集复测中的标注原文覆盖

在 14 用原运行检出 `f1b049a` 读取两份已审计回执，并逐题重建两侧实际呈现的上下文。1,499 对 LoCoMo 与 490 对 LongMemEval-S 的上下文字符数和摘要均与回执一致。重建之后才读取官方出处标注。BestMemory 的完整交付按精确来源位置计，发布归档另按折叠空白、大小写和 Unicode NFKC 后的逐字包含统计。发布侧以每题去重后的标注原话为单位，归一化后短于 32 字符的不计入分母。摘要或改写即使传达同一事实，也可能不满足这个指标。

| 共同有效范围 | BestMemory 完整标注原文 | BestMemory 标注原文齐全题 | 发布归档逐字命中（标注原话至少 32 字符） |
| --- | ---: | ---: | ---: |
| LoCoMo 1,499 对 | 1,892 / 2,228（9 条标注无法定位） | 1,273 / 1,499 | 1,611 / 2,212 |
| LoCoMo 64 道 BestMemory 独负 | 60 / 106 | 25 / 64 | 72 / 103 |
| LongMemEval-S 490 对 | 829 / 864 | 440 / 490 | 831 / 862 |
| LongMemEval-S 12 道 BestMemory 独负 | 27 / 34 | 6 / 12 | 32 / 34 |
| LongMemEval-S 9 道跨会话独负 | 23 / 30 | 3 / 9 | 28 / 30 |

LoCoMo 有 39 道独负题缺少至少一条可定位的标注原话。LongMemEval-S 的 7 条独负遗漏全部来自跨会话题。仍分别有 25 道和 6 道独负题已交付全部标注原文。后续开发可单独检验能否找回缺少的跨来源原文。标注原文齐全的错误单独报告，是否能由证据组织改善需要重新配对回答。没有补做答题或判分，耗时分别为 37.802 秒和 23.321 秒。见两轮原始结算。[LoCoMo](omni-locomo-cachly-public-full-v1-report.md) · [LongMemEval-S](omni-longmemeval-s-maasv-public-full-v1-report.md)

在 14 的 `f1b049a` 检出复跑，使用新目录保存输出。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/omni-full-evidence-attribution-e2FAdX8b"
OUT=$(mktemp -d "$B/receipts/omni-full-evidence-replay-XXXXXXXX")
cd "$B/checkouts/evolution-f1b049a45a"
export PYTHONPATH=src:benchmarks
for K in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P "$R/audit.py" "$B" "$OUT/$K.json" "$K"
done
```

`audit.py`、`locomo.json`、`longmemeval-s.json` 的 SHA-256 依次为 `88769e2d41c1b7d8cff6e17a4ddf5a7f4f14ce567cbddff2c8a4b91a2016267e`、`c17fecbdeb00b1d75c1dd0f12c16976472bbe359676feb35a6695b4d8e1dd165`、`5867f95d49e74b8b89c978e1809f79871ad7ac21b82d44bdfd748c08a862fb0f`。复跑比较逐题统计和汇总，实测耗时另记。

#### 失败配对补跑后的原文覆盖

在 14 上沿用原版本、数据、标注口径及已保存答复，逐题重建补跑后两侧的实际交付。原有 LoCoMo 1,499 对、LongMemEval-S 490 对的逐题统计均一致，分别新增 15 对和 3 对的原文核对。此轮没有发起新答题或评分请求。

| 共同有效范围 | BestMemory 完整标注原文 | BestMemory 标注原文齐全题 | 发布归档逐字命中（原话至少 32 字符） |
| --- | ---: | ---: | ---: |
| LoCoMo 1,514 对 | 1,917 / 2,263（9 条无法定位） | 1,283 / 1,514 | 1,641 / 2,247 |
| LoCoMo 68 道独负 | 65 / 117 | 27 / 68 | 82 / 114 |
| LongMemEval-S 493 对 | 836 / 874 | 441 / 493 | 840 / 872 |
| LongMemEval-S 12 道独负 | 27 / 34 | 6 / 12 | 32 / 34 |

LoCoMo 的 41 道独负题共缺 52 条原话，其余 27 道独负题已交付全部标注。LongMemEval-S 的 7 条独负遗漏沿用首轮的逐题分布。两项运行用时分别为 13.755 秒、14.385 秒。发布上下文的逐字命中仅衡量原话可见性。选中的原话能否独立支持答案，仍须看完整语境和原生评分。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/recovered-dialogue-coverage-ez5nkGX1"
R="$B/receipts/omni-public-recovery-y9x1dRzH"
O=$(mktemp -d "$B/receipts/recovered-coverage-repeat-XXXXXXXX")
cd "$B/checkouts/evolution-f1b049a45a"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$O/locomo.json" locomo \
  "$R/locomo-recovery.json" "$B/receipts/locomo-final-recovery-review-dkQeLJnG/locomo-native-audit.json"
"$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$O/longmemeval-s.json" longmemeval-s \
  "$R/longmemeval-s-recovery.json" "$B/receipts/longmemeval-public-recovery-review-gm0XW4Eu/audit.json"
for panel in locomo longmemeval-s; do
  jq -cS 'del(.seconds)' "$O/$panel.json" | cmp - <(jq -cS 'del(.seconds)' "$D/$panel.json")
done
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/audit.py` | `12bcec591477213ca2ccb7c3079085fafce289b2063e2b4c1ef28c4ccf518ec0` |
| `$D/locomo.json` | `81e5345a87f919e669bb7aa1b49f1c07cf3262be61cefc33ed7e99b2a2d22a10` |
| `$D/longmemeval-s.json` | `2ae968be0ad6ec8b931cdd25e437c280245f465cfd4d3ffbf78c17f6e4a7150b` |

#### 已交付原话附近的遗漏

同一补跑回执上，用原始会话中的消息顺序计算每条遗漏与最近一条已交付原话的距离，只在同会话内匹配。诊断不新增召回，也不改变预算和评分。所有遗漏计数和上表逐题复核口径一致。

| 范围 | 遗漏原话数 | 相邻 1 条以内 | 相邻 2 条以内 | 相邻 4 条以内 | 同会话无已交付原话 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo 1,514 对 | 337 | 188 | 270 | 305 | 1 |
| LoCoMo 68 道独负题 | 52 | 35 | 46 | 49 | 0 |
| LongMemEval-S 493 对 | 38 | 20 | 25 | 28 | 5 |
| LongMemEval-S 12 道独负题 | 7 | 4 | 6 | 6 | 1 |

这里的邻近数是回看原始历史时的上限，尚未计入召回候选、来源权限、正文长短与格式开销。试验阶段固定开发清单和实际预算，只让邻句在保留首批原话的前提下参与剩余位置的竞争。

在 14 的 `f1b049a` 检出中运行，路径沿用上节的 `B`。

```bash
D="$B/receipts/dialogue-neighbor-upper-bound-HPpbVNAQ"
PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 \
  "$B/omni-venv/bin/python" -P "$D/neighbors.py" "$B" | cmp - "$D/report.json"
```

`$D/neighbors.py` 的 SHA-256 为 `adde3e0c05322356ad087046dfefecff5161ddef9d52bbb21e78477d449a7042`，`$D/report.json` 为 `e818cc381459ebfd7a8fda98c1a9e6479b21be6677834c6297def43c5895216c`。

#### LoCoMo 独负题的遗漏阶段

在 14 复用公开补跑的 `f1b049a` 检出、E5、BGE 交叉编码器和完整历史，对 41 道含遗漏原文的独负题重跑检索。两臂答题回执已经冻结。阶段记录复现了 BestMemory 侧原有交付引用、连续区间、排列和正文指纹。原文标注只参与后续归因，没有提交给检索或重排。

| 52 条遗漏原话 | 数量 |
| --- | ---: |
| 全文通道进入候选 | 30/52 |
| 向量通道进入候选 | 52/52 |
| 进入融合后的候选 | 52/52 |
| 进入最终组装候选 | 52/52 |
| 同会话已有另一条原话交付 | 52/52 |

41 道题都已交付 160 条，实际正文和格式合计 23,073～31,675 字符，低于 48,000 字符上限。遗漏原话在组装输入中排第 162～638 位，正文长 26～323 字符，其中 31 条处于重排输出的前 320 个位置。此批遗漏发生在条数截断处。统计针对已经公开、已看过判分的失败样本，耗时 841.607 秒，期间无答题或评分请求。[固定名额下的独立开发轮](dialogue-delivery-limit.md#保留前-90-原证据后的邻句试验)使用冻结抽样比较替换低排位证据的收益和损失。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/locomo-loss-stage-ndcBtxGR"
O=$(mktemp -d "$B/receipts/locomo-loss-stage-repeat-XXXXXXXX")
cd "$B/checkouts/evolution-f1b049a45a"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/omni-venv/bin/python" -P "$D/stages.py" "$B" "$O/audit.json"
jq -cS 'del(.seconds)' "$O/audit.json" | cmp - <(jq -cS 'del(.seconds)' "$D/audit.json")
```

`$D/stages.py` 的 SHA-256 为 `adef66ade29a5adfaacdd3200445a95f9cd34affb5d29e78aedd2291639d2f85`，`$D/audit.json` 为 `1e0091b341e4c0be3f3494252b3380da6d0b857f8f7836fbdd72067e35100250`。

#### LongMemEval-S 遗漏原话在哪一步丢失

在 14 的同一冻结版本，用原研究配置 `hybrid`、E5、60,000 字符、160 条以及完整历史，复跑上节中有原话遗漏的 6 道独负题。只在实际流水线的融合输入及组装入参处计数。每题实际交付的引用、区间、顺序和上下文 SHA-256 均与旧回执一致。随后才将标注原话和各阶段候选对齐。此次固定失败样本用于定位问题，未重新答题、判分或打开新留出。

| 实际阶段 | 7 条遗漏原话 |
| --- | ---: |
| 全文与向量通道均有命中 | 7/7 |
| 进入融合排序 | 7/7 |
| 进入组装候选 | 7/7 |
| 实际交付 | 0/7 |
| 同会话已有其他消息交付 | 6/7 |

每题共交付 47 到 80 条证据，实际渲染为 59,967 到 59,998 字符。遗漏消息在组装入参的名次为 61 到 195，正文为 176 到 437 字符。字符预算先于条数上限耗尽。六条遗漏原话所属的会话已经出现，单纯增加有命中会话数不会补回这六条原话。后续可固定检索，在独立轮换的开发输入上比较组装方案，再用原生答题确认是否有收益。全程 523.61 秒，含历史接入及编码。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/longmem-missing-stage-cp2qf2JX"
OUT=$(mktemp -d "$B/receipts/longmem-stage-replay-XXXXXXXX")
cd "$B/checkouts/evolution-f1b049a45a"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/omni-venv/bin/python" -P "$R/audit_stage.py" "$B" "$OUT/report.json"
```

`audit_stage.py` 与 `report.json` 的 SHA-256 分别为 `65db46e689fee52002a0c7918a0a4bef36cb8f686be72c74bdd69640de55b75a` 和 `b1b60578ae0066b13048a5251535b572d6e2e3c0a5b4cf097399819fcce9998b`。复跑比较交付摘要、阶段计数和逐题名次，耗时另记。

**已完成的研究轮如何补充判分审计。** 在上面的冻结检出中设置好相应任务的变量，将 `R` 指向已完成的原始回执。只把核验通过的 JSON 交给新版汇总器。原版没有记录答题与判分的完整请求计数，显示为未知。以下命令不发模型请求。

```bash
AUDIT_DIR=$(mktemp -d "$B/receipts/omni-verified-XXXXXXXX")
"$V" benchmarks/replay_omni_contexts.py --receipt "$R" --panels "$P" --dataset "$D" \
  --omni "$OMNI" --archive "$A" > "$AUDIT_DIR/audit.json" &&
  (cd "$B/checkouts/evolution-d46036955d" &&
    "$V" benchmarks/paired_round_report.py "$R" --baseline "$LEFT" --candidate "$RIGHT" \
      --panels "$P" --omni-audit "$AUDIT_DIR/audit.json" --output "$AUDIT_DIR/report.md")
```

`--omni-audit` 要求冻结清单完整、至少 100 对共同有效，并核对原件指纹、有效数、还原的上下文数及原生判分数。报告分别列出按历史重抽的差值区间和[缺失判分造成的差值范围](product-baseline.md#缺失判分能否改变对话结论)。历史编号可能共享对话，重抽区间只用于描述此次面板。

从 `2b485dd` 起，已有裁判输出的失败项也要核对回答与裁判交换指纹，再用原生解析器复现错误类型。`verified_judge_failures` 单列该数量，不加入 `verified_grades`。没有收到裁判返回时只核对已完成的回答。14 上旧研究 24 条和产品 v1 的 1 条 LoCoMo 裁判解析失败均可重放。分别改动回答、回答摘要、裁判返回、裁判摘要、异常类型，或把正常判分标为失败，六种情况都被拒绝。

从 `9970d64` 开始，每题每臂分别记录官方答题和判分请求与输出的联合 SHA-256，以及原始裁判响应。复算用原始问题、重建的上下文、日期和答案重新生成官方请求，再把保存的裁判响应交给官方判分函数。此操作核验响应解析和指纹，不再请求模型。单侧失败不阻止核验另一侧已完成的判分。无裁判回执的历史实验继续使用下面的旧版审计脚本。

## 核对补跑是否保留原始配对

OmniMemEval 和 MemoryAgentBench 的问答配对共用[恢复检查器](verify_pair_recovery.py)。用于跑完面板、仍有部分配对无效的情况。复制原回执到新文件，在冻结检出用原命令仅更换输出名，运行器按各自的有效性判定跳过已完成的配对。原回执和每次恢复后的文件都要保留。并发运行中不能复制半份面板充当完整首轮。

在 14 上保留评估时的工作目录和 Python 环境，先核对恢复链。下例的 `R` 指向该轮回执前缀，每增加一次恢复就在末尾追加文件名。

```bash
B="$HOME/best-memory-eval"
CHECK="$B/checkouts/evolution-fe7afa4c8b/benchmarks/verify_pair_recovery.py"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$B/venv/bin/python" -P "$CHECK" "$R.json" "$R-retry.json"
```

- 按历史和题号匹配，同一历史内的并发写入次序可以不同。协议、题目集合、题类和先行次序不能改变。任何已有共同有效配对的两臂记录都不能改动，原先两臂都答错也必须保留。
- 每次恢复只替换无效配对的两臂，`previous_attempts` 必须按序保留全部先前尝试。输出每份文件的 SHA-256 和每轮原样保留、新尝试、恢复有效的配对计数。共享初选超时可能让两臂都标错，仍只计一道无效题。
- 检查器只比较连续的回执快照。必须另行核对官方冻结面板、运行环境、检索及原生评分。无效配对和重试次数不给分母加题。正式对照仍要求每轮至少 100 个共同有效配对。

在 14 上以 `fe7afa4c8b1a2f237add18f4a35dc23e20e772af` 检查两套历史回执。FactCon 多跳语义排序首轮 96 对保持原样，4 对恢复有效。LoCoMo 相邻消息首轮 111 对保持原样，9 对重试后恢复 1 对。分别对两套临时副本改动预算、把有效判分从布尔值改成同值数字、删去失败记录或移除一道题，八次都被拒绝。

### 交付区间变化统计

从 `9daffa460ec178169219d3e4b2927ae517e179b0` 起，`paired_round_report.paired` 在双方均保存了实际上下文指纹与规范化原文区间时输出 `evidence.range_changes`。按来源逐段比较已合并的半开区间，忽略来源显示次序。各组分别记录有效题数和候选独胜、独负。仅换序归入原文不变，仍由 `changed_contexts` 统计最终输入是否变化。下列命令可用于已完成复核的 MemoryAgentBench 二值评分回执，无需重新调用模型。

```bash
PYTHONPATH="$B/checkouts/evolution-9daffa460e/benchmarks" "$B/venv/bin/python" - "$R-audit.json" <<'PY'
import json
import sys
from pathlib import Path
from paired_round_report import paired

data = json.loads(Path(sys.argv[1]).read_bytes())
result = paired(data["rows"], *data["protocol"]["arms"])
print(result["evidence"]["range_changes"])
PY
```

在 14 上对 24 份 FactCon 32K 开发审计文件中有区间和有效判分的 2,191 条记录，将两侧区间展开为来源和字符位置的集合，逐条核对双向包含关系，全部一致。这些记录包含重复使用的开发题，只验证统计实现。不能把结果分组当成选择某道题所用策略的依据。

## 离线核对对话上下文

`replay_omni_contexts.py` 适用于已有上下文指纹和可复原坐标的完整面板。按实际运行的渲染顺序重建 BestMemory 答题上下文，按发布归档读取对照产品的上下文。逐份核对长度、版本引用和 SHA-256，拒绝无效引用、越界和重复区间。审计使用已有答题、判分和原始历史，未重做索引排序或重新调用模型。旧版缺失指纹的回执无法事后补证。

运行时进入原实验冻结检出目录，使用原 Python 环境，AUDIT 指向审计提交 `bd823811503e2de978c01c3ccee5a7c66fd4b354` 的独立检出。参数 `-P` 让脚本通过指定的 PYTHONPATH 导入当时的运行器。两个本地检索方案互比时省去 `--archive`。以下以 LongMemEval-S 的 100 题留出面板为例，R 指向完成所有有效配对的回执。

```bash
export PYTHONPATH=src:benchmarks
"$B/omni-venv/bin/python" -P "$AUDIT/benchmarks/replay_omni_contexts.py" \
  --receipt "$R" --panels "$B/receipts/omni-longmemeval-s-visible-reserve-v3.json" \
  --dataset "$B/data/longmemeval-official/longmemeval_s_cleaned.json" \
  --omni "$B/upstream/OmniMemEval-ff13e4a5" \
  --archive "$B/assets/omni-top-contexts/maasv-omnimemeval-lme-20261101-r2.tar.gz"
```

审计输出回执和脚本指纹、共同有效题数以及已复原的上下文份数。配对胜负与执行顺序另用 `paired_round_report.py` 检查。只允许重试无效配对，保留原始文件及历次尝试，按历史与问题标识检查已经有效的行保持一致。

### 从坐标复原内置画像证据

14 在 `110c0f8` 从两份已登记的 LongMemEval-S 开发历史重放 102 个保存的形成响应，通过真实 Advanced 索引和召回交付 23 条内置画像事实及 80 条内联原文。两份答题上下文分别 59,984 和 59,970 字符，从版本坐标及类别编号逐字复原，引用和顺序均一致。验证耗时 249.135 秒，无新形成、答题或判分请求。该步骤只验证交付与复原，用同一版本另派发了原生三题开发预检。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/profile-parallel-fkRazvX4"
R="$B/receipts/profile-parallel-repeat-NIQqcoPt"
A="$B/receipts/omni-profile-recipe-replay-lPRzapHf"
D=$(mktemp -d "$B/receipts/omni-profile-recheck-XXXXXXXX")
cd "$B/receipts/omni-profile-recipe-3gdRPVqB/checkout"
export B D PYTHONPATH="src:benchmarks:$PWD:$S:$B/omni-deps:$B/arena-deps:$B/dbbench-skillnudge-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$B/omni-venv/bin/python" -P "$A/replay.py" "$S/comparison.json" "$R/comparison.json"
```

复算原件 `$A/replay-evidence.json` 的 SHA-256 为 `d0dd9e1d9ff9f354a2ccd0f6122d220be377474ecb9726b3ecc7e7a4b764058f`。只保存坐标的能力限于可逐字重建的证据。使用任意其他派生插件、临时来源或改写内容时，仍可使用原生答题与判分摘要，并在报告单列未复原的上下文。

同版本 LongMemEval-S 对 Maasv 归档的原生小样位于 `$B/receipts/omni-profile-recipe-3gdRPVqB`。第一个共同有效配对的候选交付包含 20 条画像事实及 41 条内联原文。只读复核重建双方 2 份实际答题上下文，并复算 2 次官方判分，未复原的上下文为 0。三份完整开发历史、3 对原生任务均已完成。冻结 Advanced 与 Maasv 公开上下文重答均为 3/3。候选共交付 50 条画像事实、115 条内联原文，形成请求 150 次。独立复核重建双方全部 6 份上下文及 6 次官方判分，均无缺失。最终 `native-audit.json` SHA-256 为 `c5a5c57e7ee7438a46d6652a09d7bc03d9d7ee49d988d4b8936828337bd3caf7`，绑定 `run/longmemeval-s.json` 的 `9c25e6c9a6d54f421a33169131dd5855965a8b5b9f6ad9f46e710947ead06de8`。此轮证明混合交付可完整复原。保存的 `prefix-checkpoint.json` 与 `prefix-audit.json` 的 SHA-256 分别为 `bc5ec0de829452804d6ae3d5d04e601d98c990f179ba44aaed3948a1efb7f51a` 和 `c80abf8389f33ce149a332b0d8574bdd40903320214a54acdbe30a40ad2af89d`。

## 远程入口

```sh
export PYTHONPATH=src
B="$HOME/best-memory-eval"
OMNI="$B/upstream/OmniMemEval-ff13e4a5"
python benchmarks/omni_dialogue.py --kind locomo \
  --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" \
  --panels "$B/receipts/omni-locomo-panels-v1.json" --freeze-only

# 第一轮只评分开发集。模型密钥使用交互式终端读取或运行环境注入。
python benchmarks/omni_dialogue.py --kind locomo \
  --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" \
  --panels "$B/receipts/omni-locomo-panels-v1.json" \
  --embedding-dir "$B/models/multilingual-e5-small" \
  --output "$B/receipts/omni-locomo-dev-v1.json" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --budget 48000 --limit 160

# MemoryArena 官方 MemoryClient 调用的独立记忆后端。
python benchmarks/memoryarena_backend.py --port 18080
```

MemoryArena 的配置中将 memory.memory_system_name 设为 best-memory-lexical、memory.base_url 设为 http://127.0.0.1:18080；向量实验使用 best-memory-hybrid 并加 embedding-dir 参数。实际任务数据和官方环境须先就绪。模型、裁判、Agent、环境和任务顺序由官方 runner 配置决定；两臂使用相同配置。

## 后续通用候选

每轮通过 `--baseline`、`--candidate` 选择具名策略。hybrid-neighborhood 将已授权命中的邻近原话补入候选，并优先保留相邻证据；hybrid-rerank 使用冻结的交叉编码器重排同一候选集。两种候选不使用题型、正确答案或评估专用提示。比较时重新运行两臂，固定原始面板、预算及回答与判分函数。例如：

```sh
# 对比已完成的 hybrid 和通用邻域策略
python benchmarks/omni_dialogue.py ... --baseline hybrid --candidate hybrid-neighborhood
# 另一独立消融：hybrid 对交叉编码器重排
python benchmarks/omni_dialogue.py ... --baseline hybrid --candidate hybrid-rerank \
  --reranker-dir "$B/models/bge-reranker-base"
```

`hybrid-window` 试验采用 WindowProcessor 的确定性四序号区间、精确来源引用、向量和全文索引，并通过来源链展开和投影排序只输出原始证据。它比较的是形成粒度与召回组织，不引入新的模型答题提示。

`hybrid-query-expanded` 作为独立开发候选，在原有全文通道前组合已有的 `ModelQueryRetriever` 插件。原始查询及最多四条通用补充检索表达共同参与全文排名，保留原始向量查询通道及既有融合、证据预算与官方答题流程。扩展模型只读取原查询，采用已有 JSON Schema 约束、512 token 上限、关闭思考，不读取问题类型、参考答案或评分结果。使用 `--baseline hybrid --candidate hybrid-query-expanded` 重新执行完整开发配对；只有开发评估展示稳定收益后，才冻结候选用于独立留出。

`hybrid-context-rerank` 对比 `hybrid-rerank`，只变更交叉编码器的输入。对有会话位置的原文，在打分时补充同一空间、连接、会话内已获准的前后相邻消息，各最多 256 字符。两臂使用同一 BGE 清单和 320 个重排候选上限，最终正文仍通过原来的预算与来源核验。LoCoMo 开发诊断表明，优先注入邻近消息虽然提升原话覆盖，也会减少可见会话数量。[LongMemEval-S 冻结开发面板](omni-longmem-context-rerank-dev-v1-report.md)已完成 120 道配对，普通重排 111 题正确，加入相邻消息后为 108 题。复现时使用 `--baseline hybrid-rerank --candidate hybrid-context-rerank --reranker-dir "$B/models/bge-reranker-base"`，沿用 48,000 字符和 160 条证据上限。

`hybrid-fused-rerank` 对比 `hybrid-rerank`，两臂使用同一候选与重排器。候选将初排和模型顺序按等权倒数排名融合，常量沿用检索的 60。LoCoMo 开发回执的 119 道有效配对中，纯交叉编码器排序新命中 15 条标注消息，同时丢掉初排命中的 7 条。新配置固定后在 LongMemEval-S 开发面板运行，传入 `--baseline hybrid-rerank --candidate hybrid-fused-rerank --reranker-dir "$B/models/bge-reranker-base"`。两臂共用 48,000 字符、160 条证据上限以及同一问答与裁判流程。

`everos` 使用已固定的 EverOS v1.8.0 原生服务 API（commit 1406d94），单独记录产品版本、实际嵌入和重排资产指纹、原生搜索方式及适配器代码。它与本地引擎共用同一 OmniMemEval 问题、回答、裁判、模型和最终字符预算。

### 公开高分产品检索上下文回放

榜单 cachly 的 LoCoMo 90.71% 使用私有重排器，Maasv 的 LongMemEval-S 91.20% 使用闭源服务。两者发布了逐题原始检索结果。本入口分别支持 `--baseline cachly-public` 和 `--baseline maasv-public`，通过 `--published-archive` 接收相应原始发布归档（[cachly LoCoMo](https://github.com/cachly-dev/OmniMemEval/releases/tag/cachly-locomo-results-20261030)、[Maasv LongMemEval-S](https://github.com/maasv-ai/omnimemeval-results/releases/tag/lme-20261101-r2)）。归档和官方数据均核对固定 SHA256，再逐一验证完整数据行、问题顺序、内容和成功状态。LoCoMo 使用 OmniMemEval 原生共享会话上下文去重函数，LongMemEval-S 使用原始 `search_context` 字段。仅将新评分所需的原始检索上下文传给官方回答函数，两个模型阶段均在当前远程环境重新运行。

回放保持发布时的上下文内容和顺序，字符预算必须能容纳完整面板的所有已发布上下文。候选使用同一上限。逐题回执包含发布上下文 SHA256，检索耗时为空，因为参照没有执行实时索引和搜索。本对照可比较同题、同回答模型、同裁判下的记忆上下文效果。产品的在线部署、索引、召回耗时及新数据适应能力仍需要原生服务实测；公开榜单也披露 cachly 曾根据 LoCoMo 失分题调整配置。

```sh
B="$HOME/best-memory-eval"
OMNI="$B/upstream/OmniMemEval-ff13e4a5"
PYTHONPATH=src "$B/omni-venv/bin/python" benchmarks/omni_dialogue.py --kind locomo \
  --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" \
  --panels "$B/receipts/omni-locomo-panels-v1.json" --split holdout \
  --baseline cachly-public --candidate hybrid-rerank \
  --published-archive "$B/assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz" \
  --embedding-dir "$B/models/multilingual-e5-small" --reranker-dir "$B/models/bge-reranker-base" \
  --output "$B/receipts/omni-locomo-cachly-public-holdout-v1.json" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --budget "$PUBLISHED_BUDGET" --limit 160 --concurrency 1
```

`PUBLISHED_BUDGET` 需覆盖选定面板发布上下文的实际最大字符数。14 服务器核验了 Cachly 的 1,540 条发布记录，留出面板去重后最长 29,715 字符，沿用两臂共同的 48,000 字符预算。LongMemEval-S 采用相同入口，指定其正式数据和冻结面板、`--baseline maasv-public`、对应发布归档和独立回执。14 服务器已核验 Maasv 的 500 道完整原始检索记录，开发面板最长 56,992 字符、独立留出最长 29,710 字符，开发轮次使用共同的 60,000 字符预算。两项对照均按至少 100 道共同有效题结算。

#### Counterparts LoCoMo 公开上下文回放

下例使用 `e13c3f5` 的历史 Advanced，传入公开对照名和本地原始归档。入口核验归档 SHA-256、题集和题目身份。两侧用同一答题模型和原生裁判重新运行，报告保留对照来源和协议。新主候选使用本页开头的统一预设。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/counterparts-locomo-public-1ewntBa0"
uv run --no-project scripts/eval.py --root "$B" --tier l2-3 --panels locomo \
  --rotation published-control-smoke-v1 --candidate-preset advanced --jobs 1 \
  --published-control counterparts-public --published-archive "$D/counterparts.tar.gz"
```

LongMemEval-S 同样支持 `--panels longmemeval-s --published-control maasv-public --published-archive "$B/assets/omni-top-contexts/maasv-omnimemeval-lme-20261101-r2.tar.gz"`。两侧共用 60,000 字符预算，可完整容纳发布上下文。LoCoMo 两侧共用 48,000 字符预算。用指定归档的统一入口跑开发面板，或者按[全量复测命令](#官方题集全量复测)用相同候选跑完整官方题集。正式验收还需要独立留出和可比的竞品端到端结果。

统一入口生成 `summary.json` 后，从仓库根目录离线复核小样。传入与运行时相同的归档，结果会重新核对官方抽样、答题顺序、归档正文和原生判分。LongMemEval-S 将下列面板、归档和运行目录替换为相应值。

```bash
PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" -P benchmarks/replay_screen_grades.py \
  --root "$B" --run-dir "$OUT" --panel locomo --published-archive "$D/counterparts.tar.gz"
```

2026 年 12 月 16 日，14 用 `e13c3f5` 跑通两个归档的原生答题。LoCoMo 与 LongMemEval-S 各 3/3 对有效，两侧分别均答对 3/3。候选为 `examples.evaluation_candidate:build`，它在正常 SDK 混合召回上按来源分配证据预算。初次统一汇总遗漏了归档适配器指纹，导致两份汇总拒绝接收原生回执。`12e0c95` 补齐指纹后，用同一批原生文件重新结算到独立目录，原答题记录和失败汇总保留，未发起新的模型请求。共离线核对 12 次原生判分。另已派发沿用 `counterparts-public-dev-v1` 的 LoCoMo 120 题开发批。

| 原件，相对于 14 的 `$B/receipts/published-controls-cli-UFCdynYE` | SHA-256 |
| --- | --- |
| `locomo/locomo.json` | `0a5e67f0a98b5ee4c869d5464e50b3a8562f6d4a43d4c6d287f15af6c6866018` |
| `locomo-settled/audit.json` | `b1c1587347965f9e26f027870f7d716a77999c3a68f97c5cc773d0a72d3b1cec` |
| `longmemeval-s/longmemeval-s.json` | `071377ce30cc0342c081cdbc15c75ac698ae1c18488ddc2ba6d02b4a24bc7364` |
| `longmemeval-s-settled/audit.json` | `07be6d16b547f834f306d0185e20381e9cb580b54160ae5912eca059ae637c68` |

在 14 上以提交 `23597ae` 和 OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e` 核验 [Counterparts 发布归档](https://github.com/mlapeter/counterparts-omnimemeval/releases/tag/omnimemeval-runs-2026-12)。10 份完整对话包含 1,540 条受支持类别的官方问题，检索状态全部成功。依照官方去重后，1,540/1,540 个上下文均在发布方实际提交的模型输入中逐字出现。去重后最小、中位、最大长度为 742、13,582、16,615 字符，均在 48,000 字符预算内。核验耗时 19.724 秒，未发起答题或评分请求。发布方的原有答案和评分不参与新对照。

以下参数冻结了本轮公开开发配对。推荐版从完整原始对话构建自己的记忆，两侧使用同一原生答题模板、模型、评分与预算。Counterparts 使用已发布的检索结果，其索引、写入成本和实时检索延迟不在这次测量范围。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/counterparts-locomo-public-1ewntBa0"
OMNI="$B/upstream/OmniMemEval-ff13e4a5"
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P benchmarks/omni_dialogue.py --kind locomo \
  --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" \
  --panels "$B/receipts/omni-locomo-panels-v1.json" --split dev --screen dev-pool \
  --rotation counterparts-public-dev-v1 --count 120 --seed best-memory-omni-v1 \
  --baseline counterparts-public --candidate recommended --published-archive "$D/counterparts.tar.gz" \
  --embedding-dir "$B/models/multilingual-e5-small" --passage-cache "$B/receipts/development-passages" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --budget 48000 --limit 160 --concurrency 1 \
  --output "$OUT"
```

复跑前将 `OUT` 指向新回执路径。模型密钥按终端提示输入。首次回执路径为 `$D/dev-pool.json`。这轮尝试 120 题，8 份历史上的 117 对共同有效。推荐 SDK 答对 106/117，Counterparts 公开上下文同环境重答为 105/117。推荐 SDK 7 胜、6 负、104 平。3 对无效中，推荐 SDK 侧有 2 次答题故障，Counterparts 侧有 1 次裁判故障。离线重建了 240 个答题上下文，复算 237 个有效判分及 1 次裁判解析故障。该面板用公开开发题，独立留出和正式 SOTA 验收另行结算。

将 `AUDIT_CHECKOUT` 指向包含 `--published-development` 的检出，用原运行检出的 SDK 和适配器复核。

```bash
export PYTHONPATH="$D/checkout/src:$D/checkout/benchmarks:$AUDIT_CHECKOUT/benchmarks:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P "$AUDIT_CHECKOUT/benchmarks/replay_omni_contexts.py" \
  --published-development --receipt "$D/dev-pool.json" \
  --panels "$B/receipts/omni-locomo-panels-v1.json" \
  --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" --archive "$D/counterparts.tar.gz"
```

| `$D` 原件 | SHA-256 |
| --- | --- |
| `counterparts.tar.gz` | `ac6d071b1db5b918f2a673d2361c66cb986523f0b36e2a133ba541116aa58a7e` |
| `preflight.py` | `c2f5134f8aebf7ed1e1a7dd5717c06500fd6a7523e7ec039dda68eb4c9a2015a` |
| `preflight.json` | `d69392c87a9437824ace1e8ca27925bdefdadf8674005fb031c95f3b443efbd3` |
| `dev-pool.json` | `a2547df88d9042b03add42fa638fe547295026693af13ee53bc594d9b59a26f8` |

14 的独立命令回执 `$B/receipts/published-development-audit-WMJYpQyO/omni-native-audit.json` SHA-256 为 `a2063ea888c2f2306403d04c213fbedc435f7370d99b057ba2654abd48d2b3ea`。

## AgentMemoryBench DBBench 标准任务

`official_dbbench.py` 直接使用固定官方版本的 DBBenchTask、系统提示、工具定义和 DBResultProcessor。标准数据共 300 道合成 MySQL 查询及行修改任务，按表身份冻结独立开发和留出面板，各约 150 道。开发在线模式在每道配对结束后按配置选择学习轨迹，执行反馈模式保留成功和失败的有效轨迹，留出模式从已完成的开发回执还原固定记忆，留出期间不再学习。

数据库通过单独的容器和私有 Unix socket 建立，每道题的每一臂使用新库和受限数据库账号。模型调用只执行单语句的标准查询、INSERT 和 UPDATE；官方评分器的字面量解析使用 `ast.literal_eval`，相同评分逻辑用于两臂。容器镜像实际 ID、MySQL 版本、数据和面板指纹、模型与适配器指纹均写入回执。

```sh
B="$HOME/best-memory-eval"
PYTHONPATH=src python benchmarks/official_dbbench.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --dataset "$B/data/agentbench-db-native/standard.jsonl" \
  --panel "$B/receipts/agentbench-db-panel-v1.json" --freeze-only

PYTHONPATH=src python benchmarks/official_dbbench.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --dataset "$B/data/agentbench-db-native/standard.jsonl" \
  --panel "$B/receipts/agentbench-db-panel-v1.json" \
  --image "$MYSQL_FIXTURE_IMAGE" --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --output "$B/receipts/agentbench-db-dev-v1.json"
```

留出评估使用相同命令、独立输出，追加 `--split holdout --training-receipt "$B/receipts/agentbench-db-dev-v1.json"`。`--smoke` 对无记忆基线运行前 3 题，对 SkillNudge 运行前 6 题。请使用独立回执。评估结果必须至少有 100 道共同有效任务才能进入正式报告。

### DBBench 的 streamICL 与组合对照

原生入口接受 `--baseline stream_icl` 和 `--baseline skill_nudge_stream_icl`，使用本地固定的 streamICL 向量资产。组合对照按论文参数最多交付三条技能和两条示例。两侧使用同一 MySQL 镜像、冻结题单、官方工具及判分和动作模型，各自从空状态学习。配置的 SDK 可以使用环境实际发出的二值终局奖励，奖励与聊天记录分别保存。原生复核在临时库中重放动作、观察、状态、评分和终局奖励，并校验对照的源码和编码器指纹。回执另外保留动作模型的已报告 token 和首轮注入字符。组合、单独 streamICL 与之前的 SkillNudge 分别计分。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/agentbench-streamicl-1HwMyQXj"
D=$(mktemp -d "$B/receipts/db-native-combined-XXXXXXXX")
V="$B/dbbench-venv/bin/python"
export PYTHONPATH="$S/deps:src:benchmarks:$PWD:$B/dbbench-skillnudge-deps:$B/product-e5-deps:$B/arena-deps:$B/omni-venv/lib/python3.12/site-packages"
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
args=(--agentbench "$B/upstream/AgentMemoryBench"
      --dataset "$B/data/agentbench-db-native/standard.jsonl"
      --panel "$B/receipts/agentbench-db-panel-v1.json"
      --image sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63
      --stream-icl-model-dir "$S/bge-base-en-v1.5")
"$V" -P benchmarks/official_dbbench.py "${args[@]}" \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 \
  --baseline skill_nudge_stream_icl --memory-profile configured \
  --candidate-factory examples.evaluation_candidate:execution_examples \
  --embedding-dir "$B/models/multilingual-e5-small" --budget 24000 --limit 30 \
  --screen l2-5 --rotation native-combined-v1 --output "$D/paired.json"
"$V" -P benchmarks/replay_dbbench.py "${args[@]}" \
  --receipt "$D/paired.json" --output "$D/native-audit.json"
```

通过 `BEST_MEMORY_API_KEY` 注入模型凭据。扩大到完整开发池时使用 `--screen dev-pool` 和新回执。命令中的 `execution_examples` 是普通 SDK 装配，可替换为其他显式配置的候选。该接入沿用已暴露的合成数据面板，开发结果和独立留出分别结算。

配置的 SDK 可从完整开发回执运行冻结表复验。沿用同一命令的候选、模型、预算和对照，去掉 `--screen` 和 `--rotation`，追加 `--split holdout --training-receipt "$TRAIN"` 并使用新的输出路径。原生复核命令也需要同一份 `--training-receipt "$TRAIN"`。开发回执必须覆盖冻结开发池的全部 151 道任务，并有至少 100 个共同有效配对。运行器重放开发期已保存的 SDK 形成响应，恢复原生对照快照，核对实际候选装配和表隔离后才进入留出任务。留出期间双方只读恢复的状态。开发和留出若使用不同提交，新检出须能读取训练提交的 Git 对象，例如 `git fetch origin "$TRAIN_COMMIT"`。运行器会核对训练入口的源码摘要及共享模型和对照适配器；SDK、装配、数据、模型和其余执行协议仍须一致。现有 DBBench 表留出此前已用于其他实验，正式独立验证需要新的未接触数据。

14 已使用真实但未完成的开发回执验证拒绝路径，并用同一实际协议生成的合成测试回执验证了跨提交读取训练入口、151 个开发任务与 149 个表隔离任务的协议。验证没有运行留出题或请求模型。219 项 SDK 测试、46 项评估契约测试及 Ruff 均通过。原件 `$B/receipts/dbbench-holdout-contract-fhPdHKR8/contract-proof.json` 的 SHA-256 为 `404586043f4b536b34ab11dadba04cf1e8c1d65b5b3e70a447d8877237aa6f8e`。

14 在 `4e1b47e` 完成五题组合对照，**5/5 对共同有效**。配置执行经验的 Advanced 答对 **4/5**，原生 SkillNudge 加 streamICL 答对 **5/5**，Advanced 0 胜、1 负。原生复核重放两侧各 19 个动作和 10 次实际终局奖励。SDK 另重建 5 次首轮注入和 10 条保存的形成响应。组合对照写入 5 条真实轨迹及 1 条技能，后四题实际注入 1,389～4,114 字符。两侧动作模型均调用 19 次，Advanced 和组合对照的已报告输入分别为 62,767 和 32,938 token。Advanced 的形成调用为 10 次，召回 p50 为 104.46 毫秒。纯 streamICL 另用合成问句验证快照恢复和注入逐字一致，未请求模型。此次是已暴露开发池的五题预检。

预检原件在 `$B/receipts/db-native-combined-dev-ijRNyWRp`。Ruff、219 项 SDK 测试及 45 项评估契约测试均通过。同一开关和候选开始 151 道完整开发配对，目录为 `$B/receipts/db-native-combined-151-erQR4DoK`。该轮从空状态重建双方历史，复用冻结题序和控制配置。

| 预检原件 | SHA-256 |
| --- | --- |
| `paired.json` | `37bae9783a5ae00079e1ec033eb426e5a2891f1cea9038d8cafbfa57b8a9dddf` |
| `native-audit.json` | `ae2c000c8ff1e33e16b6cbdbf593e9f8251f1e2ad4e0343fc632125dbaca75ff` |
| `candidate-proof.json` | `468b34af8ca63a67d7d1385c2fc8d2164bf86d51e57afa0ea011d86c551f3baf` |
| `stream-probe.json` | `5e6a77bf4bb966aa558b3de2dcf0ce05d486d8384baa1e41d5d32d6af57133e2` |

151 道开发题已生成完整双臂回执。一次共享 MySQL 实例和一次逐题重建实例的严格审计都在原生索引 62（冻结序列第 48 题）的同一条工具消息失败。组合对照当时执行了没有 `ORDER BY` 的 `information_schema.COLUMNS` 元数据查询，重放返回相同的完整行及重复次数，行序不同。原始记录保留。缺少通过的严格审计，本轮分数暂不结算，150 张扩展表的冻结复验仍未启动。

| 完整开发原件 | SHA-256 |
| --- | --- |
| `db-native-combined-151-erQR4DoK/paired.json` | `59d6714b7aaa35de2bb329b5a7dd71a5039bad58d36cf5d289dffc55404112db` |
| `db-native-combined-151-erQR4DoK/strict-isolated-replay.log` | `69f38252872e2af58cc1d95d9b24961abc067661b4b91a3c2ee143d585871429` |

### 原生 DBBench 的严格重放重试

14 对上述顺序差异单独开启 6 个合成 MySQL 实例。第 3 和第 6 次均逐字重现完整工具消息、8 个动作及原终局结果。其余 4 次在返回相同行集合、顺序不同的位置失败。未调用模型，也未替换已保存的工具消息。原件 `$B/receipts/db-native-metadata-order-retry-probe-ApcDtGEp/probe.json` 的 SHA-256 为 `74515a87803c614e583977904c823aeaab79022851c57fc59fd6ebf2e51eb0c3`。

`9975380` 增加可选 `--row-order-retries`。只在观察值的完整行与重复次数一致、顺序不同时启动新实例，从头重放该臂。消息、动作、终止状态及得分仍须与原回执逐项一致。其他差异继续报错。默认重试次数为 0。`aabe83b` 让标准开发回执可继续用最初冻结的运行器模块校验，扩展表和留出命令才加载对应辅助模块。

14 已用 4 个离线探针核对成功重试、其他差异、重试耗尽和关闭重试。完整 151 题严审使用原运行器与新版审计入口，运行目录为 `$B/receipts/dbbench-combined-retry-strict-tTRYCZMc`。按每 32 题重建一次原镜像实例，允许最多 12 次顺序重试，整轮 98 秒逐字复现 **302 条轨迹、1,222 个动作**和所有原生判分。实际重试次数为零。

| 指标 | SkillNudge 加 streamICL | BestMemory 执行经验 |
| --- | ---: | ---: |
| 原生正确 | 113/151 | 116/151 |
| 答题模型请求 | 673 | 559 |
| 返回 token 用量的答题请求 | 666 | 556 |
| 已报告输入 / 输出 token | 1,730,226 / 204,987 | 2,979,293 / 133,866 |
| 单任务耗时 p50 秒 | 9.714 | 7.865 |

BestMemory 独胜 8、独负 5、持平 138，差值 **+1.99 个百分点**。按 130 张表做 10,000 次有放回重抽，差值的描述性 95% 区间为 **[−2.67, +6.80]** 个百分点。BestMemory 增加 302 次形成请求，召回期间未调用生成模型。开发结果用于确定迁移候选。这次审计核对原生轨迹和得分，扩展表将从已审计的训练状态重新比较两臂。

上述目录的 `run.sh` 通过 `PYTHONPATH` 加载原冻结运行器，从新版检出执行审计脚本。`audit.json` 的 SHA-256 为 `79108040771a7068abcd98351b5ab450ed9f7fadba820f5017146b1526ef3627`。`paired-metrics.json` 的 SHA-256 为 `e180f7172ffe1665b5a256cf05fa0253154937977e61c2d23183231b1a245325`。

### DBBench 扩展表的迁移题单

官方发布的 `dbbench-env_train` 包含 4,803 个可在 MySQL 执行的任务。`prepare_dbbench_transfer.py` 从固定官方 Git 对象读取它和 `standard.jsonl`、`dev.jsonl`，筛除已知表名、初始表值或题面重复项，从标准 MySQL 面板已有的读、插入、更新类型各取 50 个新表任务。筛选只读宿主可见字段与任务类型，输出固定源版本、题号和散列，不包含题面或标准答案。每张表只取一道题。该数据属于官方扩展训练库，本项目把它用于隔离表迁移，官方标准面板的成绩另行报告。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/dbbench-public-transfer-XXXXXXXX")
PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" -P benchmarks/prepare_dbbench_transfer.py \
  --agentbench "$B/upstream/AgentMemoryBench" --output "$D/panel.json"
```

第一版题单在 14 的空库预检遇到原生 MySQL 标识符超长错误。准备程序在建表前按 [MySQL 标识符长度](https://dev.mysql.com/doc/refman/8.0/en/identifier-length.html)和[表及列命名](https://dev.mysql.com/doc/refman/8.0/en/identifiers.html)筛除无法初始化的输入，排序种子、分层、数据和模型可见内容保持固定。初版保存在 `$B/receipts/dbbench-public-transfer-ntB6AXjB`，没有请求模型或读取评分，修正后重新冻结有效题单。

修正后的题单在 `$B/receipts/dbbench-transfer-native-4PJE36ui` 两次生成，逐字节一致。保留 150 张独立表，原生脚本在 MySQL 8.0.44 实际初始化全部 150 张表并核对植入行数，耗时 32.452 秒，模型请求及判分均为零。`panel.json` 的 SHA-256 为 `9a990efefdfc05cdddef2562365d0c092f7737b2d499c1fc7a83a62e3dfd37a1`。`fixture-proof.json` 为 `245fe8cc01c387ce9b9cdb74b6dac188c600a60f05ebbbe0eb7605af1695e511`。原生审计入口已用实际元数据验证完整协议，拒绝了重排题单和正在运行的未完成开发回执。

迁移执行沿用冻结表复验命令和完整标准开发回执，保留标准 `--dataset` 与 `--panel`，再向执行和原生复核命令传入下方两个参数。运行器重新核对封存题单与上游对象，并在回执中登记实际扩展数据、题单和对应的标准训练题单指纹。迁移任务从同一训练状态只读召回，评估结果归入扩展表面板。

```bash
UPSTREAM_DB=9dfda8dede15bf16518524e4614ed89344795413
git -C "$B/upstream/AgentMemoryBench" show "$UPSTREAM_DB:data/dbbench/db_out_new.jsonl" > "$D/db_out_new.jsonl"
transfer=(--transfer-panel "$D/panel.json" --transfer-dataset "$D/db_out_new.jsonl")
```

14 的等待入口 `$B/receipts/dbbench-frozen-public-transfer-fMDg9a9e/run.sh` 已固定当前 Advanced 执行经验配置和原生 SkillNudge 加 streamICL。等待入口核对标准开发任务已结束、151 道题有至少 100 个共同有效配对、原生回执复核摘要一致，然后从冻结状态执行 150 道扩展表复验。等待入口每次最多守候一小时，标准开发进程独立运行。扩展复验成绩单独归档。

标准开发轮完成严格复核后，14 在 `$B/receipts/dbbench-150-frozen-transfer-1GLD8xM1` 启动上述固定策略的扩展表运行。使用 `b23b7b6` 的迁移入口，并校验候选 SDK、候选适配器和 StreamICL 适配器与训练提交一致。`run.sh` 校验训练和审计摘要、151 对共同有效训练任务及 150 张预检表之后才加载模型。脚本 SHA-256 为 `fdf432f4b89d6ce8560a7eb922cc7546179d36c2a55a8839ce636c323cf331b2`。

#### 150 张新表的冻结迁移在线回执

在线执行已结算 **150/150 个共同有效配对**，覆盖 150 张与训练不重合的表。冻结的 BestMemory 执行经验装配答对 **111/150**，原生 SkillNudge 加 streamICL 答对 **106/150**。候选独胜 8、独负 3、139 对持平，差值 +3.33 个百分点，双侧精确 McNemar p = 0.2266。两侧均无无效判分。按 150 张表有放回重抽 10,000 次，差值的描述性 95% 区间为 **[−0.67, +8.00]** 个百分点。按三种操作各 50 题拆分，查询均为 27/50，插入为 42/50 对 41/50，更新为 42/50 对 38/50。原论文主表与这份扩展题单分开比较。

| 在线记录 | BestMemory | SkillNudge 加 streamICL |
| --- | ---: | ---: |
| 动作模型请求 / 报告用量的请求 | 614 / 611 | 691 / 686 |
| 已报告动作输入 / 输出 token | 3,493,285 / 172,594 | 2,097,606 / 227,837 |
| SDK 召回 p50 毫秒 | 551.33 | — |

冻结迁移未调用 SDK 形成模型。表中模型用量只计动作请求。候选发起较少动作请求，输入 token 多约 66.5%。14 原件 `dbbench-150-frozen-transfer-1GLD8xM1/paired.json` 的 SHA-256 为 `ffa5b132050ddfbaa47d6ee5fc0c877022c10daa4c1ad188a1a1c4bf52581cd3`，启动预检 `launch-proof.json` 为 `8935cd25e3728887aadfb8b9b2d41f4dd24ffdfdbbd964115f164fd01706269f`。

`run.sh` 随后用原镜像、官方环境与冻结版本执行严格复核，逐字重现 **300 条轨迹、1,297 个动作**及全部判分。5 条轨迹因无显式排序的数据库行序到新实例重试，共重试 14 次。最终均逐字匹配原始工具消息。在线回执写完后约 257 秒生成 `native-audit.json`，SHA-256 为 `a97cf35f76ca7d246ce22dd3d5b8849d0bde09c75aa17f7e88e9a8ed90fdc13e`。

### DBBench 双方平衡先行与原生复核

`062014101cc97c2c10af162efdabb9327621e259` 固定开发 151 题、130 张表，留出 149 题、135 张表。两组没有共用表，本轮复用了旧协议的题单。每张表和整轮的先行次数差均至多为 1。BestMemory 在开发先答 76 次，在留出先答 75 次。分组仅用于安排调用顺序。任务顺序、官方提示、评分和记忆输入均不含这项信息。两侧在同一题都作答结束后才按各自有效轨迹学习。开发采用 `trajectory-feedback`，技能按组装插件输出顺序交付，[序列化费用计入预算](../docs/guides/retrieval.md#把交付格式计入证据预算)。与上一轮同时改变了先行方与技能交付，跨轮差值无法单独归因于排序。

使用固定的 AgentMemoryBench 提交 `9dfda8dede15bf16518524e4614ed89344795413`。下面的命令在冻结的 BestMemory 检出中运行。模型密钥交互输入。

```bash
B="$HOME/best-memory-eval"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps"
V="$B/dbbench-venv/bin/python"
IMAGE=sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63
R="$B/receipts/agentbench-db-ranked-balanced-dev-v1.json"
inputs=(--agentbench "$B/upstream/AgentMemoryBench" --image "$IMAGE"
        --dataset "$B/data/agentbench-db-native/standard.jsonl"
        --panel "$B/receipts/agentbench-db-panel-v1.json")
"$V" benchmarks/official_dbbench.py "${inputs[@]}" \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 \
  --baseline skill_nudge --memory-profile trajectory-feedback --formation-max-tokens 4096 \
  --budget 24000 --limit 30 --output "$R"
```

每臂结束即原子替换回执。恢复时校验整份状态指纹、面板前缀、双臂顺序和协议，按已提交题目恢复 SkillNudge 快照并重放 BestMemory 形成请求。末题的 `pending` 保留已完成动作。若故障发生在形成中，恢复后重新执行该题尚未提交的整理。无有效得分的轨迹不进入该侧记忆。正式轮要求完整面板和至少 100 对共同有效判分。旧版回执请用原提交复核。

复核时从运行提交 `062014101cc97c2c10af162efdabb9327621e259` 加载原模块。将 `AUDITOR` 指向检出 `0c9187720e8da81a31b9720574b96883f55e623b` 下的 `benchmarks/replay_dbbench.py`。在冻结运行目录使用 Python 的 `-P`，按环境变量 `PYTHONPATH` 优先加载已登记的原运行器和任务模块，仅从复核器所在目录补充独立的 `dbbench_fixture`。官方镜像的初始化进程和正式服务先后占用同一个套接字。复核器等到主线程属于 PID 1 才交付连接。

```bash
export PYTHONPATH="$PYTHONPATH:$(dirname "$AUDITOR")"
"$V" -P "$AUDITOR" "${inputs[@]}" --receipt "$R" --tasks-per-fixture 1 \
  --output "${R%.json}-native-recheck.json"
```

每个有判分的轨迹使用独立库，只重放记录中的助手动作。出现带库名的表或列错误时，仅从工具错误的限定名恢复程序生成的临时库标识，全程仍在隔离的合成实例中运行。官方任务重新产生系统消息、用户问题、工具观察和判分，逐字比较。无排序条件的元数据查询可能随实例内部状态改变行顺序。上述命令为每一对题重建一次实例，未指定时整轮共用一个实例。每 32 对重建和每对重建均出现过元数据行序差异，实例隔离不能保证未排序查询逐字复现。换批次必须使用新审计文件，保留首轮复核和失败记录。该选项不改变答题运行器和给分。详见[开发轮复核记录](agentbench-db-ranked-balanced-dev-report.md)。

开发轮通过复核后，保留开发回执，两个命令都换用独立的 `agentbench-db-ranked-balanced-holdout-v1.json` 路径并添加 `--training-receipt "$B/receipts/agentbench-db-ranked-balanced-dev-v1.json"`。运行器另加 `--split holdout`。留出固定两侧记忆，核对训练回执指纹、基线状态和空形成记录。禁止用留出结果选参数。

加 `--smoke` 的 SkillNudge 预检覆盖 6 题和首次整理周期，使用独立输出。14 上 MySQL 8.0.44 复现了 12 条轨迹的 44 个动作与全部判分，另行重放了 6 次形成请求。冒烟回执 `agentbench-db-ranked-balanced-smoke-v1.json` 的 SHA-256 为 `cfa5b49cbcd68549f830af97da2524e44d329ec74dbbdc5bcee6f68bd74b2f07`。预检不计入正式结果。

### 用已完成操作补充技能

冻结提交 `fe5ac5c2f331430f0610175be5e7ee2a41c9f234`。沿用前述 DBBench 均衡开发命令，两侧重新答题，使用独立的 `agentbench-db-examples-dev-v1.json`。增加 `--example-limit 3`，保持默认的相关经历和修订策略。使用相同模型、原生操作、题序、反馈信息、先行顺序、24000 字符与 30 条的总预算。基线为原生 SkillNudge。仍按 151 题完整开发面板和至少 100 题共同有效判分报告，主要指标为与该轮基线的配对正确率差。6 题接入检查单列 `agentbench-db-examples-smoke-v1.json`。

- 每题双方均结束后，仅对 BestMemory 自身已取得成功反馈的轨迹派生一条 `example`，父版本为完整经历。标题取原请求，正文仅含原请求和有对应工具响应的函数名与参数。没有工具响应的最终提交、工具输出、助手说明和奖励字段不写入示例。一次成功可包含中间失败的动作，不能认为每个步骤都正确。
- [按标题检索和分层组装](../docs/guides/retrieval.md#按标题找示例并按层限制交付)将示例与技能分别匹配，沿用倒数排名融合。单次最多 3 条示例，未开启时为 0。示例不参与技能整理的支持材料和修订目标。召回不读取评估类别、题号或参考答案。
- 在同一检出运行 `replay_dbbench.py` 和 `replay_trajectory_memory.py`。前者复核原生动作与打分，后者重建首次模型输入并分别统计技能与示例。留出从完整开发回执重放并保持双方记忆固定。不要用留出表现选择条数。
- 开发前仅用平衡轮冻结的 151 条既有轨迹按序回放，未重新答题。核对 151 次形成请求指纹、每次选中的示例是否来自之前已成功的轨迹，以及请求和动作是否逐项一致。104 条成功经历中有 83 条至少命中过一次。分别有 1、1、2、147 题取到 0、1、2、3 个示例。上下文新增字符中位 2992，最大 4981。该检查只说明证据供给发生变化。

**复核来源**　14 服务器上的 6 题接入检查重现了 12 条原生轨迹、47 个动作和 6 次形成请求。6 题分别拿到 0、1、2、3、3、3 个示例，合计涉及 5 条不同的既往成功经历。冻结答题提交仍为 `fe5ac5c`。SDK 从 `736260e` 起提供[可选示例形成插件](../docs/guides/formation.md#从成功经历提取操作示例)。在相同的原生预检轨迹上，新实现重建出相同的首轮请求指纹、示例引用及来源序号。这不保证重新采样时的成绩。

[动作示例开发轮复核报告](agentbench-db-examples-dev-report.md)记录了单实例逐臂独立建库和每题重建实例的两次完整回放。后者指定 `--tasks-per-fixture 1`，两次均复现了 302 条轨迹。预检共用一个实例。使用 `0c2834b05afcbd7bec7909039df8e3f5ae84668d` 检出中的 `benchmarks/replay_trajectory_memory.py` 做额外独立核对。工作目录和 `PYTHONPATH` 保留原评估检出，用环境变量 `ORIGIN_AUDITOR` 指向新脚本的绝对路径。令 `R` 指向示例轮回执，原生复核输出使用同一前缀。留出复核再加开发轮的 `--training-receipt`。

```bash
"$V" -P "$ORIGIN_AUDITOR" --receipt "$R" --native-audit "${R%.json}-native-audit.json" \
  --output "${R%.json}-origin-audit.json"
```

重建时从此前已经成功的原生记录推导可用示例。按工具调用顺序核验请求、动作、父版本和正文，同时核对真实首轮输入。开发集每次先核对交付再加入该题，留出只使用冻结的开发集。`example_origins` 与 `examples` 一一对应，记录原生任务索引，不复制工具正文。索引不能用于选择示例。移除预检中的来源映射后，复核拒绝该次交付。

| 预检文件（位于 `$B/receipts/`） | SHA-256 |
| --- | --- |
| `agentbench-db-examples-smoke-v1.json` | `cee08a53c82a7815c795523c914253b7ec83591e775034e4965af90ea9e7404d` |
| `agentbench-db-examples-smoke-v1-native-audit.json` | `78444127d745a6d4e0c996d98c23e0033ebbf3c3b8d52385f430cecbe97decc2` |
| `agentbench-db-examples-smoke-v1-memory-audit.json` | `f3efa8c955de4b688bb49e75cad7b72dc888d7a813b645b79d90a1db41a51470` |
| `agentbench-db-examples-smoke-v1-origin-audit.json` | `f3542532db5f34745525dc0193d76af965405767bd26bf456d842129ae535b54` |

### DBBench 形成回放与单条经历对照

对上述平衡轮，在 `062014101c` 检出中沿用 `PYTHONPATH`、`V`、`R`。把 `REPLAY` 指向 `073e18d30ebe9c500d047996b780286c861d8ddc` 检出中的 `benchmarks/replay_trajectory_memory.py`。使用 Python 的 `-P` 选项，确保导入评估时的引擎和适配器。

```bash
"$V" -P "$REPLAY" --receipt "$R" --native-audit "${R%.json}-native-audit.json" \
  --output "${R%.json}-memory-audit.json"
```

脚本校验原生审计与回执的对应关系、代码摘要及每题形成请求的指纹和边界。开发按任务顺序先读取再学习，留出加相同的 `--training-receipt`，恢复开发状态后只读。区分模型提案数、末尾可读技能及版本、逐题召回的技能和交付字符。平衡轮只记录了原生历史，注入量是按冻结代码重建的估计。

**单条经历对照**固定在 `cd5dc7086d1a670e612b70439d44f5507268ca25`，运行、原生复核和记忆回放都在该提交执行。沿用平衡轮的开发命令，增加 `--no-related-support`，将 `R` 改为 `$B/receipts/agentbench-db-current-episode-dev-v1.json`，设置 `REPLAY="$PWD/benchmarks/replay_trajectory_memory.py"`。先用 `--smoke` 和独立的 `agentbench-db-current-episode-smoke-v1.json` 做接入检查。新回执记录双方首次请求的消息指纹，记忆回放额外核对 BestMemory 每题实际发起调用时的首轮消息，不记录第二份正文。指纹只能核对客户端提交的消息。

这轮关闭[其他同层经历作为支持材料](../docs/guides/formation.md#独立形成与自动修订)，保留旧技能修订、原生任务、反馈、模型、答题提示和判分。默认相关检索的 12 条总名额由两个层均分变为仅分配给目标层。旧技能多于 6 条时，修订候选的数量也可能变化。以完整开发面板的共同有效配对正确率和相对 SkillNudge 的差值为主，技能数仅用于诊断。不得根据留出选择开关。独立模型调用有波动，跨轮分数变化不能直接归因于该选项。两轮均不改变 SDK 默认值。

单条经历预检回执 SHA-256 为 `6077a5af0f2b86644e667acdce97ed9d166aebbc2c8a4e2312ded86166f98fb2`。原生复核覆盖 12 条轨迹、43 个动作与全部判分，记忆回放核对了 6 个 BestMemory 首轮输入和 6 条形成响应。这组没有形成技能。非空技能在合成经历上单独检查，开发时下一次请求与冻结恢复后均注入 47 字符，指纹核对通过。两项预检均不计作正式答题结果。

独立技能形成候选通过 `--memory-profile trajectory-skill` 启用。原始成功轨迹仍作为底层证据，使用通用 `EvidenceCurator(transitions={"episode": "skill"})` 从完整经历提炼可迁移技能。形成模型配置来自同一模型服务，关闭思考、默认 4096 输出 token；回答和评分保持原生协议。开发回执记录模型形成响应和请求指纹，恢复开发前缀及留出初始化时必须精确重放，沿用新的独立输出路径保存结果。

真实原生方法对照通过 `--baseline skill_nudge` 选择官方 AgentMemoryBench SkillNudgeMemory。沿用官方技能选择、周期整理及默认关闭 few-shot 的配置，模型、凭据与独立存储路径由运行器注入。两臂完成后将有效任务反馈交给原生 SkillNudge；候选继续采用自己的形成策略。回执保留原生技能文件内容和待整理反馈窗口，留出复用冻结状态。该对照的冒烟覆盖六道题，确保跨过默认五题的整理周期。

未约束 JSON 的技能形成试验保留两份未完成回执：`agentbench-db-skill-dev-v2.json` 在 107/151 道共同有效题后中止（候选 78/107，无记忆 74/107，SHA256 `6d3aade580a164dfa50abe5c0cc39d0368e5d954976e9573f0871dd3c21756de`）；`agentbench-db-skillnudge-dev-v3.json` 在 19 道已结算题后中止（SHA256 `77ddc69bbd8e86da725f6f09279ec99653f17cd9dff9f5a15145b74dde87c167`）。两轮均因形成模型非法 JSON 中止。新的官方 Curator 使用 `Model.complete_json` 和显式 JSON Schema；已确认模型服务支持该结构化请求。形成回放的请求指纹同时包括操作类型、提示及 schema。六题结构化冒烟产生六次真实形成响应，原生技能库含一条记录；成功使用无有效模型凭据重放（SHA256 `a67a5163605968becc19c0a4f3471e47b4d64b55c5b268ee54f47df9ef2036e9`）。新协议使用独立回执重跑相同面板，旧回执保留各自原始协议。

新的通用执行反馈候选 `--memory-profile trajectory-feedback` 记录真实观察、工具调用和官方执行结果。只接收有效布尔评分的轨迹，包括任务失败；反馈作为直接来源，Episode 以 `trajectory.outcome` 结构断言表达已观察结果。官方 `EvidenceCurator` 可指定该谓词，产生有原始依据的技能，在线通过 `lexical.bm25` 仅召回 Skill 层。此候选无答题、评分或题类特定提示调整，采用与原生 SkillNudge 相同的任务反馈。使用独立开发回执，形成模型原始结构化响应可重放。已启动的 v4 独立留出使用既有冻结提交和原候选，不借助留出结果修改此机制。

执行反馈候选的 6 道真实冒烟中，两臂均为 5/6。候选的 6 份原始轨迹包含一份失败轨迹，各产生一条形成响应。远程采用只会抛错的形成模型替身完成 6 条响应的指纹核验与顺序重放。冒烟回执 `agentbench-db-feedback-smoke-v1.json` SHA256 为 `a2e04120a4bd5a4f14a7ac8e426ece7381d7bb6ae4a7fa521224f8c1f3a7588c`。

### 形成时限制额外依据的正文预算

固定运行器与 SDK 为 `42414eb497b0a6776886321a231d3db680bcd9f5`。在 [DBBench 均衡开发配置](#dbbench-双方平衡先行与原生复核)里只增加 `--max-support-chars 4096`。这是同层额外正文的字符上限，保留整条经历。4096 是预设的通用限制，未用留出成绩做搜索。仍保留当前经历、旧技能修订、执行反馈和默认词项检索，不启用动作示例。模型、官方任务、回答提示、评分、记忆交付上限与先行方规则保持一致。ALFWorld 的轨迹反馈配置也支持同一个参数。两端都把值写入协议，恢复时核对。

**开发回放**　在 `d4b405b02c85cf5f82f198f9c5635068073ea79a` 上用 [151 题的开发回执](agentbench-db-ranked-balanced-dev-report.md#远程回执)复现了 151 次原始形成请求。对每题记录先恢复原整理器的模型响应，再让带有 [support.budget](../docs/guides/formation.md#限制额外依据的正文总量) 的整理器处理同一父版本和候选，第二份输入只记录长度，不生成新提案、不改变后续训练状态。逐项核对父项和修订目标不变，额外依据依序按完整正文能否装入筛选，重新编号。149 次输入变短。额外依据从中位 6 条变成 1 条。其中 3 次没有额外依据，88 次保留 1 条，60 次保留 2 条。模型用户消息的中位长度从 27692 变为 7535 字符。这是离线容量检查，无法推断新模型选择、技能数或答题得分。

**正式开发协议**　按前文设定 `B`、`V`、`MODEL_ENDPOINT`、`inputs` 和 `PYTHONPATH`。先用独立输出 `agentbench-db-support-budget-smoke-v1.json` 和 `--smoke` 复查 6 道接入样本。正式开发重新建库和作答，不导入预检状态。

```bash
R="$B/receipts/agentbench-db-support-budget-dev-v1"
"$V" benchmarks/official_dbbench.py "${inputs[@]}" \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 \
  --baseline skill_nudge --memory-profile trajectory-feedback --formation-max-tokens 4096 \
  --max-support-chars 4096 --budget 24000 --limit 30 --output "$R.json"
"$V" benchmarks/replay_dbbench.py "${inputs[@]}" \
  --receipt "$R.json" --output "$R-native-audit.json"
"$V" benchmarks/replay_trajectory_memory.py --receipt "$R.json" \
  --native-audit "$R-native-audit.json" --output "$R-memory-audit.json"
```

以 151 题开发面板中至少 100 对共同有效题的正确率和相对原生 SkillNudge 的配对差为主。单列失败、原生轨迹、形成请求、首轮输入指纹及交付计数。只有通过原生与记忆复核且候选胜出，才将这套配置推进冻结验证。比较不同轮次时，双方调用和在线形成轨迹都可能变化，不能将变化全部归于预算。留出不参与参数选择。

**预检复核**　14 服务器上的 6 题预检均有双方判分，验证 12 条轨迹、48 个动作，重建 6 次形成请求并核对 BestMemory 的 6 个首轮消息指纹。未产生技能，不能由此判断对答题的影响。预检与正式开发不合并。文件前缀为 `agentbench-db-support-budget-smoke-v1`。

| 文件 | SHA-256 |
| --- | --- |
| `.json` | `3fbd0d95779aace2982eef39f0726175ffc66c0a02ce0a4169c4a97972f9daf8` |
| `-native-audit.json` | `8eb8d5020686ad7cc76120c00bdf9f8af6eaf6a5e9282401abb320b0aa08566c` |
| `-memory-audit.json` | `d61cee06d95d09cb5223fc39cc0a341de119de870b64b949f8a2466c5f94b5bf` |

## AgentMemoryBench Shell OS Interaction 面板

Shell OS Interaction 使用官方 `os-env_train` 的 1,000 条训练任务与 `os-std` 的 144 条标准任务，两组的题干经空白和大小写归一后无重叠。开发按固定种子从训练任务抽取 150 条，留出保留 143 条常规 Shell 任务并记录排除的安全专项。面板保留每个配置文件的指纹、官方仓库提交及文件内题号。原生 Shell 评估和 ALFWorld 分别运行与结算。

```sh
B="$HOME/best-memory-eval"
python benchmarks/prepare_agentbench_os_panel.py --upstream "$B/upstream/AgentMemoryBench" \
  --panel "$B/receipts/agentbench-os-panels-v1.json"
```

`official_os_interaction.py` 调用官方 `OSInteraction` 的消息、初始化和两种评分器。持久 Bash 使用 Docker exec，按完整结束标记读取每轮输出，保留跨轮工作目录和变量。两臂使用同一套固定本地镜像和模型，每臂每题启动独占容器，Docker 网络模式为 `none`，无宿主挂载。候选用执行反馈更新技能，参照用官方 SkillNudge。正式留出通过 `--split holdout --training-receipt <完整开发回执>` 验证开发题序、至少 100 道共同有效开发题和运行协议，并恢复两臂各自的冻结记忆。

```sh
PYTHONPATH="src:$B/dbbench-skillnudge-deps" "$B/dbbench-venv/bin/python" \
  benchmarks/official_os_interaction.py --agentbench "$B/upstream/AgentMemoryBench-os-9dfda8de" \
  --panel "$B/receipts/agentbench-os-panels-v1.json" --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --output "$B/receipts/agentbench-os-smoke-v1.json" --smoke
```

`--smoke` 跑六道开发题，用独立回执检验原生行为和技能整理。正式开发去掉该开关并指定新的回执路径。默认 OS 镜像采用 14 上预备的离线依赖版本，回执记录三个实际镜像的完整内容 ID。

2026-12-12 在 14 的合成探针验证了 Docker 离线模式、无宿主挂载、Shell 跨轮状态、跨题环境隔离、原生 check 判分及退出回收。随后的真实冒烟六题全部有效，BestMemory 与 SkillNudge 各答对五道。回执保留六条 BestMemory 形成响应、三条原生参照技能和两臂轨迹。离线复验精确重放六条形成请求，SkillNudge 技能文件、计数器及待整理反馈逐项一致。冻结运行提交为 `c7d67320c8544ee06e430a3c837dcb6a3ce57e0d`。面板 `agentbench-os-panels-v1.json` SHA-256 `db87e2a244742d1286334c921f34b79ee9dfb722d29f5aeebebdb476ae148d0e`，冒烟 `agentbench-os-smoke-v1.json` SHA-256 `74b6d270f30dd80e779b443452ba05b1774d52224b2d41fc7788864515f1750a`。150 题正式开发由同一冻结提交启动，独立回执为 `agentbench-os-dev-v1.json`。

## MemoryArena 数学推理原生配对

公开数据快照 `ZexueHe/memoryarena@da1a37c8b19280e18627ca01cf368195a5e1d92e` 的 `formal_reasoning_math/data.jsonl` 含 40 篇论文及 354 个相互依赖会话。固定种子 `best-memory-arena-v1` 按论文身份分成 20 篇开发（172 会话）和 20 篇留出（182 会话），保留每篇内部原始顺序。

`official_memoryarena_math.py` 直接调用官方 `run_math.run_task_with_memory_and_env`、MathAgent、环境 HTTP 服务、MathEnvironment Judge 及 `get_passrate_at_k` / `print_result`。候选通过官方 MemoryClient 连接 hybrid 后端，参考组使用官方 LongContextMemorySystem 原生 120,000 token 历史；候选的记忆预算为 48,000 字符。两臂共用原始任务、模型配置与裁判，官方 `judge_result_in_memory=false` 保持不变。官方工具定义仅公开 reasoning，对未声明 coding 请求返回未知工具结果。

宿主模型适配层保留官方消息和工具协议。工具选择使用非思考模式、8192 token、180 秒时限，裁判使用非思考模式、4096 token、180 秒时限。reasoning 工具使用思考模式，默认 32768 token、900 秒时限（`--reasoning-max-tokens`、`--reasoning-timeout`），两臂相同。空文本且无有效工具调用的响应标为运行错误并记录 finish reason。旧默认客户端冒烟中出现空 content 异常；第二次冒烟使用 8192 token/180 秒 reasoning 预算，20 个原生会话后仍因 31 条无正文重试记录导致完整论文配对无效，0 道共同有效题。原始回执 `memoryarena-math-smoke-v2.json`（SHA256 `340953f07b32c1e6f7ae3080d75201b39e82c503200e555a3509b3aeac701f82`），原生两臂日志 SHA256 `c79841710054a1dbbf177a173d5619cb3d4a195143249d13fdf3c5a0c309ebcc`（long_context）、`ed97ea923a1f24d10595b5228c4ed66030a7fe041e176b72e8b017f15cc7cae6`（hybrid）。新预算已通过 14 上真实网关的独立合成数学请求确认接受（finish reason=stop 并返回正文）；新冒烟独立回执，原任务、Agent、工具及评分不变。

```sh
B="$HOME/best-memory-eval"
PYTHONPATH=src python benchmarks/official_memoryarena_math.py \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/formal_reasoning_math/data.jsonl" \
  --panel "$B/receipts/memoryarena-math-panels-v1.json" --freeze-only

PYTHONPATH=src python benchmarks/official_memoryarena_math.py \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/formal_reasoning_math/data.jsonl" \
  --panel "$B/receipts/memoryarena-math-panels-v1.json" \
  --embedding-dir "$B/models/multilingual-e5-small" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --output "$B/receipts/memoryarena-math-dev-v1.json"
```

默认 `--reasoning-thinking`。如网关持续耗尽思考预算且没有返回正文，可在新协议中传入 `--no-reasoning-thinking`，对两臂的 reasoning 工具统一关闭思考。保持工具选择、裁判、官方提示、输出上限与超时不变。该值记录在 `provider_runtime.reasoning_thinking`，不能混合不同配置的分片或接续旧回执。先按有效会话数检查可用性，禁止依据留出答对率切换配置。

使用 `--smoke` 仅完成开发集第一篇论文，联合面板另取第一篇物理论文，单独保存输出。正式完成后提供原生最终 pass rate、progress score 和 pass@k，按共同有效完整论文统计会话分母。独立留出通过 `--split holdout` 和独立输出执行。其他 MemoryArena 环境需分别配置及验证。

第三次原生冒烟获得 10 道共同有效会话。两臂各通过第 4 个会话，官方 SR 均为 0.00，PS 均为 0.10。回执 `memoryarena-math-smoke-v3.json` SHA256 为 `5f22c287a85626dcb6d8408d2c978e638f070cccd3e050bdce4d593ca416a2a3`，对应的原生 `result.jsonl` SHA256 为 `51d28946cc602b93fe05d16b1742fe33c71303b38077b8aeabb8bac005020f5d`（long_context）与 `a41bbaa39b6865b9dc3fb1886842d67e2d554da50c97e057bc8dfaea7ec96374`（hybrid）。在 14 服务器启动了同一冻结提交 `d8ad796464386ca4239631b454902d21fed56aee` 的正式四分片，依次输出 `memoryarena-math-dev-v3-shard{0,1,2,3}.json`。172 道题面板 SHA256 为 `1c946144ff299fee9a64bcaeb783b9e6ac2516b0424c011620b4f6f099d3fb6d`。各分片使用 `--reasoning-max-tokens 32768 --reasoning-timeout 900` 与同一个模型和裁判。

新的数学回执逐臂保存尝试目录、状态和原生 JSONL 指纹。原生运行器只在确立一次新尝试后执行，续跑时先验证已有结果。会话齐全且有有效答案和判分的一臂直接复用，另一臂失败可在新目录从该论文开头重跑。中断或失败的原生执行保留在原尝试目录。只有两臂均完整有效的论文才进入正式分母。新回执使用独立输出路径，正在执行的 v3 分片继续使用其冻结提交。

推理动作在交给环境评分前原子写入该次尝试的 `actions.json`。恢复同一论文同一臂时，重新执行官方环境和记忆流程，仅复用与此前同一位置完整输入指纹一致的动作前缀。从首次不匹配开始重新调用原生 Agent。完整且有效的原生结果优先直接复用。无判分或无答案时该次尝试终止，保留已生成的动作，避免把异常观察写进后续记忆。外层环境 HTTP 每次只提交一次有状态的 POST，瞬时裁判故障继续由模型 SDK 在同一个环境步骤内重试。回执保存动作文件指纹和复用计数。

原生长上下文为历史条目附加时间，如果重跑时读取墙钟，相同轨迹也会产生不同的完整提示。数学与物理两臂改用同一轨迹时钟，从固定 UTC 起点按每条观察递增一秒。原生历史的时间格式、顺序及提示模板保持原样。新回执记录时钟参数。此前使用墙钟的评估保留独立回执。

冻结提交 `ee1825858ce1a1e42c47c844fc42ba14f792a649` 在 14 上通过 48 项单测。向官方环境注入裁判故障后，两臂各恢复两个已保存动作，各只生成一个新动作，随后分别得到三条有效原生判分。更改第一条输入会使后续动作重新生成。真实联合冒烟使用 `memoryarena-math-physics-action-replay-smoke-v1.json`。

数学与旅行规划均支持独立进程分片；官方论文或旅行组内的序列不可拆分。给同一冻结面板的各个进程分别传入 `--shard-count 4 --shard-index 0`（索引从 0 到 3），并指定不同 `--output` 路径。每个分片保存完整原生中间日志和独立回执，最终用合并工具校验同一模型、代码、依赖、面板、参数及分片覆盖，再调用官方评价计算整个面板的指标。单个分片不作为独立正式评估轮次；合并结果须至少 100 道共同有效会话。

14 的开发分片和数学物理联合冒烟均记录了原生裁判的模型请求超时。新协议允许裁判 SDK 对超时和可重试的传输错误重试一次，单次超时仍为 180 秒。环境请求时限为 430 秒，覆盖两次裁判调用和 SDK 等待。两臂使用相同配置，沿用官方裁判消息与判分代码。工具选择与推理调用保留各自原有超时和零重试。新回执记录裁判与环境超时及裁判重试上限。

```sh
python benchmarks/merge_memoryarena_shards.py --task math \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/formal_reasoning_math/data.jsonl" \
  --panel "$B/receipts/memoryarena-math-panels-v1.json" \
  --receipt "$B/receipts/memoryarena-math-dev-shard0.json" \
  --receipt "$B/receipts/memoryarena-math-dev-shard1.json" \
  --receipt "$B/receipts/memoryarena-math-dev-shard2.json" \
  --receipt "$B/receipts/memoryarena-math-dev-shard3.json" \
  --output "$B/receipts/memoryarena-math-dev-v1.json"
```

旅行规划用 `--task travel` 及对应的数据、面板和分片回执。合并器核对原生每位旅行者的判分并生成完整 submission，数学则核对每篇论文的原生 JSONL。留出分片与合并都使用 `--split holdout`。

物理推理与数学使用相同的官方 Agent、环境和评分器。运行和合并时增加 `--physics-dataset "$B/data/memoryarena-da1a37c8/formal_reasoning_phys/data.jsonl"`，给新面板、分片和合并回执使用独立路径。按论文隔离后，开发面板包含 172 道数学会话和 45 道物理会话，留出包含 182 道数学会话和 41 道物理会话。报告保留每项任务各自的官方 SR、PS、pass@k 和有效分母，数学与物理合计至少 100 道共同有效会话。联合面板的 `--smoke` 各跑一篇开发论文。

### 数学 v3 分母核查

2026-12-12 在 14 服务器按面板 `memoryarena-math-panels-v1.json`（SHA-256 `1c946144ff299fee9a64bcaeb783b9e6ac2516b0424c011620b4f6f099d3fb6d`）复核。20 篇共 172 个会话。按冻结的分片顺序核对论文身份与原数据的会话数。以下为 13:16 的执行快照，前三片仍在运行。

| memoryarena-math-dev-v3 分片 | 已结算论文 | 共同有效会话 | 因整篇无效排除的会话 |
| --- | ---: | ---: | ---: |
| shard0 | 2 | 0 | 17 |
| shard1 | 4 | 14 | 15 |
| shard2 | 4 | 0 | 38 |
| shard3 | 5 | 5 | 30 |

shard3 已结束。回执 `memoryarena-math-dev-v3-shard3.json` 的 SHA-256 为 `b23627ba52b3c5f372b2a60e9c61e670ecc3c66ed369520996937347d8f6e029`。用 `c65002a332` 的 merge_math 回读有效论文原生日志并在临时目录重算，得到相同的官方指标和 5 个共同有效会话。

已失效 100 个会话。即使剩余 53 个会话全部有效，加上已有效的 19 个，原轮最多 72 个，未达到 100 个门槛。该轮不进入正式成绩。下方新协议保留动作前缀与失败尝试，使用独立面板和分母，不合并旧版会话。

### 数学与物理联合开发评估

#### 复核数学与物理动作的实际输入

以 `6fa93b6e3b544c55871b2a392cb3db59977032f5` 的合并器读取 `action_checkpoint_version=1` 的回执。保留原始执行提交，沿用[首轮合并命令](memoryarena-math-physics-direct-dev-report.md#合并与恢复)，设置 `TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"` 并为每次合并指定全新 OUT 路径。第一轮 R 使用 direct-dev-v1，第二轮使用 full-dev-v1。只离线读取原生环境文件，无需调用模型。

校验动作日志摘要后，用官方 build_prompt 和冻结的任务、背景重建末尾的用户输入。按外层包装边界提取正文，避免用工具轨迹中的内层标签切开历史。对照原始提示指纹时保留题末空白，原生动作的 input 字段则经过去首尾空白处理。逐条核验题目、参考答案、动作响应、观察和裁判布尔结果。使用官方分词器分别计算正文预算和包含边界换行的完整外层长度。官方指标仍写入 official_metrics，额外统计单独写入 action_audit。详见[两轮复核结果](memoryarena-math-physics-full-dev-report.md#嵌套工具历史对长度统计的影响)。

#### 运行联合开发对照

[第一轮结果与合并命令](memoryarena-math-physics-direct-dev-report.md)覆盖 217 对。第二轮沿用下述冻结提交、三个开发分片、模型和工具参数。为考察完整来源与更宽预算的联合影响，将候选参数替换为 `--memory-profile hybrid-full-source --budget 1000000 --memory-token-budget 120000 --limit 160`，设置 `TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"`，输出及合并前缀替换为 `memoryarena-math-physics-full-dev-v1`。两臂记忆上限同为 120000 token。候选仍有字符和条数上限，按相关性选入能放下的整条来源，再按原始顺序交付。长上下文按最近历史截取。两臂重新运行，不跨轮复用回答。该对照无法拆分预算和片段投影各自的作用。

2026-12-12 冻结提交 `c307af13ec8da8f29db78a2e7ae47c5a7992d7cf`。为排查推理模型返回空正文和请求超时，两臂均关闭 reasoning 工具的思考模式，保留官方消息、动作协议和裁判，仍为 32,768 token 和 900 秒。此次评估与此前仅数学、开启思考的轮次分开报告。参照为官方长上下文，候选为 BestMemory hybrid。每篇论文从空记忆开始，论文内部保持原始会话顺序，裁判结果不进入记忆。

链路验证包含 10 个数学和 3 个物理会话，使用 `merge_math` 核对两臂的 26 条原生回答、判分、动作文件指纹和汇总指标。回执 `memoryarena-math-physics-direct-smoke-v1.json` SHA-256 为 `6f990851465cff6a5a3b57cc42cdfd635646460ea9e181b2ff3238b19beaef9c`。这些会话来自开发面板，不另计入正式分母。

冻结面板 `memoryarena-math-physics-panels-v1.json` SHA-256 为 `5fb6f2fd0bc80ab9c6821bb37b24ad13b6b8f9580bcddfb085852f04d2abb25d`。开发集分成三片，每片 10 篇论文，依次覆盖 90、62、65 个会话，共 217 个。14 上已核对三份回执的论文分配、模型配置和运行指纹。223 个留出会话单独保留，其中 [3 篇论文有重复子题](evaluation-tiers.md#不同论文中的重复子题)，不能作为全新独立验证。使用独立输出目录复跑，三个进程分别传入 `I=0`、`I=1`、`I=2`。

```bash
B="$HOME/best-memory-eval"
D="$B/data/memoryarena-da1a37c8"
export PYTHONPATH="src:benchmarks:$B/arena-deps" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/omni-venv/bin/python" benchmarks/official_memoryarena_math.py \
  --upstream "$B/upstream/MemoryArena" --dataset "$D/formal_reasoning_math/data.jsonl" \
  --physics-dataset "$D/formal_reasoning_phys/data.jsonl" --panel "$B/receipts/memoryarena-math-physics-panels-v1.json" \
  --embedding-dir "$B/models/multilingual-e5-small" --memory-profile hybrid --budget 48000 --limit 160 \
  --split dev --reasoning-max-tokens 32768 --reasoning-timeout 900 --no-reasoning-thinking \
  --shard-count 3 --shard-index "$I" --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 \
  --output "$OUT/memoryarena-math-physics-direct-dev-v1-shard$I.json"
```

合并时采用上面的 `--task math` 命令，传入本节的面板、两份数据、三个 `--receipt` 以及独立的合并路径。分别列出数学与物理的有效会话数、完整论文数和官方结果。物理全量不足 100 个会话，不能单独满足正式轮次的样本量门槛。

#### 保留任务与回答，隔离追加的工具记录

本研究轮于 2026 年 12 月 14 日在 14 服务器完成，[217 对原生判分和完整外层长度](research-archive.md#数学与物理仅交付正文)已复核。未晋升为推荐配置。

[完整外层长度复核](memoryarena-math-physics-full-dev-report.md#嵌套工具历史对长度统计的影响)发现历史会重复携带旧请求。为评估交付选择的影响，冻结执行提交 `7d1349e860464f0c746d994ba9e78f4588ffa922`。应用通过 [before.section](../docs/guides/retrieval.md#交付正文时去掉固定附录) 选择官方 build_memory_entry 生成的任务与回答正文。边界为该序列化格式本身的工具附录标题，记录在 `protocol.delivery_before_section`。只有评估适配器知道该标题。模型调用、工具执行、原始写入、E5 索引、回答与判分保持原协议。交付时由 SDK 在合成后裁剪，适配器再分配 token，保留原顺序。

在 14 上从上述两轮的原生动作和观察重建 868 个记忆条目，用插件逐个截取，输出全部等于官方 build_memory_entry 不带工具观察的结果。801 条带工具附录，其中 114 条包含旧记忆标签。上述条目复用了两个开发轮次的执行记录，只核验序列化与截取。另经 E5、本地回读和原生 HTTP 入口验证正文与完整来源可分别读取。不能据此推断答题改善。

在 14 上沿用联合开发命令与原题单，使用同一模型和关闭思考配置，设置 `TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"`。替换为 `--memory-profile hybrid-body --budget 1000000 --memory-token-budget 120000 --limit 160 --shard-count 1 --shard-index 0`，新路径为 `$B/receipts/memoryarena-math-physics-body-dev-v1.json`。仅运行一个进程以降低并发请求量。覆盖同一批 30 篇论文、217 个开发会话，逐篇交替先行方。结束后按 `--task math --split dev` 和同一面板、两份官方数据、单份 `--receipt` 在新目录合并，检查 action_audit、末题成功率和论文等权进度。保留所有失败和恢复记录。223 个留出会话仍封存。

## MemoryArena 旅行规划原生配对

同一公开数据快照的 `group_travel_planner/data.jsonl` 含 270 组、1869 位独立序列内的旅行者。`official_memoryarena_travel.py` 以完整组为单位固定开发和留出面板，各至少 140 位，保留组内原始顺序。

官方仓库提供大部分本地 CSV 数据，航班库来自 [官方说明中的 Google Drive 文件夹](https://drive.google.com/drive/folders/1fHBg6Ro4bSbTBgxeQZ6piYNtmqy8a_kK)，下载记录 SHA256 `8dafdb0e3f8b79ce599a1e612a772865295bc226b46e5fb278368f7255b11cee`，服务器将核验后的公开数据放在官方要求的 `env/env_systems/travel_planner_env/database/flights/clean_Flights_2022.csv`。所有工具访问本地数据源。两臂执行原生 `run_travel.main`，以相同模型、原始 prompts、max_steps=30、judgement_mode=none 和关闭 step-level memory 的配置，比较官方 long_context 和 best-memory hybrid。共同完整的组调用官方 `evaluate` 获得 PS、SPS 和 SR，并使用其原生 `check_person_full_pass` 形成逐人配对结果。

```sh
B="$HOME/best-memory-eval"
PYTHONPATH=src python benchmarks/official_memoryarena_travel.py \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/group_travel_planner/data.jsonl" \
  --panel "$B/receipts/memoryarena-travel-panels-v1.json" --freeze-only

PYTHONPATH=src python benchmarks/official_memoryarena_travel.py \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/group_travel_planner/data.jsonl" \
  --panel "$B/receipts/memoryarena-travel-panels-v1.json" \
  --embedding-dir "$B/models/multilingual-e5-small" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --output "$B/receipts/memoryarena-travel-dev-v1.json"
```

冒烟使用 `--smoke` 和独立输出；正式留出使用 `--split holdout`。原生生成结果按组保存，可从已有文件恢复；正式报告须至少 100 位共同有效旅行者。

首轮原生冒烟 7 人均完成双臂任务，PS/SR 双方为 0，SPS 为官方 long_context 97.96%、hybrid 3.57%。回执 `memoryarena-travel-smoke-v1.json` SHA256 `77dbb4a877181a54e4a05d883712306d427babd36fe1db9d04e624f6b1ee976e`。官方解析器只能识别候选两位参与者的完整计划；Agent 各轮均报告成功，未记录异常。候选每次仅返回每个来源的约 800 字符向量片段，而官方完整历史包含原始计划及操作轨迹。新的通用配置 `--memory-profile hybrid-full-source --budget 2000000 --memory-token-budget 120000` 保留完整命中来源，并使用与官方 long_context 一致的 gpt-4o-mini tokenizer、120,000 token 上限；字符上限保留作为引擎安全预算。两臂继续运行同一原生 Agent、工具和评分。使用独立冒烟回执验证，当前未得出正式准确率或 SOTA 结论。

### Travel 原生双臂的空回包恢复

24 的 `qwen38-release-dev-PdQ7P2qT/travel` 及其 `retry-01/travel` 都在首组终止。两轮的 BestMemory 与 Hy-Memory 各有一次 Qwen 回包符合模型身份且报告 `stop`，但可见正文和工具调用同时为空。四份旧收件均未视为空回包失败，两轮没有可结算的原生得分。

`feeee66a` 在两臂共有的网关调用器上启用一次同请求重试。复核检查两次请求的冻结设置、顺序、请求摘要和真实回包。空首次响应不计有效收件，连续空回包保留失败。重试不消耗原生 Agent 步骤，提示、工具、模型和判分保持原协议。24 通过 **150** 项评估契约。故障探针对两臂各模拟一次空 `stop`，第二次实际调用统一 Qwen，两臂各 **2** 次尝试、**1** 个已核验响应、**1** 次恢复。故障探针不计入 Travel 得分。

原件在 24 的 `$HOME/best-memory-eval/receipts/travel-retry-empty-stop-cLA1sHZh`。`prior-empty-stops.json` SHA-256 为 `b09d9094ccd1126e426bac1f7e3f0581c1b1835e9e60d99c8f3a3cf461f33456`，`fault/verification.json` 为 `6ba9d786fe60062119a5f0f16ddc2b68ec4499272e94399716044b06fb7f86a9`。新轮使用 `qwen38-27b@1.0.0`、共享 Conan 和 alime、原生 Hy-Memory 对照及完整公开开发组。冻结清单在 `frozen.json`，原生结果在 `run/`，续跑状态在本轮 `report.md`。正式留出继续封存。

`258c82a1` 让独立 Hy-Memory 复核沿用原生网关的收件验证，将启用重试的策略字段与每次出站的请求字段区分。24 通过 **150** 项评估契约，并从一份旧原生回执重建 **5** 名旅行者和 **10** 个原生判分。旧分数与新运行分别归档。

新的原生开发组 137 **8/8** 位旅行者共同有效。统一预设和原生 Hy-Memory 分别为 SPS **100.00%／87.50%**、PS **62.50%／0.00%**、SR **0.00%／0.00%**。逐人 **5 胜、3 平、0 负**。独立复核 **16** 个原生判分、SDK **15/15** 次与 Hy-Memory **20/20** 次 Agent 收件，组内未触发空回包补发。Hy-Memory 的 **17/17** 次内部生成收件独立记录。候选在线召回 P50／P95／P99 **0.506／2.642／2.642 秒**，首 Token 未测，整组双臂实测 **21.88 分钟**。成绩只覆盖一个公开开发组。冻结清单 SHA-256 为 `02c5639285da096e755dc7f57f449e78900c76234b4baeb592ab62a207ac9728`，独立复核 `travel-independent.json` 为 `0cd56cdb7314929af8175fe4db1981ea98974d14014e5a1e89fa5f9ab280f007`。

## MemoryArena 模拟购物冻结面板

用官方 Bundled Web Shopping 转换器从固定数据版本 `da1a37c8b19280e18627ca01cf368195a5e1d92e` 生成离线任务文件。按商品类别整体划分开发和留出，每组保留 6 件商品的原始顺序。开发面板有 90 组、540 个购买步骤。独立留出有 60 组、360 个购买步骤。原生 SR 按整组计算，100 道共同有效题门槛按双臂均完成的组内商品步骤计算。

```sh
B="$HOME/best-memory-eval"
PYTHONPATH="src:$B/memoryagentbench-deps:$B/arena-deps" "$B/venv/bin/python" \
  benchmarks/prepare_memoryarena_shopping_panel.py --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/bundled_shopping/data.jsonl" \
  --output-dir "$B/receipts/memoryarena-shopping-panels-v1"
```

文本环境使用 [官方商品数据固定版本](https://huggingface.co/datasets/ai-hyz/MemoryArena-product-db/tree/46120a5c931d04a47bd791965d757207b7372b62) 的商品表、目录和 `search_engine/indexes-full/`。准备过程核对发布指纹。原生购物只运行在本地模拟环境，商品库和索引由两臂共享。

购物 worker 使用 Linux AMD64 Python 3.9.25 和 OpenJDK 17。原生 `requirements-shopping.txt` 同时要求 `pydantic==2.5.3`，将 `spacy==3.3.0` 改为兼容的 `3.7.5`。Flask 2.1.2 配套 `Werkzeug==2.1.2`，Pyserini 0.17.0 使用官方 `torch==1.11.0+cpu`、`transformers==4.26.1` 和 `tokenizers==0.13.3`。较新的 Transformers 会停用该版本的 PyTorch，导致 Pyserini 导入失败。

```sh
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryArena"
W="$B/assets/memoryarena-shopping-python39/bin/python"
REQ="$B/assets/memoryarena-shopping-python39-requirements.txt"
sed 's/^spacy==3\.3\.0$/spacy==3.7.5/' \
  "$U/env/env_systems/web_shopping_env/requirements-shopping.txt" > "$REQ"
uv pip install --python "$W" -r "$REQ" "$TORCH_CPU_WHEEL" "$SPACY_EN_WHEEL" \
  'Werkzeug==2.1.2' 'transformers==4.26.1' 'tokenizers==0.13.3'
uv pip check --python "$W"
```

`TORCH_CPU_WHEEL` 指向官方 Linux AMD64 CPython 3.9 CPU wheel，SHA-256 为 `544c13ef120531ec2f28a3c858c06e600d514a6dfe09b4dd6fd0262088dd2fa3`。`SPACY_EN_WHEEL` 指向官方 `en_core_web_lg` 3.7.1 wheel。14 服务器实测通过 119 个包的依赖检查、PyTorch 和 Pyserini 导入，以及对官方 Lucene 索引的查询。完整版本清单在 `$B/receipts/memoryarena-shopping-python39-freeze-v1.txt`，SHA-256 为 `ebf59f021e6c519b922d12c8fba910c1e7780374fe7b4f36eb2001d818bc17ab`。

2026-12-12 在 14 使用冻结提交 `adcd83dffabf81026d9b216e614f7daf0674d993` 完成真实双臂冒烟。官方资产清单含 88 个核验通过的文件，SHA-256 为 `f2fe15599b0fe6e7ec1db3ebb47634bf3a84088e24413f93a279f0b4bbb369a1`。首组的 6 个购买步骤均为共同有效，核验了每臂 7 份原生日志及裁判有效性，整组成功率均为 0，过程分均为 0.1389。冒烟回执 `memoryarena-shopping-smoke-v2.json` SHA-256 为 `92d32bc9af7936b1ab529bcced02fa2832402899992f001bd247a91424f2342c`。正式开发沿用同一配置，输出到 `memoryarena-shopping-dev-v1.json`。

运行入口按清单流式校验每个商品资产的 LFS 或 Git blob 内容指纹。重用同一回执时，先核对已通过的原生轨迹指纹，再尝试缺失或因基础设施故障而无效的评估臂。旧尝试及对应原生日志随回执保留。正式轮次结算需要至少 100 道共同有效购买步骤。

配对入口调用官方 `run_shopping.py` 的 Agent、步骤编排和 `compute_reward_for_step`，一臂使用官方 `long_context`，另一臂用 BestMemory 的 E5 召回和完整来源证据。两臂沿用官方长上下文购物配置的单步轮次和提示，模型与裁判共用固定网关设置。回环 worker 读取该配置的模块及 `upstream_limit_goals`，当前值为 `-1`，回执保留实际参数。每组每臂初始化独立记忆，组内按原始顺序运行。回执保留两臂轨迹与指纹，单步模型、环境或裁判故障时整组从配对指标剔除。`--smoke` 只运行一个组，正式开发去掉该开关。Holdout 增加 `--split holdout --development-receipt <完整开发回执>`，使用新输出路径。

```sh
B="$HOME/best-memory-eval"
A="$B/assets/memoryarena-shopping-46120a5c"
PYTHONPATH="src:$B/arena-deps" "$B/omni-venv/bin/python" \
  benchmarks/official_memoryarena_shopping.py --upstream "$B/upstream/MemoryArena" \
  --panel "$B/receipts/memoryarena-shopping-panels-v1/panel.json" \
  --assets "$A" --assets-sha "$SHOPPING_ASSETS_SHA256" \
  --worker-python "$B/assets/memoryarena-shopping-python39/bin/python" \
  --embedding-dir "$E5_ASSETS" --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --output "$B/receipts/memoryarena-shopping-smoke-v1.json" --smoke
```

### 购物任务中的同起点配对与重复状态

[上一轮开发](memoryarena-shopping-dev-v1-report.md)在空记忆下有 90 对相同首个请求，只有 9 对生成了相同的第一个动作。为减少起点差异，以下试验固定首件商品的整段交互。它与旧版独立采样的结果分开报告。正式运行冻结在 `395d849fa0910475f8933555bfba0799dbabc991`，复核使用 `f74b8f0ae4b409065c83e8579e17f01daf514a05`。两次提交的运行器和 SDK 一致，上游版本、资产和开发面板沿用前节。

1. 每个组独立初始化两份环境会话与两套记忆，按组编号奇偶轮换先行侧。首件商品只生成一段成功执行的交互。另一侧仍由官方 Agent 和环境执行，每轮仅在模型、温度、输出预算、系统提示、完整输入消息及原始响应摘要均匹配时复用回答。首件商品的观察、动作、结束状态和记忆写入也须一致。有执行错误可补跑，保留所有尝试，已成功执行的起点不可重抽。指标为零属于有效结果。
2. 第 2 至 6 件分别采样，独立回读本侧先前步骤。双方使用 `qwen38_27b_junlian_tp4`，沿用原生温度 1、动作解析、提示和评分器，Agent 与裁判各 4,096 输出 token。轨迹时钟按写入序号推进。参照侧为原生 `long_context`。BestMemory 使用 E5 与全文检索，最多 160 条、2,000,000 字符，传输上限 120,000 token，按适配器的 tiktoken 编码计量。先选能容纳的完整证据，最后才执行[连续操作去重](../docs/guides/retrieval.md#连续操作间的状态去重)。若最终渲染超预算则报错，禁止再次删除可能保留唯一副本的下一条记录。
3. 两侧六步和属性判分都有效才纳入该组。完整开发面板 90 组，最多 450 个非共享步骤，正式门槛为至少 100 个两侧共同有效的**非共享**步骤。独立统计单位为组。同步报告原生整组 SR、全部六步 PS、首步 PS 和后五步 PS，以组内后五步 PS 差按组配对重采样。只有开发后五步 PS 严格提升且 SR 不下降，轨迹、记忆和评分复核通过，才进入类别隔离复验。旧协议已经使用过这 60 组，须披露复用，不能声称全新盲测。整套策略的比较不能单独证明去重带来的准确率变化。
4. 审计按原生逐轮消息重建操作和环境观察，只用前序记忆重放当前请求。核对任务、资产、引擎、适配器、嵌入、原生日志和每步写入指纹。按记录的属性判断复算奖励，未对属性裁判重新采样。禁止将目标属性或评分结果输入记忆插件。

原生 `run_episode` 在下一轮请求里先保留上一轮观察，又把这条观察作为新的用户提示追加。原生日志合并了这两份内容。首次预检 `memoryarena-shopping-transitions-smoke-v1.json`（SHA-256 `418f8a6b6c6e703c5387264b8c26622e3d1195fc8755b57c199535501f6f2448`）在第 2 轮被拦截，0 组配对，保留作失败样本。按上游逻辑从日志的 3、5、7 条消息还原出实际的 3、6、9 条，再逐轮核验原请求和回答指纹。未修改官方请求中的重复内容。

复核回执的 `same_history` 只统计完整有效组的后五步。在离线副本里用本侧完全相同的请求与历史，关闭 `transition.overlap`，复现未去重的正文。比较 `unfiltered_chars` 和实际已核对交付的 `delivered_chars`，不含问题和包装标记。在线两侧后续动作不同，不能直接用在线长度差估计去重收益。离线副本不参与答题和评分。

2026-12-13 在 14 上用正式冻结版本完成第二次预检。两侧分别执行 3 个相同首件动作。14 份原生日志、12 次记忆请求、12 个奖励和 6 次首件交互均通过核对。只在 BestMemory 自己的后五步历史上关闭去重重放，正文从 201,609 字符降至 118,193 字符，5 次请求均缩短，总量下降约 41.4%。SDK 抽取出 `measured.compose` 后，在 `0d6e3e8` 上再次逐步重建，12 次交付和 5 对正文长度全部一致。该单组只用于验证执行与计量，正式开发从空记忆重新执行全部 90 组。

| 预检原件（14 服务器 `$B/receipts`） | SHA-256 |
| --- | --- |
| `memoryarena-shopping-transitions-smoke-v2.json` | `8230d906a1296829fc98f3cf0dcb6ccb50180b951dca5c10a4bb37c0f504b424` |
| `memoryarena-shopping-transitions-smoke-v2-audit.json` | `3ecf1fdd20e37cafb3c8461e01efcd90cdc92440601303bebf52b222876e9589` |
| `memoryarena-shopping-transitions-smoke-v2-measured-audit.json` | `cb27fd6e3627a4fd4baa8fc5a8ae8582456100f3f2c20ca0405410c73cfa0f8d` |

在 14 的冻结检出目录运行，`MODEL_ENDPOINT` 由宿主注入，密钥由入口交互读取。下面为开发命令。预检在两条命令都增加 `--smoke` 并改用独立输出名。类别复验在执行命令增加 `--split holdout`，两条命令均增加 `--development-receipt "$DEV_RECEIPT"` 并更换输出路径。

```sh
B="$HOME/best-memory-eval"
V="$B/omni-venv/bin/python"
U="$B/upstream/MemoryArena"
A="$B/assets/memoryarena-shopping-46120a5c"
P="$B/receipts/memoryarena-shopping-panels-v1/panel.json"
E="$B/models/multilingual-e5-small"
R="$B/receipts/memoryarena-shopping-transitions-dev-v1"
export PYTHONPATH="src:benchmarks:$B/arena-deps" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$V" benchmarks/official_memoryarena_shopping.py --upstream "$U" --panel "$P" \
  --assets "$A" --assets-sha f2fe15599b0fe6e7ec1db3ebb47634bf3a84088e24413f93a279f0b4bbb369a1 \
  --worker-python "$B/assets/memoryarena-shopping-python39/bin/python" \
  --embedding-dir "$E" --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 \
  --output "$R.json" --compact-transitions
cd "$B/checkouts/evolution-f74b8f0ae4"
"$V" benchmarks/audit_memoryarena_shopping.py --upstream "$U" --panel "$P" \
  --assets "$A" --embedding-dir "$E" --receipt "$R.json" --output "$R-audit.json"
```

## MemoryArena 渐进搜索语料索引

渐进搜索使用原始 [BrowseComp-Plus 公共语料](https://huggingface.co/datasets/Tevatron/browsecomp-plus-corpus/tree/b27b02bc3e45511b8b82a13e6f90ce761df726f6) 的七个 Parquet 文件，固定版本 `b27b02bc3e45511b8b82a13e6f90ce761df726f6`。原生预构建向量索引依赖 `text-embedding-3-small`，14 服务器使用当前网关请求该模型返回 403。备选环境使用本地 E5 同时编码公共语料和查询，两臂共享索引。该搜索工具环境需在报告中单独记录，与发布分数做严格同口径复验仍需原生嵌入服务。

```sh
B="$HOME/best-memory-eval"
A="$B/assets/memoryarena-browsecomp-b27b02bc"
PYTHONPATH="src:$B/memoryagentbench-deps:$B/arena-deps" "$B/venv/bin/python" \
  benchmarks/browsecomp_search_index.py --assets "$A" \
  --embedding "$B/models/multilingual-e5-small" --output "$A/e5-index"
```

`$A/asset-manifest.json` 保存固定发布版本的资产清单，`$A/data/` 存放七个原始文件。构建按 SHA-256 校验原始 Parquet 与模型资产，只读取文档 ID 和正文。可用 `--shard-index 0`（索引从 0 到 6）单独构建已到达的分片。重跑会校验已发布的向量和原文库。索引返回原始文档 ID，按该 ID 可回读完整正文。该步骤只准备公共搜索环境。

官方主任务集和原生运行器发布的分解题使用不同的题号。准备面板时按完整有序题干确定映射，并核对每条分解序列的标签。按完整序列冻结开发和留出，两个面板分别有 110 和 111 道最终题，连同子题分别有 807 和 834 道。面板只记录映射及题数，评分文件单独保存。14 上的 `panel.json` SHA-256 为 `62792deb05a10a1edfb65693593bd0e8cd825e209e957336d1947f3537eac9b3`。

```sh
python benchmarks/prepare_memoryarena_search_panel.py \
  --dataset "$B/data/memoryarena-da1a37c8/progressive_search/data.jsonl" \
  --native-sequences "$A/browsecomp_all_jsons.jsonl" \
  --output-dir "$B/receipts/memoryarena-search-panels-v1"
```

索引构建完成后，`official_memoryarena_search.py` 调用固定版本的原生 Agent 工具循环、逐组环境与裁判模板。两臂共用 E5 搜索、原版 Qwen 工具分词、模型、答案及裁判。参考臂可以选原生 `long_context` 或 `--baseline bm25`。BM25 调用官方 `RAGMemorySystem`，沿用默认 2,048 token 分块及 top-3，并保存原生实现和依赖版本。候选通过现有 `ArenaMemory` 接入完整来源混合召回。网关通过 Chat Completions 运行原生裁判消息，继续用官方解析器读取裁判。按论文公式，SR 为最终题正确率，PS 对每组内全部题的正确比例取组间平均。只有完整序列双方均获得有效判分才计入正式分母。

```sh
PYTHONPATH="src:$B/memoryagentbench-deps:$B/arena-deps" "$B/venv/bin/python" \
  benchmarks/official_memoryarena_search.py \
  --upstream "$B/upstream/MemoryArena" --panels "$B/receipts/memoryarena-search-panels-v1" \
  --assets "$A" --index "$A/e5-index" --embedding "$B/models/multilingual-e5-small" \
  --tokenizer "$A/qwen3-tokenizer.json" --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --baseline bm25 --split dev --output "$B/receipts/memoryarena-search-bm25-dev-v1.json"
```

原版 `Qwen/Qwen3-0.6B` 分词文件固定在版本 `c1899de289a04d12100db370d81485cdf75e47ca`。开发冒烟增加 `--smoke` 并使用独立回执，留出使用 `--split holdout`。回执逐臂写入原生搜索日志指纹和裁判输出。原协议续跑先核验已有原生日志及判分，再重试缺失或无效的评估臂。无效尝试保留在原回执。模型网关的瞬时传输错误由 SDK 对同一模型请求重试，两臂共用该配置。

2026-12-12 在 14 的首轮原生冒烟中，候选第三、四个子题的已提交消息在原生 TSV 适配的 130,000 字符上限处被截断，末尾的当前问题和记忆结束标记缺失，两个子题均耗尽 35 次搜索轮次。新适配在两臂统一保留原来的换行归一化和 130,000 字符总上限，先预留完整问题和结束标记，再裁剪记忆正文。修正后的运行使用新的回执，沿用相同的原生 Agent 和裁判模板。

在后续冒烟的已保存请求中，候选有七个连续子题触及传输上限。候选递交的上下文长期只覆盖较早轨迹的起始位置，完整轨迹最长超过 60 万字符。新候选 `--memory-profile span-coverage` 在调用召回前扣除当前问题和包装标记的长度。它复用 EventQA 开发轮的区间策略，每条轨迹取至多三个向量命中区间，前后各补最多 1,024 字符，合成正文后按原序呈现。原始轨迹、官方搜索工具、题序、答题与裁判模板保持原样。此候选使用独立回执。默认 `full-source` 保留完整来源策略。

完整来源冒烟 `memoryarena-search-bm25-smoke-v3.json`（SHA-256 `9de8ddfff40464b877af52583294a9c25bfd85f008d1339e9fae929a4668038a`）由开发面板的一组组成，双臂 10 个步骤的原生日志及裁判输出均通过核验。BM25 与 BestMemory 的 SR、PS 均为 0。两臂分别发出 137 次和 103 次 Agent 请求，模型回执累计输入分别为 11,391,627 和 9,892,192 token。区间策略的冒烟使用同一组和独立回执 `memoryarena-search-bm25-spans-smoke-v1.json`。

区间策略首轮冒烟的两个原生 Agent 请求均被网关以 262,144 token 上限拒绝。两臂分别累积了 58 和 57 条工具响应。新协议在每次调用前用固定 Qwen 分词器估算完整请求，工具定义和消息均计入 224,000 token 输入预算，其余用于输出和网关渲染开销。超过预算时从最早的工具响应开始用显式状态替换响应正文，保留工具调用标识、当前问题、原生指令及刚完成的工具调用批次。原生存档继续记录完整轨迹，逐步回执记录被替换的消息位置、估算用量和网关返回的实际输入 token。两臂共用此策略，裁判沿用原生消息和判分。

提交 `a6dbc864a5dddd1e11a037131e362003b9e63c40` 在 14 上通过 48 项单测，并从之前的真实轨迹重建两臂共 10 个请求，验证裁剪位置、工具调用标识、当前问题及最新批次。在超限构造请求中，估算输入从 565,969 降为 223,855 token。真实原生复验沿用 `--baseline bm25 --memory-profile span-coverage --smoke`，输出到 `memoryarena-search-bm25-spans-budget-smoke-v1.json`。

真实冒烟中，网关已成功接受之前会超限的请求形状。对存档中原始正文最长的 8 个请求做回放，裁剪前估算量为 271,485 至 337,126 token，网关返回的实际输入为 207,327 至 211,495 token。这组冒烟已完成，两侧各 10 步的 SR 和 PS 都是 0。BM25 侧发出 170 次调用，17 次缩减历史工具正文，最高实际输入 211,495 token。BestMemory 侧 103 次调用，17 次缩减，最高 201,028 token。回执 SHA-256 为 `a8ac239822d6401a0389001c0965d38f224b6da496c1d94fc7b60a63b6520eee`。冒烟用于验证协议，不能计入正式题量。

### 渐进搜索的原生轨迹复核

#### 渐进搜索原生答案与上下文上限

从 [0b88ed0](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/0b88ed0b7d375cce4d6ba33394185264e446a3ed) 起，双臂按 [MemoryArena 固定版本](https://github.com/ZexueHe/MemoryArena/blob/6cd9de14b71915e39ac742a20dc33785e14b6aab/agent/search.py#L192-L202)从后向前取最后一个 `output_text`。中间预测用于后续记忆和子题判分，末题判分也用同一取值规则。没有任何文本块时，上游用完整结果的字符串表示。裁判模板、回答模板、工具预算和原生计分均不变。

**上下文限制。** 新协议记录 `answer_extraction=memoryarena-last-output-text-v1` 和 262,144 token 的网关上限。用冻结的 Qwen 分词器核对原始答案，仅答案加 8,000 token 裁判输出预算已超限时，立即记该侧 `SearchAnswerTooLong`。回执的 `oversize_answer` 保存步号、答案 token 数、日志位置和 SHA-256。续跑和合并逐一复算。该组不能计入共同有效数。通过这一检查也不能保证带题干和模板的请求一定成功，实际网关失败仍单列。不能改用空答、截短整份结果或跳过该步取得分数。

**14 上的离线核对。** 对正常回答、最后一轮仍有工具调用、全程没有文本三种已保存的原生日志，跳过模型子进程，直接用上游函数读取同一原件，三个结果逐字一致。最后一例序列化后为 10,525,971 字符、2,897,909 token，单是答案已超过模型上限。分别篡改步号、日志摘要或答案 token 数，新复核器均拒绝。以上核对没有访问模型，也没有改写已启动的任务。

**旧研究轨迹的裁判容量复核。** 在 14 读取两份旧 BM25 对照研究回执的全部 110 个开发组。分别检查两侧 795 和 807 个已保存步骤，按冻结协议对旧适配器记录的 398 个空回答重取原生答案，逐项核对日志摘要。在固定的 262,144 token 上限和 8,000 token 裁判输出预算下，得到以下结果。

| 方案 | 旧空回答步骤 | 可恢复原生文本 | 上游使用完整结果且超限 | 至少一步超限的组 | 第一步即超限的组 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 | 199 | 160 | 39 | 34 | 16 |
| BestMemory 区间研究版 | 199 | 158 | 41 | 33 | 12 |

两臂合并有 46 个尝试组被影响。旧研究 108 个共同有效组中有 45 个至少一侧不能按现裁判容量提交原生答案，保持这些旧轨迹时最多剩 63 个可提交的原共同有效组。最早的超限已出现在无历史的首题。仅将容量换为 2,097,152 token，对该批固定轨迹仍有 46 个尝试组至少一步超限。这里统计的是答案加裁判输出预留的必要条件，未加入题干和模板，未改写、重跑或重新判分。原生答案写回历史后，后续动作和失败组都可能改变，不能拿 63 预测新跑分母。

在 14 的原生 Search 检出复算。复核使用上一代原件中的原生日志，无须模型服务。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/search-native-judge-feasibility-Qs1mQBCW"
D=$(mktemp -d "$B/receipts/search-judge-review-XXXXXXXX")
cd "$B/receipts/search-empty-fallback-oigUObVu/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$B/venv/bin/python" -P "$R/audit.py" "$B" "$D/summary.json"
```

用 `counts`、组数和逐步 token 数核验结果，墙钟用时 2,528.37 秒另记。`audit.py` SHA-256 为 `c5af81ca934e974128e494a636747ce485c2a0e786370512bc93ed7264ce9db2`，`summary.json` 为 `6f71b8032db56eaa1dcefd5c3f27acab7a144d389a6eff078f7023449382a116`。保留百组验收门槛，不能用旧轨迹空答或更改裁判输入来补数。

下方的旧研究和冻结产品 v1 仅用于历史复核。两侧的空答约定会改变后续可见历史。新 Full 入口和合并器会拒绝旧协议，新的运行使用独立输出目录。按上文设置 `B`、`A`，用新提交的完整回执路径设置 `R`，分片时逐一追加 `--receipt`。在同一提交合并。

```bash
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d "$B/receipts/search-native-review-XXXXXXXX")
"$B/venv/bin/python" benchmarks/merge_memoryarena_shards.py --task search \
  --upstream "$B/upstream/MemoryArena" --tokenizer "$A/qwen3-tokenizer.json" \
  --panel "$B/receipts/memoryarena-search-panels-v1/panel.json" \
  --dataset "$B/data/memoryarena-da1a37c8/progressive_search/data.jsonl" \
  --receipt "$R" --output "$D/merge.json"
```

#### 新版搜索的端到端核对

2026-12-14 在 14 的 [6aaab06](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/6aaab0631d26ac8b3a2eb92606290bc3e03dd013) 上按冻结开发顺序选第一组，保持完整的 9 个子题和末题。12:56:19 至 14:21:23，在线用时 85 分 03.930 秒。**两侧 20 个答案逐一与官方读取结果一致。** 另用 16.940 秒核对原生轨迹、传输证据和裁判判分。没有空答和整臂重试。对同一批轨迹应用旧规则，6 个答案会改变，其中 5 个是会写入后续记忆的子题。两侧 PS、SR 均为零。仅 1 组，未达到每轮正式对照门槛。

| 入口 | Agent 返回 / 裁判返回 | 替换早期工具正文的调用 | Agent 输入 token | 和旧规则不同的子题 / 末题 | 召回 p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生 BM25 | 137 / 10 | 18 | 11,102,427 | 2 / 0 | 未记录 |
| recommended | 163 / 10 | 19 | 14,408,566 | 3 / 1 | 405.06 / 1,361.79 ms |

同一模型和原生交互下，仅一组就超过 30 分钟。此次使用低优先级，与在跑的 v1 共享服务器，不代表空载耗时。Quick 仍取完整旅行组。推荐配置摘要为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`。对比原 v1 配置多了 `passage_cache_scope=product-session`，运行器和答案协议也已变化。不能把分差归因于单个因素。

下列命令直接读取 14 上存留的原件。只替换官方启动 Agent 的子进程调用，让官方代码从临时目录中的原始日志链接读取答案。不会重跑 Agent、搜索工具或裁判。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-6aaab0631d"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/memoryagentbench-deps" PYTHONDONTWRITEBYTECODE=1
D="$B/receipts/search-native-smoke-6aaab06-NPQlT2lx"
"$B/venv/bin/python" - "$B" "$D" <<'PY'
import json, sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from official_memoryarena_search import SEARCH_ROOT, verify_answer_protocol, verify_search_arm, summarize
from smoke import digest

b, d = map(Path, sys.argv[1:])
u = b / "upstream/MemoryArena"
sys.path[:0] = [str(u), str(u / SEARCH_ROOT)]
from agent import search
from evaluate_with_openai import parse_judge_response
r = d / "search.json"
audit = d / "extraction-audit.json"
assert digest(r) == "00a9df7c393f83abbb4a9890865bd7902905e757d9f55b794ff2943b82faa918"
assert digest(audit) == "7d418f6f8d7e8d8b76301ea52c250e76410a290de089e0459b9ce7d9df8d0f42"
doc = json.loads(r.read_bytes())
p = doc["protocol"]
verify_answer_protocol(p)
assert p["smoke"] and summarize(doc["rows"], p["arms"]) == (1, doc["official_metrics"])
row, = doc["rows"]
for name, arm in row["arms"].items():
    changed = []
    def compare(index, native, answer):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), patch.object(
            search.subprocess, "run", return_value=SimpleNamespace(returncode=0, stderr="")
        ) as invoke:
            (Path(tmp) / "run_step.json").symlink_to(arm["steps"][index-1]["raw_log"])
            original = search.run_query_with_agent_and_memory("offline", None, output_dir=Path(tmp))
            assert invoke.call_count == 1 and original["answer"] == answer
        msg = native["api_calls"][-1]["raw_response"]["choices"][0]["message"]
        changed.append(answer != ("" if msg["tool_calls"] else msg["content"] or ""))
    verify_search_arm(row["case"], name, arm, 10, Path(p["raw_logs"]), parse_judge_response,
                      input_budget=p["agent_input_budget"], inspect_step=compare)
    counts = json.loads(audit.read_bytes())["checks"][name]
    assert (len(changed), sum(changed), sum(changed[:-1])) == (
        counts["matched"], counts["changed"], counts["subquery_changed"])
    print(name, counts)
PY
```

#### 历史版取值与轨迹复核

运行回执继续使用冻结提交 `a6dbc864a5dddd1e11a037131e362003b9e63c40`。复核可独立使用 `bbf857da67d920679e356d4abac6a3f2f085fc4b` 的合并器。旧版只确认日志位于同一尝试目录、摘要和组号相符、裁判的正确与否一致。同组子题共用组号，交换子题次序或改写保存的回答仍可能通过。新检查还要求原生目录的 `subquery_1` 至最后一个子题逐个对应，末步必须来自 `final_query`，并核对原生日志中的输出目录。逐步从最后一次调用恢复提交给裁判的答复，工具调用未结束时沿用空答约定。根据裁判原文重新解析并比对完整结构。该复核不会重新调用裁判模型。

在 14 服务器以正式开发分片第一组的内存副本分别交换头两个子题、修改回答、修改裁判解释。旧版均放行，新版均拒绝，原记录通过。2026-12-13 的一次运行中检查覆盖 62 条完整单侧轨迹、459 个步骤、6470 次调用，全部与存档相符。此时只有 30 个共同有效组，另有一侧超时，未结算正式成绩。最终以完整分片重算为准。

#### 渐进搜索缺失判分的复核

[c642bf2](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/c642bf21723938ae81a3820eedf75dc68a655b55) 起，Full 检查和原生合并共用同一条判分规则。请求中断没有完整结果，保留错误，不计有效组。若标为 `InvalidOfficialJudgment`，必须保留所有子题和末题，并且至少一条原生判分解析失败或没有布尔结果。合并时也要核对这条失败轨迹的完整步骤、原始回答、传输记录和裁判文本。已获完整判分的结果不能通过错误标记从分母中排除。合并报告在 `protocol.search_verifier_sha` 单列复核器摘要，保留原运行版本。

2026-12-14 在 14 上以运行快照离线复核。产品 v1 的 22 组有 21 组共同有效。另一组 BM25 的 7 步、172 次 Agent 调用全部可核对，第 5 步确实缺少可解析判分。原检查遇到错误标记就跳过该侧，修改回答或将正常结果改成失败仍能通过。新检查拒绝上述两种改动，也拒绝改裁判文本、删步骤、删传输记录、交换步骤、给失败组附加进度分，共 7 种。没有重跑题目或补判。

两份旧研究分片另有 2 条 BM25 请求超时，均保留。三份快照共核对 1,857 个已记录步骤、26,415 次已记录 Agent 调用。包含未结算组中已完成的一侧，不能用作正式成绩或完整 API 计费。快照位于 `receipts/search-guard-c642bf2-d1yf2gcQ`，其中 `summary.json` 的 SHA-256 为 `948b1762682d6a1d1300bffaad774a390bde16c16fc3926d2db55236dd65305b`。原任务继续按各自启动版本运行，完成后另用此版本复核。

可为各进程指定相同的 `--shard-count`、不同的 `--shard-index` 和独立回执路径。所有分片完成后用 `merge_memoryarena_shards.py --task search`，传入原始 progressive search 数据、冻结的 `panel.json`、各分片 `--receipt` 及独立合并输出。合并器核对完整序列和原生评分后，按 100 个共同有效组的门槛结算。

#### 渐进搜索缺失判分的影响

[71e8086](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/71e8086f0e6f6fef10f6a3b82ea170d037ced13b) 在合并结果中增加 `search_diagnostics`。原生分数仍取 `official_metrics`，分母为 `jointly_valid` 个完整配对组。诊断只在原生复核后执行，没有补判。

| 字段 | 计算范围 |
| --- | --- |
| `paired_steps` | 共同有效组的子题和末题总数。每个组只计一次 |
| `ps.group_bootstrap_95`、`sr.group_bootstrap_95` | 按共同有效组有放回重抽 10,000 次，报告候选减对照的 95% 区间。PS 先算组内正确比例再按组等权平均，SR 只看末题 |
| `ps.all_group_difference_bounds`、`sr.all_group_difference_bounds` | 使用全部已尝试组，保留每个已核验的判分。仅缺判分的步取 0 或 1。请求中断且无可核验轨迹时，该侧全组未知。下界用候选最差和对照最好，上界反之 |
| `arms` | 分侧统计失败类型、未知步数及未知末题数。模型用量仅计当前尝试中留有完整记录的 Agent 和裁判返回。另列裁去早期工具结果的请求数、实际报告的输入 token 和缺计量次数。历史尝试另计次数，未把 HTTP 重试计入返回数 |

在 14 上取上一节三份快照中两侧已经结束的组复算。产品 v1 的 22 组中，有一组 7 步里缺少 1 个中间判分。穷举两种取值，PS 差值范围宽度为 1 / (22 × 7)，约 0.65 个百分点，SR 宽度为零。研究分片 0 的 50 组中两次超时共缺 12 步，穷举 4,096 种取值，两项宽度均为 4 个百分点。分片 1 的 55 组没有缺判分，两项上下界均等于原生分差。六个范围均与独立枚举一致。这些是对计算方法的验证，三份快照不能合并计分。

## MemoryAgentBench 失败回执

自 `67e2973` 起，`official_memoryagentbench.py` 分别以 `recall`、`answer`、`judge` 记录失败阶段。召回结束后即构造来源列表、交付区间、字符数和上下文指纹，答题完成后记录回答。失败时只保存已完成部分、阶段和异常类型，避免把异常中的请求正文写入回执。旧版只记录异常类型时无法据此确定失败阶段。重试请保留原文件，用相同提交和配置从副本继续。已共同有效的问题不再执行，未完成配对的两边一起重试，原始尝试进入 `previous_attempts`。正式分母仍要求共同有效的原生判分。

## MemoryAgentBench 官方 EventQA 对照

ICLR 2026 的 [MemoryAgentBench](https://arxiv.org/abs/2507.05257) 与前述 AgentMemoryBench 是两套独立基准。四类公开 Parquet 固定到 [Hugging Face 版本 7ea06698](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench/tree/7ea066982b140a19337e17e60d45d4076e042faf)，在 14 服务器逐文件核对官方 LFS SHA256。官方 EventQA 64K 有五份完整阅读历史，每份一百道题。按照上下文指纹冻结三份开发历史与两份留出历史，各抽取 120 道题。

`official_memoryagentbench.py` 使用官方 `ConversationCreator`、4096 token 分块、RAG 系统/问题模板、`format_chat` 和 `post_process`。本地 Parquet 作为原始加载入口，NLTK tokenizer 数据预先安装且记录 SHA256。两臂均以未经答题格式包装的原始问题召回，使用同一官方 Memory 序列格式、40 token 输出上限（EventQA 官方配置）、temperature=0、关闭思考及 48,000 字符预算。参考使用 `BM25Okapi` 的空格分词与官方 BM25 的 top-10 排序，候选使用 best-memory hybrid；原始数据、输出模板、答案和评分对两臂一致。主指标按照官方 README 取 `substring_exact_match`，同时保留原生 EventQA recall 等其他指标。该入口直接复用官方评价函数，检索适配由本项目控制，因此与论文完整 `AgentWrapper` 运行分别记录。

```sh
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
export PYTHONPATH="src:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench"
export TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"

# 官方 scorer 与 BM25 适配的额外依赖（pyarrow/datasets 见历史环境）。
python benchmarks/official_memoryagentbench.py --upstream "$U" \
  --dataset "$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet" \
  --config "$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_64k.yaml" \
  --panels "$B/receipts/memoryagentbench-eventqa-panels-v1.json" --freeze-only

python benchmarks/official_memoryagentbench.py --upstream "$U" \
  --dataset "$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet" \
  --config "$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_64k.yaml" \
  --panels "$B/receipts/memoryagentbench-eventqa-panels-v1.json" \
  --embedding-dir "$B/models/multilingual-e5-small" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --output "$B/receipts/memoryagentbench-eventqa-dev-v1.json"
```

`--smoke` 使用开发面板第一份历史的前三道题，保存独立回执。对于具有至少 100 道原生评分题的任务，`--official-full --split dev` 可将官方配置的完整题集用作开发集，`--official-full --split holdout` 可对在其他任务冻结的候选做跨任务迁移验证。两个用途分别使用独立的冻结面板与回执。单上下文配置按完整历史确定开发或留出用途。完整面板禁用冒烟。若回执存在无效配对，使用同一协议续跑，重试无效题并保留之前尝试。

完整长度 EventQA 使用上游 `Eventqa_full.yaml`，五份原始历史共 500 道题。14 服务器已冻结 `memoryagentbench-eventqa-full-length-panels-v1.json`（SHA256 `05ec73f3bee4f31c98b7d9160699d45f05d08d8451bd0ab3ef7fcd88eaa952e8`），开发和留出各 120 道，分别覆盖 3 份和 2 份互斥的完整历史。已核对完整长度与 64K 版本的 500 个 QA ID 及问题文本均无交集。冻结的 `hybrid-full-source` 与原生 BM25 的独立留出回执为 `memoryagentbench-eventqa-full-length-holdout-v1.json`。

EventQA 全量验证沿用冻结候选与官方 BM25，使用 `--official-full --split holdout` 和 `memoryagentbench-eventqa-full-500-v1.json`（SHA256 `e30f7b7acb62640c4e0c4c34cd341980782f81a01fa0ce1619c9910ccd6cb225`）。两个分片分别覆盖 3 份与 2 份互斥历史，回执为 `memoryagentbench-eventqa-full-500-v1-shard{0,1}.json`。全量结果包含此前的 120 道留出题，500 道共同有效题的准确率及原始回执见 [全量报告](memoryagentbench-eventqa-full-500-v1-report.md)。

FactConsolidation 单跳完整长度使用 `Factconsolidation_sh_262k.yaml` 和 `--official-full --split holdout`。262K 与 64K 的 QA ID 无交集，问题文本有 1 道相同。面板、分数与复现配置见 [262K 迁移报告](memoryagentbench-factcon-sh262k-transfer-v1-report.md)。

证据顺序对照使用 `--compare-source-order --candidate hybrid-full-source`。每题共用一次召回，按相关度在同一字符预算内选取相同分块。参考臂按召回顺序呈现，另一臂按原始分块的数字序号呈现。两臂使用同样的原生 `Memory N` 格式、答题模板与官方判分。回执保留两臂的有序证据 ID、上下文字符数及决定答题臂先后顺序的 `arm_order_seed`。

开发面板使用 `Factconsolidation_sh_32k.yaml`、对应的 Conflict Resolution Parquet 和 `--official-full --split dev`。原文顺序与召回顺序分别得到 66/100 和 67/100，详见 [32K 开发报告](memoryagentbench-factcon-sh32k-source-order-dev-v1-report.md)。提前冻结的 `Factconsolidation_mh_64k.yaml` 全量 100 题留出面板尚未评分，指纹为 `c331c05e0b16ae115f097c395dd95f64c4ec716a822bb722194627e1100309dd`。两份配置的题目原文无交集，历史正文互不包含，去重的连续十词片段重合 1,518 个，开发和留出分别有 22,724 和 45,292 个片段。

`--candidate hybrid-windowed-rerank --reranker-dir "$B/models/bge-reranker-base"` 用局部窗口评价完整来源。候选保留混合召回和官方原文块，对初排前 32 个候选以 800 字符、重叠 160 字符的窗口打分，每条候选至多 32 个窗口。取每条候选的最高窗口分数，与初排按等权倒数排名融合。FactConsolidation 单跳 32K 的 100 道开发配对得到 66/100，原生 BM25 得到 61/100。预留的多跳 64K 面板使用同一冻结候选和独立回执。 [局部窗口重排开发报告](memoryagentbench-factcon-sh32k-windowed-dev-v1-report.md)

补查摘要对照使用 `--baseline hybrid-planned-rerank --candidate hybrid-planned-match-rerank --reranker-dir "$B/models/bge-reranker-base"`。两臂均使用最多两轮检索、最多 8 条规划证据及每条最多 512 字符。仅候选围绕已核验的最佳命中截取证据，原先的规划指令、最终答题模板、评分及证据预算相同。回执记录每臂的 `focus_matches`、规划模型配置与实际召回阶段。使用 FactCon 单跳 32K 的既有 100 题开发面板，输出到 `memoryagentbench-factcon-sh32k-planner-focus-dev-v1.json`。

旧版[规划输入对照](memoryagentbench-factcon-sh32k-planner-focus-dev-v1-report.md)完成 100 道配对。两臂各 28 题正确，所有题的交付上下文指纹相同。首次超时题的重试记录单独保留。

### 有序来源概览与摘要复核

运行版本 `8862fa137f30c3fc19bff20169c5e45a19e6dc1c`。基线使用原生 BM25，候选仅使用有序来源概览和覆盖选择器。两臂共用官方分块、答题模板、1,200 token 生成上限、原生三项裁判和 F1 公式。保留原题单的 holdout 字段以核对同批问题。该题单已在[原评估](memoryagentbench-infbench-summary-transfer-v1-report.md)中使用，本轮按复测报告。

```bash
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
C="$U/configs/data_conf/Long_Range_Understanding/InfBench_sum.yaml"
D="$B/data/memoryagentbench-7ea06698/Long_Range_Understanding-00000-of-00001.parquet"
P="$B/receipts/memoryagentbench-infbench-summary-full-v1.json"
R="$B/receipts/memoryagentbench-infbench-summary-overview-repeat-v1"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --config "$C" --dataset "$D" --panels "$P" \
  --split holdout --official-full --count 100 --limit 10 --budget 48000 \
  --baseline bm25 --candidate ordered-overview --judge-json --judge-max-tokens 8192 \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --receipt "$R.json" --split holdout --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

只对完整面板执行合并。复核从官方原文重建上下文，依据原始答案和参考生成三项原生裁判输入，校验各输入与已保存输出的联合 SHA-256，再把保存的响应交回官方代码解析和评分。不会请求生成新的裁判意见。两臂统一设置裁判 JSON 输出，生成模型的答题格式不变。若需要重新请求裁判，使用独立输出路径运行 `replay_memoryagentbench_summary.py`，最新版本保留证据区间、来源顺序与双臂执行顺序。

### 从全量经历生成多段摘要

`1797719acc9427c858d4fd7fd9a335e430115559` 在同一个 InfBench 100 题历史面板比较 `ordered-overview` 与 `ordered-tree`。这是同题复测。面板 SHA-256 为 `0ef56d6348f41ab828dc8b86144fc6a476e9496bf22b1aeb5d4cb308b35ac0c9`。原生回答、参考、裁判、顺序分配和两侧交付上限不变，模型计算量并不相同。

- 概览直接抽取原文区间。树形方案先按官方顺序将所有分块交给 EpisodeReviewer，再用 [tree.summary](../docs/guides/evolution.md#4-汇总与反馈) 合并相邻经历。形成阶段只接收正文，不读取问题、答案、评分或参考要点。
- 单次最多 12 个子节点、180,000 个序列化输入字符。形成模型与答题模型相同，单次生成最多 1,024 token，关闭思考。扣除标头后交付至多 10 段，原生输入仍受 48,000 字符约束。来源链必须逐项复原全部官方分块。覆盖完整不意味着摘要保留所有事实。
- 树形侧首次 recall_ms 包含形成及存储时间。每篇的 .trees 目录下记录模型输出与输入输出联合指纹，断点只续用同协议、同历史、同请求前缀。复核时禁用新生成，按原始分块重建经历及摘要，校验有序来源链、节点引用、上下文长度和 SHA-256。再用原生评分器解析冻结裁判输出。重复请求裁判时采用 `bb4c6b9` 或之后的 replay_memoryagentbench_summary.py，保留原始摘要和直接摘录两种证据。

沿用上一节的 B、U、C、D、P 和环境设置，设置独立输出路径。模型凭据通过终端提示传入。

```bash
R="$B/receipts/memoryagentbench-infbench-summary-tree-vs-overview-repeat-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --config "$C" --dataset "$D" --panels "$P" \
  --split holdout --official-full --count 100 --limit 10 --budget 48000 \
  --baseline ordered-overview --candidate ordered-tree --judge-json --judge-max-tokens 8192 \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --receipt "$R.json" --split holdout --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

第一轮的 [100 对复算报告](memoryagentbench-infbench-tree-repeat-report.md) 包含首次失败回执、恢复记录与聚类区间。

#### 原生 BM25 与树形摘要直接对照

新一轮使用 `36b9dc611ea4ce6457406d09d35a7e0ad5ba6cca`，原题单与官方评分不变。按上节命令将 R 改为 `$B/receipts/memoryagentbench-infbench-summary-bm25-tree-repeat-v1`，改用 `--baseline bm25 --candidate ordered-tree`。两侧重新答题、重新判分。树形侧使用达到预算就停止合并的实现，在独立的 .trees 目录重新形成摘要。只用本轮内部的配对估计差异。完整 100 道题涉及 99 份历史，题单使用过，按同题复测报告。

合并时必须传入 `--regrade "$U" "$C" "$D"`。恢复不完整配对时将原始 JSON 和 .trees 目录一起复制到同一新前缀，使用原参数重跑。核对 100 个 BM25 排序、逐个合并节点、完整来源顺序、交付指纹与 200 份原生评分。保留失败尝试。

#### 保持原始顺序的分组对照

冻结提交 `45bf387af92cedb3ecf72bfa7803df96171c742a`。在 14 上沿用[全量经历摘要](#从全量经历生成多段摘要)的环境、题单、模型与评估参数。比较同一层固定宽度和按剩余名额重算宽度，双方均在满足交付预算时停止。各自重新写入有序经历。两方都保留原生成模板、12 项扇出、180000 字符序列化上限、1024 token 单次摘要、10 项交付上限和 48000 字符总预算。原始题单标记为 holdout，实际属于复用 100 题的诊断，不据此选择默认策略。

```bash
R="$B/receipts/memoryagentbench-infbench-summary-balanced-grouping-repeat-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --config "$C" --dataset "$D" --panels "$P" --split holdout --official-full \
  --count 100 --limit 10 --budget 48000 --baseline ordered-tree --candidate balanced-tree \
  --judge-json --judge-max-tokens 8192 --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --receipt "$R.json" --split holdout --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

摘要缓存只在同一协议、同一历史中按系统消息和完整序列化输入精确复用。两侧按实际调用顺序分别记录，独立回答和判分。每侧记录数反映逻辑调用数，统计实际生成量应对每份历史的 .trees 日志按请求去重。复用会影响耗时，不将两侧的 recall_ms 直接当作独立部署的延迟对照。保留失败尝试，续跑时将原回执及 .trees 目录复制到新前缀。离线复算要求两侧记录完整、同一请求的响应一致，并核验来源链、交付与回答指纹以及原生判分。旧版前缀日志使用其原始提交回放。

#### 验证摘要停止条件

正式同题复测继续固定在 `1797719acc`，回放时使用该提交的聚合器。生成器和算法摘要属于协议，升级后必须使用独立输出。以下只验证来源覆盖、交付长度和生成次数。

在 14 服务器上对比上述版本与 `c65002a3324bfca520fc44c3899d0fac7356c328`。后者在已生成节点和剩余完整节点能同时满足交付预算时停止合并。

| 输入和方法 | 整层合并 | 达标即停止 |
| --- | ---: | ---: |
| 全部 100 篇，固定长度模拟生成次数 | 980 | 954 |
| 全部 100 篇，模拟交付节点总数 | 894 | 920 |
| 首篇真实生成前缀，生成次数 | 16 | 12 |
| 首篇真实生成前缀，交付节点数 | 6 | 10 |
| 首篇真实生成前缀，含标头的上下文字符数 | 25,540 | 43,018 |

模拟方法为逐篇运行 official_conversation 和 build_tree，将每次模型调用替换为固定 3,900 字符文本，累计实际调用数和交付节点数。两版均核对了所有 4,269 个分块的来源顺序，最长摘要输入为 179,593 字符。该结果只说明在给定输出长度下的行为，不计为真实模型节省量。

真实重放使用面板首篇 95 个分块。原始 .trees 目录下 `8e557aa7a9739d4b0718cf41a0ade22c68675b05881a78b0699e3e17aac92314.json` 的 SHA-256 为 `13011694400368ac6686c66797056d13c11647a153081d34f44ecc8c8d24d08d`。原版完整重放 16 次请求和输出，重建上下文 SHA-256 `34853510ec3dd11783ee1ed49895ddf1692c9c6c53cda50c644a1f717e8f2da6`，两臂原生判分均复算通过，删去一个来源时审计拒绝。新版在副本上禁用新生成，逐个读取指纹完全匹配的前缀，前 12 次调用后即可交付。没有用新版上下文重新作答，不能由此判断准确率提升。

#### 用剩余预算展开已有摘要

在 14 服务器用 `d1d4374ae1855e39da0496fc736523e5a82598c3` 重放同一份 100 题开发历史。基线为 `ordered-tree`，对照臂 `expanded-tree` 只开启 SDK 的 `expand_to_budget`。先按原算法形成和选材，再尝试在剩余条目及字符预算内，以已有的完整子节点替换一条父摘要。模型、摘要内容、原始顺序、最终答题提示、裁判和预算保持一致。

离线用原 `ordered-tree` 回执复放了 963 次保存的摘要生成，用时 183.82 秒，模型请求为零。56 份输入尚有空位，但只有 1 份能容纳完整子节点，其余 99 份交付指纹一致。全量交付由 911 条增至 917 条，正文和标头合计由 3,993,144 增至 4,017,731 字符。新增的 6 条全为中间摘要，原文叶节点恢复数为零。

只对发生变化的 1 题在 14 上重新生成两侧回答和原生判分，耗时 33.36 秒。每侧答题请求 1 次、裁判请求 3 次，均在相同的 1,200 token 答题上限处结束。用保存的裁判输出离线复算两侧判分，耗时 7.62 秒。

| 该题原生指标 | `ordered-tree` | `expanded-tree` |
| --- | ---: | ---: |
| 交付条目 / 字符 | 3 / 12,060 | 9 / 36,647 |
| 参考要点召回 | 7/26 | 20/26 |
| 裁判支持的答案句子 | 1/28 | 14/36 |
| F1 | 0.0631 | 0.5166 |

当前仅有 1 道有效答题配对，且来自已使用的开发面板。单题差值可用于观察展开的作用，无法估计面板级收益或验证独立泛化。SDK 保持显式启用。

以 `$HOME/best-memory-eval/receipts` 为基准，使用两个目录随附的 `replay.py` 和 `pair.py`，在 `d1d4374` 检出下沿用上节依赖和输入。`pair.py` 的 `verify` 模式用保存的输出复算，无需模型凭据。`replay.json` 保留上游输出，末行是原始 JSON。`checked.json` 为解析后的结构化回执。

| 保存文件 | SHA-256 |
| --- | --- |
| `infbench-summary-detail-offline-NQC94lfp/checked.json` | `72f818a7f6ad11ba2fb4ddf0a4d090b5d7f5cbd74d51dc14467589b0ad679d38` |
| `infbench-summary-detail-native-DtwFmE4O/pair.json` | `6a0a1f589d2631fafed8f52f7342df917942e7577119d9f5da0273aa63e3f855` |

#### 单条原文超出正文预算

比较 `d1d4374` 与 `b6fed57`，测试 `compact(limit=1, budget=2048)` 处理可完整送入模型、但无法直接交付的单条来源。按照既有开发回执顺序取前三份各含一个合格分块的不同历史，每次提交该次选中的完整原生分块。合格分块正文大于 2,048 字符，JSON 编码后不超过 16,000 字符。两侧输入逐项核对 SHA-256。此处只验证 SDK 的形成、长度上限和依据版本，未执行原生答题或判分。

| 原生分块字符 | 旧版 | 新版生成字符 | 新版结果 |
| ---: | --- | ---: | --- |
| 9,696 | 拒绝 | 2,514 | 超限，拒绝发布 |
| 8,295 | 拒绝 | 1,610 | 发布，精确回读父版本，重复请求复用 |
| 11,946 | 拒绝 | 2,079 | 超限，拒绝发布 |

14 上旧版耗时 8.78 秒，无模型请求。新版耗时 18.04 秒，发出 3 次生成请求。两侧耗时均含读取原生数据与重建输入。新版用同一 `qwen38_27b_junlian_tp4`、temperature=0、1,024 token，关闭思考。三次响应均正常结束，字符约束由发布逻辑裁决。预算内发布由 0/3 变为 1/3，模型输出是否保留支撑原生答题的信息尚未验证。

`b6fed57` 在 14 通过 174 个 SDK 测试、36 个评估契约测试、Ruff 和 mypy。另以新版重复上一节 100 题证据回放，用时 155.80 秒，模型请求为零。两个旧策略在全部 100 题上的上下文指纹、交付条数、字符、来源链和摘要生成记录均一致。结构化回执 `infbench-bounded-summary-regression-5M3GfEWa/checked.json` 的 SHA-256 为 `10a4e94c7d4108d712dffe538d652f28e10fe04fac1da6f91967bd08379827fb`。

复查可在 14 上分别切换到两次提交，沿用本节的 Python 依赖及模型凭据注入方式，执行 `probe.py "$HOME/best-memory-eval" <新输出路径> <baseline或bounded>`。脚本、已保存生成和摘要结果位于 `~/best-memory-eval/receipts/bounded-summary-formation-47ntTnbm`。

| 保存文件 | SHA-256 |
| --- | --- |
| `probe.py` | `ffc32c6ae63e18e882cf3326e5588a04f07eb71005b7938d5325e901b2e7fd40` |
| `baseline.json` | `976369f712922c1bcbfcd078bd480a39409dcced8a8fff9e6c379cc99360ba61` |
| `bounded.json` | `373593ac13e91a96b66fe92e90eb724b9a541b9d79581d56c59e80a6ce4d32a3` |

### 补查是否改变交付内容

[100 题开发报告与跨任务留出](memoryagentbench-factcon-sh32k-planned-spans-dev-v1-report.md) 记录了实际补查和正文变化。两臂 200 份上下文均已重建，判分已复算。

固定运行版本 `f7faf3a6c0b5fd655047105982ef14ca1a5a6f40`，14 服务器使用同一份 FactCon 单跳 32K 开发历史，官方全量 100 题。两臂均使用文档级 BM25 定位原文区间和 E5 分块，按来源融合并优先保留直接命中，字符预算包含标题与分隔符。每个通道每份来源最多三个区间，窗口 800 字符、重叠 160、上下文每侧最多 1,024 字符。候选允许一次补查，取至多八份证据、每份最多 512 字符。两臂均关闭查询缓存，按历史平衡先后顺序。规划、生成和评分没有题型或答案特例。本轮没有应用其后 `bfa9865` 的短区间备选调整。

```bash
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_sh_32k.yaml"
P="$B/receipts/memoryagentbench-factcon-sh32k-source-order-panel-v1.json"
R="$B/receipts/memoryagentbench-factcon-sh32k-planned-spans-dev-v1"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split dev --official-full \
  --count 100 --embedding-dir "$B/models/multilingual-e5-small" --budget 48000 --limit 10 \
  --baseline hybrid-lexical-spans --candidate hybrid-planned-spans \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split dev --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

换新路径复跑。只有在相同协议下恢复失败尝试时才复用原始答题路径。上面的复核命令用于完整面板。新回执的 `evidence_ranges` 使用 `source-chars-v1`，每条交付证据按官方分块 ID 保存原文左闭右开字符区间，全文为从 0 到原文长度。复核器从官方原文逐段拼接，依据呈现顺序恢复上下文，验证引用、区间、预算、字符数和 SHA-256，再复算判分。带有 BM25 参照的回执还会用原始问题、完整分块和冻结的条数及字符上限，重新执行 BM25Okapi.get_top_n 并组装上下文。按顺序核对交付引用、字符数和已有的正文指纹。成功复核的参照次数记录在 `verified_bm25_retrievals`。旧回执缺少正文指纹时只能验证引用顺序、字符数和判分。此检查不重跑候选的检索模型。比较同一题的两臂时，记录实际执行补查的次数、区间集合改变的次数和最终上下文变化次数。即便上下文变化，也须用共同有效题的官方答题得分评估收益。

### 跨轮融合的同环境对照

[两组开发结果及摘要复测](memoryagentbench-evidence-20261212.md)已完成官方复算。

运行版本 `38bfd00234a163d1dd4c9dfc070d3c765647eb5e`。两侧均允许一次补查，各自调用规划器。使用 `--baseline hybrid-planned-spans --candidate hybrid-interleaved-spans --budget 48000 --limit 10 --split dev`，固定同一 E5 目录与 qwen38_27b_junlian_tp4。候选只更换[跨轮融合](../docs/guides/retrieval.md#给补查找到的新来源留出位置)。未修改官方问题、作答提示或评分。

| 面板 | 参数 | 14 服务器 receipts 下的文件 | 面板 SHA-256 |
| --- | --- | --- | --- |
| FactCon 单跳 32K | `--official-full --count 100` | memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| EventQA 64K | `--count 120` | memoryagentbench-eventqa-panels-v1.json | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` |

用 `039d81288c` 或后续版本的 `merge_memoryagentbench_shards.py --regrade UPSTREAM CONFIG DATASET` 复核。回执对规划请求和响应分别保存 SHA-256。共同有效题按优先级归入五个互斥组，依次是请求不同、相同请求但响应不同、相同规划但区间变化、仅证据顺序变化、交付完全一致。前两组不能将变化单独归因于融合。全量成绩保留全部共同有效题，分组只用于诊断。不得因答错而重跑。

### 词法窗口定位对照

在 `a11b6946fb67333a5874662fe4a7312d8ae85d89` 的 FactCon 单跳 32K 和 EventQA 64K 原开发面板分别运行 100 和 120 题。使用 `--baseline hybrid-lexical-spans --candidate hybrid-term-windows --split dev --budget 48000 --limit 10`。双方均启用完整词边界检查、相同的文档级 BM25、E5 和 RRF。单轮召回，无规划调用。固定窗口与[词中心窗口](../docs/guides/retrieval.md#让词法窗口围绕命中词取原文)均为 800 字符，重叠参数 160，每条来源至多 3 个词法区间。答题模型仍为 qwen38_27b_junlian_tp4。复核沿用下节的 `--verify-retrieval`，AUDIT 指向本次冻结提交。回执中的 term_windows 记录启用定位器的实验臂。

### 邻近词补查对照

固定 `cc2d223a0bc13ad90fb04fc7317dd2e36cc9ef1c`。使用 FactCon 单跳 32K 100 题和 EventQA 64K 120 题的原开发面板，分别运行 `official_memoryagentbench.py --baseline hybrid-lexical-spans --candidate hybrid-proximity-spans --split dev --budget 48000 --limit 10`，其他数据、模型和索引参数沿用同面板设置。独立建索引，按原生规则分别评分。单轮和最多三轮使用相同文档级词法计分和向量检索，候选按[邻近词](../docs/guides/retrieval.md#用邻近词补查)生成查询。注册参数见回执的 `proximity_planning`，每次最多取 8 条、半径 8 词、补查 4 词。

不调用规划模型，无需验证模型规划输入。复核时用相同提交和 E5 重建两侧索引，逐条核对上下文指纹及证据区间，另用原生评分器复算。该实验估计整个多轮策略的收益，额外检索次数也计入耗时。两套开发面板分别报告，不用于独立验证。

[逐题复核结果](memoryagentbench-proximity-dev-report.md)使用审计提交 `c39e6f7276f2d1c68d28cc939c91c99240f0d62a`。在冻结实验检出目录运行，另将 AUDIT 指向审计提交所在的检出目录，保留实验环境的依赖和数据路径。P、R、U、C、D 分别是面板、原始回执、上游仓库、官方配置和数据文件。OUT 使用新路径。

```bash
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
test ! -e "$OUT" && "$B/venv/bin/python" "$AUDIT/benchmarks/merge_memoryagentbench_shards.py" \
  --panel "$P" --split dev --receipt "$R" --regrade "$U" "$C" "$D" \
  --verify-retrieval "$B/models/multilingual-e5-small" --output "$OUT"
```

`--verify-retrieval` 仅用于两侧均采用确定性区间检索的开发对照，与 `--verify-planning-inputs` 互斥。引擎提交、源码状态、运行入口、适配器和 E5 清单须匹配。每道共同有效题都核对检索阶段、引用顺序、原文区间、上下文长度和指纹，按臂汇总到 `protocol.retrieval_replay`。原生判分单独计数。

### 补查摘录策略对照

固定提交 `69fcf93ca129bbb856045ed078df19459ee5a4f6`。使用上表的 FactCon 单跳 32K 全量 100 题开发面板和 EventQA 64K 120 题开发面板。运行 `official_memoryagentbench.py`，指定 `--baseline hybrid-planned-spans --candidate hybrid-query-excerpts --split dev --budget 48000 --limit 10`。前者固定首个命中中心，后者在同一份证据内比较多个摘录位置。两者独立建索引，各自规划，使用同一 E5、文档级 BM25、RRF、模型 qwen38_27b_junlian_tp4 和原生评分器。最多一次补查，最多 8 条、每条 512 字符。没有向最终答题模型附加新的指令。

回执 `memoryagentbench-factcon-sh32k-query-excerpts-dev-v1.json` 和 `memoryagentbench-eventqa-query-excerpts-dev-v1.json` 记录 `planning.excerpts`。用同版本的合并器复算原生判分和交付区间，核验两臂的规划请求和响应指纹。与跨轮融合实验不同，该对照预期规划输入会改变。不能据此断言交付的一定是更相关的证据。

[原文摘录开发结果](memoryagentbench-planner-excerpts-dev-report.md)列出逐级核对及原始回执。复查时使用 `0a2904619636d6393fa8d08295d8696b59300b26`。在原生复算命令上增加 `--verify-planning-inputs "$B/models/multilingual-e5-small"`。仅支持开发面板中两侧都使用区间检索和一次补查的协议，要求运行器、适配器、规划配置和 E5 清单与运行时相符。参数 P、R、U、C、D 分别为冻结题单、回执文件、上游仓库、官方配置和原始数据，输出使用新文件。

```bash
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split dev --receipt "$R" --regrade "$U" "$C" "$D" \
  --verify-planning-inputs "$B/models/multilingual-e5-small" --output "$AUDIT"
```

工具从原始历史为每臂重新建索引，核对每个共同有效题的首次规划请求指纹。在模型边界返回空查询以停止后续检索，结果只验证输入。输出的 `protocol.planning_inputs` 按臂记录已验证请求数、在历史中出现过查询词的题数、摘录可见的最低频查询词题数以及查询词覆盖统计。模型生成的补查结果不通过此步骤重建。新版 `summary.planning` 对同一配对的请求、响应、区间和交付正文分别计数，可同时发生，不应相加。`order_only` 只表示交付区间相同且引用顺序不同。`unchanged` 表示全部环节一致。旧版按首个差异分类，可用新版本的 `compare_plans` 在原始逐题记录上重算。不会将查询词、问题或摘录正文追加到诊断字段。

### 原文区间选择对照

[四组开发结果、原始回执和复核过程](memoryagentbench-span-selection-dev-report.md)

沿用上表两个开发面板，执行 `official_memoryagentbench.py`，固定 `--baseline hybrid-lexical-spans --budget 48000 --limit 10 --split dev`，每个策略分别与同轮基线配对。使用 multilingual-e5-small、qwen38_27b_junlian_tp4 和同一官方问答模板及原生判分器。各臂单独建索引，关闭查询缓存和补查。每份来源的词法和向量通道各至多三个区间。窗口 800 字符，重叠 160，每侧可扩展 1,024 字符。

| 固定提交 | 候选参数 | 回执后缀 | 改变的行为 |
| --- | --- | --- | --- |
| `6742f7e130a956d71e46e9bbc3523ee0f789f84e` | `--candidate hybrid-query-cover` | query-cover-dev-v1 | 按不同查询词覆盖排序，仅追加引入新查询词的片段。仅在该提交复现 |
| `d41079937dc7f4c3f51f99e34a7e9515a4557c88` | `--candidate hybrid-anchor-spans` | anchor-spans-dev-v1 | 按低频查询词的出现次数调整区间优先级，保留其余候选 |

回执名分别以 `memoryagentbench-factcon-sh32k-` 和 `memoryagentbench-eventqa-` 开头，使用上表后缀与 `.json` 扩展名。用同一提交运行 `merge_memoryagentbench_shards.py --panel "$P" --split dev --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-audit.json"`。P 为面板，R 为去掉扩展名的回执路径，U、C、D 分别为原始仓库、官方配置和数据。按历史及题号核对原始行。独立留出不参与策略调整。

### 其他召回组合

[FactCon 100 题直接配对报告](memoryagentbench-factcon-sh32k-span-vs-window-dev-v1-report.md)记录完整结果、交付来源规模、先后次序、缓存限制与原生评分复核。

同一入口支持用 `--baseline` 指定另一套已冻结的记忆策略，默认参照仍为原生 BM25。直接对比 `--baseline hybrid-windowed-rerank --candidate hybrid-span-rerank` 时，两臂独立构建同一原文历史的索引，共用模型、最终证据条数上限、字符预算、官方提示和评分。FactConsolidation 单跳 32K 的既有 100 题开发面板用于此次配对，回执记录两臂策略和模型指纹。证据顺序对照仍共用一次召回。

直接对照冻结提交为 `20bd23d4368d64111de743b74aaa91f638a95076`，使用 `--official-full --split dev`，输出到 `memoryagentbench-factcon-sh32k-span-vs-window-dev-v1.json`。在 14 上通过 48 项单测，并用真实 E5/BGE 及官方数据完成单题接线验证。在这道探针中，完整来源臂呈现了 3 个来源，区间臂呈现了 8 个来源。正式答题使用同一模型重新生成。

2026-12-11，14 服务器实际冻结的面板 SHA256 `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610`，核验开发和留出分别有 120 道题，完整历史指纹无交集。tokenizer 由 NLTK 官方数据索引下载并核验 `punkt_tab.zip`（SHA256 `e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106`），解压至 `$NLTK_DATA/tokenizers/`，回执另保存实际英语分词资源四个文件的指纹。官方代码加载、17 个原始分块和 100 个问答的预处理探测均成功。三题真实模型冒烟共同有效，BM25 3/3、hybrid 2/3，回执 `memoryagentbench-eventqa-smoke-v1.json` SHA256 `4c4604aa42d59c21dd61a3ebf8871614fd59ef2c2442753be24bb2a1aa47ef6c`。该结果仅用于接口验证；120 道题正式开发配对已启动。

第一轮 120 道共同有效结果见 [EventQA 64K 配对报告](memoryagentbench-eventqa-dev-v1-report.md)。第二轮通过 `--candidate hybrid-full-source` 启用官方 `vector.search` 的 `project_matches=False` 机制。两臂继续共享同一字符预算、limit、分块方式及输出配置。使用独立回执验证完整来源召回能够达到怎样的相对准确率。

`--candidate hybrid-span-coverage` 为每个来源取前三个向量命中区间，每个区间可在同一原文前后各补充最多 1,024 字符。公共覆盖选择器先保留多个来源的主命中，再按剩余预算补充上下文及其他命中。首轮在 EventQA 64K 已冻结的 120 道开发题上与原生 BM25 比较，保留原生 4096 token 分块、统一 48,000 字符预算、top-10、官方答题和判分。区间覆盖为 115/120，原生 BM25 为 118/120。 [区间覆盖开发报告](memoryagentbench-eventqa-span-coverage-dev-v1-report.md)

合并二元判分回执时，向 `merge_memoryagentbench_shards.py` 传入 `--regrade UPSTREAM CONFIG DATASET` 可以在不调用模型的情况下复算。该模式验证官方文件、分词资源、配置及数据指纹，逐题比较原始回答的全部指标，并在合并回执记录 `verified_native_grades`。单份完整回执也可用一次 `--receipt` 复核。复算只核验保存的回答和判分，不重建检索上下文。摘要题使用专门的裁判重放入口。

OmniMemEval 和 MemoryAgentBench 使用 `balanced-by-history-v2`。在完整冻结面板上用独立哈希排序历史及其问题，按位置交替决定先运行哪一臂。全局和各历史的先行次数差均不超过一次。分片与恢复沿用完整面板的分配，逐题保存 `arm_order`。配对报告和分片合并会从完整面板重新计算先行分配，对照逐题回执。两臂可以复用同一历史内索引构建时的原文向量。新版 OmniMemEval 在每段历史开始前清空正文缓存，使用 E5 时记录 `passage_cache_scope=history`。量化输出受批次组成影响。旧版跨历史共用缓存，跳过已完成历史后，同一消息可能与不同文本一起编码。旧回执仍可核验已交付正文，无法由此保证重建索引后向量完全一致。MemoryAgentBench 已在每段历史后清理缓存。计时中的 E5 查询每次独立计算，协议记录 `cache_queries=false`。旧版抽题和执行顺序共用同一哈希，耗时可能有系统性偏差，旧回执保留原协议。

[词法区间覆盖诊断](memoryagentbench-lexical-coverage-dev-v2-report.md) 在开发面板上单独检查原文可匹配数、首窗口和任一窗口覆盖。只有当答案能直接出现在原文中时，这项指标才有解释价值。

用 `--baseline hybrid-lexical-spans --candidate hybrid-passage-spans` 单独检查 BM25 统计单元。两臂独立建索引，使用相同的向量模型、800 字符窗口、160 字符重叠、每来源每通道最多三个命中和每侧 1,024 字符上下文。回执 `lexical_scoring` 按策略记录文档或片段粒度。首轮沿用 EventQA 64K 的 120 道开发题，输出到 `memoryagentbench-eventqa-passage-vs-document-dev-v1.json`，按共同有效题报告配对差和耗时。两臂都是 BestMemory，这一轮只验证组件，不能用于宣称超过外部系统。[首轮 120 题报告与顺序偏差复核](memoryagentbench-eventqa-passage-dev-v1-report.md)

`--candidate hybrid-lexical-spans` 在相同的证据预算内合用词法与向量区间。词法通道按 BM25 选来源，在原文中用与向量通道相同的窗口尺寸定位查询词，融合后保留双方经核心核验的命中。开发轮继续使用同一冻结面板、官方答题模板和评分。

`--candidate hybrid-span-rerank --reranker-dir "$B/models/bge-reranker-base"` 在上述联合定位后，对同一来源的原文区间做交叉编码器重排。首轮固定最多 160 对查询和区间，共用原始来源排名、证据预算、官方模板和评分。120 道开发配对上，候选为 117/120，原生 BM25 为 118/120。EventQA 的冻结留出结果沿用已验证的完整来源候选。 [区间重排开发报告](memoryagentbench-eventqa-span-rerank-dev-v1-report.md)

ICL 的原生 RAG 模板要求返回 `label: <数字>`，官方 README 说明严格 exact match 会将该带前缀格式判错。保留 `official_memoryagentbench.py` 原始官方结果，并可对完整回执使用 `memoryagentbench_label_diagnostics.py --upstream ... --dataset ... --config ... --panel ... --receipt ... --output ...` 生成独立诊断。诊断只解析整行的官方声明数值格式，调用同一官方 `calculate_metrics`，不修改答题、正式判分或 SOTA 验收口径。

长文理解的 `InfBench_sum.yaml` 含官方 `infbench_sum_eng_shots2` 完整 100 个摘要问题。使用对应 `Long_Range_Understanding-00000-of-00001.parquet`，`--official-full --split holdout`。`SummaryJudge` 调用原生 `llm_based_eval/summarization_evaluate.check_metrics`、官方三种裁判提示、原生 JSON 解析及 F1 公式。适配器将官方批量请求逐条提交给当前模型网关，裁判 temperature=0.1、top_p=0.9、seed=42、4096 token、关闭思考；两臂相同。参考答案及 keypoints 仅在最终生成后评分。回执逐样本记录官方 F1、fluency、recall、precision、裁判响应和结果，主指标按共同有效样本计算平均 F1，独立于布尔准确率。

`--judge-max-tokens` 配置官方摘要裁判的输出上限，其他原生评分参数保持固定。所有裁判调用记录结束原因和实际输出 token 数；无法完成官方评分时保留实际裁判响应与重试记录。任何修改裁判运行配置的评估均使用独立回执，两臂采用相同参数。

首批 4096 token 双分片在 7 道已尝试题中无共同有效评分，保留 `memoryagentbench-infbench-summary-shard0.json`（SHA256 `6ba9c2936301b5d51099d7fabb60b8b3ec65a4a9088849aa60de68c68f284547`）、`memoryagentbench-infbench-summary-shard1.json`（SHA256 `d5feaab7df41fe7a53f8492f40b181725c532fd2ed82d279d433348d723a43d9`）。对固定失败回答进行相同原生评分复验，3 个裁判输出均正常结束，精度裁判使用了 3,436 个 completion token。坏回执原样冻结，重新使用 `--judge-max-tokens 8192` 跑 `memoryagentbench-infbench-summary-v2-shard{0,1}.json`，两臂共同的 100 道原始面板、生成模型、生成提示、评判提示和公式均保持同一协议。该上限调整用于诊断评分可靠性；实际评分有效率以新回执为准。

长文本可通过 `--shard-count 2 --shard-index 0`（另一个进程用索引 1）分片，重复上下文指纹归入同一进程。完成后运行 `merge_memoryagentbench_shards.py --panel "$B/receipts/memoryagentbench-infbench-summary-full-v1.json" --split holdout --receipt "$B/receipts/memoryagentbench-infbench-summary-shard0.json" --receipt "$B/receipts/memoryagentbench-infbench-summary-shard1.json" --output "$B/receipts/memoryagentbench-infbench-summary-transfer-v1.json"`。合并器校验所有分片、同环境运行协议、冻结题身份，以官方逐题 F1 计算配对均值、差值和以原始上下文为单位的固定种子 bootstrap 区间。少于 100 道共同有效不能结算正式轮次。

8192 token 轮在完整 100 道题上保留了 200 份原始答案，两个分片各有 49 道共同有效评分。`replay_memoryagentbench_summary.py` 接受原始完整分片回执，校验相同环境、面板及官方资产，使用 `response_format={"type":"json_object"}` 对全部原答案重判。原生三个裁判提示、模型配置和 F1 公式继续使用。每个分片写入独立回执，记录其答案来源指纹。续跑时保留已取得的有效判分，合并器继续执行至少 100 道共同有效题的门槛。

```sh
U="$B/upstream/MemoryAgentBench"
PYTHONPATH="src:$B/memoryagentbench-deps:$B/arena-deps" "$B/venv/bin/python" \
  benchmarks/replay_memoryagentbench_summary.py --upstream "$U" \
  --config "$U/configs/data_conf/Long_Range_Understanding/InfBench_sum.yaml" \
  --dataset "$B/data/memoryagentbench-7ea06698/Long_Range_Understanding-00000-of-00001.parquet" \
  --panel "$B/receipts/memoryagentbench-infbench-summary-full-v1.json" \
  --answer-receipt "$B/receipts/memoryagentbench-infbench-summary-v2-shard0.json" \
  --output "$B/receipts/memoryagentbench-infbench-summary-json-shard0.json"
```

两个 JSON 重判分片均取得 50 道共同有效题。 复核时可以向合并器追加 `--regrade "$U" "$C" "$D"`，其中 C 和 D 为该轮官方配置和数据文件。正式合并须同时传入 `memoryagentbench-infbench-summary-json-shard0.json` 和 `memoryagentbench-infbench-summary-json-shard1.json`，输出 `memoryagentbench-infbench-summary-json-transfer-v1.json`。14 服务器用原生评分器和保存的裁判输出复算了全部 200 份判分，各项指标与回执精确一致。 [InfBench 迁移报告](memoryagentbench-infbench-summary-transfer-v1-report.md)

## 2026-12-12 补查与搜索开发协议

OmniMemEval 对话开发对照冻结于 `74ec3ff6eb002098c85cc5e855fc29e48b2956ee`。按上方远程入口选择原始 LoCoMo 或 LongMemEval-S 数据和各自的冻结题单，使用相同的 E5 和 BGE，分别写入 `omni-locomo-planned-rerank-dev-v1.json` 和 `omni-longmemeval-s-planned-rerank-dev-v1.json`。两者均追加以下参数。

```bash
--baseline hybrid-rerank --candidate hybrid-planned-rerank --split dev \
--count 120 --budget 48000 --limit 160 --concurrency 1 \
--reranker-dir "$B/models/bge-reranker-base"
```

只在候选臂启用通用 ModelPlanner。首轮提供最多 8 项、每项前 512 个字符，最多补查一次。规划与回答共用 qwen38_27b_junlian_tp4，规划关闭思考、最多输出 512 token。回答及评分使用原始上游逻辑。除准确率外，按 recall_stages 中 resolved 的出现次数核对补查比例，按 context_sha256 检查实际输入是否变化，同时披露失败和耗时。保留不补查以及结果相同的题，严禁仅报告补查获益子集。

MemoryArena 渐进搜索在 `a6dbc864a5dddd1e11a037131e362003b9e63c40` 核验了受限预算冒烟两臂的原生日志和裁判。开发组中 10 个步骤全部获得原生判分，双方 PS 和 SR 均为 0。BM25 和 BestMemory 分别有 170 与 103 次 Agent 调用，各有 17 次压缩早期工具结果，最大实际输入 211495 和 201028 token。冒烟回执 SHA-256 为 `a8ac239822d6401a0389001c0965d38f224b6da496c1d94fc7b60a63b6520eee`，单组不计作正式轮次。

旧研究开发轮沿用同一代码和传输策略，去除 --smoke，使用 `--baseline bm25 --memory-profile span-coverage --split dev --shard-count 2 --shard-index N`。N 为 0、1，输出各为 `memoryarena-search-bm25-spans-budget-dev-shardN.json`。开发 110 组，预留 111 组，两侧 native_id 无交集。[开发复测与原件复算](memoryarena-search-spans-dev-report.md)覆盖 108 个共同有效组，保留两次超时。旧答案提取规则与官方不同，应使用原版本复核。

### 24 的 FactCon 共享模型开发轮

以下命令适用于已登记 Qwen 预设的 `21eada99` 及使用同一预设版本的检出。新轮次锁定 `qwen38-27b@1.0.0`，需要与其他面板共用装配时同时传入相同的 [`--candidate-freeze` 清单](README.md#锁定跨任务的官方-advanced)。以下历史结果继续使用原提交的 Advanced 和当时的配置指纹。

`6883665` 将 MemoryAgentBench 接入共享 Conan 向量、alime 重排和 Qwen 准入。两侧使用同一官方分块、题单、答题模板、模型和判分，BM25 按原生词法排序运行。Advanced 经公开 SDK 写入 SQLite 和正文文件，在运行目录保存向量收件、实际交付、答题请求和分阶段延迟。官方输入是匿名文档，写入时保留此属性。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --root "$FACTCON_ROOT" --panels factcon-sh262k --tier l2-3 \
  --candidate-preset qwen38-27b@1.0.0 --auxiliary-config "$AUXILIARY_TOML" \
  --generation-gate "$GATE" --jobs 1
```

将面板改为 `factcon-mh262k` 可复跑多跳。三个路径变量均使用评估主机上的绝对路径。资产根为 `$B/receipts/mab-24-runtime-Xp7aqtFR/root`。两轮各读取一份完整 262K 历史，分别新增 1,761 个向量片段。各自的 `profile` 处理器确实运行，形成 0 条记录，三次召回交付均为原始文档证据。参考答案只在评分与离线核验阶段使用。

| 开发面板 | Advanced | BM25 | 胜 / 平 / 负 | 候选召回 P50 / P95 / P99 | 准备历史 | 总墙钟 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 单跳 | 1/3 | 2/3 | 0 / 2 / 1 | 1.61 / 1.65 / 1.65 秒 | 34.09 秒 | 67.01 秒 |
| 多跳 | 0/3 | 0/3 | 0 / 3 / 0 | 1.95 / 2.09 / 2.09 秒 | 33.64 秒 | 204.10 秒 |

单跳独负题和多跳两道共同错误题的 Advanced 交付中能定位参考答案字串。词面命中只说明答案字符串出现在上下文中，是否交付了完整支撑关系仍需检查。完整形成候选已用 `--candidate-factory examples.evaluation_candidate:complete_with_shared_reranker` 在同一多跳开发题单启动，输出为 `$B/receipts/manual-qxchyJ34/run`。

`02cea32` 按冻结的辅助模型清单复算收件，并从逐题归档重建原生答题请求。单跳 `$B/receipts/manual-f6D7GGO5/run` 与多跳 `$B/receipts/manual-eUK1Juwl/run` 均复核六个原生判分和三份 Advanced 归档请求。资产目录中的 `factcon-sh-advanced-native-audit.json` 和 `factcon-mh-advanced-native-audit.json` 的 SHA-256 分别为 `65a464556be4e774d4e4cd4f7312e5a5f9c0e3af3aae01e86c93af00b5d4bbfb` 和 `ddd0b1a3a21ff8316b41a67d3519c3e251796aef4e35fefbb240cf16ad0859e6`。篡改归档温度字段的副本被复核器拒绝。24 的 89 项评估契约通过。三题各来自同一历史，尚未进入独立历史验证。

24 已恢复锁定的 `agentmemory@0.9.29` 与 `iii@0.11.2`，通过 `OPENAI_EMBEDDING_BASE_URL`、`OPENAI_EMBEDDING_MODEL` 和 `OPENAI_EMBEDDING_DIMENSIONS` 接入同一 Conan 实例。隔离回环探针用原生适配器成功写入 3 条合成事实，在召回中命中目标来源，核验 3 次写入向量和 1 次查询向量的实际响应为 `Conan-embedding-v1-0`、1792 维。验收原件为 `$B/receipts/agentmemory-24-native-r79rJM1f/conan-smoke/smoke.json`，SHA-256 为 `2058eb2bd764b55ddc0619c97a99e9a5d2fb596d1f26525eae5ccf976124c383`。同目录保存 `shared-native-probe.py` 和锁定依赖。此轮只验证原生接线，正式题单的竞品答题分开登记。

### 24 共享 Conan 的原生 agentmemory 配对

`aad5a4c` 将 agentmemory 0.9.29 接入统一评估入口。评估器核对 Node、iii、原生 worker 和依赖锁文件的指纹，启动本轮独占的回环服务及数据目录。两侧读取同一完整历史，共用 Conan、Qwen 答题及原生判分，交付上限为 160 条和 48,000 字符。原生适配器按编号解析事实，形成使用 `noop` 模式，原生召回无重排。Advanced 使用统一装配及 alime 重排。两侧实际返回的答题模型身份都写入回执。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --root "$FACTCON_ROOT" --panels factcon-sh262k --tier l2-3 --rotation 2026-W51 \
  --candidate-preset qwen38-27b@1.0.0 --auxiliary-config "$AUXILIARY_TOML" \
  --factcon-agentmemory-runtime "$AGENTMEMORY_RUNTIME_DIR" \
  --generation-gate "$GATE" --base-url "$MODEL_ENDPOINT" --jobs 1
```

四个路径使用运行主机上的绝对路径。现有运行依赖在 `$B/receipts/agentmemory-24-native-r79rJM1f`，根目录须含 `node/bin/node`、`bin-musl/iii`、`install/package-lock.json` 和安装后的原生包，支持的指纹见 `benchmarks/factcon_agentmemory.py`。原生服务在每轮的 `native-agentmemory-*` 目录保存状态、进程日志和写入、召回阶段的向量收件。向量回执仅保存模型、维数、响应数量及阶段标识。运行结束后用同一检出版本的 `benchmarks/replay_screen_grades.py --root "$FACTCON_ROOT" --run-dir "$RUN" --panel factcon-sh262k` 离线核对双方归档的实际请求、原生判分及共享向量收件。

24 使用新版入口通过隔离接线预检。由真实端点验证三次写入及一次检索，篡改收件的拷贝被拒绝。单跳三题轮目录为 `$B/receipts/manual-eSAem89E/run`，已开始按原序写入 18,332 条编号事实。该题单与 BM25 小样相同，只有一份已暴露历史。`60ce11c` 修复原生竞品的报告字段，旧提交的在跑批次已安排用修正版做独立收尾。24 在包含报告回归用例的 `998c11d` 上通过 89 项评估契约。


24 的传输恢复和单跳 32K 复验见本节末尾。

`998c11d` 允许任意遵守运行目录契约的宿主工厂使用共享辅助模型。在该历史提交的命令中，把当时的 `--candidate-preset advanced` 换成 `--candidate-factory examples.evaluation_candidate:session_evidence`，并省去 `--factcon-agentmemory-runtime`，与 BM25 重新配对。当前轮输出为 `$B/receipts/manual-mQ7c5l0c/run`。会话证据装配有在线 Qwen 选材，不启用 alime。此前的 93/100 属于不同的向量配置、证据条数及同一已暴露历史，详见[历史回执](memoryagentbench-factcon-session-compose-transfer-report.md#超时恢复后的-100-对结算)。

会话证据装配在 3/3 个共同有效配对中正确 3 题，BM25 2 题，1 胜、2 平，差 +33.33 个百分点。与此前同题单、同预算、同 Conan 及 Qwen 的 Advanced 跨批次比对为 3/3 对 1/3，2 胜、1 平。交付中位数从 41,381 缩至 201 字符，在线召回 P50/P95/P99 从 1.61/1.65/1.65 秒变为 20.70/35.86/35.86 秒。候选一次性准备历史 39.03 秒，逐题追加一次在线选材，选材阶段 P50 为 19.86 秒。报告记录候选有一次答题额外尝试。首 Token 未记录。复核重建三份候选请求并复算六个原生判分，`factcon-sh262k.native-review.json` SHA-256 为 `9b77e052ce1483cc6774838879a9a2fa09f8cbffa046b9bd122e281f99691cda`。

本次跨批次比较同时改变了检索分块、关联选材、排序和组装，需用单因素消融定位质量增益。已在同一 SDK 工厂启动 LoCoMo 五题跨场景对照，沿用已复核的原生题单和 Counterparts 发布上下文重答，目录为 `$B/receipts/manual-QzkM7it7/run`。两轮都属于公开开发验证，会话证据装配保留为可选候选。

同一 FactCon 题单随后复测只移除 `session_shortlist` 的配置。逐项比较生效装配，只有 `recall` 绑定发生变化。两个批次共用题单、来源、辅助服务、答题配置和原生评分。以含模型选材的会话证据为参照，移除后正确数为 2/3 对 3/3，0 胜、1 负、2 平。新一轮 BM25 为 2/3。在线模型选材从 3 次降到 0 次，召回 P50/P95/P99 从 20.70/35.86/35.86 秒降至 1.22/1.36/1.36 秒，交付中位数由 201 增至 4,593 字符。两臂的报告均包含网关等待。本轮路径为 `$B/receipts/manual-cU7anrhZ/run`。独立复核 3 份候选请求和 6 个原生判分，`factcon-sh262k.native-review.json` 的 SHA-256 为 `29f0bb755cdf818ed1dbd7460b72ca34f1203fc4d5fa1f9d5b302c07aeeb81ef`。

只移除在线模型选材时，将以下 TOML 通过 `--candidate-config` 传给同一个 `session_evidence` 工厂。

```toml
[bindings.recall.dependencies]
passage_filters = ["links"]
```

`55698d9` 允许用共享 alime 服务代替生成式选材，在同一已获准片段集合上进行一次交叉编码并保留原文区间。沿用同一 CLI、题单及宿主工厂，通过以下 TOML 替换 `shortlist` 插件，保留 `session.passages` 及其余召回和组装配置。候选保留 `cross_encoder.passages` 的通用默认参数。回执为 `$B/receipts/manual-PZ2LY1YA/run`。[插件契约](../docs/guides/retrieval.md#在命中范围内提取关联片段)

```toml
[bindings.rerank_service]
plugin_id = "host.scorer"

[bindings.shortlist]
plugin_id = "cross_encoder.passages"

[bindings.shortlist.dependencies]
scorer = "rerank_service"
```

交叉编码候选完成 3/3 个有效配对，正确数 3/3，BM25 2/3。原生成式选材在相同三题上也是 3/3，零胜零负。交叉编码候选实际收到三次 alime 响应，召回不调用生成模型。召回 P50/P95/P99 为 1.79/1.85/1.85 秒，三项均包含在线辅助服务时间。交叉编码候选交付 35 条原文。`factcon-sh262k.native-review.json` 已核查三份候选请求和六个原生判分，SHA-256 为 `2c7f1a612cbddf29ba005b6c9f4ce9cdbea7edd643fbed8de8227ff9399ece40`。SDK/HTTP 257 项及评估契约 89 项在 24 通过。

LoCoMo 的生成式选材和交叉编码选材均有 5/5 个共同有效配对，正确数分别为 3/5、4/5。Counterparts 的公开上下文同模型重答及同题历史 Advanced 均为 5/5。交叉编码比生成式选材多答对一题，比历史 Advanced 少答对一题。本轮交叉编码候选的在线召回 P50/P95/P99 为 0.71/1.74/1.74 秒，收到五次重排响应，召回生成调用为零。`$B/receipts/manual-qRSQWFP3/run/locomo.native-review.json` 核对十份上下文、十次原生判分和二十个实际生成收件。当前各轮来自公开开发历史，独立留出仍待验证。

从三轮已复核回执重新查验六条官方标注原话。Advanced、生成式选材、交叉编码选材均在融合召回中命中六条，进入组装候选的分别为 6、4、3 条，实际完整交付分别为 6、0、0 条。交叉编码独错题的两条标注原话在融合召回时均在，进入组装前均被淘汰。本次统计区分原话逐字可见与部分引用，结论限于当前五题。诊断脚本与三份回执在 `$B/receipts/locomo-shortlist-attribution-VEOS9UV5`，其中交叉编码覆盖回执 SHA-256 为 `b517c0c2fd28d584183822894f6166677dc4d98938fb5395ecd22cee82c2ffc1`。

复用已有的 `long_source.passages` 选项，将 `links` 和 `session_shortlist` 分别绑定为其 `delegate`，各阶段沿用此前宿主配置中的 `min_chars = 2400`。这会让短原文保留已核验区间，长原文仍可由过滤器缩小候选范围。两段过滤分别依据本阶段的实际可用字符数，不读取题型或标注。只改变片段过滤器装配，使用相同 SDK 工厂、题单、模型与预算启动 LoCoMo 复验。回执为 `$B/receipts/manual-eUlG4EMu/run`，TOML 在 `$B/receipts/locomo-long-source-routing-1Lp3Fgz1/session-cross-encoder.toml`，SHA-256 为 `cc83a520200b6e98b6436b57c0c6eea6ff355b45e849b4dbed53db2631949163`。

此装配完成 5/5 对，候选与 Counterparts 发布上下文重答均为 5/5。相对不区分来源长度的交叉编码选材，候选 1 胜、0 负，与同题历史 Advanced 持平。6 条标注原话均完整交付，包括原先错题在组装前丢失的两条。召回 P50/P95/P99 为 0.54/0.75/0.75 秒，调用向量 80 次，召回生成及重排均为 0 次。共核对 10 份实际答题上下文和 10 次判分，`locomo.native-review.json` 的 SHA-256 为 `e89c86af0fb94d5dd7002bcad6585f9b784eafe398a2b9c4b85b1774341ab947`。原话诊断回执 `$B/receipts/locomo-routed-attribution-TrCKKuP3/long_source_only.json` 的 SHA-256 为 `822c0035ef843267b8aa8c03e332458b63dd6e0385444dad71a0240a2892cd31`。此次收益来自已用开发题。已把同一 TOML 用于 FactCon 原生三题检查长文档路径，回执为 `$B/receipts/manual-yIZRsDh1/run`。

FactCon 三题结算为候选 2/3、BM25 2/3，候选 1 胜、1 平、1 负。与未加范围限制的交叉编码选材 3/3 相比，少答对一题。首轮均选出 64 个片段，第二个过滤器三次均放弃选择，重排实际收件为零。三次最终证据与移除精排的回执逐条相同。在线召回 P50/P95/P99 为 1.23/1.67/1.67 秒，历史准备为 34.32 秒，总墙钟 132.04 秒。用官方评分器复核六个原生判分和三份实际候选请求，复核文件在 `$B/receipts/factcon-routed-audit-Ss4O25qR/factcon-sh262k.native-review.json`，SHA-256 为 `7508c2e709d8b4bf8bbb543f617bac46927fc47843ea8f2b0b8fb024249aa8a8`。

`5457a18` 为第二轮加入可选的正文长度判定。以下覆盖仅改变 `long_shortlist` 的长度依据，原有的 `long_linked` 仍按本阶段可见字符量判定。长度来自已核验来源，精排获得的仍是上一阶段交出的原文区间。

```toml
[bindings.long_shortlist]
plugin_id = "long_source.passages"
options = { min_chars = 2400, length_basis = "source" }
dependencies = { delegate = "session_shortlist" }
```

将该配置和本节其余绑定传给 `--candidate-config`，配合 `examples.evaluation_candidate:session_evidence`。先复验原开发配对，FactCon 使用 `--panels factcon-sh262k --tier l2-3 --rotation 2026-W51`，LoCoMo 使用 `--panels locomo --tier l2-5 --rotation 4` 和同一 Counterparts 归档。24 的目录分别为 `$B/receipts/manual-mXiIWbQ6/run` 和 `$B/receipts/manual-bYNZM0Qb/run`。共用配置 SHA-256 为 `818d42ba3aa36ce6cf15509987d256b215f3d5e327d1c97609c6597638b36eb5`。同机 257 项 SDK 与 HTTP 测试通过，修改文件通过 Ruff。两项为已暴露开发题，保留独立复验要求。

同一配置的两轮均已结算。FactCon 单跳候选 **3/3**、BM25 **2/3**，相对阶段阈值版 **2/3** 恢复一题。三题各收到一次 alime 重排，每次 64 份片段，未调用召回生成。交付上下文和引用与全局精排的三题逐字一致。历史准备 33.05 秒，在线召回 P50/P95/P99 为 2.27/2.68/2.68 秒，自召回到答复完成为 37.74/52.47/52.47 秒。独立复核三份候选请求、六个原生判分，原件 `$B/receipts/factcon-source-length-audit-vVD8spAG/factcon-sh262k.native-review.json`，SHA-256 为 `4e7ac6dc4611aca2196eb90d95ede2b9c94d82eb78492b29df43179a2e39ec02`。

LoCoMo 候选 **4/5**，Counterparts 发布上下文重答 **5/5**。与上一轮保留短原文的 **5/5** 候选相比，五题的入模上下文与引用均逐字相同。唯一正确性翻转题在同一上下文上生成了不同回答。向量收件 80 次，重排与召回生成均为零。在线召回 P50/P95/P99 为 0.72/1.20/1.20 秒，自召回到答复完成为 18.58/56.98/56.98 秒。统一入口复核十份上下文、十次判分和二十个生成收件，`locomo.native-review.json` 的 SHA-256 为 `8f4a55670da784f9c8412e4997d992191e61bd572f4ee34068e4b81b88f1ddc4`。两轮首 Token 均未由原生协议采集。

配对交付摘要在 `$B/receipts/source-length-paired-delivery-9sdd6dn0`。另对既有 LoCoMo 120 题开发批的八份历史做只读核对，4,850 份原文的最大长度为 479 字符，零份达到 2,400 字符的阈值。此项仅验证这些历史上的分流条件。回执 `$B/receipts/locomo-source-length-audit-ihn42445/lengths.json`，SHA-256 为 `78d8714af9087c08946a4a4483b17147b3bca0508f3df4bd955f34a2da39d5bc`。当前证据支持可选装配的局部效果，Advanced 默认继续使用已冻结的组合。

`e90dc39` 将归档中的答题和裁判请求重新构造，与实际网关收件的请求摘要比较，并将两轮候选按最早分叉阶段汇总。在同版本评估入口下对旧回执传入 `--compare-receipt`，同时保留 `--configured-development`、同一原生题单、数据和归档参数。24 的五题比较确认五个答题请求摘要逐个一致，两题回答变化并产生一处判分退化，另有一题在相同裁判请求下响应变化、分数维持。两轮合计复核 20 份上下文、20 次判分和 40 个成功网关收件。原件 `$B/receipts/dialogue-request-audit-toTx8Ugh/comparison.json`，SHA-256 为 `acb0b748157d10ec278c9f5a2b74d9a0bf82170666971164da946bd476cc56b7`。

FactCon 多跳使用同一个配置完成三对，与 BM25 均为 0/3，三题均有实际精排。换用其他已结算的同题装配，当前 Advanced 的最终交付中可定位两道题的参考文字，两道仍然答错。把 `support.passages` 作为 `long_shortlist` 的委托，并将其 `anchor_filter` 指向 `session_shortlist`，可在不增加重排请求的情况下补回首轮已许可的关联片段。在 24 以只读快照重放三道单跳和三道多跳原交付，原配置六份上下文、引用均逐字一致。开启补充后保留全部原引用，每题增加 7 至 10 个来源引用，多跳三题原本缺失的参考文字仍未恢复。所有设置在召回前冻结，参考文字仅在诊断阶段统计。该分支不追加原生答题。配置、脚本与回执在 `$B/receipts/factcon-support-after-shortlist-2x5AGMtc`，`diagnostic.json` 的 SHA-256 为 `67333ca35b9a011ef88d81cd97070fe02187a3618fbe09ac1dc19fe7e8a6dd33`。

旧 agentmemory 配对 `manual-eSAem89E` 实际 1/3 对共同有效。题单顺序核对确认两道错误均在候选先执行时触发。旧评估器候选的本地追踪上下文变量覆盖了原生向量收件函数，导致竞品下一臂在召回阶段抛出 TypeError。`061631f` 修复，沿用冻结候选和题单在 24 的 `$B/receipts/manual-IIzrp1bj/run` 从空状态重跑。保留原始失败回执。

修正版的 FactCon 单跳 262K 全部 3 个配对有效，Advanced **1/3**、原生 agentmemory **3/3**，0 胜、2 负，来自同一份已暴露历史。原生竞品按顺序写入 18,332 条事实，记录 3,919 条被替代事实，三题交付分别 7,715、7,500、5,772 字符。Advanced 的实际交付范围为 41,020 至 41,789 字符。24 从冻结题单、原始响应和持久化上下文独立复核了六个原生判分。原回执 SHA-256 为 `562297ded5fa022d5b072c72cc61ed274293639478bee5e862b099c0e1ca65e5`，复核在 `$B/receipts/factcon-native-agentmemory-audit-EGifbPdL/audit.json`，SHA-256 为 `ae2dbf9680c2b0a82a732917bfdd9f6821f7d94e08c08f871385af8e849fe1a9`。

已有长来源片段方案在同三题的另一轮对照中得到 **3/3**，BM25 为 **2/3**。其原生设置和实际交付来自该轮回执。现冻结当时的 TOML 摘要 `818d42ba3aa36ce6cf15509987d256b215f3d5e327d1c97609c6597638b36eb5`，在 24 的 `$B/receipts/manual-oZbxKzeM/run` 用 `--tier dev-pool` 启动 100 题的原生 agentmemory 配对。仍使用相同共享 Qwen、Conan 及候选的 alime；原生竞品的原有召回流程没有重排。该面板继续按一份公开开发历史报告。

100 题公开开发轮已结算并独立复核，**100 个共同有效配对**来自一份已接触的完整历史。长来源片段候选为 **93/100**，agentmemory 为 **69/100**，差 **+24 个百分点**，28 胜、4 负、68 平。复核重建 200 份原生答题交付和 200 个判分，核对原生对照 18,332 个形成向量和 100 个召回向量。候选有 156 次向量收件和 100 次 alime 重排收件。双方答题分别有 106、100 次尝试或调用。候选在线召回 P95/P99 为 1.99/2.23 秒，原生 agentmemory 为 1.56/2.04 秒。整轮用时 6,167.90 秒，首次准备同一历史约 748.36 秒。非流式协议未采集首 Token。

独立按大小写和词元边界归一后的字面命中诊断表明，候选对 100 题均在实际交付中匹配参考文字，其中七题仍答错。原生 agentmemory 的交付中有 98 题匹配字面参考，31 道错题中有 29 道属于这 98 题。字面存在无法判定交付支持的是最新状态还是冲突版本。下一轮使用时间范围和证据依赖诊断两侧剩余错误。

原件在 24 的 `$B/receipts/manual-oZbxKzeM/run`。其 `factcon-sh262k.json` SHA-256 为 `141d7cb3ef0fc181dfbeec2b2f032e51af76c01cb41abe0cabefbd353e376253`，`factcon-sh262k.native-review.json` 为 `a288186e17c607b72f7ac3e0d035944a5bddb0848e6e4b14a3b051d6e48a2399`，`factcon-literal-diagnostic-100.json` 为 `9c8af474fdcfe92cf32a20b2933f7e156553ce83504a1b673de3650957a0ac1d`。本轮为会话证据工厂加冻结 TOML，独立复验和跨任务回归尚未完成。

#### 复查单跳候选的七道错题

从已归档的完整原文和实际提交正文复查七道错题。三题的参考答案对应较小序号，候选回答符合题面要求的最新序号。两题交付了同实体同关系的新旧值，但回答选择较早的值。一题返回的字符串是完整参考答案的前缀，网关报告到达原生 10 Token 输出上限。另有一题的标题缩写带句点，分段把实体前缀和该条序号一并截掉。正式评分和 93/100 回执保持原判。样本级诊断文件 `factcon-seven-error-audit.json` 的 SHA-256 为 `0a8620f9fe0c426ed335fb22f6c15dc4bf471bc0b2ee7c0bc66ad298b0d1afaf`。

`9c5384d` 为 `linked.passages` 提供[可配置缩写保护](../docs/guides/retrieval.md#仅对长来源运行筛选器)。在同一历史的 100 个原生问题中，从可见问题文本选取带普通英文头衔缩写的一题，并按固定摘要抽七个控制。24 使用原 SQLite 和向量索引的独立备份，保持预算、检索配置和共享 Conan/alime。基线八题逐字复现原交付，启用缩写保护后一题恢复两条带完整实体名称和原编号的事实，七个控制交付保持逐字一致。真实 Qwen 以同一模板、同一 10 Token 上限、交错臂顺序重新回答该题三次，原装配 **0/3**、启用后 **3/3**，均正常结束。一题未变化的回答控制两侧各答对一次。三次重复来自同一个问题。缩写保护仍为可选，不合并到历史 100 题成绩。

24 原件存于 `$B/receipts/factcon-abbreviations-1GpDdSjW`。`title-recall-paired.json` SHA-256 为 `78e15ed17b0c226e6af9506b9a2132c9bb625fb32a5de1d988101b1330aa38e2`，`title-answer-paired.json` 为 `8299b57b0076daac184676b9ec17503bf81ebfcb9b3d5f5d3cd4dc1e4aaa1430`。24 通过 264 项 SDK/HTTP 测试及 95 项评估契约。

按单跳 93/100 当时冻结的同一个工厂和 TOML，24 已启动多跳 262K 的 100 题开发配对。两臂继续使用同一 Qwen、Conan 和官方评分，候选继续使用 alime。运行在 `$B/receipts/factcon-multihop-native-hmpDq7wG/run`，缩写保护配置保持冻结单跳时的缺省值。与单跳 262K 的官方数据比较，历史字节和 SHA-256 完全一致，任务查询为多跳，因此报告为同历史的任务迁移证据。仍需独立历史验证。

#### 显式事实更正的答题诊断

`bdd0c40` 引入可选的 `fact.resolve.compose`。常规召回和结构化事实查询可使用同一冲突规则。召回只处理已经通过范围校验并进入排序的单断言事实版本，原始证据仍可读。详见[配置及持久化验证](fact-evolution.md#在常规召回中解析可见事实版本)。

复查单跳开发历史中两道明确选错旧值的题，题序 9 和 67。两题原上下文均已完整给出新旧事实。按原文可见序号显式构造纠正关系，先通过真实 SDK 确认淘汰的引用，再从归档上下文各移除一条旧陈述。其余上下文、题目、Qwen、原生模板、10 Token 上限和评分保持一致。按轮轮换两臂先后，每题三轮，两题均为 **0/3 → 3/3**，12 次生成全部收到预期模型的正常结束响应。两道题来自同一份已接触历史，正式单跳结果保持 **93/100**。这次只验证已知纠正关系的作用，尚未验证从原文自动识别关系的准确率或跨历史增益，Advanced 默认继续沿用。

24 原件位于 `$B/receipts/fact-recall-resolution-XWgQBfse/`。`corrected-context-pair.py` 为复跑入口，须在 `bdd0c40` 的源码环境中运行，并沿用本轮授权网关。`fact-current-answer-pairs.json` 的 SHA-256 为 `e35270bc1d060fbefd28fa8f6c9dc3313cd8ad9005028c0ccbf59dd5e61ec23e`。

#### FactCon 32K 原生向量收件的传输恢复

同一 32K 单跳题单在 `qwen38-release-dev-PdQ7P2qT/factcon-sh32k` 及其 `retry-01/factcon-sh32k` 的两轮形成均失败。每轮有 **2,310** 次原生竞品请求，**2,308** 次收件符合 Conan 响应身份及维度，另 **2** 次为 `RemoteProtocolError`。失败发生在不同位置，两轮均留存原收件，没有共同有效的原生答题分数。

`2385ea95` 将竞品向量代理移到共享的受限传输重试逻辑。允许一次相同载荷的重试，收件记录原传输错误类型、尝试次数及请求摘要。HTTP 失败、收件模型不符与维度不符直接报错。24 使用固定的 agentmemory 0.9.29 和真实 Conan 做了三个工程探针。首次传输断开时，写入和召回各成功恢复一次，均收到一条 **1,792** 维 `Conan-embedding-v1-0` 向量，召回命中合成事实。连续两次断开的写入被原生收件校验拒绝。探针耗时 **20.71 秒**，149 项评估契约通过。

探针原件在 `$HOME/best-memory-eval/receipts/factcon-transport-retry-Vx90teJ3`，`probe.json` SHA-256 为 `29de08d4085f5654e025a72bfa8c8f73c11d2088f2c4a3a457bfc8b4afe9bc50`。独立目录 `$HOME/best-memory-eval/receipts/qwen38-release-dev-PdQ7P2qT/transport-check/factcon-sh32k` 用原题单完成同环境 Qwen 与共享 Conan 的原生重跑。候选使用 `qwen38-27b@1.0.0`、alime 和 **48,000 字符、160 条**上限。24 独立核对竞品 **2,310/2,310** 条形成及 **100/100** 条召回收件。形成无重试，召回出现一次传输重试且有效恢复。两臂各 100 份答题及共 200 个原生判分复算通过。

统一预设 **37/100**，原生 agentmemory **83/100**，**6 胜、42 平、52 负**，差 **−46.00 个百分点**。两臂分别有 **46／5** 次触及原生 10 Token 输出上限，52 道仅竞品得分的题中 39 道候选触顶。候选的在线召回 P50／P95／P99 为 **3.45／7.22／14.85 秒**，其中重排 P95 为 **6.61 秒**。两臂的入模正文中位数分别为 **34,462／6,240** 字符。首 Token 未测，整轮实测 **72.68 分钟**。本轮 100 对来自一份完整公开历史，之前写入的同题前缀和选配消融不重复累计。候选本轮低于项目指定的原生主对照。

独立复核 `factcon-transport-retry-Vx90teJ3/factcon-native-replay.json` 的 SHA-256 为 `a1763efc76241c79a4134a16f2f3e6be714c84441485f07cdbece97ccf0702d6`，正式运行回执 `factcon-sh32k.json` 为 `96d499216813d2bd72687a2317b00e894ce28a996643a374e8e245e03fe602e5`。

用相同的原生复核器加 `--reference-coverage` 复算实际交付的连续原文。候选 **82/100** 道呈现参考字面，其中 **45** 道仍答错，**31** 道触及输出上限。原生竞品为 **100/100** 道呈现参考字面，其中 **17** 道答错。竞品独胜的 **52** 道题，候选有 **36** 道已交付参考字面，另 **16** 道未交付。参考字面只用于定位后续证据适用性和作答问题，召回和答题仍未读取参考答案。复核存于同目录的 `factcon-reference-coverage.json`，SHA-256 为 `baa3bd3806a5494c6343bba44de3c8554f6bb1a2c5d656a9349730870d53fb30`。

两轮预设配置摘要一致。旧 SDK 的实际装配为 `19b2ad7fc2553755a0ea2ed4e0d1679ffd080db651cda897cffd5be473d96169`，新 SDK 为 `3213178270eb0f9feda859851c6e01c6838feeca568a0f14cdadcc9fa0561784`。三个绑定的实现摘要改变，分别是共享辅助模型、预算组装和长原文溢出处理。该轮是同题单的新冻结批次，成绩单列，独立于原发布批次的覆盖统计。正式留出封存。

### FactCon 原生 agentmemory 对照

#### 多跳 262K 的短答诊断

24 的多跳冻结轮已完成原生 agentmemory 的 18,332 条事实写入。前 36 题开发快照里，使用与单跳相同的长来源片段 SDK 装配与原生 agentmemory 对照，双方各答对 1 题。保持官方 10 个输出 Token 上限、关闭思考的 Qwen 和原生上下文，长来源候选有 29 次触顶，原生 agentmemory 有 33 次。原文呈现中按完整词边界可匹配参考答案的题分别为 12 和 16；其中分别有 10 和 15 题仍然触顶。字面命中只定位终点文字，无法证明已交付完整关系链。

对该开发前缀的五题做单因素诊断。在原始系统消息末尾附加通用简答格式要求，保持每臂原始上下文、题面、模型、10 Token 上限及原生评分。原样重放两侧正确数各为 **1/5**，附加格式要求后各为 **2/5**。两侧原样共有 6 次触顶，调整后 0 次触顶，另有两次正常结束但正文为空。100 题开发评估继续按冻结的原生协议执行。结果表明输出协议也影响这份多跳题的评分。后续仍需定位完整关系链的覆盖以及在独立历史上的任务收益。

原生开发轮尝试 100 题，有 99 对共同有效。长来源片段候选与原生 agentmemory 均为 **2/99**，2 胜、2 负、95 平。第 36 号从零计数的原生竞品请求在召回超时，未发出答题调用。候选和竞品合计分别有 84 和 87 份回答触及原生输出上限。候选在线召回 P50/P95/P99 为 1.35/1.76/2.79 秒。全部问题共用一份与单跳 262K 相同的开发历史。本轮只提供多跳任务迁移证据。

原件在 24 的 `$B/receipts/factcon-multihop-native-hmpDq7wG/run`。独立回放复核 199 个原生判分、199 份归档作答和原生竞品的 18,332 次形成及 99 次召回向量收件。回放结果 `$B/receipts/factcon-multihop-full-audit-iNupsO6f/native-review.json` 的 SHA-256 为 `c0a789b1d5608976956328b1e4a3e8f89b4de44184c614fdcc2d125147e46f0e`。

四题跟踪同时复核了原始编号事实和两侧真实入模正文。题 0 的候选有锚点和较旧的中间关系，双方都漏了更新的中间关系及末端事实。题 1 的两条新版本依据均已交付，候选正常结束时仍答错，竞品触及输出上限。题 2 的候选交付关系链的前两条，双方均漏了后两条，按最新编号追到的末端事实还与参考答案不同。题 6 的候选漏了起点到作品的关系，但命中新旧末端事实并答对。四题用于区分链条漏交、版本选错和答题失败，保持原生判分。有效正文长度中位数候选 846 字符，原生 agentmemory 6,643 字符。先验证现有关系扩展是否能补回缺失跳数和更新版本，再做同预算答题对照。审计在 `$B/receipts/factcon-multihop-evidence-YkjzYjNt/relationship-audit-v2.json`，SHA-256 为 `15da3cc1792f073211e1039d2c30a45bf0207888e64bb57ff5931048856105fc`。单独重开冻结竞品状态副本时，已成功的控制查询未得到可复核的召回，原轮仍按 99 个共同有效配对结算。

##### 多跳关联供给与精排范围消融

24 用原始持久化库的只读副本，按原配置逐字重建 12 题，覆盖四道已跟踪查询和八道相同历史中连续抽取的额外查询。原查询、授权、文档、48,000 字符预算与 160 条上限相同。独立只改一项配置，原样交付的参考文字连续命中为 5/12。重排保留 12→24 个片段后变为 6/12，12 份重排请求输入逐条相同并复用实际收件，入模正文中位数为 848.5→1,695 字符。保持片段数将关联跳数从 2 改到 4，或只把分词特征切到包含相邻词对，两项各为 4/12。字面覆盖只作诊断。

四道追踪题所需的 11 条关系事实全部进入授权原文候选，原装配第一次关联筛选后留 8 条，最终只交付 6 条。扩大精排名额使这 8 条都入模，首阶段漏掉的 3 条未恢复。四跳与相邻词对均使首阶段进一步降到 7 条。五道额外查询以冻结原生模板、统一 Qwen、10 Token 上限重答，原装配与扩大精排均为 **0/5**，0 胜、0 负，10 次均触及输出上限。实测约 2.89 秒，独立复核 10 个请求摘要、收件与原生判分。现有证据定位到关联候选供给和答案输出两处，维持现有装配。

复跑入口在 24 的 `$B/receipts/factcon-stage-recall-8Krc6X16/replay.py` 和 `answer_pair.py`，使用原 SDK `9c5384d` 与原配置摘要。该目录的 `stage-audit.json`、`native-shortlist-pair.json` 和 `native-shortlist-review.json` 的 SHA-256 分别为 `13c2d953024e76a324c9175afc4f9caf01ae9826d04ba8c018dcd6c08838028f`、`dfc8cf7d76f1e060a5dfba6a87624b0ad49f6d2d8a01e9ae52538001019252e4`、`11c2ef8e17742483949a558eb1def33e464aae7215075147c6b8a819ef189fe3`。相邻词对另行归档在 `$B/receipts/factcon-bigram-recall-JpXsP3Lz/stage-audit.json`，SHA-256 为 `dbe24bea8efd1d012dbbee4294b8c60da94ccc67b974db2ee851c78abd6e2576`。

同一批 12 题对现有的 `diversify_anchors`、`diversify_links` 做拆分消融，保持跳数、精排数量和最终预算。四道追踪题的 11 条原文关系，基线最终交付 6 条，分别启用起点多样性、关联多样性及两者同时启用时，各交付 5、9、8 条。关联多样性把参考文字覆盖从 5/12 提到 6/12，实际入模正文中位数从 848.5 降到 805 字符。只扩起点使两个追踪查询漏掉原有关系，关联多样性先进入后续重答。

用此前未参加逐题诊断的原生第 48 至 52 题做配对，基线与仅启用关联多样性均 **0/5**。十次均取得同一 Qwen 的响应，基线四次触及 10 Token 上限，候选三次。独立核验 10 份真实入模请求和原生判分，在线配对用时 3.43 秒。五题仍共用原来同一份完整公开历史。需要在能完整交付路径的查询上继续验证答题收益，当前配置保留选配。

12 题回放原件 `$B/receipts/factcon-diverse-bridges-vjASPllH/stage-audit.json` 的 SHA-256 为 `218a7d828b29b0cc059282cfdab1cb1ffdd18f19019b1af58505c56c0db2581d`。在线配对与原生复核位于 `$B/receipts/factcon-diverse-native-Ma3reP2b`，`native-shortlist-pair.json` 与 `native-shortlist-review.json` 的 SHA-256 为 `7544c1bae5cbf99a7faf36f6bd611d362717f64c70c6dc9cb6c7043f5e341e01`、`db30d38e80fb758d57f43cf9804e424eb8a68a9fa33e821e14c5dbaf712a9c68`。

##### 关联候选按直接命中分配

`f7c6cfe` 增加可选的 `diversify_link_origins`。候选沿贡献最大的关联词归到直接命中的起点，同轮重复起点降权。保留原来的跳数、关联名额、原文范围、共享模型和预算。按原检出 `9c5384d` 加该插件变更，回放已接触的同一份 FactCon 262K 多跳历史。覆盖原四道跟踪题及题序 40 至 59。旧臂 **24/24** 份最终交付逐字复现归档。两臂共享 24 次查询嵌入，各有 24 次真实 alime 收件，最终上下文字符中位数为 **807.5 → 802.5**。

24 题中，完整词边界匹配参考文字由 **7/24 → 11/24**，4 题增、0 题减。四道跟踪题的 11 条必需关系在关联筛选后由 **8/11 → 9/11**，最终入模由 **6/11 → 7/11**，其中两条补回、一条未保留。关系覆盖、完整路径和实际答题收益分别统计。

对题序 53 至 59 执行七对原生重答，轮换两臂先行，沿用原生模板、共享 Qwen、关闭思考及 10 Token 上限。两臂均 **0/7**，无无效配对，独立复判 14 份响应。两臂各 5 份触及输出上限，真实答题用时 3.79 秒。第一次启动因 NLTK 拒绝共享可写目录而在答题前退出，复跑使用逐文件匹配冻结摘要的私有副本。插件仍为可选，原 99 对竞品回执保持原协议。

24 原件 `$B/receipts/linked-origin-diversity-yxmYqMTr`。阶段 `stages.json` 的 SHA-256 为 `c53dc55b8e8f94ae6f9ebe052c3fd3500f1b42433fef0ddd736262fe75f3da45`，`stage-audit.json` 为 `22ffa87c877d3240a2f3af8bdc7392ac67178d4693e9c24d32e32e2e602e2c83`。原生 `native-origin-pair.json` 与独立 `native-origin-review.json` 分别为 `559e4b13b5b0626e48753f696d884da4fbd74db8ed72115bc3509e2d5285e9cf`、`798e3a662e2e31bd21999c099211461ad164d23ee3b2bb6865c92e9283f99255`。24 通过 271 项 SDK/HTTP 和 108 项评估契约。[装配说明](../docs/guides/retrieval.md#为不同的直接命中保留关联名额)

**LoCoMo 跨任务复验。** 取冻结开发回执中每份历史的前三道执行项，共八份历史、24 题。原组装器 24/24 份逐字复现。用相同候选、48,000 字符和 160 条上限，将原始消息切到句子级关联范围，两臂只切换起点降权。计划和最终交付均变化 24/24，37 条标注原话的计数在两臂相同，完整 1 条、部分 19 条、缺失 17 条。原组装器完整保留 31/37 条，表明这一用法大幅损失完整原话。该实验只评估选材和交付，未调用模型。保留短消息已可完整入模的默认路径。

在 24 使用本轮目录复跑 `cd "$B/receipts/linked-origin-diversity-yxmYqMTr/source"`，再执行 `PYTHONPATH=src:benchmarks "$B/venv/bin/python" ../locomo-origins.py "$B" "$(cd .. && pwd)"`。脚本 SHA-256 为 `a84bc691b51f49b8f61046d9c159414b5b23a6f803fd3f2258c80d1fa9bace78`，`locomo-origins.json` 为 `18e9f0e7ef638811778cdc47bbfc5d625400f0bb7301bff04fa89925c475b26b`。

24 的 `$B/receipts/factcon-short-answer-u0DRxaJK` 保留两版诊断入口和原始失败记录。`verified-format.json` 的 SHA-256 为 `7754d715a76904247ec952474a19785f1e4576f38081434375edfd0f0990d074`，其中保存两臂各五道的原生归档结果、原样重放和格式变体。独立重建了原始快照，核对 **30 个原生判分及 20 次新的模型收件**。`verified-format-audit.json` 的 SHA-256 为 `e32441b8841aed5978bd1a0ed967748521ca900eeb0c66a587b7bdfcadf4ec8b`。第一次入口将确认的空正文当异常终止，第二次针对该诊断保留网关正常结束但正文为空的响应并按未答对登记。

使用上游 `methods.agentmemory.AgentMemoryClient`，将完整官方分块按原序交给原生适配器。适配器解析编号事实、按顺序写入，并返回排序后的内容。每份历史有独立的服务端 project。两臂走同一 Reader、答题模型、提示格式、生成长度及原生评分。示例冻结双方至多交付 10 条、48,000 字符，选择同环境的混合召回研究装配对照。报告按真实运行的 SDK 配置与模型归档。

启动 [固定版本的 agentmemory](sota-reference.md#factcon-原生竞品) 时将 iii、HTTP 和流服务都绑定到回环地址，使用独立数据目录和已校验的本地模型文件。14 的原生预检中，`agentmemory-native-package-weLLMENO/native-smoke.xbOKVIEd/` 保存了启动脚本、引擎配置和端口清单。准备不含凭据的运行清单，字段为 `package`、`engine`、`embedding`、`dependency_lock_sha256`、`formation`。其中分别记录发布版本、引擎发行版本、嵌入权重版本、实际安装锁文件摘要以及形成模型或模式。用 `AGENTMEMORY_URL` 提供本次服务的回环地址。

```bash
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_sh_6k.yaml"
R="${OUT:?}/factcon-sh6k-agentmemory"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$R-panel.json" \
  --official-full --split dev --baseline agentmemory --candidate hybrid \
  --agentmemory-url "${AGENTMEMORY_URL:?}" --agentmemory-runtime "${AGENTMEMORY_RUNTIME:?}" \
  --embedding-dir "$B/models/multilingual-e5-small" --budget 48000 --limit 10 \
  --base-url "${MODEL_ENDPOINT:?}" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$R-panel.json" --split dev --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

接线预检可加 `--smoke`，使用独立输出文件，保留完整历史并运行前三个原生问题。全量复核器从服务保存的返回正文重建实际交付，复算两臂的请求摘要及原生判分，并按原生解析器核对写入数量。实时检索使用的远程状态由隔离实例运行日志保留。6K 历史已经用于开发复验，公开同题重答不能提供独立泛化结论。

候选使用可重放的 SDK 召回配置时，在复核命令追加 `--verify-retrieval "$B/models/multilingual-e5-small"`。若运行时显式设置了 `--selection-max-tokens`，复核传入同一个值。复核器从官方原始历史重建 SDK 召回、模型选材请求和实际交付，选材响应从原回执读取。原生 agentmemory 的交付从保存的服务响应重建，复核不启动原生服务或重发选材与答题请求。`retrieval_replay` 记录实际重放的 SDK 臂。

14 在 `a784431` 完成 6K 单跳预检。agentmemory 用 27.844 秒写入完整历史的 455 条事实，报告 48 次替代；三次检索各返回 10 条。混合召回和 agentmemory 各正确 2/3，各独胜 1 题。6 个答题请求均完成，离线复核重建两臂的实际输入并复算全部 6 个原生判分。48 项评估契约测试及修改文件的 Ruff 未定义名称检查均通过。预检回执 `$B/receipts/factcon-agentmemory-fresh-rb7NhALG/smoke.json` 的 SHA-256 为 `85cc3f0a199ac71e0bca695db76bc1fc9c27800a303861f9e4f95b71c5987c7c`。同环境 100 题开发轮从空状态启动，固定提交 `6826c06`，目录为 `$B/receipts/factcon-agentmemory-sh6k-100-pyAm1GY9`。

14 已复核 **100/100 对共同有效题**和 200 个原生判分。实验覆盖 **1 份已暴露历史**。双方使用同一 Qwen 模型、官方 10 token 输出上限及相同的 10 条和 48,000 字符交付上限。

| 指标 | agentmemory 0.9.29 | BestMemory 混合召回 |
| --- | ---: | ---: |
| 原生正确 | 84/100 | 47/100 |
| 独胜 | 43 | 6 |
| 实际交付字符合计 | 62,538 | 2,617,800 |
| 召回 p50 / p95 毫秒 | 121.807 / 224.186 | 16.833 / 29.743 |
| 答题模型调用 | 102 | 100 |
| 达到输出长度上限 | 2 | 23 |

BestMemory 低 37 个百分点，另有 51 题判分持平。agentmemory 用 26.433 秒写入 455 条事实，报告 48 次替代，形成用本地向量和配置的 `noop` LLM 模式。官方判分未调用模型。回执没有记录答题用量 token，交付字符仅用于比较证据体量。按结束原因进行事后诊断，双方自然结束的 75 对中仍为 63/75 对 46/75。长度差、事实替代和召回排序的作用尚未通过单因素对照隔离。一份历史不足以估计跨历史差值区间，也不足以进行独立留出验收。

| 原件 | SHA-256 |
| --- | --- |
| `paired.json` | `8c6250d87f2a59108a140e130664e3ba0857e4a2a53b820fa79679fcdae8f3cd` |
| `paired-audit.json` | `64a78ba99214b164c7485abab5828037da9042f950ba8321120852ea68230390` |
| `summary-metrics.json` | `dfc619c0bd4312ffd0f42ac024fafd72a49305c76e33255a9fac83622dbf4c3d` |

### 保持来源选材的查询窗口消融

[查询窗口插件](../docs/guides/retrieval.md#在已选长来源中交付查询窗口)仅对已选的完整长来源提取原文窗口。评估分两臂复用相同的分块、全文与向量检索、排序和预算组装，候选在交付最后一步接入 `lexical_window.passages`。宽度沿用已有的 800 字符窗口，并使用 `term.window` 定位。查询模型、问题模板、官方 10 token 输出上限和原生判分均相同。

从上面的 6K 开发原生命令移除 `--agentmemory-url` 和 `--agentmemory-runtime`，传 `--baseline hybrid --candidate hybrid-lexical-delivery --smoke` 并使用独立回执。两臂重建完整历史，从官方原序运行前三题。14 上的 `0d359b9` 重新核对了 6 份答题输入和原生判分。三题的来源及顺序完全一致，交付总字符由 78,534 降至 4,869，得分由 **2/3 降至 1/3**，候选独负 1 题，用时 22.772 秒。保留功能作为可选的正文压缩策略，三题结果归开发档。

原件目录 `$B/receipts/factcon-lexical-delivery-smoke-zm41hypF`。回执 `paired.json` 的 SHA-256 为 `4aeccfd594181e7ab0ad38f253b3f27fd7f2bf1656924b1f0ec9e37e15bc48a3`，`audit.json` 为 `8bc494c19546a55e4c4f1afd41165ab9d2a88029dbc32b540119277080cf9348`。14 的 SDK 单测运行 221 项，218 项通过、3 项跳过。48 项评估契约测试及改动文件的 Ruff F 检查通过。

离线扩大验证在 FactCon 单跳 6K 重现了原生竞品轮的全部 100 份混合召回上下文，覆盖一份历史。加入窗口后，100 次交付均保留相同来源和顺序，字符从 2,617,800 减至 162,300，召回 p50 从 16.659 增至 23.304 毫秒，含建索引用时 9.957 秒。在 EventQA 原始两份完整历史上，10 次交付也都保留来源和顺序，字符从 419,177 减至 81,130，p50 从 366.942 增至 392.035 毫秒，含建索引用时 1,022.301 秒。两轮均未请求答题模型。原件 `$B/receipts/lexical-delivery-fixed-evidence-mTx5lhS7/evidence-replay.json`，SHA-256 为 `1ca44fe570680e4b063a320d0589df3df2be4326700ebea71965e24099b110a7`。

### FactCon 6K 跨长度留出验证

在 14 服务器固定提交 `de5d6866c48e037e2fab4e2d2c88a7a9710e4fc3`。单跳和多跳分别用官方顺序的 100 题，分别比较 BM25 与开发阶段已选定的 `hybrid-planned-spans`。同一预算、模型、官方生成长度和评分。先固定两份面板和重复标记，再开始答题。只按协议重试没有共同有效判分的整对，保留原始文件。每组独立达到 100 对且复核通过后才报告分数。

两组共用一份 6K 历史，完整历史 SHA-256 为 `e46cb14b53eedd71bf92762974a597d46b001157b6b769c03865dee9641818a1`。冻结脚本拒绝与文件内其他配置的完整历史相同或互相包含的情况。局部片段、事实和改写仍可能重叠。脚本只读取来源元数据、历史、问题，按 NFKC、casefold 和空白归一化后在整个 Parquet 文件统计。单跳 89 题、多跳 79 题仅出现一次。另列这 168 题的去重诊断，不改官方分母，不将两组称作两份独立历史，不用留出结果选择策略。

| 文件 | 答题前 SHA-256 |
| --- | --- |
| memoryagentbench-factcon-6k-transfer-mask-v1.json | `a009f5b61e64c40a992c21ee8c32f5b50562475f22f1da6b599244b356c3eaa1` |
| memoryagentbench-factcon-sh6k-holdout-panel-v1.json | `26b14e3abefca0a192e3d23ac220c5141b92966f8f3e01e8c5289a14b0712323` |
| memoryagentbench-factcon-mh6k-holdout-panel-v1.json | `37eece2cd212ffd794ade0bf5c3886c6c27da8561492247728eb622e7b01cc0b` |

在冻结检出目录执行。复跑时指定新的空目录 OUT。MODEL_ENDPOINT 由宿主提供，凭据在终端交互输入。

```bash
B="$HOME/best-memory-eval"
py="$B/venv/bin/python"
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
prefix="${OUT:?}/memoryagentbench-factcon"
"$py" benchmarks/freeze_memoryagentbench_transfer.py --dataset "$D" \
  --source factconsolidation_sh_6k --source factconsolidation_mh_6k \
  --output "$prefix-6k-transfer-mask-v1.json"
for phase in freeze run audit; do
  for mode in sh mh; do
    C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_${mode}_6k.yaml"
    P="$prefix-${mode}6k-holdout-panel-v1.json"
    R="$prefix-${mode}6k-bm25-planned-spans-holdout-v1"
    args=(--upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split holdout
          --official-full --count 100 --embedding-dir "$B/models/multilingual-e5-small"
          --budget 48000 --limit 10 --baseline bm25 --candidate hybrid-planned-spans)
    case "$phase" in
      freeze) "$py" benchmarks/official_memoryagentbench.py "${args[@]}" --freeze-only ;;
      run) "$py" benchmarks/official_memoryagentbench.py "${args[@]}" \
             --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$R.json" ;;
      audit) "$py" benchmarks/merge_memoryagentbench_shards.py --panel "$P" --split holdout \
               --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-audit.json" ;;
    esac
  done
done
```

离线核验从官方原文及区间重建交付内容，重新执行 BM25 并复算原生评分。候选的模型规划只保留交换指纹，无法离线恢复模型输出或重演完整的补查排序。

### 关联片段开发对照

冻结版本 `9c3cfed4d6ca89d40a7f014b25b54123b819d179`。本轮在开发数据上比较[关联片段插件](../docs/guides/retrieval.md#在命中范围内提取关联片段)。`hybrid-lexical-spans` 保留原有候选窗口，`hybrid-linked-passages` 从同一范围选择最多 8 个直接命中和 16 个关联片段。额外的 `hybrid-direct-passages` 保持 8 个直接命中，关闭关联扩展。三种方案的文档 BM25、E5、RRF、上下文扩展、字符预算和官方答题与评分流程一致。插件和检索器没有题型、数据集或答案分支。每个方法单独建索引，回执保存 passage_filters 的实际配置。

| 实验 | 面板文件 | 面板 SHA-256 | 基线 |
| --- | --- | --- | --- |
| factcon-mh32k-linked-dev | memoryagentbench-factcon-mh32k-source-order-panel-v1.json | `dca2d857699ab8874db2fd56bdf3c2dd1b250e2b26fe15407a9f76476770b9ea` | 原窗口 |
| factcon-sh32k-linked-dev | memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` | 原窗口 |
| eventqa-linked-dev | memoryagentbench-eventqa-panels-v1.json | `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610` | 原窗口 |
| factcon-mh32k-direct-linked-dev | 同多跳面板 | 同多跳面板 | 仅直接命中 |

两个 FactCon 配置各用官方全部 100 题，共享同一开发历史。部分问题跨长度重复，已用过的留出数据不能作为新策略的独立验证。第四行重用第一行开发题，只作消融。EventQA 使用原 120 题开发面板。不得合并分母。

以下命令在 14 的冻结检出中执行，使用已有面板。输出另选新路径。使用同一命令切换单跳时将 mh32k 和 mh_32k 改为 sh32k 和 sh_32k。消融仅更换基线和输出路径。EventQA 使用表中的面板、`Accurate_Retrieval-00000-of-00001.parquet`、`Accurate_Retrieval/EventQA/Eventqa_64k.yaml`，改用 `--count 120` 并移除 `--official-full`。

```bash
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_mh_32k.yaml"
P="$B/receipts/memoryagentbench-factcon-mh32k-source-order-panel-v1.json"
R="$B/receipts/memoryagentbench-factcon-mh32k-linked-dev-v1"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split dev --official-full \
  --count 100 --embedding-dir "$B/models/multilingual-e5-small" --budget 48000 --limit 10 \
  --baseline hybrid-lexical-spans --candidate hybrid-linked-passages \
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --verify-retrieval "$B/models/multilingual-e5-small" --panel "$P" --split dev \
  --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

重建检索时，从上游原文重新切块、写入、召回，在每个共同有效配对上核验阶段计数、来源版本对应的块、片段位置、交付字符数和上下文指纹。原始回答按官方函数重新计分。

### 固定关联片段总数的深度对照

冻结提交 `eebadd28666a28ad0ff0e550bfc392bb6226005c`。沿用上一节的安装、模型、环境变量和命令。两个配置都使用选中来源的获准全文。设置 `--baseline hybrid-linked-documents --candidate hybrid-multihop-documents`，保留上限 10 条来源、48000 字符、8 条直接依据和 16 条关联依据。一轮可用全部 16 条，两轮第一轮最多取 8 条，第二轮只沿新词继续查找。全程使用上游原始问题、模板、生成上限与判分函数。不启用生成式抽取或业务事实映射。

| 面板 | 官方 YAML 相对 configs/data_conf | 数据文件前缀 | 面板和回执中间名 | 参数 |
| --- | --- | --- | --- | --- |
| 多跳 32K | Conflict_Resolution/Factconsolidation_mh_32k.yaml | Conflict_Resolution | factcon-mh32k | `--official-full --count 100` |
| 单跳 32K | Conflict_Resolution/Factconsolidation_sh_32k.yaml | Conflict_Resolution | factcon-sh32k | `--official-full --count 100` |
| EventQA 64K | Accurate_Retrieval/EventQA/Eventqa_64k.yaml | Accurate_Retrieval | eventqa | `--count 120` |

FactCon 的面板文件为 `memoryagentbench-<中间名>-source-order-panel-v1.json`，EventQA 为 `memoryagentbench-eventqa-panels-v1.json`。回执前缀为 `memoryagentbench-<中间名>-hop-depth-dev-v1`。使用新前缀复跑，保留原回执。开发集复算命令在上一节的 merge 命令中增加 `--reference-coverage`。

该冻结版本的 whole_passage_inputs 是从 Python 集合生成的列表。复算及断点恢复需匹配原回执中两个名称的顺序。在 14 的冻结环境下，FactCon 两轮使用 `export PYTHONHASHSEED=2`，EventQA 使用 `export PYTHONHASHSEED=0`。仅匹配旧回执的元数据顺序，保持原检索指纹和评分验证。后续提交 `b0486f2` 统一排序，已用两种种子独立生成协议并比较。

### 同候选池的模型片段筛选

在冻结提交 `c3051a5da4f076ba3c2291349d8614670d90f3e0` 上沿用上一节的三份开发面板、模型、答题模板、评分和上限。用 `--baseline hybrid-wide-passages --candidate hybrid-model-passages` 替换两臂，回执前缀为 `memoryagentbench-<中间名>-id-selection-dev-v1`。两边都从完整候选来源中先取最多 16 条直接依据，再分两轮补充合计最多 48 条关联依据。

候选侧多一次可选模型调用。传入原始问题和仅有编号、正文的片段，要求返回 JSON 编号数组，不传官方答题模板、参考答案或评分信号。输入 JSON 超过 16000 字符时两边均沿用原候选。选择模型与答题模型相同，选择阶段温度为 0，关闭思考，上限 512 token。答题阶段仍使用官方配置。候选臂增加推理成本，不能称为相同调用次数。

按上一节命令同时运行 `--verify-retrieval`、`--reference-coverage` 与 `--regrade`。复算时从原文重建候选池，核对系统提示、序列化输入和 JSON Schema 的联合指纹，核对返回编号的响应指纹，再重放该次选择。漏记、多记或替换决策均会中止。逐题检查最终上下文、区间和原生评分。该检查验证的是已记录的选择，不保证重新调用模型时生成同样的编号。

### 分批选择原文的开发对照

冻结提交 `c6d87accfce866d85f51e4d5d436fc740a98bc55`，复用上面的 EventQA 64K 开发面板和复算命令。两臂改为 `--baseline hybrid-model-passages --candidate hybrid-batched-passages`，前缀为 `memoryagentbench-eventqa-batched-dev-v1`。每批序列化输入不超过 16000 字符，调用上限分别为 1 和 4。保持候选顺序，整组预检，单片无法容纳或超出批数则沿用原池。只允许选择本批编号，合并后按原文顺序交付。两臂可用推理次数不同。

### 模型筛选对原生 BM25 的跨任务验证

冻结的 `hybrid-model-passages` 沿用开发参数。未针对新任务修改筛选系统提示、候选池、作答模板或评分。原生 BM25 直接使用官方分块。两边的问答模型、排序后条数和字符上限相同。模型筛选多一次可选的模型调用。下列两轮分别在自己的提交目录内运行，面板文件为首次运行冻结的完整题单。

| 参数 | FactCon 多跳 262K | ReDial 推荐 |
| --- | --- | --- |
| 提交 | `724bb8d65a5dbe14c0c97dc25c4c317cbdcb267d` | `70246f422ea555b82ee95db2e45d0862f8f526ca` |
| 官方配置相对 configs/data_conf | Conflict_Resolution/Factconsolidation_mh_262k.yaml | Test_Time_Learning/Recsys/Recsys_redial_full.yaml |
| 数据前缀 | Conflict_Resolution | Test_Time_Learning |
| N | 100 | 200 |
| 面板名称中间部分 | factcon-mh262k-transfer | redial-full |
| 回执名称中间部分 | factcon-mh262k | redial |
| 面板 SHA-256 | `6f07f85f7d54fbb47c0ae0568de9a9c0ce352c72b03f543b369871e0dd0d526d` | `3b7eecda5fbdf85a27cc0ae8eef78320f4bdfb9f86bf6d3db5f2067f4019b05a` |

FactCon 262K 的多跳与单跳共享一份历史。100 个多跳 qa_pair_ids 与其他配置无交集，但问题文本在小写和折叠空白后分别与 32K、64K 多跳各重合 1 题。保留完整分母，仅作跨长度迁移。ReDial 整份数据有一条历史，200 个问题。此轮是不同任务的迁移，不能估计跨历史的置信区间。

ReDial 要从[官方数据集](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench/tree/7ea066982b140a19337e17e60d45d4076e042faf)下载根目录的 entity2id.json，放在数据文件同级目录下的 `processed_data/Recsys_Redial/entity2id.json`。Git blob 为 `e606112a016723934f796127fb5784c4a430a0d2`，SHA-256 为 `63353aca481bc9558b502f91cb98f6fa26438796fdd7e0bc06b5a1532126e8b5`。使用 editdistance 0.8.1。官方按集合生成候选影片，等距离时受哈希顺序影响，运行及评分复算都需提前导出 `PYTHONHASHSEED=0`。使用[官方评分函数](https://github.com/HUST-AI-HYZ/MemoryAgentBench/blob/538026089d1a8a8eff05121d0db89b388f360eba/utils/eval_other_utils.py)，以 Recall@5 为主，保留 Recall@1 和 Recall@10。保留每题实际小数值并对共同有效题求平均。

```bash
# 下面以 ReDial 为例。FactCon 使用表中对应的 C、D、P、R 和 N。
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
C="$U/configs/data_conf/Test_Time_Learning/Recsys/Recsys_redial_full.yaml"
D="$B/data/memoryagentbench-7ea06698/Test_Time_Learning-00000-of-00001.parquet"
P="$B/receipts/memoryagentbench-redial-full-panel-v1.json"
R="$B/receipts/memoryagentbench-redial-id-selection-transfer-v1"
N=200
export PYTHONHASHSEED=0 NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split holdout --official-full \
  --count "$N" --embedding-dir "$B/models/multilingual-e5-small" --budget 48000 --limit 10 \
  --baseline bm25 --candidate hybrid-model-passages --base-url "$MODEL_ENDPOINT" \
  --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split holdout --receipt "$R.json" --regrade "$U" "$C" "$D" \
  --verify-retrieval "$B/models/multilingual-e5-small" --output "$R-audit.json"
```

原始 FactCon 回执使用进程默认哈希种子，不依赖电影匹配。复跑请使用新的输出文件。对不完整配对进行恢复时复制原始文件至新前缀后传给 --output，保留原始失败记录和已完成配对。复算 BM25 时重新分词排名，候选侧重建索引并复核编号，留出禁止运行参考文字覆盖诊断。

#### 交付与计分的复算口径

后续完整检索复算按每一侧的阶段独立核验。答题或判分失败时，已经交付的上下文也要核对。形成或召回失败时没有完整交付，跳过该侧检索。两侧均有有效判分才能进入正式比较。规划输入对照仍只比较共同有效题。旧版复算的计数按原文件保留。

#### 262K 多跳迁移的未完成记录

冻结协议的 100 道题只得到 99 个共同有效配对，未达到报告门槛，不公布正确率。原始运行和第一次恢复均在编号 20、91 的候选答题阶段遇到 EmptyCompletionError。第二次恢复后只剩 20，第三次恢复后仍为空。每次恢复保留已完成的配对，并在未完成行保留两侧历史尝试。逐行比对四份回执通过。没有换题、改变生成上限或用空答案补分。

对第三次恢复的回执执行上面的原生复算，核对了 100 次 BM25 排序、99 次候选检索和编号选择、199 次有效回答的官方评分。原始文件在 14 的 receipts 目录，统一前缀 `memoryagentbench-factcon-mh262k-id-selection-transfer-v1`。

| 后缀 | SHA-256 |
| --- | --- |
| .json | `6384e47e37d5f12700393c09f923abb58582c609a181a461063220dfcb3abb3f` |
| -retry.json | `9e9c3c42bf7f84e9e29efc7b812261424371ea49f891ba1597e06f74e1b1f68f` |
| -retry2.json | `ea52885c22f32c0420ee5ef68ee2c5c1043afe3f7f7cbb56d9c5f76ca2133ea1` |
| -retry3.json | `4c01cf0b39c748b32e996eae3272113b123728639196e41c944b73e85862b16d` |
| -retry3-audit.json | `62824f6a90afdc195b12b4643eef89d78fec0651b3774192dc0df4eef0a7f25c` |

### 只改变模型筛选输入的会话顺序

使用 FactCon 单跳和多跳 32K 的原开发面板各 100 题，沿用同候选池筛选的执行与复算命令。参数改为 `--baseline hybrid-model-passages --candidate hybrid-session-passages`。输出前缀 `memoryagentbench-factcon-{sh,mh}32k-session-order-dev-v1`。两臂各自建立索引。两边都按相关度产生同一组直接和关联片段，模型最多调用一次，单次最多 16000 个输入字符。候选侧在分配编号前按原始会话中的分块序号排列。两边的选择提示、模型、生成参数、最终重排、答题模板和原生判分都相同。每次模型选择独立执行，结果可能有采样波动。

复算用 `--verify-retrieval`、`--reference-coverage` 和 `--regrade`，重建会话位置、两臂的选择请求和输出、区间及最终上下文。协议的 `passage_selection.session_order` 显式记录哪些配置使用会话顺序。此前只改变最终答题呈现顺序的实验见[原文顺序对照](memoryagentbench-factcon-sh32k-source-order-dev-v1-report.md)。

### 固定筛选结果对照最终交付顺序

[单跳开发诊断](memoryagentbench-session-order-dev-report.md)发现筛选时恢复会话顺序后，最终交付仍可能按相关度排列。使用 `41ffa7264f4068972000042e75bf2b44f129b049`，沿用单跳 32K 原开发面板全部 100 题，取消显式 baseline，使用 `--candidate hybrid-session-passages --compare-source-order`。输出前缀为 `memoryagentbench-factcon-sh32k-session-delivery-dev-v1`。

两臂共享一次召回、一次筛选和相同的证据区间，官方呈现分别使用召回序、原始分块序。答题和判分各自执行。复算时用 `--verify-retrieval`、`--reference-coverage` 和 `--regrade`，按各自顺序独立重建，第二臂通过 SDK 的 [session.compose](../docs/guides/retrieval.md#先选证据再按会话交付) 验证原生排序结果。两臂登记的是同一组模型选择，不能把两次重放相加当作实际调用数。共享召回计时不含交付调序的耗时。核对区间、选择记录、阶段计数、交付字符数一致，并分别报告发生调序和未发生调序的配对。

### ALFWorld 双方平衡先行

在 14 上使用 `f27227b77606e77cba46c021f7efb90ad9dbc017`。从 `$HOME/best-memory-eval/checkouts/evolution-f27227b776` 执行，模型凭据在终端单独输入。输出使用新路径，恢复时保留原路径和提交。

```bash
B="$HOME/best-memory-eval"
A="$B/assets/alfworld-native-python39"
export PYTHONPATH=src:benchmarks:$B/dbbench-skillnudge-deps
"$B/venv/bin/python" benchmarks/official_alfworld.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --worker-python "$A/venv/bin/python" --worker-root "$A/worker" \
  --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json" \
  --split train_valid --count 120 --seed alfworld-online-v1 \
  --memory-profile trajectory-feedback --no-allow-revisions --baseline skill_nudge \
  --formation-max-tokens 4096 --budget 24000 --limit 20 \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 \
  --output "$B/receipts/alfworld-feedback-independent-balanced-dev-v1.json"
```

沿用在线游戏顺序，在完整面板按 `balanced-by-history-v2` 确定每局先行方，开发集各 60 次。两侧只使用此前游戏的记忆，双方都完成后才整理本局。回执 `arms` 按实际执行顺序写入，恢复时校验整个前缀，禁止重排 JSON 键。先前固定由 BestMemory 先跑的结果单列，不能续写到新协议。留出需在开发轮完成并核验后替换为 `--split new_std --count 109`，另设输出并通过 `--training-receipt` 指向完整开发回执，冻结两边记忆。

### ALFWorld 操作示例迁移

以 `41cb4567183a9feb8b997ed483a73a65861bae9b` 为运行和复核提交。在[平衡先行设置](#alfworld-双方平衡先行)上启用[同一个示例插件](../docs/guides/formation.md#从成功经历提取操作示例)，沿用[DBBench 的示例条数](#用已完成操作补充技能)。两个任务的示例上限均为 3，不按场景、动作或判分做调整。继续使用 ALFWorld 的独立技能形成设置，保留相关支持，关闭修订。两侧的原生模型输入模板、工具、任务顺序和打分不变。示例与技能共享 20 条和 24000 字符的总预算，可能替换部分技能。

**事先检查**　在此前的 120 局平衡开发轨迹上按序模拟交付，未调用答题模型。120 次技能形成请求与历史完全一致。93 局成功经历中，66 局被后来任务选中过。收到 0、1、2、3 个示例的游戏数分别为 1、2、3、114。注入字符中位数 14129，最大 18901。这些计数只描述证据获取，不能估计胜率。

```bash
B="$HOME/best-memory-eval"
A="$B/assets/alfworld-native-python39"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps"
native=(--agentbench "$B/upstream/AgentMemoryBench" --worker-python "$A/venv/bin/python"
        --worker-root "$A/worker" --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json")
R="$B/receipts/alfworld-feedback-examples-dev-v1.json"
"$V" benchmarks/official_alfworld.py "${native[@]}" \
  --split train_valid --count 120 --seed alfworld-online-v1 \
  --memory-profile trajectory-feedback --no-allow-revisions --example-limit 3 \
  --baseline skill_nudge --formation-max-tokens 4096 --budget 24000 --limit 20 \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R"
"$V" benchmarks/replay_alfworld.py "${native[@]}" --workers 2 --receipt "$R" \
  --output "${R%.json}-native-audit.json"
"$V" benchmarks/replay_trajectory_memory.py --receipt "$R" \
  --native-audit "${R%.json}-native-audit.json" --output "${R%.json}-memory-audit.json"
```

三步依次为真实交互、原生环境重演、记忆形成与交付复核。按真实客户端首轮输入的指纹校对 BestMemory 每次召回，官方观察和判分独立核验。开发轮按完整 120 局报告配对成功率、两侧独赢数和精确 McNemar 检验。比较对象为同轮原生 SkillNudge。跨轮分数受模型波动和版本差异影响。

开发轮核验后，将 `R` 改为 `alfworld-feedback-examples-holdout-v1.json` 的独立路径，运行器使用 `--split new_std --count 109`，三步均增加 `--training-receipt "$B/receipts/alfworld-feedback-examples-dev-v1.json"`。两侧均只读开发结束时的记忆。该场景隔离面板曾用于早期方案复测，禁止用其结果修改参数。每个正式面板至少 100 个有效配对。

**接入预检**　运行器改用 `--split train_valid --count 6 --smoke` 和独立的 `alfworld-feedback-examples-smoke-v1.json`。14 服务器已复核 6 对游戏、12 条轨迹、177 次助手动作及 177 条原生日志。全部 BestMemory 首轮输入指纹、6 次形成请求和示例来源一致。3 个不同示例被后续任务召回。终态有 4 条可读技能，预检中没有技能实际交付。预检不计入正式结果。2026-12-13 启动的 120 局开发轮从空状态独立运行。

| 预检文件（位于 `$B/receipts/`） | SHA-256 |
| --- | --- |
| `alfworld-feedback-examples-smoke-v1.json` | `623c3ac1a22e042212b93f0b515713a6cc0fd5b6d52ce6344f76df7150d7830c` |
| `alfworld-feedback-examples-smoke-v1-native-audit.json` | `bd5078a85232b067d035afff6c0f85915eda3296a8546ef947f89702d34bd30a` |
| `alfworld-feedback-examples-smoke-v1-memory-audit.json` | `2942071e8a0b6ce39842c8699efaae5032c204c22df45ee949f94857233e9081` |

### 用当前 SDK 复核历史示例交付

在原生动作与记忆审计通过后，用提取出示例插件的 SDK 再走同一批历史。冻结答题回执和代码保留原状。该检查只验证已有形成响应能否在原边界重放，以及最终交给模型的证据是否相同。它不会重做回答或更新成绩。

在 14 的 `0d7ad94` 检出运行以下命令。两次历史试验均早于支持材料字符上限，重放时显式关闭该项。DBBench 当时允许修订且未设目标字符上限。ALFWorld 沿用其冻结配置。仅在这项迁移核对中显式给出原有设置，实际运行器依然按版本严格匹配协议。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-0d7ad94f85"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps"
"$B/dbbench-venv/bin/python" - "$B/receipts" <<'PY'
from pathlib import Path
import json, sys
from benchmark_online import read_checkpoint
from replay_trajectory_memory import reconstruct
from smoke import digest

root = Path(sys.argv[1])
for name, suffix in (("agentbench-db-examples-dev-v1", "-identity-origin-audit"),
                     ("alfworld-feedback-examples-dev-v1", "-memory-audit")):
    path = root / (name + ".json")
    frozen = json.loads((root / (name + suffix + ".json")).read_bytes())
    assert digest(path) == frozen["receipt_sha256"]
    state = read_checkpoint(path.read_bytes())
    rows = state["rows"]
    config = dict(state["protocol"], max_support_chars=None)
    if config["bench"] == "dbbench-std":
        config.update(allow_revisions=True, max_revision_target_chars=None)
    summary, trace = reconstruct(config, rows, rows)
    result = json.loads(json.dumps(dict(summary=summary, reconstructed=trace)))
    assert all(result[k] == frozen[k] for k in result)
    print(name, len(trace))
PY
```

2026-12-13 已对 [DBBench 的 151 题](agentbench-db-examples-dev-report.md)和 [ALFWorld 的 120 局](agentbench-alfworld-examples-dev-report.md)完成上述核对。将 `summary` 和 `reconstructed` 两字段按 `json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))` 编码为 UTF-8 后计算 SHA-256。冻结回执和此 SDK 的两次重建都得到相同的逐题记录与汇总。

| 开发面板 | 形成与交付的规范化 SHA-256 |
| --- | --- |
| DBBench | `b86e3d3d3ed735859c26afba9e45cdac264ed44a0c93ab4dc11fad98d540317e` |
| ALFWorld | `afcaa4005ea68ef1677e38003788d48b2232ce44eaf7e2c69f338f3b28d04f26` |

### 会话顺序组装的跨长度复测

冻结提交 `c2f1b5749e6e7d2daf3037e67cc63ff7bf0a1624`。用同一 `hybrid-session-compose` 配置对比原生 BM25，把会话排序应用在模型编号前和最终交付时。通过 SDK 组合 SessionOrderedFilter 和 SessionComposer，单批上限 16000 字符，保留原池 16 个锚点、48 个关联片段、2 轮扩展。没有任务分支。32K 开发面板的共享选材诊断另见[单跳报告](memoryagentbench-session-order-dev-report.md#单跳-32k-固定证据的交付顺序)。262K 的两份面板在此前已执行其他策略，单列为重复迁移对照。

沿用 MemoryAgentBench 的 14 环境，在冻结检出运行。单跳使用下列参数，多跳把 K 和 PANEL 分别改为 `mh` 和 `mh262k-transfer-panel-v1`。两个任务使用相同的官方模型参数和评分，均不传 `--compare-source-order` 或 `--reference-coverage`。

```bash
K=sh
PANEL=sh262k-full-v1
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_${K}_262k.yaml"
P="$B/receipts/memoryagentbench-factcon-$PANEL.json"
R="$B/receipts/memoryagentbench-factcon-${K}262k-session-compose-transfer-v1"
E="$B/models/multilingual-e5-small"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py --upstream "$U" \
  --dataset "$D" --config "$C" --panels "$P" --split holdout --official-full --count 100 \
  --embedding-dir "$E" --budget 48000 --limit 10 --baseline bm25 --candidate hybrid-session-compose \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py --verify-retrieval "$E" \
  --panel "$P" --split holdout --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

此前的[多跳运行](memoryagentbench-factcon-session-compose-transfer-report.md#多跳的未完成记录)有两题未获得有效配对。新复测冻结于 `f36dc29eec752bd01b45ce2df5e34d8072dce3e4`，把上述多跳命令中的 R 换成 `$B/receipts/memoryagentbench-factcon-mh262k-bounded-compose-repeat-v1`。重新执行整份题单，采用每批限定编号上下界和长度的选择 schema。保留相同的 BM25、模型、提示、原生生成上限及评分。与旧回执分开复核。题单已使用，不能当作独立留出。

后续版本的失败回执仅保存阶段和异常类型。答题缺少 choices 记录 MissingChoicesError，正文为空时按停止原因区分 EmptyStopError、EmptyLengthLimitError 和其他 EmptyCompletionError。模型选择结果结构或数量不合规记作 InvalidPassageSelection，类型不符或越出本批的编号记作 InvalidPassageID。失败不会算作答错或答对，只有两边均通过原生判分的题才计入有效分母。报告同步列出总题数与失败分布，防止因丢失难题而高估表现。

从 `c03e9ec4ec7db830b2350839ed518d4303e3d7ad` 起，OpenAI 兼容的形成和筛选适配器与评估端共用模型名和空回答检查。结构化请求有非空正文、停止原因为 length 且解析失败才记作 TruncatedJSONError。旧回执的 JSONDecodeError 不能据此改判。只记录阶段、错误类型和计数，不记录错误对象中的原始输出。见[适配器异常契约](../docs/guides/retrieval.md#区分模型停止和解析失败)。

### 关联片段的分阶段诊断与覆盖对照

在开发集的子串判分任务上，同时启用 `--regrade`、`--verify-retrieval` 和 `--reference-coverage`。后者拒绝留出。仅在已验证的模型选材请求上统计 `selection_checked`、`in_pool`、`in_selection`、`pool_not_selected`、`selected_not_visible` 和 `visible_without_selection_match`。最后一项单列交付中出现但未匹配单个选中片段的情况。若模型未调用则该题不进入选材统计。分阶段采集的原文仅在当前历史重放期间保留在内存，回执只增加汇总。检索插件不接收参考答案。

[历史复算](memoryagentbench-session-order-dev-report.md#开发集分阶段复核)使用原检出 `0189c0468aa81833c50014ba21e189bfcca6f7e4` 和审计检出 `d87013a34ede9159027bc4668b4065a96f6113f7`。进入原检出，沿用当时的 Python 环境和 `PYTHONPATH`，先加载冻结的运行器及适配器，再加载独立审计代码。下例为多跳。单跳替换 `mh` 为 `sh`，`-retry2` 为 `-retry`。

```bash
cd "$B/checkouts/evolution-0189c0468a"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false; U="$B/upstream/MemoryAgentBench"
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_mh_32k.yaml"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
P="$B/receipts/memoryagentbench-factcon-mh32k-source-order-panel-v1.json"
R="$B/receipts/memoryagentbench-factcon-mh32k-session-order-dev-v1-retry2"
test ! -e "$R-stages.json" || exit 1
AUDIT="$B/checkouts/evolution-d87013a34e/benchmarks"
nice -n 17 "$B/venv/bin/python" -P -c 'import sys,runpy,official_memoryagentbench;sys.path.insert(0,sys.argv.pop(1));runpy.run_module("merge_memoryagentbench_shards",run_name="__main__")' "$AUDIT" --reference-coverage --verify-retrieval "$B/models/multilingual-e5-small" --panel "$P" --split dev --receipt "$R.json" --regrade "$U" "$C" "$D" --output "$R-stages.json"

```

新对照在 `cce41a14c5277fe70b5827d0a23335cac2cfd361` 各自执行单跳、多跳 32K 的原 100 题开发面板。沿用[筛选顺序对照](#只改变模型筛选输入的会话顺序)，方法替换为 `--baseline hybrid-session-compose --candidate hybrid-diverse-compose`，输出使用 `memoryagentbench-factcon-{sh,mh}32k-link-diversity-dev-v1`。两侧均使用 16 个直接命中、48 个关联名额、两轮扩展、单批最多 16000 字符的编号选择、会话顺序组装。候选只开启 [diversify_links](../docs/guides/retrieval.md#固定片段数量下的关联词覆盖)。按相同提交执行合并器，使用本节三个复核参数。两边各自检索、选材与作答，保留实际请求及局部编号的指纹。

### 筛选可用于扩展的直接命中

在 `2d799207a388a88ac55d5a49cde6e3b6e9e02ce7` 使用[相同的两个 32K 开发面板](#只改变模型筛选输入的会话顺序)，每份各 100 题。沿用上面的候选数、扩展深度、会话内顺序、模型、预算、答题和判分。运行参数改为 `--baseline hybrid-session-compose --candidate hybrid-guided-compose`，回执前缀为 `memoryagentbench-factcon-{sh,mh}32k-guided-links-dev-v1`。两臂均关闭关联词分散。

候选在扩展前使用同一编号选择器作为 [anchor_filter](../docs/guides/retrieval.md#选择用于扩展的直接命中)，每题最多增加一次 16000 字符的模型调用。两臂独立执行。比较分数时同步报告实际选择调用数和延迟。协议中 `passage_selection.anchor_selection` 列出启用该步骤的策略。顺序回放所有选择请求和响应指纹，拒绝多余、缺失或被篡改的编号。`--reference-coverage` 只在开发集离线复核时启用，候选和筛选覆盖仅统计最终编号选择器收到和选中的原文。没有最终模型请求的题不计入 selection_checked。

## 交付原文的二次筛选

在 `d7d9491a9003198ad13cc962452af7736d044b36` 上使用 OmniMemEval 同一开发面板，LoCoMo、LongMemEval-S 各 120 题。双方独立执行 E5 混合召回与 BGE 重排，均为 48000 字符和 160 条的上限，先后顺序按历史均衡。对照 `hybrid-rerank`，候选 `hybrid-delivery-rerank` 仅追加[交付筛选](../docs/guides/retrieval.md#组装后再筛选证据)。使用 session.passages 和 model.passages，单批 JSON 最多 64000 字符、输出最多 512 token，沿用统一的编号提示。未修改上游答题与裁判。选择器只接触查询、编号和获准正文，召回阶段不读取证据标注。

使用[全量复测环境](#官方题集全量复测)中的 B、OMNI、V、PYTHONPATH、D 和 K，模型仍为 qwen38_27b_junlian_tp4。命令在冻结检出内执行。两份任务各自的回执使用独立路径。

```bash
P="$B/receipts/omni-$K-panels-v1.json"
R="$B/receipts/omni-$K-delivery-rerank-dev-v1.json"
"$V" benchmarks/omni_dialogue.py --kind "$K" --omni "$OMNI" --dataset "$D" \
  --panels "$P" --split dev --count 120 --budget 48000 --limit 160 --concurrency 1 \
  --embedding-dir "$B/models/multilingual-e5-small" --reranker-dir "$B/models/bge-reranker-base" \
  --baseline hybrid-rerank --candidate hybrid-delivery-rerank \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R"
"$V" benchmarks/replay_omni_contexts.py --receipt "$R" --dataset "$D" --panels "$P" --omni "$OMNI"
"$V" benchmarks/paired_round_report.py "$R" --panels "$P" --baseline hybrid-rerank --candidate hybrid-delivery-rerank
```

复核双方实际上下文与原生问答指纹，验证共同有效题的候选来源和区间均来自对照。复核不重新生成模型选择。对 LongMemEval-S 的完整开发回执可再运行 `"$V" benchmarks/omni_evidence_diagnostics.py --receipt "$R" --dataset "$D" --message-panels "$P"` 检查具体标注消息是否完整交付。只在开发集离线检查，不能对留出或全量面板运行。

### 保留直接相邻的消息

`176c9b93f3fadf877dd8049b5aba4560f8152e4b` 将同一套交付筛选配置为[保留相邻消息](../docs/guides/retrieval.md#保留直接相邻的获准消息)。沿用[交付原文的二次筛选](#交付原文的二次筛选)的命令和相同开发题单。运行与报告命令中的 `hybrid-delivery-rerank` 换成 `hybrid-delivery-neighbors`，回执独立保存为 `omni-$K-delivery-neighbors-dev-v1.json`，对照仍用 `hybrid-rerank`。两侧都重新检索、回答和判分。上游问答模板、模型、先行顺序、条数与字符限额不变。只在本轮配对内比较答题表现。与上轮跨运行比较时，模型选择和回答均可能有波动。

[相邻消息开发结果和复测安排](omni-locomo-delivery-neighbors-dev-report.md)区分原始 512 上限的结果、同配置恢复和完整 1024 上限复测。

### 单独配置片段选择的输出预算

从 `6358b2586b3326957f36181d9cb2fae51a5f606e` 开始，`omni_dialogue.py` 和 `replay_omni_contexts.py` 同时支持 `--selection-max-tokens 1024`。运行和复核必须传同一个值，未指定时均为 512。该参数只用于按编号选择片段，若同时带有查询扩展或规划臂则拒绝启动。固定答题上限 8192 和裁判上限 512。调整后使用新文件，不能继续写原 512 的回执，也不能只对失败题调大后合并计分。

在相邻消息开发轮中观察到三次选择阶段的 `TruncatedJSONError`，每次组装了 160 项。保留原协议继续运行。若比较输出上限，请在同一冻结的完整开发题单上分别报告共同有效率、各阶段错误与配对正确率，不能把输出完整直接当成回答正确。

SDK 还提供[按候选数量分批](../docs/guides/retrieval.md#控制每批片段数量)。`3e578abc3d49c91bdcea674d054dad8c17c8cf10` 在 14 上用 `omni-locomo-delivery-rerank-dev-v1-retry.json` 的普通重排侧 120 份输入核验该契约。按原始历史还原已交付证据、校验上下文指纹，再按每批 80 项、64000 字符、最多两批调用返回全部编号的测试替身。240 批共 19200 个区间逐项吻合。该检查不调用真实模型，不计入答题结果，也未更改上述评估的分批方式。

复核器校验冻结的筛选配置、原文区间相对对照的包含关系、上下文指纹及原生问答。它不会重新生成或证明筛选模型的选择。每轮要求至少 100 对有效题。LoCoMo 的证据标注只用于开发完成后的诊断。全量与留出不参与策略选择。

### 同一选择结果下比较会话上下文

冻结 `f2c5eaecd11607953896d76108d92764358bd309`，使用上面 LoCoMo 的 120 题开发面板。比较[直接相邻与同会话](../docs/guides/retrieval.md#保留本次输入里的同会话消息)两种上下文，固定两套独立索引、E5 混合召回、BGE 重排、最多 160 项和 48000 字符。编号选择输入仍为单批 64000 字符，输出上限 1024 token。两侧使用同一份选择，分别回答、判分。先行方按原规则均衡，因此各侧的召回耗时中混有实际调用和回放的差别，不能视作独立部署耗时。

先行方按实际候选顺序记录来源、原文区间和编号选择请求与响应的摘要，只保存选中的编号。后行方重新检索，逐批核对请求、响应及候选顺序。若先行方召回失败，后行方不再重新选择。回放器从原始对话按记录重建输入，检查预算、请求、选择编号、两种策略产生的区间、最终上下文、回答和官方判分。回放不重新推理，也不独立证明上游重排。至少 100 对共同有效且候选正确题数更多时才进入后续跨任务比较。平局不晋级。单独报告失败、修复后的有效数和配对分歧。未使用留出集或全量结果选择配置。

沿用[交付原文的二次筛选](#交付原文的二次筛选)中的环境。以下命令只读取开发题单。

```bash
P="$B/receipts/omni-locomo-panels-v1.json"
R="$B/receipts/omni-locomo-delivery-session-paired-dev-v1.json"
"$V" benchmarks/omni_dialogue.py --kind locomo --omni "$OMNI" --dataset "$D" \
  --panels "$P" --split dev --count 120 --budget 48000 --limit 160 --concurrency 1 \
  --embedding-dir "$B/models/multilingual-e5-small" --reranker-dir "$B/models/bge-reranker-base" \
  --baseline hybrid-delivery-neighbors --candidate hybrid-delivery-session --selection-max-tokens 1024 \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R"
"$V" benchmarks/replay_omni_contexts.py --receipt "$R" --dataset "$D" --panels "$P" \
  --omni "$OMNI" --selection-max-tokens 1024
"$V" benchmarks/paired_round_report.py "$R" --panels "$P" \
  --baseline hybrid-delivery-neighbors --candidate hybrid-delivery-session
"$V" benchmarks/omni_evidence_diagnostics.py --receipt "$R" --dataset "$D"
```

#### 选择同会话策略的开发依据

在 14 服务器把普通重排侧的原文区间作为可用输入，另一侧实际交付的来源作为固定锚点。用同版 SDK 的 `SessionOrderedFilter(context="session")` 回放，逐条与在输入内按会话标识取交集的结果比对，按原预算和时间顺序重建正文，最后才统计证据标注。这里没有原始重排顺序或选择请求，不能重现原始选择过程。两份首轮回执来自同一面板，有效子集重叠，不合并计算。

| 回执与锚点 | 共同有效 | 标注区间所属的消息命中数 | 完整覆盖题数 | 字符数中位数 |
| --- | ---: | ---: | ---: | ---: |
| [只保留选中消息](omni-locomo-delivery-rerank-dev-v1-report.md) | 112 | 122/161 → 132/161 | 82 → 87 | 1046.5 → 3607 |
| [保留直接相邻消息](omni-locomo-delivery-neighbors-dev-report.md) | 111 | 125/162 → 132/162 | 83 → 86 | 1237 → 3661 |

两组的完整输入分别覆盖 92 和 91 题。新增上下文仍受原候选范围限制。这些数字只描述证据覆盖和成本，不能推出问答得分。

### 关联候选容量复测

提交 `f47f49a7e31bf348300cb3bf91915a8d32a69dff`。沿用[会话顺序对照](#只改变模型筛选输入的会话顺序)的官方完整开发面板，参数使用 `--baseline hybrid-session-compose --candidate hybrid-expanded-compose`，输出前缀 `memoryagentbench-factcon-{mh,sh}32k-link-capacity-dev-v1`。两臂均关闭扩展前筛选和关联词分散，固定 16 个直接命中、两轮扩展、单批 16000 字符编号选择、48000 字符交付上限。唯一配置差异是 links 从 48 增至 96。实际输入长度和耗时可能不同。使用同一提交的合并器和 `--verify-retrieval`、`--reference-coverage`、`--regrade` 核对配对。

在 `4d44d76e28b0d1d7cf2231e9b43c4744f7dc3d22` 支持 `--selection-max-tokens`。该参数只影响片段选择，正整数，默认沿用 512。两边共用同一上限，未启用编号选择或同时启用模型补查时不能覆盖此值。官方答题上限、裁判、提示、温度及生成后处理保持不变。

[多跳首轮的诊断](memoryagentbench-link-expansion-dev-report.md#多跳-32k-容量复测未达到有效配对门槛)发现选择输出截断。新一轮在 14 上继续使用两份冻结的 32K 开发面板，两个方法、上下文和输入上限与上段相同。在 `official_memoryagentbench.py` 以及 `merge_memoryagentbench_shards.py --verify-retrieval` 两个命令中同时增加 `--selection-max-tokens 1024`，输出前缀改用 `memoryagentbench-factcon-{mh,sh}32k-link-capacity-1024-dev-v2`。对照和候选从头执行，不能复用旧答案。恢复时运行器比较完整协议。回放器从命令行独立构造预期选择配置，遗漏或改变上限会拒绝复核。题单有重复使用，仅作开发对照。

### 共享模型选择的关联片段对照

在 14 上使用提交 `453978a2df7c3e563275c3398d76aaf94070a6ae`，从 `$HOME/best-memory-eval/checkouts/evolution-453978a2df` 运行。沿用[32K 官方完整开发面板](#只改变模型筛选输入的会话顺序)，参数如下。模型凭据在启动后单独输入。单跳迁移复测将 `kind` 改为 `sh`。每轮单独统计，不跨面板累加。

```bash
B="$HOME/best-memory-eval"
kind=mh
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_${kind}_32k.yaml"
P="$B/receipts/memoryagentbench-factcon-${kind}32k-source-order-panel-v1.json"
R="$B/receipts/memoryagentbench-factcon-${kind}32k-shared-support-dev-v1"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split dev --official-full --count 100 \
  --embedding-dir "$B/models/multilingual-e5-small" --budget 48000 --limit 10 \
  --baseline hybrid-session-compose --candidate hybrid-support-compose \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split dev --receipt "$R.json" --verify-retrieval "$B/models/multilingual-e5-small" \
  --reference-coverage --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

两臂均使用 16 条直接命中、48 条关联名额、两轮扩展、单批 16000 字符和 512 token 选择上限。唯一策略变化是在会话排序之后将编号选择器包入 [support.passages](../docs/guides/retrieval.md#在已选片段旁补充关联依据)。两臂独立组装、检索、答题和判分。这个策略组合自动冻结 `share_passage_decisions=true`。按每题实际执行顺序由先行方调用选择模型，后一方逐次校验同题请求、约束与响应摘要，再复用编号。请求不同、编号记录缺失或未消费完均判本次检索失败。回放中两侧各校验一遍，实际模型选择次数只计算一次。先行侧召回耗时包含模型调用，后一侧使用回放，两侧总耗时不能直接解释为插件延迟。

复核时除原生判分和实际交付区间外，还要检查两边同题的 `passage_decisions` 一致。开发诊断的 `in_selection` 仅指模型选择，后续补充命中计入 `visible_without_selection_match`。参考文字只由评分后的离线统计读取。

### 大候选池跨长度复测

以 [32K 开发对照](memoryagentbench-link-expansion-dev-report.md#筛选前扩大候选池)为选型依据，固定 `4d44d76e28b0d1d7cf2231e9b43c4744f7dc3d22` 的 `hybrid-expanded-compose`。在原 262K 多跳完整面板上与原生 BM25 配对，沿用原题与 10 token 官方答题上限。16 条直接命中，关联名额 96，共两轮，最终编号选择输入 16000 字符、输出上限 1024 token，不启用选择后的关联补充。该候选可能增加一次模型选择，需按实际次数报告。运行器和合并器使用同一冻结提交。

从[跨长度命令](#会话顺序组装的跨长度复测)复用环境与数据，令 `K=mh`、`PANEL=mh262k-transfer-panel-v1`，将输出改为 `R="$B/receipts/memoryagentbench-factcon-mh262k-expanded-transfer-v1"`。只将运行器的候选参数换成 `--candidate hybrid-expanded-compose --selection-max-tokens 1024`，同时给合并器加上 `--selection-max-tokens 1024`。保留 `--split holdout`、完整 100 题、原生复算与检索回放，关闭参考文字诊断。面板 SHA-256 为 `6f07f85f7d54fbb47c0ae0568de9a9c0ce352c72b03f543b369871e0dd0d526d`。

**此轮只能用于迁移复测。** 这些面板过去已经使用。另在 14 上只读取 Conflict Resolution 的 `metadata`、`questions`、`context`，将 32K 单跳和多跳开发问题合并为集合。使用 `" ".join(question.casefold().split())` 对原题大小写和空白做归一化，逐行统计其他面板命中该集合的题数。六组 QA ID 与两份开发集均无交集，完整历史均未互相包含，但存在重复问题。

| 长度 | 单跳重复问题 / 总数 | 多跳重复问题 / 总数 |
| --- | ---: | ---: |
| 6K | 10/100 | 14/100 |
| 64K | 1/100 | 3/100 |
| 262K | 1/100 | 1/100 |

原始数据 SHA-256 为 `24d5c3f09ce0ce15625cb9f8a98f44f0d864ca6c94d7b4ad04eb697ca3a5ff45`。不删重题或替换题目，不把跨长度的结果合并为独立样本。

### ALFWorld 动作回放

在提交 `8f7cd2475de52b58af086127b1c4fab20cc12668` 的检出目录使用以下命令。输入为[平衡先行协议](#alfworld-双方平衡先行)的完整回执，输出路径必须未被使用。没有模型调用。每个 worker 拥有独立官方环境，每局两边按原顺序分别重置。

```bash
B="$HOME/best-memory-eval"
A="$B/assets/alfworld-native-python39"
R="$B/receipts/alfworld-feedback-independent-balanced-dev-v1"
export PYTHONPATH=src:benchmarks:$B/dbbench-skillnudge-deps
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/venv/bin/python" benchmarks/replay_alfworld.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --worker-python "$A/venv/bin/python" --worker-root "$A/worker" \
  --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json" \
  --receipt "$R.json" --workers 4 --output "$R-replay.json"
```

复验冻结留出时，将 R 的后缀从 `-dev-v1` 换成 `-holdout-v1`，增加 `--training-receipt "$B/receipts/alfworld-feedback-independent-balanced-dev-v1.json"`。脚本核验训练摘要、场景互斥、基线快照和留出无形成输出。两种模式都要求面板完整、至少 100 对、无待处理游戏。按原生索引重算题序，并核对运行器、官方文件、资源清单和 worker 环境。

逐步读取原助手输出，交由官方任务处理，逐条核对环境实际注入的消息。结束时检查无剩余消息、完整原生日志、步数、状态和最终奖励。每局都通过后才写出与原回执和回放脚本摘要绑定的有序结果。此验证覆盖动作执行与判分，记忆生成需另做形成响应回放。见[开发轮复核结果](agentbench-alfworld-independent-dev-v2-report.md#用官方环境复核历史动作)。

### 首轮共享的反馈补查

在 14 服务器冻结 `6a28675612ee4d3e421a3aa7686746239d286eec`。仅比较同一套[开发面板](#关联候选容量复测)，单跳、多跳各 100 道题，共用一份历史。保持两边官方分块、答题提示、10 token 生成限制、原生评分和先行方平衡不变。保持 16 条直接命中、48 个关联名额、两轮扩展。两侧各自建库，候选增加一次反馈补查，仍有片段可选时再调用模型筛选。模型选择器沿用同一套通用提示和 schema，每次至多 16000 字符输入、1024 token 输出。

```bash
B="$HOME/best-memory-eval"
U="$B/upstream/MemoryAgentBench"
D="$B/data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
E="$B/models/multilingual-e5-small"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
K=mh
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_${K}_32k.yaml"
P="$B/receipts/memoryagentbench-factcon-${K}32k-source-order-panel-v1.json"
R="$B/receipts/memoryagentbench-factcon-${K}32k-feedback-compose-dev-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split dev --official-full --count 100 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline hybrid-session-compose --candidate hybrid-feedback-compose \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split dev --receipt "$R.json" --verify-retrieval "$E" --selection-max-tokens 1024 \
  --reference-coverage --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

单跳改为 `K=sh` 并重新设置 C、P、R。新实验使用新文件名。若有失败，保留旧文件，复制到新前缀，原协议只恢复不完整配对。模型凭据在启动时单独输入。

- `shared_passage_prefix=1` 只在 `hybrid-session-compose` 对 `hybrid-feedback-compose` 或 `hybrid-support-compose` 时启用。先行方只共享首次选择。后一方在相同问题上逐项核验请求、约束、响应指纹和编号，不能复用反馈后的第二次请求。两个方法独立作答与评分。
- 反馈步骤把首次确认的片段当作等权起点，沿本次问题没有提及的词在原获准区间扩展一轮。反馈池按先前的会话顺序再次送入选择器。若首次明确选空，后续不再调用模型。实际选择次数按每对首次调用加候选新增调用计算，不能将两侧回执简单相加。计时要区分调用模型和消费回放的先后顺序。
- 离线重建 200 次 SDK 检索，逐次校验共享部分和候选后续选择、交付区间和上下文，再复算原生判分。`--reference-coverage` 只用于开发集，统计最后一次选择的输入和输出，不参与检索或判分。首次明确选空且没有后续筛选请求的题不进入候选的最终选择统计。

### 关联片段的语义排序

在 `bb6960a39ab6bedc2d53e483776e11a6f9a97eda` 运行。复用[反馈补查](#首轮共享的反馈补查)两份冻结的开发面板。两个配置分别从同一历史建库，均按会话顺序筛选与交付，使用 16 个直接命中、48 个关联名额和两轮扩展。唯一策略差异为候选在每轮可达片段中融合词项关联和 E5 余弦排名。它不会仅凭向量相似度补入没有链接的片段。两个配置都用同一模型和选择模板，每题各一次独立编号选择。选择输出上限为 1024 token，原生回答仍为 10 token，温度为 0，关闭思考。

**选择规则**　单跳和多跳各 100 道共同有效题。以多跳的逐题原生正确率差为主要观察量，以单跳成绩检查退化。两轮均完成并复核后，若多跳正确数增加且单跳没有下降，选语义关联，否则保留原会话组装。用选定配置对原生 BM25 进行 RULER QA1 197K 跨任务复测，重新作答并独立评分。该面板曾评价补查策略，必须标明复用。不得根据复测结果反选开发配置。一个历史内有多道题，逐题检验只用于描述。

沿用前述 B、U、D、E、C、P、环境和模型端点。按 `K=mh`、`K=sh` 分别设置 C、P 和 R。

```bash
C="$U/configs/data_conf/Conflict_Resolution/Factconsolidation_${K}_32k.yaml"
P="$B/receipts/memoryagentbench-factcon-${K}32k-source-order-panel-v1.json"
R="$B/receipts/memoryagentbench-factcon-${K}32k-semantic-links-dev-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split dev --official-full --count 100 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline hybrid-session-compose --candidate hybrid-semantic-links \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split dev --receipt "$R.json" --verify-retrieval "$E" --selection-max-tokens 1024 \
  --reference-coverage --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

- 使用相同 E5 资产。关联句逐句编码，避免量化结果受同批其他输入影响。每题重新编码查询，每次选择请求都按实际候选编号和完整原文指纹回放。冷启动和缓存命中成本单列。两侧题内先行顺序由冻结面板决定，各占 50 次。
- 复核至少包括完整面板、200 次 SDK 召回及其选择请求、交付区间和上下文、回答与请求联合指纹及原生判分。失败时用新文件保留旧尝试，按相同设置只恢复不完整配对。开发轮的参考文字出现率只用于后验诊断，不参与排序、回答或跨任务复测。

#### 先看候选，再看答题

[开发回放记录](memoryagentbench-link-expansion-dev-report.md#语义关联的候选变化)只反映选择前的原文覆盖。最终的选择规则和原生答题分数不受这一步影响。

开发集的 `--reference-coverage` 在复核完成后汇总三个阶段。每个阶段前缀分别为 `pool`（可供选择）、`selection`（模型已选）、`visible`（实际交付）。`*_paired` 为两侧都有该阶段观测的有效对数，`*_exclusive` 为只有本侧含参考文字的题数。在这些题里，`*_exclusive_wins` 表示只有本侧答对，`*_exclusive_losses` 表示只有对侧答对。未出现的计数按零读。一侧没有可回放的选择时跳过该阶段，仍可比较实际交付。留出集禁用这些统计。

本轮原始答题和正式复核均保留运行提交。要独立复查新增的配对统计，可在原检出目录复用上面的环境，使用另一个输出名，明确把脚本路径指向 `1eb3af9707bb5344ca807237295a6a973d722b12` 的检出。用 `runpy` 只加载这一个统计脚本，让 SDK、原生运行器和模型适配器仍从冻结目录导入。

```bash
AUDITOR="$B/checkouts/evolution-1eb3af9707/benchmarks/merge_memoryagentbench_shards.py"
"$B/venv/bin/python" -c 'import runpy,sys; sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name="__main__")' \
  "$AUDITOR" --panel "$P" --split dev --receipt "$R.json" --verify-retrieval "$E" \
  --selection-max-tokens 1024 --reference-coverage --regrade "$U" "$C" "$D" --output "$R-paired-audit.json"
```

#### 语义关联配置的跨任务复测

[100 对有效题的结果与审计](memoryagentbench-ruler-qa1-semantic-links-report.md)包括初次超时记录和单对恢复。

[开发对照](memoryagentbench-semantic-links-dev-report.md)按事先规则选出 `hybrid-semantic-links`，固定同一检出 `bb6960a39ab6bedc2d53e483776e11a6f9a97eda` 和上面的环境。RULER QA1 197K 官方完整面板含 100 题，SHA-256 为 `280491a4fdfa6efac3859cd6d51f2c133e3eddc9c44077ead80290ca20d1d874`。原生 BM25 与候选都重新作答，沿用原生 50 token 上限。该面板曾用于其他策略，属于复测。只做原生判分和检索核验，不用参考文字诊断，不根据这一轮结果改选配置。

```bash
D="$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet"
C="$U/configs/data_conf/Accurate_Retrieval/Ruler/QA/Ruler_qa1_197k.yaml"
P="$B/receipts/memoryagentbench-ruler-qa1-holdout-panel-v1.json"
R="$B/receipts/memoryagentbench-ruler-qa1-197k-link-transfer-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split holdout --official-full --count 100 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline bm25 --candidate hybrid-semantic-links \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split holdout --receipt "$R.json" --verify-retrieval "$E" --selection-max-tokens 1024 \
  --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

### EventQA 128K 问题迁移复验

2026-12-13 在查看[反馈补查两组开发成绩](#首轮共享的反馈补查)前固定下列规则。选择只依赖 32K 开发集，EventQA 的题目和参考答案不进入选择逻辑。两个开发面板都需 100 对通过检索回放和原生判分。若多跳的反馈侧正确数严格增加、单跳不下降，则使用 `hybrid-feedback-compose`。否则使用调用次数较少的对照 `hybrid-session-compose`。不替换题目，不跨轮拼接。若开发面板未完成，不依据部分正确率选择候选。

使用 14 上已冻结的 `memoryagentbench-eventqa-128k-panels-v1.json`，SHA-256 为 `345054d2b3cf3c7f2e448ddd60e08f8c06ab0b137991858a6d03f1f191d38315`。在运行器提交 `6a28675612ee4d3e421a3aa7686746239d286eec` 用 `best-memory-mab-v1` 重算分割，3 份开发历史各抽 37、39、44 题，2 份留出历史各抽 57、63 题。这里仅启用留出 120 题，双方各先行 60 题。报告实际共同有效题数与失败，不少于 100 对才报告分数。

**独立性的边界**。在固定数据上仅用历史和原始问题做交集检查。用 `" ".join(q.casefold().split())` 归一化。128K 共 500 个不同问题，与 FactCon 单跳及多跳 32K 都无问题交集，历史也不存在相互完整包含。128K 开发与留出之间无相同历史、完整包含或重复问题。但 128K 的五份历史都包含对应 64K 的历史，也都被完整长度的历史包含，尽管三个长度之间没有相同的归一化问题。该复验只验证从 FactCon 到新问题的迁移，不能宣称整个项目从未用过这些历史或复现了完整长度的公开排名。

在反馈补查命令的同一环境，用原生 BM25 对照所选策略。配置及数据如下，保留模型、分块、温度、输入字符数和来源上限。官方配置规定答案上限为 40 token。编号选择的 1024 token 上限只用于记忆检索。模型凭据通过交互输入。

```bash
C="$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_128k.yaml"
P="$B/receipts/memoryagentbench-eventqa-128k-panels-v1.json"
D="$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet"
R="$B/receipts/memoryagentbench-eventqa-128k-bm25-transfer-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split holdout --count 120 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline bm25 --candidate "$CANDIDATE" \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split holdout --receipt "$R.json" --verify-retrieval "$E" --selection-max-tokens 1024 \
  --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

`CANDIDATE` 按本节规则填入。用同提交重算 BM25、SDK 检索、模型筛选指纹和原生判分。留出不运行参考文字覆盖诊断。

### MemoryAgentBench 答题回执

从 `e8346ca` 起，`official_memoryagentbench.py` 的 `answer_exchange` 协议为 `request-answer-finish-sha256-v1`。答题成功后立即记录联合 SHA-256，覆盖实际传给答题客户端的模型、温度和完整消息，以及思考开关、官方输出上限、原始回答和终止原因。沿用原有的回答记录，不额外保存提示原文、连接凭据或响应头。

用同一提交运行 `merge_memoryagentbench_shards.py --regrade`。复核器从官方分块、证据区间或摘要树重建交付文本，再用官方问题、系统模板和 `format_chat` 重建请求，核验指纹后才复算原生判分。即使判分失败，已有的回答仍要核对。没有成功生成回答的记录只能核对已完成的检索阶段。摘要重判保留原始答题指纹，另记裁判调用。此检查能识别意外错配，无法独立证明模型服务返回的真实性，原始回执仍需冻结并单独校验文件摘要。

协议发生破坏性变更。既有实验及已冻结的重试或迁移实验使用各自的提交复核，包括 `6a28675` 的反馈补查和 EventQA 128K 迁移。历史记录没有该字段，不能事后生成并宣称当时已验证。线上答题模板和计分函数均未修改。

### 有序词对的开发对照与跨任务复测

2026-12-13 在查看本轮答题成绩前固定以下规则。运行代码为 `c43f68d512c1cf78d49f168bb8b251d6a75cd400`。只用 FactConsolidation 32K 开发集决定是否保留有序词对。两个面板均须各自完成 100 对并通过检索与判分复核。若多跳正确数严格增加且单跳不下降，选用 `hybrid-bigram-compose`，其余情况沿用 `hybrid-session-compose`。复测与默认插件的启用是两项独立决定。开发差异和单份历史上的结果都不足以支持修改全局默认值。

沿用[首轮共享的反馈补查](#首轮共享的反馈补查)的 B、U、D、E、C、P、K 与 Python 环境。回答模板、分块、10 token 答题上限和原生评分不变。两侧各自建库，均以 16 条直接依据和 48 个关联名额扩展两轮，选择模型单批输入限制为 16,000 字符。插件接收的原始来源相同，词项和相邻词对可使筛选前的候选发生变化。因此本轮不共享模型选择。两侧都沿用原文顺序。每组按题单平衡先行方。

```bash
R="$B/receipts/memoryagentbench-factcon-${K}32k-bigram-compose-dev-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split dev --official-full --count 100 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline hybrid-session-compose --candidate hybrid-bigram-compose \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split dev --receipt "$R.json" --verify-retrieval "$E" --selection-max-tokens 1024 \
  --reference-coverage --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

单跳与多跳分别设置 K 为 sh 与 mh，再生成相应 C、P、R。重建时检查 `passage_selection.passage_features`、SDK 检索、编号请求与响应、区间、上下文、回答指纹和官方判分。参考文字仅在开发阶段离线统计。失败时保留原回执，以新文件名在副本上仅恢复未完成对。每次尝试都要保留。实际分母不足的轮次不发布成绩。

**固定复测目标**为 MemoryAgentBench RULER QA2 421K 的全部 100 题，使用原生 BM25。冻结面板 SHA-256 为 `ccf824495de8f6f48ee20959d2343783d8df3c2aa2dacf373a3485d2e8da2467`。在 14 上核对过，忽略大小写并归一空白后的问题文本与上述两组开发题无交集。历史也不同。该面板曾用于[另一种方法](memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1-report.md)，只含一份历史，不能称为从未使用的独立样本。不得按其结果改匹配特征、选择或提示。

```bash
C="$U/configs/data_conf/Accurate_Retrieval/Ruler/QA/Ruler_qa2_421k.yaml"
P="$B/receipts/memoryagentbench-ruler-qa2-holdout-panel-v1.json"
D="$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet"
R="$B/receipts/memoryagentbench-ruler-qa2-passage-transfer-v1"
"$B/venv/bin/python" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split holdout --official-full --count 100 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline bm25 --candidate "$CANDIDATE" \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$B/venv/bin/python" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split holdout --receipt "$R.json" --verify-retrieval "$E" --selection-max-tokens 1024 \
  --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

将 CANDIDATE 设为依据开发集规则选出的配置。沿用 RULER 官方输出长度，复测不计算参考文字覆盖。

### 关联依据复核对照

在 `e5e09b961926c859a11bf0d877f56433802d3d45` 预先固定两份[32K 开发面板](#共享模型选择的关联片段对照)，在 14 上分别比较单跳和多跳。沿用该节环境、官方完整面板和两条命令，输出前缀改为 `memoryagentbench-factcon-${kind}32k-reviewed-dev-v1`。运行器指定 `--baseline hybrid-expanded-compose --candidate hybrid-reviewed-compose`。运行和回放均增加 `--selection-max-tokens 1024`。复核须完成原生复判、检索回放和开发集文字覆盖诊断。

两侧独立建库、检索、作答，均使用 16 个直接片段、96 个关联名额、两轮扩展、单批 16000 字符、同一会话顺序和 48000 字符交付预算。仅在首批请求指纹、编号及响应一致时共享初选。候选侧每个去重起点提供三个补充名额，合并池内起点至少占四分之一。出现补充时用同一编号选择器复核一次，不改变原生答题提示、10 token 输出上限或评分。没有补充则沿用初选。复核额外消耗模型调用。两臂召回耗时包含不同次数的回放，不能当作线上延迟。

开发诊断中对照侧统计初选，候选侧统计最后一次实际选择，不合并两次命中的参考文字。最终可见性独立依据交付原文区间计算。仅当两个面板各有 100 个共同有效配对、多跳正确数严格提高且单跳不下降，才进入新的独立验证。两份题单复用同一历史，不互为留出。不得使用诊断中的答案筛选片段、改写提示或调整此轮参数。

[两组完整开发结果](memoryagentbench-reviewed-support-dev-report.md)正确数持平，不进入留出。

### 只复核新增片段

在[上轮](memoryagentbench-reviewed-support-dev-report.md)开发对照后，以 `cf64e27622ecb952c53b410ad00ed97d1b685038` 预先登记一次独立重跑。仅比较初选与初选加复核通过的补充，检验复核时保留原始关联是否有效。该实验继续复用开发题单，不具备独立留出效力。不得依据上一轮某题是否答对、是否增删证据来决定本轮运行方式。

14 服务器沿用[关联依据复核对照](#关联依据复核对照)的全部命令和参数，仅把候选改成 `--candidate hybrid-additions-compose`，输出前缀改为 `memoryagentbench-factcon-${kind}32k-additions-dev-v1`。候选仍用 3 倍名额和相同编号筛选器，只将 `review_scope` 指定为 `additions`。两臂从头检索和作答，初选只在同题内共享，绝不复用先前轮次的回答。保留全部 100 道多跳和 100 道单跳，原生提示、选择及回答上限、打分、先行顺序均不变。原生复判和检索重放必须全部通过。若任一面板共同有效配对少于 100、多跳未严格提高或单跳下降，均不推进下一阶段。通过时也只进入异源验证，不改默认。

开发诊断里的 `in_selection` 仍表示最后一次实际模型选择，`visible` 才包含保留的初选及复核通过的补充。逐题比较最终区间的集合包含关系，确认本轮预算下是否实际保留了起点。

### 复核新增片段的跨任务验证

**已暂停**。本节保留历史预登记，仅执行过面板预检。后续执行以[统一产品基线](product-baseline.md)为准，原开发轮结算见[研究归档](research-archive.md)。

2026-12-13 在单跳开发配对结算前登记。在上述两项开发条件同时通过时，将 `hybrid-additions-compose` 原样用于 EventQA 128K 全量 500 问，与原生 BM25 对照。如果未通过，不启动此实验。不使用迁移题目的得分或参考文本调整方案。在 14 上检出 `cf64e27622ecb952c53b410ad00ed97d1b685038`，沿用[共享选择实验](#共享模型选择的关联片段对照)的环境和上游路径。两臂按原生 4096 token 分块、40 token 回答限制和原生判分执行。只有候选使用编号选择，额外调用与耗时分开统计。

```bash
V="$B/venv/bin/python"
E="$B/models/multilingual-e5-small"
C="$U/configs/data_conf/Accurate_Retrieval/EventQA/Eventqa_128k.yaml"
D="$B/data/memoryagentbench-7ea06698/Accurate_Retrieval-00000-of-00001.parquet"
P="$B/receipts/memoryagentbench-eventqa-128k-official-500-v1.json"
OLD="$B/receipts/memoryagentbench-eventqa-128k-panels-v1.json"
R="$B/receipts/memoryagentbench-eventqa-128k-additions-500-v1"
"$V" benchmarks/official_memoryagentbench.py \
  --upstream "$U" --dataset "$D" --config "$C" --panels "$P" --split holdout --official-full --count 500 \
  --embedding-dir "$E" --budget 48000 --limit 10 --selection-max-tokens 1024 \
  --baseline bm25 --candidate hybrid-additions-compose \
  --base-url "$BASE_URL" --model qwen38_27b_junlian_tp4 --output "$R.json"
"$V" benchmarks/merge_memoryagentbench_shards.py \
  --panel "$P" --split holdout --receipt "$R.json" --verify-retrieval "$E" \
  --selection-max-tokens 1024 --regrade "$U" "$C" "$D" --output "$R-audit.json"
```

主结果报告全量 500 问的两侧覆盖和有效配对，有缺失时不得称为完整全题成绩。另按题目身份预登记 180 问，属于 3 份历史，分别 56、61、63 问。从官方顺序中移除[既有 128K 面板](#eventqa-128k-问题迁移复验)的开发题和留出题，再移除既有留出题所在的全部历史。旧开发面板中另有问题与这 180 问共用历史。该子集在本次迁移前未用于该配置的答题，不能与 500 问相加。必须分别有 100 个以上共同有效配对才报告各自的分数。分组仅用于报告，不影响运行器的输入、顺序或分配。

```python
import hashlib, json
from pathlib import Path

def reserve_keys(full_path, previous_path):
    """计算固定问题子集，输入只有两个面板文件。"""
    full = json.loads(Path(full_path).read_bytes())["panels"]["holdout"]
    previous = json.loads(Path(previous_path).read_bytes())["panels"]
    used = {tuple(key) for group in previous.values() for key in group}
    histories = {case.split(":")[0] for case, _ in previous["holdout"]}
    keys = [k for k in full if tuple(k) not in used and k[0].split(":")[0] not in histories]
    fingerprint = hashlib.sha256(json.dumps(keys, separators=(",", ":")).encode()).hexdigest()
    assert fingerprint == "5b7621953a8fcad2a500cfdc5f6b3e0bc432a024dd76b9195cc325f0e1ad353b"
    return set(map(tuple, keys))
```

新旧题单 SHA-256 分别为 `01497d55a417791f5b7c418be7c6e5ed89d2c22996af28d47c0eef23f598808c` 和 `345054d2b3cf3c7f2e448ddd60e08f8c06ab0b137991858a6d03f1f191d38315`。在启动前确认 500 个归一化问题互异，与两份 FactCon 32K 开发面板的问题无交集，历史间不存在完整包含。三个长度的 EventQA 存在历史内容重叠，故仅主张相对本轮 FactCon 的跨任务验证。
