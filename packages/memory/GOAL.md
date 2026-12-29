# BestMemory 持续研发目标

在 `bestlyg/best` 的 `packages/memory`（`main` 分支）上持续开发、验证和交付通用可插拔记忆。**自 2026-12-28 起，SOTA 研发与基准评估主体正式全面切换为 TypeScript 引擎（`packages/memory/typescript/`，Node 24 + `node:sqlite`）**；Python 仅作为外部基准评测壳、官方判分器与历史对照基线。用同一套官方 `qwen38-27b` 预设（TS 运行时），争取在 PersonaMem-v2、AgentMemoryBench、MemoryAgentBench、LoCoMo、LongMemEval-S、MemoryArena 和后续纳入的基准达到或超越可比 SOTA。允许直接破坏性改动（breaking change），延迟与成本照实记录。

## 2026-12-28 主线切换指令（重要：所有自动研发会话立即生效）

- **切换目标**：从本日起，停止在 Python 引擎上继续做新算法迭代，`session-d129cfb0-cde6-4c77-b9c7-2312316ab84c` 及后续所有 SOTA 研发/评测轮次**一律改为研发与测试 TypeScript 版本（`packages/memory/typescript/`）**。
- **运行方式**：统一评估入口 `packages/memory/scripts/eval.py` 已默认 `--candidate-runtime ts`（也可通过环境变量 `BEST_MEMORY_CANDIDATE_RUNTIME=ts` 或直接给原生 runner 传 `--candidate-runtime ts`），通过 `benchmarks/ts_candidate.py` ↔ `typescript/src/eval-bridge.mts`（NDJSON stdio 桥接）在 Node 24 上驱动真实 TS 引擎，同时复用全部 Python 基准评测器、官方判分器、宿主模型/Embedding/Reranker 与原生强竞品。
- **24 服务器环境**：`liyigang@192.168.110.24` 已安装用户态 Node 24（`$HOME/best-memory-eval/node/bin/node`，v24.11.0，支持 `node:sqlite` + FTS5）与 TS 编译运行依赖（`$HOME/best-memory-eval/ts-env`，`typescript@5.9.3`、`smol-toml@1.4.2`、`zod@4.0.0`）。`ts_candidate.py` 会在远端 checkout 自动增量编译 `packages/vfs/typescript` 与 `packages/memory/typescript` 并启动 TS 引擎。
- **优先事项**：优先用 TS 引擎复现并打穿 `qwen38-27b@2.0.1` 在各基准上的真实表现，把 `contracts/coverage.toml` 中的 `[partial]` / `[pending]`（如周期跨轨迹技能归纳、窗口排序、离线/在线去噪）直接在 TS 引擎上落地并验收；历史 Python 回执保留 `engine_runtime` 原身份用于对照，新 TS 回执显式记录 `engine_runtime: "typescript"` 与 `node_version`。

## 仓库与评估迁移

2026-12-23 起，持续研发、评估协议和回执从独立 `bestlyg/best-memory` 仓迁入本仓库：

- Python 引擎、回归用例和评估入口以本仓库 `main` 为准。迁移基线为独立仓 `116c43af`。在 `8595252` 重跑 `pnpm run test:memory`：420 项 Python 测试及 39 项子测试、26 项 Node 兼容性测试均通过。随后以 `ab8b066` 验证 `test:memory:integration`（2 项 Python、1 项 Node）及 `examples:memory`（双端均输出 `Project aurora`）；SOTA 研发仍仅使用 Python。
- 评估入口为 `packages/memory/scripts/eval.py`，本地和 24 服务器共用。
- 评估资产、模型、历史回执仍在 `liyigang@192.168.110.24` 的 `$HOME/best-memory-eval`。
- 远端运行使用 `scripts/eval.py --remote liyigang@192.168.110.24`，由本机发送已提交 HEAD 的 Git bundle。
- 迁移后首轮 PersonaMem-v2 日常检查 5 题：Full Context 3/5，`qwen38-27b@1.0.0` 2/5，0 胜 4 平 1 负。仅用于验证迁移链路，不改变正式结论。
- 独立仓保留历史回执与旧提交记录；新的代码、报告和默认配置只在本仓库更新。
- 24 上以 `2592bce` 和已提交的共享辅助模型配置完成 LoCoMo、LongMemEval-S、MemoryArena Travel、FactCon SH32K 预检，四项均为 `ready`（回执 `manual-x9NlUYma`）。PersonaMem-v2 在 `bc1d734` 上也通过官方评估器和 120 题验证面板的预检（`manual-izU9qy4G`）；该检查不启动 MemOS OSS 对照。MemoryAgentBench 的 ReDial 和 InfBench 在 `ab8dc1d` 上使用同一份共享辅助模型配置通过原生资源及题单预检（`manual-9z6sT8hR`）。FactCon 262K 单跳与多跳也在 `e22f19a` 上通过共享辅助模型配置和冻结题单的远端预检（`manual-lEx4WzAD`）；随后在 `0279f8a` 显式使用 `--factcon-agentmemory-runtime` 指定 24 的冻结原生安装 `agentmemory-24-native-r79rJM1f`，核对四个安装文件摘要后两项再次返回 `ready`（`manual-ekAJaVbF`）。两次均未启动模型或原生竞品进程。预检不计入评分覆盖。
- AgentMemoryBench ALFWorld 的 SkillNudge + streamICL 原生对照预检在 `8d807ee` 上未通过（24 回执 `manual-KouBhP7J`）：依赖探针 `faiss.IndexFlatL2(1792)` 无法导入 `faiss`。评估机三个现有 Python 环境在同一依赖路径下均不能导入；尚未开始评分。改用同一主机上历史对照的隔离资产根 `$HOME/best-memory-eval/receipts/alfworld-24-streamicl-Tpw90cqf/root`（通过 `--root` 指定，保留其 FAISS 1.11.0），以 `6f2c098`、同一共享辅助模型配置和原基线重跑，返回 `alfworld: ready`（`manual-xyRRwOrH`）。未修改共享环境，预检不计分。

新发起的在线主候选统一选择 `qwen38-27b`，首版 `1.0.0` 继承在线 Advanced。按预设版本、提交、实际插件装配、辅助模型、配置摘要和冻结题单核验。更换插件或参数须单独记录。已运行和已冻结批次保持原身份，历史领先成绩不转移给新预设。基准名、题型和数据集均不能参与预设选择。

- **`qwen38-27b@2.0.0` / `2.0.1` 晋升说明（2026-12-26/27）**：在单套配置 `examples/advanced_unified_v2.toml` 完成全部 13 个公开开发面板零退化复验，并在 8 项同批直面强外部对手对比（FactCon 32K/262K SH/262K MH vs `agentmemory`、LongMemEval-S 116/120 vs `MemOS OSS`、LoCoMo 315/330 vs `Counterparts Conan`、PersonaMem-v2 102/102 vs `MemOS OSS`、DBBench 151 & OSBench 150 vs `SkillNudge + streamICL`）及 EventQA 500（胜 BM25 与官方）全部净胜后，正式晋升为 Python SDK 官方预设（[qwen38_27b.py](python/src/best_memory/presets/qwen38_27b.py)）。随后在 `qwen38-27b@2.0.0` 零外置 TOML 直跑 EventQA 500 时发现：两本富含短对白的长篇小说片段中位长度落至 75–128 字符，被 `median >= 150` 误关扩展（总分 403/500），而原子事实/短对话（FactCon 32K/262K、ReDial）上四分位 `p75` 均仅 61–66 字符（最大 133），5 本 EventQA 的 `p75` 均达 154–342 字符；`2.0.1`（`b969e9c`）将 `CrossEncoderPassageFilter` 粒度门控由中位数改为上四分位 `p75 >= 140`，兼顾含对白长叙事与原子事实零误扩。原 `qwen38-27b@1.0.0` 历史回执保持原身份，正式留出继续封存。

## 私有化部署与延迟边界

以客户私有化部署为主要场景。后台形成、反思、聚合和索引优先追求记忆质量，允许充分使用模型、Token 和交叉验证。查询理解、召回、重排、补查及上下文组装属于在线请求路径，持续看 P50、P95、P99、首 Token 及端到端延迟。优先把可复用计算前置，隔离在线与后台资源，同时保证更新、撤回及索引偏移的一致性。模型调用成本单独记录，选型以实际效果、泛化和在线体验为依据。

用户请求必须等待的写入、索引和异步任务也计入在线耗时。原始消息可按权限召回，派生提取可晚于首次读取。在线性能暂无固定毫秒门槛，报告同时标注样本数和未测项。曾因后台计算量或 Token 较高而搁置的有效候选可重新验证，评估其质量收益、资源隔离和实际用户等待。后台仅使用当时可见的数据，继续遵循原生预算和时间顺序。

## 研发与验收

- **声明式记忆层契约（2026-12-26）**：新增形成或记录插件（`SpaceProcessor` / `Reviewer` / `Curator` 等）须声明 `consumes_layers` 与 `produces_layers`（数据层松耦合，不硬绑定具体上游插件名）；`BestMemory(..., strict_layer_contracts=True, external_layers=...)` 与 `app.layer_contracts()` 在启动时校验上游覆盖与 `eager_processors` 顺序，且不改变 `EngineConfig` 序列化字段与已有 `qwen38-27b@1.0.0` `config_sha256`（`aa0b9ad3...`）。
- 日常改动用 3～5 题查回归，算法候选用 20 题筛选。发布预设前固定同一提交、模型、装配、预算和公开开发池，覆盖 OmniMemEval、AgentMemoryBench、MemoryAgentBench、MemoryArena 四个框架。每个列入发布结论的子项至少 100 个共同有效配对。保留整组任务，组数、任务数、独立历史数分列。容量不足或未通过的子项照实报告，不重复累加、不按结果筛题、不借用最终留出。开发结果与完整官方协议、独立留出验收分开。[分级运行与样本复核](benchmarks/README.md#分级运行与样本复核)
- 保留独立的原始来源、语义库、文件正文与向量索引抽象，以及动态来源、授权范围、版本、撤回和证据追溯。视图、Reviewer、Curator、召回及组装可经插件、生命周期和事件注入。
- 优先改进事件形成、场景组织、画像与事实演化、执行经验和证据交付。使用可见业务输入驱动策略。基准身份、题型、答案和隐藏标注只用于采样或评分。
- 用冻结回放和小样消融筛选方案，结合实际答题和行动收益决定是否更新 SDK 默认。保留配置指纹、实验依据和 Git 可回退版本。正式验证时冻结整个配置，按官方协议对照同环境的最强可比方案。样本允许时每项至少 100 个共同有效配对，补足官方范围及独立留出。
- 本地和远端共用 `uv run --no-project scripts/eval.py`。每轮从 `results/<run-id>/report.md` 进入，跟踪可留存来源、记忆版本、实际索引、候选及淘汰、模型输入和评分。禁存来源遵循来源策略，回执排除模型凭据。新一轮验证迁至 `liyigang@192.168.110.24`，沿用 `$HOME/best-memory-eval`。历史回执按实际执行主机归档。

## 同环境竞品主对照与进度

**项目内达标规则**　每个 Benchmark 按子任务和原生主指标单独判定。当前配置在 24 同环境的冻结题单上严格超过指定原生竞品，即记为该配置的「本轮 SOTA（项目口径）」。用共同有效样本和未舍入分数，平局不达标。无需额外的领先幅度、显著性或样本量门槛。记下配置版本、对照、有效分母和差值，禁止将历史胜出结论移给不同配置。单项领先只归属该项。基础线、公开上下文重答和专项干预单列。主对照清单随 [评估代码](benchmarks/project_sota.py) 冻结。

- PersonaMem-v2 的 TypeScript `qwen38-27b@2.0.1`（SDK `ecb9f19`，归档读取器 `d1872c3`）已独立复判 **93/118** 位用户。原批次 **88** 对共同有效，候选 **54/88**，同批原生 MemOS OSS **47/88**（13 胜、69 平、6 负）。第 **68** 题已复判补跑（双方 **0/1**）。第 **79** 题用原冻结引擎补跑形成并复用已核验的原生对照，候选答对、原生 MemOS OSS 答错。计入两次已验证补跑后，**90/93** 对有效，双方 **55/90（61.11%）对 47/90（52.22%）**，差 **+8.89** 个百分点（14 胜、70 平、6 负）。第 **20、83** 题用原冻结候选复现同一原文引用坐标错误。修复版 `54882ea` 的第 **20、83** 题均已独立复判，**2/2** 对共同有效，两臂各 **1/2**。两题分别为双方均答错、双方均答对，使用原历史、提示和已核验原生 MemOS OSS 归档。修复版配对单独记录。[归档恢复与复核](benchmarks/monorepo-migration.md#personamem-v2-冻结-typescript-候选的归档读取恢复)
- PersonaMem-v2 的常驻事实开发消融（`1366e2c`）已复判首 **20** 位用户，**19** 对共同有效。原召回加常驻事实 **11/19**，原召回和同题原生 MemOS OSS 归档各 **10/19**。追加的第 **21–40** 位用户已全量复判，**18/20** 个三侧有效配对，常驻事实 **10/18**，原召回 **13/18**，同题原生 MemOS OSS 归档 **11/18**。常驻事实在 **18** 道有效题均改变入模正文，相对原召回 **0 胜、15 平、3 负**，相对同题原生 MemOS OSS 归档 **1 胜、15 平、2 负**。只占用剩余预算的事实追加已完成离线预检，**9/16** 份可复原交付新增事实。第 **41–60** 位用户的原生开发配对已全部复判。**20/20** 题三侧共同有效，**12** 题改变入模。追加事实 **16/20**，同批原召回 **15/20**（**+5.00** 个百分点，2 胜、17 平、1 负），同题原生 MemOS OSS 归档 **13/20**（**+15.00** 个百分点，3 胜、17 平、0 负）。同一配置在第 **61–80** 位用户已结算，**18/20** 组三侧共同有效，**7** 题改变入模正文。追加事实 **8/18**，同批原召回 **10/18**（**−11.11** 个百分点，1 胜、14 平、3 负），同题原生 MemOS OSS 归档 **8/18**（3 胜、12 平、3 负）。[交付与判分回执](benchmarks/monorepo-migration.md#personamem-v2-常驻事实交付回放与原生配对)
- LoCoMo 的 TypeScript `qwen38-27b@2.0.1`（`950d17e`）已独立复核同批原生 MemOS OSS 首段历史的全部 **152** 道题，共同有效 **125** 对，**110/125 对 104/125**（**+4.80** 个百分点，13 胜、105 平、7 负）。Counterparts Conan 的两段冻结开发历史已完成 **330/330** 题，同批共同有效 **318** 对，**274/318 对 262/318**（**+3.77** 个百分点，27 胜、276 平、15 负），另 **12** 对无效。项目主对照 MemOS OSS 仍按原题序结算。MemOS OSS 的 **8** 段历史共 **1,307/1,307** 条原生检索已落盘，第二段 **178/178** 题已全部独立复判，**161** 对共同有效，**135/161 对 124/161**（**+6.83** 个百分点，21 胜、130 平、10 负）。前两段已全部复判 **330/330** 题，**286** 对共同有效，**245/286 对 228/286**（**+5.94** 个百分点，34 胜、235 平、17 负）。计入其余 **44** 对的已知单侧判分，冻结 **330** 题的净差界限为 **+1.52 至 +16.36** 个百分点。第三份历史已独立复判 **7/123** 题，**6** 对共同有效，TypeScript 与同批原生 MemOS OSS 各 **5/6**（1 胜、4 平、1 负）。一题用原答案和原裁判请求补判后仍无法解析。前三份历史已合计复判 **337/453** 题，**292** 对共同有效，TypeScript **250/292**、同批原生 MemOS OSS **233/292**（**+5.82** 个百分点）。其余历史沿原题序继续。[独立复核与回执](benchmarks/monorepo-migration.md#复核进行中的两项原生评分)
- LongMemEval-S 第 **16–24** 题的 TypeScript `qwen38-27b@2.0.1`（`950d17e`）和同批原生 MemOS OSS 已独立复判，**9/9** 对有效，双方各 **9/9**（0 胜、9 平、0 负）。其中第 **23、24** 题恢复原生检索后，两臂均为 **2/2**。第 **25** 题首次隔离恢复在写入该历史时读超时。相同工作进程契约下的单题补跑已取得 **1/1** 条经核验的原生检索，等待候选归档后配对。原始失败回执及前九对评分均已保留。第 **1–10** 题的历史原生检索缺少实际出站查询摘要，已用相同工作进程契约和原冻结题序启动隔离原生检索。第 **11–15** 题的早期复判保留 **4/5** 对有效，TypeScript **4/4**、原生 MemOS OSS **3/4**（**+25.00** 个百分点，1 胜、3 平、0 负）。[复判与调度回执](benchmarks/monorepo-migration.md#为已完成的历史提前执行原生配对)
- LongMemEval-S 的冻结候选归档达到 **27/120** 份历史时，第 **9、25** 题的候选库持续逾 12 小时为空。第 **25** 题原生 MemOS OSS 检索已核验，待候选配对。第 **25** 题隔离重跑复现了首次写入请求被 Node 桥接拒绝，两题原历史均含会被 Node 当作帧边界的 **U+2028**。评估桥接改为用 JSON 转义传输 **U+2028/U+2029**，本地真实 Node 回归通过。24 已按原装配离线写入第 **9** 题 **506** 条、第 **25** 题 **477** 条来源并原样读回含分隔符的正文。第 **9、25** 题的隔离在线形成已写入候选库。第 **25** 题累计写入 **477** 条版本，配对待候选归档。第 **1–10** 题中已独立复建第 **1–8、10** 题的 **9/10** 份候选入模正文。第 **9** 题在隔离形成。前十题的第 **1** 题已取得严格溯源的原生 MemOS OSS 检索，通过候选与对照预检并开始原生评分。其余题继续补取出站查询回执。原冻结队列继续运行。[归档取证与回归回执](benchmarks/monorepo-migration.md#为已完成的历史提前执行原生配对)
- LoCoMo 在两份公开开发历史上完成会话成组消融。原序与成组均为 **19/20**，逐题同分。在三侧共同有效的 **15** 题上，两种交付均为 **14/15**，原生 MemOS OSS 为 **10/15**。[交付与原生配对](benchmarks/monorepo-migration.md#按会话组织已选证据)
- InfBench 的原生 MemOS OSS 已落盘 **13/100** 道检索回执，**12** 道可用。第 **10** 题经传输重试回移植版复放 **119** 份摘要响应后，形成仍停在同一个未完成请求，**0/1** 对有效。隔离诊断确认同一摘要请求在 **1,024** 和 **2,048** token 两次均以 `length` 结束。新增通用可选的 **4,096** token 摘要重试，两档原上限都截断时才触发。冻结回移植 `ecdec27` 用 **119** 份已核验响应续跑，在保存 **125** 份有效摘要后完成第 **10** 题，**1/1** 对共同有效，原生 F1 **47.06% 对 MemOS OSS 0%**。第 **11** 题使用传输重试候选 `2128ddf` 完成一次配对尝试，TypeScript 在摘要形成阶段中止，**0/1** 对有效，原生 MemOS OSS 单侧 F1 为 **5.13%**。离线从冻结归档复放 **64** 份摘要。同一未完成请求在 **1,024** 和 **2,048** token 均被截断。冻结回移植 `ecdec27` 启用条件式 **4,096** token 重试，逐份保留原 **64** 份摘要并在累计 **84** 份时完成形成。第 **11** 题续跑 **1/1** 对共同有效，双方均正常结束，原生 F1 均为 **0%**。第 **12** 题在独立存储恢复原生 MemOS OSS 检索，前 **11** 条原始回执逐条一致。该题已完成独立复判，**1/1** 对有效，TypeScript `2128ddf` 摘要树加摘录 **F1 19.92%**，同题原生 MemOS OSS **13.70%**（**+6.22** 个百分点）。首批 **3** 题按原摘要树完成评分，**2/3** 对有效，TypeScript 平均 F1 **5.48%**，原生 MemOS OSS **9.56%**（**−4.08** 个百分点，0 胜、0 平、2 负）。独立复判了 **5** 个原生分数。第 4 题的独立原摘要树配对为 **4.32% 对 14.74%**（**−10.42** 个百分点）。原生检索与全量配对继续进行。[原生配对与入模复核](benchmarks/monorepo-migration.md#infbench-前三题原生配对)
- InfBench 冻结题单首题的形成失败已复现并修复。摘要节点混用直接原文和派生来源时，评估入口按原始分块位置恢复节点内顺序，再核对整棵树的完整覆盖。使用已保存的 **88** 次摘要响应重建了 **7** 条证据，完整覆盖 **95** 个原始分块。原生补评 **1/1** 对有效，摘要树 **F1 50.00%**，原生 MemOS OSS **13.73%**，相差 **+36.27** 个百分点。候选重新作答，独立复判覆盖双方。[故障和离线回放](benchmarks/monorepo-migration.md#infbench-首题形成恢复)
- InfBench 摘要树的原文摘录在另一组 **4** 份公开开发历史上经原生答题与判分复核，平均 F1 从 **7.59%** 升至 **19.13%**（**+11.54** 个百分点，3 胜、1 平、0 负）。这轮对照是原摘要树，另 **8** 份公开开发历史已完成同一策略复测，平均 F1 **44.06%→45.59%**（**+1.53** 个百分点，4 胜、0 平、4 负）。摘录方案（`50f0d98`）首次与原生 MemOS OSS 同题配对，在原冻结题单第 **5** 题达到 **F1 51.66% 对 18.18%**（**+33.48** 个百分点，**1/1** 对有效），两份官方判分均已复算。第 **6** 题在 `4d08303` 上已独立复判，摘要树加摘录 **F1 50.00%**，原生 MemOS OSS **36.92%**，差 **+13.08** 个百分点。第 **7** 题以原协议和已保存的 **10** 次摘要响应恢复形成，复判 F1 为 **19.96% 对 14.97%**。第 **8** 题仍为 **39.44% 对 0%**。第 **7–8** 题现有 **2/2** 对有效，平均 F1 **29.70% 对 7.49%**（**+22.21** 个百分点），双方四份原生判分均已复算。第 **9** 题在两次形成失败后按原协议从 **19** 份已核验摘要响应的断点续跑，最终 **1/1** 对有效。独立复判 F1 为 **59.73% 对原生 MemOS OSS 17.31%**（**+42.42** 个百分点），两侧均正常结束生成。第 **10** 题首次配对在候选形成阶段失败（**0/1** 对有效，同批原生 MemOS OSS 单侧 F1 **5.97%**）。首次续跑在形成阶段再次中止，摘要归档由 **107** 份增至 **119** 份。已独立复核这 **119** 份响应，并按原协议启动后续续跑。[选材规则与复核回执](benchmarks/monorepo-migration.md#infbench-摘要节点的原文摘录消融)
- InfBench 的 TypeScript 摘要树新增按交付字符预算确定相邻分组宽度的选配。24 用三份冻结开发历史和固定合成响应回放，摘要请求数 **178→28**，全部原始分块按序可追溯。试验按原题序选定第 **13–15** 题，对照两种分组并分别用原生 MemOS OSS 配对。第 **13** 题字符预算分组已独立复判，**1/1** 对有效，F1 **48.42% 对同批原生 MemOS OSS 11.76%**（**+36.66** 个百分点，1 胜、0 平、0 负）。默认分组在原批形成中断，**0/1** 对有效。隔离补跑 **1/1** 对有效，候选 F1 **47.83%** 对同次补跑原生 MemOS OSS **5.42%**（**+42.40** 个百分点）。两次评分各自复判。第 **14** 题两种分组各 **1/1** 对有效。字符预算分组 **42.78% 对同次原生 MemOS OSS 17.48%**，默认分组 **5.71% 对同次原生 MemOS OSS 19.63%**。形成分别完成 **5**、**33** 次摘要请求。第 **15** 题继续评估，第 **16–20** 题按原冻结题序登记复验，两种分组均启用相同的条件式摘要重试。[分组证据与线上试验](benchmarks/monorepo-migration.md#infbench-按字符预算组织摘要分组)
- ALFWorld 冻结开发归档的 **120** 条实际行动轨迹在原 **2400** 字符预算下有 **44** 条丢失末步观察。TypeScript 可选成形策略 `retain_trace_tail` 在同预算离线复算中保留 **120/120** 条末步观察。两种策略均交付 **1133** 个历史步骤。原 `fbac37e` 候选回移植后以 `6a53dcf` 启动同题序 **20** 局原生配对，使用原生 SkillNudge + streamICL、原提示和共享生成限流。[离线复算与原生试验](benchmarks/monorepo-migration.md#周期技能形成中的历史轨迹末步观察)

- EventQA 的 500 题开发池已完成首份历史的同题原生配对。**100/100** 对有效，TypeScript `7e51c63` 的原生 SubEM 为 **80/100**，同批原生 MemOS OSS **82/100**，差 **−2.00** 个百分点（11 胜、76 平、13 负）。双方 **200** 项判分已独立复算。参考字面全部在题面出现，覆盖统计在这份历史上无法区分检索质量。TypeScript 与其冻结归档的 **100** 份原生请求一致，只有一个答案改变，得分 **81/100→80/100**。第二份历史 **100/100** 题已全部独立复判，**100** 对共同有效，**83/100 对 82/100**（**+1.00** 个百分点，8 胜、85 平、7 负）。两份完整历史合计 **163/200 对 164/200**（**−0.50** 个百分点）。第二份历史的 **100** 份候选原始请求与原生复评分支一致，逐题回答也一致。两份历史都无历史独有参考字面。原生 Neo4j 实例退出后，原队列发布的第三份历史 **100** 条检索正文均为空，缺少重排收件，独立预检 **0/100** 条可计分。前 **200** 条检索与两份评分仍有完整回执。隔离恢复继续按原工作进程契约形成第三份历史，后续评分控制器已按已核验检索接续原题序。[原生配对与字面覆盖](benchmarks/monorepo-migration.md#eventqa-首批原生-memos-配对) 移除长文短名单的 `72e8612` 开发消融另有 **20/20** 对有效，SubEM **13/20（65.00%）** 对同批原生 BM25 **17/20（85.00%）**，差 **−20.00** 个百分点（0 胜、16 平、4 负）。[短名单消融回执](benchmarks/memoryagentbench-redial-transfer-report.md#同题跨批次对照与长文短名单消融)
- ReDial 内置 TypeScript `qwen38-27b@2.0.1`（`ecb9f19`）的 **200/200** 对已独立复判。Recall@5 **13.17% 对同批原生 BM25 15.83%**（**−2.67** 个百分点，12 胜、169 平、19 负）。章节选材 `72e8612` 在相同题单及原生协议的 **200/200** 对已全部独立复判。Recall@5 **16.00% 对同批原生 BM25 15.83%**（**+0.17** 个百分点，15 胜、168 平、17 负），前 **178** 对原始回执与判分逐条一致。固定两臂实际交付来源的并集，Python 与 TypeScript 章节过滤器在此前 **173** 题的 **3,909** 个查询与来源组合上选择一致。章节选材与同批原生 MemOS OSS 的首 **16/200** 题已复判，**16/16** 对有效，双方 Recall@5 均为 **9.38%**，逐题持平。同题归档 BM25 也为 **9.38%**。使用完整 200 题 MemOS 检索的批次已独立复判自身前 **178/200** 题，**178/178** 对有效，章节选材 Recall@5 **14.42%**，同批原生 MemOS OSS **14.33%**，差 **+0.09** 个百分点（15 胜、147 平、16 负）。离线复核前 **133** 对同批入模证据，原生对照独有的 **41** 次字面参考片名覆盖有 **36** 次仍在候选已选的完整来源中。**15** 道候选负题中有 **9** 道的字面参考片名集合相同。[ReDial 章节扩测回执](benchmarks/memoryagentbench-redial-transfer-report.md#typescript-章节选材-200-题原生-bm25-结算) 同题跨批次复核扩至 **200** 题，默认装配 **13.17%**，章节选材 **16.00%**（19 胜、168 平、13 负），两批 BM25 入模与得分逐题一致。章节选材漏交的 **28** 次 BM25 已交付参考片名中，**26** 次仍可在实际所选完整来源中找到，只有 **3** 次落在章节选材负题。保留首来源完整原文的离线试验将字面覆盖从 **116** 次降至 **113** 次。[全量交付核对](benchmarks/memoryagentbench-redial-transfer-report.md#全量同题交付复核)移除长文短名单的 ReDial 开发消融已独立复判 **20/20** 对，Recall@5 **14.17% 对同批原生 BM25 24.17%**，差 **−10.00** 个百分点（1 胜、16 平、3 负）。同一批的 **20** 份 BM25 原始请求已核验可在相同冻结题单复用。EventQA 继续按原题序评分。[跨任务消融](benchmarks/memoryagentbench-redial-transfer-report.md#同题跨批次对照与长文短名单消融)
- Travel 的 TypeScript `ecb9f19` 原批次已独立复判原生 Hy-Memory 主对照的 **2/20** 组（137、145），**16/16** 位旅行者共同有效。等组官方 **PS 18.75% 对 0%**，**SPS 90.10% 对 94.79%**，**SR 均为 0%**。向量窗口修复 `71c0d5e` 的 **20** 组队列继续运行。前 **13/20** 组均已退出，原队列暂为 **0** 个共同有效配对。第 **217** 组确认同样在原生 Hy-Memory 历史写入时发生本机 HTTP **300 秒**超时，已通过隔离补跑预检，等待前置三组队列结算。组 **40、145、155** 的原生 Hy-Memory 写入在本机 HTTP **300 秒**处超时，已按原顺序启动隔离补跑，沿用双臂 **1,800 秒**本机记忆时限和 **900 秒** Agent 时限。组 **40** 的补跑已进入原生 Hy-Memory Agent 作答，同一网关请求及其补发均超时，该组仍为 **0** 对有效。组 **145** 的隔离补跑已独立复判 **8/8** 位旅行者，官方 **PS 37.50% 对 0%**、**SPS 96.88% 对 83.33%**、双方 **SR 均为 0%**。组 **155** 继续运行。组 **237、35** 分别在候选读取记忆、Hy-Memory 写入时达到本机 HTTP **300 秒**上限，沿用组 **137** 验证过的双臂 **1,800 秒**本机时限补跑后，组 **35** 独立复判 **6/6** 对有效，官方 **PS 16.67% 对 0%**，**SPS 72.22% 对 88.89%**，**SR 均为 0%**。组 **237** 的 Hy-Memory 在相同请求及补发中返回空 `length`，**0/8** 对有效，候选的八轮原生轨迹已留存。组 **244** 用 `fcd5f8d` 恢复候选原生轨迹，仅补跑 Hy-Memory 对照后独立复判 **6/6** 对。官方 **PS 50.00% 对 0%**、**SPS 91.67% 对 83.33%**、**SR 均为 0%**。已修复后续恢复漏带原始用量回执的问题。组 **129** 在同一次 Hy-Memory 请求及补发中均收到空 `length`（**0** 对有效），用修复后的冻结评估入口排队，等待组 **217** 结算。组 **1** 的原生 Hy-Memory 在交互后的记忆写入达到 **300 秒**，**0/8** 位旅行者有效。冻结入口的隔离补跑使用双臂 **1,800 秒**本机记忆时限，排在组 **129** 之后。组 **70** 最新补跑中 Hy-Memory 的同一请求及补发均返回无正文、无工具调用的 `length`（**0/7** 对有效）。组 **137** 的原生 Hy-Memory 记忆写入在本机 HTTP **300 秒**处超时（**0/8** 对有效）。已单独补跑组 137，沿用冻结 SDK、题单、原生提示与 **900 秒** Agent 时限，本机记忆 HTTP 时限对两臂均为 **1,800 秒**。补跑已独立复判 **8/8** 对。TypeScript 对同批原生 Hy-Memory 的 **PS 为 25.00% 对 0%**，**SPS 为 85.00% 对 87.50%**，**SR 均为 0%**。[故障回执与分片复核](benchmarks/monorepo-migration.md#typescript-travel-分片恢复与独立复核)

- MemoryArena Search 原批次首组的原生 BM25 已复核全部 **10** 步，候选形成中断，**0/1** 组共同有效。原归档 **131,065** 字符的记录离线复放生成 **205** 个向量窗口并触发上限。修复候选 `0e01829` 用 **64** 个分布窗口完成索引并保留原文，按原生 BM25、原题单与共享限流重跑 **110** 组，已独立复核 **3/110** 组，**2/3** 组共同有效，两臂 **PS 均为 30.00%**，TypeScript **SR 0%**、同批原生 BM25 **SR 50.00%**（末题 0 胜、1 平、1 负）。第 **599** 组候选第二步没有文本作答，原生回退结果超出裁判容量。冻结回放确认原候选把 **68,713** 字符的历史整条跳过，现有向量摘录选配在同一预算交付 **801** 字符。该选配已在原生快速开发档的新冻结组 **865** 启动与 BM25 的配对。[调度与网关回执](benchmarks/monorepo-migration.md#memoryarena-search-共享生成限流)

- MemoryArena Math 和 Physics 的 TypeScript `qwen38-27b@2.0.1`（SDK `950d17e`）已在共享生成限流下启动原生长上下文配对。冻结开发范围为 Math **20 篇／172 题**、Physics **10 篇／45 题**。Physics 前 **2/10** 篇论文有 **8/8** 个共同有效会话。独立复判中，候选 **8/8**、同批原生长上下文 **7/8**（1 胜、7 平、0 负），官方等篇 PS **100% 对 90%**（**+10.00** 个百分点），双方 SR **100%**。[冻结队列与复判回执](benchmarks/monorepo-migration.md#memoryarena-math-与-physics-共享生成限流)
- Math 首篇的原批次两次触及向量分块上限，**0/10** 个共同有效会话。候选 `ab3a610` 的索引修复在原 SQLite 和正文归档上通过复放，**64** 个向量窗口连续覆盖 **44,130** 字符，原文可按权限读取。Physics 第三篇也因同一错误在原批次两次失败（**0/4** 个共同有效会话）。原冻结评估器的隔离修复版 `5d3268a` 已按原提示、题序、共享限流及原生裁判独立重跑两篇。[归档复放与重跑回执](benchmarks/monorepo-migration.md#math-首篇向量容量故障复放)
- 修复版 `5d3268a` 已独立复判 **18/30** 篇，共 **114** 个有效配对。Math **8/20** 篇，TypeScript **15/69** 对同批原生长上下文 **14/69**（5 胜、60 平、4 负），等篇 **PS 25.07% 对 22.54%**（**+2.53** 个百分点），**SR 均为 25.00%**。Physics **10/10** 篇，双方 **17/45 对 15/45**（3 胜、41 平、1 负），等篇 **PS 43.19% 对 37.36%**（**+5.83** 个百分点），**SR 30.00% 对 20.00%**（**+10.00** 个百分点）。其余论文按冻结题单继续评分。[整池接管回执](benchmarks/monorepo-migration.md#修复版接管-math-与-physics-开发题单)

- Shopping 的 TypeScript `950d17e` 冻结开发批次已独立复核 **2/20** 组，共 **12/12** 步有效。组 72 的原生 PS 为 **38.33% 对 MAGE 44.44%**，组 21 为 **31.67% 对 16.67%**。两组等权 PS 为 **35.00% 对 30.56%**（**+4.44** 个百分点，逐步 6 胜、3 平、3 负），两侧 **SR 均为 0%**。**24** 项官方奖励已离线复算。组 **133、60** 的 MAGE 补跑等待原队列释放商品服务资源。组 **6** 两侧均遇到商店连接故障。候选从终止快照续跑，保存 **9** 份已有效的候选批次轨迹，并记录商店进程退出状态。组 **6** 的 MAGE 补跑通过原契约预检。候选目前完成 **7/20** 组，最后一次商店退出后已保存 **15** 份有效臂。新候选续跑已通过冻结协议核验，等待现有三个 MAGE 商店任务结束后，从同一检查点继续剩余臂。组 **85** 的原生 MAGE 在首步后遇到本机商店拒绝连接。该组已按原生运行契约通过补跑预检，等待候选有效回执及既有商店进程释放资源。组 **148、64、17、134、29** 的原生 MAGE 也在店铺交互中遇到本机连接拒绝，五组补跑已逐组通过原生契约预检。控制器等待既有商店任务收尾，按原题序配对有效的候选归档。已复核原生配对为 **2/20** 组。[阶段回执](benchmarks/monorepo-migration.md#typescript-shopping-组-72-候选恢复)

- OSBench 当前 TypeScript 内置 `qwen38-27b@2.0.1`（`ecb9f19`）与同批原生 SkillNudge + streamICL 的首 **125/150** 题已独立复判。共同有效 **124** 对，TypeScript **112/124（90.32%）**，原生对照 **115/124（92.74%）**，相差 **−2.42** 个百分点（0 胜、121 平、3 负）。周期技能批次独立复判至 **63/150** 题，**63/63** 对有效，TypeScript **57/63（90.48%）**，同批原生对照 **58/63（92.06%）**，相差 **−1.59** 个百分点（0 胜、62 平、1 负）。默认装配三道负题的候选工具输出均包含判分接受的值，分歧出现在最终答案选择。原文条数上限的全量 **150** 题已通过装配预检，等待默认装配队列结算。此前 ALFWorld 使用的原文条数上限 **12** 已在 24 启动 **20** 题 OSBench 原生迁移试验，**20/20** 题已经独立复判，**20/20** 对有效，候选和同期原生对照均为 **19/20**（0 胜、20 平、0 负）。对齐相同 **20** 题，默认装配与同期原生对照也各为 **19/20**，两批候选逐题同分，候选首轮记忆字符数中位数由 **23,441** 降至 **2,936.5**。[阶段回执](benchmarks/monorepo-migration.md#typescript-osbench-冻结前缀独立复核) · [诊断与迁移](benchmarks/monorepo-migration.md#osbench-已复判负题的工具观察与最终选择)

- ALFWorld 的 TypeScript 正文技能排序筛选（`7db73bf`）已完成 **20/20** 对原生重放，候选 **12/20（60.00%）**，同期 SkillNudge + streamICL **14/20（70.00%）**，相差 **−10.00** 个百分点（1 胜、16 平、3 负）。行动证据修复已回移植到 `fbac37e`，在同一冻结 20 局题序上从空状态启动候选和原生对照。全部 **20/20** 局已独立复判和结算，**20/20** 对有效，修复候选 **12/20（60.00%）**，同批 SkillNudge + streamICL **15/20（75.00%）**（**−15.00** 个百分点，0 胜、17 平、3 负）。另有 `32727c2` 的 120 局周期技能装配历史领先回执。TypeScript `c6a8fca` 修复技能前置失败时丢失已选技能的问题，隔离回移植 `d37f81f` 已复判同一冻结 **20** 局中的前 **6** 局，**6/6** 对共同有效，候选 **3/6**、同批原生 SkillNudge + streamICL **4/6**（**−16.67** 个百分点，0 胜、5 平、1 负）。首局从空记忆开始，两臂的首个模型请求与上一批同局逐侧一致。第二局候选交付一个历史样例，两臂均未通过。[技能排序筛选与复跑](benchmarks/monorepo-migration.md#用正文索引给持久化技能排序)

以下完整范围、竞品池覆盖及独立留出要求用于对外宣称榜单最优和跨任务发布验收。项目内判定不需要等待这些步骤。

每个 Benchmark 的官方子任务和主指标优先以同环境实测最强的可比外部竞品为主对照。事先冻结竞品池、主指标及方向、题单和正式验收范围，按同一批共同有效配对比较。当前主候选使用 `qwen38-27b` 预设，完整组合、前版 Advanced、其他竞品和 Full Context、BM25 等基础基线单列。曾用 Recommended 或其他研究装配的结果保留原标签。公开榜单和发布上下文的同模型重答各自标注口径。竞品池尚未覆盖完整时，单独标明「最强对照待验证」，保留已经核验的项目内结论。

迁移验收后的严格同环境对照在 24 执行。后台提取、摘要、规划、补查、LLM 重排、作答和模型裁判均使用同一网关的 `qwen38_27b_junlian_tp4`。逐角色核验实际请求和返回模型、采样、思考、上下文与输出上限，记录调用计数和环境指纹。保留确定性判分。隔离项目状态与依赖，冻结题单、初态、可见历史、工具、资源、缓存、超时、预算及评分，统一可替换的 embedding 和同类重排器版本。原生组件不可替换或外部后端无法审计时保留差异并单列结果。模型名和网关一致只证明同服务同模型名，模型权重和网关路由版本另需证据。主机切换后优先重跑同环境对照。迁移的历史回执保留原主机指纹，仅复用匹配原有条件的资料。

每次进度按任务给出版本、完成数和计划数、共同有效分母及无效数、各方成绩、候选相对各对照的百分点差与逐项胜负，注明同环境状态、强对照覆盖、缺口和下一步。**无论当前是否领先对手，每轮进度和结算都必须直接并列对应基准的最强可比对手（优先同环境实测对手，次选同模型公开上下文重答与公开榜单最强参照），照实列出「是否已同批直接对比」以及赢／平／输的真实差距，不因尚未超过对手、仅对比自家基线或仍落后基础线而省略对手对照。** 统一候选 v2 收敛后，优先把当前仅对比自家基线或基础线的子项补齐同批强对手直面对比（LoCoMo vs Counterparts Conan、LongMemEval-S vs Maasv 同模型重答／MemOS OSS、PersonaMem-v2 vs MemOS OSS、MemoryArena Shopping vs MAGE、Travel vs Hy-Memory／MAGE、EventQA／ReDial 接入外部记忆竞品）。MemoryArena 优先补 Travel 和 Shopping 的 Advanced、完整组合及 Hy-Memory、MAGE 对照。Travel 分报 SPS、PS 和 SR，Shopping 分报 PS 和 SR。覆盖与协议对齐后才计算混元口径均值。继续保留独立留出、在线延迟和正式 SOTA 门槛。

### 迭代效果对比表

每次结算先查同一子任务已有的可比版本。若已有或新跑出的迭代版在原生主指标上优于当前基线，在对应评估报告中追加下表，并在会话进度回复中同步展示；同时把**持平、落后或尚未完成同批强对手直面对比**的子项一并挂出对应基准的最强可比对手与真实差距，不隐藏落后项。保留旧版、历史最佳版和本轮版本的实际成绩；若后续复验持平或退化，追加复验结果，不覆盖原记录。即使尚未超过外部竞品，也要同时记录相对自身基线的变化与相对最强可比对手的差距。

| 基准 / 子任务 / 指标 | 预设版本与提交 | 共同有效 / 计划 | 旧版 | 迭代版 | 相对旧版变化 | 原生竞品与成绩 | 相对竞品变化 | 对旧版胜 / 平 / 负 | 报告或回执 |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- | --- |
| MemoryAgentBench / FactCon 32K 单跳 / SubEM（单份公开开发历史） | 统一候选实验版 `advanced_unified_candidate.toml`（`303757a`，`shared_advanced_from_config`）对照同提交 `advanced_with_shared_reranker`（历史最佳定向选配 `8d3bb50` 为 95/100） | 100 / 100 | 38.00%（38/100） | 94.00%（94/100） | +56.00 个百分点（`p=3.18e-15`） | 原生 agentmemory 83.00%（83/100） | +11.00 个百分点（14 胜、83 平、3 负，`p=0.0127`） | 58 / 40 / 2 | [三方原生结算](benchmarks/monorepo-migration.md#factcon-32k-同提交三方原生实测2026-12-24100100-共同有效) · `factcon-sh32k-unified-3way-303757a-mp5ebilB` |
| MemoryAgentBench / FactCon 32K 单跳 / SubEM（单份公开开发历史） | 官方内置预设 **`qwen38-27b@2.0.0`**（`83483c0`，零外置 TOML，`settings_sha256` `a3295bbd...`）对照 `qwen38-27b@1.0.0`（38/100） | 100 / 100 | 38.00%（38/100） | 94.00%（94/100） | **+56.00 个百分点**（57 胜、42 平、1 负，`p=4.09e-16`） | 同轮次原生 agentmemory 83.00%（83/100） | **+11.00 个百分点**（14 胜、83 平、3 负，`p=0.0127`） | 57 / 42 / 1 | [FactCon 32K `qwen38-27b@2.0.0` 原生首测结算](benchmarks/monorepo-migration.md#qwen38-27b200-内置预设零-toml-首测factcon-32k-单跳2026-12-26100100-共同有效) · `factcon-sh32k-qwen200-preset-83483c0-YLW6ulGi` |
| MemoryAgentBench / FactCon 262K 单跳 / SubEM（单份公开开发历史） | 统一候选实验版 `advanced_unified_candidate.toml`（`8532980`，`shared_advanced_from_config`）对照同提交 `advanced_with_shared_reranker`（历史最佳定向选配 `49ee37d` 为 93/100） | 100 / 100 | 19.00%（19/100） | 94.00%（94/100） | +75.00 个百分点（`p=1.05e-20`） | 原生 agentmemory 69.00%（69/100） | +25.00 个百分点（28 胜、69 平、3 负，`p=4.65e-6`） | 77 / 21 / 2 | [262K 三方原生结算](benchmarks/monorepo-migration.md#factcon-262k-同提交三方原生实测2026-12-24100100-共同有效) · `factcon-sh262k-unified-3way-8532980-K0jkm81J` |
| MemoryAgentBench / FactCon 262K 单跳 / SubEM（单份公开开发历史） | 官方内置预设 **`qwen38-27b@2.0.1`**（`46e36d1`，零外置 TOML，`p75>=140`，`settings_sha256` `a7d452da...`）对照 `qwen38-27b@1.0.0`（19/100） | 100 / 100 | 19.00%（19/100） | 94.00%（94/100） | **+75.00 个百分点**（77 胜、21 平、2 负，`p=1.05e-20`） | 同轮次原生 agentmemory 69.00%（69/100） | **+25.00 个百分点**（28 胜、69 平、3 负，`p=4.65e-6`，100/100 参考字面可见，中位 829.0 字符零误扩） | 77 / 21 / 2 | [FactCon 262K `qwen38-27b@2.0.1` 零 TOML 结算](benchmarks/monorepo-migration.md#qwen38-27b201-内置预设零-toml-首测factcon-262k-单跳2026-12-27100100-共同有效) · `factcon-sh262k-qwen201-preset-46e36d1-gz4rz6kD` |
| MemoryAgentBench / FactCon 262K 单跳 / SubEM（单份公开开发历史） | **TypeScript 引擎（Node v24.11.0）** 官方内置预设 **`qwen38-27b@2.0.1`**（`9ede6f6`，`--candidate-runtime ts`，零外置 TOML，`settings_sha256` `f317fc65...`）对照 `1.0.0`（19/100）与 Python `2.0.1`（94/100） | 100 / 100 | 19.00%（Python `1.0.0`；Python `2.0.1` 94.00%） | **95.00%（95/100，TS 引擎全史新高）** | **+76.00 个百分点**（相对 `1.0.0`；较 Python `2.0.1` +1.00 pp 且 P50 提速 38.9% 至 1,413.5 ms） | 同轮次原生 agentmemory 69.00%（69/100） | **+26.00 个百分点**（**28 胜、70 平、2 负**，**`p=8.68e-7`**，100/100 参考字面可见，中位 829.0 字符、0 弃权） | 28 / 70 / 2（对 agentmemory） | [TS 引擎 FactCon 262K `qwen38-27b@2.0.1` 新高结算](benchmarks/monorepo-migration.md#typescript-引擎node-24首项-100-题全史新高结算factcon-262k-单跳2026-12-2895100) · `ts-factcon-sh262k-qwen201-v3-9ede6f6-BMPxbyjw` |
| MemoryAgentBench / FactCon 262K 多跳 / SubEM（单份公开开发历史） | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`f0ce7ab`，`advanced_with_shared_execution_examples`）对照同提交 `advanced_with_shared_reranker` | 100 / 100 | 0.00%（0/100） | 4.00%（4/100） | +4.00 个百分点（`p=0.1250`） | 同提交原生 agentmemory 2.00%（2/100） | +2.00 个百分点（4 胜、94 平、2 负，`p=0.6875`） | 4 / 96 / 0 | [262K 多跳三方原生结算](benchmarks/monorepo-migration.md#factcon-262k-多跳同提交三方原生实测2026-12-25100100-共同有效) · `factcon-mh262k-unified-v2-3way-f0ce7ab-mU0lawd1` |
| MemoryAgentBench / EventQA / 准确率（`standard` 20 题） | 统一候选实验版 `advanced_unified_candidate.toml`（`7093dd5`，`shared_advanced_from_config`）对照同提交 `advanced_with_shared_reranker` | 20 / 20 | 80.00%（16/20） | 85.00%（17/20） | +5.00 个百分点（`p=1.000`） | 原生 BM25 基础线 90.00%（18/20，外部强对照待验证） | −5.00 个百分点 | 2 / 17 / 1 | [InfBench/EventQA 结算](benchmarks/monorepo-migration.md#infbench--eventqa-同提交端到端原生验证2026-12-24各-2020-共同有效) · `infbench-eventqa-unified-7093dd5-UZNR3Do6` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`c648e70`，`advanced_with_shared_execution_examples`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，375/500） | 500 / 500 | 75.00%（375/500） | 79.60%（398/500） | +4.60 个百分点（`p=0.0297`，4/5 份独立历史领先） | 同批新跑原生 BM25 基础线 82.40%（412/500；历史同题序 82.60%） | −2.80 个百分点（44 胜、398 平、58 负，`p=0.1978`） | 63 / 397 / 40 | [500 题独立复判结算](benchmarks/monorepo-migration.md#eventqa-500-题5-份独立历史单套统一候选-v2-结算2026-12-25500500-共同有效) · `eventqa-500-unified-v2-c648e70-0eIo5luk` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 统一候选 v2 叠加精排授权区间局部窗口扩展 `expand_before_chars=300, expand_after_chars=600`（`d8fc90b`）对照冻结官方基线（375/500）及无扩展 v2（398/500） | 500 / 500 | 75.00%（375/500；无扩展 v2 398/500） | 82.80%（414/500） | +7.80 个百分点（`p=0.0002`，5/5 份独立历史全胜；较无扩展 v2 +3.20 pp，`p=0.0402`） | 同批新跑原生 BM25 基础线 82.00%（410/500） | +0.80 个百分点（50 胜、404 平、46 负，`p=0.7596`，首次反超 BM25） | 71 / 397 / 32 | [500 题局部窗口扩展结算](benchmarks/monorepo-migration.md#eventqa-500-题5-份独立历史局部窗口扩展-300-600-结算2026-12-25500500-共同有效) · `eventqa-500-win300-600-d8fc90b-kClx0J7z` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 官方内置预设 **`qwen38-27b@2.0.0`**（`83483c0`，零外置 TOML，中位门控 `expand_min_unit_chars=150`）对照 `qwen38-27b@1.0.0`（375/500） | 500 / 500 | 75.00%（375/500） | 80.60%（403/500） | **+5.60 个百分点**（64 胜、400 平、36 负，`p=0.0066`；已升级 `2.0.1` 改用 `p75>=140`） | 同批新跑原生 BM25 基础线 82.40%（412/500） | −1.80 个百分点（44 胜、403 平、53 负，`p=0.4168`） | 64 / 400 / 36 | [EventQA 500 `qwen38-27b@2.0.0` 零 TOML 结算](benchmarks/monorepo-migration.md#qwen38-27b200-内置预设零-toml-首测alfworld-120-与-eventqa-5002026-12-27) · `eventqa-500-qwen200-preset-83483c0-y5YaYbe4` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ 准确率 | 官方内置预设 **`qwen38-27b@2.0.1`**（`46e36d1`，零外置 TOML，`p75>=140`，`settings_sha256` `a7d452da...`）对照 `qwen38-27b@1.0.0`（375/500）与同批原生 BM25 | 500 / 500 | 75.00%（375/500；`2.0.0` 403/500） | **83.20%（416/500，新高）** | **+8.20 个百分点**（73 胜、395 平、32 负，**`p=7.81e-5`**，5/5 独立历史全胜；较 `2.0.0` +2.60 pp） | 同批新跑原生 BM25 基础线 82.40%（412/500） | **+0.80 个百分点**（51 胜、402 平、47 负，5 本书 3 胜 2 平 0 负，零落后历史） | 73 / 395 / 32 | [EventQA 500 `qwen38-27b@2.0.1` 零 TOML 结算](benchmarks/monorepo-migration.md#qwen38-27b201-内置预设零-toml-结算eventqa-5002026-12-27500500-全历史零落后-bm25) · `eventqa-500-qwen201-preset-46e36d1-gtyxLoLh` |
| MemoryAgentBench / ReDial 全池 200 题（单份公开开发历史）/ Recall@5 | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`c648e70`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，13.75%；另测加 `max_cutoff_score=0.35` 为 12.00% 已回退） | 200 / 200 | 13.75% | 13.83% | +0.08 个百分点（中位字符 46,860→812，−98.3%） | 同批新跑原生 BM25 基础线 15.83% | −2.00 个百分点（12 胜、171 平、17 负） | 17 / 166 / 17 | [ReDial 200 双版本结算](benchmarks/monorepo-migration.md#redial-200-题单套统一候选-v2-双版本结算2026-12-25200200-共同有效) · `redial-200-unified-v2-c648e70-MfRRuzI8` |
| MemoryAgentBench / ReDial 冻结 20 题公开开发筛选 / Recall@5 | TypeScript 章节选材（`72e8612`，同一份开发历史） | 20 / 20 | 历史 Python 章节选材 17.33%（200 题） | **29.17%** | 跨批参照，未做同批旧版对照 | 同批原生 BM25 基础线 **9.17%**；公开参照 Claude 3.7 Sonnet **18.3%**（200 题） | 对 BM25 **+20.00 个百分点**；同批原生 MemOS OSS 待结算 | 对 BM25 6 / 13 / 1 | [TypeScript 章节选材原生 20 题结算](benchmarks/memoryagentbench-redial-transfer-report.md#typescript-章节选材原生-20-题结算2026-12-28) |
| LongMemEval-S / 全池 120 份独立历史 / 准确率 | 纯 `source_projection.compose(k=60, retain_derived=true)`（`07e0148`）同批对照基线 `budget.compose`（同批叠加 `session_cohesion` 复验为 107/119 持平） | 120 / 120 | 86.67%（104/120） | 93.33%（112/120） | +6.67 个百分点（`p=0.0078`，95% 自助区间 `[+2.50, +11.67]` pp） | 另批同题原生 MemOS OSS 77.59%（90/116，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑；116 交集跨批参照 108/116 对 90/116） | 8 / 112 / 0 | [120 历史原生结算](benchmarks/monorepo-migration.md#longmemeval-s-120-历史纯-source_projection-同题原生实测2026-12-24120120-共同有效) · `longmem-pure-proj-native-120-07e0148-aRKhjrJx` |
| LongMemEval-S / 全池 120 份独立历史 / 准确率 | 单套统一候选 v2 对话组合 `advanced_unified_v2.toml`（`c648e70`，`source_projection(k=60, retain_derived=true, restore_source_rank=true)` + `session_cohesion(min_opening_ratio=0.4)`）同批对照基线 `budget.compose` | 117 / 120 | 86.32%（101/117） | 91.45%（107/117） | +5.13 个百分点（`p=0.0703`，95% 自助区间 `[+0.85, +10.26]` pp，全计划缺失界限 `[+4.17, +6.67]` pp） | 另批同题原生 MemOS OSS 77.59%（90/116，同批未重跑单列） | 未测（同批未重跑） | 7 / 109 / 1 | [120 历史 v2 复验](benchmarks/monorepo-migration.md#longmemeval-s-120-历史纯-source_projection-同题原生实测2026-12-24120120-共同有效) · `longmem-v2-restore-native-120-c648e70-ioaBnHXc` |
| LongMemEval-S / 全池 120 份独立历史 / 准确率 | 单套统一候选 v2 升级版对话组合 `advanced_unified_v2.toml`（`0a09dc9`，叠加 `retained_neighbor(85%)` + `session.compose(group_adjacent=true)`）同批对照基线 `budget.compose` | 118 / 120 | 86.44%（102/118） | 90.68%（107/118） | +4.24 个百分点（`p=0.1250`，95% 自助区间 `[+0.00, +8.47]` pp，全计划缺失界限 `[+2.50, +5.83]` pp） | 另批同题原生 MemOS OSS 77.59%（90/116，同批未重跑单列） | 未测（同批未重跑） | 6 / 111 / 1 | [120 历史升级版复核](benchmarks/monorepo-migration.md#longmemeval-s-120-份独立历史单套统一候选-v2-升级版结算2026-12-25118120-共同有效) · `longmem-v2-rn85-native-120-0a09dc9-VxIroLQf` |
| LongMemEval-S / 120 份独立历史同批直面 MemOS OSS / 准确率 | 单套统一候选 v2 终版 `advanced_unified_v2.toml`（`3b46c1b`）同批直面原生 MemOS OSS | 116 / 120 | 85.34%（历史旧版同题 99/116） | 90.52%（105/116） | +5.17 个百分点（跨批参照旧版 99/116） | 同批新鲜重答原生 MemOS OSS 76.72%（89/116；历史同题 90/116） | **+13.79 个百分点**（19 胜、94 平、3 负，**`p=0.000855`**，95% CI `[+6.90, +21.55]` pp，全 120 题缺失界限 `[+10.00, +16.67]` pp，6/6 题型全胜或全平） | 19 / 94 / 3（对同批 MemOS） | [LongMemEval-S 116/120 同批直面 MemOS OSS 结算](benchmarks/monorepo-migration.md#longmemeval-s-120-份独立历史同批直面-memos-oss-结算2026-12-26116120-共同有效) · `longmem-117-v2-vs-memos-samebatch-3b46c1b-XV2PVLI1` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 统一行动候选实验版 `advanced_unified_action_candidate.toml`（`8532980`，`ActionExampleComposer(max_examples=2)` + `session_cohesion`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，75/120） | 120 / 120 | 62.50%（75/120） | 79.17%（95/120） | +16.67 个百分点（`p=1.10e-5`） | 同批新跑原生 SkillNudge + streamICL 79.17%（95/120；历史同题序同为 95/120） | 0.00 个百分点（7 胜、106 平、7 负，`p=1.000`） | 21 / 98 / 1 | [120 局独立重放结算](benchmarks/monorepo-migration.md#alfworld-120-局完整公开开发序列统一行动候选结算2026-12-24120120-独立重放核验) · `alfworld-unified-action-120-8532980-CpaNJNvK` |
| AgentMemoryBench / DBBench 151 题公开开发序列 / 原生成功率 | TypeScript 内置 `qwen38-27b@2.0.1`（`ecb9f19`，Node v24.11.0） | 151 / 151 | 历史 Python 研究配置 112/151 | **76.82%（116/151）** | 跨批参照，未做同批旧版对照 | 同批原生 SkillNudge + streamICL **74.83%（113/151）** | **+1.99 个百分点，本轮项目内 SOTA** | 对原生竞品 8 / 138 / 5 | [TypeScript DBBench 151 题开发池结算](benchmarks/monorepo-migration.md#typescript-dbbench-151-题开发池结算2026-12-28) |
| MemoryAgentBench / FactCon 262K 多跳 / SubEM（同批首 20 题） | TypeScript 内置 `qwen38-27b@2.0.1`（`7ef2424`） | 20 / 100 | 跨批研究配置另报 | **0/20** | 待全量结算 | 同批原生 agentmemory **1/20** | −5.00 个百分点 | 对原生竞品 0 / 19 / 1 | [TypeScript FactCon 262K 多跳首 20 对原生诊断](benchmarks/monorepo-migration.md#typescript-factcon-262k-多跳首-20-对原生诊断2026-12-28) |
| MemoryAgentBench / FactCon 262K 多跳 / SubEM（单份公开开发历史） | TypeScript 内置 `qwen38-27b@2.0.1`（`7ef2424`） | 100 / 100 | 路径研究配置另报 | **3/100** | 待同批全量路径评估 | 同批原生 agentmemory **2/100** | **+1.00 个百分点，本轮项目内 SOTA** | 对原生竞品 3 / 95 / 2 | [TypeScript FactCon 多跳开发池结算](benchmarks/monorepo-migration.md#typescript-factcon-262k-多跳开发池结算2026-12-28) |
| MemoryAgentBench / FactCon 262K 多跳 / SubEM（冻结路径筛选） | TypeScript 完整事实链重排选配（`eb831f9`） | 20 / 20 | 首选路径 **2/20**，同题内置预设 **0/20** | **7/20** | 对首选路径 **+25.00 个百分点** | 同题原生 agentmemory **0/20** | **+35.00 个百分点**，全量已启动 | 5 / 15 / 0 | [TypeScript 完整事实链重排筛选](benchmarks/monorepo-migration.md#typescript-完整事实链重排的-factcon-多跳筛选2026-12-28) |
| MemoryAgentBench / FactCon 262K 多跳 / SubEM（单份公开开发历史） | TypeScript 完整事实链重排选配（`eb831f9`） | 100 / 100 | 首选路径 **12/100**，同题内置预设 **3/100** | **30/100** | 对首选路径 **+18.00 个百分点**，对内置预设 **+27.00 个百分点** | 同题同环境原生 agentmemory **2/100** | **+28.00 个百分点，本轮项目内 SOTA**（30 胜、68 平、2 负） | 19 / 80 / 1（对首选路径） | [全量原生配对及独立复核](benchmarks/monorepo-migration.md#factcon-262k-多跳全量原生配对) |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 单套统一候选 v2 分流修复版 `advanced_unified_v2.toml`（`d8fc90b`，`session_cohesion.passthrough` 隔离对话邻域与轨迹聚合）对照冻结官方基线（75/120） | 120 / 120 | 62.50%（75/120） | 75.83%（91/120） | +13.33 个百分点（`p=0.0037`；较 `66d5e24` 干扰版 86/120 回升 +4.17 pp） | 同批新跑原生 SkillNudge + streamICL 77.50%（93/120） | −1.67 个百分点（8 胜、102 平、10 负，`p=0.8145`） | 22 / 92 / 6 | [120 局分流修复结算](benchmarks/monorepo-migration.md#alfworld-120-局单套统一候选-v2-分流修复结算2026-12-25120120-独立重放核验) · `alfworld-v2-passthrough-120-d8fc90b-iG86rtnL` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 官方内置预设 **`qwen38-27b@2.0.0`**（`83483c0`，零外置 TOML）对照 `qwen38-27b@1.0.0`（75/120）与同批 SkillNudge + streamICL | 120 / 120 | 62.50%（75/120） | 76.67%（92/120） | **+14.17 个百分点**（21 胜、95 平、4 负，**`p=0.00091`**） | 同批新跑原生 SkillNudge + streamICL 83.33%（100/120，本批波动偏高） | −6.67 个百分点（2 胜、108 平、10 负，`p=0.0386`） | 21 / 95 / 4 | [ALFWorld 120 `qwen38-27b@2.0.0` 零 TOML 结算](benchmarks/monorepo-migration.md#qwen38-27b200-内置预设零-toml-首测alfworld-120-与-eventqa-5002026-12-27) · `alfworld-120-qwen200-preset-83483c0-eCJrKiQl` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 成功率 | 统一候选 v2 叠加通用周期跨轨迹技能归纳 `advanced_v2_windowed_skills.toml`（`c5e531e`，`window_size=5, max_skills=3, failure_audit`）对照 `qwen38-27b@1.0.0`（75/120）、`2.0.0`（92/120）与同批 SkillNudge + streamICL | 120 / 120 | 62.50%（75/120；`2.0.0` 92/120） | **80.00%（96/120，统一配置新高）** | **+17.50 个百分点**（23 胜、95 平、2 负，**`p=1.94e-5`**；较 `2.0.0` +3.33 pp，6 胜 2 负） | 同批新跑原生 SkillNudge + streamICL 85.83%（103/120） | −5.83 个百分点（1 胜、111 平、8 负，`p=0.0391`） | 23 / 95 / 2 | [ALFWorld 120 周期跨轨迹技能归纳结算](benchmarks/monorepo-migration.md#alfworld-120-局周期跨轨迹技能归纳含-failure_audit结算2026-12-28120120-独立重放核验) · `alfworld-120-wskills-v3-c5e531e-9z2IY4xi` |
| AgentMemoryBench / ALFWorld 120 局公开开发序列 / 原生成功率 | TypeScript `qwen38-27b@2.0.1` + `advanced_v2_windowed_skills.toml`（`32727c2`，Node v24.11.0） | 120 / 120 | 历史 Python 周期技能候选 96/120 | **78.33%（94/120）** | 跨批参照，未做同批旧版对照 | 同批原生 SkillNudge + streamICL **76.67%（92/120）** | **+1.67 个百分点，本轮项目内 SOTA** | 对原生竞品 9 / 104 / 7 | [TypeScript ALFWorld 120 局开发池结算](benchmarks/monorepo-migration.md#typescript-alfworld-120-局开发池结算2026-12-28) |
| AgentMemoryBench / DBBench 151 题公开开发序列 / 成功率 | 单套统一候选 v2 实验版 `advanced_unified_v2.toml`（`53189c7`，含 `min_opening_ratio=0.4` + `max_examples=2`）对照同题序冻结官方 `qwen38-27b` 基线（`cc376fc3`，112/151） | 151 / 151 | 74.17%（112/151） | 76.16%（115/151） | +1.99 个百分点（`p=0.5811`） | 同批新跑原生 SkillNudge + streamICL 73.51%（111/151；历史同题序 109/151） | +2.65 个百分点（6 胜、143 平、2 负，`p=0.2891`） | 8 / 138 / 5 | [151 题严格 MySQL 重放结算](benchmarks/monorepo-migration.md#dbbench-151-题单套统一候选-v2-严格重放结算2026-12-25151151-共同有效) · `db-os-unified-v2-53189c7-OJZCPUvX` |
| PersonaMem-v2 / 103 位独立用户开发池 / 准确率 | 通用相邻轮次补全 `retained_neighbor.compose(retain_percent=85)` + `session.compose(group_adjacent=true)`（`a2514a8`）对照同协议基线 `budget.compose`（原归档基线 58/103） | 103 / 103 | 59.22%（61/103；原归档 58/103） | 62.14%（64/103） | +2.91 个百分点（对原归档 +5.83 pp，10 胜 4 负，`p=0.1796`） | 另批同题原生 MemOS OSS 55.88%（57/102，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑；102 交集跨批参照 63/102 对 57/102，13 胜 7 负） | 8 / 90 / 5 | [103 位独立用户相邻补全结算](benchmarks/monorepo-migration.md#personamem-v2-103-位独立用户-retained_neighbor_adjacent-原生结算2026-12-25103103-共同有效) · `persona-103-rn85-adj-a2514a8-BndDgiLJ` |
| PersonaMem-v2 / 103 位独立用户开发池 / 准确率 | 单套统一候选 v2 完整四层对话组合 `advanced_unified_v2.toml`（`66d5e24`，`session_cohesion(min_opening_ratio=0.4)` → `source_projection(restore_source_rank=true)` → `retained_neighbor(85%)` → `group_adjacent`）对照同协议基线 `budget.compose`（原归档 58/103） | 103 / 103 | 59.22%（61/103；原归档 58/103） | 63.11%（65/103） | +3.88 个百分点（对原归档 +6.80 pp，10 胜 3 负，`p=0.0923`，95% 自助区间 `[+0.00, +13.59]` pp） | 另批同题原生 MemOS OSS 55.88%（57/102，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑；102 交集跨批参照 64/102 对 57/102，13 胜 6 负，`p=0.1671`） | 8 / 91 / 4 | [103 位独立用户完整四层结算](benchmarks/monorepo-migration.md#personamem-v2-103-位独立用户完整四层-unified_v2_dialogue-结算2026-12-25103103-共同有效) · `persona-103-unified-v2-full-66d5e24-K4jKUKsz` |
| PersonaMem-v2 / 102 位独立用户同批直面 MemOS OSS / 准确率 | 单套统一候选 v2 终版对话组合 `advanced_unified_v2.toml`（`3008c96`）同批直面原生 MemOS OSS | 102 / 102 | 55.88%（原归档 57/102） | 61.76%（63/102） | +5.88 个百分点（较原归档 57/102） | 同批新鲜重答原生 MemOS OSS 58.82%（60/102；历史同题 57/102） | +2.94 个百分点（11 胜、83 平、8 负，`p=0.6476`，95% CI `[-5.88, +10.78]` pp） | 11 / 83 / 8（对同批 MemOS） | [102 位独立用户同批直面 MemOS OSS 结算](benchmarks/monorepo-migration.md#personamem-v2-102-位独立用户同批直面-memos-oss-结算2026-12-26102102-共同有效) · `persona-102-v2-vs-memos-samebatch-3008c96-7xEqFMLH` |
| LoCoMo / 全池 120 题（8 份对话历史）/ 准确率 | 单套统一候选 v2 升级版对话组合 `advanced_unified_v2.toml`（`0a09dc9`，`source_projection(restore_source_rank=true)` + `retained_neighbor(85%)` + `session.compose(group_adjacent=true)`）同批对照基线 `budget.compose` | 114 / 120 | 85.96%（98/114） | 91.23%（104/114） | +5.26 个百分点（`p=0.1094`，全 120 题缺失界限 `[+0.00, +10.00]` pp，8 份历史 5 胜 3 平 0 负） | 另批同题原生 MemOS OSS 75.24%（79/105，跨批参照单列；同批未重跑 MemOS） | 未测（同批未重跑） | 8 / 104 / 2 | [LoCoMo 120 原生复核结算](benchmarks/monorepo-migration.md#locomo-120-题单套统一候选-v2-升级版原生结算2026-12-25114120-共同有效) · `locomo-v2-rn85-native-120-0a09dc9-fJ2i10P7` |
| LoCoMo / 330 题（2 份完整历史）同批直面 Counterparts Conan / 准确率 | 单套统一候选 v2 终版 `advanced_unified_v2.toml`（`33bfad0`，含 `projected_sources_only` + `group_adjacent` + `retained_neighbor(85%)`）同批直面 Counterparts Conan | 315 / 330 | 84.81%（历史同 330 题旧版 268/316） | 86.98%（274/315） | +2.17 个百分点（跨批参照旧版 268/316） | 同批新鲜重答 Counterparts Conan 84.76%（267/315；历史同题 260/316） | +2.22 个百分点（22 胜、278 平、15 负，`p=0.3240`，组级 95% CI `[+0.58, +4.20]` pp，2/2 完整历史全胜） | 22 / 278 / 15（对同批 Counterparts） | [LoCoMo 330 同批直面 Counterparts Conan 结算](benchmarks/monorepo-migration.md#locomo-330-题2-份完整历史同批直面-counterparts-conan-结算2026-12-26315330-共同有效) · `locomo-v2-vs-counterparts-330-33bfad0-JnNaoyGR` |
| MemoryArena / Travel 20 组开发池分片直面 Hy-Memory / PS & SPS | 官方内置预设 **`qwen38-27b@2.0.1`**（`4e6b082`，零外置 TOML，`settings_sha256` `a7d452da...`）同批并行直面原生 Hy-Memory | 5 组 / 38 人（共同有效 `<100`；BM 单臂 16/20 组 117 人） | 旧版 1.0.0 仅单组 137 结算（未测全 20 组） | **PS 29.17%（11/38）· SPS 87.21%**（单臂 16 组 117 人 PS 19.66%、SPS 86.61%） | 同批仅对原生 Hy-Memory 配对（单臂完整度 16/20 对 6/20 组） | 同批原生 Hy-Memory **PS 0.00%（0/38）· SPS 82.71%**（单臂 6 组 44 人 PS 0.00%、SPS 83.28%） | **PS +29.17 pp · SPS +4.50 pp**（逐人 **11 胜、27 平、0 负**，**`p=0.000977`**；SR 均 0.00%；因 Hy 臂 14/20 组耗尽仅 38 对共同有效，`<100` 单列） | 11 / 27 / 0（对同批 Hy-Memory） | [Travel 20 分片 `qwen38-27b@2.0.1` 直面 Hy-Memory 结算](benchmarks/monorepo-migration.md#memoryarena-travel-20-分片开发池-qwen38-27b201-直面-hy-memory-结算2026-12-27520-组-38-人共同有效) · `travel-20shards-qwen201-vs-hymemory-4e6b082-5hogSyRS` |
| MemoryAgentBench / EventQA 全池 500 题（5 份独立历史）/ SubEM | TypeScript 内置 `qwen38-27b@2.0.1`（`7e51c63`，Node v24.11.0） | 500 / 500 | Python 同预设历史批次 416/500 | 415/500（83.00%） | 跨批少 1 题 | 同批 BM25 414/500（82.80%），外部记忆系统对照待补 | +0.20 个百分点 | 对 BM25 48 / 405 / 47 | [TS EventQA 开发池结算](benchmarks/monorepo-migration.md#typescript-eventqa-500-开发池结算2026-12-28) |
| MemoryAgentBench / FactCon 32K 单跳 / SubEM（单份公开开发历史） | TypeScript 内置 `qwen38-27b@2.0.1`（`7ef2424`，Node v24.11.0） | 100 / 100 | Python `2.0.0` 历史批次 94/100 | 94/100（94.00%） | 跨批同分 | 同批原生 agentmemory 82/100（82.00%） | +12.00 个百分点 | 对 agentmemory 15 / 82 / 3 | [TS FactCon 32K 开发池结算](benchmarks/monorepo-migration.md#typescript-factcon-32k-单跳开发池结算2026-12-28) |

同表比较必须使用相同冻结题单、环境、模型、预算与评分协议，按共同有效题逐项复算。比例指标写明百分点差，其他指标标明单位与优劣方向。缺少可比对照时标注「未测」并单列，不能用不同分母的总分相减。仅扩样、预检成功或历史评分复算不算版本提升；实验版与默认预设分列，不因单项领先自动切换默认配置。

FactCon 262K 多跳的 TypeScript 事实路径离线复核在 24 完成。固定同一份公开开发历史的事实与计划，100/100 题的选择一致，32 条已选路径的来源集合逐题相同。本轮未重新形成或作答，原生得分与独立留出另行核验。[回放与读延迟](benchmarks/monorepo-migration.md#typescript-factcon-262k-多跳事实路径回放2026-12-28)

原生竞品接入核验使用 PersonaMem-v2 与 MemOS OSS。默认共用 Ask-BI 预发服务的 Conan-embedding-v1（1792 维）和 alime-reranker-large-zh，并继续使用统一 Qwen 网关。新轮次的 `qwen38-27b` 预设通过正式 SDK 注入重排器。保存模型清单、向量响应身份及重排请求身份，并核验两侧实际收件和原生判分。入口为 `scripts/eval.py --memos-audit-file`，可显式传入辅助服务配置。此装配与历史默认 E5 的 Advanced 及此前 BGE 试验分别报告，单题用于接入核验。

批量原生评估支持按上海时段和实测吞吐调整并发。工作日 22:00 至次日 09:00、周末全天允许探测更高并发；资源紧张或出错退到串行。完整历史保持自己的 worker、审计和状态，已运行的历史自然结束。同一批次的 Qwen 在途上限覆盖 Advanced 与 MemOS 两侧。沿用冻结题单、模型及判分，记录实际准入、有效配对吞吐和生成 P95。

双槽评估可配置日间 1 个历史和 2 个在途生成请求，加速时段探测 2 个历史和 4 个在途请求。报告同时给出策略目标、槽位约束和已占用槽位。14 真正跑完的八历史批次因资源压力全程采用 1/1，四槽的正常与加速切换由单独模拟验收覆盖。

## 通用完整组合与消融

保持稳定 Advanced 参考臂和已有单项实验，优先运行一个可复现的完整组合。将显式画像与演化、语义事件与场景、带反证的隐式画像、可核验的事实及冲突处理、真实执行回执驱动的经验提炼、原文分块与语义单元索引接入同一 SDK。召回组合 BM25、向量、融合、场景和事实关联扩展、重排及证据效用组装。所有面板共享同一宿主装配，能力由真实输入、授权和可见反馈触发，互斥策略分别对照。

先与当前 Advanced 使用相同历史、预算、模型及原生协议配对，再从完整候选按组件或依赖组移除，必要时联合消融。核对形成产物、召回候选、最终入模和原生判分或行动成功，记录未触发能力和提取后漏交的阶段。分开计量后台工作和用户实际等待。以冻结回放和小样筛选，收益成立后复验跨任务与独立留出。正式 SOTA 继续按最强同环境可比对照和本文件的有效样本门槛验收。兼顾收益、泛化和在线延迟后再更新 Advanced，保留配置指纹及回退版本。

跨基准主实验冻结同一套官方 `qwen38-27b` 预设的版本、插件、提示、召回参数及记忆预算。官方输入输出、工具规则和原生判分的差异单列。Travel 的末步强制作答、行程字段修补和约束索引属于专项诊断，开发旧轨迹和已登记验证探针均不计入通用能力成绩。组 96 停止继续调参，优先复验可跨任务的记忆形成和证据交付。按用户、完整历史、底稿或场景登记已有样本及其派生题，探针结束后保留接触记录，最终测试保持封存。默认变更需多个不同任务的同题消融支持，同时复核退化和在线延迟。

在 24 启动下一轮跨基准验收前，先用同一份 [`--candidate-freeze` 清单](benchmarks/README.md#锁定跨任务的官方-advanced) 锁定代码、运行时装配和记忆预算，并冻结未用于调参的开发历史。对照回执只有在预算与其余配对条件均匹配时才复用。已有不同预算的原生配对保留为各自的开发结果。跨任务汇总核对实际装配指纹，逐项记录有效数／计划数、原生胜平负、路由触发和在线召回 P95。

## 当前优先工作

- TypeScript 周期技能处理器支持在既有观察字符上限内读取工具输出的正文前缀。OSBench 冻结开发归档的 **55** 条轨迹中，原 **148** 条工具观察的首行全部相同。离线复放扩充了 **148/148** 条观察，保留全部 **148** 步和 **55** 条末步观察。ALFWorld 的同预算复放交付步骤 **1133→909**，末步观察 **76→45**。已在 OSBench 的公开开发连续 **20** 题按原生 SkillNudge + streamICL 启动选配，成绩待复判。[工具观察复放与原生配对](benchmarks/monorepo-migration.md#周期技能形成读取工具输出前缀)

- InfBench 第 **13** 题默认分组的第 **57** 次摘要请求在 **1,024** 和 **2,048** token 两档均触及输出上限。保留前 **56** 份逐条验签的摘要，在原冻结分组上启用有条件的 **4,096** token 重试。补跑完成 **58** 个摘要请求并通过同题原生配对复判。后续评估回执可直接记录失败摘要的请求摘要和回调异常类型。[失败边界与恢复](benchmarks/monorepo-migration.md#infbench-按字符预算组织摘要分组)

- TypeScript `1ab117a` 为 `relevant.section` 增加可选的通用 BM25 章节评分。固定 ReDial 全 **200** 题候选已交付来源、顺序和预算，事后字面参考片名覆盖由 **116** 次增至 **122** 次，入模字符中位数由 **47,809** 降至 **38,877.5**。原文交付离线回放使用公开开发历史。回移植版 `bff48fc` 在 `2027-W04/check-20` 完成 **20/20** 对独立复判，Recall@5 **17.50% 对原生 MemOS OSS 9.17%**（**+8.33** 个百分点，2 胜、17 平、1 负）。与已复判旧批重合的 **10** 题上，新候选 **10.00%**，旧候选 **0%**，两次原生对照各 **10.00%**。全量 **200** 题复跑已冻结，等待在途原配置结算。[原生证据核对和离线对比](benchmarks/memoryagentbench-redial-transfer-report.md#typescript-默认装配的-200-题复判与章节选材扩测)

- TypeScript `d40481a` 接通 `budget.compose` 已有的排名截窗和余量补窗选项。启用后按原文连续区间截取并复核实际渲染开销、来源配额和条数。24 用冻结 Search 原存储复放，原候选空交付，余量补窗交付一条 **768** 字符原文，含渲染开销共 **769** 字符。该回执只覆盖入模证据准备。按下一公开开发轮次 `2027-W04/quick` 冻结的第 **50** 组已与原生 BM25 开始配对，沿用原生提示与共享限流。[冻结回放与验证](benchmarks/monorepo-migration.md#memoryarena-search-共享生成限流)

- TypeScript `285c818` 修复预算回退再次截取已摘录原文时的来源坐标。回归经实际召回入口验证一段跨原文间隔的摘录，按原文 UTF-16 区间及可选 Unicode 码点区间均可重建同一段正文。**62** 项 TypeScript、**451** 项 Python／跨语言测试及 **80** 个子测试通过。[回归与坐标说明](benchmarks/monorepo-migration.md#typescript-多阶段段落筛选的原文坐标)

- TypeScript `02f94dd` 修复 Unicode 码点与 JavaScript 字符串下标混用造成的向量摘录错位。24 已核验只切换 `vector.options.project_matches` 并冻结 ReDial、EventQA 各 **20** 道公开开发题。全文与向量摘录沿用原生提示、模型、预算及共享限流，同一面板复用复判通过的原生 BM25 对照。实验等待上一批原生对照结算。[配置与题单回执](benchmarks/memoryagentbench-redial-transfer-report.md#typescript-向量摘录开发试验)

- TypeScript `bc47217` 修复多次段落筛选时的摘录坐标。后续筛选读取当前保留的原文区间，交付继续记录来源坐标。24 用 ReDial 和 EventQA 六份冻结公开开发历史的 **18** 条来源验证候选筛选、交付筛选和最终引用，全部通过。该回放只核对正文与坐标，模型调用数为零。[段落复放回执](benchmarks/monorepo-migration.md#typescript-多阶段段落筛选的原文坐标)

- TypeScript 查询窗口重排选配（`4716239`）在 24 核对了实际装配。选配只改变主重排节点，评分使用每份长候选覆盖原查询词的最多 800 字符连续原文，组装使用原始证据。ReDial 和 EventQA 各冻结 **20** 道公开开发题，沿用同一原生提示、Qwen、共享限流和各自同批原生 BM25。ReDial **20/20** 对共同有效，Recall@5 **24.17% 对同批原生 BM25 22.50%**。同题默认装配也为 **24.17%**，逐题同分。EventQA **20/20** 对有效，SubEM **18/20 对同批原生 BM25 16/20**。同题默认装配也是 **18/20**，逐题同分。两项试验作为开发消融记录。[装配和题单回执](benchmarks/memoryagentbench-redial-transfer-report.md#typescript-查询窗口重排开发试验)

- 来源投影加分使用全局名次的 TypeScript 选配（`d4af16b`）已在 24 复放两套历史公开开发面板。LongMemEval-S **120/120** 份历史的入模正文均有变化，完整标注原话 **214/218 → 210/218**。PersonaMem-v2 **103/103** 份历史的正文变化，其中 **49** 份改变交付证据集合。两套均为零作答、零裁判调用的组装消融。默认预设继续使用原排序。[冻结输入与验证回执](benchmarks/monorepo-migration.md#typescript-来源投影全局名次离线消融)

- 为统一候选补齐长文档自动分流并产出单套跨基准配置 [advanced_unified_candidate.toml](examples/advanced_unified_candidate.toml)：给 `cross_encoder.passages` 增加 `min_score_margin`／`min_top_score` 置信弃权和 `candidate_filter` 委托，给 `long_source.passages` 增加 `min_sources`（默认 1），并将 `linked.passages` 设为 `anchors=12, links=52, diversify_anchors=true, diversify_link_origins=true`。24 真实 `alime-reranker-large-zh` 全五长文档面板复验（回执目录 `unified-candidate-offline-replay-20261224`）：InfBench **20/20** 自动弃权保宽；FactCon 32K **99/100** 精排、参考字面 **82→99/100**（937 字符）；FactCon 262K 单跳 **100/100** 精排、参考字面 **68→100/100**（697 字符）；FactCon 262K 多跳 **18/20** 精排、参考字面 **9→10/20**（由 6/20 提升并超过宽基线，783 字符）；EventQA **19/20** 精排；LoCoMo（120）／Persona（109）／ALFWorld（118）片段重排调用均为 **0**，LongMemEval-S 仅 **3/120**。已在 24 完成 `scripts/eval.py --prepare-only` 九面板远端预检全部 `ready`（`manual-RS8ipa1K`、`manual-99zZbhXx`、`manual-wXg0IzBm`）。通过 **430** 项 Python（48 子测试）与 **26** 项 Node 测试；默认预设不变，待注入模型凭据后进行端到端原生配对。[统一候选回放](benchmarks/monorepo-migration.md#长文档片段精排置信弃权与统一候选装配advanced_unified_candidatetoml)

- 新增可选组装策略 `session_cohesion.compose` 与组合配置 [advanced_session_cohesion.toml](examples/advanced_session_cohesion.toml)（`source_projection.compose` + `session_cohesion.compose`），缓解交互任务中多会话 `ordinal=0` 占满 48,000 字符预算（ALFWorld 68.4%、DBBench 62.2%、OS 68.7%）并改善对话证据覆盖。通过 **425** 项 Python（含空间隔离、原子组、撤回、权限收窄与回环 HTTP 一致性）及 **26** 项 Node 测试。24 实机 SDK 四面板离线组装回放（零模型调用，回执 `session-cohesion-offline-replay-20261224/replay-4panels.json`，SHA-256 `3b676110...`）：PersonaMem-v2 完整标注用户原话 **79/149→98/149（+19/−0）**、助手原话 **90/149→96/149（+8/−2）**；LongMemEval-S **197/218→213/218（齐全 105/118→113/118）**；LoCoMo **150/180→153/180（+3/−0）**；ALFWorld 先前拾取回执交付 **8/77→19/77**、组装 P95 **8.8–32.7 毫秒**。默认 `qwen38-27b@1.0.0` 不变，待模型网关凭据注入后进行同题原生配对验证。[四面板离线回放](benchmarks/monorepo-migration.md#同会话候选聚合session_cohesioncompose与四面板离线回放)

- 新增可选组装策略 `recency_order.compose`：同层同主体按发生时间倒序交付，其他条目保持相对位置，原子交付组、无时间或无主体的条目不动，调序后重新核对预算。Persona 20 题消融未显示收益，默认装配不变。LongMemEval-S 完整 120 份公开开发历史已全部结算收官（23 段）：独立复核计划 **120** 题、共同有效 **116** 对，BestMemory **99/116（85.34%）**、MemOS OSS **90/116（77.59%）**（**+7.76 个百分点**，16 胜、93 平、7 负，探索性 `p=0.0931`，缺失配对界限 +4.17 至 +10.83 个百分点）；其中具备逐题匹配原题出站查询摘要的严格溯源子集达 **106** 对（**91/106 对 82/106，+8.49 个百分点**），双口径均超过 100 对开发门槛。24 的 `longmem-native-history-76-120-pool-vrwprovp` 全部九段正常退出并结束；96–100 唯一负题 `9d25d4e0` 离线实机回放证实由基线 2/5 原话经 `projected_cohesion` 补齐至 5/5。该批 worker 由宿主在启动时注入模型网关环境；新的非交互批次仍须重新注入，不把凭据写进仓库或回执。已在 24 核对共享生成准入目录与原批次的路径身份一致，检查时容量为 2，未改动。该身份摘要只绑定目录路径，不证明运行期间容量恒定。已在 24 重建时效负题的候选正文并核对两侧摘要：新旧值均已交付，且两侧均为旧值先出现，不能用首次出现顺序归因。[迁移验收与首轮检查](benchmarks/monorepo-migration.md)

- 2026-12-23 迁入主仓后完成首轮验证。`pnpm run test:memory` 通过 **419** 项 Python 用例与 **39** 项子测试；远端 `--prepare-only --panels locomo` 为 `ready`。PersonaMem-v2 日常 5 题为 Full Context **3/5**、`qwen38-27b@1.0.0` **2/5**（0 胜 4 平 1 负），候选 20 题为 **10/20** 对 **10/20**（3 胜 14 平 3 负）。LongMemEval-S 新增 16–35 三段共 **17** 个共同有效配对（7/7、3/3、5/4），累计 **32** 对（对照 **27**、候选 **26**），距 100 对差 **68**。LoCoMo 完整公开开发历史准备 **1307/1307** 份原生上下文，答题待原生配对。[迁移验收与首轮检查](benchmarks/monorepo-migration.md)

- PersonaMem-v2 的五份不重叠用户补跑全部通过独立复判，统一预设和原生 MemOS OSS 各 **2/5**。合计 **102/105** 对有效，两侧各 **57/102**，**9 胜、84 平、9 负**。LoCoMo 同版本公开开发 **105/120** 对有效，统一预设 **88/105**、原生 MemOS OSS **79/105**，差 **+8.57 个百分点**。[结算与独立复判](benchmarks/sota-reference.md)
- `b77a9f38` 支持从验证过的完整 Counterparts 检索归档选取当前冻结题单。24 复核 **330** 份原生检索，找到同一统一预设的 **28** 道交集，复用 **27** 个已核验作答后启动同环境原生评分。修改子集外的实际 Conan 查询摘要会被拒绝，**156** 项评估测试通过。[预检和运行回执](benchmarks/sota-reference.md#同一统一预设补测原生-counterparts)

- `d84903e0` 支持宿主注入历史观察适用策略。24 的 ALFWorld 五局原生对照三臂各 **1/5**，同题归档 SkillNudge + streamICL **3/5**。按当前可达设施补证 **5/5** 局改变实际动作，两侧仍各仅一局找到目标，保留原预设。此前 **120/120** 局固定候选回放、HTTP／SDK **4/4**、**412** 项 SDK／HTTP 和 **156** 项评估测试通过。[适用策略、动作和原生对照](benchmarks/action-formation.md#按当前菜单筛选可用设施的历史观察)
- 按已完成历史的真实检查率重排设施线索。24 对全部 **18** 个选择变化场景各自从原生初态独立检查，看到目标 **7/18→10/18**，每局检查动作中位数 **4→2**。两次工具回执逐字一致。该统计未运行 Agent，下一步在新开发场景验证行动收益及退化。[线索检查](benchmarks/action-formation.md#用历史可见检查率比较设施线索)

- `624e89cb` 的汇总复算 LongMemEval-S 三个原生分片，**15/15** 份历史有效，统一预设与原生 MemOS OSS 各 **12/15**，**1 胜、13 平、1 负**。第三批五份新版出站查询逐题验证，前十份旧回执单列。[汇总与查询回执](benchmarks/advanced.md#longmemeval-s-冻结公开配对独立复算)
- 24 对 FactCon 262K 多跳的 **20** 道已接触开发题复算首跳关系轮选。候选顺序或内容改变 **8/20**，两臂末端参考字面覆盖均 **10/20**，查路 P95 **8.84→9.55 秒**。保留原搜索顺序，优先查语义匹配和真实答题贡献。[回放与候选比较](benchmarks/evidence-chain.md#同一搜索上限下按首跳关系轮选)

- `5862df10` 的原生对话汇总会拒绝混用作答和裁判配置。`1591c770` 在逐题证据保存并按精确 SQLite 版本复核业务有效期。24 的 **156** 项评估和 **411** 项 SDK／HTTP 测试通过，LongMemEval-S 两批旧历史归档仍逐字复算 **10/10** 对、两侧各 **8/10**。[汇总与证据回执](benchmarks/advanced.md#longmemeval-s-冻结公开配对独立复算)

- `31823157` 允许宿主为历史观察补证声明适用环境。24 固定公开 ALFWorld **103** 局，不限环境的补证交付 **47/103**，精确匹配环境 **13/103**。四场原生配对独立复判 **4/4** 对有效，默认、环境匹配各 **4/4**，不限环境 **3/4**，归档原生竞品 **4/4**。保持选配。[适用条件与原生回执](benchmarks/action-formation.md#按可见业务环境过滤历史观察补证)

- ALFWorld 冻结公开序列已独立复核 **120/120** 局，统一预设 **75/120**、原生 SkillNudge + streamICL **95/120**，差 **−16.67 个百分点**，**1 胜、98 平、21 负**。完整序列中，**21** 局竞品独胜，**13** 局同类历史成功回执进入组装候选，仅 **1/13** 局交给模型。候选未拾取目标的 **9** 局中，**6** 局已有相关组装候选，交付 **0/6**。下一轮优先验证这些经验在当前状态下能否复用。[原生复判、原文归因和组装消融](benchmarks/action-formation.md#统一预设的公开连续前缀与首处分歧)

- `6b4b9f02` 支持用重排后的最终名次估算完整证据预算。24 回放 LongMemEval-S 完整标注原话 **197/218→214/218**，LoCoMo **120/120**、FactCon 32K 小样 **20/20** 入模一致。排除上轮已重答五份历史，LongMemEval-S **20/20** 个原生配对逐题同分，两臂均 **19/20**。EventQA 的 **4** 道变化题两臂、同题归档 BM25 均 **4/4**。保持选配。410 项 SDK／HTTP、154 项评估测试通过。优先继续查完整原话齐全但依然失分的场景，以及正在运行的原生 MemOS 对照。[候选与跨基准回放](benchmarks/advanced.md#按最终候选排名分配完整证据预算)

- LongMemEval-S 用 `cc376fc3` 在 24 配对前 10 份不同历史，**10/10** 对有效，统一预设和原生 MemOS OSS 均 **8/10**，**1 胜、8 平、1 负**。统一预设完整交付 **20/21** 条标注原话，独负题的两条原话均已入模。答题选了发言时间更晚的「四次」，原生参考值为「六次」，后续重点核对状态依据及实际事件顺序。`95c05e68` 的 HTTP 查询核验通过 **155** 项评估测试和 **411** 项 SDK／HTTP 测试。第 11 至 15 份保留原归档解释器并复核 **5/5** 份候选上下文后继续配对。[同环境对照与原话复核](benchmarks/advanced.md#longmemeval-s-冻结公开配对独立复算)

- `b3fb5aac` 增加逐字事实去重补入原文的组装选配。24 同候选回放 **240/240**，LongMemEval-S 完整标注原话 **197/218→199/218**，LoCoMo **120/120** 份入模一致。五题原生重答各 **4/5**，逐题一致，保持选配。410 项 SDK／HTTP、154 项评估测试和 4 个真实 HTTP／SDK 对照通过。最新统一预设 LongMemEval-S 对词法基线为 **104/120 对 106/120**。已完成 120 份候选历史的原生配对预检，独立空状态 MemOS worker 开始核验首五份完整历史。[组装与原生验证](benchmarks/advanced.md#原文已覆盖逐字事实时补入其他原文)

- `a1a983a5` 和 `e8beae1b` 加入可选的相对业务有效期。24 的真实 Qwen 受控复验形成 **2/2** 条明确规则，**3/3** 个普通观测、缺来源时间或待批准场景未形成业务日期。409 项 SDK／HTTP 和 154 项评估测试通过。120 份公开开发库里有 **13** 个相对措辞命中，逐条审查为 **9** 条个人计划、**4** 条交互要求。保持选配。下一轮优先验证可追溯的适用条件与真实后续状态的形成和交付。[时间边界和原始回执](benchmarks/fact-evolution.md#从明确相对时间形成生效边界)

- `5d5401e0` 支持从两个独立原文形成显式更正。受控 Qwen 首测三个更正均形成，但误收一个临时例外。`decb8731` 加独立同范围复核，`8d0ced16` 将较短业务有效期留作单独事实。复验 **3/3** 个勘误形成、**3/3** 个负例弃权。十份公开历史只触发一组比较，模型弃权。120 份默认 LongMemEval-S 开发历史的 **12,459** 条当前事实均无业务生效起点。下一步先验证明确时态及适用范围的形成覆盖。[跨来源更正与默认库盘点](benchmarks/fact-evolution.md#从两条原话形成可撤回的更正关系)

- `4d5758c1` 让普通召回只命中旧原话时，也能从精确来源反查旧事实并补查显式更正。`9011c5fc` 确认 SQLite 按来源版本索引查询。24 的七个受控 Qwen 配对 **2/7→7/7**，SDK 与回环 HTTP 逐项一致。十份公开 LongMemEval-S 历史复核 **45/45** 条来源关联，两条更正均缺少可连通的旧事实，**10/10** 份原生题交付相同。仍为选配，下一轮优先验证有独立原文支持的跨会话勘误形成。[受控配对与公开回放](benchmarks/fact-evolution.md#从旧原话补查已经形成的显式更正)

- 24 在两份 PersonaMem-v2 和一份 LoCoMo 完整公开开发历史重放了 **85** 次归档画像确认，定位 **52** 条全部提案被驳回的发言。`e1187a73` 增加只接受同一版本不重叠引文的后台恢复选配。407 项 SDK／HTTP、152 项评估测试通过。真实 Qwen 两份 Persona 完整历史原画像 **35→35、37→37**，LoCoMo **380→387**，其中 **3** 条明确条件。`8f3dfe39` 修复空引文中止并按原回包独立复放。真实新增画像进入 **13/15** 道 LoCoMo 的最终上下文，撤回后立即失效。五题原生复判 **4** 对有效，两臂均 **3/4**，一题候选达到上限且无正文。`8ddee280` 使这些画像可由原文坐标逐字回放，另外两份历史的 **85/85** 条条件画像复原通过。保持选配和正式留出。[形成与交付回执](benchmarks/advanced.md#补查确认未通过发言中的其他自述)

- `9d43abdd` 在固定 **160** 个精排名额内增加可选的按会话补充候选。24 复算 **237** 道开发题，进入精排的标注 LoCoMo **148→151**、LongMemEval-S **215→214**。六道原生配对全部独立复判，LoCoMo **2/3→3/3**、LongMemEval-S **2/3→2/3**。真实 HTTP 与 SDK 的交付 **2/2** 一致。维持选配，需跨新开发历史核验泛化。[候选、消融和运行回执](benchmarks/advanced.md#在固定精排名额中补充会话覆盖)

- 同一选配在 24 复放与前次小样历史分离的 LoCoMo **15** 道和 LongMemEval-S **4** 道开发题，完整标注分别保持 **16/18** 和 **7/8**。PersonaMem-v2 的 **27** 份签发回执均具备触发条件，固定六个历史后 **5/6** 改变入模，原生复判双方均 **3/6**。另复判 LoCoMo **15/15** 和 LongMemEval-S **4/4** 对，两臂分别 **13/15** 和 **4/4**，逐题持平。保留默认配置与正式留出。[跨历史复验](benchmarks/advanced.md#跨开发历史复验与-personamem-v2-接入)

- 24 已离线复核 LoCoMo 冻结批次的 **120/120** 道原生 MemOS 检索，**117** 道可配对。该公开开发批次已结算 **117/117** 道入队题，**105** 对有效，冻结的统一预设 **88/105**、MemOS OSS **79/105**。上一份证据归因快照的十道竞品独胜中，五道已有完整标注原话，另五道因条数落选。同候选复放扩大条数只补回其中一道，LongMemEval-S 的 120 道交付逐字不变。保持默认上限。三道向量超时回退题在 4 秒和 8 秒健康复放时的交付一致，恢复向量前后的完整标注原文均为 **2/3**，保留默认 4 秒。继续原批次核验答题。[检索、评分及回退复核](benchmarks/sota-reference.md#locomo-在途原生检索的离线复核)

- `bc6028a5` 支持使用只变更 Persona 原生评估器的干净直接子提交恢复冻结批次。24 在原 `cc376fc3` SDK、工厂和模型下，用干净评估器 `b9b307b1` 核验原 22 份回执并继续派发。已独立复验 **24/100** 份回执，**23** 对有效，统一预设 **11/23**、原生 MemOS OSS **10/23**。152 项评估契约通过。续跑独立保留旧新评估器和题单指纹，跟踪新原生配对及实际收件。[故障、复算与干净续跑](benchmarks/sota-reference.md#personamem-v2-冻结批次的描述符耗尽恢复)

- `fdba36e6` 支持路径事实与各跳逐字引文原子交付。24 五道冻结 EventQA 原生配对，两臂选路一致，核验新增的 **10** 段原文。只交付事实与加引文均 **2/5**，原交付 **4/5**、BM25 **3/5**。真实 HTTP 和 SDK 对照通过，选项维持关闭。下一轮以主体和条件核对路径是否能支撑本次问题，再测完整链的选材收益。[运行入口与回执](benchmarks/evidence-chain.md#随事实路径交付已核验引文)

- 固定普通召回后用 `linked.passages` 收窄交付，24 在 FactCon 单跳、多跳与 EventQA **12/12** 题原生复判。400／1,200 原文行两种配置合计减少 **91.83%／89.42%** 正文，三项分别为 **2/3、0/3、5/6**，原预设 **2/3、0/3、6/6**。退化题保留同三份来源，恢复更多正文仍答错。真实 SDK 与 HTTP 复核 **6/6** 次坐标与范围一致。现有装配继续保持。下一轮优先测能依据明确出处交付完整关系链的策略，保留独立留出。[完整配对与接入](benchmarks/advanced.md#固定普通交付后筛出关联区间)

- `b6100b47` 增加实际入模参考字面位置的事后复核，正式 SDK 选材保持原策略。24 重算 FactCon 三项 **300/300** 对和 EventQA **500/500** 对，共 **1,600** 个原生判分。FactCon 单跳 32K、单跳 262K、多跳 262K 的统一预设／原生 agentmemory 为 **37／83、18／69、1／2**。候选中 **19／34／22** 题的参考字面已在交付开头四分之一，仍答错且达原生上限。EventQA **375/500** 对 BM25 **413/500**。下一轮优先验证紧凑且能保留关联的证据交付，正式留出保持封存。[位置归因与结算](benchmarks/advanced.md#按实际入模位置复核证据与截断)

- `3963f416` 增加按候选字符数分批、整轮评分截止时间及部分收件重排。24 的真实健康回放在 EventQA **6/6** 和 LongMemEval-S **3/3** 逐字复现入模。EventQA 精排 P95 **2.238→2.533 秒**，原长尾未复现。受控挂起首批后保留 **656/832** 个真实归档分数，原生复判 **5/6**，健康原装配 **3/6**，BM25 **4/6**。真实 HTTP、**405** 项 SDK／HTTP 和 **151** 项评估契约通过。继续显式选配，优先验证代表性负载中自然长尾与入模变化。[分批实测与接入](benchmarks/advanced.md#按候选负载给在线精排分批)

- `575f6353` 让相邻主体消解作为普通事实形成后的追加步骤，路径索引和重排复核每一处原文。24 对八段冻结公开原文重放 **21/21** 次实际形成收件，保留 **9** 条普通事实并追加 **1** 条带双引文的主体事实。真实 Qwen 事实诊断 **1/4→1/4**，完整原文 **4/4**。真实回环 HTTP 核验重开和撤回，**404** 项 SDK／HTTP、**151** 项评估契约通过。保持选配，后续优先补清楚陈述仍未产提案的事件。[形成与答题诊断](benchmarks/fact-evolution.md#按相邻引文核实事实主体)

- `2086513b` 完成可选的跨来源事实路径后台索引。24 的三个 EventQA 形成库有 **61,291** 组支撑，全部在线重查当前事实。五道原生题四臂逐字同输入并复判 **4/5**。**60** 对交替回放 P95 **207.68→220.26 毫秒**，LongMemEval-S 十份库 **0/10** 触发。真实 HTTP 重开和独立更正 **3/3** 次与 SDK 一致。保持选配。下一步优先补事件中缺失的可核验关系及适用条件，关注真实多跳题的入模变化。[索引与原生复判](benchmarks/evidence-chain.md#在后台预组织跨来源路径)

- `f29590af` 对已暂存的事实路径在交付前重查适用性。24 用真实归档路径和回环 HTTP 受控写入独立勘误，旧版交付旧路径两跳，新版整组放弃，下一次请求返回更正后的两跳。五道 EventQA 原生答题请求逐字一致，沿用真实判分双方均为 **4/5**。**402** 项 SDK／HTTP 和 **151** 项评估契约通过。先为后台事件形成确定可追溯父版本及语义失效规则，再对照现有按需回读。事实路径继续选配。[逐题与 HTTP 回执](benchmarks/evidence-chain.md#交付时复核并发更正)

- `7578b84b` 修复事实链补充时与普通前缀重合会散开交付的问题。24 在三个已形成事实的 EventQA 公开开发历史冻结 **5** 道题，真实 alime 每题均选中由不同原文支持的两跳。旧版 **1/5** 道单独补一跳，新版保留完整普通结果。原生独立复判 **5/5** 对，均为 **4/5**，旧 BM25 **3/5** 单列。以同一条归档实际路径验证 SDK／HTTP 的整组顺序、原文区间、范围隔离，401 项 SDK／HTTP 和 151 项评估契约通过。[跨来源事实链](benchmarks/evidence-chain.md#跨来源路径与普通召回有重合时保持整组)

- 恢复 `cef7893d` 的 EventQA 事实分层消融。冻结旧笔记和入模输入，改用当前授权入口及归档的原生依赖，在同 Qwen 上重答并独立复判 **5/5** 对。事实层配额开关都为 **4/5**，旧原生 BM25 判分复算 **3/5**。三个形成库的 **11,496** 条事实都能回到单份原文的有效坐标，均无跨来源引用。下一轮优先验证由多份原文支持的事件关系和成组交付。仅调整现有事实层配额的路线先保留选配。[原生复验](benchmarks/advanced.md#分层交付的原生配对)

- 三份冻结公开历史的 **300** 道统一预设回执只交付原始来源，重开的库没有当前派生记录。两份 EventQA 中 **309/313** 份原文超过事件 Reviewer 的默认分批字符界限。`bde34486` 修复单份原文触及输出上限后的重试，保留绝对引文坐标及跨区间使用限制。24 真实 Qwen 受控复验由 **0→1** 条可重新召回的带出处事件，**401** 项 SDK／HTTP、**151** 项评估契约通过。继续将形成覆盖与原生答题收益分开验证。[单源形成恢复与原库盘点](benchmarks/advanced.md#单份原文的输出截断恢复)

- `35085482` 的短片段上下文选配在 24 完成 **18/18** 对原生复判。EventQA 精排 **9/12→6/12**，**0 胜、9 平、3 负**，统一预设 **8/12**、BM25 **10/12**。FactCon 32K 两臂均 **4/6**，统一预设 **2/6**、原生 agentmemory **6/6**。三道 EventQA 退化题各少交付 **4／4／5** 个旧区间。保留默认关闭，优先验证事件关系是否已在形成阶段保存、是否在最终入模一并交付。24 的 **399** 项 SDK／HTTP 和 **151** 项评估契约通过，真实 HTTP 与 SDK 的区间一致。[短片段消融](benchmarks/advanced.md#短片段带上后句再参与匹配)

- 用 `65513b6f` 在公开开发归档保存 SDK 入口实际查询的摘要，导出与原生复核均检查与 `raw` 一致。24 上 **151** 项评估契约通过。冻结公开回放保留精排片段，再补一份尚未入选的已授权原文，**24/24** 对有效，其中 **20** 道重新作答，判分全部持平。EventQA 两份历史合计 **13/16**，同题原生 BM25 **15/16**。FactCon 32K **8/8**，同题原生 agentmemory **4/8**。维持预设和留出，停止追加整份原文的单项路线。[宽证据补入消融](benchmarks/advanced.md#给紧凑精排补入另一份已授权原文)

- 原始查询同步复验 **300/300** 对有效。FactCon 32K 片段精排 **95/100**、统一预设 **37/100**、原生 agentmemory **83/100**，精排比竞品高 **12.00 个百分点**。EventQA 两份历史的片段精排 **148/200**、统一预设 **144/200**、原生 BM25 **161/200**，精排比 BM25 低 **6.50 个百分点**。三个批次均在原运行环境独立复判。精排召回 P95 为 FactCon **0.890 秒**，两份 EventQA **2.903／3.424 秒**。统一预设维持现有装配，片段精排保留显式选配。该轮覆盖已接触的公开开发历史，正式留出继续封存。[原查询复验](benchmarks/advanced.md#memoryagentbench-原生召回查询复验)

- MemoryAgentBench 原生召回使用归档问题的 `raw`，`text` 是格式化答题问题。此前 EventQA 和 FactCon 32K 两组 100 题片段精排实际使用了 `text`，各 **100/100** 道查询与原预设不一致。原成绩改列为查询与精排的联合消融。先前五份公开历史的 **20/20** 次跨历史配对均使用 `raw`。24 已用原查询重跑 EventQA 两份完整历史及 FactCon 32K 原题单。[协议更正与复验目录](benchmarks/advanced.md#memoryagentbench-原生召回查询复验)

- `2521b574` 修复并行重排一批已返回错误、召回仍等待另一批到期的问题。24 的受控探针中，原异常返回 **1,502→0.55 毫秒**，未完成批次已取消。**398** 项 SDK／HTTP 和 **150** 项评估测试通过。EventQA 的长尾、受控挂起和纯融合诊断各 **12/12** 使用格式化问题、**0/12** 匹配原始查询，只用于臂间同查询诊断。健康单批和双批入模 **12/12** 一致，两者 **5/12**，受控挂起一批后的部分评分 **10/12**、纯融合 **9/12**。三组的答题和延迟均不纳入与原生 BM25 的比较。保持原预设。[尾延迟与原生复判](benchmarks/advanced.md#eventqa-双批重排的长尾复验)

- 格式化查询与片段精排组合的历史开发结果为 FactCon 32K **91/100**、EventQA 首历史 **80/100**，归入不同查询下的联合诊断。同协议主结果使用上文的原始查询批次。当前 SDK 默认沿用原配置，正式留出封存。[历史联合消融与原查询](benchmarks/advanced.md#memoryagentbench-原生召回查询复验)

- `040e4aeb` 修复精确覆盖与受限动态来源混用时跳过合规模型整篇重排的问题。24 使用真实 alime 验证混合请求只对两条合规证据评分，动态依据仍可在本请求交付。纯合规请求沿用片段精排，公开题入模与区间 **5/5** 一致，**397** 项 SDK／HTTP 测试通过。[接入约束](docs/guides/retrieval.md#按请求选择证据覆盖范围) · [前后实测](benchmarks/advanced.md#混合来源中的精确覆盖)

- `feeee66a` 恢复 Travel 双臂空回包，`258c82a1` 同步独立回执复核。24 通过 **150** 项评估契约，并验证两臂各一次受控空回复均从真实 Qwen 恢复。新公开开发组共 **8/8** 位旅行者有效。统一预设与原生 Hy-Memory 的 SPS 为 **100.00%／87.50%**，PS 为 **62.50%／0.00%**，SR 均 **0.00%**，逐人 **5 胜、3 平、0 负**。16 个判分已复算，单组按开发结果登记。[传输修复及回执](benchmarks/omni-protocol.md#travel-原生双臂的空回包恢复)

- SDK 片段精排在 FactCon 32K 轮换题为 **20/20**、原预设 **4/20**、原生 agentmemory **16/20**。EventQA 为 **15/20**、原预设 **13/20**、原生 BM25 **17/20**。另五份历史的公开开发复验 **20/20** 对均有效。FactCon 262K 为精排 **8/8**、原预设 **3/8**、原生 agentmemory **4/8**，EventQA 为 **11/12**、**10/12**、原生 BM25 **11/12**。两面板精排召回 P95 分别为 **1.44／4.55 秒**。全部 40 次召回实跑，18 个模型请求完全相同后复用归档。局部收益已验证，保留宿主显式选配与正式留出。[SDK 复验](benchmarks/advanced.md#使用正式-sdk-重新检索同六题) · [跨历史配对](benchmarks/advanced.md#在五份不同公开历史复验片段精排)

- FactCon 32K 新冻结公开开发轮完成 **100/100** 对。统一预设 **37/100**、原生 agentmemory **83/100**，差 **−46.00 个百分点**，**6 胜、42 平、52 负**。独立复核全部 200 个判分、2,310 个形成及 100 个召回向量收件，原生竞品召回中的一次传输故障已按相同载荷恢复。候选与竞品分别有 **46／5** 次答题触及原生 10 Token 上限。该轮只有一份完整已暴露历史，片段精排结果单列。[故障、收件及结算](benchmarks/omni-protocol.md#factcon-32k-原生向量收件的传输恢复)

- `47601fd5` 接通执行示例及单步的严格回执回读。24 重开原生 ALFWorld 持久库，确认 **72/144** 个轨迹步骤及 **32/64** 个示例步骤来自已标明的宿主执行回执。双观察候选已从 120 局公开归档复算，**37/46** 个首条交付可在原预算中再加一处独立历史位置，六局原生配对中双观察、单观察和 SkillNudge + streamICL 各 **6/6**，同题归档 Advanced **5/6**。额外观察维持选配，正式留出封存。[回读契约与执行复验](benchmarks/action-formation.md#保留首条观察后补入另一次执行的不同位置)

- `c9602d2f` 让预算补窗按较短合法原文区间收费。24 轮换公开开发样本的整句补窗与归档原版均为 EventQA **8/10**、FactCon 32K **4/10**，原生 BM25 **8/10**、agentmemory **9/10**。`f62962f3` 在整句放不下时按词界修整，40 题冻结原文回放改变 24 份入模，保留原证据及预算。397 项 SDK／HTTP 和 147 项评估契约通过。补窗保持选配，正式留出封存。[配置和验证](benchmarks/advanced.md#长历史原文全量交付的顺序与选材消融)

- 24 完成 EventQA **3/3** 个公开开发配对。统一 `qwen38-27b@1.0.0`、紧凑选配及原生 BM25 分别 **2/3、3/3、2/3**。唯一胜题在两侧首轮均已找到来源，选配实际交付了支持答案的 81 字符原文。隔离预算落选补窗后，同题 EventQA **2→3/3**，FactCon 32K **2→1/3**。紧凑及补窗保持选配，后续验证新增证据适用性。共享 BM25 的快照复验已核验 3 对真实 FactCon 32K，形成向量批次 **7→0**，入模和判分一致。正式留出封存。[原生配对](benchmarks/advanced.md#长历史原文全量交付的顺序与选材消融) · [快照入口](benchmarks/README.md#开发轮怎样跳过重复工作)

- `3f15fff4` 修复带精确引用的循环更正。SDK 保留循环内可见冲突，循环之外的明确更正继续生效。24 复核真实 HTTP、重开持久化存储和撤回，397 项 SDK／HTTP 和 146 项评估契约通过。公开答题收益待单独验证。[验证与原始回执](benchmarks/fact-evolution.md#循环更正中的事实读取)

- 24 从持久化原文逐字复现 **243** 道公开开发题，**119** 道可按会话复序。抽样原生重答 **22/22** 对有效，宽证据复序逐题同分。加入紧凑选材后旧归档的两项单跳和 EventQA 有收益，多跳小样仍 **0/5**。当前 SDK 单独实跑 FactCon 32K **3/3** 对，预设、紧凑选配及原生 agentmemory 各 **2/3**，紧凑相对预设 **1 胜、1 平、1 负**，召回 P95 **0.548→0.414 秒**。继续把显式生效条件和简明证据作为跨任务验证重点，正式留出封存。[原文、复序、选材和真实 SDK 对照](benchmarks/advanced.md#长历史原文全量交付的顺序与选材消融)

- `21eada99` 的 `qwen38-27b@1.0.0` 在 24 通过两套原生入口的同一冻结装配核验。FactCon 32K 单跳 **3/3** 对有效，预设和原生 agentmemory 各 **2/3**。ALFWorld **3/3** 对有效，预设和原生 SkillNudge + streamICL 各 **2/3**。两项均逐例持平，候选在线召回 P95 分别 **0.548／0.672 秒**。后续扩到未参与选型的公开开发历史，正式留出封存。[实际装配指纹、同环境复核与入口](benchmarks/README.md#qwen-预设的双入口原生验证)

- 24 核验 **120/120** 个公开 ALFWorld 开发场景。归档 Advanced **74/120**，原生 SkillNudge + streamICL **92/120**，差 **−15.00 个百分点**，**6 胜、90 平、24 负**。Advanced 在菜单提供拾取项的 **91** 局全部拾取，**89** 局当步拾取。**24** 个竞品独胜场景中 **13** 局未看到拾取项，**11** 局拾取后仍失败。同预算搜索探针 **5/5** 对有效，原交付、只裁剪、重提目标和补搜索状态均 **2/5**，实际拾取均 **4/5**。拾取后的 **11** 个竞品独胜场景有 **47** 个菜单外提议，**36** 个被原生环境换成不同动词，竞品均为 **0**。复核 **1,687** 个实际模型输入并独立续跑 **5/5** 个配对后，已确认三臂逐题首个动作相同。原交付 **4/5**，仅裁减与追加真实执行回执各 **3/5**。这条请求提示未显示收益，研发重点转向跨场景经验及长历史原文组织。本轮为旧版公开开发归因，最终留出封存。[逐阶段数据与原件](benchmarks/action-formation.md#从工具菜单和实际拾取定位执行阶段)

- `651574d2` 让成对学习按每空间的真实提交截止点核对输入证据、原始依据和执行观察。24 重放 **101** 局公开 ALFWorld 开发前缀，核验 **202** 个归档形成响应。备选组装改变 **12** 份入模，其中仅 **2** 份改变证据集合。两局原生复判 **2/2** 对有效，原组装与备选均 **0/2**，同场景归档原生 SkillNudge + streamICL **1/2**。两对通过新截止点校验，拟合权重全零，SDK 使用原组装。未获得独立的可切换场景，Advanced 默认继续现有策略，正式留出封存。[训练接入](docs/guides/advanced.md#从同一任务的两次执行中学习选材) · [换材、原生配对及截止点](benchmarks/action-formation.md#公开-alfworld-中的成对证据学习)

- `91e8e548` 让结构化事实查找、召回更正补查和冲突组装复用宿主同一份谓词映射。24 的受控跨写法案例 **8/8** 个配对有效，Qwen 27B 作答 **2/8→8/8**，真实 HTTP 和 SDK **16/16** 次交付一致。十份公开 LongMemEval-S 历史的冻结请求 **10/10** 份入模逐字一致。两条真实更正可按规范谓词回读并追溯原话，两条引文均有旧值字样，生效前没有独立证据支持该值。通过 **392** 项 SDK／HTTP、**145** 项评估契约、Ruff 和 TOML 接入。默认采用原 Advanced，正式留出封存。[共享映射接入](docs/guides/evolution.md#事实读取和召回共享同义谓词) · [验证与回执](benchmarks/fact-evolution.md#统一谓词后沿同一事实的更正链读取)

- 24 冻结已形成的画像和候选池，用同一版本的完整原文承接单一来源派生项的重排名额。两项各 **10/10** 道原生配对有效。LoCoMo 条件画像版 **8→9/10**，同题归档 Advanced **9/10**、原生 MemOS OSS **7/10**，标注原话完整交付 **10/12→12/12**。PersonaMem-v2 **6→5/10**，原话完整交付均 **16/22**，画像实际入模 **47→1**。高级默认维持现状，实验留作证据阶段归因，正式留出封存。[配对、入模覆盖与在线耗时](benchmarks/advanced.md#让完整原话承接单一来源的重排名额)

- 24 上轮换两份 LoCoMo 公开开发历史，条件画像候选、同题归档 Advanced、同题原生 MemOS OSS 分别 **8/10、9/10、7/10**，**10/10** 对共同有效。**85** 条带条件画像均有精确出处，入模 **71** 次，未命中这十题的标注来源。标注原话完整交付 **11/12→10/12**，唯一退化题仍保留完整标注原话。去除事实覆盖豁免的证据回放进一步降至 **8/12**。维持 Advanced 默认，优先隔离新增画像对原证据的挤占和排序影响。正式留出封存。[轮换历史、三方复判及组装消融](benchmarks/advanced.md#在两份轮换历史上验证条件画像)

- `d53d2525` 让后台 Reviewer 的独立分组在并发槽位释放后立即补位，保留输入顺序发布和游标原子提交。24 上按归档模型响应耗时缩放的回放，中位耗时 **3.262→2.761 秒（−15.34%）**，均匀对照持平。`90e8b3e4` 更新固定分波完成顺序的旧断言，**389** 项 SDK／HTTP 和 **145** 项评估契约通过。正式答题及在线时延另行验证。[调度回放与测试回执](benchmarks/advanced.md#后台-reviewer-按空闲槽位补组)

- `9e754334` 允许现有画像复核补齐同一发言中漏出引文的已声明条件，发布时逐字核验原引文和全部条件。24 上 LoCoMo 带条件画像 **35→52**，此前 11 个候选漏交来源补回 5 个。原生另抽五题，共同有效 **4/5**，前版、修复版和归档 Advanced 均 **4/4**，同题原生 MemOS OSS **3/4**。一题达到原生输出上限后留为无效。两份 PersonaMem-v2 的标注来源命中分别 **13/78→15/78、7/58→6/58**。维持 Advanced 默认，下一轮用其他完整开发历史检查条件交付和退化。正式留出封存。[形成、交付及原生复判](benchmarks/advanced.md#保留同一发言中落在引文之外的条件)

- `f5c51beb` 将画像漏选复查改为按发言明确判断，可弃权。24 的两份轮换 PersonaMem-v2 历史标注来源命中 **18/136→22/136**。LoCoMo 的一份完整开发历史为 **14/18→14/18**，带条件画像 **43→35**。五道同题原生回归均有效，前版、逐条版和归档 Advanced 各 **5/5**，原生 MemOS OSS **3/5**。两侧逐题同分，维持 Advanced 默认，优先轮换历史复核丢掉的条件依据。**386** 项 SDK／HTTP、**145** 项评估契约及真实条件读取、撤回均通过。[形成、原生答题及回执](benchmarks/advanced.md#逐条复查首轮漏掉的画像发言)

- PersonaMem-v2 在 24 对 715 条可见原话做后台限定语摘录。逐条必填协议 **91/91** 批收件，形成 **92** 条具精确出处的摘录。12 道原生配对中，同来源摘录 **4/12**、全文 **3/12**、只删除末段 **4/12**，同题归档 Advanced 和原生 MemOS OSS 均 **5/12**。原漏交的 12 次候选原话均在形成阶段留空。追加重排 P95 **439.54 毫秒**，后台形成 **74.19 秒**。Advanced 保持原装配，下一轮轮换完整公开开发历史，先验证断言对象与条件出处的形成覆盖。正式留出封存。[固定来源对照、阶段归因和复算](benchmarks/advanced.md#后台提取断言与限定语后对比全文和摘录)

- PersonaMem-v2 在 24 复算 28 次因字符预算落选的完整原话，候选前 32 位 **0/28**、前 160 位 **13/28**。四份已接触公开开发历史抽样的有效原生配对中，分批名单全空并逐字沿用原组装，逐项必填评分 **4/12**，同题归档 Advanced、原生 MemOS OSS 均 **5/12**，只删除末段 **4/12**。必填评分覆盖到 12 次候选中的缺失原话但均评零，选材 P95 **21.43 秒**（含共享限流排队）。维持当前 Advanced，优先用后台形成的可追溯条件证据验证原话及其语境能否在固定预算下改善答题。正式留出封存。[原生配对和候选归因](benchmarks/advanced.md#按队列分批核验预算落选原话)

- ALFWorld 按独立历史支持补入一条观察，**5/5** 个公开开发配对有效，原交付、原排序和多历史支持均 **4/5**，同题历史 Advanced 与原生 SkillNudge + streamICL 均 **4/5**。工具明确未见目标后固定同一前缀继续，撤下与保留旧线索均 **2/3**，分别续跑 33／35 步。要求初始位置集合相同后，只有 **2/48** 局仍有至少两个历史会话支持。原始频次与事后撤下均归研究结果，Advanced 继续原装配，正式留出封存。下一轮优先验证能关联当前决策条件的新证据，特别是 PersonaMem-v2 仍缺交付的可追溯原话和其适用条件。[原生复判和供给](benchmarks/action-formation.md#按独立历史支持排序以及工具否定后的续跑)

- `c3465fee` 增加按需的精确父轨迹替换。ALFWorld 原后十局 **10/10** 可在原预算内入模，原交付、仅删除及换入示例均 **7/10**、逐局同分。同题历史 Advanced 和原生 SkillNudge + streamICL 均 **7/10**，历史完整 20 局的差距仍单列。SDK SQLite 重放及真实 HTTP 已核验，DBBench 离线迁移 **19/20** 份改变交付。维持 Advanced 默认。下一轮先验证可追溯的新观察和适用条件能否改善当前决策，正式留出继续封存。[三臂复判及迁移](benchmarks/action-formation.md#用成功示例只替换精确父轨迹)

- ALFWorld 的 `c711b4d1` 同环境独立复跑 **20/20** 局有效。当前 Advanced 和成功示例装配均 **12/20**，**1 胜、18 平、1 负**，两次同期 SkillNudge + streamICL 均 **14/20**，各差 **−10 个百分点**。候选形成 12 条示例，实际入模全在前半程的 8 局。后十局 72 次字符预算拒绝，额外空间需求中位数 731 字符。召回 P95 **2.66→2.51 秒**，P99 **3.43→4.30 秒**。维持 Advanced 默认。优先验证同预算下精炼经验的真实行动收益，保留正式盲测。[结算、阶段与原始回执](benchmarks/action-formation.md#从空记忆重跑成功示例装配)

- `2707156f` 提供可选两阶段显式更正形成。24 在十份 LongMemEval-S 公开开发历史离线核验 **148/148** 个归档请求，保留 **43** 条普通事实及 **2** 条更正。同预算的 **10/10** 道题交付引用集合一致，九题逐字一致。前三份知识更新原生 **3/3** 对，两臂均 **2/3**。第二阶段失败时游标留在 **0**，重开后仅提交一次。两条更正仍无可追溯的旧值，不据此改 Advanced 默认。下一步优先验证跨会话对同一状态的语义匹配和有实际出处的旧值。[形成与交付验证](benchmarks/fact-evolution.md#分离普通事实和显式更正的形成)

- 真实 LongMemEval-S 开发回放的 10 份历史各写入完整 **4,873** 条消息。在冻结 **72** 条形成诊断输入上，普通抽取 **43** 条，启用同次更正抽取 **10** 条，其中 **2** 条重复表述同一更新，无可接续旧值。前三份知识更新历史改用已形成画像的跨会话整理，**94** 次形成收件发布 **80** 条关系，其中 **1** 条跨会话并成功交付。原生答题基线和补查均 **2/3**，共享错题两边已有参考字面。下一步分别验证跨会话的关系匹配与信息生效时点，保持 Advanced 默认。[真实形成、原生对照及误差](benchmarks/fact-evolution.md#在公开对话验证更正形成和跨会话交付)

- `b0d6901e` 的可选多跳更正补查在 24 完成 **8/8** 个受控 Qwen 配对，单跳 **3/8**、三跳 **8/8**，回环 HTTP 与 SDK **16/16** 次一致。SDK 召回 P95 **1.99→2.96 毫秒**，两侧各 96 次。旧 FactCon 6K／32K 两套已归档形成的 **380／1,839** 条事实均无显式更正关系。下一轮优先验证真实历史的更正形成与引文，在能稳定触发后比较原生效果。Advanced 默认和正式留出保持原安排。[使用与验证](benchmarks/fact-evolution.md#沿连续的显式更正补查当前值)

- FactCon 6K 在 24 补齐原生 agentmemory 对照，**100/100** 对有效。原生竞品 **80/100**，固定证据原序标注 **77/100**（**−3 个百分点**，14 胜、69 平、17 负），修复段落 **69/100**，BM25 **49/100**。另逐字核对 LongMemEval-S **120** 份公开开发历史的 **8,700** 条入模证据，均已有发生时间。原生竞品独胜的 17 道中有 7 道仅竞品交付含参考字面。优先验证显式更正与新值出处的完整交付。保持 Advanced 默认和正式留出。[原生竞品及迁移检查](benchmarks/evidence-chain.md#6k-在-24-补跑原生-agentmemory)

- 24 的 FactCon 固定证据复验在 6K／32K 完成 **100/100、20/20** 对。较新值前置 **69→49/100、12→8/20**，原序标注来源先后 **69→77/100、12→12/20**。双边排除两道重合题后方向一致。两份历史均已接触，保持 Advanced 默认。下一步冻结标注与预算，在隔离的公开开发历史覆盖更正、历史值查询和跨来源冲突，再决定是否接入 SDK。[消融、分母和回执](benchmarks/evidence-chain.md#固定证据下的原文先后标注)

- 24 的 FactCon 6K 原生 **100/100** 对结算。逐字引文 **71/100**，旧段落 **66/100**，修复后段落 **69/100**，同题 BM25 **49/100**，14 的原生 agentmemory **84/100** 单列参照。修复段落臂 31 道错题有 **10** 道答成同一事实槽中的较早值。[原生答题与误差](benchmarks/evidence-chain.md#6k-原生答题结算)

- `7163bb15` 让 MemoryAgentBench 开发题在召回后并发答题并沿用共享限流。24 实测串行、4 路 **5/5** 对最终上下文、答案和判分一致。4 路一次网关超时，墙钟 **28.28→198.81 秒**，其余题可先落盘。145 项评估契约通过。[计数、回执和运行方式](benchmarks/README.md#memoryagentbench-开发题并发作答)

- `04a04a41` 修复数字编号与同一行正文被分离。24 的 FactCon 6K、32K 公开开发历史，孤立编号分别 **455→1**、**2,310→4**，三份 LoCoMo 对话的 **1,774** 条消息区间一致。真实 Qwen 形成探针两份开头前缀合计 **14→25** 条，25 条修复版事实均可回查原编号。385 项 SDK／HTTP、144 项评估契约通过。同条件的原生 6K／32K 对照使用独立目录继续推进。[编号引用与公开回执](benchmarks/evidence-chain.md#编号列表按完整条目定位引文)

- `507759dc` 支持宿主为事实提取和原文复核声明同一谓词方向。24 的两类新受控任务 **8/8** 对有效，原装配和 Full Context 各 **6/8**，方向说明、已有段落引文各 **7/8**，合用 **8/8**。分别恢复了历史负责人和带条件的格式更正，4 对真实 HTTP 和 SDK 均一致。384 项 SDK／HTTP、144 项评估契约通过。下一步优先在有独立历史的公开开发面板验证，按生产可见的谓词目录提供定义。[分项与回执](benchmarks/fact-evolution.md#关系方向说明与整段引文的配对验证)

- `fd841e0c` 支持受控条件别名，跨文本和结构化行使用同一条件值，同时保留逐字引文。24 的 8 个受控原生配对中原条件 **2/8**、别名 **5/8**、Full Context **5/8**，与 Full Context **2 胜、4 平、2 负**。11 次后台收件完全复用，4 对真实 HTTP 与 SDK 一致。383 项 SDK／HTTP、144 项评估契约通过。优先用独立来源验证关系主客体方向和适用条件引文完整性。[运行证据与接入](benchmarks/fact-evolution.md#跨文本和结构化行使用同一条件值)

- `6af36b37` 将同一请求属性传给事实路径的证据核验，恢复符合父记忆条件的多跳证据。24 上主路径和重排回退分别通过 **6/6** 个 SDK 与真实 HTTP 情形，缺少或不符合条件、白名单排除和来源撤回仍未交付。公开开发回放核对 **114** 题、**1,131** 个提案的 **2,622** 条路径，空属性下一致。**382** 项 SDK／HTTP、**144** 项评估契约通过。此轮验证事实链实际交付，答题证据见后续各轮原生回执。[复现和回执](benchmarks/evidence-chain.md#让事实链沿用请求的适用条件)

- `00ccd56e` 新增可选的歧义弃权，冲突证据组得分最高时保留原召回。19 个冻结歧义提案中未找到可唯一选支的题面实体。24 的 SDK 原生复验 **114/114** 对，FactCon 262K 从 SDK 补充 **19→21/100**，**2 胜、98 平、0 负**，同题 agentmemory **2/100**；64K **1/10**、EventQA **3/4** 均持平。共享前缀和保留所有分支在 262K 的探针均 **20/100**。381 项 SDK／HTTP、144 项评估契约和真实 HTTP 回环通过。在可信来源形成或独立开发历史中验证更通用的条件证据，避免继续围绕已接触歧义题优化，当前功能显式选配。[取舍、账本和复跑](benchmarks/evidence-chain.md#核对题面约束并比较歧义处理)

- `2c55100e` 提供可选事实链补充，最终核验仍有效才使用余量或交换最短合法尾部。24 的三项已接触开发历史通过 SDK 复验 **114/114** 对，FactCon 262K **18→19/100**，低于同一历史冻结交换的 **22/100**，FactCon 64K **1→1/10**，EventQA **3→3/4** 且保留全部原文。380 项 SDK／HTTP、144 项评估契约及真实 HTTP 回环通过。继续追查候选与评分输入的差异，扩大独立历史前保持显式选配。[线上分支实测与原生回执](benchmarks/evidence-chain.md#通过-sdk-复验事实链补充)

- 24 冻结已接触的 **114** 道开发题，核验普通召回加事实链。EventQA **4/4** 对有效，整链替换 **0/4**，保留原文后补充 **3/4**，原 Advanced 和 BM25 各 **3/4**。FactCon 262K **100/100** 对有效，末端续查及只删尾部各 **18/100**，最小尾部交换 **22/100**、同集合整链相邻 **23/100**，同题原生 agentmemory **2/100**。64K **10/10** 对有效，补充策略与原交付均 **1/10**，只删尾部 **2/10**。优先在独立开发历史检验有证据价值的预算交换，保留可见出处、整组交付与正式留出。当前结果为回放消融。[同预算对照、独立复判和复跑](benchmarks/evidence-chain.md#保留普通召回时补充已核验的事实链)

- `7fae96be` 将整链重排接入 SDK 的可选回退，`0af35a16` 增加评分后对新勘误的复核。24 上 FactCon 64K **10/10** 对有效，两臂逐题同分，均 **1/10**，实际改变 **5** 道交付。EventQA **4/4** 对有效，整链替换 **0/4**、归档 Advanced 与 BM25 各 **3/4**。候选保持显式选配，优先验证事实链能否作为补充证据、在同预算保住普通召回的关键依据。379 项 SDK／HTTP、144 项评估契约及真实 HTTP 回环通过。[SDK 装配](docs/guides/evolution.md#仅在主计划没有路径时重排整链) · [跨任务配对](benchmarks/evidence-chain.md#sdk-中的整链重排回退和跨任务复验)

- 24 的 FactCon 整链重排在两份已接触公开历史完成原生复判。262K 多跳 **100/100** 对有效，alime **28/100**、归档 Qwen 选路 **21/100**、末端续查 **18/100**、归档紧凑原文和原生 agentmemory 各 **2/100**。相对 Qwen **18 胜、71 平、11 负**，净增来自原回退题。64K **10/10** 对有效，整链重排 **2/10**，归档 Qwen 选路和末端续查各 **1/10**。后续冻结「已有完整路径优先、回退时重排」并扩大独立公开开发复验，先覆盖其他任务和实测 SDK 在线延迟。Advanced 默认继续沿用现有装配，最终留出封存。[双历史配对、来源核对和回执](benchmarks/evidence-chain.md#对整条已核验的事实路径重排)

- `eaf6cecb` 支持在同一次调用中提出主事实计划和备选。SDK 只整组返回可核验路径，互相冲突的可执行计划回退普通召回。24 的 FactCon 262K 多跳 **20/20** 对有效，单计划 **2/20**、备选配置 **1/20**、紧凑复序 **1/20**、冻结 Advanced 与原生 agentmemory 各 **0/20**。EventQA **4/4** 对有效，两臂均回退，同为 **3/4**。批量规划保持选配，默认仍为 1。378 项 SDK／HTTP、144 项评估契约及真实 HTTP 整链交付和越权复验通过。[配对和装配](benchmarks/evidence-chain.md#一次规划核验主路径与备选路径)

- FactCon 262K 多跳的 **20/20** 道公开开发题已逐跳核验。**10/20** 道找到末端与参考字面相符的可追溯候选路径。宽召回完整引文从融合、组装候选到最终入模为 **10→10→0**，紧凑复序为 **10→2→2**。相同路径池上原生整条选择 **1/20**、逐跳选择 **0/20**、冻结 Advanced **0/20**、紧凑复序及 BM25 各 **1/20**、原生 agentmemory **0/20**。逐跳选择 P95 **2.98 秒**，整条 **1.15 秒**。事后人工复核的九条路径用结构化断言或带编号原句重答均 **8/9**，只用于定位质量瓶颈。保留现有 Advanced，后续优先验证查询与关系全链的语义匹配和完整交付。[阶段归因与原生复算](benchmarks/evidence-chain.md#区分路径候选筛选组装与选路)

- `2b2d59a9` 提供可选 `sentence.window`，在同一局部预算内保留完整命中原句。24 的 140 道公开开发题离线回放中，FactCon 32K 参考字面覆盖 **88/100→92/100**，262K 多跳 **10/20→10/20**。原生 FactCon 32K **8/8** 对有效，词窗 **2/8**、句窗和冻结 Advanced 各 **3/8**、原生 agentmemory **7/8**；EventQA **8/8** 对有效，词窗、句窗、BM25 各 **5/8**，Advanced **6/8**。EventQA 组装 P95 **0.81→1.07 秒**。继续保留为展示与证据取窗选项，Advanced 默认保持现行配置。后续优先验证多跳关系是否在选材前已经缺失。[冻结回放与原生复算](benchmarks/advanced.md#在词法预算内完整交付命中原句)

- `c73f817e` 将 `tree.summary` 的可配置并发扩展到单条长来源的独立区间。24 的 InfBench 同一份公开开发长文使用 3 路后台形成，归档串行 **169.49 秒**、本轮 **101.26 秒**；重开后覆盖同一组 **20** 个精确原文区间。原生 **1/1** 对有效，串行树摘要 **45.57% F1**、并行树摘要 **49.48%**、冻结 Advanced **8.51%**、原生 BM25 **13.22%**。固定模型回放两臂各 **30** 个相同请求，最终版本、正文和撤回行为均一致。并发默认仍为 1，正式留出与最强竞品验证保持原计划。[后台与原生回执](benchmarks/advanced.md#并行形成单条来源的区间摘要)

- `eba7a3a6` 可把同一工具返回的结果首行和已确认的执行字段共同交付。上轮 DBBench 改选观察的两道题三臂原生重跑均 **2/2**。再固定所选观察，只补执行字段，DBBench 两臂均 **2/2**，同题原生竞品 **2/2**。ALFWorld 预先排除一局超预算，**5/6** 对有效，仅结果与加字段各 **4/5**，同题原生竞品 **5/5**。该选项在 SDK 与真实 HTTP 的两个精确区间一致。原证据中的执行参数重复提示未带来答题收益，选配与正式留出保持原安排。[原生复判](benchmarks/action-formation.md#同一工具返回中保留实际执行字段)

- `672084ae` 支持按实际工具返回重排已核验的补充证据。24 的 12 局 ALFWorld 公开开发回放有 9 局改选观察，原生复判 **6/6** 对有效，两种顺序各 **5/6**，同题原生 SkillNudge + streamICL **6/6**。动作在 5 局改变、3 局前三步分岔。DBBench 的 6 份归档有 2 份改选，原生得分未重跑。选配能力已通过真实 HTTP 和 SDK 验证，保持 Advanced 默认。下一轮优先验证比已选单份轨迹提供更多独立信息的背景经验，最终留出保持封存。[原生回执与 SDK 配置](benchmarks/action-formation.md#按已核验的工具返回重排补充证据)

- `2121ab2a` 并行启动原查询与有界模型扩展。24 的 PersonaMem-v2 **16/16** 对有效，两臂均 **7/16**，同题原生 MemOS OSS **10/16**。候选补回 2 条完整用户原话，融合候选版本集合未变。EventQA 五路并发时 **0/5** 个改写在期限内收件，串行复验 **5/5** 个收件但最终交付仍相同，候选、同题 Advanced 和 BM25 各 **4/5**。保持选配，后续优先检查能否通过独立来源或形成证据补入候选池中缺失的信息。375 项 SDK／HTTP、144 项评估契约和真实回环验证通过。[跨任务复算](benchmarks/advanced.md#带期限的并行查询扩展)

- 24 的 EventQA Full 原生复验覆盖五份已接触的公开历史，**20/20** 对共同有效。官方 Advanced **16/20**、紧凑证据 **13/20**、BM25 **15/20**。仅查询路由和两阶段证据复核均逐题与 Advanced 同分，两阶段等待 P95 **0.80 秒**。更早的 64 道和 46 道开发复验继续分别归档，官方 Advanced 保持当前配置。最强外部对照仍待验证，正式留出继续封存。[原生配对与路由核验](benchmarks/advanced.md#eventqa-full-的-20-道原生配对)

- `0c78d96c` 支持在一个 alime 批次超时时保留另一批的实际分数。真实双批在 PersonaMem-v2 **4/4** 份公开开发归档逐字复现单批交付。模拟一次挂起的同题原生复判 **4/4** 对有效，单批和保留已完成批次各 **1/4**，直接融合 **0/4**，故障臂重排 P95 **4.01 秒**。24 的 **374** 项 SDK／HTTP、**144** 项评估测试和真实回环 HTTP 通过。选项保持关闭，后续以跨任务批次一致性和实际长尾核定适用范围。[接入、原生答题与收件](benchmarks/advanced.md#单批超时时保留已返回的分数)

- 五个长文公开开发面板冻结 **26** 道题，只看 SDK 实际收到的检索查询做覆盖判断，再从已核验原生两臂选取结果。FactCon 32K／262K 单跳由宽证据 **1/5、0/5** 到 **5/5、4/5**，InfBench 保持 **9.78% F1**。EventQA **1/5**、多跳 **0/6**，均漏掉紧凑臂的收益。**25/26** 个有效路由返回，HTTP P95 **1.04 秒**，一次超时按宽证据。继续验证实际证据能否改善覆盖选择及控制在线等待。[冻结计划和复算](benchmarks/advanced.md#由真实检索查询选择长文覆盖范围)

- PersonaMem-v2 在 `c7003a52` 的 **109** 道公开开发题逐字复算两种句界裁剪。低排名来源缩短 **0/109** 道触发；候选在原排名预算边界改为整句摘录改变 **14/109** 道，完整标注覆盖仍为 **172/298**。这 14 道同轮原生重答，原组装 **9/14**、整句摘录 **8/14**、归档原生 MemOS OSS **7/14**。维持当前 Advanced，后续重心转到更早的语义选材以及完整证据的实际使用。[原生收件及出处](benchmarks/advanced.md#按完整句子分配原文字符)

- PersonaMem-v2 用 `c7003a52` 从空的本地持久化存储重建四份公开开发历史，**109/109** 道共同有效。当前 Advanced **53/109**、归档同环境原生 MemOS OSS **59/109**，差 **−5.50 个百分点**，冻结前版 **54/109**。竞品独胜题里有 **28** 次完整原话在字符预算阶段落选，另有 **2** 道标注原话齐全仍答错。会话预算消融只改变 **3/109** 份交付，三题重答从 **2/3** 降至 **1/3**。维持现行组装，继续分别验证选材和完整证据的利用。[原生复验和预算诊断](benchmarks/advanced.md#当前-main-重建-personamem-v2-与会话预算消融)

- `ff5fad90` 支持宿主发布版本化的结构化来源时间范围，核心在召回、精确回读和目录可见性判断中执行。24 的 **4×40** 个合成候选判定两臂全部正确，结构化臂模型调用 **4→0**，召回 P50 **1,312.51→5.68 毫秒**。真实 HTTP 复核 SQLite 重开、规则更新和空范围，另确认并发更新时拒绝使用旧规则的结果，匹配规则的临时来源缺少登记时保持拒绝。373 项 SDK／HTTP、144 项评估契约通过，Benchmark 结论沿用原生配对。[判定、复跑与收件](benchmarks/advanced.md#执行宿主声明的来源时间范围)

- `abae4b8a` 为使用限制判定增加可选原始来源时间。24 的真实 Qwen **24** 次受控判定中误拒 **9/12→3/12**，两臂 **0/12** 误放。SDK／真实 HTTP 回环的截止版本与空范围行为一致，372 项 SDK／HTTP、144 项评估契约通过。此前紧凑编号在 PersonaMem-v2 **8×211** 个候选的逐版本复算显示 **19** 次入模证据因限制判定改变被直接移除，新增 **39** 次入模均已在两臂获准。该历史未提供来源时间。两功能继续选配，正式留出封存。[判定影响和时间条件](benchmarks/advanced.md#让使用限制判定读取原始来源时间)

- `89e3b526` 新增可选的紧凑显式编号判定。24 上 **256** 次人工标注判定中两格式均 **0/16** 误放、同样 **3/240** 误拒。按位置返回的研究臂发生 **11/16** 次误放，已淘汰。PersonaMem-v2 **8/8** 道原生配对中两格式各 **7/8**，同题冻结 Advanced 与原生 MemOS OSS 各 **6/8**，召回 P95 **10.86→8.70 秒**。实际放行新增 **4** 次、减少 **73** 次，原生开发历史缺少权限真值，继续保留整数数组默认。SDK 和真实 HTTP 四种情形一致，371 项 SDK／HTTP、144 项评估契约通过。[受控回执、原生配对与 SDK 接入](benchmarks/advanced.md#用紧凑的显式编号判定使用限制)

- LoCoMo 两份公开开发历史结算 **330/330** 道，**273** 道五方共同有效。补邻句 **239/273**、冻结 Advanced **237/273**、只删末条 **238/273**、原生 Counterparts Conan **231/273**、原生 MemOS OSS **218/273**。两份历史相对 Advanced 的净变化为 **+4／−2** 题，原候选重放召回 P95 **55.26→283.49 毫秒**。历史 114 对中参与选型的 12 道贡献相对 Advanced 净增 7 题中的 6 题。保留 `scored_neighbor.compose` 选配，正式留出封存。[历史样本分解](benchmarks/sota-reference.md#在漏交题中区分缺原话与证据位置) · [整史结算](benchmarks/sota-reference.md#两份公开开发历史的整史回放)

- `235c565b` 在 SDK 与 HTTP 增加限制快照、策略、模型批次、可选整组复核计时。24 的 PersonaMem-v2 **8/8** 对有效，每批 64→128 条，候选与限制逐题相同、验证模型请求 **32→16**，召回 P95 **9.26→9.99 秒**、策略 P95 **7.44→8.14 秒**。两臂 **7/8**，同题原 Advanced 和原生 MemOS OSS 各 **6/8**。新批次多放行 16 次候选，2 题入模改变，逐题得分相同，放行准确性未标注。维持现行配置，优先对在线等待约 **80%** 的判定策略验证可由宿主确定的适用范围。370 项 SDK／HTTP 与 144 项评估契约通过。[实际收件与阶段计时](benchmarks/advanced.md#分阶段核算限制判定的等待)

- `f080a26f` 支持将明确回应作为独立经历保存，只依赖提议和回应版本。24 复用同一份真实形成回执，两个决定的依赖由 7／8 个来源分别降至 2 个，较长决定 **2,049→374 字符**。PersonaMem-v2 同一公开开发历史 **8/8** 对有效，嵌入和独立均 **7/8**，原 Advanced 与原生 MemOS OSS 各 **6/8**。16 次进入组装的机会中，独立版实际交付 **1** 次，嵌入版 **0** 次。**370** 项 SDK／HTTP 与 **144** 项评估契约通过。保留选配，下一轮优先验证适用条件如何影响交付，Advanced 与封存留出保持。[真实回执与出处](benchmarks/advanced.md#让明确回应独立于整段经历)

- `c4ea50ae` 增加可选 `atomic_speaker_pair.compose`。真实 HTTP／SDK **6/6** 场景一致，369 项 SDK／HTTP 与 144 项评估测试通过。PersonaMem-v2 **40/40** 道有效，原子成组和仅联合排序各 **15/40**，原 Advanced 与同题原生 MemOS OSS 各 **17/40**。成对证据完整交付 **1,296→1,311**，只交付一端 **102→0**。LongMemEval-S 另在 30 份冻结历史离线复验，交付 738 个显式组，未重答。保留可选原子预算，后续优先判断提议、明确确认或条件更新等实际语义关系，现行 Advanced 与封存留出保持。[接入](docs/guides/retrieval.md#让相邻的两条原话一起竞争预算) · [原生对照与迁移](benchmarks/advanced.md#按整对相邻原话分配预算)

- PersonaMem-v2 同预算复验完整尾部重排 **40/40** 对有效。完整候选 **16/40**、窄候选 **18/40**、原 Advanced 与原生 MemOS OSS 各 **17/40**。原版漏交的 39 次标注原话均打分，完整原话覆盖 **48/86→46/86**。扩宽纳入的 26 次标注中 24 次单独放入保留上下文可满足预算，最后仅 1 次入模。停止尾部全量重排路线，下一轮优先验证已入模依据与可补候选之间的互补关系。保持 Advanced 默认，最终留出封存。[回执与预算归因](benchmarks/advanced.md#保留原交付主体后扩大尾部重排范围)

- PersonaMem-v2 尾部重排在四份公开开发历史上完成 **40/40** 对，原 Advanced 与同题原生 MemOS OSS 各 **17/40**，只用问题重排及加已入模原话均 **18/40**，后两臂逐题同分。多答对的一题中两臂补入同一条标注原话。原交付漏掉的 **39** 次标注中 **13** 次进入有界重排候选。停止加单条已入模原话的尾部重排方案，优先验证上游能否提高互补原话的覆盖。保持 Advanced 与封存留出。[原生配对及逐题输入](benchmarks/advanced.md#以已入模原话辅助尾部重排)

- `f6b3dc0d` 区分成功示例后置组装中缺少同版本完整原文、条数触顶和字符预算不足。SDK 与真实 HTTP 在 24 的四种选材情形中输出一致，启用追踪前后交付相同。**368** 项 SDK／HTTP、**144** 项评估测试及 Ruff 通过。[SDK 和 HTTP 追踪](docs/guides/retrieval.md#用成功示例替换同源原文)

- ALFWorld 在不重叠的另一条 20 局公开连续序列复验同类目标优先。4 局交付变化，两臂均 **15/20**、逐局同分，归档原生 SkillNudge + streamICL **18/20**。示例选材 P95 **26.02 毫秒**，原归档端到端召回 P95 **2.01 秒**。另外在原 120 局验证预算回退，16 局实际用短观察替换并重跑，候选 **86/120**、上一轮同类目标 **84/120**、原示例 **83/120**、原生竞品 **92/120**。相对上一轮 **2 胜、118 平、0 负**，仍差竞品 **5.00 个百分点**。回退跨序列 **0/20** 触发，保持 Advanced 默认与封存留出。[原生、迁移与预算回执](benchmarks/action-formation.md#在不同公开序列复验同类目标优先)

- ALFWorld 的同类目标优先策略用完整 120 局公开开发序列复算，**13** 局入模改变并原生重跑，另 **107** 局按相同输入复用。候选 **84/120**、原示例选择 **83/120**，**2 胜、117 平、1 负**；同题原生 SkillNudge + streamICL **92/120**，差 **−6.67 个百分点**。实际改写的 **13/13** 局为 **9→10** 成功，实际拾取目标 **9→11**。原生竞品独胜且前三步分岔的 21 局里，**15** 局已有同类成功经验，**9** 局能满足交付约束，**6** 局因此改变输入。当前结果归公开开发诊断，继续沿用 Advanced 和封存留出。[可用性、原生配对及回执](benchmarks/action-formation.md#在已有候选里优先交付确认找到同类目标的经验)

- 固定同一历史成功观察，对照保留或省略历史动作前缀，ALFWorld 另 **8/8** 局原生有效，两臂 **5/8** 且逐局同分。同题原生 SkillNudge + streamICL **6/8**。示例中位长度 **577.5→173 字符**，小样整局 P95 分别 **23.12／73.07 秒**。保持 SDK 现有默认，不以长度缩短推断任务或在线收益。[逐步与原生回执](benchmarks/action-formation.md#固定历史观察后移除动作前缀)

- `8779bb0b` 让事实语义复核查看同一来源版本中引文前后各最多 240 字符。在 24 的 6 条固定提案中，仅凭引文复核放行 4 条被截掉否定、假设、适用范围或转述的错误提案。加入邻近原文后 **4/4** 条被排除，**2/2** 条有效事实保留。四份 PersonaMem-v2 公开开发历史的 **88** 条已发布提案复验中，仅引文保留 **87/88**、加入邻近原文保留 **88/88**。两种复核均逐字恢复 **26/26** 道最终交付，沿用原生收件，各 **11/26**；冻结 Advanced **11/26**、原生 MemOS OSS **15/26**。**368** 项 SDK／HTTP、**144** 项评估测试及 Ruff 通过。Advanced 保持既有默认策略，正式留出继续封存。[合成反例与同题原生复核](benchmarks/advanced.md#复核引文被裁掉的语义界限)

- `92d48e51` 为 `fact.model.review` 增加可选的 `confirm_grounding`。字面校验后由后台模型复核引文是否支持完整断言。24 的固定合成提案经真实 Qwen 复核，**5/5** 条不受支持的事实被排除，**3/3** 条有效事实保留原版本和引用，SQLite 重开后可读。**368** 项 SDK／HTTP、**144** 项评估测试及 Ruff 通过。该结果验证形成环节，真实任务收益待测，Advanced 默认继续使用现有形成装配。[SDK 接入](docs/guides/formation.md#发布前复核引文是否支持断言) · [固定提案实测](benchmarks/advanced.md#在已定位的引文上复核事实断言)

- PersonaMem-v2 从四份已接触公开历史固定 **16** 道题，逐题保留 Advanced 与原生 MemOS OSS 各自的同一交付。原顺序重新作答逐题复现归档，Advanced **5/16**、MemOS OSS **9/16**，差 **−25.00 个百分点**。仅轮换选项的诊断两侧均 **7/16**，两侧各 4 道题判分翻转，实际选择分别变化 6 道和 5 道。先前漏交原话的 14 道题中，Advanced 换位后有 3 道判分翻转。交付覆盖之外，原生答题本身也存在对选项位置的敏感性。正式题序、Advanced 默认与留出不变。[证据固定的换位诊断](benchmarks/advanced.md#交付固定时诊断选项位置对作答的影响)

- `2f905532` 保留原生多臂评估中没有正文的历史失败回执，按原输入和有效样本规则计数。24 上 **144** 项评估测试及改动文件 Ruff 通过。LoCoMo 在两份未用于邻句选型的历史上另取 **17** 道先前冻结且与上一轮不重合的题，四方 **16/17** 对共同有效。原 Advanced、只删末条、补邻句各 **15/16**，原生 Counterparts Conan **14/16**，三组 BestMemory 逐题同分，均比竞品高 **6.25 个百分点**。补邻句改变 **17/17** 道交付，冻结排名下的 SDK 召回 P95 **97.86→310.21 毫秒**。Advanced 默认沿用原组装，邻句保持按需启用，正式留出继续封存。[强对照和独立回执](benchmarks/sota-reference.md#新增同题原生-counterparts-对照)

- `7e1d1d95` 新增具名邻句组装插件 `scored_neighbor.compose`。24 上 **115/115** 道固定输入恢复研究交付，**6/6** 次真实 HTTP 与 SDK 证据和预算一致，显式空引用范围 **6/6** 次跳过评分。**367** 项 SDK／HTTP、**143** 项评估契约及 Ruff 通过。另外两份未参与邻句选型的公开开发历史 **6/6** 对有效，三臂原生答题均为 **5/6**。归档原生 MemOS OSS 在四臂共同有效的 **5** 题中 **2/5**，三组 BestMemory 均 **4/5**。补邻句改变 **5/6** 题的交付，冻结候选召回 P95 为 **36.23→115.68 毫秒**。Advanced 默认沿用原组装。[插件接入](docs/guides/retrieval.md#条数触顶后用重排器补一条邻句) · [工程复核与开发数据限制](benchmarks/sota-reference.md#具名邻句插件的-sdk-与-http-复核)

- `e3ed3cd9` 补上混合召回的候选版本复核。24 的 SDK 与真实 HTTP 共 **4/4** 对撤回或换版探针，旧正文进入重排 **4→0** 次，正常动态来源回放 **30/30** 对交付一致。**365** 项 SDK／HTTP、**142** 项评估契约及 Ruff 通过。评估收件计数另由 `389bc59b` 修正，**143** 项评估契约通过。[版本回执](benchmarks/advanced.md#动态回读后在重排前复核版本) · [原生检查点](benchmarks/sota-reference.md#在漏交题中区分缺原话与证据位置)

- LoCoMo 无标注 alime 邻句原生重答 **114/115** 对共同有效，候选 **103/114**、冻结 Advanced **96/114**、原生 Counterparts Conan **101/114**。相对 Advanced **+6.14 个百分点**，相对竞品 **+1.75 个百分点**，竞品差值区间跨零。条数门槛在同轮 LoCoMo **115/115** 道触发，PersonaMem-v2 **0/109**、EventQA Full **0/20**、LongMemEval-S **0/30**。其中预先按原竞品独胜选出的 12 道诊断题贡献了相对 Advanced 净增 7 题中的 6 题。另 102 题为 2 胜、99 平、1 负，仍归公开开发数据。[原生复判、对照与适用范围](benchmarks/sota-reference.md#在漏交题中区分缺原话与证据位置)

- `1df61be4` 将动态来源搜索按独立连接并行。同连接串行、渠道原序不变，可配置串行。24 的合成 HTTP 数据源回放 **30/30** 对交付一致，三个连接 HTTP 召回 P95 **236.58→141.64 毫秒**，六个连接 **438.15→232.43 毫秒**。**364** 项 SDK／HTTP、**142** 项评估契约与 Ruff 通过。未调用答题模型，客户数据源及真实任务时延待验证。[对照、分位数及复跑](benchmarks/advanced.md#不同动态来源连接并行搜索)

- MemoryAgentBench EventQA Full 五份已接触公开历史 **20/20** 对有效。差异词补原文 **20/20**、普通词面补查 **19/20**、原会话短名单 **18/20**，同题冻结 Advanced **15/20**、原生 BM25 **16/20**。对普通补查 **1 胜、19 平、0 负**，两种选材共计 P95 **1.48 秒**。另一轮无重复题的 **4/4** 对中差异词 **2/4**、普通词面 **3/4**、会话短名单 **1/4**、BM25 **2/4**，三份底稿均已接触。优势未复现，保持 Advanced 与最终留出，外部最强对照待验证。[范围与原生复算](benchmarks/advanced.md#按可见备选之间的差异补查原文)

- `4f17c36d` 让 SDK／HTTP 来源写入支持前一版本条件，恢复撤回来源时须明确指定该撤回版本。24 的两进程 SQLite 验证中 **12/12** 轮只有一个写入成功，**12/12** 个撤回后迟到写入被拒，**24/24** 次重试复用原回执。**362** 项 SDK／HTTP、**142** 项评估测试和 Ruff 通过。Advanced 答题结果与留出按冻结安排继续。[并发回执及接入](benchmarks/advanced.md#异步来源写入校验前一版本)

- `21d16e60` 修复同一对象重新登记或发布后，撤回前的历史正文与派生证据重新可见的问题。24 旧 SQLite 库原地重开后，**80/80** 个撤回前版本被排除，**160/160** 个当前版本保留。**361** 项 SDK／HTTP、**142** 项评估测试及 Ruff 通过。已更新第三方存储的撤回契约。本轮验证正确性，Advanced 答题成绩和正式留出仍按冻结安排执行。[回执与查询计划](benchmarks/advanced.md#重新登记后维持历史撤回)

- PersonaMem-v2 两份公开历史的 **200** 对相邻发言在两种承接形成规则下均无候选。单条自述形成和二次复核误准入了 **1** 条明确遗忘请求，原运行已标无效。使用宿主确认的精确来源版本做留存边界复验，排除 **6** 个版本并复核 **18** 份真实答题上下文。两种交付与裁减对照均 **2/6**，冻结 Advanced **2/6**、原生 MemOS OSS **4/6**。保持 Advanced 和正式留出，继续用贴近业务的可信来源事件验证条件记忆。[形成、范围与原生复判](benchmarks/advanced.md#验证条件事实形成和宿主留存边界)

- PersonaMem-v2 补齐同题空记忆和宽预算全历史参照。四份公开历史 **109/109** 有效，空记忆 **29/109**、全历史 **52/109**、BM25 **48/109**、冻结 Advanced **54/109**、原生 MemOS OSS **59/109**。另外两份公开历史 **6/6** 有效，两条新参照与 Advanced 均 **2/6**，原生竞品 **4/6**。主样本缺少部分标注原文的 35 道 Advanced 错题中，全历史只恢复 **7** 道。149 次标注用户原话中 **24** 次有对应画像事实、**16** 次对应事实入模。接下来在新的公开历史验证后台形成可用的条件事实，分别验证事实本身和答题能否利用，保留 Advanced 和正式留出。[配对、阶段与收件复核](benchmarks/advanced.md#补齐同题全历史与空记忆参照)

- ALFWorld 早期发现的公开开发对照 **8/8** 局有效。完整成功示例 **5/8**、发现前缀 **4/8**、前缀加已确认工具回执 **5/8**、归档 Advanced **4/8**、同题原生 SkillNudge + streamICL **6/8**。前缀加回执相较完整示例逐局打平，较原生对手差 **12.5 个百分点**。保持 Advanced 默认，最终留出封存。`301463da` 提供严格按已确认回执补查和回读的宿主选项。[配对、运行耗时与回执](benchmarks/action-formation.md#用已确认的发现前缀代替整条成功示例)

- ALFWorld 已确认进度的固定前缀三臂各 **7/7**，首动作和续跑步数逐局相同。同题归档 Advanced 与原生 SkillNudge + streamICL 也均 **7/7**。全 120 局开发归档中 Advanced **74/120**，原生对手 **92/120**。竞品独胜的 **24** 局中，**21** 局前三步已分岔，**22** 局的 Advanced 未到达本轮两个任务类型的确认进度触发点。保留 Advanced 与封存留出，优先验证原生早期决策中的经验适用性。[原生复判与全序列分岔](benchmarks/action-formation.md#在工具确认部分进度后交付剩余任务)

- PersonaMem-v2 严格两端关系在两组无历史与题面交集的公开开发样本完成 **109/109** 道配对。归档 Advanced **54/109**、分别提升两端 **55/109**、归拢与完整组计费各 **54/109**、原生 MemOS OSS **59/109**。首次 **+2/53** 未在另两份历史复现。放宽关系后得到 **27** 条非相邻关系，**39** 条总计仅 **14** 条通过语义复核，原生 **24/53** 对归档 **25/53**。保持 Advanced，不继续在这四份历史细调成组规则。优先验证其他独立开发历史的形成和连续行动中的状态依赖，最终留出封存。[关系形成、原生复判与独立历史复验](benchmarks/advanced.md#形成更正与条件关系后共同召回原话)

- PersonaMem-v2 在与前轮不重合的两份公开开发历史完成检索问法 **53/53** 道原生配对。由 **437** 条发言形成 **203** 条带精确引文范围的问法。原句、问法向量均 **24/53**，归档 Advanced **25/53**、MemOS OSS **27/53**。只用段落级复核通过的 **119** 条后，原句／问法 **23/53、24/53**。被判单段信息不足的 **82** 条里有 **78** 条用同来源全文可回答。保持 Advanced，下一步优先验证成组原文能否表示跨发言的条件、选择及变化，同时并行推进连续行动任务。盲测未动。[形成、向量、原生复判与证据范围](benchmarks/advanced.md#用来源可回答的问法参与排序)

- PersonaMem-v2 两份公开开发历史 **56/56** 对原生复判。**71** 次完整标注因字符预算落选，剩余预算中位数 **22 字符**。缩短角色标签释放 **21,102** 字符，追加 **128** 次完整来源，完整标注 **87/158→89/158**。原交付、简写与追加均 **29/56**，归档原生 MemOS OSS **32/56**。LongMemEval-S **30/30** 份离线回放新增 61 次来源，原生复判 **8/8** 对，两种候选、原 Advanced 与归档竞品均 **6/8**。Persona 的竞品独胜错题中，**11/15** 次漏交需要在原已选前缀不变时至少提前 65 个位置才够预算。保持 Advanced。已冻结与本轮历史相异的两份公开开发历史 **437** 条发言和 **53** 道题，优先验证后台从来源形成可检索问法及其对候选排名的作用。最终留出封存。[组装、跨任务复判与排名缺口](benchmarks/advanced.md#缩短重复角色标签后补入完整原话)

- PersonaMem-v2 在四份公开开发历史完成 **30/30** 道底稿／逐字摘录／条件标记原生消融。主样本三臂均 **10/24**，原 Advanced **11/24**、原生 MemOS OSS **15/24**；统一清单三臂和原 Advanced 均 **2/6**，原生 MemOS OSS **4/6**。主样本五道竞品独胜题的 **16/16** 次标注来源已进入候选，仅 **5/16** 完整入模。维持 Advanced 默认，下一轮优先核对相同预算下哪些原文组装规则造成落选，保留语义相关背景与正式留出。[原生复判与组装核对](benchmarks/advanced.md#在同一原文底稿末尾核对依据和条件)

- FactCon 多跳在相同事实图与原生预算下完成可变跳数和同跳数短名单 **40/40** 配对。32K 固定／可变／短名单为 **7/20、8/20、8/20**，64K 为 **2/20、3/20、4/20**。原排序追加 **8/20、4/20**。实际改用不同跳数的 8 题为 **1 胜、5 平、2 负**，保持 Advanced 默认。停止在两份已接触历史继续调整跳数和选路候选数，后续按业务可见证据在新开发历史验证形成与候选覆盖，优先推进与强竞品仍有差距的 Persona 和连续行动任务。该轮未重跑原生竞品，最终留出封存。[原生配对与短名单消融](benchmarks/evidence-chain.md#可变跳数与同跳数短名单)

- FactCon 多跳固定候选的方向标注消融 **40/40** 对有效，**0/40** 改变选路。32K 两个模型选路版本均 **7/20**（归档混合召回 **5/20**、原排序追加 **8/20**），64K 均 **2/20**（两组归档各 **4/20**）。搜索宽度 **24→96** 后首选逐题一致，前六条末端覆盖仍为 **7/20、4/20**。同锚点在原计划跳数可达参考文字 **9/20、12/20**，允许一至四跳变为 **17/20、19/20**。继续用现行 Advanced，优先验证候选能否根据已见关系动态延伸或停止，并用真实原生得分检验效果。在两份已接触历史内完成，原生强竞品和独立留出尚未复验。[原生复判与覆盖](benchmarks/evidence-chain.md#固定候选路径后显式标明关系方向)

- FactCon 多跳已有两份公开开发历史各 **100/100** 对有效。只补原交付缺少的连续关系后缀，32K **32/100**，原混合召回 **30/100**、整条路径 **35/100**。64K **26/100**，原混合召回 **27/100**、整条路径 **26/100**。各有 **45** 题触发，分别比整条路径少交付 **3,160、2,890** 字符。32K 中原交付没任何路径引文的 14 题，追加整条路径 **4 胜、9 平、1 负**。不把前缀重合用于默认补查，优先检验关系与当前实体、时间和任务条件是否一致。该轮未跑原生强竞品，独立留出保持封存。[冻结输入与复判](benchmarks/evidence-chain.md#只补原交付缺少的连续关系)

- Shopping 在首次决策前的 **6/6** 步原生配对中，原交付 PS **47.78%**，只重提当前约束 **33.89%**，加入上笔实际成交 **40.56%**。组合相对原交付 **2 胜、2 平、2 负，−7.22 个百分点**。同题归档 Advanced **37.22%**、Long Context **48.33%**、MAGE **16.67%**，分别沿用原生历史。继续保留现行 Advanced。下一轮将由固定提醒转向识别可验证的约束缺口，在其他记忆类任务一并验证所交付证据与决策的对应。正式留出继续封存。[原生回执](benchmarks/action-formation.md#首次购物决策前交付上笔实际成交)
- `5b60dc27` 为 SDK 上下文与 `/v1/context` 增加可选分段计时，区分宿主策略、目标范围、证据回读和组装。24 的六份冻结 Shopping 状态在 SDK 和真实 HTTP **6/6** 次内容一致，跨主体 **6/6** 次被拦截，临时证据未落库。361 项 SDK／HTTP、142 项评估测试及 Ruff 通过。[HTTP 接入](docs/guides/server.md)
- Shopping 跨任务复验 **6/6** 个购买步骤有效。原交付、重提约束、约束加实时价格评分的 PS 均 **35.56%**，逐步全平。归档 Advanced **35.56%**、Long Context **46.11%**、MAGE **26.39%**，归档来自各自原生会话。组合提醒改变一处成交并少走 3 个动作。继续验证更早的兼容约束和已确认成交交付，保留现行 Advanced 和正式留出。[原生回执](benchmarks/action-formation.md#购物详情返回后的约束提醒)
- `e8ee11be` 将 Shopping 环境重置、工具执行及完整交互分段写入回执与延迟报告。24 的 361 项 SDK／HTTP、142 项评估测试及 Ruff 通过，已核对旧 36 步回执的缺失字段仍为未知。[评估说明](benchmarks/README.md#memoryarena-使用同一辅助模型)
- 24 的 ALFWorld 固定工具前缀验证 **8/8** 场景有效。重提原任务和同时重提当前工具结果均 **6/8**，原交付续跑 **5/8**，归档 Advanced 全程 **6/8**，归档原生 SkillNudge + streamICL 全程 **4/8**。唯一分歧场景换序重复两次均复现。[原生回执](benchmarks/action-formation.md#固定前缀后交付当前约束与工具结果)
- `9b2e24f0` 提供工具状态与未完成约束的同请求 SDK／HTTP 接入示例。24 核验身份隔离、步骤变更、预算、撤回及无落库，含搜索与回读之间的并发更新。361 项 SDK／HTTP、142 项评估测试及 Ruff 通过。[运行示例](examples/execution_checkpoint.py) · [HTTP 接入](docs/guides/server.md)
- 24 七局新公开开发配对中，补历史原话和加历史标注均 **6/7**，原交付及归档 Advanced 各 **5/7**，原生 SkillNudge + streamICL **6/7**。标注两臂逐局同分，首动作 **7/7** 相同。[原生回执](benchmarks/action-formation.md#给历史观察加出处标注)
- `6062ef0c` 细分历史观察的组装原因，`0ae346a5` 让 HTTP 评估回执保存实际组装判断和阶段耗时。24 的 SDK 与真实 HTTP **12/12** 次补证及判断一致，真实评估适配器 **2/2** 次预算边界归档一致。361 项 SDK／HTTP、142 项评估测试及 Ruff 通过。[HTTP 接入](docs/guides/server.md#使用-http-通道运行-omni-原生评估)
- `4f22f10a` 和 `0a73a1e7` 允许宿主声明本轮缺口和独立观察区间。24 的 ALFWorld 扩测 **20/20** 对有效，补观察 **16/20**、原交付与仅裁减各 **11/20**、同题归档 Advanced **12/20**、原生 SkillNudge + streamICL **19/20**。相对原交付 **6 胜、13 平、1 负**，对竞品 **0 胜、17 平、3 负**。配置继续由宿主选择。[原生与跨任务回执](benchmarks/action-formation.md#在首轮补入当前所需的观察证据)
- 同一组装器的 Shopping 固定前缀原生对照 **2/2** 个购买步骤有效，原交付和补证 PS 均 **42.50%**。组 133 的成交改变，评分持平。本轮只覆盖已有证据缺口的步骤，未评估整组 SR。[逐步回执](benchmarks/action-formation.md#shopping-固定购买前缀复跑)

- 24 完成已核验反馈技能的跨场景 ALFWorld 原生对照，**6/6** 个共同有效场景。原交付 **5/6**，仅裁减 **4/6**，裁减加技能 **5/6**，同题归档 SkillNudge + streamICL **6/6**。技能补回裁减造成的一局失分，与原交付逐局同分。三臂共同失败时，组装候选中有 **24** 条历史位置观察，原交付仅纳入 **1** 条。下一轮优先验证以当时尚未完成的前提选取此类原话，保留独立留出。[原生回执与历史位置核验](benchmarks/action-formation.md#跨场景验证反馈形成的技能)

- `868ccb1f` 为可选的执行反馈处理器接通实际使用的记忆、真实结果、引文和复核。在 24 复算两次 ALFWorld 原生重放与两次受控 SQLite 操作，摘要策略 **0/4** 条，最终版 **2/4** 条技能，通过引用、重启及撤回复核，两条失败提案均弃答。**360** 项 SDK／HTTP、**142** 项评估测试通过。[形成回执](benchmarks/action-formation.md#用实际应用的记忆和结果形成经验) · [接入说明](docs/guides/formation.md#从执行反馈形成技能)

- `c4a149dc` 统一 SDK 和 HTTP 的执行反馈环境字段。宿主提交的 `environment_id` 随 `execution.succeeded` 到达整理器，可用于识别已应用反馈的运行环境。旧版在 24 复现了 SDK 丢字段及 HTTP 拒绝请求，新版 **359** 项 SDK／HTTP、**142** 项评估测试及改动文件 Ruff 通过。ALFWorld 的实例编号对照完成 **4/4** 原生配对，两臂各 **3/4**，归档同题原生 SkillNudge + streamICL **4/4**。全序列的 **80** 个首次动作分歧中，只有 **1** 个在去掉编号后仍是同一动作模板。暂不采用别名，后续按当时可见的条件和已确认的状态变化验证经验价值。正式留出继续封存。[原生对照](benchmarks/action-formation.md#历史动作的实例编号与示例内别名) · [反馈接入](docs/guides/evolution.md#记录执行反馈)

- `58e05561` 修复外部来源临时不可用时向量消费游标跳过证据的问题。24 用真实 Conan、SQLite 和回环 HTTP 在两份公开开发归档上复现，来源恢复后可召回的既有事实由 **0/2→2/2**，均与无故障运行的交付一致，重启后仍可召回。**359** 项 SDK／HTTP、**142** 项评估测试及 Ruff 通过。本轮验证证据恢复，未重新作答。[故障回放与重试契约](benchmarks/advanced.md#来源恢复后重试向量索引)

- `258109c3` 让语境精排可只给短候选补入缺失的查询词。24 的公开开发配对中，PersonaMem-v2 门控 **2/8**、正文 **2/8**、无条件邻句 **3/8**，归档原生 MemOS OSS **4/8**。LongMemEval-S 三个重答臂逐题同分，均 **5/8**，门控在强对照的共同有效集为 **4/7** 对原生 MemOS OSS **6/7**。门控减少邻句扩写，但两项均无相对正文的答题增益。SDK 与真实 HTTP **3/3** 对逐项一致，Advanced 保持默认、正式留出继续封存。[原生评分及回执](benchmarks/advanced.md#短消息缺少查询线索时才补邻句精排)

- `592f6d54` 让持久化 SQLite 的默认正文 BM25 复用已写入的精确来源版本分词。24 的 **8** 份公开开发历史、**23/23** 次查询中，候选分数、顺序与 SDK 交付一致。无白名单时词法 P95 分别为 PersonaMem-v2 **29.31→22.96**、ALFWorld **285.56→205.90**、InfBench **88.72→48.12**、Shopping **12.99→7.20 毫秒**。默认 Advanced 的真实回环 HTTP **11/11** 对返回一致，**358** 项 SDK／HTTP、**142** 项评估测试通过。改动只计本地召回时延，正式原生答题及盲测沿用原有安排。[跨任务验证](benchmarks/advanced.md#复用已持久化的原文分词)

- 历史动作与观察成组交付的公开开发对照已完成。ALFWorld 逐个核实 **24/24** 条首条补证的实际执行动作，其中 **2** 条与原提议不同。连续 12 局原生同题实验的两臂均 **9/12**，同题原生 SkillNudge + streamICL **12/12**。Shopping **13/13** 个固定状态中，当前页面控件字面匹配由 **10/13** 降到 **6/13**，购买 PS／SR 未重测。直接附带历史动作保留为实验回执。Advanced 继续使用现有配置。优先验证当前状态下仍成立的历史事实和实际适用条件。[原生逐局及证据核验](benchmarks/action-formation.md#验证历史执行动作与观察一同交付) · [跨任务回放](benchmarks/sota-reference.md#shopping-按当前页面补交历史原话)

- `83635d2c` 修复按观察补证中最高分摘录超出预算时未检查后续摘录的问题。Shopping 六组 36 步冻结回放可补入原话 **11→14** 步，同一 42 个页面状态可补入数 **24→38**。旧、新版分别对确定发生变化的 **11/11、6/6** 个固定状态重新请求原生动作，当前页控件字面匹配均逐题持平（旧版两臂各 **10/11**，新版各 **5/6**）。Shopping 原生 PS 和 SR 沿用原有成绩。24 的 **358** 项 SDK／HTTP、**142** 项评估测试和真实 HTTP **12/12** 对一致通过。ALFWorld 冻结回放仍有 **95/120** 局可补证，其中一局提前触发。Advanced 保持选配。[跨任务回放、动作诊断与回执](benchmarks/sota-reference.md#shopping-按当前页面补交历史原话)

- FactCon 多跳两个已接触的公开开发历史各 **100/100** 对已复算。混合召回加带引文的关系路径，32K **30→35/100**，64K **27→26/100**、**3 胜、93 平、4 负**。64K 参考字面覆盖 **43→47/100**，同轮 BM25 基础线 **2/100**。64K 同证据路径由末尾前置为 **26→25/100**。当前官方 Advanced 保持默认，后续独立验证隔离已使用的历史及其派生题。[交付、原生得分与复算入口](benchmarks/evidence-chain.md#从混合召回追加带引文的关系路径)

- 同预算窗口词法消融已复判。PersonaMem-v2 **56/56** 对有效，Advanced **29/56**、整条词法 **27/56**、短窗口和仅补入后段各 **26/56**、同题归档原生 MemOS OSS **32/56**。短窗口较整条多覆盖四条完整标注原话。LoCoMo 三份公开历史 **12/12** 对有效，Advanced 和同一短窗口各 **12/12**、归档原生 MemOS OSS **10/12**。短窗口继续留作研究对照，后续验证相同原话在不同上下文位置的决策影响。最终留出继续封存。[跨任务消融与复跑](benchmarks/advanced.md#对比整条原文与局部词法窗口)

- 可选 `verify_timeline` 已接入 SDK 后台复核，允许看到预算内未引用的工具返回，并区分原提议和实际执行。24 的 **40/40** 项 ALFWorld 形成配对中，引用复核与时间线复核分别发布 **17/40、16/40** 条，三项决定变化未改变任一首轮入模。加入原提议后模型仍放行一条与实际提议不符的提醒。DBBench 两条公开轨迹上的四个受控语义例子两种复核均判对。时间线作为显式选项提供，官方默认和正式留出沿用原安排。[SDK 复核实验](benchmarks/action-formation.md#用动作时间线复核经验)

- 比较从多份成功轨迹形成经验与加入失败轨迹。在 ALFWorld **6/6** 个原生配对中，两种经验各 **5/6**，完整历史 **4/6**，同题归档 SkillNudge + streamICL **5/6**。DBBench **4/4** 对有效，完整历史、两种经验及同题原生竞品均 **3/4**。两种经验在两个任务上逐题同分。语义复查发现逐字引用仍可能伴随错误事实或因果表述，且复查本身需要原历史目标。继续验证形成可信度与适用性，Advanced 采用既有默认。[对照、证据审核和原生复判](benchmarks/action-formation.md#比较多份成功经验和带失败观测的经验)

- FactCon 262K 多跳公开开发历史 **100/100** 对有效。候选只从已核验的完整路径中选择，答对 **21/100**，末端续查 **18/100**，**10 胜、83 平、7 负**。同题原生 agentmemory **2/100**。100 道题中 **40** 道实际改变交付。分阶段估算的查路与选路等待 P95 **14.45 秒**，复验仅覆盖同一份已接触历史。Advanced 继续沿用当前默认。[完整配对与选路核验](benchmarks/evidence-chain.md#只从已核验的完整路径中选择)

- FactCon 的回退时选路在 262K 已接触历史上用原生回执做事后重组，**18/100→27/100**，**10 胜、89 平、1 负**。另在 64K 公开历史冻结 **10/10** 对，保留三道原路径，七道回退题中实际改变三道的交付，两臂各 **1/10**。有限迁移复验未复现答题收益，保持 Advanced 默认。[保护已有路径的消融](benchmarks/evidence-chain.md#只从已核验的完整路径中选择)

- FactCon 262K 多跳同一份公开开发历史完成 **100/100** 题的事实可达性复核。只由题面实体开始，四跳内可达含参考文字的节点 **70/100**，原策略回退的请求中为 **45/68**，末端续查后仍答错的请求中为 **52/82**。**84** 题触及至少一项搜索上限，结果用于定位有界关系选择的候选空间。正式留出未接触。[事实图回放与原生路线核对](benchmarks/evidence-chain.md#从题面实体检查事实末端的可达性)

- FactCon 262K 多跳完整公开开发历史 **100/100** 对有效。原结构化路径及回退 **14/100**，末端续查 **18/100**，加回同题紧凑原文后分别为 **4/100、5/100**。同题归档原文与原生 agentmemory 各 **2/100**。续查选中路径的 **32** 题中，加原文使参考文字覆盖 **17→24/32**，原生答对 **15→2/32**。同输入把输出上限放宽至 128 Token，续查 **16/32**，续查加原文仍 **2/32**，并有 **25/32** 次实际达到新上限。保留路径独立交付作为选配，正式分数沿用 10 Token。[完整同题复算](benchmarks/evidence-chain.md#固定事实路径后加回普通召回原文)

- PersonaMem-v2 在两份已接触的公开开发历史上完成 **56/56** 对原生复判。原交付 **29/56**、逐字引文排序 **30/56**、检索描述排序 **29/56**、归档原生 MemOS OSS **32/56**。逐字引文相对原交付 **4 胜、49 平、3 负**，相对竞品 **5 胜、44 平、7 负**。完整标注原话由 **87/158** 变为逐字引文 **92/158**、检索描述 **89/158**。两种策略作为开发对照，最终留出保持封存。[原生判分、交付和形成复核](benchmarks/advanced.md#用离线引文与检索线索重排原话)

- 相邻发言联合排名的扩大原生复验已结算。PersonaMem-v2 **109/109** 对有效，候选和原交付均 **54/109**，**5 胜、99 平、5 负**，归档原生 MemOS OSS **59/109**。LongMemEval-S **30/30** 对有效，两臂逐题同分，均 **25/30**，与同题归档 MemOS OSS 共同有效的 **29** 题均为 **24/29**。对全部 10 道 Persona 判分翻转题拆分选材和顺序，候选选材恢复原顺序挽回 2 道退化，同时减少 2 道原收益。Advanced 继续沿用默认装配。[扩大配对、覆盖与回执](benchmarks/advanced.md#完整公开前缀的相邻发言联合排名复验)

- `ee656053` 提供入模前的相邻发言联合排名。公开冻结回放逐字重现 PersonaMem-v2 **109/109**、LongMemEval-S **30/30** 份原交付。联合排名后，PersonaMem-v2 完整标注原话 **171→184/298**，LongMemEval-S **47/55** 持平。PersonaMem-v2 按历史冻结的 **12/12** 个原生配对中，候选 **4/12**、原交付 **3/12**、归档原生 MemOS OSS **3/12**。LongMemEval-S **6/6** 对有效，原交付与候选均 **6/6**，同题归档原生 MemOS OSS **5/6**。固定候选的 SDK 组装 P95 **3.73／11.83 毫秒**，实跑 SDK 与 HTTP 回环逐项一致。该插件继续选配。[消融与可复算回执](benchmarks/advanced.md#入模前按双方名次比较相邻发言)

- Shopping 三轮各复判 **6/6** 组、**36/36** 步。原 Advanced PS **36.94%**、同期长上下文 **37.37%**。选材后裁剪 **38.61% 对 43.67%**，选材前裁剪 **39.63% 对 44.26%**，差分别为 **−0.43、−5.06、−4.63 个百分点**，各臂 SR 均 **0/6**。提前裁剪相对选材后裁剪的历史差值 **+1.02 个百分点**，裁剪继续选配。[三轮原生复判](benchmarks/sota-reference.md#shopping-六组原生对照完整结算)

- PersonaMem-v2 四份已接触公开历史的原话角色消融 **9/9** 题四臂共同有效，仅移除 **0/9**，补用户原话 **3/9**，补助手原话 **3/9**，双方都补 **4/9**。相同 36 个 Qwen 原生请求重复一轮，逐题判分全部一致。同题归档原生 MemOS OSS **9/9**，题目选自已知独负，仅用于归因。13 道已知漏交题中，7 道至少有一对相邻原话两端均未入模。从已交付原话扩展相邻位置仅可触达 **12/31** 条漏交原话。[角色消融及精确位置复算](benchmarks/advanced.md#区分漏交的用户原话与助手回应)

- `fd3a67f8` 提供预算分配前的逐字段落投影。Shopping 的 **36/36** 份公开请求重现原交付，提前投影相对选材后投影改变 **21/36**，新增 **100** 次来源交付、少交付 **1** 次。同一份真实 SQLite 请求的 SDK／HTTP 各由 **10** 条增至 **15** 条，区间和正文逐项一致。PersonaMem-v2 **6** 份、LongMemEval-S **30** 份冻结候选在两种投影时机下均相同。24 通过 **356** 项 SDK／HTTP 和 **141** 项评估测试。[接入](docs/guides/retrieval.md#省略当前输入已有的完整段落) · [回放和运行](benchmarks/sota-reference.md#在预算分配前裁剪重复段落)

- ALFWorld 抽样复核已按原生逐局回执重算。原观察技能组合在完整 20 局为 **15/20**，同期 SkillNudge + streamICL 为 **18/20**。五局重排消融在排除竞品全部三个独胜局后抽样，余下 16 局归档双方逐局同分，均为 **14/16**。重跑两种重排均 **4/5**。经验候选另按完整公开序列、原顺序和全部分歧局验证，**120/120** 对有效，确认示例 **83/120**、同期原 Advanced **76/120**、同题归档原生竞品 **92/120**。原召回 P95 **2.80 秒**，冻结回放新增示例选择 P95 **116.59 毫秒**，完整候选在线召回待测。盲测继续封存。[抽样与逐局复算](benchmarks/action-formation.md#区分重排窗口与入模预算) · [完整序列](benchmarks/action-formation.md#在完整公开序列实测确认示例的适用性)

- ALFWorld 对上轮全部 **11/11** 个结果翻转局做原生动作干预。固定原 Advanced 记忆，更换首次分歧处的实际合法动作后，原动作 **3/11**、候选动作 **5/11**，**4 胜、5 平、2 负**。两处原退化均复现，**10/11** 个分歧涉及不同目的地。结果用于归因，后续适用性验证以独立冻结的完整公开序列或新开发场景执行。[原生分岔复判](benchmarks/action-formation.md#固定记忆后替换首次分歧动作)

- ALFWorld 完整公开序列的第二次独立原生重放已完成，**120/120** 对、**351** 条新执行轨迹、**4,989** 个动作。完整历史 **73/120**、状态匹配与任务线索各 **74/120**、旧版归档 Advanced **70/120**、原生 SkillNudge + streamICL **102/120**。两种提示相对原生竞品各 **1 胜、90 平、29 负**，差 **−23.33 个百分点**。状态匹配与任务线索实际交付 **25** 与 **10** 次，各有一场新增胜局未交付提示。正式留出继续封存。[状态与返回线索对照](benchmarks/action-formation.md#区分状态匹配与返回提供的任务线索)

- ALFWorld 补一条旧观察的原生三臂 **6/6** 对有效，补原话 **3/6**、原交付与仅裁减各 **1/6**、归档 Advanced **2/6**、原生 SkillNudge + streamICL **5/6**。补原话相对仅裁减 **2 胜、4 平、0 负**，仍落后原生竞品 **33.33 个百分点**。旧已入模证据仅调序的另一批 **8/8** 对逐局持平。[三臂与原生复判](benchmarks/action-formation.md#当前工具观察与未入模的历史返回)

- `21c0d692` 将按观察补证接入可选 `observation.compose`。24 SDK／真实 HTTP **12/12** 对一致。冻结 ALFWorld **120** 局中可补证 **95** 局，DBBench **20** 局中 **0** 局改变。正式 SDK 的六局原生小样为补证 **5/6**、原交付 **3/6**、同期归档原生竞品 **6/6**。随后的扩测 **24/24** 对有效，补证和原交付同为 **13/24**，**2 胜、20 平、2 负**，旧版归档 Advanced **14/24**、原生 SkillNudge + streamICL **21/24**，距强对照 **−33.33 个百分点**。冻结候选上的 SDK 组装 P95 **18.70 毫秒**。两场新增胜局使用同一历史摘录，下一步优先用独立来源和同等初态检验补证适用性。Advanced 保持选配，正式留出继续封存。[接入、真实回放和两轮原生评估](benchmarks/action-formation.md#将本轮观察补证接入-sdk-和-http)

- `query_overlap.compose` 投影当前请求中逐字重复的完整段落。24 已回放 **36/36** 个公开 Shopping 请求，30 份改变入模，正文 **1,242,198→868,253** 字符。PersonaMem-v2 **6/6** 和 LongMemEval-S **30/30** 份请求逐项一致。真实 SDK 和 HTTP 在组 60 的同一归档入口均返回相同的 10 条证据，新旧各自逐字复现冻结正文。六个固定决策的 Qwen 重答核验 **24/24** 次回包，整组结算见上。[组装配置与原生验证](benchmarks/sota-reference.md#省略-shopping-历史里已重复的请求段落)

- Shopping 同环境 MAGE 的 **6/6** 组原生执行均完成，**36/36** 步共同评分。冻结 Advanced PS **36.94%**、原生 MAGE **22.50%**，差 **+14.44 个百分点**，**21 胜、10 平、5 负**，双方 SR **0/6**。三轮 SDK 有 **91** 次未达满分的购买，商品标识都见于当局工具返回，历史入模正文里逐字匹配为 **0/91**。正式留出继续封存。[共同评分与工具观察回读](benchmarks/sota-reference.md#shopping-六组原生对照完整结算)

- 24 已结算完整工具交互复序的公开开发扩大轮。ALFWorld **120/120** 对有效，原交付 **74/120**、复序 **75/120**、原生 SkillNudge + streamICL **92/120**。DBBench **20/20** 对有效，本轮原交付和复序均 **16/20**，原生竞品 **15/20**。DBBench 的新一轮原交付有一题由旧回执的错变对。固定检索候选的真实回环验证中，**140/140** 次 HTTP 证据与 SDK 一致，SDK P95 分别 **14.20→20.26 毫秒**、**23.24→33.14 毫秒**。`interaction_order.compose` 维持选配。正式留出未使用。[原生复判、旧回执与回环耗时](benchmarks/action-formation.md#只归拢已完整入选的工具交互)

- `fba0c631` 补齐已记录的动作前置观察。24 从 20 条历史经验回读的动作证据组 **84→107**，普通观察 **86→86**。原始请求中新增的前置观察已作为原文存在。真实归档技能的 SDK／HTTP 回放逐项一致，交付 **9** 条确认返回，含 **1** 条前置观察。353 项 SDK／HTTP、139 项评估测试及 Ruff 通过。原交付的全量回放已经核对，任务分数沿用各自的原生证据。[回读和原件](benchmarks/action-formation.md#补齐经验形成用过的前置观察)

- `b27f7693` 支持精确覆盖请求在同一 SDK／HTTP 实例跳过可选的整篇重排，沿用片段精排。24 的 FactCon **5/5** 与 EventQA **4/4** 次精确交付逐字复现对应原生入模，宽路径与 HTTP 均逐项一致。每题模型重排 **2→1**，召回 P95 **553→430 毫秒**、**4.29→2.84 秒**。`969c907e` 已启用在显式覆盖示例，保持官方 Advanced 默认。[接入与跨任务回放](benchmarks/advanced.md#宿主声明精确覆盖时只做片段精排)

- InfBench 冻结公开开发 **5/5** 共同有效。已发布树摘要 F1 **27.28%**，官方 Advanced **9.78%**，原生 BM25 **12.05%**。四份空库新形成、一份精确匹配归档。128K 全原文探针在共同有效的 **3/3** 份上为 **16.39%**，同题树摘要 **14.47%**。树摘要继续用于宿主已选定可信文档范围的请求。最强外部同环境对照和独立留出待验证。[原生结算与冻结题单](benchmarks/advanced.md#宿主声明精确覆盖时只做片段精排)

- `710a0b07` 支持宿主在 SDK／HTTP 最终交付时复核摘要发布代际。24 用 InfBench、LoCoMo 和 LongMemEval-S 的 **21/21** 份公开历史逐字复现稳定摘要，全数拒绝迟到的代际变更。新增 InfBench 历史覆盖 **58** 个精确源版本，实际 **31,822** 字符入模逐字复现，启用复核的 SDK 召回 **8.66 毫秒**，后台形成 **467.66 秒**。回环 HTTP 证据逐项一致。353 项 SDK／HTTP 测试、139 项评估测试及 Ruff 通过。[接入和回放](benchmarks/advanced.md#已发布摘要的文档代际复核)

- 当前 Advanced 同一 **48,000 字符、160 条**的实际装配 `39fe85bd8e40` 已在 24 发布冻结清单，DBBench 独立复判 **5/5** 对，Advanced **3/5**、SkillNudge + streamICL **5/5**，召回 P95 **478 毫秒**，4 次向量查询均在截止前完成。FactCon 32K 独立复判 **5/5** 对，Advanced **1/5**、原生 agentmemory **4/5**，召回 P95 **699 毫秒**。四次答错均触及原生 10 Token 上限，三次在实际入模中已有参考字面，同题既有精排与复序配置 **5/5**，相对官方 Advanced **4 胜、1 平**，高于同题原生竞品 **1** 题，4 次答题截断均消失。InfBench 摘要原生配对已结算，见本节。[当前官方配置的原生小样](benchmarks/advanced.md#当前官方配置的同预算原生小样)

- 保留原文并补成功示例的 DBBench 小样独立复判 **5/5**，两种 SDK 配置均 **4/5**，同环境两轮原生竞品均 **5/5**。核对两个任务三份原生档案，**33/33** 次示例入模同时交付完整同版本父轨迹，动作、执行确认、目标和结果均可在父轨迹回读。ALFWorld 同源替换在线复判 **20/20** 对，两臂逐局同分，均 **11/20**，同期原生竞品两轮均 **14/20**；保留原文的两种装配均 **2/5**，同期竞品均 **3/5**。选配保留，后续优先验证确实新增条件或状态的经验。[原生小样与血缘核对](benchmarks/action-formation.md#保留原文时补入同源成功示例)

- `d8004516` 将在线向量编码 **4 秒**等待上限纳入模型版 Advanced。24 的 ALFWorld 有一次 **301.81 秒**召回，其中 Conan 查询编码 **300.74 秒**。新版在 12 条真实向量及重排的正常查询保持交付逐字一致。注入挂起编码后，SDK **4.06 秒**、真实回环 HTTP **4.11 秒**返回同一批授权证据，**353** 项测试及 Ruff 通过。历史原生结果保留各自配置。[现场长尾与新版验证](benchmarks/advanced.md#将查询编码等待上限纳入-advanced)

- `7340597d` 提供 `action.example.keep_sources`，有剩余字符和条数预算时，把紧凑成功示例与同源原文一起交付。24 逐字复现 **24/24** 次旧替换，其中 DBBench **8/15**、ALFWorld **2/9** 可以带入示例同时保留全部已选原文。DBBench 旧替换在线 **13/20**，同期同装配不替换 **15/20**，原生 SkillNudge + streamICL 两轮各 **15/20**。不晋升替换策略，保留原文的两项五局在线对照已接入原生评测和独立复判。[在线对照与受控回放](benchmarks/action-formation.md#保留原文时补入同源成功示例)

- `33e57637` 将已登记外部来源的首次回读也合批。24 的 SDK 与真实回环 HTTP 两路各 **10/10** 对交付一致，每次提供方调用 **13→2**。受控外部延迟下 SDK 召回 P95 **207.28→29.80 毫秒**，HTTP **177.56→37.61 毫秒**。新回归确认跨空间批中撤回的原文不会进入重排。**353** 项 SDK／HTTP、**139** 项评估测试与 Ruff 通过。[在线回读实测](benchmarks/advanced.md#批量读取外部来源的首次正文)

- `b74ba577` 将 DBBench 已实际提交、已返回原调用的 SQL 执行回执接入同一 SDK，原生回放逐项重验。24 的同源替换小样 **5/5** 对有效，确认示例候选 **4/5**、原生 SkillNudge + streamICL **5/5**。SQLite 可核验 **5** 条轨迹、**4** 份成功示例、**15** 条候选臂执行回执和 **4** 次示例入模。20 题参考臂已复判 **20/20**，Advanced **14/20**、原生竞品 **15/20**。固定历史的同源替换 **16/20**，原交付 **14/20**，**2 胜、18 平、0 负**，高于同题原生竞品 **1** 题。两道翻转的历史示例均来自不同表。同一序列的仅移除对照复判 **20/20**，得 **15/20**，高于原交付 **1** 题，低于同源替换 **1** 题。默认和最终盲测保持原样。[DBBench 复验](benchmarks/action-formation.md#将确认执行的同源示例迁移到-dbbench)

- `5e29f942` 提供正式 SDK 的同源替换 TOML。24 已启动 DBBench 与 ALFWorld 各 **20** 个公开连续任务的在线双臂，两臂共用示例形成、检索、模型和预算，唯一配置差异是召回使用的组装器。题序先于结果冻结，包含各前缀的全部场景。原生执行和独立复判分开进行。[在线配对](benchmarks/action-formation.md#在线比较同源替换)

- ALFWorld 确认示例消融 **120/120** 对有效。原 Advanced **76/120**，候选 **83/120**，**9 胜、109 平、2 负**，提高 **5.83 个百分点**。原生 SkillNudge + streamICL **92/120**，候选仍落后 **7.50 个百分点**。独立输入核对 **999** 次确认动作，额外示例查找和选择 P95 **116.59 毫秒**。单独移除首步检查后，7 个变化局均复判同分，继续验证同源替换在其他任务的效果。候选保持选配，盲测继续封存。[原生复验](benchmarks/action-formation.md#在完整公开序列实测确认示例的适用性)

- `957709d4` 按有效空间和连接批量复核已登记的外部来源。24 的 SDK 和真实回环 HTTP 分别 **10/10** 次交付相同证据，每次提供方调用 **24→13**，SDK P95 **301.05→168.48 毫秒**，HTTP P95 **404.11→178.97 毫秒**。固定受控源端等待，保留单项拒绝、版本及最终撤回复核。**352** 项 SDK／HTTP、**138** 项评估测试及 Ruff 检查通过。[接入](docs/guides/storage-sources.md#让来源留在原系统) · [实测](benchmarks/advanced.md#按空间和连接批量复核外部来源)

- `28ce179b` 让 ALFWorld 回放单独报告绑定能力、实际形成和证据层。冻结 120 局 Advanced 只交付原始来源，120 次画像处理发布 **0** 条，执行记忆未启用。用确认回执向 SDK 回放形成 **74** 个成功示例，**119/120** 个时点可回读先前示例。过滤失败历史的固定状态复验 **120/120** 对有效，整局原生小样完整历史 **5/8**、只保留成功 **4/8**、归档强对照 **6/8**，维持完整历史。成组交付使完整操作对 **245→1,251**，固定状态的合法动作 **117→115/120**，维持选配。下一轮先按与输赢无关的完整公开序列或新开发场景冻结题单，再测已确认经验的适用性，报告全体胜平负、退化和在线召回 P95。盲测继续封存。[早期状态与成组证据](benchmarks/action-formation.md#在完整公开序列固定早期决策)

- `221ef75d` 以内置 SQLite 主体索引加速事实续查。32 道公开题各复放两次，**64/64** 对交付一致，冻结规划下 SDK 召回 P95 **363→124 毫秒**。另一份 FactCon 64K 公开开发历史原生复验 **10/10** 对有效，两臂均 **1/10**，续查保持选配。ALFWorld 原序列 **120/120** 对完成独立复判，冻结 Advanced **74/120**、原生 SkillNudge + streamICL **92/120**，差 **−15.00 个百分点**，召回 P95 **2.80 秒**。24 局竞品独胜有 **23** 局在前四步首次分歧，且首次分歧有 **23/24** 局 Advanced 提议的动作合法。优先在相同早期可见状态下比较历史证据选择对路线的实际影响。盲测继续封存。[事实回放与迁移](benchmarks/evidence-chain.md#按主体定位持久化事实) · [ALFWorld 完整原生复验](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- `a8ff2f08` 为正式 SDK 和 HTTP 增加可选的事实末端续查。24 在同一份 FactCon 262K 公开开发历史的 **32/32** 个已交付路径样本中，追加无歧义关系后原生答题 **11/32→15/32**，**4 胜、28 平、0 负**。同题原生 agentmemory **0/32**。SDK 逐字重建两侧交付，以宿主索引补查并保留原计划调用数。官方 Advanced 保持当前配置，继续验证候选在独立历史的收益和在线读时延。ALFWorld **100/120** 对独立复核，冻结 Advanced **62/100**、同期原生 SkillNudge + streamICL **79/100**，差 **−17.00 个百分点**，召回 P95 **2.65 秒**。原生序列继续运行，正式留出封存。[事实续查](benchmarks/evidence-chain.md#从已交付的事实末端补充授权关系) · [ALFWorld 主对照](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- `cda084ee` 让事实路径在暂存回读失效时继续普通召回。24 的旧版回归丢掉了备用证据，修正后 SDK 与真实回环 HTTP 均仅返回仍有权访问的备用证据。FactCon 多跳公开开发题固定 **19** 条已交付路径，原遍历、末端前置和只读末端均 **11/19**，逐题判分一致，同题原生 agentmemory **0/19**。**13** 条仅交付一跳的路径均答错，优先验证规划能否找到后续关系。Advanced 默认沿用当前装配。ALFWorld **77/120** 对均有效，冻结 Advanced **47/77**、同期原生 SkillNudge + streamICL **58/77**，差 **−14.29 个百分点**，召回 P95 **2.36 秒**。原序继续运行，最终留出封存。[事实路径复验](benchmarks/evidence-chain.md#固定事实路径后移动末端事实) · [ALFWorld 主对照](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- `c26ad4d` 为片段交叉编码精排加可选等待上限。24 的真实 alime 正常路径与 SDK／HTTP 结果一致，**12/12** 次受控截止逐项保留原授权证据，回环 P95 **96.88→38.95 毫秒**。FactCon、EventQA、InfBench 的 **45/45** 题双证据选路反序复验中，**26/45** 道在互换呈现顺序后更换送答证据。强制宽证据给出新增引文使 InfBench F1 **7.60%→4.78%**。保留宿主显式覆盖契约，保持 Advanced 默认。ALFWorld 主对照复核至 **60/120** 对，Advanced **39/60**、SkillNudge + streamICL **44/60**，差 **−8.33 个百分点**，召回 P95 **2.17 秒**，正式留出封存。[选路归因](benchmarks/advanced.md#同时比较两份实际证据) · [精排截止](benchmarks/advanced.md#紧凑复序仅移除主模型重排) · [ALFWorld 主对照](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- `3ddc427` 按原助手消息的调用数识别并行批次。24 的 **40/40** 份归档提炼请求逐字一致，**350** 项 SDK／HTTP、**138** 项评估测试及 Ruff 通过。ALFWorld 主复验独立核对 **47/120** 对，冻结 Advanced **36/47**、原生 SkillNudge + streamICL **37/47**，差 **−2.13 个百分点**，召回 P95 **2.19 秒**。固定七个决策时点重答，完整历史和成功历史各复现 **14/14** 次原动作，仅失败历史 **10/14**、无历史 **8/14**。后续完整轨迹 **13/13** 对有效，完整历史和仅成功历史均 **10/13**，归档原生竞品 **11/13**。保持默认，最终留出封存。[前置观察](benchmarks/action-formation.md#以前置观察记录中的完整调用批次判定并行) · [历史证据消融](benchmarks/action-formation.md#在同一决策时点分开验证成功和失败历史) · [主对照](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- 在统一 Advanced 当前公开序列中，原生复判 **7/7** 个非空历史请求。全程保留历史 **5/7**，首次工具返回后撤下 **3/7**，同题归档 Advanced 和 SkillNudge + streamICL 各 **5/7**。两局退化均在相同首个动作及返回后发生。沿用全程交付。若继续试验裁剪，先按可见状态识别未完成目标及必要证据，最终留出保持封存。[历史记忆保留时长](benchmarks/action-formation.md#首次工具返回后撤下历史记忆)

- `2aa8756` 将已确认的工具返回版本约束覆盖到观察补查。24 的真实回环 HTTP 与 SDK 逐项一致，普通返回只可直接回读，缺少调用依据时停止补查。两条公开开发轨迹回放的 **80/80** 个补查引用一致，新增模型调用为零。原 120 局复验独立核对 **18/120** 对，冻结 Advanced `87d349d` **13/18**，原生 SkillNudge + streamICL **12/18**，差 **+5.56 个百分点**，与旧版相同前缀得分一致，Advanced 召回 P95 **2.19 秒**。正式留出保持封存。[形成与补查验证](benchmarks/action-formation.md#按工具返回版本核验经验依据) · [原生配对](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- `bc3b7cf` 让观察型经验的提炼和复核按宿主确认的具体工具返回版本取证。两项混合返回回归在旧版失败、修复后通过。24 重放 **40/40** 份完整回执的归档提炼输入，逐字一致，新增生成调用为 **0**。另用冻结 Advanced `87d349d` 重跑曾落后原生 SkillNudge + streamICL **26.67 个百分点**的 120 局公开序列，初次独立复核 **8/120**，双方均 **6/8**，召回 P95 **2.13 秒**。继续完整复验并观察后段，正式留出保持封存。[回执版本校验](benchmarks/action-formation.md#按工具返回版本核验经验依据) · [原生序列复验](benchmarks/sota-reference.md#当前版复验同一条-120-局公开序列)

- `959aba3d` 让区间组装识别带标题的逐字经历，按来源选择器校验后计算覆盖。PersonaMem-v2 同一预算下，经历与完整原文同时交付 **33→2** 次，完整标注原话保持 **5** 次；原生 **6/6** 对有效，两种区间组装均 **3/6**，同题归档原生 MemOS OSS **4/6**。LongMemEval-S **30/30** 和 LoCoMo **5/5** 的交付逐字一致。沿用 Advanced 默认装配，正式留出未使用。[区间、计费和复算](benchmarks/advanced.md#按精确引文区间延后已覆盖的经历)

- `9cc1656` 增加可选滚动调度，使用限制判定在同一并发上限内按完成批次补位。24 冻结两份 PersonaMem-v2 开发历史原生复验 **6/6** 对，逐波与滚动均 **2/6**，同题原生 MemOS OSS **4/6**。**27** 个批次输入一致，真实模型有 **4** 个响应不同，**2** 题最终上下文变化但判分一致。召回 P95 **9.56→7.76 秒**，真实回环 HTTP 用相同裁决核验 **6/6** 对交付一致。保持选配，正式留出未使用。[判定阶段与回执](benchmarks/advanced.md#在同一并发上限内滚动执行使用限制判定)

- `3ea2271` 增加可选的历史请求经历形成，保留当时的目标、约束与逐字出处。24 在两份公开开发历史中复验 **6/6** 对，原 Advanced **2/6**、只加入相同使用限制 **2/6**、增加历史请求经历 **3/6**、同题原生 MemOS OSS **4/6**。唯一翻转题移除实际入模的新增经历后仍 **3/3** 次答对。当前证据只支持继续检验选材变化，插件保持选配。正式留出未使用。[SDK 接入](docs/guides/formation.md#保存历史请求的适用条件) · [同限制配对与复算](benchmarks/advanced.md#形成带明确条件的历史请求)

- PersonaMem-v2 在 24 固定证据正文、顺序与发言人，仅比较普通角色标签及显式区分用户确认、助手建议的提示。**26/26** 对有效，两种呈现和归档 Advanced 均 **15/26**，同题归档原生 MemOS OSS **17/26**。两份统一清单历史的 **29/29** 条画像事实均有用户原话出处，两道竞品独胜题维持原判。维持现行呈现，下一步量化用户明确约束的形成与实际入模缺口。正式留出未使用。[出处与原生复判](benchmarks/advanced.md#固定证据后验证发言人归属提示)

- PersonaMem-v2 在 24 固定六份公开开发历史的证据内容、顺序和字符数，仅按来源会话和序号标出摘录边界。**26/26** 对有效，原呈现 **12/26**、边界候选 **11/26**、同题归档原生 MemOS OSS **17/26**。唯一退化题用同一输入复判 **3/3** 次仍退化。沿用现有呈现，接下来优先区分用户实际约束与历史助手建议对作答的影响。正式留出未使用。[精确来源与原生答题复核](benchmarks/advanced.md#固定证据后按真实回合标出摘录边界)

- `fbff74a` 为事实路径提供短时计划复用选项。24 在 FactCon 同一公开开发历史的 21 道超时题比较冷请求和已成功规划的重复请求，**21/21** 对有效。复用 **5/21** 次，最终上下文 **21/21** 逐字复现无故障交付，原生复算由 **2/21→5/21**（**3 胜、18 平、0 负**），同题归档原生 agentmemory **1/21**。真实 HTTP 验证复用会读取更正后的版本，白名单变更及到期均隔离。默认关闭，先核对线上同范围重复请求的覆盖与模型故障分布，正式留出未使用。[故障回放与原生复算](benchmarks/evidence-chain.md#临时超时后重新核验近期计划)

- `04d789b` 让事实规划遇到短暂传输故障时回退到普通召回，模型补查以已核验候选继续组装。24 在同一份 FactCon 公开开发历史验证 **21** 次超时及 **1** 次 503 均恢复交付，**22/22** 次与普通召回逐项一致，401 继续按鉴权失败上报。21 道超时题的原生复算有效分母 **21/21**，无故障原归档 **5/21**、降级路径 **2/21**。下一步验证降级时可低成本保留哪些已核验证据，正式留出未使用。[故障回放、判分和复算](benchmarks/evidence-chain.md#规划传输失败后继续交付证据)

- `b0ef07e` 支持先以授权、当前且允许模型使用的首跳规划。24 的 FactCon 多跳首次 **99/100** 对有效，两臂均 **13/99**。独立补齐一次传输超时后两臂均 **14/100**、同题原生 agentmemory **2/100**。同 99 道首次成功召回的 P95 **2.060→2.010 秒**。PersonaMem-v2 **26/26** 对有效，先按目录或先按首跳均 **11/26**，同题 MemOS OSS **15/26**。继续选配，优先解决规划传输出错时的普通召回降级。[跨任务对照和复算](benchmarks/evidence-chain.md#先核验证据再规划首跳)

- `f37c7b0` 区分同一事实路径的重复出处和互相分歧的路径。24 的 **100** 道 FactCon 多跳公开题回放中路由和出处逐题一致，两臂均选中 **32/100** 条结构化路径。隔离库重复断言复验中，完整原路径交付 **0/12→12/12**，原生新答 **0/12→7/12**，**12/12** 个配对有效。真实 HTTP 核对当前值、历史时点、白名单和冲突回退。继续选配，正式留出未使用。[原始历史与重复断言复验](benchmarks/evidence-chain.md#多个出处支持同一事实路径)

- 24 固定原文、引用、区间和顺序，仅比较原有编号标题与段落呈现。FactCon 多跳 **20/20** 对有效，两种呈现及原生 agentmemory 均 **0/20**。EventQA **20/20** 对有效，原格式 **18/20**、段落 **17/20**、原生 BM25 **16/20**。原格式的同题新答逐题复现归档判分。保持现有呈现，将多跳优化重心放回可追溯的当前事实与成组证据。[实际入模和原生复算](benchmarks/evidence-chain.md#固定原文摘录仅移除外层编号标题)

- `8bcd1a6` 允许重排器同时读取关联路径内的原句。24 的 FactCon 多跳 **19/20** 对有效，单句、整路径和原生 agentmemory 均 **0/19**。三题路径核查中两臂都交付 **5/7** 条原句，两题已交付先前路径的全部原句仍答错。EventQA **5/5** 对有效，两臂均 **5/5**，同题原生 BM25 **4/5**。继续选配，下一轮优先核验有完整关系证据时的作答和上下文呈现。最终留出未使用。[配对、源码和复算](benchmarks/advanced.md#精排器同时读取同一路径的原句)

- `aba4e6d` 提供经逐字核验的原文补查。24 的 FactCon 多跳 262K **19/20** 个共同有效配对中，自由补查、原文补查和原生 agentmemory 均 **0/19**。参考字面覆盖由首轮全部有效题降至组装前的 **6/20** 和 **4/19**。EventQA 的 **20/20** 对中，自由补查 **18/20**、原文补查 **19/20**、原生 BM25 **16/20**，唯一改对的题未触发原文补查。继续选配，优先核对精确原文区间筛选和关联证据能否一同交付。最终留出未使用。[跨任务消融与回执](benchmarks/advanced.md#从已展示的证据原话补查)

- `74a2149` 将窄观察限制到宿主提供的精确环境。24 对八条历史提醒做 **24** 次 SDK 召回，并经真实 HTTP 验证缺少环境及跨环境均拦截，匹配环境可读并随源撤回。先前受影响的两局独立复判 **2/2** 对有效，环境过滤 **2/2**、不限制环境 **1/2**、同题归档原生 SkillNudge + streamICL **2/2**。Advanced 默认保持现有装配。同环境提醒对多轮决策的收益尚待扩大验证。[SDK、HTTP 和原生回执](benchmarks/action-formation.md#按当前环境交付历史观察)

- `398df05` 支持将未通过严格复核的失败提醒收窄为经逐字核对的动作返回。24 在完整公开失败子集复核 **10/10** 条，严格复核 **1/10**，收窄模式发布 **9/10**。四十局中仅两局改变实际交付，原生复判 **2/2** 对有效，严格 **2/2**、恢复窄提醒 **1/2**、同题归档原生 SkillNudge + streamICL **2/2**。保持默认，后续把环境或状态匹配与原文真实性分开验证。[形成、入模和原生回执](benchmarks/action-formation.md#复核失败后只保留原始观察)

- `380ed8f`、`d7b8933` 为观察型经验加入可选后台复核，逐次校验引用观察和父轨迹。24 在两条公开序列复核 **40/40** 条提议，保留技能 **16/30**、失败提醒 **1/10**。实际变化的五局原生复判 **5/5**，原交付 **2/5**、候选 **3/5**、同题归档原生 SkillNudge + streamICL **4/5**。首轮单局改善在第二批未复现。继续选配，优先复验失败提醒误拒及条件置信度的使用。**347** 项 SDK／HTTP、**138** 项评估测试通过。[形成与两批原生复判](benchmarks/action-formation.md#后台复核经验所引用的观察)

- 24 的 ALFWorld 完整公开开发序列包含上次选样排除的全部分歧局。这轮复判 **20/20** 对，原交付和关闭原始轨迹直接入模均 **15/20**，**1 胜、18 平、1 负**，同题归档原生 SkillNudge + streamICL 为 **18/20**。技能及提醒入模增加，任务成功数持平。保持默认，下一项检查不同来源所支持的经验适用条件，正式留出继续封存。[完整序列、耗时及样本复核](benchmarks/action-formation.md#完整公开序列的原始轨迹交付消融)

- `7b58b69` 支持可信宿主配置摘要写法，写法变更会生成独立摘要版本。24 在 PersonaMem-v2 四份公开开发历史上复验 **4/4** 对，完整回复、短原文、后台短摘要及两臂补入相同的八条用户原话均 **2/4**，同题归档 Advanced **2/4**、原生 MemOS OSS **1/4**。后台短摘要的请求和正文 **4/4** 逐份复现；来源更正后均即时失效。保持默认，下一轮优先比较有明确状态变化或经验适用条件的证据交付。最终留出继续封存。[原生对照与复算](benchmarks/advanced.md#单条长回复的短表示与原话补位)

- `bfe85bc` 支持宿主发布多套有序证据组，有效主组优先，失效时可直接交付通过同一授权和预算审核的备选。24 在四份公开历史更正副本中 **40/40** 次保留有效分段，P95 **202.89→16.43 毫秒**。InfBench 同预算追加全局摘要 **4/4** 个配对有效，组合 **38.21%**、同轮精简分段 **30.01%**、上一轮完整分段 **44.08%**。当前继续采用完整分段对照，组合按宿主选择，最终留出继续封存。[原生对照与备选组复算](benchmarks/advanced.md#同预算交付概要与分段)

- `14fc54e` 支持只给官方 Advanced 注入后台摘要模型，本地词法召回照常运行。24 已复现旧版需要同时传入在线模型和 embedding，修正后 **345** 项 SDK／HTTP、**138** 项评估测试及 Ruff 通过。[接入方式](docs/guides/evolution.md#从-advanced-装配后台摘要)

- InfBench 从已发布分段生成全局摘要的公开开发实验 **4/4** 对有效。全局摘要 F1 **39.58%**、同轮已发布分段 **44.08%**、同题归档 Advanced **10.52%**、BM25 **10.40%**。全局摘要 **2 胜、2 负**、入模字符中位数 **47,398→7,205**、输出触顶 **1/4→3/4**。四份均保留完整原文版本链和更正语义。保留显式选配和现有默认，正式留出继续封存。[形成、发布及原生配对](benchmarks/advanced.md#从已发布分段生成全局摘要)

- `fd2179a` 使同一份输入的并行摘要形成复用先发布的精确版本。24 从两个 SQLite 连接复现场景，修正后只产生一次摘要发布，重开可保留正文和两个精确原文出处，更正后旧摘要失效。**344** 项 SDK／HTTP、**138** 项评估测试通过。InfBench 固定九份答案重复原生精确率 **18/18** 次，命中数稳定，分母有变化，树摘要相对全原文的方向保持。树摘要继续按宿主选择启用。[并行形成验证](benchmarks/advanced.md#通过官方-advanced-装配后台树摘要) · [同题复判](benchmarks/advanced.md#同-qwen-的-infbench-全原文对照)

- 同 Qwen InfBench 全原文对照扩大到 **128K** 探针预算。新增 **4/4** 对有效，两轮共 **7/7** 对，树摘要新作答 F1 **29.94%**、同轮全原文 **36.64%**、同题归档 Advanced **9.78%**、BM25 **10.62%**。树摘要较全原文 **1 胜、2 平、4 负**，原生输出触顶 **5/7 对 0/7**。已有两批公开结果均为开发诊断，正式留出继续封存。[题单、同环境对照和复算](benchmarks/advanced.md#同-qwen-的-infbench-全原文对照)

- `b3eb6d5` 统一 SDK 与 HTTP 的覆盖取值校验，24 的 **343** 项 SDK／HTTP 及 **138** 项评估测试通过。同环境 InfBench 公开开发对照 **3/3** 对有效，树摘要重答 F1 **16.51%**、Qwen 全原文 **22.84%**、同题归档 Advanced **4.83%**、原生 BM25 **12.44%**。三份树摘要请求逐字复现归档，答复全部变化。沿用已发布摘要选配和 Advanced 当前默认。96K 探针覆盖 **3/15** 份，正式留出继续封存。[同题对照和复算](benchmarks/advanced.md#同-qwen-的-infbench-全原文对照)

- `567fd49` 为独立 HTTP 服务开放同空间有序摘要形成，后台调用复用已配置的 SDK 摘要插件。24 从一份已有 InfBench 公开历史的数据库副本通过 HTTP 得到相同 6 条摘要，引用覆盖全部 20 个原始版本，入模正文与原归档逐字一致，缓存路径无新模型请求。333 项 SDK／HTTP 测试通过。[后台摘要端点](docs/guides/server.md#通过-http-在后台生成摘要)

- 同份公开历史的空库 HTTP 路径核验 **14/14** 次 Qwen 后台形成响应，8 条交付覆盖全部 20 个原文版本。一次并行证据回读在后台请求完成前独立返回。新原生摘要 F1 **61.61%**，同题历史 Advanced **8.51%**、BM25 **13.22%**，仅 **1/1** 份历史。[空库和原生判分](benchmarks/advanced.md#树形摘要的有序交付与普通召回)

- 紧凑复序配置与 32K 逐项采用相同 SDK 装配，在 FactCon 单跳 262K 的 **100/100** 个公开开发配对中取得 **92/100**，原生 agentmemory **69/100**，冻结官方 Advanced **18/100**，旧会话选配 **93/100**。候选对原生对照 **28 胜、67 平、5 负**，召回 P95 **2.38／1.62 秒**。主重排 P95 **1.19 秒**。选配的多跳原生迁移和仅移除主重排的消融已在 24 启动。[跨长度冻结复验](benchmarks/advanced.md#紧凑复序跨长度的原生复验)

- 同装配的 262K 多跳公开开发复验 **20/20** 对有效。紧凑复序 **1/20**、新跑原生 agentmemory **0/20**、冻结 Advanced **0/20**、原生 BM25 **1/20**。对原生 agentmemory 高 **5 个百分点**，**1 胜、19 平、0 负**，召回 P95 **1.94 对 1.03 秒**。新轮独立复核 18,332 次原生写入向量收件、20 次查询收件和 40 个原生判分。紧凑复序新旧两轮逐题入模和回复一致。[多跳执行与回执](benchmarks/advanced.md#同装配的-262k-多跳复验)

- 紧凑复序选配只移除主模型重排，在三项公开开发任务共 **220/220** 对通过复核。32K **95→95/100**，262K **92→93/100**，EventQA **18→18/20**；召回 P95 分别 **0.83→0.51、2.38→1.17、4.98→2.34 秒**。已更新 SDK 紧凑复序配置示例，通用 Advanced 继续使用现有装配。[单项装配消融](benchmarks/advanced.md#紧凑复序仅移除主模型重排)

- `66447a7` 为关联片段精排增加可选的上游原句保留，24 的 334 项 SDK／HTTP 测试及两项共 **40/40** 个开发配对通过独立复核。相对原双重排紧凑复序，EventQA **18→18/20**，官方 Advanced **15/20**、原生 BM25 **16/20**；FactCon 多跳 262K **1→1/20**，官方 Advanced **0/20**、原生 BM25 **1/20**。召回 P95 分别 **4.98→4.70 秒** 和 **1.98→2.00 秒**。多跳最终入模区间改变 **17/20**，参考文字覆盖仍 **5/20**，后续组装未丢失已选区间。保留为选配。[实现与独立复核](benchmarks/advanced.md#关联片段精排保留上游原句)

- 24 核对多跳 262K 的四道已追踪题，40 次原生判分复核通过。同一原生 10 Token 设置下，原上下文 **1/4**、只追加缺少的关系和版本 **0/4**、仅保留各跳的新旧版本 **1/4**、仅各跳最新版本 **3/4**。按最新编号追出的第四条路径与官方参考不符，原生判分仍保留。96 Token 对照未改变最新版本臂的回答。该组由人工标定关系，下一步优先验证从文本形成稳定键、定位完整当前路径；Advanced 和正式得分继续沿用冻结配置。[现行关系控制复验](benchmarks/evidence-chain.md#对比补入关系与只交付现行关系)

- `76f59a9` 让自由谓词提取按被描述的实体形成具名属性。24 两版同用 42 条正文并各形成 **42** 条可回切事实，作者陈述的两个版本现可按同一作品键读取。SQLite 重开验证当前与历史值、**4/4** 条路径及 **8** 份原生回答回执；四个越权和四个缺末跳请求均为空。后台形成 **21.10→21.29 秒**，直接类型化查询 **1.67–3.61 毫秒**，无新增在线模型调用。宿主给定路径的小样为 **3/4**，原生完整历史中的自动选路仍待验证。329 项 SDK／HTTP 测试通过、5 跳过。[实际形成和路径复核](benchmarks/evidence-chain.md#按被描述实体形成具名属性)

- `17e79b0` 接入可选 `fact.question`。4 道公开原始问题的自动路径及最终入模 **4/4** 逐字复现手工对照，复核 8 份原生答案，仍为 **3/4**；模型弃权及记录缺失时的普通召回 **2/2** 与直接调用一致。在线规划 **0.52–0.94 秒**、路径读取 **4.91–7.90 毫秒**。330 项 SDK／HTTP 测试通过、5 跳过。已启动同一公开 262K 历史全部 18,332 条来源的后台形成，准备验证完整历史中的自动定位。[自动查询与全历史运行](benchmarks/evidence-chain.md#从原始问题自动规划事实路径)

- `69afb1d` 将限时的唯一事实路径接到普通 SDK 与 HTTP 召回，可回退既有插件。24 的真实 HTTP 与 SDK **4/4** 份正文、版本和出处一致，四次新原生答题独立复算为 **3/4**。召回 P95 为 SDK **0.733 秒**、HTTP **0.741 秒**；2 秒受控超时下，HTTP 在 **2.035 秒**返回与直接普通召回一致的证据。空白名单无模型调用；336 项 SDK／HTTP 测试全部通过。继续用全历史批次验证自动定位，Advanced 默认保持现装配。[正常召回与 HTTP 复核](benchmarks/evidence-chain.md#正常召回交付限时事实路径)

- `bd7669b` 在自由谓词形成时核验原话后归并宿主声明的同义关系。24 对全历史已提交前缀做只读回放，9 个主体的当前值 **4→9/9**、历史值 **5→9/9**；冻结别名后重放后续两个新主体，两项均 **1→2/2**。两臂提取输入和已归档的提案一致，无新模型调用；337 项 SDK／HTTP 测试全部通过。完整历史已排队的 20 题仍使用原配置，原生答题效果另行验证。[版本回放与接入](benchmarks/evidence-chain.md#同义关系键的版本回放)

- 24 冻结 PersonaMem-v2 四份公开开发历史 **26/26** 对。用现有 Qwen 重排器把提名证据前移，保持原版本、正文和预算，**23/26** 份入模改变。原序重答及归档 Advanced **11/26**，前置 **9/26**，原生 MemOS OSS **15/26**。候选相对原序 **1 胜、22 平、3 负**，新增重排成功请求 P95 **2.20 秒**，一次超时经原题补跑恢复。继续使用现有顺序。[原生重答与独立复核](benchmarks/advanced.md#保留完整交付时优先呈现模型选出的证据)

- PersonaMem-v2 的同预算引文消融完整复算 **26/26** 对。15 题补交 20 个精确来源版本的 22 段原话，原交付、仅去掉已有原话支撑的事实副本、去重后补交三臂均 **11/26**，原生 MemOS OSS **15/26**。独立重建 78 份真实输入并复判。切换到 EventQA 的另一完整公开历史形成及原生配对，原生资料与题单已锁定。[逐题原话与消融](benchmarks/evidence-chain.md#同预算用去重余量补交精确原话)

- 查询词近邻组装在 LoCoMo **118/120** 和 LongMemEval-S **120/120** 道已接触开发题上复现原交付。LongMemEval-S 补交 **14** 条原可从派生证据读到的原话，两项逐题原话可读覆盖不变。各 **4/4** 个原生配对，LoCoMo **2→3/4**，与归档 Advanced 持平，LongMemEval-S **3→3/4**，保持现有默认。[证据组装消融](benchmarks/advanced.md#按原文中的查询词近邻重选证据)

- FactCon 多跳 262K 新空库原生 agentmemory 对照复验 **100/100** 对有效，首跳约束候选 **12/100** 对原生 **2/100**，**12 胜、86 平、2 负**。原生完成 **18,332** 个写入向量和 **100** 个查询向量，独立复核双方 **200** 个实际答题及判分。同一已接触公开历史，统一 Advanced 泛化尚待验证。[原生复验与回执](benchmarks/evidence-chain.md#新空库复验原生-agentmemory)

- FactCon 冻结失败回放中 **30/68** 道已有唯一可核验前缀，27 道有多个后续。受约束的续查恢复两条完整路径，另一组追加 41 条次原话，两组各 **6/6** 原生配对均 **0→0/6**。保留为诊断，下一轮跨任务用独立的 EventQA 原始历史核对形成、关系方向和入模证据。[前缀续查与原话补交](benchmarks/evidence-chain.md#已核验路径前缀的续查与补交)

- EventQA 另一完整公开历史的 **99** 个分块形成 **1,957** 条逐字可证的事实。**4/4** 对有效，普通规划和带首跳约束的规划都回退到原交付，候选、归档紧凑复序、Advanced 和原生 BM25 均为 **3/4**。下一轮检查带原文出处的事件序列及其在线交付。[跨任务配对](benchmarks/evidence-chain.md#eventqa-完整历史的原生配对)

- `ae57021` 修正事实形成和树摘要的长来源切窗。24 重放 EventQA 五份历史共 **671** 个原始分块，带首字母人名被切断的次数 **6→0**，原文可逐字重建且预算不变。335 项 SDK／HTTP 测试通过，6 项跳过。[窗口检查和回执](benchmarks/evidence-chain.md#长文切窗保留带首字母的人名)

- 固定实际证据后补交原文顺序坐标，在 EventQA **20/20** 有效对中 **18→19/20**，同网关重跑原上下文仍为 **18/20**，原生 BM25 **16/20**。FactCon 单跳 32K **20/20** 有效对中 **19→17/20**，同题原生 agentmemory **17/20**。新增标签使候选在两类任务表现不同，现有 Advanced 默认继续沿用，保留来源位置供宿主需要时使用。[跨任务回执](benchmarks/evidence-chain.md#原文顺序坐标的跨任务消融)

- `b27f9b0` 支持宿主在默认紧凑摘录的同一 SDK 或 HTTP 实例中显式选宽证据。两项各 **4/4** 原生对有效，InfBench F1 在紧凑／宽证据为 **5.39%／9.90%**，EventQA 为 **4/4／3/4**。已验证鉴权、撤回和同实例切换。默认沿用现配置，扩大验证仍使用运行时可见的业务覆盖需求。[真实配对与接入](benchmarks/advanced.md#同一实例显式切换宽证据与紧凑摘录)

- 同实例证据覆盖扩测在 24 完成 **40/40** 对。InfBench 紧凑／宽证据 F1 为 **3.41%／6.80%**，同题归档 Advanced **7.45%**、BM25 **6.77%**。EventQA 为 **18/20／15/20**，同题归档 Advanced **15/20**、BM25 **16/20**。宽证据召回 P95 分别为 **3.653 秒、3.500 秒**，紧凑为 **4.724 秒、5.687 秒**。继续由宿主选择覆盖范围，保持当前默认。最强外部竞品和独立留出待验证。[冻结公开开发配对](benchmarks/advanced.md#扩到冻结的完整开发题单)

- 同题回执交集 **15/20** 份 InfBench 开发历史，后台树形摘要 F1 **35.90%**，宽证据 **9.06%**、紧凑摘录 **3.93%**、归档 Advanced **8.93%**、BM25 **9.03%**。树形摘要对四臂均 13 胜、2 平。已形成节点回读及渲染 P95 **13.95 毫秒**，后台形成 P95 **1,196.65 秒**。优先验证文档范围明确时的后台摘要接入及在线定位，默认晋升仍需跨任务与留出。[同题回执对齐](benchmarks/advanced.md#对齐已形成的树形摘要与在线覆盖实验)

- `9e33ede` 将宿主已经发布的文档摘要接入普通 SDK／HTTP 召回。24 复现 InfBench、LoCoMo 和 LongMemEval-S 的 **21/21** 份归档入模，正常召回 P95 分别为 **15.96、49.14、37.59 毫秒**。目录缺项、预算不足、超时和陈旧版本回退原召回，并发更正期间旧摘要零交付。341 项 SDK／HTTP 测试通过。下一轮重点验证真实业务文档定位的质量及写入后的目录新鲜度。[SDK／HTTP 回放与验收](benchmarks/advanced.md#普通召回读取宿主已发布的完整摘要)

- `4ebf416` 使明确要求精确取证的请求直接使用原召回，宿主指定的完整摘要继续服务宽覆盖请求。SDK 与真实 HTTP 共用请求字段，24 的旧路由回归、**343** 项 SDK／HTTP、**138** 项评估测试通过。同一模型版可选装配逐字复现 **16/16** 份 EventQA 精确入模、**16/16** 份 EventQA 有序宽证据及 **15/15** 份 InfBench 已发布树形摘要。InfBench 当前召回 P95 **11.13 毫秒**且零在线模型调用；EventQA 精确路径 P95 **5.02 秒**。沿用已复核的公开归档判分，正式留出继续封存。[同实例组合与测试回执](benchmarks/advanced.md#同一实例保留宽摘要与精确取证)

- 多文档定位诊断在 24 两轮复现 **21/21** 道公开题。InfBench 15 道仅有 3 种归一化问题，均指向不同的目标文档；按摘要选第一项 **0/15**，按原文 **1/15**，加分差及独有词后仍各错选 **11、3** 次。LoCoMo 和 LongMemEval-S 各 3 题的摘要首位均 **2/3**。继续以宿主可见的文档范围读取已发布摘要；召回默认不按通用问题自动选择摘要文档。[定位对照](benchmarks/advanced.md#只给问题文本时的文档定位)

- `06f40bd` 在一个存储快照内确认当前来源版本并读取正文。24 的 **336/336** 对保持入模逐字一致，21 份公开开发上下文的点查 **7,192→3,596**；InfBench、LoCoMo 和 LongMemEval-S 的正常召回 P95 分别为 **12.11→11.44、30.98→26.30、33.84→24.52 毫秒**。LoCoMo 小样端到端 P99 由 **34.55** 增至 **115.63 毫秒**，来源校验阶段尾延迟下降。341 项 SDK／HTTP 测试通过。[具体查询和延迟回执](benchmarks/advanced.md#当前来源正文与版本头在同一快照回读)

- `9b131c2` 让有序概览按请求的精确引用直接查语义库。14,400 份来源、67 条许可引用下候选和区间一致，SQLite 概览 P95 **139.48→10.43 毫秒**。两个小型真实历史交付一致，341 项 SDK／HTTP 测试通过。[限定引用和时延](benchmarks/advanced.md#限定引用时收窄有序概览)

- 当前用户或项目可作为宿主绑定的事实主体，SDK／HTTP 仍逐跳核验范围和来源。PersonaMem-v2 四份公开开发历史 **26/26** 对，首跳补规划和原带事实流程均 **11/26**，归档 Advanced **11/26**、原生 MemOS OSS **15/26**。24 次补规划全部回退、2 次超时，实际交付逐字一致；新增召回 P95 **3.00 秒**。这次跨任务迁移未见收益，保持 Advanced 默认。[授权主体与迁移验证](benchmarks/evidence-chain.md#可信业务主体迁移到-personamem-v2)

- 授权首跳补规划完成同一公开 FactCon 多跳全历史的 **100/100** 题权威复算。原路径 **8/100**，首跳约束 **12/100**，**5 胜、94 平、1 负**，完整路径 **12→32** 条。归档最强原生对照 agentmemory **2/99**，同样分母候选 **12/99**。额外在线规划 P95 **0.98 秒**。SDK／HTTP 已可选装配，340 项测试通过，按现有规则等待跨任务复验后再决定默认配置。[首跳约束原生配对](benchmarks/evidence-chain.md#使用已核验首跳补一次规划)

- FactCon 多跳 262K 的隔离副本已验证切分修复。在已形成前缀中，216 条事实补入、12 条旧事实撤回。20/20 个原生开发配对由 **1/20→2/20**，**1 胜、19 平、0 负**，同题原生 agentmemory **0/20**。只改变一题的入模证据。全历史同计划复算 **20/20** 对有效，**2→3/20**，同题原生 agentmemory **0/20**。公开题全量原生复算 **100/100** 对有效，切分修复 **7→8/100**，**1 胜、99 平、0 负**，归档长来源片段配置 **2/100**，同题归档原生 agentmemory **2/99**、候选 **8/99**，新空库竞品独立运行。主要未覆盖为 **33** 题未出计划和 **55** 题未读出完整路径。原生快照恢复现在显式等待索引完成并校验当前有效事实数，24 的真实冷启动小样与 134 项评估契约通过。[原生回执与可复跑目录](benchmarks/evidence-chain.md#在同一历史上复验切分修复)

- `5a76fac` 让读取器按已声明的同义谓词比较旧库中的现行及历史版本。24 在 **165** 组此前未用于选择别名的主体与谓词上，现行值 **75→165/165**、历史值 **90→165/165**，完整两跳路径 **53→120/120**。 `77616d6` 保留编号引文中的姓名首字母，24 条独立取样来源的事实覆盖 **0→23/24**，其中完整姓名 **0→21/24**，普通对照 **10/12** 持平。339 项 SDK／HTTP 测试通过。对完整历史中编号边界改变的 **359** 条单独补形成，**348/359** 条形成事实、**298/359** 条保留完整姓名。原冻结 20 题保持独立。[读取和形成验收](benchmarks/evidence-chain.md#已持久化谓词的只读归并)

- `faf0b55` 将请求级动态来源搜索和持久候选检索并行。24 的 30 次受控配对中，交付的精确版本、正文、顺序及评分均一致，端到端召回 P95 **197.52→122.38 毫秒**。限缩白名单时外部提供方无请求，临时命中未入库。333 项 SDK／HTTP 测试通过。[并行召回复核](benchmarks/advanced.md#并行查询动态来源和持久索引)

- PersonaMem-v2 使用与 ALFWorld、LongMemEval-S 相同的 `83aa9be` Advanced 清单。两份公开历史 **6/6** 对有效，Advanced **2/6**，原生 MemOS OSS **4/6**，**0 胜、4 平、2 负**，两侧召回 P95 **1.80／2.27 秒**。两份历史均不在原暴露清单，并与后续 106 份可定位回执核对，按新公开开发样本报告。封存历史未派发。独负题中另从竞品上下文核对了 **5/5** 个可定位的相关词组，均已入模。优先以相同证据比较语义表示和交付。[统一清单与原生复核](benchmarks/sota-reference.md#当前统一冻结版的连续行动与长历史配对) · [形成与摘要消融](benchmarks/advanced.md#冻结-persona-原话的形成出处)

- `6182183` 批量独立笔记形成支持按发言拆分恢复，24 的 **338** 项 SDK／HTTP 测试通过，两份公开历史 **5** 次真实截断均完成恢复。固定原话的短记忆消融三臂均 **2/6**，原生 MemOS OSS **4/6**，共 7 次短记忆入模。两道竞品独胜题的五个已定位词组仅一项形成对应笔记，且未入模。保持当前 Advanced，下一轮把普通笔记的出处覆盖和交付损失分开测量。[原生复算](benchmarks/advanced.md#在同一组原话后交付独立短记忆)

- FactCon 单跳 32K 紧凑复序在 24 结算 **100/100** 个共同有效配对，选配 **95/100**、冻结官方 Advanced **38/100**、原生 agentmemory **83/100**。召回 P95 **0.83／0.56／1.15 秒**。公开开发题全部来自一份已接触历史。结合 EventQA 增益和 InfBench 退化，继续保留为选配。[三方核验和范围](benchmarks/advanced.md#长候选评分的有界分窗)

- `fb1d4cd` 优化长候选的窗口评分准备。24 在 20 份公开历史及 2,358 个边界输入上逐条核对评分器窗口与顺序；归档输入的本地准备和打分替身合计中位数 **0.0516→0.0129 毫秒**。332 项 SDK／HTTP 测试通过。[窗口复核](benchmarks/advanced.md#长候选评分的有界分窗)

- `40170a2` 让限定引用的词法召回直接查精确当前头。LoCoMo 和 LongMemEval-S 六个归档请求的选材、顺序和正文一致。24 的 14,400 份合成当前头、64 条许可名单上，本地词法 P95 **75.43→12.42 毫秒**，30 次配对评分和顺序一致。扩大到 28,800 份当前头后，P95 **143.75→18.26 毫秒**，30 组交付一致。332 项 SDK／HTTP、137 项评估测试通过。同一组摘要调整顺序的原生重答，LoCoMo 原文顺序及相关度顺序均为 **2/3**，LongMemEval-S 为 **1/3 对 0/3**。相关度排序继续由宿主按需选择。InfBench 标准 SDK **20/20** 份历史均完成同环境原生复验，官方 Advanced F1 **7.45%**、紧凑复序 **3.09%**，候选 **3 胜、7 平、10 负**。两轮 BM25 为 **6.77%** 和 **6.33%**。摘要保留现有 Advanced，紧凑复序继续选配。[前缀复核、排序迁移和限定版本查找](benchmarks/advanced.md#摘要排序跨任务复验与限定版本的词法查找)

- 24 重开 InfBench 15 份公开开发库，有序摘要逐字复原 **15/15** 份交付，来源覆盖 **625/625**，普通本地召回为 **369/625**。三份历史原生重答中，完整摘要 F1 **19.35%**、普通本地召回 **23.18%**，完整摘要 **1 胜、1 平、1 负**，三次都触及原生输出上限。另三份公开开发历史只调整同一组摘要的顺序，原文顺序 F1 **33.44%**、相关度顺序 **37.26%**，**1 胜、2 平**。标准 SDK 摘要配对各 20 题继续。HTTP 现支持有序精确批量回读，实际 3 份归档逐字回建，24 的 331 项 SDK／HTTP 测试通过。[有序交付、覆盖与原生重答](benchmarks/advanced.md#树形摘要的有序交付与普通召回)

- 24 的 30 道公开开发题重新作答并原生复核。EventQA 短证据、完整背景、按缺失词补背景分别为 **13/15、15/15、14/15**。FactCon 单跳 32K 分别为 **13/15、10/15、12/15**。同题归档 Advanced 分别为 **12/15、4/15**，原生 BM25 和 agentmemory 均为 **12/15**。两种背景方案相对短证据仍一升一降。192 个补充窗口均核验精确版本及区间，已在当前标准 SDK 路径启动两项各 20 道的紧凑证据复验，沿用原生 BM25 和新空库 agentmemory。[原生评分及出处核验](benchmarks/advanced.md#在另外-30-道公开开发题上扩测背景窗口)

- 24 的标准 SDK 紧凑复序候选完成 **40/40** 公开开发配对。EventQA 覆盖 5 份历史，候选 **18/20**、官方 BM25 **16/20**，召回 P95 **4.98 秒 / 32.07 毫秒**。FactCon 单跳 32K 覆盖 1 份历史，候选 **19/20**、同轮原生 agentmemory **17/20**，召回 P95 **763.34 / 653.61 毫秒**。两项各 **3 胜、16 平、1 负**，80 个原生判分和 40 份实际交付均独立复核。同一份 48,000 字符、160 条清单的官方 Advanced 已复核 FactCon **8/20**，候选净增 11 题，原生输出触顶 **10→0**。同一官方清单的 EventQA **15/20**，候选 **4 胜、15 平、1 负**，召回 P95 **3.04→4.98 秒**。两项均完成 20 对及原生对照复核。已知摘要回放退化和独立历史效果仍待验证，继续保留现有默认。评估报告现显示装配清单摘要和实测路由分母，24 的 137 项评估测试通过。[标准 SDK 配对](benchmarks/advanced.md#标准-sdk-的紧凑复序配对)

- `792c62b` 修正跨窗口来源换版时前一窗口被重复切分的问题。24 的旧版回归复现多发布事件，修复版和 **330** 项 SDK／HTTP、**136** 项评估测试通过。在两处公开 Persona 历史交界使用同一 Qwen 真实响应配对复算，更新阶段模型请求 **17→10**，两条跨界决定均绑定新版本，三个发布修订和当前版本一致。[独立复核和接入](benchmarks/advanced.md#只更新跨窗口回应)

- 24 独立重放 `63dba2f` 的 ALFWorld **20/20** 对。观察技能和成功示例候选 **15/20**、同期原生 SkillNudge + streamICL **18/20**、同题归档 Advanced **15/20**。候选相对同期竞品 **0 胜、17 平、3 负**，在线召回 P95 **2.03 秒**。形成 15 条技能和 5 条提醒，实际分别在 3 局、2 局交付。固定组装前移除直接行动轨迹，只为两道预算落选的独负题补回一条技能，未测重答收益。继续选配，后续优先验证适用证据的排序和交付。公开连续序列，封存场景未派发。[原生回执与组装复算](benchmarks/action-formation.md#二十局连续序列结算)

- `a7a4289` 让 SDK／HTTP 召回记录交叉编码器实际评分和沿用初排的各层数量。24 的 **342** 项 SDK／HTTP、**138** 项评估测试通过，20 份冻结首轮交付逐字一致。ALFWorld 的一道预算落选题扩大窗口后，技能与提醒完成评分 **0→16**，最终仍零交付，20 局的重排阶段 P95 **1.61→3.12 秒**。去掉模型重排后复评 **5/5** 个原生开发配对，两组均 **4/5**。选样事后排除了原竞品的三个独胜局，这五局仅用于重排消融。下一轮优先冻结完整公开序列或按与结果无关的规则冻结新开发场景，核验前置观察的经验形成与交付。[原生对照、耗时和收件](benchmarks/action-formation.md#区分重排窗口与入模预算)

- `3b4e3d0` 的技能整理可选用已确认且在当前动作前返回的观察。24 重放完整 **20/20** 局旧形成输入，核对 **64** 组精确前置观察，实际模型调用为零。343 项 SDK／HTTP、138 项评估测试及真实 HTTP 撤回复核通过。两套装配已按同一冻结完整 **20 局**启动原生验证，保留原分歧局。完成后对照技能形成、首轮交付、任务成功和在线召回 P95。公开开发轮，正式留出继续封存。[形成、回执和同环境配置](benchmarks/action-formation.md#使用动作前已经确认的观察形成技能)

- `e803867` 在同一形成输入中按步骤复用已经发送的可信返回。完整 **20/20** 局归档保留普通观察的 **134** 组动作后证据，并新增 **99** 条前置链接；先导 **3/3** 份真实 Qwen 响应均通过出处校验。此前普通观察与直接写入前置正文的在线验证已完整复判 **20/20** 局，**14/20 对 12/20**，候选 **1 胜、16 平、3 负**，两次原生强对照均 **18/20**。两套装配各 **184/190** 次技能或提醒候选因字符预算落选，召回 P95 **1.94／2.01 秒**。引用模式已在另一组 20 个未登记任务索引的公开场景单独配对，正式留出继续封存。[完整复判及新冻结题单](benchmarks/action-formation.md#引用已入选的前置观察)

- 24 的前置引用试验已独立复判 **20/20** 个有效配对。普通观察 **15/20**、引用 **14/20**，各自同期原生 SkillNudge + streamICL **16/20**、**17/20**。引用相对普通观察 **0 胜、19 平、1 负**，召回 P95 **2.66／2.02 秒**，局后处理 P95 **5.33／7.89 秒**。继续保留普通观察。[引用模式复判](benchmarks/action-formation.md#引用已入选的前置观察)

- 24 复建旧开发轮 **40/40** 份首轮交付，**22/22** 条符合原预算替换条件的技能均已重排，因同源覆盖延后并在第二轮因字符预算落选。按固定题序独立复判 **5/5** 个三臂配对，原交付 **4/5**、仅删同源轨迹 **5/5**、换入技能 **4/5**，同题归档原生 SkillNudge + streamICL **5/5**。唯一分歧的笔记本电脑任务收到以清洗为前提的历史技能。后续以当前目标和可见状态核验经验适用条件，对去重和技能正文分别复验。正式留出继续封存。[同源替换和原生结果](benchmarks/action-formation.md#在原预算内替换同源重复轨迹)

- 24 在另一条公开开发序列重建 **40/40** 份首轮交付，两套装配都找到相同的 **10/20** 个可替换请求。两轮独立环境复判逐字一致，**10/10** 对有效，原交付 **7/10**、仅删轨迹 **6/10**、换入技能 **7/10**，同题归档 SkillNudge + streamICL **7/10**。冻结条件规则回放 **6/10**。仅删轨迹的收益方向在两次公开开发试验中相反，继续保留 Advanced 组装。核验 **407/408** 次动作模型收件。[题单、条件诊断与原生复验](benchmarks/action-formation.md#在另一条公开序列核验技能适用条件)

- `8b2908e` 让可选完整成功示例把宿主确认的任务结果带入正文，与紧凑示例使用相同的 `task_succeeded` 字段。两套归档各 **10/10** 个可替换请求中的同源示例均保留原请求及有效动作，原正文显式结果均为 **0/10**。24 从 GitLab 检出此提交，**343** 项 SDK／HTTP、**138** 项评估测试通过。正式留出继续封存，新正文的任务效果需单独复验。[覆盖核验和字段契约](benchmarks/action-formation.md#在另一条公开序列核验技能适用条件)

- `d62ef49` 修复 SQLite 和正文分离时重复整理成功示例的幂等性，24 的 **343** 项 SDK／HTTP 和 **138** 项评估测试通过，额外核验持久化旧记录升级一次和来源撤回。ALFWorld 双重原生复判 **10/10** 对，加结果字段和同题删轨迹对照均 **6/10**，逐局持平，归档同题普通观察 SDK 和 SkillNudge + streamICL 各 **7/10**。DBBench 原生复判 **4/4** 对，加字段 **4/4**、删轨迹 **3/4**、同题归档 SkillNudge + streamICL **3/4**，整局 P95 **27.72／9.43 秒**（各四局）。保持可选示例字段契约，Advanced 默认继续沿用现有组装，等待独立历史复验。[持久化修正与结果字段试验](benchmarks/action-formation.md#单独验证成功示例正文的结果字段)

- DBBench 在 24 从另一份公开开发归档逐字重建 **151/151** 份首轮上下文及示例出处。排除上一轮五张表及引用其示例的请求，从 **78** 张合格表冻结 **20** 张各一题。仅为 **60** 条成功示例写入可信结果字段。独立原生复判 **20/20** 对有效，原样交付和增加字段均 **15/20**、逐题持平；14 同题归档 SkillNudge **13/20**，组合 SkillNudge + streamICL **15/20**。四题先导的正向翻转未复现。保持可选正文契约与当前 Advanced，正式留出继续封存。[题单、同题对照和分阶段耗时](benchmarks/action-formation.md#在二十张表复验结果字段)

- `a4f3f99` 让有部分真实执行回执的轨迹只以已确认动作作为新技能出处。实际 Qwen 原响应在完整回执下逐字重现，去掉被引用的一个回执后旧版发布、修正版拒绝。342 项 SDK／HTTP 测试通过。20 局已按修正前冻结版本结算。[回放与启用范围](benchmarks/action-formation.md#部分执行回执时约束技能出处)

- 用当前官方 Advanced `83aa9be` 在 24 冻结一份 **48,000 字符、160 条**配置，展开 ALFWorld 20 局连续原生配对和 LongMemEval-S 10 份历史的原生配对。ALFWorld **20/20** 对已独立复核，Advanced 和 SkillNudge + streamICL 均 **19/20**，**1 胜、18 平、1 负**。Advanced 首轮召回 P95 **2.32 秒**，整局 P95 **46.27 秒**，局后形成及索引 P95 **110.05 秒**。LongMemEval-S 原生配对经三份历史的隔离补跑后 **10/10** 有效，Advanced 和 MemOS OSS 均 **8/10**，**1 胜、8 平、1 负**。两侧在线召回 P95 **2.71／7.79 秒**，20 次原生作答交换已核验。两批均属于公开开发验证，最终留出保持封存。[共同装配、题单边界和回执](benchmarks/sota-reference.md#当前统一冻结版的连续行动与长历史配对)

- Shopping 当前官方 Advanced 冻结轮已复核 **3/3** 组、**18/18** 步。48,000 字符、160 条下，Advanced PS **35.65%**，同轮官方长上下文 **35.56%**，差 **+0.09 个百分点**，按步 **1 胜、16 平、1 负**。以同一官方评分器复评 24 原生 MAGE 的同题执行产物，Advanced **35.65%**、MAGE **16.30%**，差 **+19.35 个百分点**，按步 **13 胜、3 平、2 负**。三方 SR 均 **0/3**。Advanced 召回 P95 **635.37 毫秒**，18/18 份入模上下文已重建。原生 MAGE 产物复用经协议审计，成绩分开登记，最终留出继续封存。[三方原件、设置与范围](benchmarks/sota-reference.md#shopping-当前工具控件与原生评分目录)

- ALFWorld 用同一份 `09842e6` 清单完成三个此前未见于已核对回执的公开开发场景。Advanced **3/3**、原生 SkillNudge + streamICL **1/3**，差 **+66.67 个百分点**，**2 胜、1 平、0 负**。独立复算六局、93 个动作。Advanced 首轮召回 P95 **661.31 毫秒**，但整局交互 P95 **66.31 秒**，竞品 **15.92 秒**。本轮唯一一次生成失败耗时 **60.07 秒**，重试后完成。三局仍未触发竞品的五局反思窗口。两个留出面板均被排除。[统一预算的 ALFWorld 原件](benchmarks/sota-reference.md#同一冻结清单的-alfworld-新场景)

- 同三局 ALFWorld 另做首轮记忆摘除。重建当前 Advanced 的实际入模请求并单独清空记忆插入，保留官方消息及工具。保留记忆 **3/3**、移除记忆 **1/3**，**2 胜、1 平**。有记忆臂三条实际动作轨迹均复现原运行，六条轨迹与 **93** 个动作独立复核。官方对照的 **1/3** 仍归于原生批次，摘除消融单列。[冻结输入和原生消融](benchmarks/action-formation.md#冻结首轮输入后移除历史记忆)

- 使用同一 Advanced 装配和预算，`0f85b3e` 新回执覆盖另三个此前未见于已核对回执的 ALFWorld 公开开发场景。两臂均 **2/3**，逐局持平。两个互不重叠的三局序列合计 Advanced **5/6**、原生 SkillNudge + streamICL **3/6**，**2 胜、4 平**。新三局 Advanced 首轮召回 P95 **606.44 毫秒**，动作请求准入／HTTP／整局 P95 **1.80 毫秒／663.80 毫秒／14.16 秒**，竞品 **1.76 毫秒／597.88 毫秒／12.26 秒**。两序列仍需覆盖反思生效后的更长历史。[逐臂新回执及原生报告](benchmarks/sota-reference.md#同一冻结清单的-alfworld-新场景)

- FactCon 单跳 262K 的统一冻结轮已在 24 结算 **100/100** 个有效配对，独立复算 **200** 个原生判分。Advanced **18/100**、新空库原生 agentmemory **69/100**，相差 **−51.00 个百分点**，**5 胜、39 平、56 负**。参考字面实际入模 **68/100 对 98/100**，原生 10 Token 上限触及 **70/100 对 10/100**，召回 P95 **1.41 对 1.62 秒**。属于同一公开历史复验。同题全量复验中，会话装配 **93/100**，在 **100/100** 个共同有效配对上对官方 Advanced **76 胜、23 平、1 负**，对同题原生 agentmemory **28 胜、68 平、4 负**。[回执及迁移结果](benchmarks/advanced.md#当前冻结版在长历史上的原生复验)

- 同预算用会话装配在 FactCon 多跳 262K 和 EventQA 各测 **5/5** 对。多跳两套 Advanced 和 BM25 均 **0/5**，会话装配的参考字面覆盖由 **4/5 到 1/5**。EventQA 两套均 **2/5**，各自独胜两题，原生 BM25 **4/5**。这次迁移未达到更新默认的证据门槛。[同题确认及范围](benchmarks/advanced.md#当前冻结版在长历史上的原生复验)

- `e792bf4` 为可选模型补查增加每轮规划超时。24 用同一 **48,000 字符、160 条** 配置复判两个任务的 **10/10** 对。FactCon 多跳两套 SDK 和 BM25 均 **0/5**，EventQA 两套 SDK 均 **2/5**、BM25 **4/5**。9 题发生额外检索，10 题入模逐字不变，召回 P95 分别 **1.80→4.55 秒**、**3.07→5.38 秒**。两项首轮已覆盖所有补查涉及的引用及匹配区间。保持默认，下一轮优先检查证据选材和关系证据能否成组交付。[原生评测和阶段核验](benchmarks/advanced.md#限时模型补查的跨任务开发配对)

- `680d275` 允许组装前的原文窗口使用已完成的补查查询。24 的真 HTTP 与 SDK 实际交付同一版本的两个精确区间，空引用名单及越权检查通过。FactCon 多跳 **5/5** 对有效，**4/5** 题改变原文区间且全部保持来源及次序，两臂各 **0/5**，同题 BM25 **0/5**。十次 SDK 作答均在解释思路时触及原生上限。EventQA **5/5** 对有效，两臂各 **2/5**、BM25 **4/5**，**4/5** 题改变区间，两项正误均逐题持平。FactCon 保留原输入、单独提高答题上限的诊断仍为两臂各 **0/5**；正式成绩沿用原生上限。Advanced 默认继续原装配。[实现、复判和复现命令](benchmarks/advanced.md#复用补查查询定位已召回原文)

- `d04619b` 增加跨窗口的明确回应形成。24 从 **186** 个公开开发来源版本的 **23** 个可处理交界配对中新增 **2** 条决定，逐项核对原有 **24** 条记忆及来源一致。Persona 原生 **5/5** 对，同窗口决定、跨窗口决定、同题归档 Advanced、原生 MemOS OSS 均 **2/5**。新增决定五题共 **10** 个候选机会，**1** 次入模、**7** 次因字符预算落选、**2** 次未到组装。固定预算补入的独立诊断 **4/4** 对，两侧均 **1/4**，逐题持平。保留选配。[形成、交付及原生复算](benchmarks/advanced.md#跨形成窗口保存明确回应)

- 24 的请求级执行状态先在 6 个公开场景复核，当前状态、同预算对照、原 Advanced 和原生竞品各 **6/6**，轨迹逐局一致。旧版公开历史中另取 4 个原先失败和 2 个成功场景进行配对，**6/6** 对有效，状态臂 **3/6**、同预算对照及冻结 Advanced **2/6**、原生 SkillNudge + streamICL **4/6**。实际状态首次交付时的动作分叉经固定输入重答复现。SDK 动态注入验证请求隔离、撤权、匿名引用及零落库。保留宿主实验，优先跨任务验证动作回执按需交付，最终留出仍封存。[原生结果及逐步复算](benchmarks/action-formation.md#在每次工具调用后交付当前状态)

- `3ee7c4d` 让远端分离启动使用短 tmux 套接字名称。24 验证原套接字路径为 229／230 字节的运行根仍能启动，并保留退出码 0 和 17。标准入口复跑 LoCoMo 离线召回 **3/3**，**10.57 秒**，复用向量 1,362 个。135 项评估测试和 Ruff 通过。[远端启动说明](benchmarks/README.md#运行一次并查看结果)

- 24 的 ALFWorld 公开开发跨批次复验 **7/7** 对共同有效。使用实际执行参数、使用模型原始提议及同题冻结 Advanced 均 **5/7** 且逐局一致，原生 SkillNudge + streamICL **6/7**。离线独立复算 14 条轨迹和 200 个动作。保留工具回执作为证据依据，继续将示例交付保持选配。官方 20 局中的三个独负场景共 58 次有日志动作均在菜单内，下一轮优先验证当前状态证据对合法动作选择的影响，最终留出继续封存。[冻结输入和原生配对](benchmarks/action-formation.md#跨批次复验实际执行参数)

- `c843058` 让统一入口支持远端 `--detach`，24 已验证 SSH 退出后仍可独立执行并记录成功和异常退出码。实际 LoCoMo 离线验证 **3/3** 条召回、**43.62 秒**，正常生成报告。在线启动凭据通过一次性私有管道交接。24 上 135 项评估测试和入口 Ruff 检查通过。[启动命令及回执路径](benchmarks/README.md#运行一次并查看结果)

- 24 同一 `521dacc` 官方 Advanced 清单在 20 局连续公开 ALFWorld 复验 **20/20** 对有效。Advanced **15/20**，SkillNudge + streamICL **18/20**，差 **−15.00 个百分点**，0 胜、17 平、3 负。竞品从第 5 局后开始反思，15 局实际入模技能、19 局入模示例。Advanced 召回 P95 **2.01 秒**。完成原生独立复核，正式留出仍封存。[连续序列、反思与恢复回执](benchmarks/advanced.md#20-局连续验证与竞品反思)

- `e8ee9ed` 在 ALFWorld 原生宿主把已核验的操作回执交给 SDK 执行记忆。旧开发回执 **1,710** 个动作和 **145** 次环境替换已重新核对。24 真实在线试验 **5/5** 对有效，配有成功示例的候选 **3/5**，SkillNudge + streamICL **4/5**，同题官方 Advanced **3/5**。候选确认 **63** 个操作、形成 **3** 份示例并累计交付 **7** 次。这五局没有环境替换。327 项 SDK／HTTP 和 131 项评估契约通过。[接入、原生评分与证据复核](benchmarks/action-formation.md#在在线评估中使用原生执行回执)

- 24 用 `521dacc` 的 **48,000 字符、160 条**统一清单，在三个新公开 ALFWorld 场景完成 **3/3** 原生配对。Advanced 与原生 SkillNudge + streamICL 各 **3/3**，差 **0 个百分点**，Advanced 首轮召回 P95 **0.79 秒**。六局轨迹独立复核，竞品已用成功示例并尚未触发五局反思。[原生配对及冻结计划](benchmarks/advanced.md#统一清单的-alfworld-新场景配对)

- Persona 紧凑决定区间由 **2,057→382** 字符，另一条 **170** 字符，仍无法直接用余量完整交付。同一尾部来源移除后补入完整决定的诊断有 **3/3** 对有效，移除及补入组各 **3/3**，发布默认继续沿用当前组装。此批三题原本已答对。[精确字面覆盖和配对](benchmarks/advanced.md#固定原生输入的紧凑决定诊断)

- `521dacc` 为语义事件增加可选的提议和回应复核。24 的真实模型合成验证 **5/5** 符合预期，三条派生事件随回应更正立即失效。补齐使用限制判定后，Persona **3/3** 对有效，两实验臂均 **3/3**，同题归档 Advanced 和原生 MemOS OSS 均 **2/3**。两条决定共六次进入组装，因字符预算均未交付。该能力保持选配，后续优先验证在同一预算内交付精确证据对的价值。官方 Advanced 按 **48,000 字符、160 条**重冻，四个实例通过装配预检并拒绝 60,000 字符预算。[角色证据、原生配对和冻结清单](benchmarks/advanced.md#成对保留提议与明确回应)

- `2dcac71` 为后台事实插件增加来源发言人配置。24 的 PersonaMem-v2 事实增量配对 **26/26** 对有效，原 Advanced 与附加事实均 **11/26**，1 胜、1 负、24 平，同题原生 MemOS OSS **15/26**。88 条新事实中 19 条带条件，57 次新事实入模。原先漏交的 18 次用户原话只有 1 次对应到实际交付的新事实。保留选配；下一轮优先验证保留用户陈述和助手回应归属的原始证据，对照实际采纳、拒绝和反证。326 项 SDK／HTTP 测试及 130 项评估契约通过，两份真实快照通过授权与立即撤回复核。[形成和原生回执](benchmarks/advanced.md#按发言人后台形成带条件事实)

- 24 固定无标注核心证据做原生配对。PersonaMem-v2 **19/20** 对有效，排名紧凑 **6/19**、模型紧凑 **8/19**、同核心加背景 **10/19**，原 Advanced **11/19**、原生 MemOS OSS **10/19**。LongMemEval-S **3/3** 对有效，模型紧凑 **1/3**，加背景、原 Advanced 与原生 MemOS OSS 均 **2/3**。保持 Advanced 背景交付，下一轮优先验证经过后台形成并可回读的事实与条件能否提升选材。 `8361e8e` 给可选的模型片段筛选增加整轮截止时间，24 的真实回环 HTTP **12/12** 对交付一致，受控慢模型的召回 P95 **86.88→26.67 毫秒**。[原生配对和 SDK 验证](benchmarks/advanced.md#固定核心证据后保留背景的原生配对)

- PersonaMem-v2 在 24 用同一 Qwen 边际选择器扩宽候选，**12/12** 对有效，两侧均 **4/12**，原 Advanced **5/12**，原生 MemOS OSS **4/12**。宽候选看到了 **15/15** 条可定位漏交原话，实际交付 **0/15**。另一批定向诊断中，仅交付标注原话 **9/13**，原长上下文补回 **7/13**，3 胜、1 负、9 平。下一轮在固定的无标注选材上比较紧凑交付与带背景交付。Advanced 默认保持当前装配。[候选宽度配对与标注诊断](benchmarks/advanced.md#加宽预算落选短名单的-persona-复验)

- PersonaMem-v2 的定向诊断在 24 复算四份已接触公开历史里缺原话的 **13/13** 道 MemOS OSS 独胜题。原 Advanced 重答 **0/13**，只移除同一批尾部原话 **0/13**，补回 31 条标注原话后 **7/13**，同题归档原生 MemOS OSS **13/13**。三个历史有恢复，一个历史没有恢复。下一轮优先验证运行时证据选材能否在维持相同预算的情况下补回有作用的原话。跨任务的新验收在 24 已冻结 `20f332f` 官方 Advanced、48,000 字符、160 条。当前成绩按各自运行版本报告。[三组原生复算与统一清单](benchmarks/advanced.md#用同预算补回-persona-漏交原话)

- 同一 `20f332f` 清单在 24 完成三个未进入既往已知回执的 ALFWorld 公开开发场景。**3/3** 对共同有效，Advanced 与原生 SkillNudge + streamICL 均 **2/3**，差 **0 个百分点**，逐局一致。Advanced 实际召回 P95 **0.82 秒**。六局轨迹独立复核，其他面板目前完成配置预检。[新清单原生配对](benchmarks/advanced.md#统一清单下的-alfworld-原生开发配对)

- `3b8f89a` 为长来源筛选增加原文候选上限。32 条上限在 **225** 道公开开发回放只改变 **1** 道，真实重开 EventQA 五份历史 **10/10** 对实际交付与原运行逐字一致，召回 P95 **3.75→3.10 秒**，筛选 P95 **838→156 毫秒**。同一取窗配置的长历史原生重答中，FactCon 262K **2/20→7/20**，归档 agentmemory **15/20**。InfBench 五份历史的原生 F1 **8.53%→9.95%**，归档 BM25 **8.27%**，候选对基线 **2 胜、1 平、2 负**。取窗与来源上限继续显式配置，正式留出仍封存。[原生重答和限额回执](benchmarks/advanced.md#长历史和摘要原生重答)

- `82a7233` 提供组装前按来源取词法窗口的 Advanced 选配。FactCon 32K 的 18 道漏交均在组装候选第 3–8 名命中参考字面，最后因字符预算淘汰。24 的 100 题完整 SDK 复验 **38/100→52/100**，原生 agentmemory **83/100**，窗口候选 **31 胜、52 平、17 负** 对冻结 Advanced，结束触顶 **45→22**，召回 P95 **0.59→0.89 秒**。原始查询离线回放 **100/100** 复现实际入模。EventQA 正常 SDK 扩测 **20/20** 对共同有效，窗口候选与旧 Advanced 均 **15/20**，同轮 BM25 **16/20**，两代 Advanced 召回 P95 **3.86／5.82 秒**。保持窗口显式配置。`16614cb` 优化窗口定位，120 道实际交付逐字一致，324 项 SDK／HTTP 测试通过。[完整评测与纯回放](benchmarks/advanced.md#按来源在分配预算前取查询窗口)

- `8837e14` 在原生判分复核后按实际交付原文区间统计参考字面和输出截断。24 复算 FactCon 单跳 262K **99/100** 对，Advanced **18/99**、原生 agentmemory **69/99**。参考字面交付 **67/99** 对 **97/99**。Advanced 的 49 道已交付参考字面的错题中有 45 道触及输出上限，32 道未交付参考字面的错题中有 27 道触及上限。当前 `8837e14` 单独冻结后复验 32K 三题，Advanced **0/3** 对复用核验的原生 agentmemory **3/3**，与前次 Advanced 入模正文 **3/3** 逐字一致。旧统一清单的 32K 扩测已独立复核 **100/100** 对，Advanced **38/100**、原生 agentmemory **83/100**，相差 **−45.00 个百分点**。Advanced 的错题中 44 道已交付参考字面、18 道未交付，分别有 30 道、15 道触及输出上限。召回 P95 **0.59／1.14 秒**。新旧装配指纹分别登记，最终留出继续封存。[真实回执和离线复核](benchmarks/README.md#核对原生失分与实际交付)

- `6ed6214` 支持长原文按精确区间形成树摘要。 24 在 **3/3** 份已接触 InfBench 开发历史复算覆盖全文的 **81** 个区间和 **29** 条入模摘要，原生平均 F1 **19.27%**，冻结 Advanced **10.24%**、BM25 **7.71%**。对 Advanced **1 胜、1 平、1 负**，均值收益来自首样。最大一份 **593,634** 字符，从网关超时前的持久化节点成功续跑。Travel **152,254** 字符来源通过确定性回放。摘要保持显式装配。[区间溯源与同题评分](benchmarks/advanced.md#单条长来源的区间树摘要)

- 24 同题复核 15 道带背景及精确证据的混合交付。短证据加窗口与宽证据加摘录分别为 EventQA **4/5、4/5**，FactCon 32K **5/5、4/5**，InfBench **F1 6.70%、4.51%**。同题原生对照分别为 BM25 **4/5**、agentmemory **5/5**、BM25 **F1 8.27%**。短证据加窗口保住两项问答得分，摘要仍低于当前宽证据 **7.60%**。60 次新增收件全部核验，保持 Advanced 默认。[同题四臂与独立复核](benchmarks/advanced.md#混合交付短证据和宽背景)

- 24 在 45 道已接触的开发题复核证据充分性路由。仅按问题路由与问题加实际短证据分别为 EventQA **15/20→16/20**，FactCon 单跳 32K **14/20→13/20**，InfBench **F1 5.62%→7.60%**。FactCon 固定短证据仍为 **18/20**，同题原生 agentmemory **17/20**。49 次尝试取得 45 次核验收件，成功网关调用 P95 **442.64 毫秒**。候选没有跨任务稳定收益，保留现有 Advanced。[复核和开发分母](benchmarks/advanced.md#使用实际短证据判定覆盖范围)

- 24 的统一冻结 Shopping 原生批次已独立复核 3/3 组、18/18 步。原生基础线为 Advanced PS 12.04% 对官方长上下文 6.85%，差 +5.19 个百分点。24 原生 MAGE 的共同官方评分为 Advanced PS 34.17% 对 MAGE 16.30%，差 +17.87 个百分点，10 胜、6 平、2 负。两项比较的双方 SR 均为 0/3。组 72 的回溯结账从原商店回执和冻结固定单价重建并复评，未来运行直接记录成交价格。历史 MAGE 执行产物的共同复评另行保留。各自保留原生 Agent 和工具，最终留出未动。[原生结算、诊断与竞品复评](benchmarks/sota-reference.md#统一冻结版-shopping-的原生结算)

- `dce32dd` 增加后台摘要节点硬上限，24 通过 323 项 SDK／HTTP 测试和 127 项评估契约。统一预算的 LoCoMo 联合交付已复核 3/3 对，Advanced 原交付 3/3，原文加摘要 2/3。独立移除原文的三臂消融有 2/3 题共同有效，Advanced 2/2、仅移除原文和原文加摘要各 1/2，同题原生 MemOS OSS 2/2。LongMemEval-S 联合交付已复核 3/3 对，原交付、原文加摘要及原生 MemOS OSS 均为 2/3，逐题持平。Advanced 沿用当前默认。[联合交付及移除消融](benchmarks/advanced.md#限长摘要与原文的联合交付)

- 24 使用同一份官方 Advanced 冻结清单已结算四项公开开发原生配对，预算统一为 **48,000 字符、160 条**。PersonaMem-v2 **16/16** 对有效，Advanced 和 MemOS OSS 各 **4/16**，1 胜、1 负、14 平，召回 P95 **1.95 / 3.30 秒**。ALFWorld **3/3** 对有效，Advanced 和 SkillNudge + streamICL 各 **2/3**，逐局持平，Advanced 首轮召回 P95 **0.62 秒**。运行时装配摘要一致。LongMemEval-S **3/3** 对有效，Advanced 和原生 MemOS OSS 各 **2/3**，逐题持平，召回 P95 **2.21 / 7.91 秒**，Advanced 召回快捷分支 **0/3**。LoCoMo 的同清单三题已独立复核，共同有效 **2/3**，Advanced **1/2**、MemOS OSS **2/2**，0 胜、1 平、1 负。MemOS 一题输出耗尽，在线召回 P95 **0.67 / 3.74 秒**。FactCon 单跳 32K 已独立复核 **3/3** 对，Advanced **0/3**、原生 agentmemory **3/3**，召回 P95 **0.39 / 0.78 秒**，来自一份已接触的公开开发历史。历史 60,000 字符回执单列。最终留出继续封存。[统一方案、原生回执和分母](benchmarks/README.md#统一预算的原生开发配对)

- `f5c6242` 将版本化树摘要接入官方 Advanced 构造器，可由宿主显式装配和单独调度。24 通过 322 项 SDK／HTTP 测试，并从持久化快照逐字复原 InfBench 15 份公开开发历史的实际入模和 625 个原始版本。已有原生摘要 F1 为 35.90%，同环境原 Advanced 为 9.16%，原生 BM25 为 9.55%。另在一份已接触历史上从空库完成真实 Qwen 形成及原生重答，F1 为 61.54%，同题原 Advanced 8.51%、原生 BM25 13.22%。树摘要保持显式选配。优先验证宽证据和近原文精查能否共用同一通用候选，跨任务表现与最强外部竞品仍待验证。[接入与版本复核](benchmarks/advanced.md#通过官方-advanced-装配后台树摘要)

- `689e4bc` 让原生 MemOS 对照的离线复核直接沿用原始并发参数，24 通过 127 项评估契约。LoCoMo 已按原三路并发归档完成独立复核，原生成、检索及失分回执全部保留。[同环境复核](benchmarks/README.md#统一预算的原生开发配对)

- `7f5f912` 允许在细粒度筛选时保留靠前长来源的已授权区间。24 同预算原生消融分别复核 EventQA **5/5**、FactCon 32K **3/3** 和 InfBench **5/5** 对。保留一个长来源时，EventQA **4/5 → 3/5**，FactCon **3/3 → 2/3**，InfBench F1 **1.41% → 1.97%**。较多原文没有稳定转化为任务收益，保留宿主显式选项。后续宽覆盖优先复用带出处的后台摘要，多任务继续分别核验。[保留长来源的原生消融](benchmarks/advanced.md#保留首个长来源的跨任务消融)

- `93e1e4b` 为交叉编码片段筛选增加限额模式，借用已有词法逆频率，在超限时从全部已授权片段选取直接命中并保留部分上游候选。在 24 同一批 FactCon 32K 的三题里，原 Advanced **0/3**，原生 agentmemory、已配摘录复序的超限跳过臂、限额筛选臂都为 **3/3**。单因素切换将入模字符中位数从 **4,080** 降到 **946**，召回 P95 从 **0.53** 到 **0.88** 秒。原生重答 EventQA 持平 **2/3**，InfBench 摘要 F1 **9.71% → 0.00%**。LoCoMo 和 LongMemEval-S 的六份固定回放最终交付不变。保留显式选项，Advanced 保持原默认。[片段精排限额与回执](benchmarks/advanced.md#片段超限时保留精排)

- `439dea8` 让原生行动评估在评估侧记录和回放形成响应，SDK 仍接收统一清单所登记的模型。24 通过 126 项评估契约，ALFWorld 原生三局的实际装配已核对，官方环境独立重放了两臂动作及终局结果。[冻结与复核](benchmarks/README.md#统一预算的原生开发配对)

- PersonaMem-v2 扩大精排 **160→320** 的四历史公开开发轮完成独立复核。**109/109** 对有效，扩大版 **55/109**、原 Advanced **54/109**、原生 MemOS OSS **59/109**、同题历史 BM25 **48/109**。扩大版完整直接原话 **171/298→181/298**，在线召回 P95 **3.37→3.80 秒**。保持精排选配，官方 Advanced 继续使用原上限。[原生配对及回执](benchmarks/advanced.md#四份完整-persona-开发历史的扩大重排复验)

- `11cdc0c` 修正可选效用组装器对截取后词覆盖的误计。24 在受控召回中让下一条原话补回被裁去的查询词，320 项 SDK／HTTP 测试及 Ruff 通过。LongMemEval-S 30 道、LoCoMo 19 道可复算的冻结题入模逐字不变；单独提高长度惩罚也没有补回 LongMemEval-S 原话。保留官方 Advanced 默认。[回放与接入](benchmarks/advanced.md#按实际交付区间计算后续证据的新增信息)

- 24 已重建并独立复核当前 Advanced `5625d77` 的 LongMemEval-S **30/30** 份公开开发历史。29 对有效、1 对原生 MemOS OSS 作答耗尽。当前、历史 Advanced 和原生 MemOS OSS 均 **24/29**，当前对 MemOS OSS 2 胜、2 负。两道独负分别是原话齐全却采用旧计数，以及 5 条原话全部因字符预算未交付。下一轮按同预算复验证据选材和状态依据。Maasv 原生仍缺，正式留出继续封存。[终版复核与失分证据](benchmarks/sota-reference.md#当前-advanced-重建同题原生历史)

- `38856c6` 让统一评估入口直接归档冻结开发池前缀并显式配置字符预算。`4378a84` 让 LongMemEval-S 竞品前置检索在候选首题落盘前准备。在 24 以真实面板核验同一题序、30 份历史及 60,000 字符预算。126 项统一评估契约及 Ruff 通过。下一轮可并行候选归档与独立竞品检索。[统一入口](benchmarks/README.md#原生-memos-对话配对)

- `a3bf6d7` 实现 `restore_source_rank` 选配。正式 SDK 从持久化数据 **109/109** 道逐字复现来源投影的固定集合复序结果，319 项 SDK／HTTP、126 项评估契约通过。沿用同题原生扩测 **52/109** 对原投影 **50/109**、当前 Advanced **54/109** 和 MemOS OSS **59/109**，继续维持官方默认。[SDK 装配和原生证据](benchmarks/advanced.md#隔离来源投影的选材与原话顺序)

- PersonaMem-v2 固定入模集合进行四臂消融。四份公开历史 20 道中，固定 Advanced 证据调序 **13/20 对 13/20**，固定投影证据后恢复原顺位 **12/20→13/20**。扩至 **109/109** 道，恢复原顺位 **52/109**，投影 **50/109**、Advanced **54/109**、原生 MemOS OSS **59/109**、BM25 **48/109**。原默认保留，优先寻找能改变答案的证据和适用条件。[固定集合与原生重答](benchmarks/advanced.md#隔离来源投影的选材与原话顺序)

- `5625d77` 修正来源投影与原文区间一致性。SDK 实际召回证明错窗及部分引文不再获得派生加分，完整引文与全文仍可获得。319 项 SDK／HTTP 和 126 项评估契约通过。PersonaMem-v2 109 道冻结重放逐字一致。[区间回归与兼容范围](benchmarks/advanced.md#只给覆盖引文的原文窗口投影加分)

- 来源投影在四份 PersonaMem-v2 完整公开历史 **109/109** 道原生配对为 **50/109**，同题现行 Advanced **54/109**、原生 MemOS OSS **59/109**、同预算 BM25 **48/109**。初筛 16 题的 1 题净收益在扩大后变为 3 胜、7 负。保留选配。单看标注原话增长无法筛选默认组装，继续优先隔离实际选材和入模顺序的影响。[预算固定的三路成绩](benchmarks/advanced.md#固定预算复验派生出处的排序收益)

- 当前动态路由 Advanced `385d231` 完成 PersonaMem-v2 四份完整公开开发历史 **109/109** 有效配对。当前 **54/109**、原生 MemOS OSS **59/109**，差 **−4.59 个百分点**，10 胜、15 负。前版同题 **54/109**。逐题召回均收到 Conan 和 alime，快捷路径 **0/109**，召回 P95 **2.78 秒**。15 道原生竞品独胜题的 50 条可定位标注原话均进入组装，31 条因字符预算落选。优先同预算改进组装选材，另查完整交付仍失分的情况，正式留出继续封存。[冻结配置、独立复核和诊断](benchmarks/advanced.md#当前-advanced-与原生-memos-oss-的-personamem-v2-复验)

- 同一版本 `385d231` 在 ALFWorld 五局原生开发轮 **1/5**，SkillNudge + streamICL **3/5**，差 **−40.00 个百分点**。10 条交互、162 个操作已复放。候选只交付来源，画像形成 0 条，在线召回 P95 **1.45 秒**。同题只开启成功示例后 **2/5**，竞品原生重跑 **3/5**，已核对 2 条示例形成和 4 局入模。保留选配，优先隔离示例内容与关联操作轨迹，在不同场景复验。[原生配对与实际动作](benchmarks/action-formation.md#24-当前动态-advanced-的五局原生配对)

- 动态路由的公开开发配对以 `13508c1` 冻结，LongMemEval-S、LoCoMo 各 **12/12** 道的完整交付和精确证据引用均一致，路由 **0/24** 触发。原生重答 LongMemEval-S **4/4 对 4/4**，LoCoMo **2/3 对 2/3**，另 1 道两臂输出耗尽。`ea341e6` 修正全文精确命中却因格式开销无法完整交付时的通道选择，24 核验新版实际恢复 Conan 向量查询，**318** 项 SDK/HTTP 与 **126** 项评估契约通过。继续用自然原题检验证据充分性，并补 PersonaMem-v2 与行动任务的新默认同环境对照。[跨面板回放及预算回归](benchmarks/advanced.md#动态路由在公开开发历史中的触发和交付)

- `219021a` 支持从画像逐字引文提取宿主声明的条件，并与 SDK/HTTP 召回的业务属性匹配。24 真实 Qwen 的合成配对，**0/6→6/6** 只交付适用画像，两侧答题均 **6/6**。原版和新版分别复算 30 次 SDK/HTTP 一致回读。启用需宿主提供条件值，保持选配。[接入和真实回执](benchmarks/advanced.md#将自述原话绑定到显式适用条件)

- `7e71942` 引入动态路由作为新的官方 Advanced 默认。`57b9af1` 修正引号查询只匹配完整词界的契约。模型版 InMemory 配置摘要 `1c486a6db2246b20ceffc048cdc95388deb02fbf9cc4523c4b48f8680c1f2c7f`。旧成绩按冻结代码和指纹保留，最终留出继续封存。[版本和路由回执](benchmarks/advanced.md#将自述原话绑定到显式适用条件)

- 从已交付证据中只前置既有偏好和目标事实，LongMemEval-S 固定集合的原生开发重答 **4/8 对 4/8**，两道已有原话的诊断两侧均失分。PersonaMem-v2 **109/109** 道回放中 69 道改变顺序，LoCoMo **120/120** 道交付不变。发现粗类别会把混合陈述里的旧累计值提前，保持 Advanced，优先转向有精确来源的任务适用条件与状态事实。[验证题单、交付与原生判分](benchmarks/advanced.md#固定证据后将偏好和目标放到开头)

- LongMemEval-S 既有来源投影插件让完整标注原话 **200/218→215/218**，首次原生开发重答 **2/6→4/6**。另 20 份公开开发历史有 19 对共同有效，**17/19→18/19**，一题候选达到输出上限仍无答案。PersonaMem-v2 四份历史 **109/109** 道回放，用户完整原话 **80/149→87/149**，助手 **92/149→89/149**。LoCoMo 118 道可复现题交付逐字一致。LongMemEval-S 同环境主对照保持 **24/29 对 24/29**。保留当前 Advanced，优先验证任务中的条件偏好与证据已齐全但使用错误的情况。[来源投影、原生评分与延迟](benchmarks/advanced.md#用派生出处提高原话排序) · [轮换与迁移](benchmarks/advanced.md#轮换历史与跨任务复验)

- 同源事实保留完整原话并回收重复来源预算，LongMemEval-S 在 120 题中改变 107 题，回填 351 条完整来源，完整标注文字增加 1 条。四题原生三臂均 **3/4**，LoCoMo 118 道可复现题交付逐字一致。[实际预算、来源与原生评分](benchmarks/advanced.md#保留事实原话时回收重复来源的预算)

- `c95b167` 允许按宿主登记的发言人收窄长来源。LongMemEval-S 回放 **120/120** 题，完整用户原话 **182/200→190/200**，助手原话 **18/18→8/18**。同预算原生小样 **2/6→4/6**，两道改善均补回用户原话，原生 MemOS OSS 的两道独负仍失分。LoCoMo **118/120** 道可复现题逐字不变，315 项 SDK 与 HTTP 测试通过。保留选配与现行 Advanced，下一轮重点复验能兼顾派生证据和原话预算的选择。[原生对照、回执及接入](benchmarks/advanced.md#只收窄长助手原文)

- ALFWorld 同预算原生配对，工具确认参数 **5/5** 对原模型提议 **4/5**，同题冻结 Advanced **3/5**，原生 SkillNudge + streamICL **5/5**。换到另外 4 个场景和另外 3 份历史示例后，四臂均 **2/4**。两批共复核 251 个动作。首批的单局收益未在迁移轮复现。工具回执继续作为宿主可用的证据，当前 Advanced 保持原装配。[原生配对、预算和来源复算](benchmarks/action-formation.md#成功示例采用实际执行参数的原生配对)

- `8beffd5` 在 SDK 和 HTTP 接受宿主指定的精确工具回执版本，经验使用执行器确认的操作，原始模型提议仍可回读。24 在 ALFWorld 120 局冻结公开历史上走正式 SDK 实例，1,710 个原生动作中 145 个被替换的步骤均复原，其中 15 份成功示例共纠正 28 个动作。70 份成功轨迹两臂各形成一份示例，50 份失败轨迹均不进入成功示例。314 项 SDK 与 HTTP 测试通过。这是形成和证据复核，Advanced 装配沿用当前设置。[实际形成、回读与接入](benchmarks/action-formation.md#用执行回执形成可核对的成功示例)

- `e3d3248` 在 ALFWorld 原生复核中区分模型提议和实际执行。120 对逐局分数复现，Advanced **70/120**、原生 SkillNudge + streamICL **102/120**。官方将菜单外提议替换为菜单内动作的次数分别为 **145/1,710**、**37/1,311**。旧 9 局共 42 次误放全由菜单外的拾取提议被替换为放置。同一决策前缀的两轮重答各 **9/9** 个有效场景，复述目标、最新观察或工具确认的持有物均未提高正确导航。保持 Advanced。已从 SQLite 原文版本复原 7 个后续请求，确认其中包含曾被替换的工具操作。下一步验证在经验形成和交付中显式保留提议与实际执行的区别。[动作来源、原生回执和重答](benchmarks/action-formation.md#区分模型提议和工具实际执行)

- ALFWorld 将历史拾取容器提示扩到另外 12 个公开开发场景。**12/12** 对有效，提示与同预算无提示均 **10/12**，1 胜、1 负。同题冻结 Advanced **8/12**，原生 SkillNudge + streamICL **12/12**。提示使 5 局提前、2 局推迟拿到目标，保留现行 Advanced。另复核 9 个旧放置失败场景，42 次误放当时均有前往正确目的地的合法操作。同一决策的当前状态重答另见上项。[原生配对和放置复算](benchmarks/action-formation.md#跨场景复验与当前放置失败)

- 从 120 局已核验的 ALFWorld 冻结公开开发轨迹复算。33 局 Advanced 独负中 **18** 局没有看到可拾取的目标，**9** 局放错目的地且未完成要求，后者均为双物体任务。用当时可见历史做地点迁移，仅 **3/18** 局候选含同题竞品首次拾取地点，按容器类型为 **5/18**。只改历史目标标签的 **8/8** 个原生配对，两臂均 **2/8**、同题竞品 **6/8**。继续验证以过去真实观测辅助探索与交付目标条件；标签改写不进入产品配置。[数据范围及复算](benchmarks/action-formation.md#从目标可操作到放置结果定位失败)

- 许可策略轮换到另一份完整 Persona 公开历史，**6/6** 对有效，标准、只判许可、同题原生 MemOS OSS 均 **2/6**，冻结 Advanced **3/6**。只判许可多交付 **109** 条原话，完整标注原话仍为 **9/18**，继续选配。五个合成场景复现组合披露问题，整组判定将违规组合由 **3/20** 降至 **0/20**，保留 **24/28** 次可公开证据。`b3ccbf5` 提供有界整组复核选项，SDK 两空间真实批量读取验证了拒绝组合、保留全公开证据和超限整组拒绝。正式任务成绩仍按既定统一装配。[原生配对、组合限制与复算](benchmarks/advanced.md#轮换完整历史与多条证据的组合限制)

- `2c15732` 的可选只判许可策略在新冻结合成场景上将误拒从 **9/32** 降至 **3/32**，两臂误放均为 **0/18**。同一公开 Persona 历史的 **4/4** 个原生配对，标准 **0/4**、只判许可 **2/4**、冻结 Advanced **2/4**、原生 MemOS OSS **3/4**。两臂同题的 152 次成功判定载荷均复现。通过判定的候选由 **289/1,212 到 723/1,212**，真实用户意图还缺独立标注。优先复验已明确允许与禁止的跨主体及跨场景限制，并轮换完整公开开发历史。保持选配。[配对范围、指标及请求回执](benchmarks/advanced.md#把许可判定和相关性选择分开)

- 四个有明确许可边界的合成场景在 24 完成 8 次策略判断并独立核验。允许项误拒 **1/20**，禁止项误放 **0/12**。唯一差异发生于多条限制下另一主体的同时间日程。下一轮冻结许可标签，先控制同请求重复与候选换序，再验证主体归属和条件表达能否降低误拒并保持拒绝边界。[受控判定回执](benchmarks/advanced.md#用明确的许可范围复核判定)

- 固定编号事件、资格判定与题单，原交付重答、只移除事件、移除并回填原话三臂均为 **0/4**，同题冻结 Advanced **2/4**、原生 MemOS OSS **3/4**。回填新交付 **19** 条原文，三臂可定位的标注原话覆盖均为 **4/12**。离线复算 **76** 次实际判定请求摘要，确认缺失的 **8/8** 条都进入了使用限制判定、均未获批以独立原话交付。下一轮用带明确使用意图的样本核对判定准确性，再验证优化是否保留限制并减少无关证据被拒。SDK 追踪新增使用限制各分支的排除数。[原生消融和复算](benchmarks/advanced.md#固定编号事件后移除摘要与回填原话) · [追踪字段](docs/guides/retrieval.md#组装后再筛选证据)

- `c38b62b` 支持首轮语义事件按原文段落编号引用，LoCoMo 和 LongMemEval-S 的片段级完整原话分别 **11→15**、**2→11**。同一份完整 Persona 开发历史固定 87 个初始段，用 `769ccb3` 恢复两处截断后，普通事件覆盖的消息 **69→168**，此前漏交的 5 条原话均已进入事件。原生 **4/4** 对有效，逐字 **1/4**、编号 **0/4**、同题冻结 Advanced **2/4**、原生 MemOS OSS **3/4**。编号臂入模事件 **9→60**，原始来源 **184→173**。继续选配，下一轮固定此形成结果，独立验证减少重复事件后的证据交付及原生评分。[形成、恢复和原生复验](benchmarks/advanced.md#首轮形成按段落编号引用原话)

- `2d8fb95` 可在后台复核语义事件的条件与更正。受控真实模型 **2/5→3/5**，补回一条签署条件。Persona 两份开发历史的 **17** 个可复核事件无新增引文，**12** 个有使用限制来源重叠的事件跳过。**4/4** 个原生配对均 **3/4**，同题原 Advanced 和原生 MemOS OSS 也均 **3/4**。上一轮 10 条漏交原话中，**7** 条未进入任何事件，进入可复核事件的仅 **1** 条且原先已引用。继续选配，工作重点移到初次分段及独立记录是否能够覆盖缺失的更正和例外。[形成与原生配对](benchmarks/advanced.md#形成后复核语义事件的适用条件)

- 保留语义事件概述，只补已获准的精准引文，Persona **6/6** 对中原概述、只移除和补引文均 **5/6**，原生 MemOS OSS 同题 **5/6**；实际改变的两题三臂均 **1/2**。十条未完整出现的标注发言，仅一条被已交付经历引用，且其来源未出现在本次通过判定的独立候选中。优先解决形成端对适用条件和更正的引文覆盖。[`24` 的原生配对和依据](benchmarks/advanced.md#保留概述后补入候选原话)

- `5c97bf6` 允许配置使用限制对话模型的单批大小。24 两份公开 Persona 历史从每批 16 改到 32，实际调用 **34→18**，召回 P50 **9.81→6.93 秒**，原生两臂及同题冻结 MemOS OSS 均 **2/2**。同一组限制和输入候选仍产生不同的放行集合，旧版 16 条的相同请求重跑也有波动。默认保持 16，增大批次需复测对应业务的限制准确性。310 项 SDK／HTTP、126 项评估测试通过。[配置、延迟和实际收件](benchmarks/advanced.md#调整使用限制判定的每批候选数)

- `d3392e6` 支持语义事件以精确原话为正文。24 重开 29 条事件核对 **123** 段原话及发言归属。26 条使用限制记录原样保留。Persona **6/6** 对原生开发题，概述正文 **5/6**、原话正文 **4/6**，同题冻结 Advanced 与原生 MemOS OSS 均 **5/6**。原话臂入模事件 **13→20**，标注原话覆盖均为 **8**。LoCoMo 与 LongMemEval-S 的形成回放确认精确出处，原话正文也可能更长。继续选配，优先验证保留概述后只按需补入能区分适用条件的原话。[配置与配对回执](benchmarks/advanced.md#以精确原话作为语义事件正文)

- 24 的 `ce3eb63` ALFWorld 公开开发主批次已完成并复核 **120/120** 对。Advanced **70/120**、原生 SkillNudge + streamICL **102/120**，差 **−26.67 个百分点**，1 胜、33 负。双物体任务 **15/35 对 29/35**，贡献 14 局独负。任务目标重排在早期同一历史两组有收益，在另一条开发历史 **3/4 对 3/4**，再从空记忆跑的新五局 **4/5 对 4/5**，原生竞品也为 **4/5**。SDK 通过 `rank_query_from_attribute` 验证实际生效，保持选配。后续优先复验可复用成功操作与状态证据的交付。最终留出继续封存。[在线批次与复核](benchmarks/sota-reference.md#alfworld-120-局原生对照) · [动作证据诊断](benchmarks/action-formation.md#公开开发负例的动作证据和重排目标)

- 主批次的两次约 300 秒在线长尾分别来自 alime 重排与 Conan 查询编码。新向量回退复验在 3 次受控挂起中到 4 秒切换全文，真实 alime 后共耗 **6.68–7.45 秒**。回退与混合原生成功 **2/3 对 1/3**，含真实长尾局两边成功；首 Token 未测。按部署需求配置两个阶段的等待上限，正式主批次继续使用原冻结设置。[向量查询回退](benchmarks/advanced.md#alfworld-向量查询长尾的回退复验)

- `59e8b4d` 将紧凑成功示例的同源替换接入可选 SDK 组装器，要求精确来源版本与原格式预算。24 冻结回放 120 局，119 局发生替换，入模字符减少 **2.30%**。SDK 组装的 12 局原生复验为 **7/12**，原 Advanced **6/12**，原生 SkillNudge + streamICL **10/12**。仅用原文任务目标检索时，120 局同类交付由 **47/120 → 72/120**，另一组原生开发配对却从 **3/5 降到 2/5**，竞品为 **5/5**。类别仅用于事后核对。保持 Advanced 默认，下一批优先验证基于实际状态、可执行条件与动作结果的经验适用性。[交付消融与 SDK 回执](benchmarks/action-formation.md#sdk-成功示例的同源替换)

- 24 的 ALFWorld 历史操作菜单消融复核 **8/8** 对。原 Advanced 完整交付重答 **6/8**，仅删除历史菜单 **5/8**，无记忆 **5/8**，原生 SkillNudge + streamICL **8/8**。删除让 120 局离线入模字符减 **52.63%**，同题菜单外调用仅从 **5/100 → 4/99**。没有任务收益证据，保留现行 Advanced。继续检查可复用经验的状态条件与操作结果，避免把正文长度当作质量指标。[原始回执和复核命令](benchmarks/action-formation.md#历史工具菜单的原生消融)

- ALFWorld 的严格实时状态匹配在 24 原生复核 **6/6** 对，候选每局有一次实际交付。候选 **1/6**、完整 Advanced 重答 **2/6**、原生 SkillNudge + streamICL **5/6**。固定触发前缀重答，采用历史动作 **1/6 → 3/6**，唯一整局退化在触发前已经分叉。五处命中发生在没有可见物品的通用室内观察。暂缓只按状态与菜单匹配的交付，优先验证能支持当前目标的可见结果、跨任务影响及 Persona 事实和语义形成质量。[原生回执和单步复核](benchmarks/action-formation.md#按实时状态交付同源操作证据)

- `ab3194d` 提供可选的画像引文修复。真实 Qwen 的五个条件和例外合成校验 **2/5→5/5**。Persona 两份已接触的完整历史共 **8/8** 个有效原生配对，两臂均 **6/8**，历史冻结 Advanced 和 MemOS OSS 同题也各 **6/8**。实际接受的 63 条画像引文无扩展，五份交付变化来自保留的提案不同。保持默认，优先区分原发言已含限制、可用原话没有交付、以及原话齐全仍误用事实这三种情况。[配对回执和复核命令](benchmarks/advanced.md#画像确认时从原话补齐限定条件)

- 24 固定候选、原话和顺序，只增加发言位置，Persona 的 **87/87** 个有效配对由 **46/87→48/87**（3 胜、1 负），与原生 MemOS OSS 持平。其余 63 题两臂各 **37/63**，净增集中在先跑的一份公开历史。编号臂答题 HTTP P95 **1.18→10.48 秒**，8 次生成明显变长。LoCoMo 三份公开历史的 **12/12** 对均为 **11/12**，MemOS OSS **10/12**。位置标记未进入默认。Persona 的 36 道可定位错题中，**27** 道漏交标注原话，**9** 道原话齐全，继续分开验证证据覆盖与事实应用。[原生配对和延迟](benchmarks/advanced.md#保持证据顺序并标记原始发言位置)

- Persona 三份公开开发历史的 **102** 次原话漏交均已到达组装，实际淘汰原因为字符预算，**64** 次在融合前 160 名内。固定 **18/18** 对原生重答，原 Advanced **8/18**，同预算按排名换入 **9/18**，按新增信息换入 **10/18**，同题原生 MemOS OSS **12/18**。按新增信息相对换入对照 **1 胜、0 负**，该题补回两条完整发言，在线选材 P95 **7.97 秒**。LongMemEval-S **6/6** 对三臂均 **5/6**，LoCoMo 的 12 题先触及条数上限，字符预算规则无触发。保持 Advanced 默认。后续优先用后台结构化条件和局部证据替代整段在线再判。[逐阶段审计与原生对照](benchmarks/advanced.md#用新增信息选择预算落选的原话)

- `984cea1` 通过候选 TOML 将省略行动记录接入正常的共享成功示例工厂。相同开发五局各自从空记忆开始，原成功示例装配与新装配均 **3/5**，原生对手均 **4/5**，逐局同分。仍保留选配。主批次 47 次召回的 P50/P95/P99 为 **1.831/2.187/302.468 秒**，单次 alime 读取超时造成长尾。在含该场景的三份回放中，实时重排 **3/3** 份交付逐字一致，三次模拟挂起均在 4 秒后回退。原生重答的精排和融合回退均 **3/3**。继续按部署需求启用等待上限，正式批次沿用冻结设置。[连续学习复验](benchmarks/action-formation.md#连续学习复验) · [ALFWorld 延迟与回退](benchmarks/advanced.md#alfworld-的实际长尾与回退复核)

- 24 在线复验先冻结 Persona、LoCoMo、FactCon 单跳 262K 与 Travel 的原胜出版本及原生主对照，然后用同一冻结 Advanced 配置逐项验证。展开公开范围前按用户、完整历史、行程底稿和任务场景登记接触范围。Travel 的正式验证保持原生末步规则，最终盲测继续封存。[排程与在途回执](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 完整会话召回装配已有跨任务开发结果。FactCon 32K 的 20 题扩测中，候选 **18/20**、Advanced **8/20**、原生 agentmemory **17/20**，全部来自同一公开历史。EventQA 上候选 **2/5**、Advanced **4/5**、BM25 **3/5**。LoCoMo 短来源两套 SDK 均 **4/5**。262K 的短名单原生新对照已独立复核 **100/100** 对，**63/100** 对 agentmemory **71/100**，短名单继续选配。复用该轮对照的会话装配已结算，**93/100** 对 **71/100**。[32K 装配](benchmarks/advanced.md#完整会话召回装配迁移到-advanced) · [262K 原生对照](benchmarks/advanced.md#长来源关联片段的全局短名单)

- 在原短名单后补充关联片段，EventQA **2/5→2/5**，FactCon 32K **5/5→4/5**。两项各有 **5/5** 对有效。下一轮固定官方 Advanced 的检索和组装，两个面板共用带可回溯引文的事实形成配置，分别核对后台形成和实际在线交付。[消融与在途配置](benchmarks/advanced.md#短名单补充关联片段的原生消融)

- `8c5ec0e` 允许 Reviewer 限制每次提交的事件页大小。24 上用真实 Qwen 验证，第二页仍在等待时，第一条事实和原始来源都可读取。注入第二页超时后重开 SQLite，只处理未提交页。默认沿用 Reviewer 的原配置。真实面板的准确率继续用在途批次验证。[形成回执](benchmarks/fact-evolution.md#长历史形成的分批提交与恢复)

- `b69903a` 修正派生来源暂时不可用时的消费进度。24 复现场景修复在旧版跳过本次修订，修订版保持原消费游标与场景版本。恢复来源后，不新增事件即可修复。在线读取遇到同样的不可用结果仍略过该证据。292 项 SDK/HTTP 测试和 124 项评估测试通过。[恢复契约](docs/guides/formation.md#从对话形成语义事件与场景)

- 同原文补窗消融在两项各 5 对有效，EventQA 两臂均 **2/5**，FactCon 32K 两臂均 **5/5**。相同原文的编号引用诊断中，已发布事实分别由 **531→387** 和 **87→38**，保留逐字引文默认。EventQA 优先检查主体依据缺失。[补窗复验](benchmarks/advanced.md#给已选片段补同一原文的前后文) · [事实出处诊断](benchmarks/fact-evolution.md#文档事实的引文校验与编号引用)

- FactCon 32K 的完整历史形成了 **2,240 条**事实，五题累计交付 **788 次**，两套 SDK 均 **3/5**，原生 agentmemory **4/5**。固定候选和预算后仅调整分层交付，独立重答 **3/5→4/5**。同一历史另 18 道开发题复验为 **11/18→12/18**，原生 agentmemory **15/18**，分层交付继续作为选配。EventQA 不合格提案的同源引文复核为 **16→16 条**已发布事实。EventQA 后台形成首份历史已发布 **3,525 条**事实，固定召回后重建了首题的 115 条入模事实。关闭事实交付逐字恢复官方 Advanced 已答对的原输入，首题未观测到答题增益。[形成与交付](benchmarks/advanced.md#完整历史的事实形成与分层交付)

- `ab7a7ef` 接入可选的显式更正补查，给只命中旧事实的请求补回可见更正。五组带旧值的合成场景在真实 Qwen 下从 **0/5→5/5**。SDK 验证历史时间、白名单与撤回。公开面板继续用冻结 Advanced 和最强对照验收。[接入与工程核验](benchmarks/fact-evolution.md#从旧命中补查显式更正)

- 首轮 Travel 组 40 **5/5** 个有效配对，复现 Advanced SPS **11.43%** 对 Hy-Memory **0%**，两边 PS、SR 为 0%，独立复判 10 个结果。Travel 四组 26 位旅客、FactCon 原版 100 题、LoCoMo 异常 13 题重答与 1,307 题开发交付、Persona 两份新增公开历史冒烟均已推进。LoCoMo 的 2 份历史和 Persona 的 31 份历史保留封存。主线 113 项评估契约通过。Persona 增加完整历史只写入一次的多题原生入口，24 的单历史三题原生配对已独立复核，Advanced 和原生 MemOS 均为 2/3。另两份公开历史的单题冒烟独立复核为两侧 1/2。新的一份完整公开历史 22/22 对已独立复核，原 Advanced 9/22，MemOS OSS 11/22，1 胜、3 负。同一历史单列，保持官方 Advanced 默认。[核验和运行目录](benchmarks/sota-reference.md#原胜出配置的在线复验)

- Persona 四份此前已接触的完整公开历史已独立复判，109/109 对共同有效。原 Advanced 54/109、原生 MemOS OSS 59/109（−4.59 个百分点，8 胜、13 负）。第四份为 18/29 对 17/29。原 119 人面板的 61/118 对 59/118 单列。两份公开历史的 49 次回放中，事实层独立选材和预算重分配均未补回独负题的标注原话。8 道可定位独负题中，6 道存在预算漏交，2 道已完整交付标注片段。[运行、证据回放与独立范围](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 当前官方 Advanced（`95264d6`）的 Persona 复测已独立复核 **22/22** 对，有效样本来自一份已接触的完整历史。Advanced **9/22**，复用的原生 MemOS OSS **11/22**，差 **−9.09 个百分点**，1 胜、3 负。原版 Advanced 同题也是 **9/22**。本轮只重跑候选，单列于同步配对和正式留出。[复用边界与核验](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 统一冻结 Advanced 的 Persona 已复核三份公开历史 **87/87** 对。统一版 **44/87**、原版 **45/87**、复用原生 MemOS OSS **48/87**。标注用户原话完整入模 **62/120→65/120**，持久化自述事实 **68→35**，四道退化题的完整原话覆盖持平或上升。六题原生形成消融复核 **6/6** 对，整段与逐字片段均 **2/6**，事实 **35→123**，完整标注覆盖持平。固定逐字片段的形成结果，原组装与按区间组装同题重答均 **2/6**，逐题一致。LoCoMo 已完成 **1,307/1,307** 份统一版候选归档，前两份正在原生评分，余下六份 **977/977** 对预检通过并已排队。Travel 组 40 及 FactCon 262K 沿用原生协议和共享限流。留出集仍封存。[统一冻结批次和形成诊断](benchmarks/sota-reference.md#统一-advanced-公开复验的后续批次)

- Persona 三份公开历史的 87 对逐题核对中，MemOS 独胜的可定位题漏交 13 次用户原话，12 次未形成关联的自述事实，另 1 次已有事实候选未交付。`bd744c2` 增加未形成自述的发言复查，仅作为选配。24 的同 Qwen 原生消融已独立复核三份历史共 12/12 题，两臂及复用原生 MemOS OSS 均为 8/12，两套 Advanced 逐题持平。两臂各形成 35 条事实，形成请求 36→72，交付事实计数同为 62，保留选配。[形成诊断及试验](benchmarks/advanced.md#二次检查未形成自述的发言)

- Persona 的 87 道冻结回放中，394 次画像交付有 **353** 次的引文已在同一原始版本中完整呈现。按原排名回填，84 题增加 **354** 个原始来源，补回 **4/55** 次原漏交完整标注，其中 MemOS 独胜题 **1/13**。删除重复画像的六题原生消融 **3/6→1/6**，同题原生 MemOS OSS **3/6**。把标签与原话合并呈现仍为 **1/6**，保留现有交付。[重叠与预算回放](benchmarks/advanced.md#persona-的精确引用重叠与预算复用)

- Persona 的相邻发言换入在三份公开开发历史 **21/21** 对有效，原交付 **5/21**，候选 **8/21**，原生 MemOS OSS **11/21**。87 题离线回放中，完整标注发言对 **54/120→58/120**。LongMemEval-S **41/41** 题换入一条，原漏交标注仅 **0/9** 恢复，组装 P95 **1.66→11.44 毫秒**。保持 Advanced 默认，后续用新开发历史区分相邻补证和换出其他材料的贡献。[逐字复算和原生回执](benchmarks/advanced.md#保留相邻的用户发言与助手回应)

- `3870979` 的原生复核支持多臂共同与逐对有效分母，24 的 125 项评估契约通过。LongMemEval-S 六份开发历史同轮比较原交付、只移除和相邻换入，三臂均 **6/6**，独立复算 18 次答题及其裁判。保持 Advanced 默认。Persona 的仅移除对照已独立复核 **21/21** 对。原交付、仅移除、相邻换入分别 **5/21、6/21、8/21**，此前原生 MemOS OSS **11/21**。相邻换入较仅移除多答对 2 题，结果来自分批重答的相同开发历史。[三臂消融与复判](benchmarks/advanced.md#保留相邻的用户发言与助手回应)

- `0459f5f` 上线显式组装选项 `adjacent_swap.compose`。24 两次 SDK 回放 **150/150** 份交付一致，真实 HTTP 与 SDK 同证据，302 项 SDK/HTTP 和 125 项评估契约通过。第四份 Persona 开发历史 **22/22** 对有效，候选与原 Advanced 均 **9/22**，原生 MemOS OSS **11/22**。六题同轮重答均 **4/6**。保留宿主选配和现有 Advanced 默认。[SDK 与回执](benchmarks/advanced.md#sdk-选配与另一份开发历史)

- Persona 的 13 次漏交原话均到达组装，7 次在原 160 条重排范围之外。三份历史各 5 题复验中，扩大重排范围使完整原话 **10/22→14/22**，原生答对 **7/15→8/15**，与同题原生 MemOS OSS 持平。160 条内留词法名额为 **7/15**。同配置在 LoCoMo 三份历史上使原话覆盖 **16/24→20/24**，相对原 Advanced 为 **12/14 对 11/14**，相对原生 MemOS OSS 为 **12/14 对 9/14**。另三份公开开发历史完成 60 题开发复验。扩大重排与原范围在 57 对有效样本上为 **50/57 对 48/57**，相对原生 Counterparts Conan 的 57 对为 **50/57 对 50/57**，召回 P95 **793→1,145 毫秒**。较宽重排保持选配。[逐阶段回执与在线延迟](benchmarks/advanced.md#扩大重排范围与尾部预留)

- FactCon 262K 中历史会话装配独胜短名单的 31 题里，17 题交付相同的来源版本、区间和正文，呈现顺序不同。仅恢复会话顺序即可逐字重建历史装配 **53/100** 份原始模型输入，包含上述 17 题。冻结 24 道公开开发题，短名单恢复会话顺序后 **14/24→20/24**，历史装配改用相关度顺序后 **20/24→15/24**。`23f9d44` 的摘录复序选项通过 176 题归档回放和 6 题真实召回，完整消息与交付组留在原位。同历史扩至 **100/100** 对有效，摘录复序 **92/100**、短名单 **63/100**、原生 agentmemory **71/100**、共享 SDK 会话装配 **93/100**。共享 SDK 与历史装配逐题复现。32K 冻结开发小样 **3/5→4/5**，与原生 agentmemory 持平。独立历史待验证，Advanced 默认暂保留。[覆盖归因与回执](benchmarks/advanced.md#固定短名单和历史会话装配的呈现顺序)

- 固定 alime 的分数，短名单 **12→24** 段在 EventQA 两侧均为 **2/5**，FactCon 32K 均为 **5/5**。保留短名单后补入此前完全未覆盖的全文来源，EventQA **2/5→4/5**，原生 BM25 **3/5**。同操作让 FactCon 32K **5/5→4/5**，原生 agentmemory **4/5**。EventQA 继续扩至 **20/20** 对，短名单 **18/20**、官方 Advanced **15/20**、BM25 **16/20**。同题追加全文仍为 **18/20**，1 胜、1 负。末位名额实验跨三个面板共 **16/16** 对，五题增加来源，逐题判分一致。InfBench 已复核 **5/5** 对，会话短名单摘要 F1 **3.44%**、官方 Advanced **7.53%**。BM25 的两次独立重答为 **3.90%、8.27%**，五份请求逐字一致但回答均变化。ReDial **5/5** 对有效，短名单与官方 Advanced 的 Recall@5 均为 **40%**，原生 BM25 **20%**。默认维持冻结。 [运行和逐题回执](benchmarks/advanced.md#短名单宽度与未覆盖来源)

- InfBench 的公开开发复验中，四份历史使用当前 Qwen 重新形成，第五份使用 `b1ee4df` 的截断恢复补齐。合计 **5/5** 对有效，树形摘要 F1 **36.63%**、官方 Advanced **7.53%**、原生 BM25 **8.27%**，五题均提升。恢复保留 15 个已提交节点及全部 20 个原始来源版本。24 已启动前五份以外的 **15** 份公开开发历史扩测，使用冻结的 20 题原生 Advanced 和 BM25 对照。扩测已独立原生复算 **15/15** 对，树形摘要 F1 **35.90%**、Advanced **9.16%**、BM25 **9.55%**，相对两侧各 13 胜。树形摘要要点召回率 **78.03%**、原生精确率 **24.76%**，末层合并消融 **2/3** 对有效，F1 **27.58%→20.51%**，两题退化，一份形成触及输出上限。保留多节点交付。LoCoMo 多人摘要恢复并回读全部 **675** 个原始版本，原生有效对照 **3/5**，纯摘要 **2/3**、Advanced 和 Counterparts Conan 各 **3/3**。同三题重答，159 条原文后增加一条摘要与原文基线均为 **3/3**。Advanced 默认保持冻结。[SDK 与 24 回执](benchmarks/advanced.md#从原始版本直接形成树形摘要)

- 按问题补原文在 InfBench **3/3** 对有效，F1 **36.47%→22.36%**，三题退化，保持选配。SQLite 限定版本的 BM25 复用已索引分词，配对复放 **15/15** 交付逐字一致，完整召回 P95 **245.29→138.85 毫秒**。[召回和预算回执](benchmarks/advanced.md#从原始版本直接形成树形摘要)

- 树形摘要支持后台并行形成，按原始组顺序交付。24 从 InfBench 五份冻结历史复放串行和四组并行，**301** 个原始版本与 **25** 条最终交付全部一致。真实 Qwen 小样受共享准入等待影响，两臂网关在途峰值均为 **1**，耗时 **24.77→36.17 秒**，保持默认串行。[回放与接入](benchmarks/advanced.md#从原始版本直接形成树形摘要)

- LoCoMo 统一冻结 Advanced（`724b66b`）已独立复核八份公开开发历史 **1,307/1,307** 题，其中 **1,151** 对共同有效。Advanced **971/1,151**，原生 MemOS OSS **871/1,151**，差 **+8.69 个百分点**，180 胜、80 负。历史版 `c51e245` 同八份历史也结算，Advanced **974/1,149**、原生 MemOS OSS **867/1,149**，差 **+9.31 个百分点**。Counterparts Conan 原生轮的 **120/120** 份 Advanced 入模上下文与统一版逐题一致。原同轮为 **97/115 对 101/115**，跨轮同题复核为 **96/114 对 100/114**，差 **−3.51 个百分点**。最终留出仍封存。[原生复核](benchmarks/sota-reference.md#统一-advanced-公开复验的后续批次)

- LoCoMo 历史 Advanced 在六份公开历史中已复核 **866/993** 对，**744/866** 对原生 MemOS OSS **648/866**（**+11.09 个百分点**）。与统一版快照的 **791** 道重合题两轮各臂入模正文摘要一致。四侧共同有效 **664** 道中，Advanced **573→570**、MemOS **508→510**，属于同输入重答波动。统一版对同环境更强的原生 Counterparts Conan 为 **97/115 对 101/115**。开发评分可逐侧复用相同入模正文的原生答案和判分，24 的 **1,307** 题预检有 **866** 道双侧可复用，另外 **113** 道单侧可复用。后续扩大真正改变交付的同题消融，最终留出继续封存。[原生对照与版本复算](benchmarks/sota-reference.md#统一-advanced-公开复验的后续批次)

- 统一 Advanced 的 Travel 组 40 已复核 **5/5** 对，SPS **4.44% 对 Hy-Memory 0%**，仅 SPS 达到项目内领先，PS 和 SR 均为 0%。FactCon 262K 单跳 **99/100** 对有效，统一版 **18/99 对 agentmemory 69/99**，差 **−51.52 个百分点**。原长来源装配在同 99 题答对 **92/99**。四窗口交付已作为 SDK 选项，固定排名的 12 题原生回放由 **1/12 到 2/12**，Advanced 默认沿用冻结装配。[原件和当前口径](benchmarks/sota-reference.md#统一-advanced-公开复验的后续批次)

- 逐条检查确认统一版漏交的 32 道 FactCon 题在组装前均有包含参考字面的候选，均出现字符预算淘汰。固定原排名，在组装前使用关联片段后，100 题的入模字面覆盖 **68/100→89/100**。与四窗口实验不重叠的 12 题原生消融 **2/12→8/12**，7 胜、1 负。SDK 现可配置该筛选位置。同一宿主工厂通过 TOML 装配这项筛选，32K 单跳已复核 **5/5** 有效配对，Advanced 两组各 **3/5**，原生 agentmemory 两轮各 **4/5**。候选显著缩短上下文，召回 P50 增加约 129 毫秒。EventQA 已复核 **5/5** 对，原 Advanced **4/5**，筛选候选及原生 BM25 均 **3/5**，候选召回 P50 增加约 1.45 秒。保留筛选选配。继续验证跨任务通用的证据组织及把重复计算移出在线请求的方案。[组装前筛选与原生回执](benchmarks/advanced.md#组装前的长来源关联片段)

- `58d5ead` 将原生输出结束原因纳入开发报告。FactCon 262K 第一次统一复验 **99** 对有效，Advanced 有 **72** 道触及 10 Token 上限，原生 agentmemory 有 **9** 道。固定短证据的背景添加消融中，FactCon 的短证据／背景在前／背景在后／原宽证据为 **5/6、5/6、4/6、0/6**，同题原生 agentmemory **4/6**。EventQA 为 **6/6、6/6、6/6、5/6**，同题 BM25 **4/6**。FactCon 只把宽证据输出帽从 10 调到 40 Token，错题仍为 **6/6**，单列为诊断。下一轮应验证能跨任务保住原始关系的紧凑片段，然后再验证保留哪些背景。[原生输出与背景位置消融](benchmarks/advanced.md#长背景与原生输出上限的消融)

- `7dac9f5` 让冻结回放可通过 SDK 配置重建组装前筛选。FactCon 262K 公开开发 **100/100** 题原宽证据 **18/100**、短证据复序 **68/100**。三方 **99** 个共同有效配对上分别为 **18/99、67/99**，原生 agentmemory **69/99**。历史会话装配同 100 题为 **93/100**，比复序多 25 题。复序独负的 26 道中，16 道仍含参考字面，9 道漏在已交付来源的区间内，1 道组装漏交来源。保持冻结 Advanced，继续量化跨任务的区间精排加复序。之前三臂 EventQA **11/14、13/14、12/14**，BM25 **12/14**；FactCon 32K **3/5、2/5、4/5**，agentmemory **4/5**。`8b41b2c` 优化关联词交集，**149/149** 道实际交付一致，EventQA 该阶段 P95 **1,341.59→1,040.96 毫秒**。[回放与原生复核](benchmarks/advanced.md#关联短证据恢复会话顺序)

- `578e783` 将真实 alime 区间精排及摘录复序落实为可直接装配的 Advanced 配置。两个开发面板的 **40/40** 道题保持同样的选材和区间，独立重答和复判后，FactCon 32K 精排原序 **11/20**、复序 **18/20**、Advanced **8/20**、原生 agentmemory **17/20**；EventQA 精排原序和复序均 **17/20**，Advanced **15/20**、BM25 **16/20**。InfBench 五份开发历史复核 **5/5**，宽证据／精排原序／复序 F1 为 **7.60%／4.28%／4.78%**，复序相比宽证据下降 **2.82 个百分点**。配置继续选配。下一步用生产可见的证据覆盖需求验证细粒度取证与摘要组装。默认和最终留出保持冻结。[SDK 及跨任务回执](benchmarks/advanced.md#区间精排加摘录复序的跨任务复验)

- `d7d5623` 接入宿主显式的请求覆盖范围和 `CompositionPolicy` 插件。24 的真实 Conan/alime、SQLite 与回环 HTTP 三种覆盖方式逐项匹配 SDK，**303** 项 SDK/HTTP 和 **125** 项评估测试通过。45 道题的模型自动分类回放复算为 EventQA **15/20**、FactCon 32K **14/20**、InfBench F1 **5.62%**，分别低于对应固定开发配置 **17/20、18/20、7.60%**。SDK 采用显式设置，模型自动分类保留研究回执，Advanced 默认未调整。[试验与接入](benchmarks/advanced.md#请求级证据覆盖选择)

- PersonaMem-v2 在四份已接触历史上完成 **109/109** 对同题原生复验。固定重排后的长原文窗口 **54/109**，原 Advanced 重答 **53/109**，原生 MemOS OSS **59/109**。候选相对原版 6 胜、5 负，相对主对照落后 **4.59 个百分点**。保留冻结默认。原生竞品独胜题可定位的漏交用户发言中，**17/18** 无对应的当前画像事实，另 **1/18** 有候选但未交付。后续优先验证带精确原文的经历、场景与可追溯状态如何承载画像以外的适用条件，覆盖对话与跨会话行动任务。[消融和复核](benchmarks/advanced.md#固定重排后的长原文窗口)

- Persona 原生评估可从真实 SQLite 和正文复核派生经历。24 的一份公开历史形成 **19** 条经历及 **17** 条使用限制。未配置使用限制判定时，五个查询均安全返回空交付。启用现有判定插件的一题真实召回交付 **4** 条经历并完成原生复判，在线判定 **17** 次、召回 **11.35 秒**。继续区分限制生效和经历贡献，保持 Advanced 默认及最终留出。[原生回执和验证边界](benchmarks/advanced.md#原生-persona-复核持久化语义经历)

- `434c92f` 支持限制判定批次配置并发，24 通过 **304** 项 SDK/HTTP 测试和 **126** 项评估测试。真实同题 **17** 个判定请求逐项相同，并发上限 1→2 时在线召回 **8.51→5.40 秒**，其中一批模型返回不同结果，继续按需启用。固定同一限制、判定与排序后，Persona 保留／关闭经历均 **3/5**，原生 MemOS OSS 归档 **2/5**；LoCoMo 两份另外的公开历史两臂均 **1/2**，同题 BM25 归档也为 **1/2**。两项均逐题同分，保持 Advanced 默认。后续用真实行动任务验证可归因的经验和证据组对任务成功的贡献。[并发与经历复验](benchmarks/advanced.md#并发执行使用限制判定)

- `b4bf162` 在同一 Advanced 装配中复用长来源片段的 alime 全局短名单。24 同题三臂比较，FactCon 32K 三套各 **3/5**、agentmemory **4/5**；EventQA Advanced／关联片段／关联加短名单依次 **4/5、3/5、2/5**，BM25 **3/5**。262K 已完成 12 题固定排名离线复算，关联与短名单均交付 **10/12** 处参考字面。原生 100 题在 24 从空状态重跑两侧，默认保持冻结装配。[三方对照](benchmarks/advanced.md#长来源关联片段的全局短名单)

- `54dacd1` 增加组装余量补窗，保留所有原已选证据正文、顺序和配额。公开回放 EventQA 5/5、FactCon 262K 100/100、LoCoMo 24/24 均保留原交付。FactCon 参考字面仍为 **68/100**，32 道漏交中只有 5 道新增来源的全文含参考字面，窗口均未覆盖。EventQA 原生重答 **5/5** 对有效，两臂均 **4/5**，逐题一致。余量补窗保留选配。[配置与证据诊断](benchmarks/advanced.md#保留原交付并使用余量补窗)

- FactCon 32K 同题原生小样中，普通余量补窗 **2/5**、Advanced **3/5**、agentmemory **4/5**，候选相对 Advanced 0 胜、1 负。另做关联筛选余量离线回放，262K 参考字面 **68/100→72/100**，完整保留原交付，组装 P50 约 **403 毫秒**。保留默认。已核验的对照复用接入公开开发入口，真实五题评估用时约 **518→49 秒**。[消融与复用回执](benchmarks/advanced.md#仅筛选预算落选来源与复用-factcon-对照)

- `df23c9f` 给长文窗口重排增加查询聚焦，首尾和评分次数保持一致。24 两个合成主题用真实 alime 补到中段命中。FactCon 32K 原生五题等距三窗 **0/5**、查询聚焦 **1/5**、agentmemory **4/5**，历史常规重排 **3/5** 单列。保留选配及冻结默认。[配置与原生消融](benchmarks/advanced.md#重排窗口中保留查询命中)

- `b67a3ee` 支持关联选材后保留同一行的可见原文。24 离线复现 134 道原交付，FactCon 两个长度的 105 题与 LoCoMo 24 题的两臂交付逐字一致。EventQA 5 题均有交付变化，原生重答两个臂均 **3/5**，逐题一致。保留选配及稳定 Advanced。[原生复验及回执](benchmarks/advanced.md#关联片段保留同一行的限定语)

- 固定完整交付只把靠前证据交替放在上下文首尾，LoCoMo 六份公开历史 **11/12** 对有效，两臂均 **10/11**（1 胜、1 负）。LongMemEval-S 四份公开开发历史 **4/4** 对有效，两臂均 **3/4**。保持原交付顺序。[原生消融](benchmarks/advanced.md#固定证据的首尾交替呈现)

- FactCon 262K 单跳已独立复算 200 个原生判分，100/100 共同有效。原胜出装配 93/100，agentmemory 69/100，28 胜、4 负。32K 同一原 SDK 已完成 100/100 对，独立复算 200 个原生判分，原装配 94/100、agentmemory 83/100。排除一道重合题后为 93/99 对 82/99。两个长度各自来自一份公开开发历史。[原件、耗时及启动修复](benchmarks/sota-reference.md#原胜出配置的在线复验)

- FactCon 两档归档回查发现，历史装配的 13 道错题中 12 道已有参考字面入模，1 道在组装前漏掉。真实 alime 的全文分窗在相同预算下，262K 的参考字面交付由 6/8 到 7/8，32K 由 7/8 降到 4/8，保持冻结默认。在两份已触及历史的 56 道可精确匹配关系题中，有 5 道参考答案对应较小事实序号；其中 4 道候选返回了已入模且序号可见的最高版本。原生评分沿用原口径。[阶段回执](benchmarks/sota-reference.md#factcon-的真实候选分窗消融与版本核对)

- Travel 四组旧批次因组 137 的 Hy-Memory 后台形成输出截断而终止，无共同有效结果。按原定开发组隔离重跑 70、35、137。组 70 已复核 7/7 对及 14 个原生判分，Advanced 和 Hy-Memory 的 SPS、PS、SR 均为 0%。组 35 的 6/6 对及 12 个原生判分也已独立复核，SPS、PS、SR 两臂均为 0%。组 137 的一次隔离执行因原生工具调用连续超时退出。同配置重跑已复核 8/8 对、16 个原生判分，两臂 SPS、PS、SR 均为 0%。70、35、137 三组共 21/21 对，全部原生指标持平。组 137 的原生 Full Context 基础线已结算。8/8 份评分已独立复算，SPS/PS/SR 为 **50.00%/25.00%/0.00%**，相对两套记忆装配分别高 **50.00/25.00/0.00** 个百分点。使用官方 120,000 Token 基础线预算，保留原末步规则。组 40 的 5/5 历史胜出继续单列。[失败原件与隔离重跑](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 统一 Advanced 的 LoCoMo 前两份历史快照已独立复核 **74/82** 对有效，**62/74** 对原生 MemOS OSS **57/74**。与历史版对齐后，Advanced 的 **77/77** 道两轮有效题入模上下文逐字相同，三道判分变化均伴随答复变化。使用跨版本审计区分真实交付变化与原生重答波动。[版本对照](benchmarks/sota-reference.md#统一-advanced-公开复验的后续批次) 三个批次的 1,001 题阶段快照和 1,307 题最终复核均已归档。两份最终留出继续封存。

- LoCoMo 的 Counterparts 原生 Potion 和 Conan 变体均完成同一公开历史的 **19/19** 会话写入。三题原生复核 **3/3** 对有效，Advanced **2/3**、原生 Potion **2/3**、Conan **3/3**。Conan 已核验 **142** 条向量返回和实际 1,792 维索引。随后两份公开开发历史的 **18/20** 个有效配对为 Advanced **17/18**、Counterparts Conan **16/18**，差 **+5.56 个百分点**。评分入口、嵌入适配与写入网关已纳入仓库。余下六份公开历史按同历史题面去重后冻结 **120** 题。已独立核验 **120/120** 题，**115** 对有效，Advanced **97/115**、Counterparts Conan **101/115**，差 **−3.48 个百分点**，8 胜、12 负。12 道独负题中 5 道已完整交付标注原话，另 7 道漏交发生在条数上限。正式留出保持封存。[原生接线与复核](benchmarks/sota-reference.md#counterparts-原生写入与召回接线)

- LoCoMo 已在 24 核对 8 份公开开发历史及 1,307 题，并让原生 MemOS 检索与原版 Advanced 的候选归档并行。MemOS 前置检索 1,307/1,307 条均已复核题序、Qdrant、模型收件及正文摘要，在线召回 P50/P95/P99 为 2.79/3.58/4.40 秒。原版 Advanced 候选归档在跑，双臂答题、原生判分和共同有效数待结算。原生 120 题的 13 道异常题已完成双臂重答，其间取得 4 个共同有效配对，Advanced 4/4、MemOS OSS 3/4。统一入口复核原 120 题、原证据和补跑，分开保存两轮成绩。[运行与口径](benchmarks/sota-reference.md#原胜出配置的在线复验)

- LoCoMo 第三波 `conv-44` 的 123 题已评分并独立复核，共同有效 **103/123**，原 Advanced **89/103** 对原生 MemOS OSS **79/103**。三份公开开发历史合并快照为 **332/389** 对，**283/332 对 257/332**（+7.83 个百分点，45 胜、19 负）。首波保留原串行进程，已完成第二波为 **161/178** 对。剩余五份开发历史按完整候选归档依次派发，第四份 `conv-48` 为 191 题。最终 1,307 题入口复用分波检查点，2 份留出继续封存。[分历史结算与实际回执](benchmarks/sota-reference.md#原胜出配置的在线复验)

- LoCoMo 更新原生检查点为 **338/399** 对共同有效，原 Advanced **288/338** 对 MemOS OSS **263/338**（+7.40 个百分点）。24 从 `conv-48` 已完成的只读形成快照准备 **191/191** 份候选上下文，耗时 **140.01 秒**；48 道已同时落盘的原回执逐项一致，191 对均与原生 MemOS 回执通过预检。下一轮优先让候选准备和评分分开，已有批次沿用原协议。[运行与复算](benchmarks/sota-reference.md#原胜出配置的在线复验)

- `ecd000a` 把候选形成快照接入统一评估入口的 `--archive-for-native-answers`，支持 `--save-snapshots` 封存和 `--compare-from` 从副本重开。24 真实共享模型验证中，两轮 **3/3** 份候选交付逐项一致，恢复轮形成请求 **2→0**，CLI 墙钟 **27.19→17.70 秒**。119 项评估契约通过。该验收来自合成历史，公开开发的原批次继续用冻结协议。[命令与回执](benchmarks/README.md#原生-memos-对话配对)

- LongMemEval-S 已独立复核计划中 **30/30** 份完整公开开发历史，**29** 对共同有效，历史 Advanced 与原生 MemOS OSS 均 **24/29**，2 胜、2 负。第 23 份因 MemOS 长度上限无正文。第 27 份恢复后两臂均答对，原隔离数据库启动失败回执保留。Maasv 同 Qwen 的公开上下文重答继续单列。LoCoMo 四份完整历史已合并独立复核，**552/644** 对共同有效，历史 Advanced **473/552** 对 MemOS OSS **422/552**（+9.24 个百分点，85 胜、34 负）。两项正式留出继续封存。[LongMemEval-S 回执](benchmarks/sota-reference.md#longmemeval-s-原生对照准备) · [LoCoMo 回执](benchmarks/sota-reference.md#原胜出配置的在线复验)

- `a9deff7` 归因原生配对中的入模证据和实际淘汰步骤。LoCoMo 的 20 道 MemOS 独胜题和 30 道双方失分题共漏交 30 条标注原话，均因条数上限淘汰。两类题也分别有 8 道与 19 道完整交付标注。跨三份公开历史扩大条数上限，完整原话 **517/625→545/625**，原生两臂均 **5/6**。相邻原话辅助重排补回一条 LongMemEval-S 漏交证据，原生两臂仍 **5/6**。LoCoMo 两臂均 **6/6**。保持 Advanced 默认。[离线和原生回执](benchmarks/advanced.md#用相邻原话辅助重排)

- `6706f5a` 可将已选的派生证据和精确原话相邻交付。LoCoMo **0/435**、LongMemEval-S **114/120**、PersonaMem-v2 **101/109** 道开发题改变顺序，标注原话覆盖一致。LongMemEval-S 六题原生复验两臂均 **5/6**。24 的真实 HTTP 与 SDK 一致，撤回原文后派生事实同时退出召回；279 项 SDK/HTTP 和 119 项评估测试通过。继续选配，下一轮优先核对已交付事实的适用条件和变更，而非扩大入模量。[组装、延迟和答题回执](benchmarks/advanced.md#将已选原话与派生证据相邻交付)

- `2288c94` 让现有事实组装插件按 SDK、真实 HTTP 或召回触发的视图上下文中的明确属性筛选适用值。24 的 SQLite 回环通过，279 项 SDK/HTTP 和 119 项评估测试通过。LongMemEval-S 公开开发样本的独负题已完整交付两条原话，来源时钟与数据会话排列方向相反；120 道中有 12 道的标注来源会话存在这种倒置。产品保留来源时间和业务生效时间各自的语义。[调用方式](docs/guides/evolution.md#在召回组装时解析已入选候选的事实冲突) · [接入和原生诊断回执](benchmarks/advanced.md#按本次业务条件交付适用事实)

- `132dbab` 从同一引文提取明确业务有效期。24 同一 Qwen 的合成对照中，按实际应交付的来源核对，显式更正策略 **1/6→5/6**，单值策略 **2/6→6/6**。单值装配重开 SQLite 后六次 SDK 和真实 HTTP 交付一致，280 项 SDK/HTTP 和 119 项评估测试通过。LongMemEval-S 的 218 条标注原话没有匹配当前字面量格式，保留选配并单列对话任务适用边界。[有效期配置](docs/guides/formation.md#从同一引文提取业务有效期) · [真实网关回执](benchmarks/advanced.md#从原文形成业务有效期)

- `95264d6` 按谓词配置规范值和别名，在验证原话后归并更正值。冻结同一 Qwen 提案后，六个合成时点的显式更正来源匹配 **5/6→6/6**，真实 HTTP 与 SDK 重开同一 SQLite 档案后逐项一致。LongMemEval-S 的 120 道公开开发题中，17 道标注证据含当天、昨天或明天一类表达，表层扫描未找到直接声明为生效边界的实例。词表按需启用。[配置和复核](benchmarks/advanced.md#依据业务词表匹配更正值)

- `a11c081` 将已核验证据的业务有效期暴露给普通 SDK 和 HTTP 响应。24 从真实模型形成的 SQLite 副本复核六个时点、九条证据与三次到期拒绝，SDK 和 HTTP 一致。280 项 SDK/HTTP、119 项评估契约通过。LoCoMo 的 54 道已接触 Advanced 错题中，29 道已交付全部标注原话，8 道可逐字定位参考答案且首次出现位置中位数为第 3 条。优先核对已交付证据中的实体关系与适用条件，原生答题渲染按当前协议保持冻结。[接入与错误诊断](benchmarks/advanced.md#在普通证据中交付业务有效期)

- 在已交付证据中用模型筛选并保留原序，LoCoMo 两臂均为 **6/6**，LongMemEval-S 两臂均为 **2/3**。正文字符中位数分别从 **33,830→3,874** 和 **59,976→7,033**。模型筛选的墙钟 P50 为 **30.61** 与 **15.91 秒**，含共享准入。LoCoMo 参考字面已可见的八道错题中，三道找到直接支持目标关系的表述，另五道的命中涉及发言者、活动或断言强度。三道已知错题原生重答 **0/3→1/3**，来自同一历史。第四份公开开发历史结算后自动抽八题复验。保留 Advanced 默认。[原生小样、延迟与复核](benchmarks/advanced.md#从已交付证据中筛选回答所需材料)

- `da3885f` 可用多个精确原文区间保留相距较远的查询词。121 份冻结回放均复现原装配。相同字数下最多两个窗口让 Persona 7/87 道题多交付共 25 个引用，LoCoMo 24 题和 LongMemEval-S 10 题没有交付变化。七道变化题同预算原生重答均为 **4/7**，逐题一致。完整标注覆盖持平，策略保留按需启用。[回放与配置](benchmarks/advanced.md#保留长来源中相距较远的查询命中)

- `410ebc3` 允许独立设置每路候选数及入模条数。真实回放保留每路 640 项，将交付上限减到 24，**18/18** 个请求重现原检索、精排名单和交付前缀。LoCoMo、LongMemEval-S 各六题，两臂原生答题均 **5/6**。LoCoMo 大样本离线覆盖由 **445/521** 降到 **409/521**，LongMemEval-S 十八题维持 **32/34**。三道 LoCoMo 已知错题的等长前缀 **2/3**，模型筛选 **1/3**。保持 Advanced 默认。[配置、回执与验证范围](benchmarks/advanced.md#固定候选规模并缩短最终交付)

- `897caab` 复核 LoCoMo **385/453** 和 LongMemEval-S **12/12** 个原生共同有效配对的两侧逐字输入。LoCoMo 发言人通道在混合 SDK 的两臂均交付 **13/16** 条完整原话，九道交付变化题原生复判 **8/9→7/9**，0 胜、1 负。对 385 道题重建精排输入，76 条漏交标注都在前 160 名外，42 条排在第 161–320 位。扩大到 320 的真实召回中，LoCoMo 完整原话 **13/16→15/16**、P50 **681→995 毫秒**，LongMemEval-S 完整原话维持 **10/10**、P50 **1973→3521 毫秒**。两个任务各六个有效配对，原生重答两臂分别都为 **5/6**。保持现有 Advanced。[逐阶段证据与延迟](benchmarks/advanced.md#精排短名单与原话交付)

- `d47f269` 开放按配置补查未解决的自述冲突。在三份 LoCoMo 公开开发历史的 37 条已有冲突中，事实和原话锚点各 **74/74** 找到精确关系及另一端。15 个实际召回中，重排前扩展改变 2 份最终上下文，未新增冲突关系交付。原生重答为 **2/2→1/2**。仅使用交付后剩余预算时 15 份上下文全部原样。官方 Advanced 保持默认。[候选、组装及回执](benchmarks/advanced.md#允许补查未解决的自述冲突)

- 原生对话配对可通过统一入口 `scripts/eval.py --archive-for-native-answers` 准备 SDK 原文和模型收件，随后由原生入口结算两臂。24 使用冻结 Advanced 核对 3/3 份合成归档且没有答题或判分调用。LoCoMo 分阶段原生配对根据候选、MemOS worker 和原生答题的执行主机及冻结模型收件判定同环境。跨主机、缺少 worker 主机记录或重用候选答案的分步结果只作为开发准确率。更换候选装配时可显式复用同题、同历史、同预算及同模型的 MemOS 原生前置检索，两臂重新作答并判分。24 的快照从 199 份候选交付和 1,027 份前置检索核验了两份历史的 173 对交付，冻结 Advanced 的 LoCoMo 准备检查就绪。现有扩测继续原运行版本和回执。[分阶段命令和验收口径](benchmarks/README.md#原生-memos-对话配对)

- `4dcbbb3` 将同一异步运行器的共享准入改为队首轮询。24 独立对照的四槽容量和完成数一致，单轮文件锁尝试中位数 **277 → 67**，模拟排队 P95 持平。119 项评估测试通过。在途原生评估继续使用原检出。[准入验证与适用范围](benchmarks/README.md#原生-memos-对话配对)

- 24 的第一阶段长任务已接入现有两槽分时策略，从当前限额观测，按吞吐、P95 和主机压力试升或回退。第二阶段已完成共享 Advanced 的装配预检，四项沿用同一官方工厂、持久化规格、共用辅助模型和 48,000 字符、160 条证据上限。统一入口可用 `--candidate-freeze` 锁定实际装配、共享模型、网关及预算。四个隔离实例通过，错网关和错装配在写入历史前被拒绝。FactCon 32K 与 262K 已验证冻结题单、当前 Advanced 清单和原生 agentmemory 安装都可用，缺失竞品目录会在预检拒绝。Travel 复验可显式把两臂 Agent 超时锁定为历史协议的 300 秒，两条原生请求路径已在 24 核对。正式顺序仍为先完成原胜出配置的复验。[装配和调度回执](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 第二阶段 FactCon 262K 的 **100 道公开开发题**已在 24 用冻结 Advanced、同一个网关和共享 Conan/alime 完成原生 agentmemory 比较。独立复算 **199** 个原生判分。当前回执为 `phase2-factcon-sh262k-frozen-ajB189Ih/`，旧装配回执和正式留出继续保留。[`--candidate-freeze` 装配与运行](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 第二阶段 LoCoMo 已按同一份 Advanced 清单在 24 并行准备 1,307 道公开开发题。`47a8f5d` 支持验证并行归档中各历史的独立前缀，保留冻结题序和已完整归档才可评分的规则。24 从 438 份候选归档核对首份 **152/152** 个原生配对输入并派发评分。120 项评估契约通过。原有历史装配继续从各自的冻结任务打分。[独立回执](benchmarks/sota-reference.md#原胜出配置的在线复验)

- 原生对话双臂答题支持从同一冻结批次的原始检查点续跑。24 用五题真实 LoCoMo 原生收件保留非连续的两个已完成配对，另外三对走归档传输回放并复核原生判分，五题结果一致。篡改网关请求摘要会在发请求之前拒绝。已启动的冻结运行继续用原版本。[续跑命令及复核](benchmarks/README.md#原生-memos-对话配对)


- SQLite 在线版本复核改为同一读快照中的批量状态查询。24 在 LongMemEval-S、LoCoMo、PersonaMem-v2 共 14 份公开开发归档核对当前与历史两种模式，放行引用和顺序均一致。该阶段 P50 分别为 17.30→2.73、12.89→3.08、4.66→0.93 毫秒。端到端时延随各在线轮次另计。[配对回放](benchmarks/advanced.md#sqlite-批量复核版本与撤回)

- 可选 `json.records.compose` 先保留主要结构化字段，再用余量加入完整数组元素。Travel 两份公开历史 12/12 份原样回放通过，组 40 的历史请求交付 5→15 次且保留全部 5 份底稿，组 70 的历史请求交付 13→28 次、去重后的工具对 65→64 次且保留全部 7 份底稿。暂无原生答题收益证据，冻结 Advanced 保持原装配。[验证范围、配置和耗时](benchmarks/advanced.md#先保留主要字段再补充完整操作记录)

- `b17e86e` 增加按明确回复关系补证的选项，保持原交付前缀和已完整交付的交互。24 的 ALFWorld 24 个冻结请求中，完整交付的工具交互 **61 → 134** 次，原组装逐字复现。按变更顺序选取三局重新原生交互，两侧均 **2/3**。DBBench 五个开发请求交付逐条一致，Persona 的 118 份归档无可信回复字段。优先扩大有信号的真实工具任务验证，策略保留选配。[交付、原生回执及对照](benchmarks/advanced.md#按明确回复关系补齐执行证据)

- `0bdf346` 增加按明确发言角色与会话原序选取相邻原话的可选组装。24 上 Persona 的 118 份真实历史回放中，完整用户原话 **95/153 → 98/153**、助手原话 **102/153 → 104/153**。LongMemEval-S 41 份历史的完整原话均为 **67/76**。Persona 六题原生配对已独立复核，两侧均为 **5/6**，0 胜、0 负。选题只依据实际交付变化并排除此前两轮消融已用样本。Advanced 默认维持原装配。[配置与跨任务开发回放](benchmarks/advanced.md#按发言角色补齐相邻原话)

- 扩大 PersonaMem-v2 证据归因至同环境的 118 个有效公开开发配对。103 题可定位官方片段，153 条标注用户原话均已入候选，61 条因字符预算未完整交付。当前 Advanced 组装在相同旧候选上使用发言者预算后，完整用户原话 **95/153 → 125/153**，完整助手原话 **102/153 → 93/153**，六题原生配对 **3/6 → 2/6**。唯一负例补回标注用户原话的同时丢掉了标注回应。全局角色上限保留选配，优先验证有可信回复关系时的成组交付。[分角色覆盖和原生回执](benchmarks/advanced.md#118-份-persona-原话与回应的预算消融)

- `f7c6cfe` 为关联选材增加可选的起点分配。FactCon 多跳同历史的 24 题原始交付逐字复现，参考文字覆盖 **7/24 → 11/24**，四题所需关系最终覆盖 **6/11 → 7/11**。另七对原生重答均为 **0/7**，14 次响应中有 10 次到达官方输出上限。LoCoMo 八份历史的 24 题中，句级关联使完整原话由 **31/37 降至 1/37**，按起点降权未恢复覆盖。保留为显式选配。24 的 271 项 SDK/HTTP、108 项评估契约通过。[关联供给和原生复核](benchmarks/omni-protocol.md#关联候选按直接命中分配)

- `8cda1dc` 允许可选预算组装在已核验区间中寻找更短的原文窗口。24 的 269 项 SDK/HTTP 和 108 项评估契约通过。FactCon 多跳 12 题及已接触 Travel 5 个请求在原 48,000 字符预算下均逐字一致。6,000 字符压力下有 1/5 个 Travel 请求补进一条来源，正式协议原判和 Advanced 默认沿用原版。[交付回放和核验](benchmarks/advanced.md#在预算压力下缩短已投影的原文)
- `068afc5` 的 SQLite 批量向量计算在 24 的 LoCoMo、DBBench、LongMemEval-S 上用 11 个有效真实查询复算，双精度标量、批量双精度、批量单精度的候选及原文区间 **11/11** 一致。11 个请求各自 SQLite 检索中位数的中位数为 **269.43/51.08/34.54 毫秒**。合入后通过 270 项 SDK/HTTP、108 项评估契约。[精度、候选覆盖和时延](benchmarks/advanced.md#在真实查询和归档向量上复核-sqlite-批量计算)


- LongMemEval-S 补 MemOS OSS 同环境原生对照。24 已从 `26cd1c8` 归档复核冻结前缀的完整 46 个会话、470 条消息及候选入模正文，LoCoMo 的原生 MemOS 检索已完成 1,307/1,307。LongMemEval-S 在 24 的隔离 worker 已写入、召回，并用同 Qwen 重新答题和判分，1/1 配对共同有效，两臂各 1/1，独立复核通过，历史 Maasv 发布上下文重答、榜单 MemOS 云端和本轮原生 OSS 各自记录。[竞品版本、排程及原件](benchmarks/sota-reference.md#longmemeval-s-原生对照准备)

- 24 的 LongMemEval-S 开发轮完成 120 题。119 对共同有效，Advanced **105/119**，Maasv 发布上下文同 Qwen 重答 **109/119**，差 −3.36 个百分点。111 题前缀的六道独负有四道共漏交八条已入候选的标注用户原话，均受字符预算影响。固定排名和 60,000 字符，用已有发言者预算复算使完整原话 **188/202 → 198/202**。隔开早期和诊断历史的五道原生重答两侧均 **5/5**，保持 Advanced 默认。[终版回执与阶段归因](benchmarks/advanced.md#60000-字符前缀的用户原话漏交复验)
- LongMemEval-S 发言者预算的 20 题原生开发复验已独立复核。排除前缀、逐题定位及五题重答的 54 份历史后，20 对全部有效，两臂均 **20/20**，且均完整交付样本的 30 条标注原话。原开发池 120 题离线覆盖 **200 → 214** 条完整原话。默认保持原装配；后续关注仍有缺失的长期关联原文与执行轨迹。[同一变量的实测记录](benchmarks/advanced.md#60000-字符前缀的用户原话漏交复验)

- 原生独负题离线复核中，LoCoMo 的 9 题有 5 题已完整交付标注原话，剩余 4 条在条数上限落选。LongMemEval-S 的 7 题有 2 题已完整交付，余下 11 条在字符预算落选。两项用相同截窗配置复算 238 题的实际交付，未提高原话覆盖。逐项区分证据落选及标注齐全后的任务判断。[逐题回放和失败环节](benchmarks/advanced.md#从原生独负题定位证据落选环节)

- 交付补查支持沿已选画像关系取出前后父事实的逐字引文。24 在三份公开 LoCoMo 历史以 122 条真实关系逐条作为锚点，复核两侧共 244 条原话。原生三题的冻结交付未变，两个实际选中关系的请求都达到 160 条上限。插件保留选配，后续重点检查有交付余量及预先成组时的原生任务效果。[接入配置和配对回放](benchmarks/advanced.md#沿已选关系补交父事实的原话)

- 画像变更扩展器可按需把另一端事实交给重排和选材。24 对 85 条真实变更与例外的双向路径验证 **340/340** 个事实和原文锚点。冻结三题中，10 条已入模关系至少缺一端独立事实，这些事实实际均已进入原候选池。后续以同证据的时序和条件呈现复验选材后的判断，按原生得分决定组合。[候选和入模回执](benchmarks/advanced.md#让画像变更的另一端事实独立参与选材)
- FactCon 多跳 262K 开发轮尝试 100 题，99 对共同有效。长来源片段候选与原生 agentmemory 均为 **2/99**，2 胜、2 负，一题因竞品召回超时缺少判分。独立复核 199 个原生判分。两臂分别有 84 和 87 次触及原生 10 Token 输出上限。冻结上下文的五题简答格式检查两侧各从 1/5 到 2/5。继续定位必要关联证据的漏交。[原生结果与输出边界](benchmarks/omni-protocol.md#多跳-262k-的短答诊断)
- Travel 组 96 的末步收尾消融在 24 结算。完整组合和 Hy-Memory 都交付七份行程，SPS **37.91% 对 0.00%**，PS 和 SR 均为 0%，7 对来自同一连续组。复判 14 个原生分数。候选完成 18/47 个变更约束，竞品为 0/47。候选在线召回 P50/P95/P99 为 0.96/2.12/2.12 秒。回放修复 `2879376` 复原两侧 420 份真实模型请求，24 上 100 项评估契约通过。独立组、可比 MAGE 和无人工末步介入的产品验证待完成。[原生结果和请求审计](benchmarks/advanced.md#末步收尾的完整七人组结果)
- 24 的 Travel 历史回执已覆盖全部 30 个开发底稿。组 188 的独立底稿探针完成 5/5 对，完整组合 SPS **12.33%**、Hy-Memory **14.00%**，差 −1.67 个百分点，PS、SR 皆为 0%。两臂各 150 次核验收件，10 个判分复算通过。该底稿对应的 6 组、39 位旅客均登记为已接触，最终测试 8 份底稿、48 组、330 位旅客维持零接触。组 188 与组 96 同属末步专项诊断。[独立底稿与公平性核验](benchmarks/advanced.md#travel-底稿交付核验)
- Travel 组 96 的冻结重答只移除完全相同的只读工具批次。四份完整组合候选的变更约束由 **14/29 到 13/29**，Hy-Memory 唯一有实际输入变化的请求两侧均 **0/7**。独立复核 16 份答题、请求和模型收件。另在组 96 原始入模工具结果中定位到候选 47 项变更约束的目标实体，其中 29 项最终未命中。优先区分目标已出现后的条件判断和最终组装，保持默认。[终答去重及失分归因](benchmarks/advanced.md#终答前的完全重复工具返回消融)
- Travel 组 96 以已提交的原始草稿做约束复核。固定证据和工具记录，用四轮原终答重跑作对照，完整组合均 **7/24**、Hy-Memory 均 **0/24**。24 独立核对 16 次真实收件与判分，103 项评估契约通过。原生 29 个目标实体已出现的漏答中，11 项沿用底稿值，9 项选了其他值，7 项留空，2 项放错日期。以后续结构化变更决策和日期绑定区分这些错误。[草稿复核与原生失分细分](benchmarks/advanced.md#原生草稿复核与行程字段失分)
- Travel 组 96 双臂完成七轮日期和字段补丁。收件及原生判分独立核对 14/14，对照复用已核验的原请求重答。完整组合原校验 **18/47**，接受来自原工具表格行的实体证据后，同一批冻结提案为 **17/47**，Hy-Memory 均 **0/47**。五个此前被拒的提案能逐字回切工具行，四个给出了已有值，实际改动的一项退化。保留实验选配，后续把当前要求的解析前置到决策阶段。[结构化补丁回放](benchmarks/advanced.md#把终答变更绑定到日期和字段)
- Travel 组 96 七轮从当前请求提取逐字约束，绑定 53/53 个显式日期与字段，覆盖全部 47 个原生变更约束。固定原工具轨迹和召回，完整组合终答 **18/47 → 23/47**，5 胜、2 负，Hy-Memory 保持 **0/47**。两侧均为 0/7 整轮通过。24 复核 7 次提取和两侧各 14 次终答收件及判分，107 项评估契约通过。该组专项诊断保留原件，保持 SDK 默认。[约束索引与配对结果](benchmarks/advanced.md#从当前请求提取约束索引)
- `0f75db6` 统一共享模型下的官方 Advanced 工厂，并发保持相同插件和参数。`b8d5f80` 核对实际 SDK 设置与工厂摘要。组 96 首轮模型上下文中的底稿非空字段，Hy-Memory 为 **0/30**、完整组合为 **30/30**。同执行器 Full Context 在原生长上下文预算下完成 7/7 人，SPS **63.42%**，完整组合 **37.91%**，Hy-Memory **0.00%**，三者 PS、SR 均为 0%。24 独立复核 Full Context 182 次收件和 7 个判分。保留专项诊断口径，最强可比原生竞品待验证。[核验和回执](benchmarks/advanced.md#travel-底稿交付核验)
- 24 的 LoCoMo 和 DBBench 各 3/3 个有效开发配对使用同一官方 Advanced 配置指纹。LoCoMo Advanced **3/3**、Cachly 发布上下文重答 **2/3**。DBBench Advanced **2/3**、原生 SkillNudge + streamICL **3/3**。小样仅作为跨任务构造与协议验收。[构造、评分和回执](benchmarks/advanced.md#同一高级装配的跨任务验收)
- FactCon 多跳逐字回放 12 题，四道追踪题的相关事实都已进入原文候选，部分在关联片段筛选阶段丢失。把精排取 12 改为 24，完整参考文字从 5/12 到 6/12，五道另选题原生重答均为 0/5，十次都触及输出上限。增加跳数或启用相邻词对均降至 4/12。继续优先找回必要的中间关系及其更新版本，现有装配保持默认。[分阶段对照](benchmarks/omni-protocol.md#多跳关联供给与精排范围消融)
- 同一回放只启用关联片段多样性，四道追踪题的完整关系原话从 **6/11 到 9/11**，而另选五题按原生协议重答两侧均为 **0/5**。7 次触及输出上限，独立核验 10 份真实入模请求与判分。Advanced 默认继续沿用当前装配。[关联与答题消融](benchmarks/omni-protocol.md#多跳关联供给与精排范围消融)
- Travel 的三个反事实开发前缀用现有 `json.fields` 将前次完整行程从 0/3 提升至 3/3。相同 Qwen 冻结重答的变更约束，原摘录 12/20、字段替换 9/20、保留原摘录后追加 10/20，均为 0/3 完整通过。保留当前完整组合装配，下一步验证前人行程与当前约束的适用性。[SDK 交付与答题回执](benchmarks/advanced.md#连续组收尾与前次产物投影)
- Travel 组 96 已逐条复原 270 次原生模型请求。在同一批六个回放点中，仅禁用工具共 12 次均返回空正文；加入明确收尾指令后 6/6 生成可解析行程，0/6 完整通过。首两轮完整组合命中 10/17 个变化约束，Hy-Memory 命中 0/17。缺档的对照轮次保持空缺。新本地配对保留外部对照完整正文。后续独立执行完整连续组并分开报告协议介入前后，原生报告及 Advanced 默认保留原结果。[冻结消融和复跑](benchmarks/advanced.md#末步禁用工具和明确收尾的冻结消融)
- `bb1696c`、`29c8ec1` 接入从同一段原文提取明确新旧值的可选形成。24 用真实 Qwen 验证三例合成更正、条件保留、并行现值和假设性陈述，另有一条已经接触的公开历史在明确业务谓词后形成可追溯更正。七例首轮 14 次收件均正常，两个 SDK 版本各通过 266 项 SDK/HTTP 测试及 95 项评估契约。继续对不同历史验证谓词覆盖、误删及实际下游收益，保持 Advanced 默认。[形成与回执](benchmarks/fact-evolution.md#从更正原文形成可读事实)
- 24 的 Travel 完整组合对 Hy-Memory 新轮已有 7/7 对，1 个独立组，SPS、PS、SR 均为 0。14 次原生判分已复算，所有旅客两侧均在 30 步内未能提交行程。七轮记忆请求由本轮持久化库重建，六条长来源在索引跟上前交付原文，在线召回 P50/P95/P99 为 685.93/1,077.86/1,077.86 毫秒，同组各七次。下一轮优先检查工具循环和终止，再分辨行程内容质量。[原生交付和审计](benchmarks/advanced.md#组-96-七人原生对照结算)
- `bdd0c40` 在常规召回中接入可选事实版本解析。24 复核持久化 HTTP 的乱序输入、当前与历史值、重启和撤回，以及 265 项 SDK/HTTP 测试和 95 项评估契约。FactCon 单跳同一开发历史上的两道旧值误选题使用显式纠正关系，各自以原生评分从 0/3 改善至 3/3，100 题原生回执保持原判，Advanced 默认保持原装配。下一步验证从真实来源自动形成纠正关系时的误删及漏判。[配置与回执](benchmarks/fact-evolution.md#在常规召回中解析可见事实版本) · [原生答题诊断](benchmarks/omni-protocol.md#显式事实更正的答题诊断)
- Persona 冻结版 `a52c0e8` 已核验 119 份历史，118 对共同有效。Advanced 61/118、MemOS OSS 59/118，相差 +1.69 个百分点，12 胜、10 负、96 平。按用户重抽的 95% 区间 −5.93 至 +9.32 个百分点。第 89 份画像形成两次截断，无效原件保留。待补独立留出及最强可比对照。`1705567` 提供画像形成遇确认截断时按完整发言拆分的可选策略。24 在原失败历史以新配置完成形成、精确引文和原生判分，候选与 MemOS OSS 均为 1/1。该复验单列，拆分暂保持可选。[冻结回执与计分](benchmarks/sota-reference.md#24-冻结批次的缺口续跑)
- `3a6fd6b` 增加只作用于补查来源的 `supplement_filters` 及 `json.first_line` 原文投影。补充证据使用剩余预算、保留字符坐标，原组装与精确回读沿用既有规则。278 项 SDK/HTTP 与 119 项评估测试通过，24 上用真实回环核对 SDK、HTTP 投影和原始证据回读。101 条开发回放的原交付逐条一致，补查从 **0/101** 增至 **31/101**，共追加 38 条原文。三个未用于此前原生探针的开发场景独立复核，两臂均 **1/3**。后续优先验证观察的适用性，再决定是否扩大原生评估。[配置与验证](benchmarks/action-formation.md#在剩余预算中交付工具结果的原文首行)

- `37a5b0c` 允许按当前查询选择已交付成功示例的授权工具观察。101 条固定开发回放中，两种选法都在 31 条追加观察，数量为 35 对 38，25 条实际交付变化。三个后续原生场景的两种选法均为 1/3，独立复核 100 个动作。保持 Advanced 默认。[选择依据与回执](benchmarks/action-formation.md#按查询选择成功示例中的观察)

- `d652958` 将成功示例的工具观察作为可选 `action.observations.expand` 接入 SDK 和 HTTP，使用已有交付扩展点，仅消耗原证据用完后的剩余预算。24 已通过 277 项 SDK/HTTP、119 项评估测试，实际回环与直接 SDK 交付一致。用现行 SDK 重建 101 条公开开发轨迹的成功示例，原顺序和正文全部保留，新增交付 **0/101**。首 24 条中有 16 条因预算或剩余名额无法补交。三臂离线消融在 32 条开发轨迹中预留 5% 字符，使 24 条新增观察（40 条原始返回），预留阶段同时挤出 127 次原引用。3 个新开发场景的原组装、预留对照、预留加观察分别为 **3/3、2/3、3/3**，已独立重放九条轨迹及 129 个动作。下一轮优先验证保护现有证据的补查方案。[配置与回放](benchmarks/action-formation.md#在-sdk-召回中补交成功示例的原始观察)

- `026a0e8` 新增从成功示例回读指定原始调用与观察的 SDK 接口。24 用 ALFWorld 已复核的 40 条公开轨迹验证 27 份成功示例和 268 组调用及返回，13 条失败轨迹均未发布成功示例。权限收窄与反馈撤回各验证 27 次。只读首末动作组时，原文字符中位数为 1,415，完整组为 9,085。DBBench、Shell OS 的同一 SDK 读路径已另核对 139 组原文；ALFWorld 三组原生配对已独立重放 6 条轨迹和 68 个动作。只额外交付一条成功示例关联的真实工具观察，候选 3/3、公共前缀对照 2/3，1 胜、0 负。扩测另外 5 个开发场景独立复核为 4/5 对 3/5。两轮合计候选 7/8 对共享前缀 5/8，2 胜、0 负、6 平。两道胜题关联的历史观察属于不同任务；实际收益与适用性仍待跨历史验证，官方 Advanced 保持原组装。[回读和原件](benchmarks/action-formation.md#从成功示例回读原始工具观察)

- `1da067c` 允许补查多份已入模的成功示例，保留共同交付上限。24 回放 101 次开发请求，工具观察交付 35→41 条，12 次上下文变化。三局原生消融 **3/3 对 3/3**，独立核对 6 条轨迹和 62 个动作。原封存场景未派发，继续作为选配。[实际交付及原生回执](benchmarks/action-formation.md#从多份已入模的执行示例补查观察)

- `6e732c1` 允许已入模技能和失败提醒补查其引用的原始观察，24 的 **305** 项 SDK/HTTP、**126** 项评估测试通过。新扩展器对六份旧 ALFWorld 首轮请求验证两条可追溯观察提案。另独立重放 **101** 份历史交付并完成 ALFWorld 六个公开开发场景的三臂原生消融。完整原装配 **5/6**，预留预算及同预留加观察均 **4/6**，同题历史 SkillNudge **5/6**。对照确认追加观察没有补回固定预留丢失的成功案例。保持默认，继续验证可归因的适用证据与不挤出原交付的选材。[封存输入、判分和动作复核](benchmarks/action-formation.md#固定历史的观察交付三臂对照)

- 24 的 ALFWorld 标准开发轮 Advanced 12/20、SkillNudge + streamICL 15/20，40 条原生轨迹已重放。首批五局里完整组合 1/5，补工具返回 2/5，原文限量 3/5，同期原生对照各为 3/5。后续无题目重合的五局里，未限量完整组合和 SkillNudge 均为 4/5，限量组合为 3/5。两轮后续轨迹已逐步复核，原文限量保留为可选。[形成、组装和回执](benchmarks/action-formation.md#按原文条数消融组装)
- DBBench 在 24 用同 Qwen 和 Conan，正式 SDK Advanced 与原生 SkillNudge + streamICL 均为 4/5。核对 10 条轨迹与 40 个动作。Advanced 只交付原始证据，原生组合有 4 题注入示例。同题成功示例消融形成 4 条示例，交付 8 条示例与 10 条动作轨迹，Advanced 仍为 4/5，逐题得分相同，保留可选。[DBBench 对照](benchmarks/sota-reference.md#24-共享模型的原生-dbbench-配对)
- Shell OS Interaction 已在 24 完成共享模型五题配对，Advanced 和原生 SkillNudge + streamICL 均为 4/5。10 条轨迹从新容器复现终局判分，工具正文中的动态观察单独记录。共享行动评估统一 Qwen 记忆角色输出上限后，20 题连续开发前缀两侧均为 19/20，逐题同分。独立复判 40 条轨迹和 163 个动作，复现全部终局评分。Advanced 在线召回 P50/P95/P99 为 1.30/2.22/2.39 秒。[Shell 对照与复核](benchmarks/sota-reference.md#24-共享模型的原生-shell-os-interaction-配对)
- 24 的 FactCon-262K 单跳原生开发轮已复核 100/100 对。长来源片段候选 93/100，原生 agentmemory 69/100，差 +24 个百分点，28 胜、4 负。两侧共用 Conan、Qwen 及原生评分，候选使用 alime，独立复算 200 个原生判分。全部题来自一份已暴露的开发历史。24 已用同一装配启动 100 题多跳与原生 agentmemory 的配对。官方单跳和多跳 262K 共用逐字相同的历史，多跳只用于任务迁移验证。七道错题中三题的官方答案与题面最新编号规则冲突，其余覆盖旧值误选、答案截断和称谓断句。`9c5384d` 允许宿主在关联片段筛选中保留带句点的缩写。实际回放恢复一题的完整实体，三次配对重答均由错转对，七个控制查询交付逐字一致。该机制保持可选。此前三题基线仍单列。 [原生竞品入口与回执](benchmarks/omni-protocol.md#24-共享-conan-的原生-agentmemory-配对)
- 同一 FactCon 单跳题单，生成式选材 3/3、无选材 2/3、交叉编码选材 3/3，召回 P50 分别为 20.70、1.22、1.79 秒。LoCoMo 五题交叉编码选材 4/5，生成式选材 3/5，Counterparts 公开上下文重答与历史 Advanced 均为 5/5。保留短原文的装配在同题补回两条原话，正确数 5/5，召回 P50 为 0.54 秒。同一配置在 FactCon 因首轮选材后可见区间变短，三题的第二阶段均未调用精排，结果 2/3。`5457a18` 支持按已核验正文长度继续筛选，保持本阶段可用区间。同配置在 FactCon 恢复实际精排和 3/3，LoCoMo 为 4/5，五题入模上下文与上一轮逐字一致，独错题的回答发生变化。多跳双方均为 0/3。追加关联依据保留了原精排结果，离线复现六题后，多跳三题仍未补回参考文字，沿用旧 Advanced。[回执、时延与原话覆盖](benchmarks/omni-protocol.md#24-共享-conan-的原生-agentmemory-配对)
- 24 已验收 MemoryArena Travel 的官方数据、航班查询和环境重置。`03112d1` 接通跨进程生成准入，Advanced 对 Hy-Memory 已结算 1 组 5 人，SPS 11.43% 对 0.00%，PS 和 SR 均为 0。独立复核十个判分和两侧 217 次 Agent 收件。完整组合轮换组 96 的第二条来源共 152,254 字符，事实提取未在原生 MemoryClient 的 300 秒期限内完成。七位旅客尚无共同有效配对，Hy-Memory 的成品计划和运行原件保留于 `manual-Bl1X5O8E/run`。已验证四窗并行在 40 毫秒替身的受控形成回放中由 4.02 降到 1.10 秒，仍发送同样 97 次请求。真实 Qwen 单层形成实测 537.33 秒，仍超出 300 秒。在持久化 SDK 验证中，已提交但尚未形成和建向量的来源可直接读取，两个有词面命中的查询因全文超预算未交付。已有摘录回退使两题各交付一段精确原文，空授权和空白名单仍为空。 `b9def17` 的快速提交加 SDK 后台调度原生轮在 24 遇到 Hy-Memory 第三位旅客的形成输出截断，竞品写入返回 502，候选尚未启动。已隔离开发轮的单臂传输失败，并在 24 从空状态重新启动两臂。相同两份冻结观察通过真实回环后端验证了快速提交、后台游标和精确片段，长来源的写入和召回约 80 和 252 毫秒。双来源回放中，把超预算原文的截取提前到重排前，三个有命中的请求均同时交付短来源和长来源的精确区间，长来源的重排输入由 152,292 降至 1,638 字符。新版候选保留该装配以待真实任务复验。[长来源形成](benchmarks/advanced.md#长来源的并行事实形成)[原生对照及运行入口](benchmarks/README.md#travel-原生-hy-memory-对照)
- 24 的 Shopping 已核对 88 个商品库和索引文件。`d3dc8e6` 将原生购物 Agent、属性裁判和 SDK 记忆模型接入同一生成准入并按角色留存模型收件。Advanced 对官方长上下文的三个开发组共 18 步，PS 25.93% 对 37.41%，SR 均为 0。组 72 与 21 按同一评分器复评历史 MAGE，共 12 步，PS 37.08% 对 54.17%，两套历史执行环境分别保留。完整组合逐条写入轮遇原生购物环境连接中断，共同有效组为 0。批量写入轮三组已完，PS 15.74% 对长上下文 10.19%，SR 均为 0/3，独立复算 36 个原生分数并核对 42 份日志。冻结回放的 92 条来源及 18 份交付逐项一致，批量减少了形成和向量调用。[原生回执](benchmarks/sota-reference.md#shopping-按局批量提交原始观察)
- `800dbcd` 将等待索引的写入限定在本次提交序号。24 受控并发回放中，写入等待中位数从 148.55 毫秒降到 62.92 毫秒。后到的 64 条均可直接读取并由后续同步补齐索引，真实在线尾延迟仍待复测。[索引并发回放](benchmarks/advanced.md#并发追加时的索引等待边界)
- 24 已启动当前 Advanced 的 LongMemEval-S 120 题冻结公开开发轮，使用同 Qwen 答题与裁判、Conan/alime 和 Maasv 发布上下文，首对两侧均答对。现有预算重分配在 15 份冻结历史中将完整标注原话由 27/29 提高至 28/29，LoCoMo 的 118 道可复算题交付逐字相同。扩大到 41 份完整历史后，9 条未交付原文均因字符预算被排除。一次缩短至多四条长来源后，标注覆盖为 67/76，发言者独立正文预算覆盖 72/76。相同配置的 118 道 LoCoMo 交付逐字一致。原生重答均为 4/5，10 份入模请求及 20 次生成响应已独立复核。[本轮组装验证](benchmarks/advanced.md#同一字符预算下限制单个发言者的原文) 独立资产根可通过 `--remote` 搭配 `--root` 走统一入口，24 已完成真实预检。[对照进度](benchmarks/sota-reference.md#omnimemeval-对话) · [预算重分配](benchmarks/advanced.md#对话配对复用和预算重分配)
- `8148104` 使第一人称事实提取使用宿主配置的指代词，双语受控对照两臂各形成 5/5 条预期事实。24 的公开对话形成诊断发现模型将 `I` 输出为 `i` 时会漏收。`baff7ab` 仅对已配置的第一人称词使用大小写无关匹配，同一模型回执复算恢复 6 条，另外 2 条仍因原话缺少所提代词被拒。256 项 SDK/HTTP 和 87 项评估契约通过。[第一人称形成验证](benchmarks/fact-evolution.md#第一人称事实按稳定参与者归属)
- 24 完成 LoCoMo 的 120 题公开开发批次，116 对共同有效，冻结版 Advanced 99/116，Counterparts 发布上下文同 Qwen 重答 101/116。同一共享环境的原生 MemOS 已在 24 独立复核完整 120 次，107 对共同有效，Advanced 89/107、MemOS OSS 80/107，18 胜、9 负，来自 8 份公开会话。九道独负题中六道各有一条原话因交付条数上限遗漏。固定候选、排序和字符预算时，将上限从 160 提到 320，离线完整标注原文 143/171→156/171，五题原生重答两臂均为 4/4，另有一对因对照臂未生成可见回答无效。Advanced 保持现有装配。[对比与漏交诊断](benchmarks/sota-reference.md#omnimemeval-对话) · [条数消融](benchmarks/advanced.md#固定候选的交付条数复验)
- `1222353` 提供在固定精排预算中为后排强词法证据预留名额的可选装配。24 对两个面板额外历史的 19 个冻结开发请求复算，未新增标注证据进入打分名单。六对原生重答 LoCoMo 均为 3/3，LongMemEval-S 均为 2/3，维持 Advanced 默认。256 项 SDK/HTTP 测试和 85 项评估契约通过。[漏交诊断及精排对照](benchmarks/advanced.md#精排预算内的后排词法候选)
- 24 的 Persona 原生 MemOS 后端在 1,024 个文件描述符时耗尽。软上限提高到 65,536 后 API 恢复应答，原集合仍因 RocksDB 写入故障呈红色。`8477865` 在派发前核对集合状态。24 拒绝两个故障集合，且经同二进制的干净隔离库验收写入、回读和查询，85 项评估契约通过。原批次的异常回执保留，恢复后的 transport-only 配对单列，已在新后端启动真实受影响历史复跑。[故障与复核](benchmarks/sota-reference.md#24-冻结-119-历史的同环境公开开发复验)
- `f67f435` 将原生对话重答的答题和裁判分别计量，记录准入等待、HTTP 分位数和实际 Token。24 上 85 项评估契约通过。固定原证据前缀后补邻句，LoCoMo 十四道额外开发题的完整原文由 17/22 到 19/22，六对原生均为 5/6。LongMemEval-S 三份额外开发历史均为 2/3。原生分数持平，保持 Advanced 默认。当前 Advanced 的 LongMemEval-S 15 题开发对照已结算，14 对共同有效，Advanced 13/14 对 Maasv 发布上下文 14/14。24 行动任务复验仍缺原生数据和环境资产。[对话复验与计量](benchmarks/advanced.md#固定证据前缀后补入相邻原话)
- `0390c80` 和 `1de375a` 支持固定候选与字符预算的条数上限消融，按历史轮取原生重答并排除发现阶段的整组历史。LoCoMo 两份额外开发历史的 14 道可复算题，160→320 上限将完整标注原文从 17/22 提到 19/22，六道重答两臂均为 5/6，0 胜、0 负。LongMemEval-S 十题交付一致，Persona 的 41 个有效原生回执全部先触及字符上限。现有预算重分配在额外开发历史上未增加完整原文。维持 Advanced 默认。[交付条数复验](benchmarks/advanced.md#固定候选的交付条数复验)
- `ba2a7f0` 为对话原生 MemOS 开发对照增加可选的 Advanced 答题和判分复用。24 的五题真实历史回执确认原生请求、实际收件及判分一致；原来两臂实际需要 20 次调用，复用路径只为 MemOS 提交 10 次，运输回放没有访问网关。85 项评估契约通过。新版 LongMemEval-S 九题冻结诊断中，唯一独负题的一条标注原话在第 58 名因预算耗尽未交付。现有预算重分配将完整原文覆盖从 15/16 改善至 16/16，三道全部变动题原生重答为 2/3→3/3，1 胜、0 负。LoCoMo 五题复算交付逐字一致。继续保留 Advanced 默认，扩大同配置开发验证。[开发回执](benchmarks/advanced.md#对话配对复用和预算重分配)
- `0ecccb2` 将事实层独立选材升为 Advanced 默认。24 的两批 Persona 开发配对合计 15/28→17/28，2 胜、0 负。LoCoMo 三份历史交付一致，LongMemEval-S 原生重答两臂均为 3/3。新版 SDK 重放六份跨任务历史与已验证候选逐份一致，256 项 SDK/HTTP 及 84 项评估契约通过。新版 15 题 LongMemEval-S 原生开发对照已启动。在途 LoCoMo 及原生 MemOS 对照保持固定版本。回退选项为 `coverage_exempt_layers=()`。[默认装配和开发证据](benchmarks/advanced.md#advanced-默认启用事实层独立选材)
- `7e67417` 为来源投影增加可选的派生候选保留策略。24 五份历史的 SDK 回放与独立探针逐字一致，完整原话覆盖为 LoCoMo 5/6→6/6、LongMemEval-S 6/6→6/6。原生 LoCoMo 两侧 1/2，Persona 6/12→5/12。退化题的五条画像均先因同源覆盖延后，再因字符预算未入模。255 项 SDK/HTTP 测试及 83 项评估契约通过，Advanced 默认继续沿用现有组装。[来源投影保留派生候选](benchmarks/advanced.md#来源投影保留派生候选)
- `a168101` 增加冻结回放逐条漏交诊断。完整组合两份 LoCoMo 历史中，全量 alime 重排维持 5/6 完整原话，来源投影达到 6/6，原生重答 1/2→2/2，独赢来自问题发现题。稳定 Advanced 三份 LongMemEval-S 两侧均为 3/3。经共享 Qwen 准入完成的十二份 Persona 开发历史为 6/12→5/12。来源投影保持可选，继续验证保留派生候选的组合。[候选深度和来源投影](benchmarks/advanced.md#候选深度与来源投影)
- `07b6428` 减少证据效用组装的重复计算。24 的两份 LoCoMo 开发历史交替回放，10 次配对的证据顺序与全文一致，组装中位耗时分别下降约 16% 和 18%。继续比较组装策略对实际答题的贡献。[逐轮计时与复核](benchmarks/advanced.md#缩短证据效用组装时间)
- `49c2e66` 支持从持久化开发回执复现完整组合的证据效用组装。LoCoMo 已完成的首个历史中，替换为按排序装填与只关闭经历交付均改变上下文，三条标注原话继续全部覆盖，两项原生重答均为 1/1 对 1/1。24 上 254 项 SDK/HTTP 测试及 83 项评估契约通过。继续用不同历史检验组装收益，当前 Advanced 默认继续使用既有策略。[冻结组装消融](benchmarks/advanced.md#24-完整组合的冻结组装消融)
- 24 的 LoCoMo 原生 MemOS OSS 五题开发批次已独立复核，Advanced 与 MemOS 同为 5/5。120 题共享模型开发批已启动，原生 MemOS 对照等待同一题单的 SDK 原件。LongMemEval-S 与 Maasv 公开上下文同 Qwen 重答均为 3/3，Maasv 的写入和实时检索待复现。DBBench 与 OS 镜像已验收，正式根目录的运行环境和数据待迁移发布。[竞品回执](benchmarks/sota-reference.md#omnimemeval-对话)
- `112b127` 为在线向量查询提供可选等待上限。LoCoMo 公开 Counterparts 五题轮两边均 5/5，真实候选召回出现一次 301.40 秒长尾。4 秒截止的故障回放整次召回 4.39 秒，1 对原生重答两侧均答对。[SDK 回退与实测](benchmarks/advanced.md#24-在线向量查询等待上限与原生回退验证)
- `48c346d` 将冻结组装消融接到共享 Qwen 原生重答。LongMemEval-S 两道交付变化题两臂均为 2/2，已复核八次生成收件。保持现有 Advanced 默认。24 已核验 Counterparts、Maasv 的公开归档，启动 LoCoMo 同模型重答，随后接 LongMemEval-S。公开重答与竞品实时写入及检索分别验收。[事实交付再验证](benchmarks/advanced.md#事实交付消融的同环境原生重答)
- `decc052` 打通 24 的共享 Conan、alime、Qwen 和本地归档。LoCoMo 原生 3/3 对有效，Advanced 2/3、BM25 1/3。LongMemEval-S 原生 3/3 对有效，双方均为 3/3，327 条形成事实交付 21 条。两轮已复算 12 份上下文及原生判分。固定重排关掉 LongMemEval-S 的事实交付，完整原话覆盖维持 6/6。同题的 LoCoMo 完整组合已启动。最强同环境对照仍待验证。[成绩、延迟及回执](benchmarks/advanced.md#24-对话共享模型的端到端开发验证)

- 24 冻结 Persona 36 题比较现有选材和容量。64,000 字符把完整标注原话从 32/42 提高到 36/42，六对原生重答为 5/6 → 4/6。保持 48,000 字符并把 alime 重排上限从 160 提到 320，四条尾部漏交原话补回三条，原生重答均为 3/6。维持默认，并继续验证已有证据怎样支持正确推断。[容量与重排消融](benchmarks/advanced.md#区分交付容量和重排深度)
- `a8ddaaa` 支持冻结对话的原生答题与判分共用模型准入。24 借助隔离依赖完成 LongMemEval-S 五题和 LoCoMo 三题原生配对，原序和时间复序分别均为 4/5、3/3。正式根目录继续验收运行依赖，时间复序保持可选。[公开开发面板的原生重答](benchmarks/advanced.md#公开开发面板的时间复序预检)
- `4abef43` 在首次画像分类区分遗忘请求和独立自述。24 的同批形成核验将七条相关画像从 7/7 降到 0/7，四组普通自述对照均保留。三份完整历史重新形成和作答后，新旧 Advanced 均为 2/3，MemOS OSS 3/3。36 道开发题中 30 道精确定位官方标注，42 条用户原话都进入排序，10 条因字符预算漏交。已有窗口策略只补进一条原本答对题的局部原话。下一轮优先处理候选已覆盖时的交付缺口及证据齐全仍答错的情况。[形成与交付审计](benchmarks/advanced.md#24-从标注原话追踪画像形成和证据交付)
- 24 的 Persona 整段复序原生重答为 18/31 → 14/31。只原地复序已经相邻的原话改变 6/31 份上下文，这 6 题原生重答 2/6 → 3/6，唯一翻转题存在同输入判分波动。LoCoMo 120 题与 LongMemEval-S 119 题的离线复算没有改变标注原话相对顺序。维持 Advanced 顺序，优先定位偏好限定条件、反证和更正在哪一阶段漏交。[顺序消融](benchmarks/advanced.md#24-固定证据的消息顺序消融)
- `61108c7` 让 24 的远程预检同时检查原生路径与 CLI。九个面板中 Persona 通过。ALFWorld 和 EventQA Full 缺数据或工作进程资产，DBBench、OS、LoCoMo、LongMemEval-S、Travel 和 Shopping 缺解释器及其他输入。正式环境发布后推进原生小样。[逐面板预检](benchmarks/README.md#远程评估运行规范)
- `774b160` 为 Persona 同批原生对照复用完成的基础参照，验证 20 份历史零新增请求、扩样 31/31 共同有效且仅新增 22 次调用。Advanced 20/31、MemOS OSS 18/31、同预算 BM25 15/31、宽预算 Full Context 14/31。保留原件摘要和各对照配对区间，继续扩大同环境竞品覆盖。[三十一历史四臂复验](benchmarks/sota-reference.md#24-三十一历史的四臂复验)
- 24 在同一份 alime 分数上比较纯模型重排和等权融合初排。27/27 份基线交付逐字复现，54 次原生答题复核通过，两臂均为 16/27，融合 3 胜 3 负。与 BM25 的引用重合增加，原生答题未见净收益；共享重排装配保持默认。[重排名次融合](benchmarks/advanced.md#24-融合初排与交叉编码器的名次)
- `6afdacb` 在内置向量库确认本次可读空间没有分块时跳过查询编码。24 的 3 份真实 Persona 历史冷态查询由 3 次降到 0 次，冷态与补索引后的 6/6 对证据逐字一致，召回 P50 1.94→1.65 秒。在共享模型准入等待下端到端首输出中位数未改善，后续需用独立容量复验。253 项 SDK/HTTP、83 项评估契约通过。[冷态召回和流式首输出](benchmarks/advanced.md#24-空向量空间的首次召回和流式首输出)
- `ad469d4` 验证后台画像期间的 HTTP 原文可见、更正和撤回。24 同环境真实模型完成 2/3 份原生配对，后台写入 P50 15.80→1.17 秒，首次证据交付 17.54→3.69 秒，三臂答题均为 2/2。第 3 份超时后从持久化偏移只补 5 条向量变更，没有重做画像。正式默认调整需更大样本、独立资源负载与真实端到端首输出验证。[后台形成回执](benchmarks/advanced.md#24-advanced-后台画像与首轮可见性)
- 24 用原四臂快照做画像反向消融。20 对原生重答全有效，保留画像 12/20，重排前移除画像 11/20，重排 P50 基本相同。LoCoMo 与 LongMemEval-S 各 3 题固定排序复算中，禁止交付事实后完整标注覆盖均持平，LongMemEval-S 的四条完整原话改由原文承载。维持 Advanced 默认画像，后续区分画像形成位置、证据来源和实际答题增益。[画像反向消融](benchmarks/advanced.md#24-画像证据进入重排的反向消融)
- `18572bb` 在已有原生竞品批次上补跑并离线复核基础参照。首个四臂快照 20/20 共同有效，Advanced 12/20、同环境 MemOS OSS 9/20、同预算 BM25 11/20、宽预算 Full Context 9/20。Advanced 对 BM25 只多答对一题，继续按相同冻结历史验证复杂模块的独立价值和在线代价。[同题四臂对照](benchmarks/sota-reference.md#24-二十份同题的四臂对照)
- `2d7ce20` 支持可配置的在线重排等待上限。24 的四份公开 Persona 开发历史中，正常重排 4/4 逐字复现，注入挂起时全部约 4.01 秒取消并精确退回融合。原生重答 1/4→0/4，退化发生在真实长尾样本，故保留宿主按需配置。24 通过 251 项 SDK/HTTP、83 项评估契约，实际 HTTP 可经 TOML 设置并记录回退。后续在其他任务与更大的开发样本比较交付退化及线上超时率。[故障回放与判分](benchmarks/advanced.md#24-在线重排超时与融合回退)
- 24 对两个互斥的 Persona 开发样本完成共享 alime 重排上限消融。160→80 将重排 P50 从 1.57 降至 0.83 秒，原生重答 8/12→7/12，0 胜、1 负。正式共用辅助模型对照沿用 160，竞品批次的 302.50 秒单次召回来自 alime 的 300 秒读取超时后重试。冻结对照继续沿用原协议。[原生重排消融](benchmarks/advanced.md#24-persona-共享重排的候选条数消融)
- `8b4fc49` 在精确向量排名后才解析入围引用。24 回放四份 Persona 索引与大型合成库，136/136 对证据与分数一致，真实索引全范围 P50 降 1.5～5.4 毫秒；继续复验在线尾部和端到端时间。[索引回放与时延](benchmarks/advanced.md#向量排名后再解析入围引用)
- `7e3998d` 让仅保存引用的来源回读也标记当次正文。评估归档在临时候选出现后省略候选细节，允许留存的最终交付仍可复核。24 的 SDK 运行 248 项，3 项跳过，80 项评估契约通过。[留存行为](benchmarks/README.md#复核-personamem-v2-本地归档)
- 24 同环境十二历史批次已复核 12/12，Advanced 7/12、MemOS OSS 5/12，相差 +16.67 个百分点，2 胜 0 负。固定补窗策略改变 7/12 份交付，原生重答两侧均为 7/12，保持可选。[十二历史结算](benchmarks/sota-reference.md#24-十二份冻结开发历史结算)
- `17fcde7` 扩展可选的画像跨批比较。20 份公开开发历史的 511 条事实回放中，4,000 字符时新增 89 组比较，16,000 字符时输入不变。5/5 次新增组原生形成均完成并复核，共产生 0 条关系，保持可选。[画像形成消融](benchmarks/advanced.md#在已有可比较组时补入更相关的旧自述)
- `a52c0e8` 提供原生 Persona 长批次续跑。24 通过 79 项评估契约并冻结 119 份历史，目标至少 100 个共同有效配对。它覆盖公开开发题。官方 200 位用户中，167 位有旧实验记录、31 位属旧冻结面板、另外 2 位缺少未接触证据。继续分别推进完整官方协议与独立数据验证。[119 历史复验](benchmarks/sota-reference.md#24-冻结-119-历史的同环境公开开发复验)
- 24 的 PersonaMem-v2 八份开发历史全部通过同 Qwen、Conan 和 alime 配对及独立复核。Advanced 4/8，MemOS OSS 5/8，相差 −12.50 个百分点。前四份的四臂均为 2/4，含同预算 BM25 和宽预算 Full Context。已启动另 12 份历史的双槽开发批。[结算与对照](benchmarks/sota-reference.md#24-八份冻结历史结算及基础参照)
- 八份 Persona 开发历史上原排名补窗为 4/8 → 5/8，另十二份复测均为 7/12。24 逐字复算 LoCoMo、LongMemEval-S 各 3 题的原始交付。固定补窗没有改变 6 题的上下文。邻句候选改变全部 6 题，仍未提高完整原话覆盖。两项策略保持可选。[跨任务回放](benchmarks/advanced.md#用冻结候选检查跨对话任务)
- `3884d52` 区分直接原话与同版本派生证据中的逐字内容，`6d1e188` 区分原名次与重组名次。24 复核 6 对原交付，两条 LongMemEval-S 漏交原话在补邻句后仍超出剩余预算，现成区间覆盖、独立原文覆盖、长来源缩短均未提高实际完整覆盖。下一轮同时检查低排名互补证据和证据齐全的答题失败。[预算与排名诊断](benchmarks/advanced.md#区分候选原名次和重新分配名次)
- `5983adc` 让离线回放按标准 SDK TOML 实际装配组装器。两项对话开发小样共 6/6 对复现互补词邻接的直接构造结果。时间排序保持全部证据集合，改变 6 题顺序；先做同证据原生配对，再评估可能的答题收益。[组装配置与时间消融](benchmarks/advanced.md#用-sdk-配置回放组装与交付顺序)
- `0bb24c8` 将事实原文时间与业务有效期分开。24 在两份 LoCoMo 历史上复算 122 条已有具名事实提案，原文时间 0/122 → 122/122，正文、ID、引文及业务有效期一致。另冻结两项公开开发面板的 239 份同证据时间复序计划，LongMemEval-S 有 7/8 道标注齐全的历史错题改变了标注相对顺序，留待原生重答验证。[事实时间](benchmarks/advanced.md#事实的原文时间与业务有效期) · [宽面板预检](benchmarks/advanced.md#公开开发面板的时间复序预检)
- `4a89b5a` 已把 239 份时间复序计划接到原生答题和判分入口，LoCoMo 120 对及 LongMemEval-S 119 对均通过归档证据与协议预检。24 的小样原生配对已结算，后续完整产品对照沿用统一版本、同环境强对照及正式验收协议。[预检与原生配对入口](benchmarks/advanced.md#公开开发面板的时间复序预检)
- 24 的 Advanced 共享服务探针已核验 Qwen 形成响应、14 次 Conan 向量收件及一次 alime 重排。原生思考答题三次均达到输出上限但正文为空。冻结同一提示、关闭思考后获得一次有效答错；已提供两臂同步关闭思考的独立诊断入口。[原生配对准备](benchmarks/sota-reference.md#24-的-memos-原生依赖核对)
- 24 的 MemOS 原生竞品入口已从官方 Persona 数据独立冻结题单，验证 120 道候选和三份离线原生交互。Maasv 公开归档现在只用于相应公开上下文研究。Neo4j 5.26.6 已执行 Bolt 查询，Qdrant 1.15.3 已完成 1792 维向量写入与检索。已离线安装 136 个包，验证 MemOS 2.0.36 和三个分词器，首个同环境原生配对已独立复核，Advanced 与 MemOS OSS 均为 0/1。另三份冻结开发历史均完成独立复核，双方均为 0/3。八份互斥历史使用逐次生成审计。[24 依赖核对](benchmarks/sota-reference.md#24-的-memos-原生依赖核对)
- 24 的四历史上下文截尾诊断沿用同一证据顺序和原生评分。正文合计缩短约 76.08%，原交付和短前缀均为 0/4，Advanced 默认保持当前预算策略。[截尾诊断](benchmarks/advanced.md#24-对冻结交付做同序截尾诊断)
- 已交付证据的模型摘录初筛为 2/5 对原排序摘录 1/5。对齐实际摘录条数后为 2/4 对 2/4。五份冻结开发历史只移动首条证据，原序和候选均为 3/5。同一 Advanced 上下文开启答题思考由 2/4 到 3/4，本轮最慢 93.49 秒。当前优先验证原文已被召回但因字符预算落选的场景。[摘录和位置诊断](benchmarks/advanced.md#24-固定证据的摘录选择与位置诊断)
- 画像复核在 24 完成五份与规则调整样本无重合的 Persona 开发历史。5/5 对有效，Advanced 和候选均为 3/5，逐题持平。148 条提案保留 39 条，剔除项中 83 条明确要求停止保留，另 26 条继续核对误拒绝。离线复算完成，保留可选配置。[五历史复测](benchmarks/advanced.md#在其他历史上验证画像复核)
- 画像确认首轮在 24 对冻结的 77 条既有提案复核，42 条明确要求停止保留的提案均被剔除。三对原生答题均有效，Advanced 和候选均为 1/3。[画像复核](benchmarks/advanced.md#24-画像复核区分自述与停止保留请求)
- 24 对冻结的 PersonaMem-v2 三题做单轮模型补查消融。三对均有效，Advanced 和补查候选均为 1/3，补查找回一题遗漏的相关内容，召回 P50 由 103.62 升至 566.56 毫秒。继续保持 Advanced 默认。后续先核对证据能否归属于用户、是否保留适用条件及历史反证。[单轮补查消融](benchmarks/advanced.md#24-冻结-personamem-v2-的单轮补查)
- 24 的 Persona 原生三题中，Advanced 与长上下文均为 1/3，离线复核重建 133 条证据、6 次模型输入和 6 个原生判分。24 已验证 Docker 24.0.1 和共享辅助服务目录。该轮对照为 Full Context。[24 首轮和复核](benchmarks/sota-reference.md#24-首轮-personamem-v2-原生开发配对)
- 补录旧来源的场景画像回归在 24 的同输入同预算下由 0 条形成变为 1 条带反证的假设，三项场景测试通过。实际收益需要在带时间的跨会话历史验证。[场景回执](benchmarks/advanced.md#补录来源的场景画像形成回归)
- `8f8ee11` 将远程启动切到本机 Git bundle，额外 SSH 会话负责运行和令牌标准输入。在 24 的隔离回执目录 `manual-f2O68XXX` 已核对提交、干净检出和 `persona: ready`。该验收覆盖 Persona 依赖与启动链路。其他面板、共享缓存及历史回执的迁移验收继续进行。
- 24 已核对 DBBench MySQL 与 OS Interaction 的四个固定镜像 ID。镜像通过隔离验收。正式根目录的 Python 环境和数据仍待发布，随后分别做原生入口端到端小样。[24 运行依赖](benchmarks/README.md#远程评估运行规范)
- Persona 证据效用组装完成 8 题重答，7 对有效，两侧均为 3/7。`1b7d9c8` 的来源投影在原八份快照中增加 160 条原话，四份不重合的开发历史原生重答均有效，两侧均为 1/4。全历史诊断继续验证瓶颈。Travel 组 222 的 Hy-Memory 与 Advanced 对称关闭 Agent 思考后完成 7 位旅行者，两侧 PS、SPS、SR 均为 0，待迁移后复核原生提交。[组装与原生回执](benchmarks/sota-reference.md#共享辅助模型八历史结算) · [Travel 原生状态](benchmarks/sota-reference.md#travel-共享辅助服务恢复)
- `2ed7cda` 支持给 Persona 原生两臂启用同载荷的一次辅助传输重试。此前 Conan 超时的同一历史重新原生配对并独立复核，两侧均为 1/1，实际无辅助服务重试。MemOS 固定解释器的故障注入确认重发一次且向量请求字节一致，14 的 77 项评估契约通过。[对称重试回执](benchmarks/sota-reference.md#共享辅助模型八历史结算)
- Persona 共享模型轮的两次 Advanced 写入超时已从隔离副本补齐向量，复用原来形成的记忆并复核两侧判分。恢复轮 Advanced 0/2、MemOS OSS 1/2，原批次仍为 Advanced 3/6、MemOS OSS 5/6。Travel 的 Hy-Memory 原生臂返回长度耗尽且正文为空，未生成有效配对。`387445e`、`a97890c` 补齐辅助传输失败及生成结束原因的回执，两版在 14 各通过 76 项评估契约。[Persona 恢复回执](benchmarks/sota-reference.md#共享辅助模型八历史结算) · [Travel 原生状态](benchmarks/sota-reference.md#travel-共享辅助服务恢复)
- `7963248` 将预发 Ask-BI 的 Conan 向量和 alime 重排接入 14 的 PersonaMem-v2 原生对照。共 1/1 个有效配对，Advanced 1/1、MemOS OSS 0/1，双侧判分和模型收件已复核。`f012343` 已启动排除接入题的三用户开发配对，报告按完整历史隔离和实际收件结算。继续补同辅助模型的 MemoryArena 原生对照。[首轮回执](benchmarks/sota-reference.md#预发-ask-bi-辅助模型配对)
- `6a6de3e` 将共享 Conan 和 alime 接入 MemoryArena 的 Travel、Shopping 两个原生入口。Travel 的真实 HTTP 探针已验证两种模型收件，`7e79112` 已启动冻结快轮，留存两臂实际 Qwen 请求与返回模型。5fc0805 的后续分时日志同时展示目标上限、有效槽位和实际占用。继续完成原生结算与最强竞品对齐。
- 已将原生 Travel 工具轨迹接到 Hy-Memory 的 Chat 与 Working SDK；固定版本的真实 HTTP 探针验证了 Qwen 生成、Conan 向量和 Working 事实召回。`7435611` 将同载荷传输重试同时接到 Advanced 与 Hy-Memory，已启动同一原生任务的新配对。原生 Travel 基础对照首次遇到网关超时，已用可追踪的同请求重试隔离复跑。Persona 三题轮独立复核 2/3 对有效，Advanced 0/2、MemOS OSS 1/2。八题共享模型轮已独立复核，Advanced 3/6、MemOS OSS 5/6，两题在 Advanced 向量写入时超时。冻结交付的查询窗口消融缩短正文 34.42%，两侧均为 3/5。购物的 E5 历史开发轮已结算同一组六步，Advanced PS 2.78%，完整组合和长上下文均为 13.89%，组级 SR 均为 0。共享辅助服务的 Shopping 已开始运行，独立结算。Shopping 历史结账使用同一套官方评分器、Qwen 和商品库复评。统一商品标题后的同组复评，Advanced PS 35.56%、MAGE 66.67%，双方 SR 均为 0，六步有一个独立组。两方仍保留各自原生工具和采样。[复评回执](benchmarks/sota-reference.md#shopping-官方评分复评)
- `ec0bea7` 让同一 Advanced 配置直接比较成交回执注入。14 上冻结购物组六步中，对照逐字复现六份原始模型输入，候选将先前成交商品标识的文本覆盖从 13/15 提到 15/15。共享模型旧轮在 Advanced 写入阶段因向量连接断开而无共同有效组。`c025552` 启用同请求传输重试。新版共享模型消融已独立复核一个组六步，两臂实际成交一致，PS 均为 13.89%，SR 均为 0。[回放与原生运行](benchmarks/sota-reference.md#advanced-成交回执消融)
- `ecac649` 让购物原生运行和复核共享冻结资产校验。14 的 88 个真实文件首次低优先级校验用时 628.40 秒，重复核对为 7.83 和 8.74 毫秒。文件状态变动后重新计算摘要。
- `b60e566` 装配通用完整候选，`c031b9f` 让宿主工厂归档实际运行存储。`f4f6cf0` 修正无时间戳轨迹的形成，`6c1d110` 增加形成处理器与交付证据层计数。LoCoMo 三题完整组合和稳定 Advanced 均为 3/3。固定同一存储移除在线模型重排后仍为 3/3，召回 P50 从 4.53 秒降至 1.78 秒。两份历史的完整形成分别用了 1,138 和 962 次模型请求。[组合、运行命令及消融](benchmarks/advanced.md#完整组合候选与首轮配对)
- ALFWorld 中完整候选、稳定 Advanced、关闭独立事实及其引用链的候选均为 2/3。关闭该组后累计形成调用从 133 降到 22，局后形成从 397.80 降到 49.93 秒。另在 24 条 LoCoMo 原文上验证 `49c5e72` 的具名事实跨发言人批量提取，调用 23→3，事实 3→14。继续复验事实选材与下游效果。`f516019` 支持回放模型输出触顶后的拆批。
- `405dd45` 将在线召回拆到通道和流水线阶段，通过 SDK、HTTP 及 `latency.json` 查看。`d8fa3b0` 为新写入的 SQLite 向量采用双精度二进制存储。`6bdf24c` 在 14 对五份冻结 Persona 请求测得模型首个可见正文分片。受控后台形成期间已验证原文可见、更正及撤回。接下来在独立负载下同时测端到端首输出、读写分位数和后台积压。官方非流式评分保持原协议。
- `81259ff` 为进程内后台调度提供配置项 `max_concurrent_runs`。14 验证了满额时计划任务排队、释放名额后重新授权，以及前台提交与原文回读；真实模型负载下的端到端耗时继续测量。
- `ac4c37b` 将持久化向量读路径中的重复校验移出热路径。14 上相同二进制快照的索引检索 P50 为 1.35 → 0.74 秒，18 次实际证据交付完全一致。三份真实 Persona 请求从召回开始到首个可见正文的 P50 为 7.74 秒。继续在受控后台负载下复验端到端指标。
- `94d1e06` 在 SQLite 读取向量之前应用已授权引用白名单。14 上 244 项测试通过，合成快照的索引检索 P50 从 414.97 降至 4.15 毫秒。20 次交替复算的引用、分数、顺序和原文区间一致。[复跑证据与适用范围](benchmarks/advanced.md#按引用范围读取-sqlite-向量)
- `e72a135` 的引用链投影复用已形成的画像。Persona 首批冻结开发题从 4/8 到 6/8，随后八份历史的共同有效配对从 2/7 到 3/7，两批均未增加召回模型请求。继续独立留出与跨场景验证，保留官方默认装配直到证据充分。
- `f7bddfe` 提供 SDK 可选的持久化语义库、正文及 SQLite 向量索引，裸 SDK 默认仍为 InMemory。14 上 242 项 SDK 和 HTTP 测试通过，包含退出后重新打开三类存储。
- `5455846` 接通本地默认 Advanced 和三项对话面板存档，14 已关闭并复算 8 份真实交付。`e267c7b` 接入 MemoryAgentBench，`0c135e5` 接入 MemoryArena 的 Travel 和 Search，`efef7b2` 接入 DBBench 和 ALFWorld 连续轨迹。57 项评估契约通过。原生 EventQA 和 ALFWorld 各三题已核对持久化归档，Travel 小样继续运行。自定义及剩余交互装配的统一归档继续补齐。
- 组合原文区间覆盖和独立来源覆盖保留为可配置项。LoCoMo 两份完整历史的轮换复核中，标注原话覆盖 0/45 对 20/45，实际联合有效对照 15/22 对 14/22。现阶段维持 Advanced 默认策略。
- LoCoMo 的 68 条遗漏原话都在组装候选中。固定预算的融合对照覆盖 120 题，完整标注原话由 152/181 增至 154/181，仍保留为实验。24 题离线对照中，交叉编码器的标注原话覆盖为 29/34，RRF 为 31/34。两者均有 22/24 题交付全部标注原话，暂不晋升重排。PersonaMem-v2 的推荐版和 MemOS OSS 已有 100 对共同有效的公开开发结果，完整 120 题仍在推进。冻结的 LongMemEval-S 和 WebShop 继续按各自协议运行。
- [Advanced 与原生 MemOS 的同题开发轮](benchmarks/sota-reference.md#历史-e5-advanced-配对) 已完成冻结的 120 题并独立复核，118 对有效。历史 E5 Advanced 71/118、MemOS OSS 67/118，相差 +3.39 个百分点。两侧的辅助模型及答题时间有差异。共用 Conan、alime 的开发轮独立结算。LoCoMo 的 1,300 题、LongMemEval-S 的 240 和 450 题静态前缀已独立复算。跨会话任务的证据选材和后续实际答题仍是优先验证项。
- LoCoMo 的 86 道独负中有 62 道漏掉标注原话，相关会话均已出现。LongMemEval-S 覆盖优先版有 10/16 道独负已交付全部标注原话。`bfcf0bd` 支持从持久化版本复算派生证据与实际原生答题上下文，14 已在真实 LongMemEval-S 请求核验。`a4d1d60` 的联合重排在 LoCoMo 三题把标注原话覆盖从 2/4 提至 4/4，答对均为 3/3，在线召回 P50 从 242 毫秒升至 5,593 毫秒。继续验证更有区分度的开发样本及减少在线计算的方式。

恢复任务时核对用户最新指令、当前提交和真实回执。目标、优先级、关键决策或验收变化时更新本文件。实验明细见 [Advanced 评估](benchmarks/advanced.md)、[原生协议与配对](benchmarks/omni-protocol.md)、[最强可比参照](benchmarks/sota-reference.md)及[飞书进度](https://mk70znjkuv.feishu.cn/docx/ADylda8qUorAAGx1BCCc807anlh)。
- **已落地架构升级（2026-12-28，同步告知 `session-d129cfb0`）**：TS 引擎已完成「记忆分层（数据面）与注入投递（控制面）」彻底解耦（[storage.mts](typescript/src/storage.mts) `delivery_states` 表、[delivery.mts](typescript/src/delivery.mts) `assembleContext` + 三级裁决、[views.mts](typescript/src/views.mts) 可读 slug 文件名与 `hidden` 层过滤、[dreaming.mts](typescript/src/dreaming.mts) `dreaming.consolidate` 离线整理插件）。后续 TS 端研发新增层或投递策略时须遵循该数据面/控制面分离契约，不将可变投递状态写入 `MemoryRecord.claims`。
