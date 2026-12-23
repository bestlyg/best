# BestMemory 分级评估

[第八轮实测](#整套-quick-第八轮实测)在同一批题目上复用 75 条对照，**96/97 对有效，在线用时 1 小时 57 分 43 秒**。与[第七轮](#整套-quick-第七轮实测)相比，旅行以外的 11 项从 32 分 04 秒缩短至 19 分 49 秒，整轮却多用 5 分 21 秒。只做两项对话证据诊断用时 63.651 秒。旅行推荐版单侧已用 68 分钟，无法保证每轮在 30 分钟内结束。[第六轮](#整套-quick-第六轮实测)和[第五轮](#整套-quick-第五轮实测)分别用时 20 分 35 秒和 16 分 50 秒。各轮选题、生成长度、复用情况和服务器负载影响耗时。

[连续任务跨周实测](#连续任务跨周复用实测)覆盖 DB、常规 OS 和 ALFWorld 三条序列。两轮各 15 对有效，少用 215.323 秒。另用第六轮的 75 个固定历史对照做了[逐题复用检查](#固定历史的逐题复用)，同周 Standard 能复用其中 46 个。后者是离线核对，尚无 Standard 的在线耗时。

日常变更用 [evaluate.py](evaluate.py)。不指定档位时运行 L3，完整 Quick 需显式指定。历史报告的命令按各自提交执行。抽样量定义在 [tiers.json](tiers.json)，[分层取样和对照复用](evaluation_tiers.py) 由评测入口完成。该原生调度器的固定历史基线使用 `BestMemory.recommended(embedding)`、固定 Qwen、同一 E5、48,000 字符、160 条上限。完整历史、原生问题、工具交互、官方评分和双臂答题设置保持一致。只有开发档能显式启用[同会话复序实验](#同会话复序实验)。

## 本地评估目录
在仓库根目录运行 `uv run --no-project scripts/eval.py`，默认用官方 Advanced 在线评估 PersonaMem-v2 五道开发题。也可指定 `--candidate-preset recommended`、`--candidate-factory module:function` 或 `--candidate-config memory.toml`。显式的正式评估、研究回放和 SSH 调度沿用各自的协议。配置好 `MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY` 后可无交互启动。

本地使用官方预设运行 PersonaMem-v2、LoCoMo、LongMemEval-S 开发面板时，每份历史有自己的 `tasks/<panel>/history-<id>/`。运行时直接使用该目录的 `memory.sqlite3`、`vectors.sqlite3` 和 `bodies/`。通过数据库和 `layers.json` 可按精确引用追溯原文、正文及关联，`questions/` 记录双臂输入、判分和候选证据。Persona 的完整历史只写一次，各题以引用和追加消息重建对照请求。`configuration.json` 保存去凭据的实际运行配置与指纹，`status.json` 显示运行状态，`report.md` 链接到历史和逐题结果。无 `--output` 时用 `results/latest/report.md` 打开最近一轮。

LoCoMo 和 LongMemEval-S 的原生复核也会按精确版本重新读取 SQLite 和正文文件，重建实际送入答题模型的上下文及其请求指纹。这样可复核由当前 SDK 写出的多来源场景、画像及其他派生正文。整轮移动时，请保留逐题回执与 `tasks/` 的相对布局。请求级禁存证据继续只核对能够公开验证的判分及其状态。运行 `benchmarks/replay_screen_grades.py --run-dir <结果目录> --panel longmemeval-s` 可看到 `verified_archived_contexts` 和 `digest_only_contexts`。

LoCoMo 和 LongMemEval-S 对发布上下文的 Full 对话复测也支持官方预设与 `--local-archive`。入参沿用原生全量题单和已登记的发布包，归档覆盖实际执行的版本及答题输入。Full 复核使用 `benchmarks/replay_omni_contexts.py`，其中 `--receipt` 必须指向随 `tasks/` 同盘保存的原回执。留出、原生判分与共同有效分母要求仍按各自协议执行。

14 上的 LongMemEval-S 持久化开发轮，首题从运行时 SQLite 与正文文件重建全部实际交付，其中有 7 条派生证据。官方答题请求和判分独立复算一致，首题双方均答对。原件在 `$B/receipts/advanced-longmem-persistence-native-ylPCBsZk`，`first-persisted-proof.json` 摘要为 `7c957e3835e0ae0b3d87838b5717fa2cc4a4439f9d19c2f59e8ddc84bda8a2e4`。同一面板 500 道 Full 题已完成发布包、题序和持久化配置的启动预检，未重新答题。预检原件 `$B/receipts/full-dialogue-storage-preflight-1QwnqtFr/proof.json` 摘要为 `e7e3351891d3140815edb6ef51eced9ddbdbca60a897462846481ec70a50c9ee`。

持久化归档也接入 MemoryAgentBench 文档开发面板。原生文档块直接写入该历史的语义库，逐题保留原生编号上下文和答题请求。自定义工厂、独立 HTTP 候选及尚未支持的面板继续使用各自的存储和原生回执。

MemoryArena 的 `travel` 和 `search` 开发面板按完整轨迹建库。每次忆取保存记忆客户端交付的完整提示、证据版本和筛选过程。`trajectory.json` 把每组与原生动作、答案和判分文件连接起来。`db` 和 `alfworld` 开发面板在一条连续序列内复用同一库，逐局记录原生任务序号和注入后的首轮消息。只读审计会核对原生回执中的消息摘要。先后顺序、反馈时机和原生评分照旧。

```bash
uv run --no-project scripts/eval.py --tier quick --panels travel
uv run --no-project scripts/eval.py --tier l2-3 --panels alfworld
```

14 在 `efef7b2` 通过 **56 项评估契约测试**。交互归档回归验证了两条 MemoryArena API 轨迹互相隔离、关闭后从 SQLite 重建 3 次交付、查出原生轨迹文件被修改。AgentMemoryBench 回归验证了同步 runner 中的召回追踪、正文回读、首轮模型消息摘要与原生回执的对应。原生 `travel` 单组开发轮在 14 执行，回执目录为 `$B/receipts/local-arena-archive-native-cSCckS8w`。

原生 ALFWorld 三局开发轮已完成，Advanced 通过 2/3，SkillNudge 通过 1/3，配对 1 胜 0 负。在不同策略各自完成交互后，从候选归档回读 1 份连续历史、121 个持久化向量分块、75 条精确引用并重建 3 份首轮模型消息。单条开发序列仅用于检查原生接入和归档。回执在 `$B/receipts/local-agent-archive-native-OYq2eIcn/checkout/results/20261217-144507.969014-efef7b2`，`alfworld.json` 摘要为 `f648a9a2bb49aa95329e68980091bc04689044c70f7ae101b66fde97af454779`。

EventQA 小样已完成三道原生题，Advanced 与原生 BM25 均为 2/3。原运行同样留下了早期配置序列化错误造成的外层失败。用修正的核对入口复核原件，重建三份实际交付并核对三个历史库的 12,175 个向量分块。归档在 `$B/receipts/local-eventqa-archive-complete-7ItB5ao8`，`complete.json` 摘要为 `1cd6e0be8e92662b473676a1f7672ba74e0004d77766d88a16ff5d05213367c9`。

### 私有化部署的延迟口径

`latency.json` 与中文报告分别统计历史准备、交互结束后的记忆更新、在线召回、答复完成与原生交互完成。各阶段显示样本数、P50、P95、P99。历史准备按历史计数，包含形成和索引。在线召回包含本轮的检索、排序和证据组装。答复完成从开始召回计到取得完整模型答复，评分耗时单独留在原生回执。交互完成包括完成一次原生任务所需的模型和工具交互。

首 Token 只使用真实流式请求的首输出时间。目前保留官方非流式协议的面板显示未记录。后台模型调用及用量可用于规划容量，产品选型优先比较任务效果、泛化和在线响应。跨阶段耗时分别观察，比较后台负载时要同时记录在线尾延迟和更新可见性。

测量模型网关的首个可见正文分片时，可对已允许留存的 Persona 候选答题请求运行独立流式探针。沿用归档的模型、实际提示和生成参数，`MODEL_ENDPOINT` 与 `BEST_MEMORY_API_KEY` 从环境注入。探针只保存请求摘要、分位数和失败类型。测量覆盖模型请求到首输出及流结束，不含召回，也不计入原生评分。

```bash
uv run --extra evaluation python benchmarks/probe_answer_stream.py \
  results/<run-id>/tasks/persona/history-*/questions/*.json \
  --output results/<run-id>/answer-stream-latency.json
```

14 用已有的 PersonaMem-v2 Advanced 五题真实回执复算阶段分位数，作为仪表验证。在线召回 P50/P95/P99 为 464/644/644 毫秒，从召回开始到答复完成为 7.48/13.88/13.88 秒。五份历史的形成与索引准备为 87.21/113.46/113.46 秒。官方非流式协议未记录首 Token。原件在 `$B/receipts/online-latency-phase-validation-ovLXqP12`，57 项评估契约测试通过。小样测量只用于确认统计边界。

独立流式探针对这五份持久化 Advanced 请求重新调模型，沿用原始请求的设置和已开启的思考模式。5/5 次均完整返回。网关至首个可见正文分片的 P50/P95/P99 为 7.78/22.02/22.02 秒，流结束为 8.94/22.69/22.69 秒。探针保留摘要且不计入原生评估，也未同时测在线召回。回执在 `$B/receipts/persona-archived-ttft-yKcGu2ea/probe.json`，摘要为 `9e1e16726496e404bb3560db79b8364af40998a3bd737d4a8ae2df8dd37d1982`。

另用相同冻结档案中的前三份历史，在 14 重新打开 SQLite 和正文并实际调用 SDK 召回。三次均核对了精确证据版本、渲染后的上下文和完整的答题请求，再通过相同的 Qwen 设置进行流式回答。SDK 召回 P50/P95/P99 为 436/506/506 毫秒。从召回开始到首个可见正文分片为 7.74/20.33/20.33 秒，到完整输出为 10.31/22.43/22.43 秒。本次没有单独控制后台并发，样本用于验证端到端计时和分析占比。原生评分不使用这些流式回答。回执和复现脚本在 `$B/receipts/persona-native-recall-to-stream-847MQbYN`，`timing.json` 摘要为 `71167239ec10ac1d775cd907d27e4244378f52cf807a89d71e529e75b61b01a5`。

用受控模型挂起一个后台画像处理器，确认 `WaitFor.ACCEPTED` 提交后的原文可以在授权空间召回。更正提交后只交付新版本，撤回提交后即刻隐藏，处理器恢复后仍保持撤回。验证覆盖一个来源的三个版本和另一个空间的越权读取。回执在 `$B/receipts/raw-freshness-inflight-81j1nY9P/probe.json`，摘要为 `9db68d18fb6be4f3bbf9c5db48aedb884a0e797afedb5fd6762faff49c20efff`。这里验证了生效顺序，后台真实并发负载下的延迟仍待测量。

EventQA 原生三道请求的在线召回 P50/P95/P99 为 6.12/9.51/9.51 秒。旧回执的准备、答复完成和首 Token 保持缺失。随后用 `405dd45` 在 14 打开同三份 SQLite 快照，各回放三次。9/9 次的证据顺序、区间及最终上下文摘要与原生回执一致。SDK 和 HTTP 测试 242 项、评估契约测试 57 项通过。下表各阶段单位为秒，通道可能并发，各行分位数不可相加。

| 阶段 | P50 | P95 | P99 |
| --- | ---: | ---: | ---: |
| 完整召回 | 3.574 | 4.836 | 4.836 |
| 持久化检索 | 3.526 | 4.722 | 4.722 |
| 向量通道 | 2.876 | 4.140 | 4.140 |
| 词法通道 | 0.506 | 0.813 | 0.813 |
| 证据解析 | 0.034 | 1.115 | 1.115 |
| 组装 | 0.00037 | 0.00066 | 0.00066 |

回放未发起形成或答题模型调用，分位数只用于定位瓶颈。三份不同历史不足以估计生产尾延迟。原件、回放脚本和阶段明细在 `$B/receipts/eventqa-online-stage-replay-4rkHDeHG`，`replay.json` 摘要为 `835f2dce50d74bb5207185cbfcbdef92ecce84dc9034f2f319a4ab8b16be2a2c`。

在同一提交重放这三份历史，进一步拆分向量通道。9 次实际 SQLite 检索 P50/P95/P99 为 2.282/3.451/3.451 秒，查询编码为 0.256/0.348/0.348 秒。优先验证持久化向量扫描的表示和计算开销。分段回放在 `$B/receipts/eventqa-vector-phase-replay-Vl7YBzaA`，`replay.json` 摘要为 `11a39edfc33f186c8d8d50460e4cde00aa6abc0a62dc7d042825e1b06febd49f`。

`d8fa3b0` 在 SQLite 写入时存储精确双精度二进制向量。14 上用实际 SDK 交替读取同三份快照的 JSON 和二进制副本，各测 9 次。18/18 次的向量候选分数、顺序、证据区间及交付上下文完全一致。索引检索 P50 从 2.32 秒降到 0.80 秒，完整召回 P50 从 3.19 秒降到 1.67 秒。完整召回 P95/P99 为 JSON 9.45/9.45 秒、二进制 3.42/3.42 秒，受共用服务器负载和样本量影响。结论限于这三份文档历史。SDK 和 HTTP 测试 242 项、评估契约 57 项通过，其中包括同一个库里两种格式共同查询。回执在 `$B/receipts/eventqa-production-vector-ab-H2UUqIka`，`replay.json` 摘要为 `b5c1d3e0d753ebaf181eb6c7e10d33a037ae6c4b4695843a6950fadfdffe5bc6`。

`ac4c37b` 去除了读取 SQLite 分块时重复执行的模长计算，并在排序过程中只保留分数及原文坐标。向量写入时校验，余弦打分时核对实际维度和模长。两臂使用相同的二进制快照、查询与 SDK 流水线，交替运行旧版与新版向量检索实现。14 上 18/18 次交付的候选分数、顺序、证据区间和最终上下文完全一致。新版索引检索 P50 为 0.74 秒，旧版为 1.35 秒。完整召回的 P50/P95/P99 从 2.44/3.27/3.27 秒降到 1.63/2.69/2.69 秒。三份独立历史各回放六次，适合定位处理开销。SDK 和 HTTP 测试 243 项，评估契约 58 项通过。原件 `$B/receipts/eventqa-vector-validation-ab-540uKBtL/replay.json` 摘要为 `8e1c259d7a994412c8433ccbb278991d9125adf7abdf7f2d9f602071915c96a3`。

```mermaid
flowchart LR
    A[本地评估入口] --> B[原生任务适配器]
    B --> C[每份历史独立的 BestMemory 实例]
    C --> D[SQLite 原话与语义版本]
    C --> E[正文文件]
    C --> F[SQLite 向量索引]
    B --> G[逐题请求、候选和判分]
    D --> H[本轮报告目录]
    E --> H
    F --> H
    G --> H
```

运行结束后，可从仓库根目录用同一个评估 Python 环境只读复核。脚本重新打开每份 SQLite 库，核对向量所属的空间、交付版本及原文关联，从正文存储重建带精确区间的上下文，并与题目回执的正文和摘要比对。

```bash
PYTHONPATH=src:benchmarks "$HOME/best-memory-eval/venv/bin/python" -P \
  benchmarks/audit_local_archive.py results/latest
```

14 用 `5455846` 运行原命令，默认 Advanced 的 5/5 道 Persona 题取得有效配对。另用显式 Recommended 验证 3/3 道。两个运行目录分别关闭后，`889d5f2` 的只读审计重建了 5 份和 3 份实际交付上下文，核对 1,848 和 1,023 个持久化向量分块。Advanced 还生成了 106 个派生正文文件，形成调用 15 次。扫描两轮的 198 个文件未发现运行密钥，`results/latest` 可打开最新报告。该小样用于接入验证，Advanced 正确 2/5、对照 3/5，Recommended 正确 2/3、对照 2/3。

14 运行根目录为 `$B/receipts/local-archive-native-WLCG2W9V/checkout/results`。Advanced 为 `20261217-141801.105861-5455846`，Recommended 为 `20261217-141801.096937-5455846`。关闭后的独立核对在 `$B/receipts/local-archive-persona-complete-1tYI578A`。

LoCoMo 的同一路径产生 3/3 个有效原生配对，Advanced 2/3，对照公开 Cachly 上下文 3/3。原轮的外层汇总把内存中的元组与回执中的 JSON 数组比较，因而记录 `ValueError`。`1789721` 在生成配置快照时统一 JSON 结构。用原始回执复核修复后的合约、原生汇总和生效装配，未重调模型。只读审计从两套历史的本地数据库重建 3 份实际交付，核对 1,364 个向量分块和 480 个交付版本。14 回执为 `$B/receipts/local-archive-contract-recovery-yQqPuWLm`，54 项评估契约测试通过。

### 用真实 SDK 装配运行开发对照

PersonaMem-v2 的原生开发入口支持先进装配、宿主工厂和 SDK TOML。以下三种运行各自和完整历史对照，使用相同的 3 道分层开发题、原生选项、判分规则和模型参数。先配置 `MODEL_ENDPOINT` 与 `BEST_MEMORY_API_KEY`。

```bash
python3 scripts/eval.py --remote USER@HOST --tier l2-3 --panels persona --rotation profile-dev-v1 \
  --candidate-preset advanced
python3 scripts/eval.py --remote USER@HOST --tier l2-3 --panels persona --rotation profile-dev-v1 \
  --candidate-factory examples.evaluation_candidate:build
python3 scripts/eval.py --remote USER@HOST --tier l2-3 --panels persona --rotation profile-dev-v1 \
  --candidate-config /path/on/host/best-memory.toml
```

使用 `--remote` 且省略候选选项时沿用推荐装配。去掉 `--remote` 会使用本机已准备的评估环境。远程 TOML 路径指向 14 上的文件，工厂的 Python 模块需要存在于已推送提交或运行环境。工厂接受三个关键字参数 `embedding`、`model`、`config_file`，返回尚未启动的 `BestMemory`。[宿主工厂示例](../examples/evaluation_candidate.py)展示注册依赖、替换策略和传入配置文件。可以在同一入口配置多个正常的 SDK 插件。宿主工厂只收到部署依赖，按 SDK 的正常方式处理配置和环境，候选从适配器获得获准的原始历史及问题。宿主提供的持久化后端需保证历史之间的状态隔离。

会话证据候选可通过 `--candidate-factory examples.evaluation_candidate:session_evidence` 启用。它复用 SDK 的全文、向量、关联片段、模型筛选和同会话证据组装插件，无写入侧处理器。宿主按照正常 SDK 契约传入 embedding 和模型。附加 TOML 时，工厂将覆盖合并到自己的基础装配中，仍通过插件配置校验。应用也可直接导入同一个工厂，通过 `async with` 启动后使用 `.engine`。使用历史筛选响应复核时，应核对筛选输入摘要和实际交付原文。在线结果还受宿主模型的生成预算影响，正式比较须记录实际生成设置。

14 在 `7ac717b` 用轮换号 `session-evidence-general-dev-v1` 跑 PersonaMem-v2 的 3 题开发小样。候选答对 1/3，原生 Full Context 答对 0/3，覆盖 2 名开发用户。实际形成调用为 0，召回模型调用为 3，答题调用各 3。召回 p50 为 1,188.38 毫秒，总耗时 174.563 秒，六项原生判分均已离线复算。回执在 `$B/receipts/session-evidence-sdk-u5CDIYbz/l2-persona`，审计文件 `l2-persona-audit.json` 的 SHA-256 为 `13ec1acfe280d5d7a6b032a8884e3af8696af2df6ac680968456fd7691ae6de4`。[同一工厂的 FactCon 交付复核](memoryagentbench-factcon-session-compose-transfer-report.md#标准-sdk-装配重放)覆盖全部 100 题。两项结果分别衡量新答题小样和同历史的交付复现。

同一工厂、提交和轮换号的 LoCoMo 小样有 3/3 对有效。候选为 1/3，cachly 公开上下文以同模型重答为 2/3，候选 0 胜、1 负、2 平。两面板生效装配摘要均为 `da1461ee5c094b5ddf5cd68771fd82a4108fc7c312b7f9a8ce315ff0f9829b57`。LoCoMo 候选调用 3 次模型筛选、3 次答题和 3 次裁判，召回 p50 为 2,487.05 毫秒，总耗时 444.310 秒。六项原生判分已复算。回执在同一目录的 `l2-locomo`，审计文件 `l2-locomo-audit.json` 的 SHA-256 为 `e7019172d9dc232a1b76c9fc6b33b260faec3ae5ab47c891b39d179f99ab80ff`。两个小样使用各自的对照，当前继续将此装配作为可选配置。

确认接入后，可以将 `--tier l2-3` 改成 `--tier dev-pool`，显式选择完整冻结开发池。PersonaMem-v2 为 120 题，DBBench 为 151 道连续任务，常规 OS 为 150 道连续任务，ALFWorld 为 120 道连续任务。运行量以上述题池为上限，有效配对按最终回执结算。独立验证和官方全范围仍按正式规程执行。

`advanced` 随读入历史同步运行 `profile`。`evolution`、`episodes`、`skills` 和 `lessons` 已装配，其执行取决于宿主为对应的真实事件配置的触发方式。候选回执核对实际装配，记录构造方式、插件实现摘要、配置摘要、预算及处理器。插件选项只写摘要。报告分别列出宿主模型的形成、召回与答题调用次数。使用自己模型客户端的宿主插件需自行归档额外调用。自定义开发轮独立运行对照和召回，默认重新编码正文。

Persona 原生分数可通过同版本检出的 `benchmarks/replay_persona.py --run-dir RUN --root ASSETS --output AUDIT.json` 逐臂复核。本命令重建官方题单、选项和评分，模型生成与记忆形成使用各自原始运行回执。

AgentMemoryBench 的 DBBench、常规 OS 和 ALFWorld 可用相同选项，指定 `--panels db`、`--panels os` 或 `--panels alfworld`。两侧从原生开发序列的空状态开始，保留用户消息、助理操作与工具返回。候选按正常 SDK 写入流程形成，回执保存形成请求摘要和响应，续跑只重放已完成轨迹的形成响应。当前序列回放要求同步触发。基准评分字段不会当作候选输入。原生对照继续用 SkillNudge。用 `replay_dbbench.py` 可逐个动作重建合成数据库任务和原生判分。 DB、OS 和 ALFWorld 的新候选回执按任务列出实际完成的具名处理器、提交条数，以及每次召回交付的层和有序引用摘要。即使处理器没有发布记录，也会计入完成次数。候选报告汇总处理器和交付层，形成或召回模型调用仍单独计数。

ALFWorld 可使用 `--candidate-factory examples.evaluation_candidate:execution_lessons`，沿用宿主从官方 Session 收到的最后一条环境奖励。只有绑定了完成插件并存在明确的二元回执时，适配器才登记独立结果来源并调用 SDK。SkillNudge 在此原生配置对照中也收到原先可见的环境奖励。DBBench 和 OS 当前只登记原始请求与工具交互。`replay_alfworld.py` 按原生轨迹核对环境奖励、动作、工具返回和最终评分。

LoCoMo 和 LongMemEval-S 通过 `--panels locomo` 或 `--panels longmemeval-s` 复用同一候选接入。两套任务沿用 OmniMemEval 回答及裁判。MemoryAgentBench 继续使用其原生分块、题面和各项评分，文档块保留为来源，不赋予聊天发言人身份。宿主插件可能交付派生或临时证据，回执只保留候选的交付摘要和引用，不写入这些证据的正文。`replay_screen_grades.py` 可以复算两套框架的官方判分，候选的答题上下文无法只靠该回执逐字重建。

MemoryArena 可用 `--tier quick --panels travel` 运行一个完整旅行开发组。SDK 在每条轨迹独立创建，接收原生行程中的每次观察，候选上下文按 SDK 的交付顺序包装。官方规划器和评分器仍运行原生任务。Search 可用 `--tier quick --panels search` 运行一个完整渐进搜索组，或用 `--tier dev-pool --panels search` 跑冻结的 110 组开发题。显式传入候选配置，逐步沿用原生 Agent、搜索索引、同版裁判和完整答案规则。汇总按共同有效组分别显示最终成功率和组内进度，`replay_screen_grades.py --panel search` 可用原生日志复算。Search 仅显式选择时派发。Math、Shopping 和各套 Full 轮次继续使用冻结入口。旅行候选可用 `replay_travel_screen.py --run-dir RUN` 核对原生轨迹、请求摘要和评分，候选提交的是证据摘要，复核无需重新生成候选上下文。

#### 首次原生接入实测

2026 年 12 月 16 日，14 服务器通过 `scripts/eval.py --remote ... --tier l2-3` 运行以下开发轮。两轮 Persona 使用同一轮换 `host-assembly-dev-v1` 的 3 个用户，三题均为 `stereotypical_pref`。对照答复是各轮独立生成，跨轮分数不能直接相减。各轮都使用官方评分，结果只验证接入。

| 场景与提交 | 候选 | 共同有效 | 候选 / 对照答对 | 形成 / 召回调用 | 墙钟 |
| --- | --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 `83d1f72` | 宿主工厂 | 3/3 | 1 / 0 | 0 / 0 | 392.708 秒 |
| PersonaMem-v2 `83d1f72` | advanced | 2/3 | 1 / 1 | 8 / 0 | 463.731 秒 |
| DBBench `bc34570` | 同一宿主工厂 | 3/3 | 2 / 2 | 0 / 0 | 164.760 秒 |

Persona 两轮的 11 个已有判分已用官方选项和评分函数复算。advanced 有一题在形成阶段遇到连接错误，只有完整历史对照取得了判分。DB 用独立 MySQL 复现六条轨迹的 23 个动作，六个原生判分全部一致。另在 `a65b8d2` 上用合成轨迹检查 advanced 的形成恢复，首轮请求 1 次，重放请求 0 次，双侧召回交付摘要逐字一致。TOML 最小词法配置回读相同的原始引用，两个独立接入检查共用时 6.122 秒。之后的连接重试变更 `886dee7` 在 14 上核实了 1 次连接失败后恢复与 3 次连接失败后上报，两种情况下请求参数未变。

下面的路径均相对于 14 服务器的 `$HOME/best-memory-eval/receipts`。

| 原件 | SHA-256 |
| --- | --- |
| `manual-qCGZc0HE/run/persona.json` | `09952cbf894eaa252c193c6b6a4706d8253ff3309b69044ced5f9201ea3021cd` |
| `manual-qCGZc0HE/run/persona-native-audit.json` | `b7552e4cc499062316c6b315185a564b2ff203b95ce789da106d177cd972e650` |
| `manual-HLeUaoeq/run/persona.json` | `cfc7cedde623e9d1c1d28356f1974ce71475c2ac5fec27b79f6122d07156d912` |
| `manual-HLeUaoeq/run/persona-native-audit.json` | `6ba29bd064bedf8469a4582f9cad1a2cadff9ef67472e9dc5abcd567c32bd9b7` |
| `manual-jvRJhfJf/run/db.json` | `0835c3838fc51be87c25165b5c1f4dec5bbdca3a8b9150acaf53e4fd7d616741` |
| `manual-jvRJhfJf/run/db-native-audit.json` | `541ec29e012fb24eeea6eedf1d71c7490577ef062ec38b7be67d11ee13510f8b` |
| `configured-db-check-Nlgd57up/assembly_replay.py` | `ec170d3ff4a972158147dd19369fbb746507be744f2df1805ea6ec19cb2f2d53` |
| `configured-db-check-Nlgd57up/assembly_replay.json` | `54e7d02e3acb643356eaea15579e88492c874b3a4b0f4c09ef1b30534d62695f` |

#### 轮换与新增原生入口复核

| 场景与提交 | 候选 | 共同有效 | 候选 / 对照答对 | 墙钟 |
| --- | --- | ---: | ---: | ---: |
| PersonaMem-v2 轮换 `886dee7` | advanced | 3/3 | 1 / 2 | 209.768 秒 |
| LongMemEval-S `fd1bc38` | 词法 TOML | 3/3 | 2 / 2 | 121.429 秒 |
| AgentMemoryBench OS `47e5ed1` | 宿主工厂 | 3/3 | 3 / 3 | 50.175 秒 |
| AgentMemoryBench ALFWorld `47e5ed1` | 宿主工厂 | 3/3 | 2 / 1 | 128.170 秒 |
| MemoryAgentBench 完整长度 EventQA `ca2e35e` | 宿主工厂 | 3/3 | 3 / 2 | 1117.509 秒 |

Persona 的新轮换 `host-assembly-dev-v2` 使用三个用户、三类问题。全部 6 个判分已复算。advanced 同步运行 `profile`，形成有 9 次宿主请求，召回没有宿主模型请求。LongMemEval-S 用同一原生框架复算 6 个判分，并从原始来源重建 3 个对照上下文。OS 与 ALFWorld 的原生任务沿用同一工厂配置和 SkillNudge 对照，另在官方 ALFWorld 环境重放核验了 6 条完整轨迹。MemoryArena Travel 已通过两条独立 HTTP 轨迹的接入检查。EventQA 对照使用 BM25，两臂各有 3 次答题请求，候选没有形成或召回模型请求。原生评分离线复算 6 次，与原件一致。本轮包含一份完整原始历史，由向量编码主导耗时。以上开发轮无法估计独立留出收益。

| 原件 | SHA-256 |
| --- | --- |
| `manual-zTmJ7c9X/run/persona.json` | `069a30624d7f2fe8a24ec720f3482fa6fe0b322414bf8262749d3fa3a5c8f654` |
| `manual-zTmJ7c9X/run/persona-native-audit.json` | `f81a907dcdc262336f29c614362901ec88c6d94bdad7659a4a067cf32d2e0348` |
| `manual-1PsADgnX/run/longmemeval-s.json` | `2017b86cb0a27d0b2f92212fe585681abb0d0257d501d49acb82010073259526` |
| `manual-1PsADgnX/run/longmemeval-s-native-audit.json` | `23e5a70f4cef4c52bf28f6590e97ba08bc3bbf310383ffc849d771bc0377973a` |
| `manual-qOE1h5tx/run/os.json` | `0ccdb4fefbfa7c0002cc8c7c6da22b37f9a200445f9982c98773d220910b67a7` |
| `manual-MEM221JZ/run/alfworld.json` | `adb595c11f130b98519e93e843bb8feff4c1bcc878dd7a1bc1e1294f310acb4a` |
| `manual-MEM221JZ/run/alfworld-native-audit.json` | `a8bed8208ce5591473bfe26422033d7dca0db0b5b7d7acc9305390e1192053c5` |
| `manual-TrjznlJS/run/eventqa-full.json` | `897cce06c9d88e3f60663ccb9990e1747866b308f676213f2e6475df2c4769a7` |
| `manual-TrjznlJS/run/eventqa-full-native-audit.json` | `2d58b1db869b3020480d35a8da62d68f0b61ea53ed2fd16a888122c46efb0246` |

#### 完整 DB 开发序列和 MemoryArena 原生组

14 使用同一个 `examples.evaluation_candidate:build` 宿主工厂运行 DBBench、Shell OS、渐进搜索和旅行。工厂基于推荐的混合召回，给不同来源优先安排证据预算。画像更新另用 `examples.evaluation_candidate:profile_updates`，不与这三个面板拼接。

| 场景与提交 | 共同有效 | 候选 / 原生对照 | 墙钟 |
| --- | ---: | --- | ---: |
| DBBench `4e28e52` | 151/151，道题分布于 130 张表 | 111/151 对 SkillNudge 106/151，9 胜、4 负、138 平 | 4941.466 秒 |
| Shell OS `adec2bd` | 150/150，使用一条连续开发序列 | 132/150 对 SkillNudge 131/150，5 胜、4 负、141 平 | 4010.134 秒 |
| 渐进搜索 `e661288` | 1/1 完整组、8 对组内步骤 | SR 100% 对 BM25 0%，PS 12.5% 对 0% | 2012.054 秒 |
| 旅行 `4e28e52` | 1 个完整组、7/7 人 | 两臂 SR 0%、PS 14.29%，候选 sPS 74.49% 对长上下文 80.95% | 2492.401 秒 |
| DBBench 画像更新 `c36d115` | 3/3 | 2/3 对 SkillNudge 2/3，逐题持平 | 164.685 秒 |

完整 DB 序列的候选发起 577 次动作生成，对照 723 次。候选召回 p50 / p95 为 185.10 / 348.22 毫秒，形成和召回没有宿主模型调用。原生 MySQL 复放 1,295 个动作及 302 个判分。数据来自一条共享历史的在线序列，仍需独立场景验证。画像更新小样的 `profile` 与 `evolution` 各完成 3 次，新增结构化记录为零，实际交付 22 条原始证据。复放核对 23 个动作和 6 个原生判分。

Shell 两侧共用原生 Shell 交互、独占离线容器、Qwen 模型和官方判分。通用 SDK 由真实可见的历史消息建立索引。候选与对照分别发起 472 次与 626 次动作生成，候选在 149 次首轮请求中交付证据，共交付 15,819 条。召回 p50 / p95 为 192.97 / 383.74 毫秒，形成和召回都没有调用宿主模型。双方均正确 127 题，均失败 14 题。5 胜、4 负的双侧精确 McNemar 值为 1.0。这一分差来自单条开发序列，仍需独立序列复验。14 在冻结检出离线恢复了 150 次候选首轮注入和交付记录，逐条核对实际装配及消息摘要，用时 159.513 秒。300 个分数来自在线原生裁判，离线 SDK 复核没有重新执行 Shell 动作。

使用原检出和模型授权加载新输出目录，可重跑同一开发序列。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/frozen-candidate-os-ua9twSXv"
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$PWD"
OUT=$(mktemp -d)
"$B/venv/bin/python" -P benchmarks/evaluate.py --root "$B" --output "$OUT/run" \
  --tier dev-pool --panels os --rotation frozen-host-candidate-v1 --jobs 1 \
  --candidate-factory examples.evaluation_candidate:build
```


搜索复算了两臂的完整组与 8 对原生步骤。旅行复算两臂各 7 个原生判分，逐份核对 7 个候选请求的历史及交付摘要。候选插件的交付正文无法从摘要恢复。这两个小样各只有一个独立组。

| 14 上的原件，相对于 `$B/receipts` | SHA-256 |
| --- | --- |
| `frozen-candidate-db-P9WAKuvF/run/db.json` | `2826c0139ee92518b89dbbe38babfed6caaa9c62cab14b6d30ad9635a67e2143` |
| `frozen-candidate-db-P9WAKuvF/db-native-audit.json` | `70335d6cfdb6c7f138a14b8f2980ac02a3ad04604afb4354446ea43d15fbe7de` |
| `frozen-candidate-os-ua9twSXv/run/os.json` | `5fb9d36bb9c2a6e9aa7591838f9cc35ac1b60ae31ed685121db8037c2adaa124` |
| `frozen-candidate-os-ua9twSXv/sdk-assembly-audit.json` | `9703df63823581f55bda34284f810a6c483af5971617a788781e44235388335e` |
| `frozen-candidate-os-ua9twSXv/run/summary.json` | `7f83590cece11f26842bd1c6d6e6e18e82c745f5c2f5d05e888978951ca63b91` |
| `agent-runtime-audit-7V9Xxeon/run/db.json` | `97d920057dfe52396061a4a3b0516bc12eac3543fb3603ecb8482053f6a463ab` |
| `agent-runtime-audit-7V9Xxeon/db-native-audit.json` | `c656d6e036e5d4a9f314f92863d745fef50ca97d109476ea640117f35d3e0cac` |
| `configured-search-check-P5f5aRVX/run/search.json` | `58f6f65f38519f90d1421521134cba0a7604f569ee045903112a977ca12b0875` |
| `configured-search-check-P5f5aRVX/run/search-native-audit.json` | `399c67f8a21b2585ce2aab9eb06ab687706eef5694020ec26ceaf20db6755d4f` |
| `frozen-candidate-travel-ydif9X0Y/run/travel.json` | `8779359312cb9cd17dd9feb4ee41dc85f035170d0734063d385e314a970b1a9a` |
| `configured-travel-audit-g8Wux90N/travel-native-audit.json` | `e1ab218c928893745c8fda273e90a931ef3e9c2444584befee518982a1c597ea` |

#### 262K 事实冲突公开复测

同一个覆盖优先 SDK 工厂在 `5d9f7cc` 运行 FactCon 262K 的两套 100 题全开发池。两组共用一份公开历史，均沿用官方分块、答题和判分。核对 400 个原生判分。候选在两组都只净多答对 1 道题。

| 配对 | 共同有效 | 原生 BM25 | BestMemory | 独胜 / 独负 | 候选交付字符中位数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 多跳 | 100/100 | 0/100 | 1/100 | 1 / 0 | 41,431 |
| 单跳 | 100/100 | 40/100 | 41/100 | 19 / 18 | 41,439 |

`b9200b9` 仅在已获准的长原始来源上启用可插拔的原文片段筛选。用固定轮换 `long-source-window-v1` 从同一多跳开发池选取 5 道题，核对同一份完整历史、模型和原生评分。与这 5 题在原全池运行中的候选交付对比，中位数从 41,532 字符降到 1,590，5/5 道题的实际正文摘要改变。原工厂和短片段工厂均为 0/5，同轮 BM25 也为 0/5。轮次独立执行，开发题上的取证缩减已经验证，尚无答题收益。配置继续按需启用。[长来源筛选接入](../docs/guides/retrieval.md#为长来源启用片段筛选)

离线用同一索引逐题重建并核对两套 SDK 的 10 份上下文、引用和区间摘要。选材完成后才用原生字面匹配检查参考文字，原工厂 3/5、短片段工厂 1/5。此次没有新的生成请求，回放用时 207.736 秒。短片段确实排除了部分含参考文字的原文，两组答题仍均为 0/5。字面匹配只诊断交付，无法测出完整推理依据是否被保留。


在 14 的 `$B/receipts/frozen-host-factcon-TblM3W8L/checkout` 使用 `benchmarks/evaluate.py --tier dev-pool --panels factcon-mh262k factcon-sh262k --rotation frozen-host-candidate-v1 --jobs 1 --candidate-factory examples.evaluation_candidate:build` 可重跑原生对照，另设新输出目录。小样使用 `linked-long-sources-UmSdOS9l/checkout`，把厂名切换到 `linked_long_sources`、档位切到 `l2-5`、面板指定 `factcon-mh262k`、轮换切到 `long-source-window-v1`。两轮均可使用 [`replay_screen_grades.py`](replay_screen_grades.py) 复核已保留的原生判分。

| 14 上的原件，相对于 `$B/receipts` | SHA-256 |
| --- | --- |
| `frozen-host-factcon-TblM3W8L/run/factcon-mh262k.json` | `082f238968bbca463970b73ffa2e3f8ffa7b4cd4212aaa28c0b079cf054593e1` |
| `frozen-host-factcon-TblM3W8L/run/factcon-sh262k.json` | `8e3f2431f9c841ff871502f08a6ace8104e21d547020f6dbd83d97cb1d849230` |
| `linked-long-sources-UmSdOS9l/run/factcon-mh262k.json` | `fc71013b46345fdaf3883a551c7cc347c3e3627ba4b3ef0bcc90c2ae04201d81` |
| `linked-long-sources-UmSdOS9l/long-source-coverage-audit.json` | `1eaf727ec8b8aea6c1edc917d1cd5ab0eed0d35bd77ac7263f1be623631bf085` |
| `frozen-host-factcon-TblM3W8L/operator-audit-Xy3yM0X2/summary.json` | `651266d5eb7278356cbfa2147cfd8e980c09d32bc5ca609fa780c9060a5fc912` |

**分散初始片段。** 14 从 `c2f3a43` 检出，用 `--tier l2-5 --panels factcon-mh262k --rotation anchor-coverage-v1 --jobs 1` 分别运行 `examples.evaluation_candidate:linked_long_sources` 和 `examples.evaluation_candidate:diverse_long_sources`。两侧都接收相同的一份完整公开开发历史和固定的 5 道问题。只切换初始选段的查询词覆盖顺序，沿用关联扩展、预算和生成规则。BM25 在两轮独立重答，均为 0/5。

两轮各 5/5 有效，片段筛选两侧均答对 0/5。4 道题的实际交付文本摘要不同，交付长度中位数分别为 1,706 和 1,703 字符。两轮用时分别为 242.812 和 240.948 秒，负载时段重叠。离线重新抽样和核对 20 次原生判分。此轮未显示答题收益，`diversify_anchors` 保持可选。此前长来源筛选原文诊断的结论仅对应其原始样本。

| 14 原件，相对于 `$B/receipts/diverse-long-anchors-gYxcfVH6` | SHA-256 |
| --- | --- |
| `control/factcon-mh262k.json` | `e875f8955238d97aaa6d4652eade080fc3dd4f25442eb794b4c6166b39722500` |
| `candidate/factcon-mh262k.json` | `a2baefaaea77b0df9f1aeab0c67473b3300ffc661045385684661d38911330f4` |
| `control-grades.json` | `446db2c869d8c761b6732070a6cca238033e7dedf3ca9438e92e84f33e84b373` |
| `candidate-grades.json` | `c2b1cd282999d8af725026ad12824f5538203e12d2a789bb5a558dc24d9554fe` |

| 范围 | Quick | Standard | Full |
| --- | ---: | ---: | --- |
| PersonaMem-v2 | 15 | 50 | 官方 benchmark 全部 5,000 问 |
| LoCoMo | 15 | 50 | OmniMemEval 全部适用问题 |
| LongMemEval-S | 15 | 50 | 500 问 |
| MemoryAgentBench | 30 | 100 | 各注册任务官方完整题组 |
| AgentMemoryBench | 15 | 60 | DB、常规 OS、ALFWorld 原生开发序列，另跑已使用过的验证划分 |
| MemoryArena | 1 个完整旅行组 | 4 个完整旅行组 | 旅行按[起始行程分三批](#旅行组和起始行程的重合)，共 270 组。其余任务执行冻结面板 |

- Quick 只筛选本次改动，目标约 30 分钟，首次估计 30～60 分钟。Standard 在 Quick 出现值得复查的收益后使用，3～6 小时仍为估计。两档都标记为 `development` 和 `formal=false`。不得从小样本挑每榜最佳参数，也不得用它们比较公开排名。
- MemoryAgentBench 的 Quick 为完整长度 EventQA 10 问、FactCon 262K 单跳与多跳各 5 问、ReDial 5 问、InfBench 5 问。Standard 每项各 20 问。各任务单列原生指标，准确率、Recall@5、摘要 F1 不相加。
- 五个 MemoryAgentBench 任务使用[同一套冻结题池登记](full_protocol.py)。FactCon 单跳和多跳共用一个数据文件，各有 100 题。仅核对文件和题数会漏掉互换。自 [c384722](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/c384722ddf962f2091aa1d39371ba92a9e323cdb) 起，已有清单在启动对应工作进程前核对任务名所绑定的清单摘要、配置文件和原始数据。首次由原生入口生成清单时，结算前同样核对清单摘要。Full 另核对回执中的数据版本、配置和全部题目身份。14 上原版五份产品题单共 1,000 题、第三轮 Quick 的 30 题对应正确，35 次替换检查均被拒绝。旧回执仍按原提交发布。
- 官方开发池内按任务类型、历史长度和问题长度分层。问题长度只是负载特征，不代表真实难度。按 UTC 的 ISO 周轮换，指定同一 `--rotation` 复现同批次。两臂使用同一身份清单，抽样后恢复原始顺序。分层信息、标准答案和标注证据不传入 SDK。
- 三个在线任务各取同一冻结序列前 5 或 20 项。为保留此前可见状态，不在中间跳题，不在新一周随机重排列。旅行取完整组保留全部旅行者。这个范围优先保证链条完整，未被筛到的任务不能据此宣称已改善。
- Full 用于重要版本和架构验收，保持每个正式比较至少 100 对共同有效、官方完整性及独立验证要求。[原生运行入口](full_protocol.py) 核对版本、分母与覆盖，仍需原生复核和独立性证明。历史留出反复使用后仅能作为公开复验。现有普通 OS 子集和已有公开语料不代表未见过的全榜测试。跨榜晋升条件见[产品基线](product-baseline.md#冻结和晋升规则)。

## 开发循环

已有基线在原检出继续运行。以下开发实验使用独立的干净 GitLab 检出和全新输出目录，保持题目、可见历史、工具交互、预算和判分不变。分组、题型和标注只用于抽样或离线审计。失败轨迹可以用于诊断，不能进入独立留出。

| 阶段 | 14 上的命令，变量见下一节 | 目标用时 |
| --- | --- | --- |
| L0 单元 | `"$V" -m unittest discover -s tests` | 5～30 秒 |
| L1 证据 | `"$V" benchmarks/evaluate.py --evidence-only --output "$D/evidence"` 或 `"$V" benchmarks/replay_overflow.py --output "$D/windows.json"` | 30～120 秒，冷编码另报 |
| L2 单项 | `"$V" benchmarks/evaluate.py --tier l2-3 --panels locomo --rotation "$batch" --output "$D/base"` | 1～5 分钟 |
| L3 跨场景 | `"$V" benchmarks/evaluate.py --tier l3 --rotation "$next" --output "$D/regression"` | 10～20 分钟 |

L2 也可选 `l2-4`、`l2-5`。一次只传一个非旅行开发面板。固定历史分层选题，在线序列从第一题起连续运行。L3 默认对两项对话、PersonaMem-v2、完整长度 EventQA 和 DB 各跑 5 题。仅离线时默认取两项对话，也可显式指定当前档位支持的 MemoryAgentBench 面板。用 `--panels` 缩小范围时按实际项报告。旅行仍按完整组跑 Quick 或 Standard。

每个在线面板先比较推荐版和原生对照。要单独验证复序，在 L2 命令上保持相同的 `--tier`、`--panels` 和 `--rotation`，加 `--session-order --reuse-from "$D/base"`，改用 `--output "$D/order"`。用新批次做独立于问题诊断的开发回归，再逐级扩大范围。小样通过只证明相应流程和数据，不能据此晋升或发布排名。固定轮换值只能保证复现，换种子不能保证历史互斥。

**L1 复序实测。** 14 上检出 `d994214`，用 `--evidence-only --rotation 2026-W51 --jobs 2` 跑两次，第二次加 `--session-order`。原件在 `$B/receipts/l1-d994214-MvxjOwNj/{base,order}`。两轮分别用时 43.414 和 26.094 秒，均未调用答题和判分模型。10 次选材摘要均相同，交付顺序均改变。LoCoMo 标注全部命中 4/5，能定位的消息完整交付 5/5，另有 1 条标注无法定位。LongMemEval-S 的 5/5 题均覆盖所需会话，但消息仅完整交付 9/11。两侧覆盖相同，恢复顺序无法补回遗漏的消息。两次运行的时间差不能归因于插件。

**复序批量读取复核。** 在 14 的 `8768e3a` 和 `2a71389` 检出分别运行 `--tier l3 --rotation 2026-W51 --jobs 2 --session-order --evidence-only`。两面板共 10 次请求，配置、题单、交付摘要和标注覆盖完全一致。两轮耗时 25.426、25.866 秒。原件在 `$B/receipts/l1-order-2a71389-uL6zlM1V/{before,after}`，两份 `summary.json` 的 SHA-256 分别是 `743b3c87169799f0db8549d3c95da2b4cb1619940d8471104a0c2c1f2fd4cb51` 和 `fc673273b427effaf93b1edd38342350d24d486025ef04666d7778d4e013db00`。

独立测量组装阶段，反序交付同一会话下 160 条 4,096 字符的合成来源，并给第一条创建新版本。请求仍选入旧版。预热 3 次后运行 30 次，组装中位耗时 4.967 → 1.668 毫秒，额外 SQL 从 160 条降到 1 条。通过 SQLite 授权回调拒读正文列后，新版仍按入选的精确版本恢复顺序。该收益限于局部组装，未观察到整轮加速。

工具调用与响应分开存储的宿主还可做[成对交付回放和原生对照](pair-delivery.md)。`--pair-events` 与 `--session-order` 互斥，前者可以改变选材，后者必须保持已选证据不变。两者均不能用于 Full。

### L1 单插件对照

可用 `--evidence-plugin relative.fusion` 单独比较通道内分差与推荐版 RRF。[两套各 120 题的离线回放和四个原生小样](relative-fusion.md)同时报告遗漏、工具交付退化与逐题胜负。`--evidence-plugin anchor.compose` [尝试补齐首条命中的连续段](anchor-delivery.md)，改变选材和顺序，保护已选且有可信角色标记的用户引用。两项不能叠加。

从 [8768e3a](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/8768e3ae82d9b1ccecb1e77b0a1728b3ef07c1b3) 起，`evaluate.py` 用 `--evidence-only --evidence-plugin measured.chunk` 或 `--evidence-only --evidence-plugin source.adjacent`。每次只启用一个，不能叠加复序、工具配对、在线答题或 Full。14 上已验证缺失离线标志、叠加复序、指定 Full、未知插件四种调用均在生成回执前拒绝。下节旧命令仅用于复现当时版本。分词审计脚本 `audit_encoder_coverage.py` 仍用 `--measure-passages`。

在 14 用热缓存跑以下命令。所有轮次都重新检索，无新增正文编码、答题或裁判调用。两批均是已用开发样本，第一批复核计量分块，第二批复用此前复序样本。标注只在交付完成后参与核对。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-8768e3ae82"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
D=$(mktemp -d "$B/receipts/l1-repeat-XXXXXXXX")
for rotation in 2026-W51-meter 2026-W51; do
  args=(--tier l3 --rotation "$rotation" --jobs 2 --evidence-only)
  nice -n 12 "$V" benchmarks/evaluate.py "${args[@]}" --output "$D/$rotation-base"
  nice -n 12 "$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin source.adjacent --output "$D/$rotation-source.adjacent"
  if [ "$rotation" = 2026-W51-meter ]; then
    nice -n 12 "$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin measured.chunk --output "$D/$rotation-measured.chunk"
  fi
done
```

相邻扩展采用插件默认的 8 个锚点和半径 1。只与同批推荐版配对，两个插件没有互相叠加。下表各行均为 5/5 有效，新增和移除按请求累计。LoCoMo 两批有 1 个问题和 1 份完整历史重复，合计 9 个问题、5 份历史。LongMemEval-S 两批有 10 个问题、10 份不同的完整历史，不保证历史中的单段会话互斥。

| 轮换 / 面板 | 历史数 | 选材改变 / 上下文改变 | 新增 / 移除引用 | 完整标注消息，推荐 → 相邻 | 召回 p50 毫秒 |
| --- | ---: | ---: | ---: | --- | --- |
| 2026-W51-meter / LoCoMo | 3 | 5 / 5 | 40 / 40 | 4/7 → 4/7 | 132.0 → 163.9 |
| 2026-W51-meter / LongMemEval-S | 5 | 4 / 4 | 12 / 30 | 14/14 → 13/14 | 156.4 → 209.1 |
| 2026-W51 / LoCoMo | 3 | 5 / 5 | 36 / 36 | 5/5 → 5/5 | 147.0 → 209.2 |
| 2026-W51 / LongMemEval-S | 5 | 4 / 5 | 19 / 22 | 9/11 → 9/11 | 190.5 → 198.6 |

两批 LoCoMo 均为 4/5 题覆盖所有标注，第二批有一题标注无法定位，未纳入消息分母。全部请求均用满 160 条，未用满字符。LongMemEval-S 两批均为 5/5 题覆盖标注会话，但第一批有一题在 48,000 字符内由 32 条变成 30 条，新选的一条长 4,026 字符，原排第 26 的一条 262 字符标注消息未能交付。另一题由 56 条减至 40 条。两批均未新增标注消息，保留相邻扩展为可选能力，不晋升。

原件目录为 `$B/receipts/l1-8768e3a-IfZo2F7Y`。两面板并行，逐轮重建了原文区间、消息命中和实际上下文，核对运行配置与题单。相邻版配置 SHA-256 为 `dc0ae286faeb8c56664fdaf1791da26aa90451f232da0a27faf17f24a96d2851`。第一批推荐和计量两侧的配置、题单、覆盖和交付摘要均与下节旧版热复用结果相同。

| 子目录 | 墙钟秒 | summary.json SHA-256 |
| --- | ---: | --- |
| 2026-W51-meter-base | 25.295 | `090e2c85711ddb3fed01a042afe8ca455aff3a323ecfd3bbb501c973faec1585` |
| 2026-W51-meter-source.adjacent | 27.243 | `77d6a975f9a178f0cddf9d047539cbe8ec257565a019723c1bc0c590cbebc44b` |
| 2026-W51-meter-measured.chunk | 35.218 | `3f2512bcbe180b992bb3d6f4c14895a517a74feaeeed517dc876ef86a9c01159` |
| 2026-W51-base | 26.753 | `6b9ab445b18d73e111f18498559d8889d9cb871f11f63c6bfa80ad1d9d248cff` |
| 2026-W51-source.adjacent | 28.641 | `cdbf7194ea2c9ba9f21d5504ba314009d4c5fda2e9eca8de2a97eda1f2d75b07` |

### L1 按实际向量输入上限分块

用 [measured.chunk](../docs/guides/retrieval.md#用实际分词器限制向量输入) 只改变索引阶段的超长窗口。参考[六项分词复核](product-baseline.md#按实际编码上限细分窗口)。在 14 使用 `3b425bb` 单独检出，原版和计量版使用同一开发清单与完整历史。两次命令均运行真实 SDK、全文检索和 E5 编码，不调用答题或评分模型。标注仅在生成交付回执后读取。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-3b425bb5e1"
V="$B/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
D=$(mktemp -d "$B/receipts/l1-repeat-XXXXXXXX")
args=(--tier l3 --evidence-only --jobs 2 --rotation 2026-W51-meter)
nice -n 13 "$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
nice -n 13 "$V" benchmarks/evaluate.py "${args[@]}" --measure-passages --output "$D/measured"
```

| 面板 | 有效请求 / 历史组 | 选材变化 | 最终上下文变化 | 标注全部命中 | 标注消息完整交付 | 热复用召回 p50 毫秒 |
| --- | --- | --- | --- | --- | --- | --- |
| LoCoMo | 5 / 3 | 0/5 | 0/5 | 4/5 → 4/5 | 4/7 → 4/7 | 149 → 130 |
| LongMemEval-S | 5 / 5 | 4/5 | 5/5 | 5/5 → 5/5 | 14/14 → 14/14 | 203 → 176 |

LongMemEval-S 的“标注全部命中”按会话算，LoCoMo 按消息算。前者相对推荐版新交付 7 个来源引用、移除 12 个，未多交付标注消息。相关性或正确率的改善仍未得到证实。未改变推荐版，也未开放给 Full、在线答题或多实验组合。

首次两轮耗时 321.252 + 160.601 秒，LongMemEval-S 各有 2,945 和 1,448 个正文片段需要编码。完整批次复用后为 27.452 + 31.259 秒，合计 58.711 秒。每轮两面板并行，均逐面板核对了题单、注册配置、消息覆盖和交付指纹。热复用节省 423.142 秒，计数仍为同一批 10 次。重建索引时实际编码的批次数、服务器负载和额外分词都会影响时长。原件分别在 `$B/receipts/l1-l3-3b425bb-Z7fElqNF`、`$B/receipts/l1-hot-3b425bb-J4iZxbFi`，子目录均为 `base` 和 `measured`。

推荐版配置指纹为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`，与本次插件改动前相同。相对最早的 v1 配置多了 `passage_cache_scope=product-session`。计量版为 `06b9ac9c08a683423fa15cba6c572368cd21fb37cb20ad121047520c236dee54`。

### 按单位预算得分选材

**结论**　[可选的 density.compose](../docs/guides/retrieval.md#按单位预算得分选择完整证据) 在旧开发题上补回两条消息，但在单独轮换的 LongMemEval-S 在线答题中由 3/3 降至 2/3。两侧均完整交付全部 6 条标注消息。召回命中和答题质量需要分别判断。停止晋升本策略，不根据退化题调整规则或提示。

**开发离线对照**　14 上检出 `dd8bdd5`，复用[单插件命令](#l1-单插件对照)中的两批完整历史，每批只跑推荐版及 `--evidence-plugin density.compose`。两侧相同的 48,000 字符与 160 条上限、全文与 E5 检索、RRF 排序。仅替换组装插件。配置 SHA-256 为 `2d84ac06a980501e7268767d9e699e3b5d0320b9966e0859fa04972991eee3d6`。两批均逐题核验首条引用、预算、原文坐标、交付摘要与标注。推荐版复现前述两批的题单、配置、覆盖和交付摘要。

| 轮换 / 面板 | 请求 / 历史 | 总引用，推荐 → 实验 | 新增 / 移除 | 总字符 | 完整标注消息 | 召回 p50 毫秒 |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-W51-meter / LoCoMo | 5 / 3 | 800 → 800 | 0 / 0 | 153,968 → 153,968 | 4/7 → 4/7 | 126.7 → 133.0 |
| 2026-W51-meter / LongMemEval-S | 5 / 5 | 205 → 800 | 672 / 77 | 239,947 → 214,182 | 14/14 → 14/14 | 173.2 → 190.2 |
| 2026-W51 / LoCoMo | 5 / 3 | 800 → 800 | 0 / 0 | 142,904 → 142,904 | 5/5 → 5/5 | 144.6 → 139.6 |
| 2026-W51 / LongMemEval-S | 5 / 5 | 240 → 800 | 638 / 78 | 239,881 → 209,935 | 9/11 → 11/11 | 156.6 → 189.7 |

两批共 20 次有效请求，LoCoMo 重复 1 题。LongMemEval-S 的两条新增标注来自同一题，10 次中选材全部改变，合计移除 155 个原引用。两批分别耗时 26.487 + 27.257 秒和 25.922 + 26.892 秒。未调用生成或判分，正文向量全部复用。另用种子 202651 做 5,000 组合成验证，检查实际位置费用、条数、首条和相对顺序，2,043 组改变选材。4,903 组多候选反序后均保留普通预算结果。合成验证没有使用真实题目。

**原生答题**　从 `4992f81` 起，允许用 `--evidence-plugin density.compose` 对开发对话做显式同批配对。计量分块、相邻扩展仍限离线。Full 拒绝全部实验插件。第二轮必须指定同版推荐组，使用相同主机、模型、预算、调度和完整输入。复核拒绝替换首条命中、改变共同引用次序或区间、混用提交。LoCoMo 和 LongMemEval-S 都走同一策略，以下 L2 只测后者。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-4992f81808"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d "$B/receipts/l2-density-XXXXXXXX")
args=(--tier l2-3 --panels longmemeval-s --rotation 2026-W51-budget-answer --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/base" --output "$D/base-report.json"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin density.compose --reuse-from "$D/base" --output "$D/density"
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/density" --output "$D/density-report.json"
```

按[在 14 运行](#在-14-运行)提供模型服务。共 3/3 对有效，3 份完整历史，其中 1 份与前两批重合。词法对照 3/3，推荐版 3/3，实验版 2/3。0 提升、1 退化、2 持平，按历史组自助法差值 95% 区间为 [−1, 0]，不能外推。三题均改变选材，两题回答有变化。退化题从 32 条变成 160 条，字符从 47,963 降到 45,888，两侧各有 3/3 条完整标注。不能据此判断是干扰信息还是生成波动所致。

两轮在 14 的墙钟分别为 182.267、41.641 秒。首轮新编码 978 段、复用 1,973 段，第二轮复用 2,951 段。对照调用 6 → 0，候选各 6 次，含判分。召回 p50/p95 从 208/219 变为 172/198 毫秒。每轮 6 份判分经原生协议复核，重复使用的对照只算一次。两次报告逐字节复算一致，配对报告逐字段一致。

| 14 上原件，前四份在 `$B/receipts/l1-dd8bdd5-OXv1aVZZ`，后面在 `$B/receipts/l2-density-wmDgwVcA` | SHA-256 |
| --- | --- |
| `2026-W51-meter-base/summary.json` | `e6f89f7532b7d946a1569848889d30060c14a658defa8eda2045ae7e382e0b5b` |
| `2026-W51-meter-density.compose/summary.json` | `611e5b60478d598cc07a2396e324b8a0f4f5956329fba93d533dcf2c8d6c2ac6` |
| `2026-W51-base/summary.json` | `2938ecaabea495fbf1502280e2515d438afdbd2b49a08878a068bab83bbee35d` |
| `2026-W51-density.compose/summary.json` | `f0c9c7dcc9a7cc065c299f9fd954a61b79f959c9719e71c3632596878b312c14` |
| `base-report.json` | `d0570f811092bfb2b0970f5053c997f4c1ae3ca685fb5181b9a580bfb71aa2da` |
| `density-report.json` | `4034a7796395c8dfc1b76b3fa6038f57a960c7085c244abd48d046a8600ebc31` |
| `density/paired.json` | `368ee42cd4f7ba23498a0d3b1ec31e6ce4fb4cb345a0453e063e27de688970eb` |

### Quick 对话轮换复核

在 14 的 `dd8bdd5` 上用 `--tier quick --jobs 2 --evidence-only --rotation 2026-W51-budget`，分别不加插件和只加 `--evidence-plugin density.compose`。两轮按同一清单复核，30/30 次有效，仅覆盖两个对话面板。每个面板各有 2 题与前两批离线实验重复，两个面板分别有 5 份、2 份完整历史重合。与上节 L2 答题的 3 题没有相同问题。全部属于开发数据，不计入独立验证。

| 面板 | 问题 / 历史 | 总引用，推荐 → 实验 | 完整标注消息 | 全部标注消息完整的题数 | 召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- |
| LoCoMo | 15 / 8 | 2,400 → 2,400 | 19/27 → 19/27 | 10/15 → 10/15 | 152 / 236 → 132 / 226 |
| LongMemEval-S | 15 / 15 | 617 → 2,400 | 21/22 → 22/22 | 14/15 → 15/15 | 193 / 252 → 188 / 266 |

LoCoMo 交付不变。LongMemEval-S 两侧均有 15/15 题覆盖标注会话。实验组新增 2,029、移除 246 个引用，累计字符从 719,679 降为 626,904。新补齐的同一会话标注消息有倒序。不能用完整消息增加来抵消上节原生答题退化。两项均没有答题或裁判调用。

**按实际预算追踪。** 对这 30 次推荐版交付，按原始版本、查询、格式费、RRF 和各通道顺序重建候选，对照计费顺序、选材、原文区间和渲染摘要，再离线连接标注。LoCoMo 未交付的 8 条都在候选中，融合名次为 167、202、209、218、218、224、287、301，受 160 条上限影响。有 3 条仅向量通道命中，另 5 条两侧均命中。LongMemEval-S 的 1 条遗漏在全文排第 290、向量排第 51、融合排第 112，原文长 139 字符，实际轮到它时剩余字符不足。诊断只解释原版在这批的遗漏原因。

推荐版首轮用时 798.558 秒，LoCoMo 和 LongMemEval-S 各新编码 568 和 9,929 个正文片段。原始 SSH 会话断开后，服务器进程继续完成该轮。核对结算状态后从同一检出启动实验组，复用全部 19,731 段正文，用时 33.959 秒。单独复测推荐版，热复用下耗时 34.627 秒，同一配置节省 763.931 秒。两次推荐版的配置、样本、原文交付和覆盖摘要均一致。

| 14 上的 `$B/receipts` 子目录 | summary.json SHA-256 |
| --- | --- |
| `l1-budget-dd8bdd5-EizbPFZY/2026-W51-budget-base` | `404a8da213cbb20ab0eed719be16d57293cad9eb537368383efab091ec2ee325` |
| `l1-budget-dd8bdd5-EizbPFZY/2026-W51-budget-density.compose` | `026baa4d0c3db9c0e44fd15d36a2338fd6cda9e1d9536ade5d8966c2e823490f` |
| `l1-hotbudget-dd8bdd5-y7lakkFV/base` | `27c219e8abff51490b46172c87821d0e8b694fbf802fca69f57b0081f8e9e3b4` |

### 完整旅行组的单插件配对

需要扩大开发配对时，用 `--tier dev-pool --panels travel`。该入口固定旧开发池的全部 20 个旅行组、18 份起始行程和 145 位旅行者，保持组内完整顺序。候选和原生长上下文至少取得 100 个共同有效结果才允许结算。其余参数及复核方式沿用 Quick。只有原生对照指纹匹配时才复用。该档只用于开发，Full 使用按起始行程隔离的 v2 验证与最终测试。[旅行角色实验命令](memoryarena-travel-fields.md#区分起始行程和先前生成的版本)

从 `7a71378` 起，Travel 的 Quick 或 Standard 支持 `--evidence-plugin` 中只交付完整来源的候选。按[完整组复现步骤](anchor-delivery.md#长任务优先保留连续段的两端)先跑推荐版，再指定同一提交的 `--reuse-from`。每组从起始计划开始，所有人员的规划、工具交互和原生评分均要完成。仍不进入日常默认的 L3。

开发旅行组两臂使用确定的轨迹序号作为来源时钟，逐步写入上一位已经结束的原生记录。比较器区分相同前史下的换选材、仅换序和历史已经分叉的请求。另用 `replay_travel_screen.py` 逐人重建实验侧的实际交付，并用同一可见前史重算推荐版。改变选择的插件不能套用仅复序的验证规则。只比较来源覆盖时使用 `replay_travel_evidence.py`，不复用旧答案给新选材计分。

### 发言人全文检索

从 `0c0307b` 起，开发对话可用 `--evidence-plugin speaker.bm25 --reuse-from "$D/base"` 与同版推荐组做答题配对。检索通道可改变选材和顺序，共同引用必须沿用相同原文区间。`cdd0f16` 起仅按正文计算长度，两版的实验配置指纹不同。见[离线对照、融合排名复核和答题回执](speaker-retrieval.md)。推荐版、原始题目和评分不变。

### 向量分块的语境实验

开发档只加 `--evidence-plugin contextual.chunk`，保持原文、全文通道、查询向量和预算不变。索引输入含来源的发言人和时间。先用 `--evidence-only` 和同一题单生成推荐与实验两侧，再用 `audit_encoder_coverage.py <panel> --contextual-dev "$D/base"` 从推荐侧的冻结历史单独测量分词覆盖。该诊断同时报告先添加语境再计量的结果，不会替换运行中的检索插件或重写向量。见[输入覆盖、计量开销和复现命令](speaker-retrieval.md#向量语境和实际编码上限)。

### 同一推荐装配的向量编码器对照

14 上用 [6e4dc5c](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/6e4dc5c) 比较多语言 E5 与 BGE-M3 的稠密编码器。两侧均经 `BestMemory.recommended(encoder)`，实际插件配置摘要相同。完整历史、默认分块、词法检索、融合、48,000 字符预算和 160 条上限固定。该对照更换的是向量模型及其标准分词、池化和输入长度，查询不使用缓存。用 `2026-W51` 的原 Quick 抽样在每个对话开发面板各取 15 题。只有交付后核验原文时读取来源标注。该轮无答题和裁判调用。

| 面板 | 完整历史 / 配对题 | 有可定位标注的题 | 完整覆盖的题，E5 / BGE-M3 | 完整标注消息，E5 / BGE-M3 | 召回 p50 毫秒，E5 / BGE-M3 | 面板耗时秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 7 / 15 | 14 | 12 / 12 | 14/16 / 13/16 | 149.61 / 256.12 | 510.00 |
| LongMemEval-S | 15 / 15 | 15 | 14 / 14 | 27/29 / 27/29 | 206.90 / 332.64 | 7,882.27 |

两个面板的每一题均改变了交付摘要。逐题完整覆盖没有新增或丢失。LongMemEval-S 在 BGE-M3 侧累计新增 232 个来源引用、移除 146 个。耗时包含两侧建索引、逐题召回、核验和共享服务器负载。这轮仅核验开发样本的原文交付，默认编码器维持 E5。

14 原件目录为 `$B/receipts/dialogue-encoder-quick-A5MR41ur`。两个编码器资产、样本和 SDK 装配已在实际运行前核对，37 项评估契约测试与 Ruff 通过。`preflight.json` 的 SHA-256 为 `091ac7e2f361b60e5bdcf4c5251490315c80ce25e0e037a9e0739bb6acad1316`，`paired/locomo.json` 为 `91fc86a3df4c9db1fc83f59e068d9b2be8ed5d8735b04359b77a17531222d2f9`，`paired/longmemeval-s.json` 为 `e518bc6679e764c2c07835033494e6bc22a27641a2d198221f740a9338835439`。

独立复核从原始题集重建全部 60 份交付，核对采样顺序、先行方、原文坐标、渲染摘要及覆盖。无需再次运行编码器。复核目录为 `$B/receipts/dialogue-encoder-audit-GiteKZRX`，`check.py` 与 `check.json` 分别为 `7ac55c020758bda276307251faabe288f27846779de093762ba03dcc50ceb844` 和 `56dc7756b55c3ff16ea7c4bc207692eb0efadd7122415efc91742fa505a3564a`。沿用下面复跑命令的原检出和环境，用 `"$B/omni-venv/bin/python" -P "$A/check.py" "$B" "$D/paired" | cmp - "$A/check.json"` 复算，其中 `A` 为该复核目录。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-encoder-quick-A5MR41ur"
OUT=$(mktemp -d "$B/receipts/dialogue-encoder-repeat-XXXXXXXX")
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$B/arena-deps" PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$B/omni-venv/bin/python" -P -u benchmarks/replay_dialogue_embeddings.py --root "$B" \
  --tier quick --rotation 2026-W51 --output "$OUT/paired"
```

### 长查询分段与 MemoryAgentBench 离线复核

用 `--evidence-only --panels eventqa-full` 在完整原生历史上诊断。对照组不传插件，实验组只加 `--evidence-plugin measured.query`。不提供模型凭据，不生成可复用的答题对照。结算进程从冻结开发池重建抽样，重新分块，逐题核对完整原文、区间、选材和渲染摘要。复核历史原件可用 `replay_screen_grades.py --evidence-only`。对话仍走原有消息覆盖检查。

在线比较必须使用同提交推荐版答题回执和 `--reuse-from`。两批 EventQA 共 10 个开发配对，7 次交付变化，回答及原生评分均未改变。[命令、成本、失败条件及回执](measured-query.md)。

### 只压缩一条已选长来源

[48efd76](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/48efd76) 增加可选的 [`rebalance.compose`](../docs/guides/retrieval.md#用一条长来源的原文窗口换取更多完整证据)。原组装器先确定一组证据。还有条数名额时，只尝试将最长的已选完整来源缩成 2,048 字符的窗口。窗口仍须保留该原文中的全部完整查询词。重新使用同一组装器分配实际格式预算。此前的引用及相对顺序、其余已入选正文都保留，且至少增加一条完整证据，才采用新方案。

在 14 的 `e629901` 检出固定两份开发清单、完整历史、E5、召回通道、排序、48,000 字符和 160 条上限。待两侧回执落盘后，逐题核对保留引用及顺序、原文区间、渲染摘要、标注覆盖和新增完整来源。以下是 30 次共同有效离线召回，无答题或裁判调用。

| 面板 | 请求 / 完整历史 | 改变交付 | 新增完整来源 | 完整标注原话 | 全部标注原话完整的题数 | 召回 p50，毫秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 15 / 8 | 0 | 0 | 19/26 → 19/26 | 10/15 → 10/15 | 139.76 → 148.99 |
| LongMemEval-S | 15 / 15 | 2 | 9 | 27/28 → 27/28 | 14/15 → 14/15 | 180.19 → 186.70 |

两次改动分别新增 4 条与 5 条完整来源，各裁剪一条原文。所有原选引用仍在，没有新增或失去标注原话。基线和实验的 LoCoMo 耗时为 37.191 和 19.784 秒，LongMemEval-S 为 51.159 和 34.560 秒，两面板并行。两轮分别复用 19,652 段向量，均未新增编码。两套各 120 题的冻结开发池按同一配置完成了复跑，结果如下。

在 14 的新目录执行，`--tier dev-pool` 复验完整开发池。插件只登记在离线入口。标注只由运行结束后的覆盖校验和比较脚本读取。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/rebalance-dialogue-1vS6OboX"
cd "$R/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
D=$(mktemp -d "$B/receipts/rebalance-replay-XXXXXXXX")
V="$B/venv/bin/python"
args=(--root "$B" --tier quick --panels locomo longmemeval-s --rotation 2026-W51-rebalance --jobs 2 --evidence-only)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin rebalance.compose --output "$D/rebalance"
"$V" -P "$R/compare.py" "$B" "$D" "$D/compare.json"
```

| Quick 原件 | SHA-256 |
| --- | --- |
| `base/summary.json` | `7448e3d13a57bdb9445bea6e6712736eb48daa9d37066c3810967ff5be3d8e6b` |
| `rebalance/summary.json` | `42d0c35d3c6586bcc9ed4a1614f44fa3eec236bbb62d77b0c17a53534b0f9d09` |
| `compare.py` | `4e0cb72a50f42fd6cfdc931a210d3dd2322b4da0bf3e42713330e78335f34c30` |
| `compare.json` | `8a8439e490c4103b8b3e986bf590326bc3403629e385ca51aa962937b307d1ac` |

#### 完整开发池复验

同一检出及装配用 `--tier dev-pool` 执行，共 240 次共同有效离线召回，保留全部历史。Quick 题来自同一开发池，两个批次不合并。LoCoMo 的标注覆盖分母排除 1 道含不可定位标注的题。LongMemEval-S 的 2 道无消息级标注题计入召回次数。

| 面板 | 请求 / 完整历史 | 改变交付 | 新增完整来源 | 完整标注原话 | 全部标注原话齐全的题数 | 召回 p50，毫秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 120 / 8 | 0 | 0 | 142/178 → 142/178 | 93/119 → 93/119 | 136.52 → 140.86 |
| LongMemEval-S | 120 / 120 | 13 | 59 | 211/218 → 211/218 | 112/118 → 112/118 | 187.24 → 185.15 |

LongMemEval-S 的 13 次变化各裁剪一条长记录，其余原文和已选引用均保持原样。新增来源没有补回标注原话，两面板也没有丢失标注原话。该策略保留为可选，未进入在线筛选或推荐装配。两轮并行跑两个面板。LoCoMo 用时 45.800 和 47.329 秒，LongMemEval-S 为 164.473 和 122.624 秒。每轮复用 124,167 段正文向量，无新增编码、答题或判分。

14 原件目录为 `$B/receipts/rebalance-dev-pool-ehjXjBvT`。`base/summary.json`、`rebalance/summary.json` 和 `compare.json` 的 SHA-256 分别为 `da176b7f2047662e61d54798e15b80f072abce7ce6d2cd28f7a7a95b641e90e7`、`cad7518d853c180b3c5230cab3b6384fb1a85d869a1287b802c8e903b1c0471b`、`bee4c8f4f4af1b8740c6e80dfdb485c5cf31b8dec0c445d6a948386d6b975035`。比较沿用上节 `compare.py`。

#### LoCoMo 固定开发池的条数上限

用同一提交 `e629901` 重放完整 LoCoMo 开发池的 120 次推荐版召回，覆盖 8 份完整历史。逐题核对实际返回的引用、顺序、原文区间和上下文 SHA-256。先记录通道、融合和组装候选，完成交付核对后再关联标注。可定位的 180 条标注按题累计，144 条已完整交付，36 条遗漏来自 26 道题。另有 1 条标注无法定位。这里逐条计数，即使一道题含有无法定位的标注，也保留该题其他可定位原话。整题原话齐全为 93/120。

36 条遗漏均进入组装候选，当时这些请求已达到每次 160 条的上限。未发现可定位的标注原话丢在检索通道、融合或组装前排序。释放字符容量无法增加这些已用满条数的请求。结论与之前的[相对分数融合对照](relative-fusion.md#先看两套完整开发池)一致，仍只说明这套开发题。复放耗时 25.646 秒，复用 4,845 段正文向量，无新增编码、答题或判分。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/locomo-missing-stage-mGoKAEWq"
POOL="$B/receipts/rebalance-dev-pool-ehjXjBvT"
OUT=$(mktemp -d "$B/receipts/locomo-stage-replay-XXXXXXXX")
cd "$B/receipts/rebalance-dialogue-1vS6OboX/checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/omni-venv/bin/python" -P "$R/audit_stage.py" "$B" "$POOL/base/locomo.json" "$OUT/report.json"
```

`audit_stage.py` SHA-256 为 `a0bc0734b1a146428e0b4e8b7a5f40c2f858684ac13c61e0d8201b1fb475ac37`，`report.json` 为 `2ebb588497e961b8483fc8080ccefea9464b0f96bcf94f2254a9638a9d4e6ebe`。复算比较逐题阶段和总数，缓存与耗时另记。

#### 重排候选规模

在相同的两份 120 题推荐版召回回执上用 `replay_dialogue_ranks.py` 独立核对双通道、融合顺序和计费。LoCoMo 的 36 条遗漏原话在 RRF 初排名次为 166 至 574，其中 28 条在前 320 条内，8 条在其后。受条数上限影响的 26 题中，每题已选的 160 条按原发言人和正文核对，未出现逐字重复。LongMemEval-S 的 7 条遗漏在初排第 42 至 141 名，轮到它们时剩余字符均不足。两套任务需要分别观察重排与预算的影响。

在 14 的 `e629901` 检出复算。使用各自的 Omni 原生解释器及同一正文缓存运行环境。

```bash
B="$HOME/best-memory-eval"
POOL="$B/receipts/rebalance-dev-pool-ehjXjBvT"
D=$(mktemp -d "$B/receipts/dialogue-rank-replay-XXXXXXXX")
cd "$B/receipts/rebalance-dialogue-1vS6OboX/checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
for panel in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P benchmarks/replay_dialogue_ranks.py     --root "$B" "$panel" --run-dir "$POOL/base" --output "$D/$panel.json"
done
```

原件 `$B/receipts/dialogue-rank-depth-Za5LTyn7` 中 `locomo.json` 和 `longmemeval-s.json` 的 SHA-256 分别为 `55b717632207717cd5853356c9764dd1030a6d2f93f4e27e19605a4ed44a1e2f`、`d47263dc3cdb997d1db6a694dce584b453cf00fcdc5e4580f2988945579893f9`。

在 14 完成下一项开发筛选。按固定种子 `context-depth-independent-dev-v1` 在每个冻结开发池各取 5 道问题，抽样只用题目身份。沿用推荐版通道、完整历史、过滤、预算和组装，用同一批 BGE 原始分数比较 SDK 重排器的 320 与 640 条候选上限。320 条一侧逐项核对所收查询和候选文本等于宽窗口的前缀后再取对应分数，消除同批次重新编码导致的分差。此轮只比较证据，标注在选材完成后连接。原件目录为 `$B/receipts/dialogue-rerank-depth-i5Ay9I5c`，`screen.py` SHA-256 为 `eb57579a9b7a458463dee610bd56d5b11bd428dd72e28e701863700bc2440f10`。

两项各有 5 道共同有效离线题。扩大重排候选使两项所有交付的摘要发生变化。LoCoMo 完整标注原话从 4/7 条降到 3/7 条，证据全部齐全的题数从 3/5 降到 2/5，少交付一条原先命中的原话。LongMemEval-S 的 9/9 条标注原话均完整交付，5/5 题两侧都齐全。两个面板实际宽窗口分别重排 419 至 640 条、467 至 490 条候选。单轮耗时 694.79 秒，包含共同分数计算和两侧 SDK 回放。保留 320 条研究配置，本次未扩大到答题或推荐装配。报告 `report.json` SHA-256 为 `511bae2bd7e7b952f225e9e0277463585e75212678e701703061f06cc1c56fe0`。使用同一冻结检出与[开发池原件目录](#完整开发池复验)，在 14 上用 Omni 解释器复算。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/dialogue-rerank-depth-i5Ay9I5c"
POOL="$B/receipts/rebalance-dev-pool-ehjXjBvT"
D=$(mktemp -d "$B/receipts/dialogue-depth-replay-XXXXXXXX")
cd "$B/receipts/rebalance-dialogue-1vS6OboX/checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/omni-venv/bin/python" -P "$R/screen.py" "$B" "$POOL" "$D/report.json"
```

### 完整对话开发池和逐题证据变化

用 `--tier dev-pool --panels locomo` 或 `--tier dev-pool --panels longmemeval-s` 回放各自冻结的 120 题开发池。只扩大开发取样，不打开验证和最终留出。固定同一检出、轮换值、面板顺序和并发数，先跑 `--evidence-only`，再在另一个目录跑 `--evidence-only --evidence-plugin neighbor.compose`。可将插件替换成 `best_rank.fusion`。每轮只换一个插件。

```bash
"$V" benchmarks/compare_screens.py "$D/base" "$D/neighbor" --evidence-only --panels locomo
```

比较器重新核验题单、两侧实际配置、原文和交付摘要，分别统计新增、丢失的完整标注消息和题级完整性变化。区间按整份历史重抽。不可定位或无消息标注的问题保留在原生问答清单中。工具历史用 `replay_pairs.py --evidence-plugin neighbor.compose`，旅行用 `replay_travel_evidence.py`。见[完整命令、版本、耗时及退化](rank-and-neighbors.md)。

显式传 `--tier dev-pool --panels factcon-sh262k factcon-mh262k` 可以覆盖两份各 100 题的 MemoryAgentBench 冻结开发清单。也支持 `eventqa-full` 500 题、`redial` 200 题和 `infbench` 100 题。题数、文件与清单摘要使用同一份登记。省略面板时仍只运行两个对话池。开发池全量复验不改变 Full 的正式验收规则。

离线 `compare_screens.py --evidence-only` 可同时比较上述两类固定历史，逐侧重建官方分块、计费和选材。对话报告标注覆盖，MemoryAgentBench 报告交付变化和预算，不使用答案判断命中。使用 `--evidence-plugin term.window` 时可交付单个有坐标的词法窗口。保留完整历史，按原文恢复每个区间并核对版本摘要。依赖完整消息回放的连续工具和旅行入口不接受该选项。

每次只选一种[窗口实验](lexical-evidence.md)，仅限开发档的固定对话或 MemoryAgentBench。下列行为都会保留官方输入历史，区别在于交付时使用哪些区间。

| `--evidence-plugin` | 如何处理预算和原文 | 单独核验的内容 |
| --- | --- | --- |
| `term.window` | 先给不同来源分配窗口，再尝试补充全文 | 原始来源版本、窗口宽度、坐标和渲染 |
| `whole_first.spans` | 逐项先尝试获准全文，再试它的窗口，可能影响后续来源 | 完整交付和仅覆盖局部的消息分开统计 |
| `whole_first.spans:2` | 同一全文优先装配，仅把 `max_spans_per_ref` 从 1 调到 2 | [有序的离散原文或合并后的连续区间](../docs/guides/retrieval.md#同一来源保留两个命中位置)，不得跨越来源版本 |
| `whole_first.spans:2:new-terms` | 双窗配置仅开启 `require_new_terms` | [只在新增完整查询词时追加窗口](../docs/guides/retrieval.md#只为尚未覆盖的查询词追加窗口)，需要核对原文损失、字符费用、覆盖及原生得分 |
| `compact.spans` | 按实际费用试算，保住已有完整证据，完整引用与总条数都增加时才换方案 | [仅限已获准全文的候选](../docs/guides/retrieval.md#为短消息保留完整交付的机会)，计费仍含当前位置的格式开销 |
| `word.window` | 沿用全文优先，只尝试把原窗口平移到最近的完整词界 | [固定引用顺序和字符数，比较两种定位器](lexical-evidence.md#对齐词界能否改善长文交付) |
| `remainder.compose` | 保持原检索与排序，完整交付后才从余量补窗 | 离线与在线均检查全部原引用及坐标在新交付的开头按原序出现 |

**对照失败时如何保留原件**　常规在线实验要求 `--reuse-from` 提供完整有效对照。若原生对照存在失败，保留原失败并独立执行事先冻结的单项对话候选。下例的 `OFFLINE` 指单侧离线实验目录，`ORIGINAL` 指同批推荐版和原生对照的在线目录，`D` 为新建的空输出目录。宿主在启动时提供 `MODEL_ENDPOINT`、`BEST_MEMORY_API_KEY`。独立侧不写入对照索引。

```bash
# 在离线候选和原始答题共同使用的干净 Git 检出内执行。A 指向含两个驱动脚本的 benchmarks 目录。
export PYTHONPATH="src:benchmarks:$A"
"$B/omni-venv/bin/python" -P "$A/answer_dialogue_screen.py" locomo \
  --offline "$OFFLINE" --output "$D/neighbor"
"$B/omni-venv/bin/python" -P "$A/compare_dialogue_candidate.py" locomo \
  --original "$ORIGINAL" --offline "$OFFLINE" --independent "$D/neighbor" > "$D/audit.json"
```

`-P` 保证 SDK 和原生模块来自原实验的检出。独立候选驱动与比较器也要绑定同一份驱动文件。若原检出已经包含旧驱动，可以在临时目录内仅链接这两个新驱动，并把该目录放到 `PYTHONPATH` 最前面。离线批次可有多个面板，必须全部结算无进程失败。每次只取清单中显式指定的一个完整对话面板。复核逐题选材、区间、正文、问答和原生判分，分别报告两版 SDK 共同有效和含对照的三方共同有效分母。失败不替换，不跨批补题。该路径只作开发诊断，不进入产品榜。

独立比较器的 `sdk_only` 和 `candidate_vs_control` 分别按推荐版与实验版、原生对照与实验版共同成功的题目计分。`on_common_control` 和 `against_control` 固定在三方都有判分的同一组题上。每组的 `all_attempted_difference_bounds` 保留各侧已知判分，只让该组缺失的判分取 0 或 1，计算实验减参照的差值上下界。这个范围不表示抽样不确定性。历史组重抽的区间见 `group_bootstrap_95`。

另看每组的 `by_context`。按最终送给模型的上下文摘要分为 `same`、`changed` 和缺少任一摘要的 `unrecorded`。每组 `attempted` 计入已交付但没有判分的题，`valid`、答对数、胜负和 `answer_changed` 只统计双方均有有效判分的题。未出现的计数为零。相同输入也可能改变回答或判分，不能把这部分变化归因于 SDK。不要从变化组单独挑题重算整批得分。

**固定历史多面板中的局部失败**　当同一开发批次仅含对话和 MemoryAgentBench 时，可以显式使用 `--panels` 按原顺序列出所有对照完整的面板，保留原 `--jobs`、轮换、模型、配置和题单。被排除的每个面板必须确有对照缺失，推荐版单方失败不能成为排除理由。启动和结算都会读取原件重新检查，`summary.json` 和 `paired.json` 的 `omitted_controls` 列出缺失数、总题数和原件摘要。复核 `compare_screens.py` 时显式传入相同的 `--panels`。被隔离的对话面板按上节单独冻结运行，不合并为完整批次。此路径不用于连续任务、旅行或 Full。

### 连续工具任务的单插件实验

从 `90349e8` 起，DB、OS 和 ALFWorld 的开发档也可用 `--evidence-plugin` 选择已登记的单个配对插件。先以同一检出运行推荐版和原生对照，再在完全相同的参数上指定 `--reuse-from` 和插件。不可叠加 `--pair-events` 或 `--session-order`。完整前缀仍须从空状态逐步执行，`--evidence-only` 不用于在线任务。需要离线核对时使用 `replay_pairs.py`。

评估入口复核实验版的每次注入。用 `screen_report.py` 另查推荐版，再用 `replay_pair_histories.py` 分别固定两轮实际前史，检验改动是在同一历史下影响了选材、顺序，还是仅在任务轨迹已经分叉后才体现。多次调用委托的策略不能按首次计费推断被拒绝的证据，因此不启用 `replay_product_history.py --delivery`。见[三组原生任务命令和回执](rank-and-neighbors.md#三组原生连续任务)。

从 `6ade11b` 起，双历史回放的 `delivery_boundary.first_change_by_history` 分别给出在两条实际前史内切换插件后第一次改变交付的题号，从 1 开始，无变化为 `null`。两侧都未变化的前缀归入 `before_change`，从任一侧首次变化起归入 `from_change`。两段分别计共同有效题与实验独胜、独负，合计须与原生配对报告一致。前缀分差不能归因于插件，后段仍可能受生成波动和前史差异影响。见 [ALFWorld 和 DB 实例](anchor-delivery.md#把首次交付变化前的分差分开)。

从 `5092c50` 起，`--evidence-plugin boundary.compose` 的开发装配同时保护原选择中的用户请求和原本完整的工具交互。旧版本仅保护用户角色，两者需要分开归档。参考[工具对保护与外层复序](anchor-delivery.md#重排时保留完整工具对)和[Travel 原生分叉核验](anchor-delivery.md#原生-travel-首尾预留开发回放)。SDK 可以组合插件，正式入口仍只接受推荐配置。

### 只调整连续原话的展示顺序

使用 `--evidence-plugin session.compose` 表示 `experimental/contiguous`，只把已选且原序号连续的消息按段聚合。`--session-order` 则只在每个会话原来的位置内复序，不能同时启用。离线对话比较器会按原始记录独立切段，核对引用、区间与实际顺序。见[复现命令与交付、答题两类结果](contiguous-delivery.md)。

## 单项答题校准

14 服务器的 `d994214` 检出，`--tier l2-3 --rotation 2026-W51 --jobs 1`。每项先跑推荐版与原生对照，再用 `--session-order --reuse-from` 固定同一对照，仅改变推荐版已入选证据的会话顺序。两轮都用 [screen_report.py](screen_report.py) 离线复核。下表的用时分别含启动、索引、生成、必要的判分及重试，不含另行复核。

| 面板 | 有效 / 尝试，历史组 | 原生对照 | 推荐版 → 复序 | 提升 / 退化 | 两轮秒数 | 少调对照模型 | 推荐侧召回 p50 毫秒 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| LoCoMo | 3/3，2 组 | Cachly 公开上下文 3/3 | 2/3 → 2/3 | 0 / 0 | 818.579 + 742.930 | 9 | 146 → 145 |
| EventQA 完整历史 | 3/3，3 组 | BM25 2/3 | 2/3 → 2/3 | 0 / 0 | 457.721 + 285.246 | 4 | 580 → 627 |

LoCoMo 三题都改变了交付顺序和回答文本，判分没有变化。EventQA 只有一道题的输入改变了顺序，三题答案均未变。两项的配对差值均为零，按组自助法区间均为 [0, 0]，样本太少，不能据此判断等效。两轮推荐侧的答题及判分请求数分别是 LoCoMo 7 → 10、EventQA 4 → 5，含重试。每项累计用时分别为 26 分 02 秒、12 分 23 秒，超出 L2 目标。模型请求耗时和重试远高于亚秒级召回，不能把两轮用时差当作复用节省量。暂不晋升。

| 14 上的回执目录，位于 `$B/receipts` | `order/paired.json` 的 SHA-256 |
| --- | --- |
| `l2-pair-d994214-IfkrUgNT` | `fc7687defc9f781a0ec40768a9a46646914235dff01172720565f46081e696bb` |
| `l2-event-d994214-qvUiN7u1` | `c1ddae9394e98caa0ef84161203827d83b1af23222d088b7bb70a510d69b77b8` |

早先 LoCoMo 的 `l2-d994214-Zq822Ii6` 在 SSH 中断前只保存了 2/3 题，原件单独保留，没有和后续完整运行拼接。可在[设置环境](#在-14-运行)后用以下命令复现，分别替换 `panel` 为 `locomo`、`eventqa-full`。

```bash
panel=locomo
common=(--tier l2-3 --panels "$panel" --rotation 2026-W51 --jobs 1)
"$V" benchmarks/evaluate.py "${common[@]}" --output "$D/$panel-base"
"$V" benchmarks/evaluate.py "${common[@]}" --output "$D/$panel-order" \
  --session-order --reuse-from "$D/$panel-base"
for variant in base order; do
  "$V" benchmarks/screen_report.py --root "$B" --run-dir "$D/$panel-$variant" \
    --output "$D/$panel-$variant-report.json"
done
```

### L3 轮换回归

14 上沿用 `d994214` 的推荐版执行 `"$V" benchmarks/evaluate.py --tier l3 --rotation 2026-W51-regression --jobs 3 --output "$D/base"`。共 22/25 对有效，没有复用对照，耗时 2,386.234 秒。回执目录 `$B/receipts/l3-d994214-FOylW9LG`，`base-report.json` 的 SHA-256 为 `758fbecf26d53f7ddf4758e0637ce67605ce5a13b7872399e5e292dbc7358259`。复查了 36 个原生判分和 5 次 DB 上下文注入。各项时间有重叠。

| 面板 | 有效 / 组数 | 原生对照 → 推荐版 | 按组差值 95% 区间 | 两侧答题与判断调用 | 召回 p50 / p95 毫秒 | 面板秒数 |
| --- | --- | --- | --- | --- | --- | ---: |
| LoCoMo | 5 / 4 | Cachly 4/5 → 5/5 | [0, 0.75] | 13 / 12 | 129 / 142 | 1,089.84 |
| LongMemEval-S | 5 / 5 | 全文 5/5 → 5/5 | [0, 0] | 12 / 13 | 180 / 212 | 1,243.85 |
| PersonaMem-v2 | 3 / 3 | 全历史 1/3 → 2/3 | [0, 1] | 10 / 7 | 89 / 144 | 1,913.94 |
| EventQA 完整历史 | 4 / 3 | BM25 4/4 → 4/4 | [0, 0] | 7 / 6 | 524 / 747 | 489.68 |
| DB | 5 / 1 | SkillNudge 4/5 → 4/5 | 单序列无法估计 | 23 / 23 | 52 / 77 | 1,142.36 |

每项尝试 5 题。Persona 全历史对照两次超时，其中一道推荐版也连接失败。EventQA 的 BM25 对照有一次连接失败。请求计数含失败重试，不含 SkillNudge 管理器的额外整理。复序预检发现对照不完整，未启动全轮复序。未将 L2 的成功项拼入 L3。39 分 46 秒超过 10～20 分钟的预估，尤其是模型超时、重试和连续任务的整理。轮换没有创造新的独立留出。

从 `67f6f55` 起，Omni 对话、MemoryAgentBench 和 Persona 的原生入口按整个 JSON 协议的指纹核对断点，避免取样键在落盘后由元组变成数组而被误判。用 14 上新生成的 LoCoMo 离线回执复制前两题恢复，三题的选材和上下文指纹全部一致，改变预算或题序的两个副本都被拒绝。原件在 `$B/receipts/checkpoint-67f6f55-pa38pynw`。这仅验证了原生入口协议，统一入口仍要求全新输出目录。

## 超长来源开发回放

[SDK 插件说明](../docs/guides/retrieval.md#超长来源的区间交付)和[离线入口](replay_overflow.py)。在 14 上固定同一开发输入、E5、48,000 字符、160 条和每条 1 字符开销。每步只写入已经发生的工具历史，再把下一问交给两套独立 SDK。保留原推荐版的完整交付，另在候选侧启用 2,048 字符的窗口。按原生请求复核旧日志，逐条检查来源版本、左闭右开坐标、原文切片、预算与交付顺序。首题没有可用历史，不计入下表。

| 冻结开发组 | 可配对请求 | 空交付，推荐版 → 加窗口 | 新增区间 | 累计费用，字符 | 单次最高费用 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 第一组 371 | 9 | 0 → 0 | 36 | 225,270 → 299,034 | 41,422 |
| 第一条 3～5 步完整链 1176 | 4 | 4 → 0 | 10 | 0 → 20,490 | 8,196 |

**结果边界。** 两组共 13 次配对，12 次增加了原文区间。对照已交付的 9 条完整证据均保留。没有回答或判分调用。这里只证明窗口能送到调用方，没有测到答案提升，命中一个区间也不能保证工具调用与返回成对。开发组不能作独立验证。

**原生答题失败。** 在 14 上用 `cfeaf47` 的 `--paired-overflow` 单独跑组 1176。推荐版与窗口版分别在记录 1、3 次交付后遇到 APIConnectionError，两侧分别用时 306.68、1,268.45 秒。整次进程 28 分 00 秒，双方有效 0/1，未生成官方指标。没有把同题早先的成功轨迹替换进来。原件 `$B/receipts/native-overflow-cfeaf47-K2Otb5rH/search.json`，SHA-256 为 `e70eadfc78ccc3e517cb6e4333ec40f2907f0768a90eeb7ac7d9a3b3ea27137f`。

**速度。** `b8b814c` 首组首次编码 6,235 个正文片段，耗时 537.55 秒。复用 12,470 次两侧正文向量后用时 17.65 秒，节省 519.90 秒。复用前后逐步选择和费用相同，查询每次重算。短组在 `cfeaf47` 首次编码 911 段，耗时 83.32 秒。

**单独优化定位开销。** `1575c40` 缓存请求内的查询词坐标，避免为每个重叠窗口重复分词。与 `cfeaf47` 的 13 次请求逐条核对，来源、版本、原文、区间、费用及两臂装配指纹一致。以下耗时是单轮观测，服务负载会影响数字。

| 开发组 | 推荐版 p50 / p95，毫秒 | 插件优化前 p50 / p95 | 插件优化后 p50 / p95 | 两侧合计回放秒数，优化后 |
| --- | ---: | ---: | ---: | ---: |
| 371 | 299 / 805 | 877 / 2,120 | 565 / 1,202 | 13.71 |
| 1176 | 79 / 116 | 180 / 364 | 116 / 195 | 3.24 |

推荐版列取 `1575c40` 同轮。另将首组先新后旧、再先旧后新各跑一遍。插件召回 p50 分别从 920 降到 584 毫秒、883 降到 485 毫秒。两次重复仍是同一组，不增加独立样本数。插件仍慢于推荐版，保留为可选项。

**复现。** 在 14 上按下一节设置变量，从 GitLab 检出所需提交，使用全新输出目录。旧版 `b8b814c` 只支持首组。缓存命中以回执为准，保留现有索引。最后一条命令在 `cfeaf47` 使用原生 Agent、工具和判分跑整组，限开发，运行时在终端输入密钥。两侧独立交互，发生分叉后不能认为历史相同。

```bash
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$V" benchmarks/replay_overflow.py --output "$D/first.json"
"$V" benchmarks/replay_overflow.py --offset 2 --output "$D/short.json"
A="$B/assets/memoryarena-browsecomp-b27b02bc"
"$V" benchmarks/official_memoryarena_search.py --upstream "$B/upstream/MemoryArena" \
  --panels "$B/receipts/memoryarena-search-panels-v1" --assets "$A" --index "$A/e5-index" \
  --tokenizer "$A/qwen3-tokenizer.json" --embedding "$B/models/multilingual-e5-small" \
  --budget 48000 --limit 160 --model qwen38_27b_junlian_tp4 --base-url "$MODEL_ENDPOINT" \
  --memory-profile recommended --paired-overflow --shard-count 110 --shard-index 2 --output "$D/search.json"
```

14 上的原件以 `$B/receipts/` 为根。两版都核对了[同一份历史回执](product-baseline.md#渐进搜索未通过验收)。

| 回放目录 | first.json SHA-256 | short.json SHA-256 |
| --- | --- | --- |
| `paired-cfeaf47-NKzNdYV7` | `4b50c4e66c0ff725afeaeed6618e492215ff38b828b51196cb61fb8a71747ede` | `0f9370d410404655566d9d1748a34b84d725f220ad7f9673d3dfafe0d2eb830e` |
| `paired-1575c40-5yTl7Xex` | `d846160a570178574b138ab3467b3b14bd8e4f2158a1c3e982686d8f61bea391` | `3f4d5eb5f3b1984be6b074656ad156559154d43c00533341a8ce32422cf2c682` |

冷、热回放在 `overflow-b8b814c-MqasN1p0`，交替复测在 `window-check-1575c40-VP5nfdju`。SDK 及评估测试分别通过 116 和 27 项，连同 Ruff 和 mypy 用时 7.89 秒。

### 用同一窗口插件执行原生短链

当前 `official_memoryarena_search.py` 使用 `--evidence-plugin`，取代历史版本的 `--paired-overflow`。复现上节 `cfeaf47` 时保留当时参数。在当前检出，将上节命令中的 `--paired-overflow` 换成 `--evidence-plugin overflow` 可重建相同的插件装配。也可单独指定 `term.window`、`whole_first.spans`、`whole_first.spans:2`、`compact.spans` 或 `word.window`。先用 `replay_overflow.py --offset 2 --evidence-plugin compact.spans --output "$D/offline.json"` 在已有前史核对交付，再用新的目录执行原生答题。

原生插件实验仅接受开发划分的一个完整任务组，固定 `--memory-profile recommended`、模型、向量、预算和真实交互顺序。推荐版与实验版分别新建 SDK，每步都用该侧当时可见的历史，两侧分叉后不能按同一输入解释差距。回执 `evaluation`、`experiment` 分别记录两份实际配置与指纹。第三方对照和正式验收入口不传插件。任务链有失败时保留原件，不能用离线轨迹代替实际答题。

在 14 的 `103d954` 用上节完整短链复核了接入。先在模型调用前核对原生入口生成的配置，五种窗口装配与相应冻结指纹一致。请求留出、非推荐配置、多组、未知插件均被拒绝。再按 `search_groups` 提供的实际写入顺序，调用 `memory_backend` 的 `add` 和 `wrap_user_prompt`，从第一问空历史开始，逐步核对原始正文、区间、顺序、实际费用、查询和 `normalize_query` 传输内容。两侧 5 次请求，推荐侧空交付 5 次，`compact.spans` 仅首问无历史，其余 4 次共交付 10 个窗口。没有重跑原生 Agent 和裁判。原件 `native-window-DiTBvaDz/audit.json` 的 SHA-256 为 `cb82054f942f0f7c2e863bb3c7b025914f40c521378943e36caff493f871b775`。

#### 直接比较两个窗口配置

从 `bb77547` 起，原生 Search 可在同一提交中做以下两种直接配对。每次只运行一项。用上文原生命令替换旧参数，给每次运行单独分配一个新目录。保留 `--memory-profile recommended` 作为共同装配起点。

| 实验 | 直接比较参数 |
| --- | --- |
| 仅增加窗口上限 | `--compare-from whole_first.spans --evidence-plugin whole_first.spans:2` |
| 仅要求追加窗口补充查询词 | `--compare-from whole_first.spans:2 --evidence-plugin whole_first.spans:2:new-terms` |

省略 `--compare-from` 时仍以推荐版为对照。直接配对只接受上述登记方向和一个完整开发组。回执的 `evaluation`、`experiment` 分别绑定真实配置，`arms` 按对照、实验记录，实际运行顺序由原始清单和任务标识决定。在运行检出用 `"$V" benchmarks/replay_search_screen.py "$D/search.json"` 核验各自历史和实际注入。相同问题在两侧可能有不同前史，不能用原生结果直接估计固定历史的字符节省。

对话和长文使用 `evaluate.py --evidence-only` 分别运行两种配置。两个目录可直接交给 `compare_screens.py "$D/before" "$D/after" --evidence-only`，比较器沿用相同的登记方向。协议、配置和选材按原提交复算。自 `ed54e1d` 起，`coverage.spans` 和 `whole_first.spans` 的展开配置包含 `require_new_terms`，旧回执应在原检出复核。

### 仅在选材为空时补超长原文

在 14 用 [4ef14b1](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/4ef14b127fa1af02551e060b071ac7aeb70d4a41) 的真实 SDK 和 E5，在相同来源版本、问题和预算下比较推荐版与 `excerpt_fallback.compose`。Search 重放开发组 371、599、1176，依真实顺序写入历史。统计只包括已有前史的 20 次请求。对话各用 5 份完整开发历史，每份取冻结回执的首个问题。每次使用 48,000 字符、160 条上限及每条 1 字符的固定展示开销。未发起答题和判分。

| 固定历史 | 请求 | 空交付，原配置 → 回退 | 原样保留的非空交付 | 新增原文区间 | 两侧纯召回总用时，秒 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Search | 20 | 11 → 0 | 9 | 38 | 7.35 → 10.28 |
| LoCoMo | 5 | 0 → 0 | 5 | 0 | 0.81 → 0.73 |
| LongMemEval-S | 5 | 0 → 0 | 5 | 0 | 1.15 → 0.95 |

19 次非空交付逐条比较完整证据对象，均一致。新增区间来自 Search 组 599 的 7 次请求（28 段）和 1176 的 4 次请求（10 段）。逐项检查区间与原文切片一致，所有交付均在预算及条数限制内，11 次新增交付均至少含一个查询词。固定历史的合计实耗 528.36 秒，编码 8,078 段、复用 35,828 段。纯召回计时包含窗口定位，不包含历史写入与编码。此轮只能判断原文交付变化，查询词命中也不能证明答题所需的上下文完整。

在 14 的 GitLab 检出复跑。已保存的脚本按原题单和原回执指纹选择历史，输出由新目录接收。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/excerpt-fallback-cvKqouOb"
OUT=$(mktemp -d "$B/receipts/excerpt-fallback-replay-XXXXXXXX")
cd "$R/checkout"
git rev-parse HEAD
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" -P "$R/replay.py" "$B" "$OUT/real-coverage.json"
```

旧目录中 `replay.py` 的 SHA-256 为 `a4d4cd8416c3805ce72e332d39f60e26c6569aaba9d28703cc3805f961b10b26`，`real-coverage.json` 为 `92df701131bac93ca36bee73c51ae3b26536d286a5b1c0afd3487e39dd8053a6`。重复运行比较交付摘要、区间数和字符数，计时和缓存计数另记。

[6bfdad5](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/6bfdad5) 起可按[原生短链命令](#用同一窗口插件执行原生短链)传 `--evidence-plugin excerpt_fallback.compose --shard-count 110 --shard-index 2`，并用 `replay_search_screen.py --root "$B" "$D/search.json"` 逐臂复核。组 1176 有 5 步，选它是因为固定前史中有 4 次空交付，按开发例归档。候选与原推荐版共用 48,000 字符、160 条上限、原生任务、工具与判分，分别从空历史执行。14 上预检了实际插件装配并通过 SDK 179 项、评估 36 项和 Ruff 检查。原生运行使用独立目录 `$B/receipts/search-empty-fallback-oigUObVu`，以共同有效的整组判分结算。

#### 第 1176 组的原生判分与复核

在 14 的冻结版本 `6bfdad5`，第 1176 组取得 1/1 组共同有效和 5/5 个共同有效步骤。离线工具按两侧各自的实际历史重建 10 次交付，核对 58 次 Agent 调用及 10 份原生判分。第三步开始，两侧的历史指纹不同，耗时和调用量可能受后续动作选择影响。

| 原生结果 | 推荐版 | 空选材回退 |
| --- | ---: | ---: |
| 正确步骤 | 第 2、3、4 步 | 第 2、4 步和最终题 |
| SR | 0/1 | 1/1 |
| PS | 3/5 | 3/5 |
| 空交付 | 5/5 | 1/5 |
| 原文区间 | 0 | 6 |
| 实际传入的记忆正文字符总数 | 0 | 59,556 |
| 召回 p50 / p95，毫秒 | 89.46 / 133.27 | 92.62 / 248.62 |
| Agent 调用数 | 33 | 25 |
| 整臂用时，秒 | 296.83 | 208.11 |

回退版答对最终题，同时少答对第 3 步，PS 持平。组 1176 在固定历史中已观察到空交付，此轮仅作为开发信号。两侧都保留原生工具、裁判和答题预算，未使用预留组。

原件目录同上。`preflight.json`、`search.json` 和 `replay.json` 的 SHA-256 分别为 `e22efc8ff25d329174c43053ebc4210b476ac14b88fac8457a1900d976f63b42`、`bb238885a4b5f344b4a6c446640235082fbbcf44a2c7e801b7ef8a4a3dc138fc` 和 `bc0ed8d1efc59e7b270bce9dae1f9e11ab36c11c20281232d4f0b82889331218`。`d7075f8` 复核这两种装配的配置指纹与预检一致，并验证回退只作为原生 Search 的开发配对参数出现。

轮换实验沿用同一冻结版本。选择过程仅使用开发面板的任务长度和组编号，从 13 个五步组里取 `sha256("excerpt-fallback-native-development-v1:" + native_id)` 最小的组。不再次选取本轮已使用或已排队的 371、599、1176、1238、1068、350。选中 1211，命令中的分片参数为 `--shard-count 110 --shard-index 100`。`$B/receipts/search-empty-fallback-rotated-pBv7AdQU/selection.json` 的 SHA-256 为 `72285ec5312866c22163a8c97bc0bfd42c6cf7c2aa159ff92837588ae2bbf06f`。

第 1211 组原生运行取得 1/1 组、5/5 步共同有效。推荐版答对末题，组级 SR 为 1、PS 为 1/5。回退版没有答对步骤，SR 和 PS 都为 0。两侧首条 Agent 请求完全相同。推荐版五次全部空交付，回退版只有首问空交付，其余交付共 10 个区间、20,490 字符。两组开发实验的末题结果各赢一组，回退版没有稳定增益，保留为可选策略。

在冻结 `6bfdad5` 上独立回放通过，重新构造两侧共 10 份记忆注入，核验 220 条 Agent 请求和 10 个原生判分。两侧从第 2 步起使用不同的前史。推荐版核对 114 条请求，回退版 106 条；回退实际传入原生 Agent 的记忆正文为 20,486 字符。回放重建了 10,706 段正文的 E5 向量，无新增答题、裁判或原生工具请求。

轮换 `search.json` 的 SHA-256 为 `0b864c13ded8a91f2689a3a8797ee7f77b7feb1a09b72fca3dd3c93cb73cbcec`，`replay.json` 为 `f5cff8c7b528077cf757a8cbabee6e5fb4a9696d29c331f3e85ac6a58c4b2b1f`。

### 原生 Search 开发配对与独立复算

在 14 的 `7ebaf8b` 检出运行上面的原生命令，将旧参数 `--paired-overflow` 改为 `--evidence-plugin whole_first.spans:2`，固定 `--shard-count 110 --shard-index 2` 和一个全新输出目录。对照是推荐版。实验开启词法定位、全文优先和最多两个不重叠的窗口。这组只对比整套装配与推荐版，不能单独归因于第二个窗口。[同版本单窗和双窗](lexical-evidence.md#双窗在完整-search-开发历史上的开销和覆盖)另在固定历史上比较。

**首个开发组。** 整条五步任务双方均完成，1/1 组有效。最后一问推荐版失败、双窗成功。逐步得分分别为 `0 1 0 1 0` 和 `0 1 0 1 1`。两侧首问都没有前史，从第 2 步起实际前史不同。结果只说明这次完整交互的差异。没有独立任务组区间，不计入正式产品榜。

| 单组实际交互 | 推荐版 | 双窗 |
| --- | ---: | ---: |
| SR / PS | 0 / 0.40 | 1 / 0.60 |
| 空交付 / 5 次 | 5 | 1 |
| 摘录区间 / 累计字符费用 | 0 / 0 | 20 / 16,040 |
| 原生轨迹可核对的 Agent 请求 / 判分 | 41 / 5 | 31 / 5 |
| 召回 p50 / p95 毫秒 | 100 / 303 | 157 / 442 |
| 该侧交互秒数 | 314.139 | 252.710 |

Agent 请求按保存的原生 API 调用计，不含网络层重试。用 [replay_search_screen.py](replay_search_screen.py) 从该侧上一步的原生回答和工具轨迹重建 SDK，再核对实际传入的材料、选材顺序、历史摘要、每轮工具调用携带的用户消息、原生答案提取、裁判解析及整组评分。该脚本用于开发配对的词法窗口装配，不调用模型服务或重新执行工具。首次重建用时 200.479 秒，新增编码 1,960 段，复用 260 段。10 次 SDK 注入及判分、72 次 Agent 调用的传输证据全部通过。

```bash
cd "$B/checkouts/evolution-7ebaf8b619"
A="$B/checkouts/evolution-fa04b29694/benchmarks/replay_search_screen.py"
D="$B/receipts/multi-native-search-1ibHuZdP"
T=$(mktemp -d "$B/receipts/search-native-check-XXXXXXXX")
"$V" -P "$A" "$D/search.json" > "$T/check.json"
```

14 上 `multi-native-search-1ibHuZdP/search.json` SHA-256 为 `07518ea2db6dabcbd7a6dbf30f2d84346de130287f3f7d12759265d246ee44bc`，`search-native-check-zZP9rnwy/check.json` 为 `13742440a50a97968cbbb6726096c71fe10bb246cbc31f008c95c86a5bbbf6cb`。复核时缓存状态不同会改变编码计数，核对 `deliveries` 和 `metrics`，不能要求新的复核文件逐字节相同。

#### 按清单顺序再跑两组

首组之后，按同一协议继续开发清单下标 3、4。分别使用 `--shard-index 3`、`--shard-index 4`，输出到新目录的 `group-3.json`、`group-4.json`。完整执行后均用上文脚本复核。没有补跑失败的任务组，也没有重新使用旧模型答案。

| 下标 | 共同有效 | 推荐版 → 双窗 SR | 推荐版 → 双窗 PS | Agent 请求数 | 原生判分数 | 每侧墙钟秒 |
| --- | --- | --- | --- | --- | --- | --- |
| 3，计划 7 步 | 0/1 | 无 | 无 | 35 / 35 | 0 / 0 | 350.553 / 344.025 |
| 4，计划 5 步 | 1/1 | 1 → 1 | 0.80 → 0.80 | 25 / 19 | 5 / 5 | 1,044.985 / 557.990 |

**下标 3 的失败发生在写入任何前史之前。** 重新检查两侧原生首问、传输内容和原始响应。均为空历史，35 轮全部以工具调用结束，各有 69 条工具调用，没有输出文本块。按[固定的原生答案提取规则](omni-protocol.md#渐进搜索原生答案与上下文上限)回退到完整结果，推荐版 8,891,247 token、双窗 8,889,756 token。远超 262,144 token 上限。两侧均记录 `SearchAnswerTooLong`，没有发送裁判请求。双窗此时还没有可选的历史，记忆选择策略无法修复这一次失败。未用空答或截断答案替代。该组只复核了首问的空历史、日志及超限判断，没有完整轨迹评分。

下标 4 两侧逐步得分均为 `1 1 1 0 1`，从第 2 步开始前史不同。空交付 2 → 1 次，双窗交付 14 个摘录。召回 p50 / p95 从 73 / 123 变为 106 / 364 毫秒。独立复核再次验证 10 次实际 SDK 注入和判分。两组复核各用 131.950、172.753 秒。

**三组开发样本合计 2/3 组有效。** 两个有效组同为五步，推荐版 SR 1/2、PS 0.60，双窗 SR 2/2、PS 0.70。首组用于试跑，后续两组只取得一组有效平局。不能把两组相加解读成稳定提升，不能把 10 个步骤计作 10 个独立任务。保留推荐版。这次首组两侧合计交互 9.45 分钟，后两组串行交互合计 38.29 分钟，均未计加载和独立复核。后续组超过日常跨场景回归的时间预估，较慢组包含长工具交互及无文本时的超限核验。

| 14 上的原件 | SHA-256 |
| --- | --- |
| `multi-followup-lfna5v2k/group-3.json` | `f18a8dc4dca5962b39f5fc53bba8c5a2731495a80d90896c97305aec93b12314` |
| `search-native-check-lGZupt67/check.json` | `188e8447ab6378a9f598366bd7cf042707ac71a6bb28d05ef90a969da087fa4f` |
| `search-oversize-kZXmj45P/counts.json` | `5a59f5e021d8ef1c9ecfa73b4363b3891b50e11d05fa66b1c2b241fa50837df0` |
| `multi-followup-lfna5v2k/group-4.json` | `2095756fb06a5c1245919c981717990fb41ed37a273cd527f32094c4c59b742f` |
| `search-native-check-cnyGK8Cl/check.json` | `0dfb0d56064f7d4f77e35bec658f6be3632c6b1854ff4fc3cd5ca077687b5d19` |

#### 窗口组装与官方 BM25 配对

`--candidate-evidence-plugin` 将一个已登记的窗口策略绑定到 SDK，用原生 BM25 作为强对照。每侧都从空历史开始，完整执行同一组子题和最终题。同组的模型预算、工具、答案提取与评分协议一致。候选沿用统一 SDK 的 48,000 字符和 160 条上限，BM25 沿用官方内部预算。运行器记录候选实际生效的配置摘要和逐步交付，把这次运行标为开发实验。`--evidence-plugin` 则用于两个 SDK 策略的同组消融。

在 14 的冻结检出运行下列命令。按 `index::37` 选择第 5 个分片，保留组内完整顺序。服务地址和凭据从宿主环境提供。原生续跑用相同路径、检出和命令，保留通过复核的原臂及已有失败记录。

```bash
B="$HOME/best-memory-eval"
A="$B/assets/memoryarena-browsecomp-b27b02bc"
D=$(mktemp -d "$B/receipts/search-native-window-bm25-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$B/venv/bin/python" -P benchmarks/official_memoryarena_search.py \
  --upstream "$B/upstream/MemoryArena" --panels "$B/receipts/memoryarena-search-panels-v1" \
  --assets "$A" --index "$A/e5-index" --embedding "$B/models/multilingual-e5-small" \
  --tokenizer "$A/qwen3-tokenizer.json" --model qwen38_27b_junlian_tp4 --base-url "$MODEL_ENDPOINT" \
  --baseline bm25 --memory-profile recommended --budget 48000 --limit 160 --split dev \
  --candidate-evidence-plugin whole_first.spans:2 --shard-count 37 --shard-index 5 --output "$D/search.json"
env -u BEST_MEMORY_API_KEY -u MODEL_ENDPOINT "$B/venv/bin/python" -P benchmarks/replay_search_screen.py \
  --root "$B" "$D/search.json" > "$D/replay.json"
```

离线复核使用保存的模型响应和原生工具观察，逐组重建 BM25 和 SDK 的前史、实际传入的正文及判分。失败的残缺轨迹只按已有证据核对。正式对照仍需完整冻结面板和至少 100 个共同有效任务组。预留组入口保持冻结。

`ef47b9e` 在 14 通过 178 项 SDK 测试、36 项评估契约测试和改动文件的 Ruff 检查。用已有原生 BM25 冒烟回执逐步复现 10 次交付和 137 条 Agent 调用记录。用原冻结 SDK 重放另一组双臂回执，核对 10 次交付、10 次原生判分、72 条 Agent 调用和 20 个窗口区间。两次核对均未重新访问模型或工具。预检还验证了开发分片选中的 `1238`、`1068`、`350` 及其共 20 个原生步骤，实用配置摘要为 `2f98eb1f8b25161e66909390e0ca2383ad5ac4a3e711ea48fc14b2ad632a3043`。预留分支拒绝这个开发选项。

新配对原件在 14 的 `$B/receipts/search-native-window-bm25-0e1dPscm`。`preflight-plan.json`、`preflight-bm25.json` 和 `previous-sdk-replay.json` 的 SHA-256 分别为 `ccd1878423ae9b43592d3014a1644cb78b40e325e77601b6d13d9eb1af5ed0cb`、`73bab0424a44532210b4da9891b5f8d049aeca349285d5e4118f7a9f56b57f2a` 和 `412c7c39536bd60f9ac355577011aeb7ee7d663dc5c726c3e9ddb7c62f908da5`。

三组原生运行已结束，共同有效 **2/3 组**、15 个完整的任务步骤，实验版和 BM25 的组级 SR、PS 都是 0。第 3 组两侧在首个子题失败。核对三组第一条原生模型请求的摘要，两侧逐组相同。失败组的首题处于空记忆状态，两侧各到 35 次 Agent 调用仍无文本块。原生提取回退到完整结果，分别达到 6,617,384 和 6,617,161 token，裁判窗口无法容纳。原件保留双侧失败，未提交空答案或修改裁判。该组的失败先于任何历史可供召回。本轮样本用于开发诊断，未取得可晋升的收益。

独立回放退出码为 0。两组共复核 30 个原生判分、268 条 Agent 请求及其中 15 次候选交付的 97 个原文区间，另复算第 3 组两侧的原生答案超限。共同有效组里，实验版实际注入 78,580 字符，BM25 为 297,894 字符。可核对的 Agent 请求分别是 148 和 120，不含超限组和网络重试。

`search.json` 的 SHA-256 为 `97aa1ba56674d22f407767727f12e1bb1fe1e95d42410070c11734281a2b3a3c`。`first-request-audit.json` 为 `ff344390c2eb6ef95b81d1fbb5d3e2f0801c9a0dd9447c421732e45e608a3094`，以原生日志的首条 `api_calls[0].raw_request`、动作调用数及文本块数为依据。`replay.json` 的 SHA-256 为 `0d90bbc6ebd4847bd5e733d1cb201e2692b0601643501ee4b3badbe27c949059`。

### 复核按整组拆分的 Search 历史

使用 [audit_search_windows.py](audit_search_windows.py) 从原生历史重新核对窗口交付。双窗配置按来源核对实际有序区间，相邻两窗合并为双倍宽度，分隔符计入费用。`windows` 统计合并后交付的区间数。按 `--offset` 顺序传入不重叠且覆盖完整面板的原件。每个文件都要有共同完成的组。脚本复核原始协议、题序、历史和版本，逐条从当时已有的正文截取区间，核对选材摘要及计费。没有成功完成的组保留在尝试分母中。输出不含原文。只用于固定轨迹诊断，不能由此推算原生得分。

```bash
# 在实验原检出中按本节环境运行。审计脚本可来自单独的 GitLab 检出。
A="$B/checkouts/evolution-f6a7ae4c6c/benchmarks/audit_search_windows.py"
"$V" -P "$A" --evidence-plugin whole_first.spans "$D/window.json" > "$D/verified.json"
```

若从头运行整批，上例的 `window.json` 由 `"$V" benchmarks/replay_overflow.py --groups 110 --evidence-plugin whole_first.spans --output "$D/window.json"` 生成。新目录内也可分别运行以下分片。分片不会把一个任务组拆开。多进程共用精确有序的正文批次缓存，冷编码费用和墙钟不能从各进程耗时相加得出。

```bash
parts=(0 10 16 20 25 29 33 110)
for ((i=0; i<7; i++)); do
  offset=${parts[i]}
  "$V" benchmarks/replay_overflow.py --offset "$offset" --groups "$((parts[i+1]-offset))" \
    --evidence-plugin compact.spans --output "$D/$offset.json"
done
"$V" -P "$A" --evidence-plugin compact.spans "$D"/{0,10,16,20,25,29,33}.json > "$D/verified.json"
```

### 两种窗口策略在全部既有 Search 轨迹上的结果

对[产品 v1 的 110 个开发组](product-baseline.md#渐进搜索未通过验收)执行上面的单进程命令和七分片命令。35 组两侧共同完成，75 组仍然无效。268 次请求中首问没有前史的 35 次不参与选材比较。剩余 **233 次有前史的请求中，原推荐版有 195 次没有交付，两个窗口实验均降至 0 次**。整个回放只重新执行 SDK，没有模型答题与判分。旧版答案提取方式、已发生的后续观察和任务有效性均保持不变。

每个实验都以自身提交里的推荐版为参照。用 `f6a7ae4` 的核验器从原生记录重建每步可见的来源版本、顺序、原文区间和计费，全部通过。再核对两批每步的查询、前一步写入摘要、推荐版选材、顺序和费用。全部相同。两种实验交付的 233 次选材、顺序、区间及费用也相同。代码提交不同，不能由此比较两者的原生答题表现。

| 233 次历史请求 | 推荐版 | 全文优先 `57d6871` | 保护完整来源 `d9c2c54` |
| --- | ---: | ---: | ---: |
| 有交付的请求 | 38 | 233 | 233 |
| 完整来源 / 区间 | 41 / 0 | 36 / 935 | 36 / 935 |
| 累计交付字符费用 | 1,124,333 | 1,642,609 | 1,642,609 |
| 召回 p50 / p95 毫秒 | 各轮分别见下 | 744 / 2,576 | 1,021 / 3,986 |
| 同轮推荐版 p50 / p95 毫秒 | — | 376 / 1,127 | 516 / 1,838 |
| 新编码 / 复用正文段 | — | 56,689 / 302,145 | 128,804 / 230,030 |
| 运行墙钟秒 | — | 9,090.419 | 6,158 |

两轮分别有 232 次请求改变选材，新增 930 次来源引用，没有移除已交付的来源。但有 **2 组的 5 次请求** 把原本完整交付的来源缩成 800 字符摘录。原本这些请求各有一条约 46,100 字符的全文。全文优先按排名逐条试放，前面几个窗口可能占用它的预算。`compact.spans` 保护的是全文优先方案内的完整引用，这 5 次仍有缩短。其余 228 次中不应把各个窗口当作彼此独立的答题样本。

两轮开始时间、并发和缓存状态不同。分片墙钟取启动至所有分片结束的时间，未把并行耗时相加。两份回执的累计交付摘要都是 `181871470aee89896535f55573f0a7f18858e538fcc4db8ffae33d39c3904e90`。14 上的原件如下，七分片按上文列出的顺序直接拼接字节后计算 SHA-256。

| 原件 | SHA-256 |
| --- | --- |
| `search-transfer-Td4C3Bm3/window.json` | `262694ced0123cc2c74d34e3457078ad43fd212c27ab2d568fe32411b1df0102` |
| `verified-history-uNRm65XZ/check.json` | `ef39b18d9b38ad27919d23c3fedce790133e2c2a9ac201783fcd2b08c6055157` |
| `search-compact-M3VCbIeU` 七分片 | `9700022188338694dca414b2d65de86aa14ba4e04ee2d5367a04ec478a7fffc2` |
| `verified-history-txT7Bime/check.json` | `3dceeabced0d3eedeb3e42801691c27b75da2a3145ba3342d11fc4d4c966205b` |
| `window-cross-bULNwShm/comparison.json` | `83a147e2281095726f526e3f3ccaf23af4dbb02d3e8320cc84151b1e6c439663` |

### 固定窗口内保留标题

在 14 的 `73fa3e7` 检出中沿用上面的环境。两侧均启用 2,048 字符窗口，唯一变化是 `header_chars` 从 0 改为 256。只统计超长来源交付区间中出现的查询词，同一请求内同一词只计一次。开发组 294 用来检查另一条完整短链。没有使用题型、答案和判分。原件在 `$B/receipts/heading-73fa3e7-CW7NEvKw`。

```bash
for i in 0 2 4; do
  "$V" benchmarks/replay_overflow.py --with-header --offset "$i" --output "$D/heading-$i.json"
done
```

| offset / 组 | 请求 | 含完整首行的窗口 | 查询词覆盖 | 新增 / 丢失 | 两侧各用字符 | 回放秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 / 371 | 9 | 1 → 36 / 36 | 112 → 121 / 145 | 11 / 2 | 299,034 | 15.60 |
| 2 / 1176 | 4 | 1 → 10 / 10 | 98 → 106 / 121 | 9 / 1 | 20,490 | 3.78 |
| 4 / 294 | 4 | 0 → 7 / 7 | 75 → 86 / 130 | 22 / 11 | 82,347 | 70.34，冷编码 789 段 |

17 次请求的来源、版本、顺序及每次实际费用一致。完整首行由 2/53 增至 53/53，词法覆盖由 285/396 变为 313/396。新增 42 个词的同时也丢失了 14 个词，第三组损失最多。只证明交付内容变化，不能推断工具交互完整或答题质量提高。继续默认关闭。关闭时前两组逐步选择和费用与 `1575c40` 一致。SDK 117 项和评估 27 项连同 Ruff、mypy 在 14 上共用时 7.088 秒。

| 原件 | SHA-256 |
| --- | --- |
| heading-0.json | `c1df7fd73f6f5532b95ed7b0e2b2dc7fb83670dca29180372231a53adb790ae0` |
| heading-2.json | `d2dbe4b8902d9b50202d8c7254f9fea9159c6c573a38c5fe9d72ad2380d49d12` |
| heading-4.json | `7b0a143684d7a5c0dc8a26df19fb8db7d77990c2b954007584ed0e82108f0bf6` |

<a id="在-14-运行"></a>

## 在评估机运行

后续评估机为 `liyigang@192.168.110.24`。迁移验收后，可以从本机指定远端执行已提交的 HEAD，或用同一地址作为本地资产来源。启动器通过 SSH 发送 Git bundle，在评估机核对提交后再启动评估。模型令牌通过另一次 SSH 的标准输入传递。

```bash
export BEST_MEMORY_EVAL_SSH=liyigang@192.168.110.24
uv run --no-project scripts/eval.py --remote "$BEST_MEMORY_EVAL_SSH" --prepare-only --panels persona
uv run --no-project scripts/eval.py --remote "$BEST_MEMORY_EVAL_SSH" --tier l2-3 --panels persona
```

直接登录评估机时，从已核验的干净检出根目录执行。纯召回诊断使用本机 E5、完整开发历史、冻结题单与上游评估代码。在线答题另需通过宿主 `MODEL_ENDPOINT` 注入模型地址，启动后在终端输入令牌。每次使用独立的输出目录。依赖和数据位于 `$HOME/best-memory-eval`，可用 `--root` 指定等价资产根目录。14 上的历史运行结果按原主机和原协议复核。

```bash
set -eu
B="$HOME/best-memory-eval"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1
V="$B/venv/bin/python"
D=$(mktemp -d "$B/receipts/dev-XXXXXXXX")
batch=2026-W51
next=2026-W51-regression
"$V" benchmarks/evaluate.py --evidence-only --output "$D/evidence"
```

纯召回改动先跑上面的离线命令。仅执行 LoCoMo 和 LongMemEval-S 的完整历史写入、建索引和推荐版召回。结束后独立对照消息或会话标注，报告至少命中一条和全部命中的题数。消息级或会话级覆盖无法证明答案正确。执行完整 Quick 时使用下方第一条在线命令。其他两条分别用于 Standard 和单项复测。

```bash
"$V" benchmarks/evaluate.py --tier quick --output "$D/quick"
"$V" benchmarks/evaluate.py --tier standard --output "$D/standard"
"$V" benchmarks/evaluate.py --tier quick --panels persona --rotation 2026-W50 --output "$D/paired-persona"
```

单项复测不计作完整 Quick。新一周仍需复现原题时使用对应的批次号。默认按配置文件顺序调度。根据[第二轮实测](#整套-quick-第二轮实测)调整后，Quick 首批启动旅行、LongMemEval-S、PersonaMem-v2、LoCoMo、ReDial 和完整长度 EventQA。默认并发为 6 个原生入口，使用 `--jobs` 改变同时运行的面板数，不改变每个面板的原生交互。

**原生运行环境。** 在 14 上复查 `3d41ca1` 的实际入口，Python 为 3.12.13，ONNX Runtime 为 1.20.1，Tokenizers 为 0.22.2。两项 Omni 对话及 DB、OS、ALFWorld 的 NumPy 为 2.4.1。PersonaMem-v2、MemoryAgentBench 和 MemoryArena 的 NumPy 为 2.5.5。每个面板两侧共用本面板的入口和依赖。各面板之间仍有原生依赖差别，不能直接横比延迟。开发缓存按实际版本隔离，直接执行复核脚本时也要使用对应的 `PYTHONPATH`。

### 启动和判分失败

在线启动时只输入模型令牌本身。不要粘贴 `Bearer ` 前缀、引号、命令或读取令牌的表达式。[62621c7](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/62621c73bb1f0b8a706ef7b6a7be0f79c1092dac) 在创建输出目录、登记留出和派发任务前检查 Bearer 格式。这个检查不调用模型，无法识别格式正确但已过期或未获授权的令牌。纯召回不要求令牌。

[744d556](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/744d55642a8b7ff3e29338eaaaa49060b87273b7) 起，任一开发档中任一面板没有共同有效的判分时，该面板的尝试数、失败数和耗时保留在 `summary.json`，`failures` 记录 `NoValidPairs`，进程以失败状态退出。该面板不登记对照，不签发整轮成功报告。两侧都答错仍是有效配对。个别失败继续按实际分母披露。连续任务和旅行还必须通过原生完整性复核。

遇到 401，先核对认证和模型服务。保留失败目录，修正后使用同一提交、题单、轮换批次和并发数，在新目录启动。确认整次派发没有任何有效对照时可使用 `--fresh-controls`。已有有效对照的运行仍用自动复用。Full 的验证和最终留出受一次派发约束，不得靠更换目录重置。

在 14 上用第七轮首次启动失败的 LoCoMo、LongMemEval-S 和 ReDial 回执离线回放，三个面板共 0/35 对有效，新入口报告三个失败项，未写入索引。换成第六轮原件，三个面板共 34/35 对有效，可正常结算。另验证 8 种非法输入均在启动工作进程前被拒绝。以上核对未发起模型请求。

### 一条命令复核 Quick 或 Standard

在 14 的干净 GitLab 检出上运行。先等 `evaluate.py` 结算，再执行下面的命令。把 `Q` 指向该轮输出目录，`D` 使用上文新建的目录。这一步不向生成服务或裁判发请求，也无需传入凭据。

```bash
Q="$D/quick"
"$V" benchmarks/screen_report.py --run-dir "$Q" --output "$D/quick-report.json"
```

[复核入口](screen_report.py)从 `summary.json` 取出实际运行的面板，逐一用对应的 Python 环境核验原件。每份复核都要与汇总、原始回执和共同有效数一致。输出文件必须是新文件。只复测部分面板时，`missing_panels` 列出本档未执行的项目。运行未结束、进程失败、连续轨迹断裂或旅行组不完整时无法生成成功报告。Full 仍使用自己的原生复核流程。

| 报告内容 | 使用方式 |
| --- | --- |
| `workload` | 合计尝试、共同有效、失败和复用的题目或任务数。只衡量工作量，禁止据此计算跨任务准确率 |
| `panels.<面板>.audit` | 对话、PersonaMem-v2 和 MemoryAgentBench 重放原生判分。旅行核验计划、记忆交付和官方评分。DB、常规 OS 和 ALFWorld 重建每题首轮注入，不重新执行环境动作或工具，不能替代正式环境回放 |
| `arms`、`difference`、`wins`、`losses`、`ties` | 两臂共同有效的原生分数、候选减对照和逐题胜负平。ReDial 使用 Recall@5，InfBench 使用摘要 F1，旅行另保留分组原生指标 |
| `groups`、`group_bootstrap_95` | 按完整对话、用户、上下文或起始行程整组重抽 10,000 次。连续前缀视为一组。只有一组时区间为 `null`，小样本区间只用于排查 |
| `recall_ms`、`elapsed_seconds` | 候选召回调用量、p50 和 p95，以及原始面板或整轮耗时。并行面板的秒数不能相加计算墙钟 |
| `arms.<方法>.answer_judge_calls`、`saved_calls` | 本轮可计的回答和判分请求，以及因对照复用省去的请求。未计量的旅行请求为 `null`，原生步数与已记录的 token 统计见 `audit.activities` |

这是同一轮候选和对照的比较。比较两次候选使用 [compare_screens.py](compare_screens.py)，比较耗时使用 [screen_costs.py](screen_costs.py)。涉及复序的交互重放要求使用原始运行提交。禁止把单轮报告当成复序收益、独立留出或 SOTA 证据。

### 重现开发批次的分层取样

仅验证题目全部来自开发池，会漏掉合法题目之间的互换。在 14 上用第三轮 Quick 的临时副本，将周次从 `2026-W50` 改为 `2026-W51`，重新计算原件及缓存计数的摘要。旧复核器仍然接受 PersonaMem-v2、LoCoMo 和 FactCon 单跳的原题单。未修改原始文件。

从 [1bc53d6](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/1bc53d61c1138d451351f18fb75079b8ec6dff45) 起，固定历史面板复核从原生输入重建开发池。对照任务类型、完整历史长度和问题长度，按该档位和周次调用原取样器，复算种子、题池摘要、有序题单及题单摘要。两项离线对话统计也执行这项核查。原生在线前缀与旅行沿用各自的连续性和完整组复核。开发取样字段不会送进 SDK。

在 14 服务器用 `7586686` 的真实 Quick 题单重放 8 个分层面板，75 问全部一致。另从相同开发池只生成 Standard 题单，共 250 问，未调用模型或计分。每项分别更换周次、种子、题池摘要、同池题目和取样方法，同池换题同时重算清单摘要。40 次错误输入均被拒绝。两个对话面板原有的 30 问离线回执重新统计后结果不变。

### 检查标注消息是否完整交付

从 [a67a373](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/a67a37338a561b4a70e5d7a9845e681f6517ea84) 起，`--evidence-only` 在 `summary.json` 的 `results.<面板>.message_coverage` 中记录标注原文的交付情况。原来的 `any` 和 `all` 仍统计标注 ID。LongMemEval-S 可能在同一会话中召回其他消息，LoCoMo 也可能只交付一条消息的部分区间。评估端在 SDK 返回后按实际顺序和区间重建上下文，核对长度和摘要，再对照标注。标注、命中情况和题目分层不会传入召回策略。

- `annotated_questions` 只统计所有标注都能定位的题。没有消息标注的题列入 `questions_without_marked_messages`，存在无法定位标注的题列入 `unresolved_questions`，两者都从消息分母中排除。
- `full_messages`、`partial_messages`、`missing_messages` 分别统计整条交付、只交付部分字符和完全缺失，合计为 `marked_messages`。同一条消息在不同问题中分别计算。`questions_with_full_messages` 要求一题所有标注消息均完整交付。LongMemEval-S 按会话的实际出现位置区分重复 ID，`all_sessions_incomplete_messages` 单列命中全部标注会话仍缺少完整标注消息的题。
- 只在全部完整交付的题中统计同一会话有多条标注的题数和发生倒序的题数。纯召回时没有答题结果，因而不会生成任何错题归因。

在 14 上按下列命令复测固定的开发题单。两项共用时 **33.452 秒**，复用 19,110 段正文向量。查询照常计算，答题及裁判调用均为零。选题、配置和交付摘要均与 `8b4c38d` 一致。用同一逻辑复算已有 114 对 LoCoMo 与 119 对 LongMemEval-S 产品基线的交付报告，两份文件与原件逐字节一致。

| 开发面板 | 全部 ID 命中 | 可定位的题 | 完整消息 / 标注消息 | 部分 / 缺失消息 | 全部消息完整的题 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 12/15 | 14/15 | 20/22 | 0 / 2 | 12/14 |
| LongMemEval-S | 15/15 | 15/15 | 32/33 | 0 / 1 | 14/15 |

LoCoMo 有 1 题标注无法定位。LongMemEval-S 有 1 题命中了全部标注会话，却漏掉其中一条标注消息。上述分数只描述交付覆盖，不能推断答题收益。14 上原件 `$B/receipts/tiers-quick-evidence-a67a373/summary.json` 的 SHA-256 为 `dce4f0abd1ec009a2872d38e749056b3988fe5d8db7bc9ad831f60ed433c05d1`。

```bash
"$V" benchmarks/evaluate.py --evidence-only --rotation 2026-W50 --jobs 2 \
  --output "$D/messages"
```

从 [3254f68](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/3254f68bc3a0d129dbd421ebc29dd99b0a764931) 起，离线运行不构造答题客户端，不需要模型地址、令牌或竞品归档。摘要的 `runtime.endpoint_sha256` 和原件的 `protocol.base_url`、`published_replay` 为 `null`，`profiles` 只含实际执行的 SDK 候选。14 上移除这三项依赖后，上述 30 问耗时 47.182 秒，复用 19,110 段正文向量，答题与裁判调用均为 0。交付与 `722719a` 一致，两项完整消息覆盖分别为 20/22 和 32/33。本次 `receipts/quick-delivery-3254f68-CEuMMUmM/recommended/summary.json` SHA-256 为 `be3f6260a933faa4313288e6b9e604869fa1cc66ce45c726b0f440d3b40b0d9f`。在线评估仍须绑定实际服务。在 12 份 Quick 和 16 份产品协议的副本中，56 次去掉或替换地址均被拒绝。

### 索引异常后的重试和正常输入复核

2026-12-13 在 14 上复现嵌入服务异常。初始索引有一条旧版本，下一批共 33 条变更，首条更新旧版本，末条在第二次编码调用中故障。旧版接受了 NaN、无穷值或平方和溢出的向量，游标前进 33，恢复模型后重试仍无法查询。空向量和维度冲突虽然报错，但前 32 条已生效。

[7586686](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7586686dcdc4d3a2a0d190c97f634e4384d1a1d9) 把整批校验放在索引写入前。上述五种输入的游标增量均为 0，旧索引未变，修复模型后同步和召回均得到当前版本的 33 条记录。[接入说明](../docs/guides/retrieval.md#向量输入长度和失败重试)解释外部索引声明维度和既有损坏索引重建方式。

使用本节上方 `--evidence-only --rotation 2026-W50 --jobs 2` 命令复测 30 问，耗时 44.595 秒。两项交付指纹和标注覆盖均与 `3254f68` 一致，完整标注消息分别为 20/22 与 32/33。复用 19,110 段向量，未新增正文编码、答题或裁判调用。14 上 `receipts/quick-index-7586686-L1an6GMq/recommended/summary.json` SHA-256 为 `e4c8788ad4abcb70040ad8c38af5b9a4b67769c044cbe3108495294ef890fbec`。该结果检验正常输入回归，不代表完整在线 Quick 的耗时。

### 版本复核与重复查询

2026-12-14 在 14 服务器用临时提供方模拟连续回读两条来源。第二条回读期间，第一条发生撤回、换版或首次登记。[caef01c](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/caef01c3b045aace3fd309f2a3d65aa859bae4a6) 在同一次存储快照内检查临时和已存引用。两种调用路径分别覆盖 5 种状态变化，10 次均只交付未受影响的第二条来源。第二条没有写入存储。第三方存储需要[更新接口](../docs/guides/storage-sources.md#自定义存储迁移)。

随后用 [c98b5f1](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/c98b5f18bb259a4dd38d2bf6a362b84e3fb32541) 从同一份已核验版本同时读取正文和出处。普通读取不再重复加载当前头与指定版本。历史读取仍检查当前头，外部回读后仍检查版本，交付前仍核验整批依赖。

**读取次数。** 对[第四轮](#整套-quick-第四轮实测) LoCoMo 的 15 问按完整原始历史重建索引，使用 `BestMemory.recommended` 与相同格式开销，在写入和同步结束后、调用 `recall` 期间，用 SQLite 的 `set_trace_callback` 只累计以 `SELECT` 开头的语句次数，不记录语句或参数。两版的 `RecallTrace` 都记录 8,989 条已解析候选，15 问的选材摘要、证据顺序和正文摘要均与第四轮一致。

| SDK 提交 | 查询总数 | 读取来源版本表 | 读取来源头表 |
| --- | ---: | ---: | ---: |
| `caef01c` | 77,001 | 47,574 | 29,382 |
| `c98b5f1` | 50,034 | 29,596 | 20,393 |

每条已解析候选少读取两次来源版本、一次版本头，共减少 26,967 次查询，占 35.02%。这是默认内存 SQLite 的查询数，不能按比例推算整体耗时。

**独立计时。** 关闭 SQL 追踪，各运行一次以下离线 Quick。两轮 LoCoMo 和 LongMemEval-S 共 30 问，复用正文向量各 19,110 段。两项交付指纹和标注覆盖相同，均没有生成或判分请求。两轮召回中位数分别为 LoCoMo 253.07 和 230.70 毫秒、LongMemEval-S 328.65 和 256.05 毫秒。墙钟分别为 61.522 和 51.365 秒。并发负载不同，仅用作观察。

```bash
set -eu
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/quick-source-XXXXXXXX")
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks
for rev in caef01c3b0 c98b5f18bb; do
  cd "$B/checkouts/evolution-$rev"
  "$B/venv/bin/python" benchmarks/evaluate.py --evidence-only --rotation 2026-W50 --jobs 2 \
    --output "$D/$rev"
done
```

原件为 `$B/receipts/quick-sdk-caef01c-iFt6zF1a/recommended/summary.json` 和 `$B/receipts/quick-sdk-c98b5f1-0d8RSoQ8/recommended/summary.json`。SHA-256 分别为 `6cfda627f7f4afacd9c0c002e6bd5327d8f445d24b508ea699399e3b17c2f945` 和 `7afd1251aea0da711b3e7e8311297e43bba13a348ddb79af544078c6c120d2bb`。

### 复用历史正文编码

开发入口从 [2e06e27](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/2e06e27b3ed458483f0c288f528682af535803f0) 起为对话、PersonaMem-v2 和 MemoryAgentBench 默认启用[正文批次复用](development_passages.py)。首次建索引时保存实际算出的向量。后续仍从完整历史写入，重建索引并重新执行查询、选材、排序和上下文渲染。在线环境、MemoryArena 和 Full 不走该路径。可以用 `--no-passage-cache` 关闭正文向量读写。该开关与对照答案复用分开。

相同的自定义开发候选要重复跑 LoCoMo、LongMemEval-S、PersonaMem-v2 或 MemoryAgentBench 时，可加 `--reuse-candidate-passages`，例如 `scripts/eval.py --remote USER@HOST --tier l2-3 --panels longmemeval-s --candidate-preset advanced --reuse-candidate-passages`。复用只覆盖同一评估提交、候选配置、编码器环境和有序 E5 批次。每份历史仍从独立状态写入并形成，查询向量、证据交付、答题及判分均重新执行。回执另记新编码及复用向量数量。首次试验可原样重复命令获取冷、热两轮，用 `--no-passage-cache` 重新编码时仍保持相同的形成、召回及评分配置。Full 和连续交互场景禁止该选项。

### 自定义候选的索引耗时

14 从一份含 470 条消息的 LongMemEval-S 完整开发历史重放保存的画像响应。两个 SDK 实例分别从空状态开始，重做写入、形成、索引和同一可见查询。冷索引 125.179 秒，其中 E5 正文编码 125.022 秒，产生 37 批和 1,123 个分块。热索引复用了全部 1,122 个实际编码向量，用时 0.278 秒。查询和上下文组装分别用时 0.313 和 0.329 秒。两侧的引用顺序和整份答题上下文 SHA-256 逐字一致。该实验没有生成新答复、判分或模型形成响应；耗时差只描述这份历史的索引和不变的交付。数据在 `$B/receipts/omni-index-stage-Pz22HDEN/profile.json`，SHA-256 为 `0ac304337e02c702452da3b6d40d5d609e2d1d262807ade8fe3caeaff98d5f49`。

14 还对 [`dfa5300`](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/dfa5300) 运行了 LoCoMo 原生冷、热配对。冻结 `advanced` 装配及轮换清单 `2026-W51-configured-cache-v1`，保留两份完整历史、3 道题和 Counterparts 发布的上下文。两轮均有 3 对有效，BestMemory 与公开上下文重答均为 3/3。六组跨轮答题上下文摘要全部相同，候选引用与顺序也一致。冷轮编码 1,187 段，热轮复用全部 1,187 段。面板墙钟从 436.384 秒降到 134.030 秒。冷轮有 13 次回答和判分模型请求，含一次候选答题重试，热轮有 12 次，两轮均未触发画像形成。墙钟差包括请求时间差异，单独的索引耗时见上方 LongMemEval-S 回放。

原始命令和复核入口见 14 上的 `$B/receipts/configured-passage-reuse-r9pKU63f/{run.sh,compare.py}`。该目录的 `paired.json` SHA-256 为 `25aeb3a65de9cc3417f82234cef90126c543e43f9436af7507f894c7e8fa3fb3`。两份独立原生审计各复算了 6 次判分、核验 6 份上下文。此轮用于验证开发缓存的准确性和耗时。

使用原运行程序复测冷、热两轮。目标目录每次重新创建，保留冷、热之间同一个精确批次缓存。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/profile-parallel-fkRazvX4"
P="$B/receipts/omni-index-stage-Pz22HDEN"
D=$(mktemp -d "$B/receipts/omni-index-recheck-XXXXXXXX")
cd "$B/receipts/omni-profile-recipe-3gdRPVqB/checkout"
export B D PYTHONPATH="src:benchmarks:$PWD:$S:$B/omni-deps:$B/arena-deps:$B/dbbench-skillnudge-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$B/omni-venv/bin/python" -P "$P/profile.py" "$S/comparison.json"
```

量化模型的输出受同批其他文本影响。键包含经校验的模型摘要、编码器与缓存实现、运行环境、批量大小和去重排序后的整批输入。即使一条原文完全相同，同批其他文本改变也会重新计算。缓存目录为 `$B/receipts/development-passages`，只用于受信机器的公开开发数据，保存向量和校验摘要，不写入正文。向量仍属派生数据，不能将本机制用于禁止持久化的来源。文件不完整或摘要不匹配会让该面板失败。查询向量不进入持久化路径。

每个面板的 `.passages.json` 与原始回执绑定，`passages.encoded` 和 `passages.reused` 分别记录实际编码和复用的段落数。后续执行时 `--evidence-only` 会对照数据和任务清单，逐条重建历史区间并检查 SDK 交付顺序。回执的 `delivery_sha256` 对题目身份、证据顺序、原文区间和最终上下文摘要取指纹，排除计时。要断言复用前后交付相同，先核对相同的 SDK、配置、数据和清单，再比较此指纹。文件自身的 `receipt_sha256` 会因耗时不同而变化。

在同一检出、相同资产与负载条件下运行下列命令。第一轮也可能命中旧批次，须按实际计数报告，禁止把命中旧批次的运行写成冷启动。首次执行前已有缓存时，可以用关闭复用的运行比较无缓存开销。示例仅运行开发召回，无需令牌。

```bash
for panel in locomo longmemeval-s; do
  for phase in first repeat; do
    "$V" benchmarks/evaluate.py --evidence-only --rotation 2026-W50 --jobs 1 \
      --panels "$panel" --output "$D/$panel-$phase"
  done
done
```

### 独立历史的编码隔离

量化 E5 的分批会影响向量。原评估进程按文本复用内存中的向量。先处理另一个用户时，共同正文会从下一位用户的待编码批次消失，连带改变其余正文的向量。14 上核对 PersonaMem-v2 的 77 位开发用户，按原顺序有 32 位与此前用户共享正文，共 44 个受影响的混合批次。单独重放首批时，先编码重复的 1 段使该批 32 个向量都发生改变，包括 31 段未重复的正文。这个现象本身不能证明用户读到了其他人的原文。

从 [e68b179](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/e68b179ea262fcf06a5d5e1c35a6a24fa52d3df8) 起，[统一装配](product_baseline.py)为每个产品会话独立维护按正文索引的内存缓存。共享模型权重和推理锁，开发集仍允许复用完全相同的有序批次。一个在线任务序列内的状态连续保留，独立轨迹分开。查询每次重新编码。评估配置新增 `passage_cache_scope=product-session`，新摘要为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`。旧对照不可直接复用。冻结的产品 v1 继续按原提交和原指纹归档。

14 上使用首轮 Quick 的 Persona 验证集回执，固定 14 位用户、15 问、每位用户的完整历史和段内问题顺序。仅颠倒用户的处理次序。四次重放用同一份[离线脚本](replay_persona_retrieval.py)，未请求回答和判分。下表统计每组两次重放之间有差异的题数，各列可重合。

| 比较 | 条数 | 来源集合 | 选中区间及来源 | 有序证据 | 最终正文 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 修正前，正序与逆序 | 1 | 3 | 3 | 5 | 5 |
| 修正后，正序与逆序 | 0 | 0 | 0 | 0 | 0 |
| 固定正序，修正前与修正后 | 0 | 1 | 1 | 2 | 2 |

原始 Quick 回执只记录来源集合和条数。修正前正序重放与原件的这两项 15/15 相符。表中的顺序、区间和正文比较只来自离线重放，无法追溯旧在线调用的实际顺序。后续 [Persona 入口](official_persona.py)从 `7206c79` 起将来源区间、顺序和渲染后记忆正文分别取摘要写入 `delivery`。对新回执重放时，任一项不符都会拒绝。没有从这些差异推算分数。

在 14 上使用下列 GitLab 检出，沿用前文 `B`、`V`、`D`。每次另建空目录，按原来先后顺序运行。命令只读取公开开发集。已存在精确批次时编码数与用时会变。

```bash
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
R="$B/receipts/tiers-quick-cold-v1/persona.json"
for pair in c1480b84c9:shared e68b179ea2:isolated e68b179ea2:reverse c1480b84c9:shared-reverse; do
  (
    cd "$B/checkouts/evolution-${pair%:*}"
    name=${pair#*:}
    flags=()
    if [[ "$name" == *reverse ]]; then flags+=(--reverse); fi
    "$V" benchmarks/replay_persona_retrieval.py --root "$B" --receipt "$R" \
      --output "$D/persona-quick-order-$name-v1.json" "${flags[@]}"
  )
done
"$V" - "$D" <<'PY'
import json, sys
from pathlib import Path
def read(name):
    path = Path(sys.argv[1]) / f"persona-quick-order-{name}-v1.json"
    return json.loads(path.read_bytes())
a, b, c, d = map(read, ["shared", "shared-reverse", "isolated", "reverse"])
for key in ("receipt_sha256", "encoder_namespace", "replay_sha256", "execution_environment"):
    assert a[key] == b[key] == c[key] == d[key]
assert a["evaluation"] == b["evaluation"] and c["evaluation"] == d["evaluation"]
assert c["rows"] == d["rows"]
for x, y in ((a, b), (c, d), (a, c)):
    pairs = list(zip(x["rows"], y["rows"], strict=True))
    assert len(pairs) == 15 and all(l["key"] == r["key"] for l, r in pairs)
    print([sum(l[k] != r[k] for l, r in pairs) for k in
           ("count", "refs_sha256", "selected_sha256", "ordered_sha256", "context_sha256")])
PY
```

原件位于 `$B/receipts/persona-quick-order-<名称>-v1.json`。本次正序旧版是首次编码，后面三次已可复用，耗时差不能作为隔离本身的加速量。

| 名称 | 秒 | 新编码 / 复用段数 | 回执 SHA-256 |
| --- | ---: | ---: | --- |
| shared | 398.998 | 5,021 / 0 | `a20bcb5fc16a5d09f733c1cd95064a4dedeb84fb0d0e22035560f31de77f7cab` |
| isolated | 11.029 | 64 / 4,959 | `3ff46c486498146b8798c7578d81eaa327cc0e6f4b6e4db1c6ed0242b06b1ded` |
| reverse | 6.797 | 0 / 5,023 | `ed1d4b7d7c7af465b743b44b4290e1b48dba6ec57904db19c9648c5fb9de9219` |
| shared-reverse | 13.567 | 62 / 4,959 | `653392c8452cadbb0b8b8e5d86044d210da77c5cb4fc91575c610a6f352e7a71` |

### 对照复用

同一资产根下自动按指纹查找已核对的对照。索引位于 `receipts/development-controls`，只保存本机原始回执的路径。复用对照时仍重新执行候选。模型标识与服务地址、实际配置、数据与历史、原生脚本和判分协议、题目及顺序均需匹配。显式传入 `--reuse-from` 时，所选面板必须在指定目录中有同档同批次的原件和验证文件，缺件会停止运行。

**连续前缀整体复用。** 从 [59df86f](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/59df86f3b224efbbcac3d5905b91cb0a8a5dfd83) 起，DB、常规 OS 和 ALFWorld 的自动索引忽略未参与选题的周次和分层抽样种子。原生种子、完整题池、序列、起始状态和对照轨迹仍须匹配。回执的 `screening.rotation` 是当前批次，`control_rotation` 追溯最初执行对照的批次。旅行按[完整组](#旅行对照按完整组复用)处理。复序实验仍须指定同轮原件。

**需要重新计算对照时**，用 `"$V" benchmarks/evaluate.py --fresh-controls --output "$D/fresh"`。仅限开发档的推荐版答题。成功后用新验证原件更新本次索引，旧文件保留。此选项不影响独立的 E5 正文缓存。模型服务未提供权重摘要，已知同名换权时应更换服务标识或隔离资产根，以免其他批次仍读到旧索引。只改变周次不能使连续任务的对照失效。

从 `96f8a10` 起，内部全文检索对照在 `screening.control_sources` 记录 SDK 整棵源码树、两臂执行顺序和产品装配脚本的 Git 对象 ID。原生入口、上游版本和取样器摘要仍要匹配。整轮提交保留在回执中，用于追溯。只改 README 不再使全文对照失效。取样器代码变更后旧索引不直接沿用，首次重新登记后生效。

14 的临时仓库用历史 LongMemEval-S 回执构造离线样例。只改 README 后可读取 15 条对照，包含 30 次已记录的请求。分别修改 SDK、两臂顺序、装配、模型、数据、原生入口、裁判上限、服务地址或预算均未复用。只验证了指纹行为，不将 30 次计为在线实测节省。

无效对照不复用。固定历史面板可以[逐题复用](#固定历史的逐题复用)，有状态前缀和整组任务只登记完整有效的运行。先核验回执摘要、身份清单及对照历史摘要，旅行还核验每份原生计划并重新执行原生合并和判分。显式指定的指纹冲突或文件被修改会报错。候选只写入自己的历史。索引不保存令牌、原始历史或判分答案。

#### 复用后的结算

[7affdd7](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7affdd73c41af95b581b6bcc7a37bc0ea649231f) 在签发 `.verified.json` 前再次核对实际完成的对照。旧入口读取时验证了来源文件，整批复用后未核对新回执中的对照是否保持原样。在 14 上修改一份 DB 开发回执的临时副本，旧入口会接受被改变的判分、5 题复用 6 条和新增请求数为 −1 的情况。该实验没有修改原件。

- 整批对照按真实顺序绑定历史身份、题号、两侧先后、结果和交互轨迹。结算从复用的有效记录重算题数和节省的回答、判分请求。固定历史原批有失败时，只绑定成功复用的题目，重答失败项产生的请求计入本轮。
- 旅行原生评估重新合并计划并打分。整批核对 `screening.control_plans`，分组核对 `screening.group_controls`。组内按人计算复用量，不能按人数估算模型调用量。
- 取样器代码和历史摘要已变化。首次运行用新目录自动建立新索引，旧回执用原提交复核。不要跨版本指定 `--reuse-from`。本次没有改动推荐配置、题单规则或原生判分。

**14 离线复核。** 在临时目录用第七轮 12 份原件模拟原批复用。97 条对照完整通过，11 个可计面板对应 250 次历史请求。36 次变更检查均被拒绝，覆盖判分、线上轨迹、复用数量、节省调用数及旅行计划。这里没有新答题，250 次不能记作实际节省。

另在原生旅行环境以单步模拟生成运行 Quick、Standard、同批 Quick。对照分别新执行 7、21、0 步，推荐版分别执行 7、28、7 步。第二轮把复用人数从 7 改成 28，第三轮在复制后的计划里增加一个空格，均在登记前被拒绝。工程记录为 `receipts/control-groups-engineering-qizBzdTn/engineering.json`，SHA-256 为 `d94b70102993d1634879e136941f3ca470483d6b4cffdbd617aa05e172c5257b`。这三轮不计作在线耗时或质量验证。

`summary.json` 记录启动时间、版本、实际题数、共同有效数、失败及耗时。每项的 `<任务名>.json` 保存原始协议、配对清单和运行记录。可复用结果另有 `.verified.json`，仅证明开发回执完整性。复用命中数为 `reused`，减少的已记录答题和裁判尝试数为 `saved_calls`，缺失的原生计数用 `null`。技能整理等额外调用未混入答题数。并行任务总耗时看墙钟，不能将各面板时间相加。

从 `722719a` 起，`summary.json` 的 `runtime` 在启动时固定 SDK 提交、脱敏配置、执行主机与模型服务地址摘要。面板结算前，入口逐一核对原生协议中的配置、模型、服务地址、主机和记忆预算。隔离验证还要求前序 Full 使用相同运行配置。14 上已用 12 份 Quick 和 16 份产品协议逐项复查。对这些协议分别改变模型、地址、主机、上限或自行重算配置摘要，140 次均被拒绝。协议匹配只证明设置一致，仍要单独核对完成度和实际成绩。

在同一轮换批次执行 `"$V" benchmarks/evaluate.py --evidence-only --rotation 2026-W50 --jobs 2 --base-url http://127.0.0.1:1/v1 --output "$D/runtime"`，两个面板并行用时 47.231 秒，未请求生成或裁判。LoCoMo 的 15 问中，14 问命中至少一条标注、12 问命中全部标注。LongMemEval-S 的 15 问都覆盖了全部标注会话。共复用 19,110 段，重新编码正文 0 段。30 问交付指纹均与隔离前的同批开发回执一致。14 上 `tiers-quick-runtime-722719a/summary.json` 的 SHA-256 为 `717125540179820a78f583530f22341ad330fccb7113d736c6413e5de6d924a8`。这是两项离线复测耗时，完整 Quick 的在线耗时见下文。

### 比较两轮候选

[逐题比较入口](compare_screens.py)只读 Quick 或 Standard 的两个已结算目录。运行 `"$V" benchmarks/compare_screens.py "$D/before" "$D/after"` 输出 JSON。整套运行要求面板集合相同。只复跑部分任务时，明确指定 `--panels persona` 等范围。比较器会重算汇总，核对原件摘要、配置、任务顺序、对照协议及实际对照历史。跨档位、轮换批次或对照变化会被拒绝。全文检索对照还要满足[共享源码校验](#对照复用)。

- 在两次候选和相同对照都有效的题目上计算前后均值。差值为后一次减前一次，`improved` 和 `regressed` 分别计逐题得分变好、变差的题数。失败分别记录，`excluded` 为两轮失败题的并集。
- 在线序列有缺失、旅行组不完整时拒绝比较。完整在线前缀视为一个相关组，旅行同时列出逐人通过率和组级原生指标。从 `ab4af33` 起，旅行按起始行程重抽 10,000 次。同一行程下的多个任务组同时入样。仅一份行程时区间为 `null`。用 `--root` 指定包含官方旅行数据的资产根，默认 `$HOME/best-memory-eval`。输出只用于开发筛选，不做跨任务总分或自动晋升。
- 在 14 上用首轮原件运行 `"$V" benchmarks/compare_screens.py "$B/receipts/tiers-quick-cold-v1" "$B/receipts/tiers-quick-reuse-persona-v1" --panels persona`。两次都是 `42f4f6e`，14 位用户的 15 题均有效，均答对 11 题，逐题判定无变化。复用减少了 16 次对照调用。这是同版本复测，不能说明版本提升。
- 对 Persona、两项 Omni 对话及 MemoryAgentBench，`delivery` 按最先变化的位置分组。`selection` 表示来源或选中区间改变，`order` 表示选材相同但顺序改变，`rendering` 表示顺序也相同而正文改变，`unchanged` 表示上述交付都相同。缺少交付指纹的旧 Persona 回执列为 `unrecorded`。
- 同组内分别报告题数、得分升降、`answer_changed` 和 `score_changed_same_answer`。答案使用原生记录字段，Persona 为提取后的选项。交付未变时也可能答题或判分不同。只看两轮平均分会把这些波动混在一起。分组只用于诊断，失败和退步均保留，不能事后筛选有利样本。

### 旅行对照按完整组复用

从 [e45b23c](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/e45b23c15c715f85686514dbb288c9f126335bb7) 起，Quick 与 Standard 的旅行对照先查整批，未命中时按原生组 ID 查找。用[普通在线命令](#在-14-运行)，保留同一资产根和协议即可。指定相同的 `--rotation` 能让小批次入选组也出现在同周大批次里。显式 `--reuse-from`、复序实验仍须同批，`--fresh-controls` 和 Full 不读取这些索引。

[官方入口](https://github.com/ZexueHe/MemoryArena/blob/6cd9de14b71915e39ac742a20dc33785e14b6aab/run_travel.py#L183-L217)按组重置环境与 Agent，并为每组创建独立记忆。同一组里的旅行者必须从第一人连续执行。数据、开发池、组号、模型与服务、预算、数据库、运行环境、取样器、原生脚本和配置必须匹配。只有底稿相同的其他变体不能替代本组。新入口首次运行需要重新登记旅行索引，其他 11 项不受这次修改影响。

每轮使用新目录。命中时核对原件、逐人序号、历史与计划摘要，写入完整对照计划。原生循环执行剩余组，SDK 仍执行所有组。两侧都重新合并并评分。[复核入口](replay_travel_screen.py)核对复用的计划、人数、原生轨迹和判分。`travel.json` 的 `protocol.screening.group_controls` 记录逐组来源回执、计划摘要、档位和周次。整批命中仍使用 `control_receipt_sha256`。`reused` 按人计，报告里的 `audit.activities.long_context.steps` 包含复用步骤，`new_steps` 只计本轮实际执行的步骤。

**14 服务器离线核对。** 用[第七轮](#整套-quick-第七轮实测)的原协议与真实回执建立临时索引。W51 的 Standard 选出 4 组、28 人，其中第 222 组与 Quick 重合，覆盖 7 人、13 个原生步骤。逐一更换 18 项协议输入均未复用。用产品 v1 的 20 组长上下文日志单独重建提交，共 290 步。模拟复用 0 组、第 222 组、全部组时，新增步骤计数依次为 290、275、0。这两轮的第 222 组分别有 13 和 15 步，不能跨轮套用步数或直接推算节省时间。

**离线集成验证。** 仅用单步模拟动作代替生成，实际运行原生环境、记忆服务、E5、提交合并与计分。Quick 执行双方各 7 人。随后 Standard 的对照执行 21 人、复用 7 人，推荐版执行全部 28 人。复核通过 28 次 SDK 交付与 56 个判分。将复用人数改成 28 并同步重算汇总后，复核拒绝。工程记录位于 14 的 `receipts/control-groups-engineering-FcYAHutP/engineering.json`，SHA-256 为 `4ce2dbf1f004b4895d5e81301a72f18cc450af9e9063a515642245a5c447c79a`。未运行在线 Standard，不计答题成绩或实测节省。

### 固定历史的逐题复用

自 [0c929fd](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/0c929fdc5a5f0bab338db67e8c678d70946783e4) 起，Quick 和 Standard 的自动索引先找整批回执。没有整批匹配时，PersonaMem-v2、两项 Omni 对话和五项 MemoryAgentBench 可跨周、跨档查找同一历史的同一题。先按本轮种子产生完整题单，再计算每题由哪一侧先答。命中与否不会改变题单或顺序。即使两轮抽到了同一问题，先行侧变化也必须重算。只复用有效的对照，答错仍属有效，候选始终执行。

逐题匹配保留完整数据和题池摘要、原生种子、模型与服务、预算、运行环境、装配、评分、取样器及相关实现指纹。命中后复查原件与对照历史。本轮原始回执的 `protocol.screening.unit_controls` 按来源列出原件摘要、档位、周次、命中题目及其对照历史摘要。结算再次核对历史、先后、逐题内容和节省的请求数。显式 `--reuse-from`、复序消融、在线前缀、旅行、纯召回和 Full 均不走逐题查找。

**14 服务器离线检查。** 2026-12-14 在临时目录用第六轮 Quick 的 8 份回执建测试索引。保留原生配置、选项、判分和每题原始回答，以现行取样器在临时副本上重建索引。旧运行原件、已登记的在线索引和正式题池均未修改。通过各面板原生入口重建题单，在请求模型前停止。下表只统计固定历史的对照，三种换批方式分别与同一原批比较。

| 目标批次 | 固定历史题数 | 与原批重合 | 同时符合先行顺序 | 对应原记录的回答与判分请求 |
| --- | ---: | ---: | ---: | ---: |
| Quick 2026-W50 原批 | 75 | 75 | 75 | 123 |
| Quick 2026-W51 | 75 | 14 | 5 | 9 |
| Standard 2026-W50 | 250 | 75 | 46 | 75 |
| Standard 2026-W51 | 250 | 32 | 10 | 22 |

同周 Standard 的 46 条分别为 PersonaMem-v2 8、LoCoMo 8、LongMemEval-S 11、EventQA 6、FactCon 单跳 4、多跳 3、ReDial 3 和 InfBench 3。更换模型、服务、预算或原始数据摘要后，原本可命中的逐题记录均未复用。第五、六轮的配对与成本报告复算后逐字节一致。这里没有发起新答题或判分请求，表中请求数不能折算成实际节省的墙钟时间。

**实际接入。** 使用[普通运行命令](#在-14-运行)即可。同周从 Quick 升到 Standard 时指定相同的 `--rotation`，保留同一资产根，省略 `--reuse-from`。只在 Quick 有明显收益时运行 Standard。首次运行新取样器需要建立索引。下列命令仅读取指定开发轮已落盘的回执，按来源查看逐题命中。整批匹配只有 `reused`，没有逐题来源列表。

```bash
"$V" - "$Q" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
run = json.loads((root / "summary.json").read_bytes())
for panel, stats in run["results"].items():
    s = json.loads((root / f"{panel}.json").read_bytes())["protocol"]["screening"]
    print(panel, "reused", stats["reused"], "saved_calls", stats["saved_calls"])
    for origin in s.get("unit_controls", []):
        print(origin["tier"], origin["rotation"], len(origin["units"]), origin["receipt_sha256"])
PY
```

### 同会话复序实验

**启动条件**　使用独立检出和新回执目录即可与长基线并行。下列两次运行必须使用相同提交、面板、档位、轮换批次和并发数。现有产品 v1 和第三轮 Quick 都保留在各自原版本上，不能作为新版复序实验的前一轮回执。

[装配入口](product_baseline.py)从 SDK 的 `recommended_config()` 派生实验配置，仅在原 `budget.compose` 外面增加 [`session.compose`](../docs/guides/retrieval.md#先选证据再按会话交付)。配置名为 `experimental/session-order`，开发回执仍使用原生适配器的臂名，实际配置见 `runtime.evaluation.config`。推荐版与实验版都先由同一个预算组装器选材。只有同一空间、连接和会话中序号完整且唯一的来源可以在本组槽位内复序。复序后超预算则保留原序。选题、完整历史、模型、提示、通道、候选量、判分和对照策略均保持不变。

在 14 上使用同一个干净的 GitLab 检出，先按[运行说明](#在-14-运行)设置 `B`、`V`、`D` 和 `MODEL_ENDPOINT`。同一批次只运行一次推荐版。已有本提交同档同批次的完整推荐版时，将 `BASE` 改为其输出目录，并跳过第一条评估命令。

```bash
batch=$(date -u +%G-W%V)
BASE="$D/recommended"
ORDER="$D/session-order"
"$V" benchmarks/evaluate.py --rotation "$batch" --output "$BASE"
"$V" benchmarks/evaluate.py --rotation "$batch" --session-order --reuse-from "$BASE" --output "$ORDER"
"$V" benchmarks/compare_screens.py "$BASE" "$ORDER" --root "$B" > "$D/rechecked.json"
```

- 两次运行必须使用相同提交、主机、模型服务、档位、批次、面板顺序、并发及正文缓存设置。入口在读取模型令牌前检查指定的推荐版汇总、每份原件和对照完整性。各原生脚本随后复查协议、选题与历史指纹。实验只重跑候选，复用已有对照，不把实验回执登记为后续推荐版的对照。指纹变化时不会自动改用其他对照。
- 对话、Persona 和 MemoryAgentBench 的 `selection_sha256` 绑定来源空间、连接、版本、区间与交付原文，忽略排序。固定输入的面板标记为 `fixed-selection`。比较器还要核对下方的顺序和正文摘要。回答或判分失败的题照常披露，两轮已交付的证据也会核对。
- DB、OS、ALFWorld 和旅行标记为 `interactive-trajectory`。两轮从同一初始状态和有序任务开始，后续动作和历史可能分叉，不能把整条轨迹的分差解释为每次请求都交付了相同证据。前三项在出具报告前自动[按实验实际历史复核两套配置](#核对在线任务的首轮注入)。旅行也会用实验历史[重放推荐版并复核原生计划](#复核旅行每一步读到的历史)。
- 全部面板结算后自动核验并生成 `$ORDER/paired.json`。其中分别列出两份配置摘要、共同有效数、排除数、升降和按组重抽区间。核验失败时命令返回非零，保留原始回执供诊断。第三条命令只读原件重算，无模型调用。Quick 显示明确收益后才能对前两条命令同时加 `--tier standard` 并使用新目录。Full 拒绝实验开关。开发结果不参与产品排名。

**固定历史如何核对复序。** 从 [3cfc5cd](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/3cfc5cdf3a4261fcac58c5c4384e84bb0bac828d) 起，推荐版交付后，开发入口独立计算一次预期顺序和渲染正文的联合摘要 `session_delivery_sha256`。对话只在同一会话原先占用的位置填回该会话的入选消息，重复会话 ID 以实际出现位置区分。Persona 在原适配器保存的提交批次槽位内按消息位置复序；这些定长批次来自上游写入调用，不能当作真实会话边界。MemoryAgentBench 按同一文档的整数块号。摘要不进入检索、答题或判分，也不需要重新编码正文。配对时由实验实际交付重新计算摘要。选材变动、漏排、跨会话换位和复序后正文不符均拒绝结算。即使两条消息原文完全相同，仍须匹配引用次序。

**在 14 上的验证。** Quick 的 8 个固定历史面板使用合成回执，8 份正确交付通过。跨槽位、正文与顺序不符、遗漏复序共 24 份错误交付，旧入口均接受，新入口全部拒绝。用上方离线召回命令固定 `--rotation 2026-W50 --jobs 2`，推荐版 30 题用时 53.869 秒，复用 19,110 段，无新编码和答题、裁判调用。逐条对照 `722719a` 的引用、区间、正文均相同。再按历史原文和范围独立重建，30 个预期摘要全部匹配。14 上的 `receipts/quick-delivery-3cfc5cd-KtJprehj/recommended/summary.json` SHA-256 为 `fc27542f24b86f059dd2019d4b8c75eb5c60a1f2d991816f5a906f214546146b`。另用替代答题响应验证 Persona 的 15 问及 FactCon 单跳的 5 问，推荐版交付均与第三轮 Quick 一致。未启动真实复序答题，不能据此判断分数提升。

2026-12-13 在 14 服务器上用 [05256d1](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/05256d1b3e0ea0e172c1cb1194ecba65abf26ab4) 核对了 7 个原生入口的参数和 109 项 SDK、8 项评估测试。合成回执覆盖 Quick 15 问与 Standard 50 问的对照复用和报告重算。用真实 E5、三条合成消息通过对话、MemoryAgentBench、在线适配器和旅行后端检查了原序恢复。以上均为工程验证，尚无复序提分结论。

用 [8b5125f](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/8b5125f0b7dcc87e9cf8c489467342148ea48726) 执行推荐版 `--evidence-only --rotation 2026-W50 --jobs 2`，30 题用时 57.352 秒。复用 19,110 段正文向量，新增正文编码和答题、裁判调用均为 0。两套对话的实际交付、题单、配置及消息覆盖与 `a0f5f71` 一致。14 上 `$B/receipts/tiers-quick-evidence-8b5125f/summary.json` 的 SHA-256 为 `d573a08cc90f121981a43bb83f37592214492a7a75d7129199cbe32dc1925f69`。

同日在 `e3686b3` 上运行 `--evidence-only --rotation 2026-W50 --jobs 2`，30 问用时 109.781 秒，复用 19,110 段向量，没有新增正文编码、生成或裁判调用。题单、实际交付、配置和标注覆盖与 `8b5125f` 均一致。原件 `$B/receipts/tiers-quick-evidence-e3686b3/summary.json` 的 SHA-256 为 `b8d92211d93b2cb086f37585b030838a1da37b8e62e747cabe087b91ce850d30`。

### 复核开发轮耗时与原生判分

用 [screen_costs.py](screen_costs.py) 比较同一档位、轮换批次、样本、原生输入、模型、SDK 配置、预算、并发和调度顺序下的运行成本。允许评测实现、缓存和两侧先后发生变化。工具从每份原件重算有效数、可计请求和复用数，再读取入口记录的墙钟耗时。结果不含质量分数。协议不同的两轮不能借此比较质量。

```bash
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$V" benchmarks/screen_costs.py "$D/before" "$D/after" > "$D/costs.json"
```

只校准调度次序时加 `--allow-reorder`。从 `2e0f9b3` 起，队列顺序确有变化时额外输出 `dispatch_order`。面板集合与并发数仍需相同。14 上用同一份原件的临时副本反转队列，默认拒绝，显式开启后墙钟差为零。修改并发数或移除面板仍被拒绝。实际耗时差还受缓存和模型负载影响。

跨批次核对开销只允许[连续任务的直接复用](#连续任务跨周复用实测)。运行版本、环境、并发和队列须相同，前一轮须实际执行对照，后一轮须完整复用这份原件。校验题序、对照历史、原件摘要、来源批次及实际调用数。跨批次质量比较仍被拒绝。

用 [replay_screen_grades.py](replay_screen_grades.py) 离线复核 Quick 或 Standard。逐项核对开发题池、配对身份、先后顺序和实际模型配置。OmniMemEval 重建上下文、官方请求和判分。MemoryAgentBench 从原文重算 BM25，重建交付、复核回答与原生评分。摘要判分使用已保存的裁判响应。重放不发送模型请求，不代表重新执行了推荐版检索或在线任务。完整复验入口拒绝开发筛选回执。

```bash
Q="$D/after"
export PYTHONHASHSEED=0 NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
for panel in locomo longmemeval-s; do
  PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" benchmarks/replay_screen_grades.py \
    --run-dir "$Q" --panel "$panel" > "$D/$panel-grades.json"
done
for panel in eventqa-full redial infbench factcon-sh262k factcon-mh262k; do
  PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" "$V" \
    benchmarks/replay_screen_grades.py --run-dir "$Q" --panel "$panel" > "$D/$panel-grades.json"
done
```

ReDial 的电影实体可能出现编辑距离相同的候选。复核进程启动前必须与原生运行器一样设定 `PYTHONHASHSEED=0`，并保留原始实体映射。否则复核拒绝运行。

### 核对在线任务的首轮注入

从 `95bee4a` 起，[在线历史复核](replay_product_history.py)支持已完成的 Quick 和 Standard。每条在线序列从空状态开始重建，先核对本题首轮注入，再把本题已完成的可见交互写入后续历史。不会重新运行记录中的 SQL、Shell 或游戏操作，也不会重判环境得分。

**两次运行从何处分叉。** 从 [ba0f252](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/ba0f25274f01e00553361d782c0f5c19270fac9f) 起，`compare_screens.py` 按原始消息比较两次运行。在 `panels.<面板>.trajectory` 中，`first_different_history` 是第一次读到不同前史的请求序号，从 1 起计。第 1 题的动作不同，最早影响第 2 题。工具调用 ID 重命名也算变化。`first_difference_beyond_ids` 另在副本中保留调用与返回的对应关系，定位排除单纯 ID 重命名后最早受影响的请求。两项都可能为 `null`。副本不参与索引、复用、判分或选材。

在 14 上比较第二、三轮 Quick 的既有推荐版回执，无需再次答题。

```bash
"$V" benchmarks/compare_screens.py "$B/receipts/tiers-quick-session-9d46aca" \
  "$B/receipts/tiers-quick-schedule-e5413ef" --panels db os alfworld > "$D/trajectory.json"
sha256sum "$D/trajectory.json"
```

| 面板 | 请求数 | 首次前史不同 | 首次超出 ID 重命名 | 前史相同且有记忆的请求 | 注入变化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| DB | 5 | 2 | 3 | 0 | 4 |
| OS | 5 | 2 | 2 | 0 | 4 |
| ALFWorld | 5 | 2 | 3 | 0 | 4 |

三条序列都只有首题的前史相同，首题均从空状态开始。余下 12 次注入变化不能直接归因于选材或顺序。两次重算的 `paired.json` 逐字节相同。14 上 `$B/receipts/quick-trajectory-864e69e-YoJXRL/paired.json` 的 SHA-256 为 `8c56e801768f440d08f72fd74e9e305c8a3115815109d8254ccd777ac6a9aa77`。除新增的轨迹统计，三项结果均与第三轮既有报告相同。

**怎样验证确实只改了顺序。** 从 [864e69e](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/864e69ea68d234a600d21a1d8758fb83723cf841) 起，复序实验在生成 `paired.json` 前自动使用各面板的原生 Python 环境重放。须从实验的原始 GitLab 检出运行。每题先从同一份实验前史分别调用推荐版和实验版 SDK，检查实验版注入与原始指纹一致。两侧来源版本、正文和区间必须相同，每个位置必须仍属于原轨迹，轨迹内按原序号排列。顺序不变时注入也必须不变。最后才将实验实际产生的同一份消息写入两侧。任一检查失败均拒绝出具配对报告。

`trajectory.same_history` 提供已核对次数 `verified`、顺序变化次数 `order_changed`、首轮消息变化次数 `injection_changed` 和复核脚本摘要。它回答的是给定同一份前史时 SDK 做了什么。另一次真实运行可能产生不同动作，任务分数仍按各自完整轨迹计算。普通推荐版之间的比较不会多跑第二套 SDK。

2026-12-13 在 14 用真实 E5 和三组各 5 题的合成工具消息验证。首题工具 ID 不同，随后每次都能在实验前史上核对两套 SDK。共 15 次核对，12 次顺序变化，12 次注入变化。依次篡改每组末题注入指纹并重算汇总，3 次均被拒绝。DB、OS、ALFWorld 各自配对复核用时 10.993、10.417、11.929 秒，含启动独立进程。原件在 `$B/receipts/engineering-order-864e69e-uIarZg/`。仅验证流程，未执行真实复序答题。实际耗时随轨迹长度变化。

下列命令用于单独检查某一轮。设置 `Q` 为该轮目录，推荐版只重放自身，实验版额外核对同前史的推荐版。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONHASHSEED=0
for panel in db os; do
  PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps" \
    "$B/dbbench-venv/bin/python" benchmarks/replay_product_history.py "$panel" \
    --run-dir "$Q" --delivery --output "$D/$panel-history.json"
done
PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps" "$B/venv/bin/python" \
  benchmarks/replay_product_history.py alfworld --run-dir "$Q" --delivery \
  --output "$D/alfworld-history.json"
```

`Q` 是完整开发运行目录，`D` 是新建的审计目录。核对 SDK 源码、适配器、原生入口、执行环境、配置及原始开发序列。DB 和 ALFWorld 还核对检查点。常规 OS 复用时先写入已有对照，只向候选发请求。双臂实跑时按位置交替。14 上用原始回执的临时副本分别替换首轮指纹、两臂顺序、任务前缀，重新计算汇总后仍全部被拒绝。

### 复核旅行每一步读到的历史

从 [99b7532](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/99b75326407934dee52b181b40c2adafd7aa9a37) 起，Quick 和 Standard 会在 `travel.json` 的每条候选记录上写入 `delivery`。首位旅行者能看到起始行程，序号为 0。此前每位旅行者各增加一份可见轨迹。摘要绑定问题、全部已写入历史、已选来源版本与区间、交付次序和正文。新字段不保存原文。原生计划和工具轨迹仍只保留在评估机上。

[配对比较](compare_screens.py)对同会话复序实验逐组核对。起始行程必须相同。此前写入相同的请求须有相同的选材，复序后序号递增，顺序未变时正文也不能变。第一处历史差异按组记在 `paired.json` 的 `panels.travel.trajectory.first_different_history`，位置从 1 开始。另有三项计数。

| 字段 | 含义 |
| --- | --- |
| `unchanged` | 历史、选材、顺序和正文都相同 |
| `order` | 相同历史和选材下改变了顺序 |
| `different_history` | 至少一条先前写入的轨迹不同。包含首次分叉请求以及该组后续请求 |

分叉后仍按完整组计分。工具调用 ID、工具返回或模型输出的变化都可能改变历史，不能将分叉后的分差归因于单次调序。这个比较只核验 SDK 返回的记忆，不证明两次调用产生了相同的模型输出。

用产生本轮回执的 GitLab 检出执行下列命令。假设 `D` 是上文的运行父目录，`$D/quick` 已结算并包含旅行面板。对复序实验的两个目录分别执行同一条命令，使用不同的输出文件。

```bash
Q="$D/quick"
PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" \
  benchmarks/replay_travel_screen.py --run-dir "$Q" > "$D/quick-travel-audit.json" 2> "$D/quick-travel-audit.log"
```

[复核器](replay_travel_screen.py)先核对起始行程，再按每人的真实请求和当时已结束的工具步骤还原每次上下文。检查来源范围、字符预算、正文与选材摘要，然后才追加本轮记录。输出 `verified_memory_requests` 和双方原生判分数。普通推荐版无需重跑生成或检索。旧版旅行回执没有逐次摘要，原生日志只展示前 2,000 个字符，无法追溯验证完整正文。旧轮次仍须使用其对应版本复核计划和评分。新的旅行适配器会改变对照协议指纹，首次运行需重新生成对照，后续同协议可复用。

从 [ec9e7bc](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/ec9e7bc1591bed4e0bd838b66ae722a6fa49af43) 起，复序实验还要使用原始检出与 E5，在实验的每一段前史上重新执行推荐版检索。首位只写入起始行程，此后每步只追加上一位已完成的记录。比较器自动核对推荐版选材与实验实际交付，分叉后仍须选中相同的来源、区间和正文，实验顺序必须等于这些来源的原序。检查通过后才写 `paired.json`。其中 `panels.travel.trajectory.same_history` 记录核对次数、顺序和注入变化数，与跨轮的 `different_history` 分开。

14 上的离线工程检查沿用第三轮 Quick 的 6 人计划和评分，用合成工具步骤构造两条不同历史，用推荐版实际选材构造有序交付。两条历史在第 2 人起分叉。配对复核用时 21.960 秒，6 次输入均通过，5 次顺序和正文变化。将第 6 人交付改为空并重算选材、正文和汇总摘要后，跨轮检查只能识别出前史不同，同前史复核则拒绝了报告。原件 `$B/receipts/engineering-travel-ec9e7bc-eO0DNC/synthetic.json` 的 SHA-256 为 `580eb0cb4f00a5e36f293d4e38cfd8ddadcea1d4d9472b8a104da4f13526af3c`。未重新生成计划或评估复序收益。

2026-12-13 在 14 上用 [30c57d7](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/30c57d701647f3384bef4815024440242218ed98) 做离线集成检查。用第三轮 Quick 的 6 位旅行者行动和工具轨迹替代生成，实际运行原生环境、HTTP 记忆服务、E5、推荐版和计分器。6 次 SDK 上下文均与本次回放中 Agent 收到的正文匹配，12 个判分及组级指标与旧轮次相同。分别篡改问题、历史、选材、正文、来源序号和先前工具轨迹，6 次均被拒绝。未向模型服务发请求，不计为新一轮答题或复序实验。

### 按完整计划复核旅行组

在 14 使用 [47b48df](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/47b48df/benchmarks/replay_travel_screen.py) 的开发轮入口。先从冻结开发池和原种子恢复入选组，检查每位旅行者的次序和步骤，再从原始计划重新生成官方提交，与当时评分所用的文件逐字节比较。在临时目录重算逐人判定及整组 PS、sPS、SR，完成后自动清理。两侧都须保留原生目录，不能只拷贝 `travel.json`。重放不调用模型或重做旅行规划。此复核只接受完整的开发轮，正式验收仍走 [MemoryArena 原生入口](product-baseline.md#对话个性化数据库和旅行)。

```bash
for run in tiers-quick-cold-v1 tiers-quick-session-9d46aca; do
  PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" \
    benchmarks/replay_travel_screen.py --run-dir "$B/receipts/$run" > "$D/$run.json"
done
```

两轮均为同一个完整组，6 位旅行者、每轮两侧各 6 个判分。官方指标以百分数表示。每个 Agent 步骤包含一次模型调用，原生记录不含底层 HTTP 重试数。表内步骤不能直接加进其他任务的请求尝试总数。复用全部计划时回执中的 `steps` 保留原步数，`new_steps` 为 0，旧用量不算本次开销。

| 轮次 | 方法 | 新执行步骤 | 原生输入 / 输出 token | 原生用时（秒） | PS / sPS / SR（%） |
| --- | --- | ---: | ---: | ---: | ---: |
| 首轮 | long_context | 12 | 218,942 / 52,540 | 1,233.07 | 16.67 / 75.00 / 0.00 |
| 首轮 | 推荐版 | 10 | 105,462 / 44,226 | 856.47 | 16.67 / 83.33 / 0.00 |
| 第二轮 | long_context | 12 | 219,000 / 44,621 | 792.99 | 16.67 / 83.33 / 0.00 |
| 第二轮 | 推荐版 | 11 | 119,686 / 50,676 | 704.22 | 0.00 / 94.44 / 0.00 |

第二轮旅行面板总用时 1,519.44 秒，两侧原生运行合计 1,497.21 秒。该轮重新执行了对照，不能把其 792.99 秒记为已节省。若后续精确命中，可复用其完整计划并重新评分。两轮对照的 sPS 也有变化，只有一个组，不能据此判断得分升降趋势。

14 上两个复核文件在 `$B/receipts/tiers-quick-travel-grades-47b48df`，文件名与上面的重放命令相同。首轮 SHA-256 为 `3c0114e771ad4431a554e8691b6d1921b6f2f46694af5150b43dcfe1d0facbfa`，第二轮为 `4539bd96d928e1efea966271f89c662bb0f08d8f13f135fb98550f479fa6161b`。

### 复核 Persona 判分与调用顺序

用[官方判分复核入口](replay_persona.py)读取已结算的 `evaluate.py` 目录。逐题重建登记的用户历史、题号、选项顺序和官方 MCQ 映射。对两侧分别复核已完成的判分，失败题保留原记录。开发档从冻结题池恢复已选题，Full 另核验官方 5,000 问清单及 100 个有效配对下限。Full 只证明当前公开范围的覆盖及评分，不自动满足独立验证。原始 v1 回执请使用[原协议命令](product-baseline.md#对话个性化数据库和旅行)。

```bash
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
for name in tiers-quick-cold-v1 tiers-quick-reuse-persona-v1; do
  "$V" benchmarks/replay_persona.py --root "$B" --run-dir "$B/receipts/$name" \
    --output "$D/$name-grades.json"
done
```

14 上使用 `b45c2ec` 重新核验了 v1 的 119 个有效配对、239 次官方判分，以及上述两轮 Quick 各 15 个有效配对、30 次判分。复用对照的判分会再次核对，不算新增模型调用。两份原件位于 `$B/receipts/persona-quick-audit-b45c2ec`，按命令顺序，SHA-256 分别为 `9fbdca513cb38d84bbb29bf68455b43c306ee098e6c96c8cec346fabfc853836` 和 `6dc431e5b63d85d7ef5eedbb5734f59afddfc464ac2891b156d2d7cea78cdaa8`。之后的复核脚本版本会改变审计文件自身的摘要。当前未实跑 Standard 或官方 5,000 题 Full。

v1 的 120 问与首轮 Quick 的 15 问均为候选先答。自 `341f08b` 起，Persona 沿用[按历史均衡的顺序规则](benchmark_order.py)。题目身份和种子决定先后，整体及每位用户的先答数之差至多为一。每行的 `arm_order` 是原定先后，`requested_arms` 记录真正发起答题的各侧，不重复列出重试。复用的对照、召回失败后未答题的候选不在其中。复核会拒绝与计划冲突的顺序和错误的复用数量。14 上的离线集成测试使用真实 SDK 和替代答题响应，验证了 15 题的 8 比 7 分配、复用 15 个对照和反转用户后的交付摘要。没有产生新的线上成绩。

### Full 及验证划分

```bash
"$V" benchmarks/evaluate.py --tier full --output "$D/public"
"$V" benchmarks/evaluate.py --tier full --validation-from "$D/public" --output "$D/validation"
```

第一条执行公开复验和原生完整开发序列。完成评估、冻结版本并确认验证范围后才执行第二条。第二条默认包含在线任务和 MemoryArena 的七个验证划分。**仅复验已暴露的四项时，在第二条命令末尾加 `--panels db os alfworld shopping`。** 旅行已切到 v2，和推理、搜索一样会在验证前登记新组。不要把不带筛选的第二条当成日常复跑命令。运行阶段 `phase=validation` 只表示划分，历史暴露情况须按下表判断。Full 不允许开发对照复用，不会自动把一次运行标为 SOTA。正式对照按[各任务原生复核命令](product-baseline.md#在-14-服务器复现)和另行冻结的协议摘要核验。已有 v1 清单仅适用于原始提交，不能拿它为后续提交背书。

PersonaMem-v2 开发用 `data/persona-v2` 和 `data/official-val-ledger-v2.json`，107 位用户对应验证集 383 问。Full 另用 `data/persona-full-ed956dea`。固定[官方数据版本](https://huggingface.co/datasets/bowen-upenn/PersonaMem-v2/tree/ed956dea41521fc4499acbc63f966e0fd3c053ba)，在 14 上已按上游文件摘要验证 benchmark CSV 和 200 份 32K 历史，合计 77,736,560 字节。台账生成命令为 `python benchmarks/prepare_persona_ledger.py --persona "$B/data/persona-full-ed956dea" --split benchmark --output "$B/data/persona-full-ed956dea/official-benchmark.json"`。台账 SHA-256 为 `b454a7006805483d33e3ccb1d43474cbc20e8b18bd8a68c62439c54dd07ee78b`。与当前开发台账用户无交集，历史研究的重合情况见下文。

**全量题表的身份核验。** 从 `78bf14c` 起，[Full 入口](full_protocol.py)在派发和结算 Persona 时同时核对[官方题表和台账](prepare_persona_ledger.py)的固定摘要。台账只能绑定历史与选项。14 上在临时副本中只改一个题面、同步更新回执摘要，旧入口启动和结算均接受，新入口两处均拒绝，原版仍通过。另已核对 [Maasv 的 5,000 条公开检索记录](sota-reference.md#personamem-v2-公开检索归档)。它的选项顺序与产品评估不同，未用于对照复用。

从 `64d694a` 起，Full 在启动对话工作进程前核对数据文件，在结算时核对[原先冻结的完整题单](omni-protocol.md#官方题集全量复测)、任务名和数据摘要。在 14 上分别用官方数据重新生成清单，逐项对照原始编号，LoCoMo 1,540 题与 LongMemEval-S 500 题均一致。用临时清单和模拟回执各删最后一题并重新计算摘要，旧版通过，新版拒绝。以上核对不发起新答题，也没有改变 Quick 或 Standard 的题单。

Full 的覆盖检查从 `454a070` 起会读取启动时的官方清单，并逐项核对任务身份。达到 100 对仍需完整执行选定范围。对话只接受 `full` 划分，PersonaMem-v2 核对每位用户的题号，MemoryAgentBench 核对每份官方配置的题目，在线环境核对完整顺序。MemoryArena 保留所选面板内的所有组，逐人核对旅行、按整篇核对推理会话、按共享首步后的五次购买核对购物，搜索按完整查询组核对。失败与未完成必须区分。任何面板进程失败或尚未结算时不能用该汇总启动隔离复验。

**按完整任务链检查。** 从 [25439d1](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/25439d13e587bd179da85264b80ad6b4eaa4c62e) 起，推理按两份官方数据逐篇核对会话数。渐进搜索对每个有判分的臂核对完整步数和末题布尔判分。开发 110 组含 807 步，预留 111 组含 834 步。每组最多贡献一对，明确失败的臂允许保留未完成步骤，整组不计入有效分母。仍需再用原生回放核对步骤顺序、请求和判分。

从 [b693000](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/b693000629ffcdb173334e0ca509ca3beaff740d) 起，派发和结算都以[登记原件](native-exposure-v1.json)绑定推理及搜索清单，同时核对搜索原生题序与派生判分文件。在 14 用官方清单和临时合成回执验证，推理 217 个会话、搜索 110 个完整组通过，搜索保留 1 对显式失败时计 109 对。总量不变却跨论文移动会话、删掉搜索一步、拿部分分数替代末题判分、删组后重算摘要均被拒绝。单独改动两份清单或两份搜索文件也在派发前被拒绝。未开新留出任务，这些数字只核对分母。

从 `828cd14` 起，入口先整批核对所有请求项的前序 Full 原始回执，再创建输出目录、读取模型令牌和启动并发任务。前序汇总必须完整且无进程失败，版本、实际配置、主机和服务地址摘要必须一致。重新校验各项原生身份、双臂覆盖、快照和有效分母。新汇总的 `preceding` 记录前序汇总与各原件摘要。DB、常规 OS 和 ALFWorld 使用冻结训练状态，购物绑定前序开发回执，结算时还会核对实际引用的摘要。旅行、推理和搜索按独立组启动，不载入前一个划分的状态。

在 14 上以既有 DB 和常规 OS 公开原件构造临时前序汇总，两项各 148 对有效。分别改变运行环境、缺少结算项、记录进程失败、改变分母、改变末项摘要、替换末项实际模型、移除状态、截断末项，8 次均在读取令牌和启动工作进程前被拒绝。ALFWorld 另以历史 109 局核对官方文件、种子和顺序，替换文件摘要或种子均被拒绝。以上检查没有执行新留出题。

在 14 上用已有记录检查，LoCoMo、PersonaMem-v2 和 ALFWorld 的 120 条开发子集均被拒绝，四个尚未完成的 MemoryArena 前缀也被拒绝。两个 FactCon 面板、完整长度 EventQA、ReDial、DB 和常规 OS 的回执满足相应面板的范围检查。该检查只证明覆盖，不能代替独立性证明、原生审计或跨版本复验。

### 在线任务和购物的清单核验

自 [be03647](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/be036479a0102fb312cdcf1d960f04013e25e2fb) 起，Full 派发和结算对 DB、常规 OS 和 WebShop 使用[已登记清单摘要](native-exposure-v1.json)。ALFWorld 直接用官方文件的位置做任务编号，开发与验证分别固定 `train_valid.json`、`new_std.json` 的原始摘要。Quick 和 Standard 的三条在线前缀也在派发和离线复核时检查开发原件。清单或官方文件不符时应恢复相同版本的原件，不能只重算运行目录中的摘要。

14 上用临时副本验证。DB 151 项、OS 150 项、购物 90 组均使用已结算产品开发任务的身份。ALFWorld 只生成官方 3,150 局的顺序清单。分别重排并同步修改回执摘要，`2def65d` 的派发参数检查和范围检查都接受了副本，新版两处均拒绝，四份原件均通过。这个实验没有执行新任务，也没有把顺序核验作为评分。重新运行[第四轮 Quick 复核](#整套-quick-第四轮实测)耗时 187.825 秒，除三项在线复核器自身的源码摘要外，96 对结果与原报告一致。

### 历史样本重合审计

截至 2026-12-13，14 上的 [身份审计](audit_panel_overlap.py) 对照了 [旧冻结清单](holdout-panel-v1.json)、[旧排除清单](holdout-exclusions-v1.json) 和已结算回执。只报告重合，不读取模型答复来决定取样，也未打开新的答题任务。完整的公开复验仍保留官方范围，不从中事后删题或挑出高分子集。

- **PersonaMem-v2** 的 200 位 benchmark 用户和当前 val 专属台账没有交集。但 167 位已出现在旧实验排除清单，其名下共 4,236 道官方题。这个数字描述用户历史暴露的范围，不等于曾答过 4,236 题。旧冻结的 120 题来自另外 31 位用户，这些用户在全量中共占 748 题。剩余 2 位也没有充分证据表明完全未用过。新旧数据目录的 200 份历史文件摘要逐份相同，原 CSV 一致。新台账摘要与旧冻结台账不同，不能以新台账替换旧台账为留出背书。
- **LoCoMo** 的 AgentMemoryBench 和 OmniMemEval 分发使用相同的 10 份会话，但文件名和题目次序不同。按相同历史中的题面精确匹配，旧留出 120 个题面有 117 个唯一匹配，2 个有多个匹配，1 个未找到。统计单位为去重后的“历史与题面”组合。只做精确匹配可能漏掉改写题。没有将不同分发中的同一题号直接视为同一题。

| OmniMemEval 回执 | 尝试题数 | 不同题面与历史组合 | 与旧留出相同的组合 | 共享历史 |
| --- | ---: | ---: | ---: | ---: |
| 产品 v1 LoCoMo 开发 | 120 | 119 | 8 | 8 |
| Quick 首轮离线 | 15 | 15 | 2 | 7 |
| 原研究 cachly 上下文复验 | 120 | 120 | 12 | 2 |

这些结果属于公开复验。原先在单种分发内冻结的面板不能再证明跨实验完全独立。PersonaMem-v2 全量复验将包含那 31 位用户，须在候选锁定后执行。没有重新核验完整使用记录和旧台账前，单列原始分数及限制，保持 `independence_verified=false`。LoCoMo 要验证未见历史的泛化，需要与这 10 份历史无交集的材料。

在 14 上运行下列命令可重算。原件 `$B/receipts/previous-coverage-20261213-v1.json` 的 SHA-256 为 `3a642bfd046b14b8c72e3f0a7dd7186ace4b75872bc311b66edbea5b8b7487c0`，其中记录了输入与审计工具的摘要。

```bash
R="$B/receipts"
"$V" benchmarks/audit_panel_overlap.py \
  --locomo-receipt "$R/product-v1-locomo-dev.json" \
  --locomo-receipt "$R/quick-evidence-v1-locomo.json" \
  --locomo-receipt "$R/omni-locomo-cachly-public-holdout-v1.json"
```

#### 七个原生验证划分

2026-12-13 在 14 上以 [审计程序](audit_native_overlap.py) 生成[历史使用记录](native-exposure-v1.json)。对已使用的五个划分逐条比对冻结清单、任务身份、顺序和两侧执行记录。下表是尝试范围，不代表共同有效分母。

| 验证划分 | 历史比对范围 | 再次执行的性质 |
| --- | --- | --- |
| DBBench | 149 项任务，135 张表 | 公开复验 |
| 常规 Shell OS | 143 个任务 ID，共享在线状态 | 公开复验 |
| ALFWorld | new_std 全部 109 局，4 个场景 | 公开复验 |
| 组团旅行 v1 | 21 个完整组，142 位旅行者 | 公开复验 |
| WebShop | 60 组，2 个商品族，300 个非共享步骤 | 公开复验 |
| 数学与物理 | 21 份既有协议与预留 30 篇论文的编号无交集。223 个预留会话中有 22 个题面在开发集出现过 | `shared_inputs`，不能视作整批独立验证 |
| 渐进搜索 | 8 份既有协议的 110 组查询，与预留 111 组的编号和题面均无交集 | `unverified`，独立性未验证 |

最初在 `706d22f` 的检出中，比对了 `$B/receipts` 顶层以 `memoryarena-{math,search}-` 或 `product-v1-{math,search}-` 开头且带协议的 JSON。对应的 [v1 历史快照](native-exposure-v1.json) SHA-256 为 `1418dd6f2f5fb9f31d84c7d26dca1676620b73d757dd436042f6e466aa38ba7c`，用于识别上表已完整使用过的五个划分。没有使用保留题答案做选型。

#### ALFWorld 的新场景隔离清单

14 上从已保存的 JSON 回执核对任务编号、声明面板和实际执行前缀。共扫描 15,582 个候选文件，得到 38 份不同摘要的原生 ALFWorld 回执，全部匹配各自的官方数据文件指纹。没有将答题或判分用于取样。

| 官方划分 | 游戏 / 场景 | 已有执行记录的游戏 / 场景 | 回执未声明过的场景 / 所含游戏 |
| --- | ---: | ---: | ---: |
| `train_valid` | 3,150 / 108 | 120 / 74 | 34 / 697 |
| `new_std` | 109 / 4 | 109 / 4 | 0 / 0 |

在 `train_valid` 的 34 个候选场景中，仅用场景 ID 和固定种子 `alfworld-scene-reserve-v1` 排序，按完整场景取至至少 150 局，实际封存 9 个场景、151 局。任务保持官方文件中的索引。原生 Python 3.9 worker 的预检确认能枚举全部 3,150 个官方索引，所封存的 151 局覆盖选定场景中的全部任务，与历史 120 局开发序列的 74 个场景无交集。预检启动游戏数和模型调用数均为零，清单复算逐字节一致。

这些结论限于已盘点的回执。原生运行器和回放器都通过 `--scene-panel` 核对固定摘要、任务顺序、场景完整性、训练场景交集和同一训练回执。使用前复核历史声明与实际接触范围，在同一冻结代码、环境和评分条件下验证至少 100 个共同有效游戏，按场景报告分母和配对不确定性。现有 `new_std` 继续作为公开复验。会覆盖封存场景的全量 `train_valid` 实验只能在完成独立验证后派发，或者事先明确将这批材料按公开使用记录处理。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/alfworld-scene-availability-woHF2eBW"
R="$B/receipts/alfworld-scene-reserve-jQQyyB8T"
D=$(mktemp -d "$B/receipts/alfworld-scene-review-XXXXXXXX")
cd "$B/receipts/alfworld-query-segments-HoRHrCbj/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1
V="$B/venv/bin/python"
"$V" -P "$A/audit.py" "$B" "$D/current-exposure.json"
"$V" -P "$R/freeze.py" "$B" "$A/report.json" "$D/panel.json"
cmp "$D/panel.json" "$R/panel.json"
"$V" -P "$R/preflight.py" "$B" "$A/report.json" "$D/panel.json" "$D/preflight.json"
cmp "$D/preflight.json" "$R/preflight.json"
```

新审计用于发现后续暴露。复算清单继续使用封存前的历史报告，清单身份和顺序由原始摘要绑定。

| 原件 | SHA-256 |
| --- | --- |
| `$A/audit.py` | `393240fbf2ccbca919d4eff8a0d2ad20390aede3e9b5a9438e670d7daaf99d22` |
| `$A/report.json` | `6f780a0a9059f07442703af5577cced8e39cf4d0c6756233fae8a403625f27e8` |
| `$R/freeze.py` | `aa782dd3d3a004f111e100bb6bd7107a307333b6cf89685f25a1331263c86473` |
| `$R/panel.json` | `8e79afe118efe8b38dbcc03099d769da3ea5658b25abd23a3754d269b9a6dedf` |
| `$R/preflight.py` | `076f5d05c9cbd200ee3d54be1df066e28a1f7c76859d76dc150d08af17da4ad8` |
| `$R/preflight.json` | `8ab7d79b13be121e04cbc34b04c7c6bde830e94e3cc8f74490f983d2240cbc3a` |

#### 运行 ALFWorld 的场景留出

14 上使用 [d59e59a](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/d59e59a5146a5dfb93e493b8e71653d68521ee42) 运行两侧。训练从同一空状态执行固定 120 局开发序列，候选使用 `trajectory-feedback`，对照使用原生 SkillNudge。两臂共享答题模型、官方环境、任务和评分。留出载入该次运行产生的两侧状态，运行期间不向记忆写入留出轨迹。这是一个已冻结的研究配置，与 `BestMemory.recommended` 产品基线分开记录。

- `$B/receipts/alfworld-reserve-runner-RYn1u9W1/preflight.json` 的 SHA-256 为 `8a40b5b8d5bf4e87b0e990e26d3dbcb0eec6e42fc1f8b8e3f748e971eeb00b73`。用实际 runner 识别 151 个预定索引，并核对既有 120 局训练记录，启动 0 局。
- 新训练目录为 `$B/receipts/alfworld-reserve-training-fN6Y2Epf`。留出队列在 `$B/receipts/alfworld-reserve-holdout-qJqk1hwp`，等待训练退出码为 0、120 局的原生复核和绑定同一训练摘要的记忆复核通过。
- [4644b56](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/4644b569b94533b95e4c0b4e2430eed364bb56dd) 的原生回放记录两侧成功数、共同有效数、各自独胜数、配对成功率差、场景数和各场景局数。`group_bootstrap_95` 按整场景重抽并按游戏数计算差值，区间受 9 个场景和已盘点回执范围限制。14 上 37 项测试和 Ruff 通过，两场景合成验证的区间为 [−0.10, +0.10]。实际训练和留出成绩以结算回执为准。

120 局开发训练已完成原生核验，120 对全部有效，复核了 2,914 次动作。`trajectory-feedback` 成功 90/120，SkillNudge 成功 89/120，两侧分别独胜 8 局和 7 局。记忆复核绑定同一训练回执和原生复核摘要，重放了 120 次形成请求及 120 次记忆注入，确认候选最终有 307 条可回读技能。训练和两项复核的进程以 0 退出。这批任务用于形成两侧的冻结状态，独立复验使用另行封存的 151 局。

| 训练原件 | SHA-256 |
| --- | --- |
| `training.json` | `2a7afd9abcdaafa6e614d2380ce02673923146eaf55a70d3a5918c0179dc99b7` |
| `training-native-audit.json` | `9196d15a8c125b32f8e86983e490ab281943718b8ed40948076b1bc198f5b080` |
| `training-memory-audit.json` | `cc27529f410ba086984758d9c15175da0da2b7c393316aea4861fa78c2af4303` |

14 上的 `$B/receipts/alfworld-reserve-holdout-qJqk1hwp` 已完成全部 151 局。原生动作、环境结果和两侧各 151 次冻结记忆注入均已复核。BestMemory 成功 145/151，原生 SkillNudge 成功 125/151。按九个场景重抽的 95% 描述性区间为 [4.83, 22.83] 个百分点。该轮的训练、分场景结果、配对不确定性与原件摘要在[封存留出报告](agentbench-alfworld-sealed-scenes-report.md)。

以下命令用于在 14 上独立复跑。`BEST_MEMORY_BASE_URL` 和 `BEST_MEMORY_API_KEY` 由运行环境提供。新建目录保存复跑结果，保留已经启动的两份原件。

```bash
set -e
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
R="$B/receipts/alfworld-scene-reserve-jQQyyB8T"
RUN="$B/receipts/alfworld-reserve-runner-RYn1u9W1/checkout"
AUDIT="$B/receipts/alfworld-scene-report-hgQ2ciNw/checkout"
D=$(mktemp -d "$B/receipts/alfworld-scene-repeat-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1
native=(--agentbench "$B/upstream/AgentMemoryBench"
        --worker-python "$B/assets/alfworld-native-python39/venv/bin/python"
        --worker-root "$B/assets/alfworld-native-python39/worker"
        --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json")
recipe=(--split train_valid --seed alfworld-online-v1 --memory-profile trajectory-feedback
        --no-allow-revisions --example-limit 3 --baseline skill_nudge --formation-max-tokens 4096
        --budget 24000 --limit 20 --model qwen38_27b_junlian_tp4 --base-url "$BEST_MEMORY_BASE_URL")
frozen=(--training-receipt "$D/training.json" --scene-panel "$R/panel.json")

cd "$RUN"
"$V" -P -u benchmarks/official_alfworld.py "${native[@]}" "${recipe[@]}" --count 120 \
  --output "$D/training.json"
cd "$AUDIT"
"$V" -P -u benchmarks/replay_alfworld.py "${native[@]}" --workers 2 --receipt "$D/training.json" \
  --output "$D/training-native-audit.json"
"$V" -P -u benchmarks/replay_trajectory_memory.py --receipt "$D/training.json" \
  --native-audit "$D/training-native-audit.json" --output "$D/training-memory-audit.json"
jq -e '.attempted == 120 and .valid == 120' "$D/training-native-audit.json"

cd "$RUN"
"$V" -P -u benchmarks/official_alfworld.py "${native[@]}" "${recipe[@]}" "${frozen[@]}" \
  --count 151 --output "$D/holdout.json"
cd "$AUDIT"
"$V" -P -u benchmarks/replay_alfworld.py "${native[@]}" "${frozen[@]}" --workers 2 \
  --receipt "$D/holdout.json" --output "$D/holdout-native-audit.json"
"$V" -P -u benchmarks/replay_trajectory_memory.py --training-receipt "$D/training.json" \
  --receipt "$D/holdout.json" --native-audit "$D/holdout-native-audit.json" \
  --output "$D/holdout-memory-audit.json"
jq '.paired' "$D/holdout-native-audit.json"
```

#### 不同论文中的重复子题

**论文编号和末题都不同，仍可能复用整段子题输入。** 2026-12-13 在 14 上用 [9177e62](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/9177e62449cf97d5a3545d46f4ab2c5f3c7fb340) 复查了两个划分。按原始顺序读取各组的题面及对应背景。先折叠大小写，做 Unicode NFC 归一化并合并空白，再用预留的每一步和开发集中全部步骤比较。空背景本身不构成重合。输入相同的预留步骤只计一次，即使它在开发中出现多次。未使用答案、裁判结果或检索命中作判断。

| 划分 | 预留步数 | 题面重复 | 非空背景重复 | 题面和背景同时重复 | 末题重复 | 完整序列重复 | 涉及整组及步数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 数学与物理 | 223 | 22 | 5 | 21 | 0 | 0 | 3 篇数学论文，33 个会话 |
| 渐进搜索 | 834 | 0 | 无单独背景 | 0 | 0 | 0 | 0 组 |

直接按原文比较，数学与物理仍有 21 步的题面和背景同时相同，其中 16 步的背景为空。保留全部 30 篇、223 个会话和原有顺序。重复子题可以影响同一篇后续步骤，不能只剔除这 22 题再宣称余下题目独立。其余 27 篇共 190 个会话也仅通过了文字重合检查。整批结果不得用作未见样本晋升依据。搜索未发现相同题面，仍可能有语义相近的问题或共用文档。

[只读检查命令](#记录尚未结算的验证组)生成的原件为 `$B/receipts/inputs-9177e62-EyNPjS8W/exposure.json`，SHA-256 为 `58c757f22134d2be248ab7b12b956cd825c514eb27da78b74a488b63afe29623`。两项原资产根的既有调度登记均为零。另用临时目录模拟首次派发与再次派发。首次推理为 `shared_inputs`，搜索为 `unverified`。第二次均为 `public_replay`。四份临时回执篡改受影响组数后，结算全部拒绝。没有为真实预留组登记使用或运行答题。

#### 封存数学与物理的整篇论文留出

14 服务器重新核对当前的 23 份历史论文选择声明和已调度登记，覆盖原开发集的 30 篇论文。按官方题面、非空背景与原始顺序比对。遇到共享输入时排除整篇论文，避免该篇前面的重复子题影响后续表现。保留 **27 篇、190 个完整任务会话**，包括数学 17 篇、149 个会话和物理 10 篇、41 个会话。保留论文之间也没有检测到相同题面或相同非空背景。这个隔离结论限于已盘点的回执和文本检查。

[44d9cd5](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/44d9cd5) 让原生运行器与合并复核器都通过 `--paper-reserve` 核对这份封存清单。清单绑定原数学、物理 JSONL 和原面板。三分片按整篇论文分配，每篇内部仍从空状态按原顺序执行。14 上 37 项评估契约测试、Ruff 和真实资产预检通过。原始面板仍为 223 个会话，封存面板为 190。调换论文顺序的副本在运行前和复核入口均被拒绝。此次只做输入和调度预检，模型调用为 0。

数学与物理联合报告按原生 SR、PS 和共同有效会话结算，单列两个领域及论文数。物理的 41 个会话单独达不到 100 对验收门槛。已封存的 27 篇也包含在原 Full 的推理留出里，旧入口运行会记入相同材料的接触历史。

在 14 复算封存清单并运行原生预检。

```bash
set -e
B="$HOME/best-memory-eval"
R="$B/receipts/reasoning-paper-reserve-OfRnuMoW"
D="$B/data/memoryarena-da1a37c8"
OUT=$(mktemp -d "$B/receipts/reasoning-paper-repeat-XXXXXXXX")
cd "$R/checkout"
V="$B/omni-venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$V" -P "$R/seal.py" "$B" "$OUT"
cmp "$OUT/panel.json" "$R/panel.json"
native=(--upstream "$B/upstream/MemoryArena" --dataset "$D/formal_reasoning_math/data.jsonl"
        --physics-dataset "$D/formal_reasoning_phys/data.jsonl"
        --panel "$B/receipts/memoryarena-math-physics-panels-v1.json"
        --paper-reserve "$R/panel.json" --split holdout)
"$V" -P benchmarks/official_memoryarena_math.py "${native[@]}" --freeze-only
```

原生评估时，同一冻结配置传给各分片，用 `--shard-count` 和 `--shard-index` 指定分配。合并复核把上述 `native` 参数原样交给 `merge_memoryarena_shards.py --task math`，再用重复的 `--receipt` 传入所有分片。运行和复核均以 `paper_reserve_sha256` 绑定这次留出。

| 14 原件 | SHA-256 |
| --- | --- |
| `$R/seal.py` | `d8a3edb8879da9a8b6905392b3fca3316893f77898b43a97023cad465dbe4ddc` |
| `$R/panel.json` | `4c2add398d7d98a4f05fa0cd18e193d19cf4805ade68154cab4bc5014e0da46f` |
| `$R/binding-check.txt` | `59bcc18457696b35880d6b9e6bcaac10cc21eeef738d6e66a58fd470b8cb6e07` |

#### 旅行组和起始行程的重合

**旧版 Full 的两个旅行划分合计覆盖 41/270 组，只有 30/45 份不同的起始行程。** 从 `2012f2b` 起，Full 的 `results.travel.official_coverage` 同时列出本次及官方总计的组数、旅行者数、基础行程数。`complete` 仅表示所有官方组均已尝试，另看共同有效数与原生复核。14 上用旧研究回执的临时副本检查覆盖字段，开发 20 组 145 人、历史留出 21 组 142 人，两者各有 18 份起始行程，均为 `complete=false`。没有用这两份历史成绩替代正在运行的产品基线。

[行程审计](audit_travel_coverage.py)只用官方输入身份和历史声明。对 `base_person.daily_plans` 的有序内容做稳定摘要，每份行程有 6 个不同任务组，每组保留全部旅行者及原有顺序。另检查去除空白和大小写差异的起始请求、旅行者问题是否跨行程重复。检查了 14 份旧协议和已有原生计划文件。旧两批任务有 6 份相同行程。另有 139 组、961 位旅行者虽然不在旧清单内，仍沿用了已接触的行程。

为避免把旧材料重新算作留出，v2 将上述 30 份行程全部归入开发，超过通常的 60%。剩余 15 份按天数排序，同天数内以 `best-memory-arena-travel-v2` 和行程摘要稳定排序，交替分给最终测试和验证。每份行程只属于一侧。新增的使用记录只更新接触数，不移动题目。

| v2 冻结划分 | 起始行程数 | 3 / 5 / 7 天行程数 | 完整组 | 旅行者 | 已知接触的起始行程 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 开发 | 30 | 10 / 12 / 8 | 180 | 1,248 | 30 |
| 验证 | 7 | 2 / 2 / 3 | 42 | 291 | 0 |
| 最终测试 | 8 | 3 / 1 / 4 | 48 | 330 | 0 |

自 `e5413ef` 起，Full 的旅行入口固定使用上述 v2 清单，Quick、Standard 和正在运行的产品 v1 仍用旧开发池。两套开发池都不包含 v2 验证和最终测试行程。表内接触数是预登记时的快照。各阶段共用工具库，历史审计不能排除其他环境的接触。即使逐人分母超过 100，也只有 7 或 8 份潜在独立行程。标准答案字段全部移除后，14 上得到相同划分。在临时目录中增加一个未完成的协议和一份没有回执的原生计划，分别标出了同一行程下全部 6 组，原清单不变。

在 14 上从 `4d4a884` 或含该脚本的检出执行。输出只含统计、任务 ID 和指纹。历史增加后复核清单摘要，并重新检查接触数。

```bash
B="$HOME/best-memory-eval"
PYTHONPATH="src:benchmarks:$B/arena-deps" PYTHONDONTWRITEBYTECODE=1 \
  "$B/omni-venv/bin/python" benchmarks/audit_travel_coverage.py --root "$B" \
  > "$D/travel-coverage.json"
```

2026-12-13 在 14 保存的 `$B/receipts/travel-itineraries-20261213-v2.json` SHA-256 为 `10035bba800f42e8c2c56c4c9f44964fe1ad8c45ffb3c9aaf6091b918e9dff2e`，其中 `manifest_sha256` 为 `66b45739e9e8744934ee25e465643be2427d2c66311872da45e0315b6707d632`。

#### 分阶段运行旅行 Full

下面以单独运行旅行为例。已在整批 Full 完成相同阶段时，直接使用整批的原目录。所有阶段用同一干净检出、配置、机器和资产根。运行前先完成上面的只读审计。开发和验证都要另做原生评分复核。每阶段均需覆盖该阶段全部组且至少 100 对共同有效。

```bash
"$V" benchmarks/evaluate.py --tier full --panels travel --output "$D/public"
# 仅在开发批完整结算且准备好验证时运行
"$V" benchmarks/evaluate.py --tier full --panels travel \
  --validation-from "$D/public" --output "$D/validation"
```

**最终测试只派发一次。** 确认候选冻结、验证通过、资源可用后再执行下列命令。入口核对公开批与验证批汇总、各自的原始回执、运行环境、两阶段之间的关联和既往接触情况。任何前序批次有未结算项或进程失败都不能进入下一阶段。

```bash
"$V" benchmarks/evaluate.py --tier full --panels travel \
  --validation-from "$D/public" --test-from "$D/validation" --output "$D/test"
```

原生复核按阶段分别执行。将 `stage` 和 `run` 对应设为 `dev/public`、`validation/validation`、`test/test`。不要合并三个阶段的分数作为独立验证成绩。

```bash
stage=dev
run="$D/public"
PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" \
  benchmarks/merge_memoryarena_shards.py --task travel --split "$stage" \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/group_travel_planner/data.jsonl" \
  --panel "$B/receipts/memoryarena-travel-panels-v2.json" \
  --receipt "$run/travel.json" --output "$run/travel-audit.json"
```

`receipts/validation-exposure/travel` 按冻结清单和阶段登记整批行程，保留该目录才能延续历史。验证中断后，换目录重跑会标记为 `public_replay`。最终测试从登记时起就占用唯一机会，自 `d7c7868` 起，首次验证和最终测试的工作进程都只允许在登记目录启动一次。原生程序会跳过已有计划，因而这两个阶段拒绝沿用已有计划目录。中断后保留原件并报告未完成，不能自动重开。首次派发仍标记为 `unverified`，独立性与原生评分均须另行核实。

2026-12-13 在 14 的临时资产根，用真实调度器和模拟工作进程检查了三阶段的身份、组序和分母。分别替换开发汇总摘要、开发原件摘要、验证接触记录均在最终登记前被拒绝。移走验证目录后再跑，42 组全部记为已接触。三个并发最终登记仅一个成功，移走其输出后不能再登记。正式资产根没有新增旅行登记，未对 v2 验证或最终测试组答题。

#### 记录尚未结算的验证组

数学与物理、渐进搜索的留出还需核对启动前的实际使用情况。自 `12f1af4` 起，审计同时查找 `$B/receipts` 下含 `summary.json` 的各级运行目录中的 `math.json` 和 `search.json`。只核对协议声明的论文或查询组、数据版本及实际题目身份。协议已声明的组即使尚无判分，也算接触过。不同运行中的同名文件按相对路径区分。不跟随软链接，不扫描原生交互日志或正文向量缓存。

自 [78ba507](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/78ba5076751dc9630d6904031eea6321ae7b673a) 起，`evaluate.py --tier full --validation-from …` 在前序核验通过并取得运行凭据后、启动任何工作进程前，为本轮选中的数学与搜索验证组登记使用情况。无需额外命令。每组在 `$B/receipts/validation-exposure/<面板>/` 中独占创建一个以数据版本和组 ID 摘要命名的空文件。Quick、Standard、Full 的公开阶段及只读审计都不会创建这些登记。换输出目录、删除旧回执或重排相同组不会清除登记。调度后中止仍保留记录，这是对暴露范围的保守估计。

- `summary.json` 的 `preceding.exposure.<面板>` 保存本次派发前的历史证据。`previously_scheduled` 只计既有登记，`overlapping_groups` 对历史协议和既有登记取并集，不重复计数。结算时重新核对执行清单摘要，并将此前证据的摘要写入 `historical_use.prior_exposure_sha256`。
- 已使用或登记过完整组时标为 `public_replay`。整组未使用但题面或非空背景共享时标为 `shared_inputs`。都未发现时标为 `unverified`。三者均保持 `independence_verified=false`。派发前的 `preceding.exposure.<面板>.input_overlap` 和结算后的 `results.<面板>.historical_use.input_overlap` 均仅保存汇总计数。结算按冻结输入重新计算，拒绝与派发记录不符的结果。程序不阻止公开复验。最终盲测仍要在候选和协议冻结后执行一次，另行核实独立性。
- 记录限于同一资产根。迁移评估机时需保留 `receipts` 内的历史回执和登记。未登记且放在其他路径的旧运行、已删除的旧历史、外部使用记录和其他分发中的改名任务都可能漏计。

在 14 上执行下列只读检查。输出反映检查时的历史，启动新的验证后会包含刚登记的组，不能将它替换到该轮的 `preceding` 中。

```bash
"$V" benchmarks/audit_native_overlap.py --root "$B" > "$D/native-exposure.json"
sha256sum "$D/native-exposure.json"
```

2026-12-13 在 14 上用 `78ba507` 重新检查了七个划分，原有字段与 v1 的七项结论一致，数学与搜索均为 0 个已登记组。审计输出保存在 `$B/receipts/native-exposure-20261213-v3.json`，SHA-256 为 `f9f0f38b9ee40e9f9f2222e29e461c5eea96161352242d96b7f3c81a1912ef7c`。审计器版本及新增字段会改变文件摘要。

2026-12-16 在 14 用 `e1f8611` 再次只读核验。渐进搜索纳入 9 份既有协议，111 个预留组和 834 个步骤均未发现与已登记开发组的原生序列、归一化题面或非空背景重合，预留组登记仍为 0，状态保持 `unverified`。数学与物理纳入 22 份协议，223 个预留会话中 22 个题面重合，涉及 3 篇论文，状态为 `shared_inputs`。本次未派发验证任务或读取答题结果。回执 `$B/receipts/native-exposure-refresh-M51AJ5Ty/exposure.json` 的 SHA-256 为 `43581ec6c527c12939a17c25c4d5380f13e8f37712da241fedcb912d215756cd`。

**验证范围。** 在 14 的临时资产根使用合成数据和替代工作进程，运行真实调度、汇总与覆盖检查。两个不同目录各一份尚无答题行的协议，旧版漏记两组，新版识别两组。删除第一次输出后再次调度，数学与搜索的首次状态均为 `unverified`，第二次均为 `public_replay`。前序分母不符时不会登记，缺少历史摘要或更换清单时无法结算。三个并发登记请求针对相同 110 个合成组，最多一个可获得零重合。未执行真实留出任务，未写入正式资产根的使用登记。

## 首轮耗时校准

2026-12-13 在 14 服务器与原有大面板并行，固定轮换批次 `2026-W50`。离线步骤使用 `2f8cd6a`。下表记录各自进程耗时，召回合计只计 SDK 查询和渲染，其他时间还包括加载、完整历史入库、E5 建索引、清理与系统竞争。

| 任务 | 题数 / 独立历史 | 命中任一 / 命中全部 | 召回合计 | 整体耗时 | 答题和判分调用 |
| --- | --- | --- | ---: | ---: | ---: |
| LoCoMo 消息 | 15 / 7 | 14 / 12 | 2.92 秒 | 151 秒 | 0 |
| LongMemEval-S 会话 | 15 / 15 | 15 / 15 | 5.07 秒 | 1,911 秒 | 0 |

原始文件在 `$B/receipts/quick-evidence-v1-{locomo,longmemeval-s}.json`，对应 SHA-256 为 `f81218e4abb564f9db98008b55c70734b4c87ce6fc7b9ce36acb6e27a1adb815` 和 `c54a4dd2e1493030e4e4011b09df16d300b07d1c60b3dbd1e62e5c2df18ad8f7`。

### E5 正文复用实测

2026-12-13 在 14 的 `2e06e27` 上各启动一个 `--jobs 1` 的离线进程，固定 `2026-W50`。两个任务并行，各自先冷跑、再复用。冷跑时缓存命中均为零。完整历史、索引更新、查询向量和 SDK 选材每轮都重新执行。再次运行时只省去了正文批次的模型计算，没有复用答题或评分。

| 离线任务 | 题数 | 冷跑 | 复用 | 耗时减少 | 热运行复用的正文向量 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 15 | 150.101 秒 | 32.957 秒 | 117.144 秒，78.0% | 4,277 |
| LongMemEval-S | 15 | 1,386.734 秒 | 44.293 秒 | 1,342.441 秒，96.8% | 14,833 |

两轮各 30 个查询均实时编码，均无答题和判分调用。相同任务在两轮之间及与早期 `2f8cd6a` 的无缓存运行相比，题目身份、SDK 有效配置、原文区间、证据顺序与最终上下文摘要逐题相同。LoCoMo 仍为 14 题命中任一标注消息、12 题命中全部。LongMemEval-S 的 15 题仍全部命中标注会话。另用实际 E5 验证，改动同批文本会重新编码，损坏文件会被拒绝。

并行服务的负载会变化。表内以同一提交本次冷跑为分母，不能用早期的 1,911 秒计算节省率，也不能把离线加速比例外推为包含生成和判分的整套 Quick 提速。首轮在线实测仍为 60 分 55 秒。开发样本轮换或编码条件变化后，复用量可能下降。

14 上的原件在 `$B/receipts/tiers-quick-e5-<面板>-<阶段>-v1`。各行依次给出 `summary.json` 和 `<面板>.json` 的 SHA-256。

| 面板与阶段 | 汇总 | 原始交付 |
| --- | --- | --- |
| locomo cold | `66bff9bdf465d57c9959f651b38161d03cfed7ecbf8d2afff7ecfccacab873cb` | `2c6ff5b544ce324400c8cbb43ad03b9eea67ac02f29349f2ed0c6e7ac146fc91` |
| locomo warm | `46959228c2d4803b6e5277d7ce7b6a3999d960d3907aed206907a8486c7130d1` | `a5e7eabeb5f4d80425d9189fbdec570fe27623974b9e245172f7e1246f5a18be` |
| longmemeval-s cold | `d7d3805dd63986ea07f74793ff4282863c8c79fec1d1a654cfb60ceb4b5bcfd0` | `aeb59b5d9336958d758552732120ed2f682577b97e21045daf4a5a31977f99de` |
| longmemeval-s warm | `139379db47814b2ee745da631959b597c422718793c97af698fcd20ce1428370` | `60505a8f1fce2595798d5cf2354f049144daa5e85f83c267fa01ac31aaff48fc` |

由 `98b0266` 的 `evaluate.coverage` 对原件重建交付指纹。LoCoMo 为 `f8fb60d764bc5d4a35b0bce9682b4dd0d51b639f24e16dc386b2e043bc3756f2`，LongMemEval-S 为 `725c0633572e7a33373becc2c54b71e0f2f42621fcfc1c563994b6d225fa6a4d`。复算不需要重新向模型发请求。

```bash
"$V" - <<'PY'
from pathlib import Path
from evaluate import coverage, native

root = Path.home() / "best-memory-eval"
for panel in ("locomo", "longmemeval-s"):
    cmd, _, _ = native(panel, root)
    dataset = Path(cmd[cmd.index("--dataset") + 1])
    files = [root / "receipts" / f"quick-evidence-v1-{panel}.json"]
    for phase in ("cold", "warm"):
        files.append(root / "receipts" / f"tiers-quick-e5-{panel}-{phase}-v1" / f"{panel}.json")
    stats = [coverage(path, dataset) for path in files]
    for field in ("units_sha256", "config_sha256", "delivery_sha256", "any", "all"):
        assert len({item[field] for item in stats}) == 1, (panel, field)
    print(panel, stats[0]["delivery_sha256"])
PY
```

### 按独立历史隔离后的 Persona 在线复测

14 上以 `3d41ca1` 重跑 `2026-W50` 的 14 位开发用户、15 问，原始数据、题单、角色、模型、服务地址、回答上限和 SDK 源码与首轮相同。因评估协议和配置指纹已改变，双方全部重新答题，没有复用任何答案。精确批次缓存预先由离线重放填充，复用 5,023 段，新增正文编码 0 段。此次只跑一个面板。

- 15 对共同有效。推荐版 11/15，全历史 9/15。推荐版独赢 4 题、独输 2 题。按 14 位用户成组重抽的描述性 95% 差值区间为 [−21.43, +42.86] 个百分点。样本不足以确认提升或晋升策略。
- 推荐版先答 8 题，对照先答 7 题。两侧分别请求 15 和 16 次，包含对照的 1 次重试。推荐版召回 p50 和 p95 分别为 110.39、151.19 毫秒。官方离线复核 30 个判分。反转用户顺序后，15 题的来源、条数、选中区间、交付顺序和实际渲染的记忆正文摘要全部匹配。
- 推荐版逐题正误与首轮相同，对照有 2 题从错变对。两次对照判分及调用顺序不同，不能用作单因素消融。此前 15 题的纯对照复用试验另见[全套 Quick 与复用实测](#全套-quick-与复用实测)。

| 14 上的阶段 | 首轮冷启动 | 本次预热 | 节省 |
| --- | ---: | ---: | ---: |
| Persona 单面板墙钟 | 1,977.15 秒 | 816.63 秒 | 1,160.52 秒，58.7% |
| 按用户去重的历史接入和建索引 | 891.89 秒 | 3.27 秒 | 888.62 秒 |
| 两侧答题合计 | 1,022.23 秒 | 806.21 秒 | 216.02 秒 |

本次总入口耗时 816.637 秒。首轮同时调度 6 个面板，本次单独运行。除了缓存命中，服务负载、配对先后和运行版本也有变化。不能把墙钟差额全部归因于缓存，更不能外推到 12 个面板。

复现时在 `3d41ca1` 运行下列命令。输出路径须尚未创建。此后再次执行若命中已登记的有效对照，会只请求候选，须按回执中的 `reused` 与 `saved_calls` 区分。

```bash
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
RUN="$D/persona-isolated"
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 1 --panels persona --output "$RUN"
"$V" benchmarks/replay_persona.py --run-dir "$RUN" --output "$RUN/grades.json"
"$V" benchmarks/replay_persona_retrieval.py --root "$B" --receipt "$RUN/persona.json" \
  --reverse --output "$RUN/reverse.json"
```

| 原件，相对于 `$B/receipts/tiers-quick-persona-isolated-3d41ca1` | SHA-256 |
| --- | --- |
| `summary.json` | `da80259bd3548370f2a89fbe5790c8f386b8cf89b4335d900dcd2737359d5bea` |
| `persona.json` | `b4f3693bcd249bdfeb4ed0c29a9d6444caa7d572e27a0936df45468325934732` |
| `persona.passages.json` | `6ea6e2f0e64874c22c5978454d39b0783e5342ea57e756cbc78c0fb7f0b2650e` |
| `grades.json` | `d2476f3e7df7b8f0e0a0185b8363b612ce9db7bef4d4b39a5e2f81a914280512` |
| `reverse.json` | `3a9c9ef1f87f98768df4e7cc948226125d1cac2938264607eedac02e5261c387` |

### 全套 Quick 与复用实测

在 `42f4f6e` 上冷启动，使用 6 个并发进程，不复用上一轮答案。12 个面板在 **3,655.05 秒（60 分 55 秒）** 内结算。共执行 96 对，95 对双方有效。LoCoMo 候选有 1 次 `EmptyLengthLimitError`，不判为错误答案，也没有替换样本。答题和判分尝试可计数的部分共 499 次，另有旅行调用与技能整理开销。各项分母仅用于核对负载，不计算跨任务准确率。

| 面板 | 有效 / 尝试 | 本面板用时（秒） | 已计答题和判分尝试（对照 / 候选） |
| --- | ---: | ---: | ---: |
| PersonaMem-v2 | 15 / 15 | 1,977.15 | 16 / 15 |
| LoCoMo | 14 / 15 | 1,849.79 | 30 / 32 |
| LongMemEval-S | 15 / 15 | 3,654.94 | 30 / 30 |
| EventQA 完整长度 | 10 / 10 | 3,226.16 | 10 / 10 |
| ReDial | 5 / 5 | 2,002.91 | 5 / 5 |
| InfBench | 5 / 5 | 1,781.49 | 20 / 20 |
| FactCon 单跳 | 5 / 5 | 465.39 | 5 / 5 |
| FactCon 多跳 | 5 / 5 | 444.60 | 5 / 5 |
| DBBench | 5 / 5 | 404.99 | 19 / 19 |
| 常规 OS | 5 / 5 | 160.32 | 21 / 18 |
| ALFWorld | 5 / 5 | 588.28 | 88 / 91 |
| 组团旅行 | 6 / 6，完整 1 组 | 2,189.66 | 未知 |

**超时原因和局限。** 墙钟比 30 分钟目标多 30 分 55 秒，也超过首轮估计上限 55 秒。最慢的 LongMemEval-S 有 15 份独立长历史，两臂回答及判分合计 871.05 秒，剩余约 2,784 秒还包括历史加载、完整建索引、召回和进程开销。单独离线重复同样选材时，1,911 秒中仅 5.07 秒用于查询和渲染。仅靠减少裁判调用很难把这轮压到 30 分钟。未缩短历史，未改变任务链和回答上限。

**对照复用。** 同一提交和批次只重跑 PersonaMem-v2 候选。15 题的对照记录逐题完全一致，实际对照调用从 16 次降至 0，候选仍调用 15 次。面板从 1,977.15 秒缩短到 1,150.37 秒，减少 826.78 秒（41.8%）。冷启动的对照本身用时 679.75 秒。两次历史处理分别用时 891.89 和 753.52 秒，说明系统负载也有变化。不能把整个差值归因于缓存，亦不能推断整套 Quick 同比例加速。此次使用显式回执复用，之后 `0b1488a` 增加自动索引。Standard 尚未启动，等待有改动显示收益。

按以下方式在首轮检出中复测同一任务顺序。当前入口可用同样参数，开发协议指纹变更后需先产生匹配的对照回执。

```bash
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 6 --output "$D/cold" \
  --panels travel longmemeval-s persona infbench redial eventqa-full locomo alfworld db os factcon-sh262k factcon-mh262k
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 1 --panels persona \
  --reuse-from "$D/cold" --output "$D/reuse-persona"
```

| 14 上的原件（相对于 `$B/receipts`） | SHA-256 |
| --- | --- |
| `tiers-quick-cold-v1/summary.json` | `adfc30ed79104eb35edf9315c56c41ae29e2aec9a8879612156bf13cffa22d02` |
| `tiers-quick-reuse-persona-v1/summary.json` | `fd1edede55d43f51da259c1d05a31a5b0454ae8644ddf08227f6a325edf34fc9` |
| `tiers-quick-cold-v1/persona.json` | `772c084f804306615bb4a3d6adbd62c87889d69800d5a71f0e92d1bd146985a2` |
| `tiers-quick-reuse-persona-v1/persona.json` | `837d52243c21dc1e7250971e37467409e7a0a03301fa74bf71f369b6b3994a5c` |

### 整套 Quick 第二轮实测

2026-12-13 在 14 的 `9d46aca` 检出，使用 `2026-W50`、6 个工作进程、首轮题单和调度顺序。12 项全部结算，两轮各尝试 96 对、95 对共同有效。合计只反映工作量。推荐版 SDK 保持统一，没有按面板更改策略、提示或模型。

| 指标 | 首轮 42f4f6e | 第二轮 9d46aca |
| --- | ---: | ---: |
| 墙钟耗时 | 3,655.053 秒 | 2,025.095 秒 |
| 可计答题和裁判尝试 | 499 | 465 |
| 实际复用对照题数 | 0 | 15 |
| 复用直接省去的可计调用 | 0 | 16 |
| 正文编码 / 复用段数 | 当时未计数 | 32,255 / 25,062 |

第二轮 **33 分 45 秒**，比首轮少 **27 分 10 秒（44.6%）**，比目标多 3 分 45 秒。正文只有部分命中，两轮的并行负载、编码隔离及配对先后也不同。没有把总调用差额 34 次都归因于复用。原生旅行没有逐次调用计数，技能整理开销也不在此统计内。

| 面板 | 有效 / 尝试 | 面板耗时（秒） | 已计尝试（对照 / 推荐） | 正文编码 / 复用 |
| --- | ---: | ---: | ---: | ---: |
| 组团旅行 | 6 / 6，1 组 | 1,519.44 | 未计 | 不使用 |
| LongMemEval-S | 15 / 15 | 821.99 | 30 / 30 | 0 / 14,833 |
| PersonaMem-v2 | 15 / 15 | 429.06 | 0 / 15 | 0 / 5,023 |
| InfBench | 5 / 5 | 1,054.67 | 20 / 20 | 5,878 / 0 |
| ReDial | 5 / 5 | 847.71 | 5 / 5 | 8,957 / 0 |
| EventQA 完整长度 | 10 / 10 | 1,839.20 | 10 / 10 | 14,827 / 0 |
| LoCoMo | 14 / 15 | 1,596.03 | 32 / 31 | 0 / 4,277 |
| ALFWorld | 5 / 5 | 296.42 | 88 / 74 | 不使用 |
| DBBench | 5 / 5 | 174.47 | 20 / 19 | 不使用 |
| 常规 OS | 5 / 5 | 98.95 | 20 / 16 | 不使用 |
| FactCon 单跳 | 5 / 5 | 168.00 | 5 / 5 | 1,761 / 0 |
| FactCon 多跳 | 5 / 5 | 110.17 | 5 / 5 | 832 / 929 |

**最晚结束的任务。** LoCoMo 等待首个空闲进程约 429 秒，随后运行 1,596 秒。两臂可计答题和判分时间约 1,250 秒，推荐版召回 p50 / p95 为 236 / 381 毫秒。与首轮相同的一道题在推荐版三次请求后仍出现 `EmptyLengthLimitError`，选材、区间和交付的 27,585 字符正文一致。保留失败，不替换样本。EventQA 的 4 份完整历史需要新编码 14,827 段，单项已超过 30 分钟。

**调度校准。** 从 `bb5a2ed` 起只交换 Quick 的 LoCoMo 与 InfBench 启动次序，Standard 和 Full 未变。用两轮实际面板耗时做 6 个工作进程的排队模拟，每次把下一项分给最早空闲的进程。首轮预计耗时不变，第二轮从 2,025.089 降至 1,839.200 秒，减少约 186 秒。模拟固定每项耗时，无法反映负载变化，不能把 30 分 39 秒写作实测结果。

**判分与复用。** 用 `10b188d` 的离线入口复核 OmniMemEval 的 60 份上下文、59 个有效判分和 MemoryAgentBench 的 60 个判分。用 `9d46aca` 复核 Persona 的 30 个判分，合计 149 个已保存的判分。此处不含在线任务。旅行另行[按完整计划复核](#按完整计划复核旅行组)了 12 个逐人判分。以本轮原始协议和各面板原生依赖重查对照索引，可找到 96 份有效对照，对应 251 次可计请求。只有本轮已命中的 15 题计入实际节省。不同周次、代码或协议变更时需重新判断。

**同一交付下的波动。** 第二轮 Persona 沿用 `3d41ca1` 独立运行的全部 15 个对照，候选逐题重新回答。对照仍为 9/15，候选由 11/15 变为 9/15，2 道选项变化均由对变错。14 位用户的 15 题选材、区间、顺序及正文指纹逐题相同。反转用户顺序后离线重建仍匹配，交付指纹为 `186737e5da475319c39b65f5abb1be89979c66131b99f4b519ecfbd28fcb385a`。这两题分差没有伴随检索交付变化，不能归因于检索策略。没有据此启动 Standard 或晋升新配置。

**复现与审计。** 本次在线使用旧调度顺序。给后续版本传入同样的 `--panels` 才能和本次按相同队列比较耗时。用新默认配置时直接省略该参数。复用情况取决于各面板实际命中记录。仅重算已有耗时和诊断时无需重发请求，可直接运行下面的离线命令。

```bash
R="$B/receipts"
Q="$R/tiers-quick-session-9d46aca"
P="$R/tiers-quick-persona-isolated-3d41ca1"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
"$V" benchmarks/screen_costs.py "$R/tiers-quick-cold-v1" "$Q" > "$D/costs.json"
"$V" benchmarks/compare_screens.py "$P" "$Q" --panels persona > "$D/persona-paired.json"
"$V" benchmarks/replay_persona.py --run-dir "$Q" --output "$D/grades.json"
"$V" benchmarks/replay_persona_retrieval.py --root "$B" --receipt "$Q/persona.json" \
  --reverse --output "$D/reverse.json"
```

成本及配对工具使用 `f7cf418`。Persona 检索重放需在 `9d46aca` 原运行检出中执行，耗时会改变重放文件摘要。上述 `Q` 为原件目录。另七项判分按[开发轮复核命令](#复核开发轮耗时与原生判分)执行，把其中的 `Q` 设为该目录。

| 14 上文件，相对 `$B/receipts` | SHA-256 |
| --- | --- |
| `tiers-quick-session-9d46aca/summary.json` | `35ffdb0de96995d2bbba4ff6dd6d8bda1d61e4993a8e694e5273ad2704664627` |
| `tiers-quick-session-9d46aca/persona.json` | `a8d8d13027ad4007aa11443a3afba6f9dc0490088ea6332403db0e86400f541b` |
| `tiers-quick-session-9d46aca/persona.passages.json` | `c8b8be69a547c93e2c3b7a7895c788a602f4950979364a3acbc2d7da63be4aaf` |
| `tiers-quick-audit-9d46aca-f7cf418/costs.json` | `ecd5e417618c96d7a7131fef9b814406cbdaf5fba48c22f0f8c5ce603554d9f9` |
| `tiers-quick-audit-9d46aca-f7cf418/persona-paired.json` | `0f24131a17562e772e36dc5aaa6316ab14dc729fc65d08cf35b8b945e4884610` |
| `tiers-quick-audit-9d46aca-f7cf418/grades.json` | `a48e5e244768ea715b7bace8b5987c7713b613d726e0091f8557b7fd9776ff62` |
| `tiers-quick-audit-9d46aca-f7cf418/reverse.json` | `fc18b93c4cdeffb30287b6b76779caa377a270d1e0568a029fb625973c19224a` |

七份 `<面板>-grades.json` 同在该审计目录，按面板名索引为字典并用 `product_baseline.fingerprint` 计算的摘要为 `1cf662e3935b242d9d13f4a663d09ea1808146c27a1587014f0912cf1a2e26b0`。

### 整套 Quick 第三轮实测

2026-12-13，14 服务器，运行提交 [e5413ef](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/e5413efb229c066289095b2fbce3495f10d72621)。固定 `2026-W50`、6 个工作进程，使用调整后的默认队列。模型、SDK 配置、预算和同轮任务身份与第二轮相同。**96/96 对共同有效，墙钟 35 分 49 秒。** 有效数只计工作量，不跨指标合分。

| 运行 | 墙钟 | 共同有效 | 复用对照 | 可计请求 | 直接省去的可计请求 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 首轮 42f4f6e | 3,655.053 秒 | 95/96 | 0 | 499 | 0 |
| 第二轮 9d46aca | 2,025.095 秒 | 95/96 | 15 | 465 | 16 |
| 第三轮 e5413ef | 2,149.153 秒 | 96/96 | 75 | 277 | 221 |

相对首轮少 1,505.900 秒（41.2%），相对第二轮多 124.058 秒，超过 30 分钟目标 349.153 秒。57,317 段正文向量全部复用，未重新编码。相对第二轮可计请求少 188 次。本轮按对照原件直接省去 221 次，两者因候选步数、重试和前一轮已有复用而不同。未计入技能整理与旅行底层请求。队列、缓存命中和模型生成量同时变化，不能把墙钟差归因于调度。

**旅行组决定墙钟。** 其余 11 项在 758.237 秒内结算。旅行原生脚本发生变化，完整组对照需要重跑。长上下文 12 步、输出 78,659 tokens、1,183.63 秒，推荐版 11 步、输出 63,079 tokens、922.50 秒。上轮长上下文同为 12 步，输出 44,621 tokens、792.99 秒。保留完整组和全部工具交互。LongMemEval-S 的全文对照按当时的提交指纹重新运行。后续的源码树校验不计入本轮节省。

| 面板 | 历史或序列数 | 推荐版 | 对照 | 面板秒数 | 推荐版召回 p50 / p95（毫秒） |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 14 用户 | 11/15 | 9/15 | 370.87 | 211 / 456 |
| LoCoMo | 7 会话历史 | 13/15 | 12/15 | 758.24 | 285 / 1,347 |
| LongMemEval-S | 15 份历史 | 13/15 | 12/15 | 692.68 | 356 / 1,401 |
| EventQA 完整长度 | 4 份历史 | 7/10 | 9/10 | 79.40 | 969 / 1,403 |
| ReDial，Recall@5 | 1 份历史 | 30% | 10% | 94.87 | 1,884 / 2,172 |
| InfBench，摘要 F1 | 5 份历史 | 3.74% | 13.30% | 174.10 | 631 / 821 |
| FactCon 262K 单跳 | 1 份历史 | 3/5 | 1/5 | 24.91 | 344 / 436 |
| FactCon 262K 多跳 | 1 份历史 | 0/5 | 0/5 | 20.50 | 339 / 432 |
| DBBench | 1 条连续序列 | 4/5 | 4/5 | 112.32 | 104 / 140 |
| 常规 OS | 1 条连续序列 | 4/5 | 4/5 | 165.73 | 51 / 137 |
| ALFWorld | 1 条连续序列 | 2/5 | 1/5 | 250.39 | 129 / 184 |
| 旅行逐人完全通过 | 1 份行程 | 3/6 | 0/6 | 2,149.14 | 86 / 154 |

**解释范围。** 旅行 sPS 为 94.44% 对 77.78%，整组 SR 均为 0。仅一份行程，无法估计跨行程区间。十个对照历史匹配的面板共 74 个跨轮有效配对，原生分数和按组重抽区间保存在 `paired.json`。旅行和 LongMemEval-S 对照不同，只比较成本。Persona 的两题改善以及 InfBench 的一升两降均发生在完全相同的证据交付下。LoCoMo 上轮达到输出上限的一题，本轮第三次回答后判错，交付摘要不变。ALFWorld 比上一轮少完成 1 局。没有足够依据晋升策略或开启 Standard，也不能以开发小样作公开 SOTA 结论。

**原件复核。** 两套 Omni 对话、Persona、五项 MemoryAgentBench 和旅行共复核 81 对的 162 个判分。三个在线前缀共重建 15 次 SDK 注入，全部匹配。三条序列各自首题无历史，其余 12 次注入都出现同轨迹消息倒序。DB 和 OS 各涉及 10 次历史轨迹交付，均完整。ALFWorld 的 10 次中有 6 次完整。该现象只能定位后续固定选材的复序消融范围。不能据此预测任务得分变化。

同日用 `a0f5f71` 在 14 上以 `--evidence-only --rotation 2026-W50 --jobs 2` 重放两套对话 30 问，耗时 57.372 秒，复用 19,110 段，未调用答题或裁判。题单、配置、交付及消息覆盖均与 `a67a373` 一致。当前耗时受同期负载影响。

**复现命令。** 在 14 上先按[运行环境](#在-14-运行)设置 `B`、`V`、`D` 和 `MODEL_ENDPOINT`。日常直接用当前干净检出。以下第一条复现历史运行方式，已有原件时只需从第二个代码块开始复核。实际耗时取决于当前复用索引和模型负载。

```bash
cd "$B/checkouts/evolution-e5413efb22"
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 6 --output "$D/quick"
```

```bash
cd "$B/checkouts/evolution-d7c7868cf8"
R="$B/receipts"
A="$R/tiers-quick-session-9d46aca"
Q="$R/tiers-quick-schedule-e5413ef"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
"$V" benchmarks/screen_costs.py "$A" "$Q" --allow-reorder > "$D/costs.json"
"$V" benchmarks/screen_costs.py "$R/tiers-quick-cold-v1" "$Q" --allow-reorder > "$D/vs-cold.json"
"$V" benchmarks/compare_screens.py "$A" "$Q" --panels persona locomo infbench redial \
  eventqa-full factcon-sh262k factcon-mh262k alfworld db os > "$D/paired.json"
```

在原运行检出复核判分，使用上面的 `Q` 和 `D`。判分 JSON 只写统计与摘要。原生日志单独保留在远程目录。

```bash
cd "$B/checkouts/evolution-e5413efb22"
export PYTHONHASHSEED=0 NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" \
  benchmarks/replay_travel_screen.py --run-dir "$Q" > "$D/travel.json" 2> "$D/travel.log"
"$V" benchmarks/replay_persona.py --run-dir "$Q" --output "$D/persona.json"
for panel in locomo longmemeval-s; do
  PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" benchmarks/replay_screen_grades.py \
    --run-dir "$Q" --panel "$panel" > "$D/$panel.json" 2> "$D/$panel.log"
done
for panel in eventqa-full redial infbench factcon-sh262k factcon-mh262k; do
  PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" "$V" \
    benchmarks/replay_screen_grades.py --run-dir "$Q" --panel "$panel" > "$D/$panel.json" 2> "$D/$panel.log"
done
cd "$B/checkouts/evolution-95bee4abe0"
```

在最后一个检出执行[在线历史复核](#核对在线任务的首轮注入)。以下审计文件存放在 14 的 `$R/tiers-quick-audit-e5413ef-d7c7868`。后两项分别按文件名去掉 `.json` 后作为键、解析后的内容为值，使用 `product_baseline.fingerprint` 计算。

| 原件 | SHA-256 |
| --- | --- |
| `$Q/summary.json` | `55d30518cead499be5415779739f1a8b9806c7d216ed56412f8944febf23f01a` |
| `costs.json` | `60f81aa08ca5b2bdd63324c1c35775956ee1acce4e1e38d35357565f82e292bd` |
| `vs-cold.json` | `96e82c39381ac6ed9436e81a54f51e53e05d79b72eb3c10c80f9fe79088fd626` |
| `paired.json` | `d53a224fc6a6f4b62028238dc347f2e10426ba133dcc0ed671bf3a09f1f4bdf3` |
| `$R/tiers-quick-evidence-a0f5f71/summary.json` | `d4cd842d369e24850f94b9d2e090882d7843172610cc7393436e7dfcd3dfa036` |
| 9 份以面板名命名的判分复核 | `ef4e85bb7a19ef41897a9c1a2ebbf996ee6d32d8f036277a9a03f4141cb9bcef` |
| 3 份 `*-history.json` | `2b0407e6bca467643a4a05af166c998358e4489a12dce5ba29733ae93094b63e` |

### 整套 Quick 第四轮实测

2026-12-13 23:39 至 12-14 00:34，14 服务器运行 [7586686](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7586686dcdc4d3a2a0d190c97f634e4384d1a1d9)，固定 `2026-W50`、六个并发入口和推荐配置。**全部 96 对共同有效，失败 0 对，墙钟 3,313.061 秒。** 独立离线复核约 186 秒，未计入原生运行时间。这里的独立复核只验证已保存的运行，不是独立留出测试。

| 任务 | 分组数 | 推荐版 / 对照 | 胜 / 负 / 平 | 差的 95% 区间，百分点 | 召回 p50 / p95，毫秒 | 面板秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val | 14 | 12/15 对 8/15 | 6 / 2 / 7 | [−7.14, +58.82] | 211 / 490 | 720.74 |
| LoCoMo | 7 | 13/15 对 12/15 | 1 / 0 / 14 | [0, +27.27] | 291 / 538 | 1,262.84 |
| LongMemEval-S | 15 | 12/15 对 12/15 | 0 / 0 / 15 | [0, 0] | 328 / 499 | 782.77 |
| EventQA 完整长度 | 4 | 7/10 对 9/10 | 0 / 2 / 8 | [−40, 0] | 823 / 1,213 | 95.23 |
| FactCon 262K 单跳 | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 454 / 585 | 221.82 |
| FactCon 262K 多跳 | 1 | 0/5 对 0/5 | 0 / 0 / 5 | — | 335 / 546 | 204.95 |
| ReDial，Recall@5 | 1 | 30% 对 10% | 1 / 0 / 4 | — | 1,774 / 2,075 | 183.87 |
| InfBench，摘要 F1 | 5 | 7.58% 对 9.12% | 1 / 3 / 1 | [−5.55, +2.51] | 520 / 731 | 233.76 |
| DBBench | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 75 / 96 | 188.32 |
| 常规 Shell OS | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 72 / 227 | 124.33 |
| ALFWorld | 1 | 2/5 对 1/5 | 1 / 0 / 4 | — | 183 / 461 | 278.08 |
| 旅行逐人完全通过 | 1 | 0/6 对 2/6 | 0 / 2 / 4 | — | 100 / 193 | 3,312.25 |

同环境对照依次为 Persona 官方全历史、LoCoMo 的 cachly 发布上下文、LongMemEval-S 的内部全文检索、五项 MemoryAgentBench 的原生 BM25、三个连续任务的 SkillNudge 与旅行的原生长上下文。区间按完整组重抽，只描述当前开发样本。旅行 sPS 为推荐版 91.67%、长上下文 83.33%，整组 SR 均为 0。单一行程不足以推断泛化。

**耗时和实际节省。** 除旅行外的 11 项在 1,262.848 秒内结算。旅行长上下文和候选各执行 12 步，原生统计分别为 1,934.45 秒与 1,355.00 秒，输入分别为 215,242 和 151,414 token，输出为 78,043 和 74,116 token。保留全部人员及交互，仅长上下文对照就超过 30 分钟。整轮较目标多 1,513.061 秒，仍在首次预估的 30 至 60 分钟内。与第三轮相比墙钟多 1,163.908 秒，与首轮相比少 341.992 秒。同期负载、生成量和对照复用不同，不能将墙钟差当成索引校验开销。

57,317 段正文向量全部复用。DB、常规 OS、ALFWorld 各复用 5 题，分别省去 20、21、89 次可计请求。本轮实际记录 372 次可计请求，另省去 130 次，均不含旅行底层请求和额外技能整理。其余对照因入口或取样器指纹改变重新执行。结算后在原提交用原配置逐项读取对照索引，12 项共 96 条已登记，原件含 252 次可计对照请求及完整旅行计划。这是可复用量，未计作已节省。

**复核和决策。** [c0bebe2](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/c0bebe222c1f15645bb1d1f8208275a5be144248) 在 14 上重放 162 个判分及 15 次在线首轮注入，覆盖全部 12 个面板。与第三轮的任务清单和生效 SDK 配置一致，8 个固定历史面板共 75 问，选材、顺序与实际上下文摘要均相同。两轮对照指纹不同，不能当成同一对照估算跨轮收益。索引修复未改变这些正常输入的交付，单轮对照结果也未呈现跨任务稳定优势。保持推荐版，未启动 Standard、留出验证或复序实验。

**运行和复核。** 按[运行环境](#在-14-运行)设置变量。若仅复查这轮原件，直接执行第二个代码块。开发配置 SHA-256 为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`，汇总原件为 `31b7dfb6dcdd193c0f47454e89bb24116c5cc3df8032c3b049687ef49697e538`，复核报告为 `e3c5980b57c941edac691e42d84ade645cf850d5ceddc05170970efdcacd26eb`。

```bash
cd "$B/checkouts/evolution-7586686dcd"
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 6 --output "$D/quick"
```

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-c0bebe222c"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks PYTHONHASHSEED=0
Q="$B/receipts/quick-index-online-7586686-z9AeHAgl/quick"
D=$(mktemp -d "$B/receipts/report-check-XXXXXXXX")
"$B/venv/bin/python" benchmarks/screen_report.py --run-dir "$Q" --output "$D/report.json"
cmp "$B/receipts/audit-quick-index-c0bebe2-UsSMvzpa/report.json" "$D/report.json"
```

### 整套 Quick 第五轮实测

2026-12-14 01:00 至 01:17，14 服务器运行 [c98b5f1](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/c98b5f18bb259a4dd38d2bf6a362b84e3fb32541)，沿用第四轮的 `2026-W50` 题单、推荐配置与六个并发入口。**墙钟 1,010.253 秒，12 项共 96 对，95 对有效，1 对缺少候选答案。** 另用约 235 秒离线重放原生判分和交付检查。各项对照沿用[第四轮](#整套-quick-第四轮实测)定义。表中分数和差值均限共同有效样本，按完整组有放回重抽 10,000 次，只有一组时不估区间。

| 任务 | 分组数 | 推荐版 / 对照 | 胜 / 负 / 平 | 差的 95% 区间，百分点 | 召回 p50 / p95，毫秒 | 面板秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val | 14 | 12/15 对 8/15 | 6 / 2 / 7 | [−7.14, +58.82] | 137 / 214 | 440.37 |
| LoCoMo | 7 | 12/14 对 12/14 | 1 / 1 / 12 | [−18.18, +28.57] | 267 / 1,235 | 1,010.24 |
| LongMemEval-S | 15 | 13/15 对 13/15 | 1 / 1 / 13 | [−20, +20] | 375 / 1,445 | 751.63 |
| EventQA 完整长度 | 4 | 7/10 对 9/10 | 0 / 2 / 8 | [−40, 0] | 1,045 / 1,287 | 100.60 |
| FactCon 262K 单跳 | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 480 / 623 | 24.48 |
| FactCon 262K 多跳 | 1 | 0/5 对 0/5 | 0 / 0 / 5 | — | 539 / 823 | 23.14 |
| ReDial，Recall@5 | 1 | 30% 对 10% | 1 / 0 / 4 | — | 2,113 / 2,620 | 139.24 |
| InfBench，摘要 F1 | 5 | 2.93% 对 9.12% | 0 / 4 / 1 | [−10.98, −2.15] | 643 / 738 | 207.56 |
| DBBench | 1 | 3/5 对 4/5 | 0 / 1 / 4 | — | 78 / 182 | 188.86 |
| 常规 Shell OS | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 88 / 153 | 70.42 |
| ALFWorld | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 156 / 169 | 228.31 |
| 旅行逐人完全通过 | 1 | 2/6 对 2/6 | 0 / 0 / 6 | — | 128 / 201 | 1,002.13 |

**失败和耗时。** LoCoMo 最慢。推荐版有一题答题尝试 3 次，最后一次达到 8,192 token 输出上限仍无正文，记录 `EmptyLengthLimitError`，未调用裁判。保留失败，不换题、不改预算、不选择性重跑。该题对照已判错。若把缺失的候选判定分别视为错或对，全部 15 问的正确数差只能是 0 或 +1。这是缺失值边界，表中仍用 14 对计算区间。

旅行沿用原生长上下文的整组计划并重新评分，推荐版实际执行 12 步，共 151,706 个输入和 54,597 个输出 token，原生计时 967.69 秒。推荐版 sPS 91.67%，长上下文 83.33%，整组 SR 均为 0。与第四轮相比，整轮墙钟少 2,302.808 秒（69.5%），比 30 分钟目标少 789.747 秒。模型负载、生成量与复用范围都在变，不能把这次节省归因于 [SQLite 查询减少](#版本复核与重复查询)，也不能保证每轮在 30 分钟内完成。

**复用和配对。** 全部 57,317 段正文向量命中缓存。11 项复用第四轮的 81 条对照，实际记录 266 次可计请求，另省去 222 次，两项均不含旅行底层请求和额外技能整理。LongMemEval-S 的全文对照共享 SDK 源码，指纹变化后重跑全部 15 题。它参与本轮同环境比较，未纳入跨轮相同对照的 80 个有效配对。

复核覆盖 161 次原生判分、15 次在线首轮注入和完整旅行组。在 8 个固定历史面板，75 次交付的选材、顺序和正文与第四轮一致，含失败题。相同交付下，LoCoMo 的 14 个跨轮有效配对有 9 个回答变化，推荐版少答对 1 题。InfBench 的 5 个回答全部变化，推荐版摘要 F1 下降 4.65 个百分点。三个在线任务都在第二题出现历史差异。无法将这些波动归因于召回改动。继续使用推荐版，未启动 Standard、复序实验或独立留出。

**复现与核对。** 在 14 的原提交，按[运行环境](#在-14-运行)初始化变量后可重新发起同批次。后续可复用的对照数量会随索引变化。如只需核对本轮原件，跳过在线命令，直接运行第二个代码块。开发配置 SHA-256 为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`。

```bash
cd "$B/checkouts/evolution-c98b5f18bb"
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 6 --output "$D/quick"
```

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-c98b5f18bb"
V="$B/venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false LC_ALL=C
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps:$B/product-e5-deps"
old="$B/receipts/quick-index-online-7586686-z9AeHAgl/quick"
Q="$B/receipts/quick-verified-c98b5f1-LX0VSQbU/quick"
out=$(mktemp -d "$B/receipts/offline-replay-c98b5f1-XXXXXXXX")
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$Q" --output "$out/report.json"
"$V" benchmarks/screen_costs.py "$old" "$Q" > "$out/costs.json"
"$V" benchmarks/compare_screens.py "$old" "$Q" --root "$B" \
  --panels travel persona locomo redial eventqa-full infbench alfworld db os factcon-sh262k factcon-mh262k > "$out/paired.json"
for f in report.json costs.json paired.json; do
  cmp "$out/$f" "$(dirname "$Q")/audit/$f"
done
```

| 原件 | SHA-256 |
| --- | --- |
| `quick/summary.json` | `dadb36cbda5a19731e12055c219804337d55f69b407d6ea1afc20cf7954d2719` |
| `audit/report.json` | `3ab80ebab61b4c7962007d2edc34e0b5079ef5982ae5823226ae9cf70ce5b9f9` |
| `audit/costs.json` | `674d27df9ffedf7bad665cab9e32d898855750e4c99d190b7a62c34a3a0180a8` |
| `audit/paired.json` | `5092568353e7fb33980dc0bfa7d9f41c8d48e23f44a3b561792446d2219a559a` |

### 整套 Quick 第六轮实测

2026-12-14 01:33 至 01:54，14 服务器在 [3b39a14](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/3b39a14d254004227ecb7c58ab070b326d1f92b6) 重跑推荐版。与[第五轮](#整套-quick-第五轮实测)同一批次、模型、预算、并发数和配置指纹。**12 项全部结算，95/96 对有效，用时 1,235 秒。** 这些题只用于开发回归。[多规则注入](../docs/guides/views.md#多条规则如何一起交付)的并发撤回行为由 SDK 测试直接验证。Quick 复测共用的读取与召回路径，不能验证业务规则的配置是否正确。

| 任务 | 分组数 | 推荐版 / 对照 | 胜 / 负 / 平 | 差的 95% 区间，百分点 | 召回 p50 / p95，毫秒 | 面板秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val | 14 | 12/15 对 8/15 | 6 / 2 / 7 | [−7.14, +58.82] | 147 / 224 | 484.08 |
| LoCoMo | 7 | 13/14 对 12/14 | 1 / 0 / 13 | [0, +30.00] | 241 / 359 | 1,234.99 |
| LongMemEval-S | 15 | 13/15 对 13/15 | 1 / 1 / 13 | [−20.00, +20.00] | 359 / 1,117 | 1,099.62 |
| EventQA 完整长度 | 4 | 7/10 对 9/10 | 0 / 2 / 8 | [−40.00, 0] | 990 / 1,694 | 260.77 |
| FactCon 262K 单跳 | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 326 / 360 | 28.09 |
| FactCon 262K 多跳 | 1 | 0/5 对 0/5 | 0 / 0 / 5 | — | 334 / 367 | 20.84 |
| ReDial，Recall@5 | 1 | 30.00% 对 10.00% | 1 / 0 / 4 | — | 2,147 / 3,159 | 165.72 |
| InfBench，摘要 F1 | 5 | 5.85% 对 9.12% | 1 / 2 / 2 | [−10.52, +2.65] | 658 / 745 | 521.55 |
| DBBench | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 75 / 157 | 206.47 |
| 常规 Shell OS | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 65 / 80 | 67.28 |
| ALFWorld | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 155 / 321 | 137.60 |
| 旅行逐人完全通过 | 1 | 1/6 对 2/6 | 0 / 1 / 5 | — | 107 / 177 | 1,128.41 |

**时间花在哪里。** 比 30 分钟目标少 565 秒，比第四轮少 2,078.061 秒，比第五轮多 224.747 秒。11 项直接复用第五轮的 81 条对照。LongMemEval-S 的全文对照因 SDK 摘要变化重新运行 15 题。共复用 57,317 段正文向量，实际记录 270 次可计请求，另外省去 222 次，均不含旅行底层调用及额外技能整理。复用量与第五轮相同，墙钟仍有所波动。

- LoCoMo 最慢。推荐版 14 个已判分回答的答题和判分合计 776.01 秒，中位数 25.97 秒，最长 326.99 秒。另 1 题与第五轮失败题相同，3 次回答尝试后仍以 `EmptyLengthLimitError` 结束，未调用裁判。失败题没有独立的答题时间记录，整轮计时包含所有尝试。该题的对照已判错。按 14 对计分。保留原题、原预算和失败记录。若补全未知判分，15 问正确数净差的可能范围为 +1 到 +2。
- 旅行的长上下文计划完整复用并重新评分，推荐版执行 12 步，153,076 个输入和 66,061 个输出 token，原生计时 1,107.68 秒。两侧 sPS 均为 83.33%，整组 SR 均为 0。
- LongMemEval-S 两侧均有 1 题发生重试。推荐版答题和判分合计 511.07 秒，全文对照 522.80 秒。各面板并行执行，墙钟以最后一个完成时间为准。

**对照与决策。** 同一对照下可跨轮比较的 11 项共有 80 对共同有效。8 个固定历史面板与上轮逐条核对，75 次交付均保持选材、顺序和正文一致，含失败题与 LongMemEval-S。LoCoMo 的 14 个有效配对中有 8 个回答变化，推荐版多答对 1 题。InfBench 的 5 个回答全变，摘要 F1 比上轮高 2.92 个百分点。在线 DB、OS 和 ALFWorld 首次注入都相同，第二题起的历史出现差异。上述分差不足以证明召回改善。没有启动 Standard 或开启新留出，推荐策略保持冻结。

**运行与复核。** 在线运行前按[在 14 运行](#在-14-运行)准备独立输出目录和模型入口。离线 Quick 使用完整对话历史，30 问用时 48.958 秒，19,110 段正文向量复用，0 次生成和判分请求。LoCoMo 完整交付 20/22 条标注消息，LongMemEval-S 为 32/33 条，逐题交付摘要与第五轮对应的离线批次一致。

```bash
cd "$B/checkouts/evolution-3b39a14d25"
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 2 --evidence-only --output "$D/offline"
"$V" benchmarks/evaluate.py --rotation 2026-W50 --jobs 6 --output "$D/quick"
```

只核对原件时，直接用下方命令，无需模型令牌。离线复核另用约 188 秒，重放 161 次判分、15 次在线首轮注入和完整旅行组。对照变化的 LongMemEval-S 只在单轮报告中计分。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-3b39a14d25"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks PYTHONHASHSEED=0
V="$B/venv/bin/python"
prev="$B/receipts/quick-verified-c98b5f1-LX0VSQbU/quick"
Q="$B/receipts/quick-grouped-3b39a14-ed3j403O/quick"
D=$(mktemp -d "$B/receipts/recheck-3b39a14-XXXXXXXX")
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$Q" --output "$D/report.json"
"$V" benchmarks/screen_costs.py "$prev" "$Q" > "$D/costs.json"
"$V" benchmarks/compare_screens.py "$prev" "$Q" --root "$B" \
  --panels travel persona locomo redial eventqa-full infbench alfworld db os factcon-sh262k factcon-mh262k > "$D/paired.json"
for f in report.json costs.json paired.json; do
  cmp "$D/$f" "$(dirname "$Q")/audit/$f"
done
```

| 原件 | SHA-256 |
| --- | --- |
| `quick/summary.json` | `2e87cb05aa65e5c59001f193888ed53de9fbc73d7d3826d888098418968ddcea` |
| `audit/report.json` | `d9c581bd4ceec2390260f164212fe5aa4b4b597c05fddb8e9bce6a52f3cdf184` |
| `audit/costs.json` | `5a4d808b0008d77738935eb9fa744c90e0f466f7c7fca0113dd1a3e32e8c44e3` |
| `audit/paired.json` | `923d3c2bf29dd9b7b39ff1b509bfcb517e6fe30d7d8b5eeb5a854ea6db20038e` |
| `$B/receipts/quick-injection-3b39a14-aoWZMza1/evidence/summary.json` | `55f0c068e48a381f085cde5854e5fad01864e6b6bf9f634f906a1fb4e1e23a98` |

### 整套 Quick 第七轮实测

2026-12-14 03:02 至 04:54，14 服务器在 [9d7bf8b](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/9d7bf8b206829ef7255932c6fa77fb649d16e1cb) 上运行 12 个面板，6 个并发入口。按服务器本地周次显式指定 `2026-W51`，新一轮题单不与 W50 逐题作差。线上 **97/97 对有效**，0 对失败，0 条对照复用。独立离线复核另用约 230 秒，重放 164 次判分、15 次在线首轮注入和 7 次旅行记忆交付。没有新增留出。分母合计只反映工作量。

| 任务 | 分组数 | 推荐版 / 对照 | 胜 / 负 / 平 | 差的 95% 区间，百分点 | 召回 p50 / p95，毫秒 | 面板秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val | 14 | 4/15 对 4/15 | 2 / 2 / 11 | [−25.00, +28.57] | 160 / 342 | 1,524.69 |
| LoCoMo | 7 | 12/15 对 12/15 | 0 / 0 / 15 | [0, 0] | 238 / 490 | 1,924.27 |
| LongMemEval-S | 15 | 14/15 对 13/15 | 1 / 0 / 14 | [0, +20.00] | 489 / 806 | 760.77 |
| EventQA 完整长度 | 5 | 9/10 对 9/10 | 0 / 0 / 10 | [0, 0] | 1,309 / 2,037 | 606.91 |
| FactCon 262K 单跳 | 1 | 2/5 对 2/5 | 2 / 2 / 1 | — | 489 / 667 | 32.09 |
| FactCon 262K 多跳 | 1 | 0/5 对 0/5 | 0 / 0 / 5 | — | 424 / 514 | 28.62 |
| ReDial，Recall@5 | 1 | 0.00% 对 0.00% | 0 / 0 / 5 | — | 2,555 / 3,196 | 162.24 |
| InfBench，摘要 F1 | 5 | 6.94% 对 11.20% | 2 / 3 / 0 | [−13.64, +5.68] | 582 / 765 | 1,223.18 |
| DBBench | 1 | 3/5 对 4/5 | 0 / 1 / 4 | — | 63 / 123 | 402.09 |
| 常规 Shell OS | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 115 / 227 | 134.01 |
| ALFWorld | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 293 / 372 | 577.58 |
| 旅行逐人完全通过 | 1 | 0/7 对 0/7 | 0 / 0 / 7 | — | 297 / 353 | 6,740.08 |

**耗时与限制。** 全轮墙钟 6,741.300 秒，比 30 分钟目标多 4,941.300 秒。除旅行外，11 个面板在 1,924.322 秒内结束。LoCoMo 推荐版与对照的回答和判分共用 1,872.48 秒。11 项可计请求分别为推荐版 234 次、对照 250 次。此次实测少跑的对照请求为零。旅行的 HTTP 重试和在线技能整理不在此计数内。开发正文向量命中 50,143 段，新编码 10,219 段。

旅行保持整组 7 位旅行者的历史，先跑长上下文，再跑推荐版。两侧原生 SR 和 PS 均为 0，推荐版 sPS 77.28%，对照 57.14%。只有一份起始行程。即使可以省掉本次长上下文的全部工作，推荐版单侧也已超过目标。没有缩短任务、降低预算或移除该组。

| 旅行方法 | 原生步骤 | 输入 token | 输出 token | 原生秒数 |
| --- | ---: | ---: | ---: | ---: |
| 长上下文 | 13 | 524,680 | 160,695 | 3,582.52 |
| 推荐版 | 17 | 201,815 | 217,735 | 3,126.58 |

**离线证据。** 在线前另用 1,397.793 秒，新增 8,994 段正文向量，复用 10,168 段，无模型请求。LoCoMo 的 15 题有 14 题至少命中一条标注、12 题全中，完整交付 14/16 条消息。LongMemEval-S 的 15 题均命中全部标注会话，完整交付 27/29 条消息。两项的题单、选材、顺序、区间和正文摘要均与在线一致。

**复用检查。** 针对本轮 8 项固定历史的真实自动索引，在 14 上用 `71d8104` 走原生入口，在模型调用前停止。原批 75 条全部匹配，对应 121 次历史请求。同周 Standard 的 250 题中 75 题重合，30 条同时满足先行侧及协议，涉及 49 次请求。模拟 W52 的 Quick 有 11 题重合，6 条匹配，涉及 10 次请求。这些结果只衡量可复用量。与 W50 的[临时索引检查](#固定历史的逐题复用)分开记录。

**失败与决策。** 首次在线派发误将凭据读取表达式作为输入，服务返回 401。确认没有有效对照后停止该次派发，保留原始错误，单独做了一次不含业务内容的认证检查。恢复轮使用原版本、同一题单、原模型和预算，另建目录，强制重算两侧。表中不计前次失败耗时或认证检查。后续[启动与零有效对处理](#启动和判分失败)单独验证，没有替换运行中的代码。此次动态归属修正由 SDK 测试验证，面板没有验证真实外部来源的授权语义。没有跨场景稳定收益，不启动 Standard、复序实验或新留出。

**按原协议运行。** 在 14 的运行检出中按[环境准备](#在-14-运行)设置变量，使用新的 `D`。日常运行省略 `--fresh-controls`。

```bash
cd "$B/checkouts/evolution-9d7bf8b206"
"$V" benchmarks/evaluate.py --evidence-only --rotation 2026-W51 --jobs 2 --output "$D/offline"
"$V" benchmarks/evaluate.py --rotation 2026-W51 --jobs 6 --fresh-controls --output "$D/quick"
```

**只复核原件。** 不发模型请求。首次派发及成功的离线检查在 `$B/receipts/quick-provenance-9d7bf8b-FIrCDZJZ`，恢复后的在线原件在下方 `R`。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-9d7bf8b206"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks PYTHONHASHSEED=0
V="$B/venv/bin/python"
R="$B/receipts/quick-provenance-9d7bf8b-7heHuFcq"
D=$(mktemp -d "$B/receipts/recheck-9d7bf8b-XXXXXXXX")
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$R/quick" --output "$D/report.json"
cmp "$D/report.json" "$R/report.json"
sha256sum "$R/quick/summary.json" "$D/report.json"
```

| 原件 | SHA-256 |
| --- | --- |
| 首次目录 `offline/summary.json` | `9ab14f58abbb495bf698c859a6cd8e11a5c11097709027e23bc789084a03a9cd` |
| 恢复目录 `quick/summary.json` | `5f6cced3270d26c4d157f2f833e6393fe9d327880da7a76a1f3333f11621afb5` |
| 恢复目录 `report.json` | `efb0661b77f34e7f5dd8f6757538e013619106a203780f55755befa781357c77` |

### 整套 Quick 第八轮实测

2026-12-14 05:37 至 07:35，14 服务器在 [ef3a613](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/ef3a613532c478b2fa7830afc603b7553a0c1147) 运行推荐版。沿用第七轮的 `2026-W51`、题目、完整输入、模型、预算和 6 个并发入口，使用自动复用。**12 项共尝试 97 对，96 对共同有效。** LoCoMo 有 1 次回答在 3 次尝试后超时，已交付 160 条、27,585 字符。保留失败，按实际共同分母统计。初次连通性预检 90 秒超时，未派发题目。仅将预检等待改为 180 秒，正式答题设置不变。预检耗时另计。

| 任务 | 分组数 | 推荐版 / 对照 | 胜 / 负 / 平 | 差的 95% 区间，百分点 | 召回 p50 / p95，毫秒 | 面板秒数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val | 14 | 3/15 对 4/15 | 1 / 2 / 12 | [−26.67, +14.29] | 146 / 216 | 361.98 |
| LoCoMo | 7 | 11/14 对 12/14 | 0 / 1 / 13 | [−20.00, 0] | 203 / 270 | 1,188.58 |
| LongMemEval-S | 15 | 15/15 对 13/15 | 2 / 0 / 13 | [0, +33.33] | 258 / 372 | 610.44 |
| EventQA 完整长度 | 5 | 9/10 对 9/10 | 0 / 0 / 10 | [0, 0] | 863 / 1,121 | 67.31 |
| FactCon 262K 单跳 | 1 | 2/5 对 2/5 | 2 / 2 / 1 | — | 405 / 425 | 23.22 |
| FactCon 262K 多跳 | 1 | 0/5 对 0/5 | 0 / 0 / 5 | — | 428 / 494 | 200.31 |
| ReDial，Recall@5 | 1 | 0.00% 对 0.00% | 0 / 0 / 5 | — | 1,754 / 1,834 | 80.83 |
| InfBench，摘要 F1 | 5 | 9.80% 对 11.20% | 1 / 4 / 0 | [−11.64, +9.27] | 303 / 684 | 130.64 |
| DBBench | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 72 / 90 | 93.41 |
| 常规 Shell OS | 1 | 4/5 对 4/5 | 0 / 0 / 5 | — | 86 / 202 | 159.07 |
| ALFWorld | 1 | 3/5 对 1/5 | 2 / 0 / 3 | — | 160 / 208 | 190.52 |
| 旅行逐人完全通过 | 1 | 0/7 对 4/7 | 0 / 4 / 3 | — | 179 / 194 | 7,062.00 |

**复用和墙钟。** 11 项可计请求从 484 次降到 270 次，实际少 214 次。10 项复用了第七轮的 75 条对照，对应 220 次历史请求。本轮推荐版 240 次，比前轮多 6 次。剩余 30 次对照请求来自 LongMemEval-S，全文对照的 SDK 源码指纹发生变化。旅行原生运行器指纹改变，两侧重新执行。旅行请求重试、技能整理不在上述数字内。推荐版开发正文向量复用 60,362 段，新编码 0 段。

| 计时范围 | 第七轮，秒 | 第八轮，秒 | 本轮少用，秒 |
| --- | ---: | ---: | ---: |
| 离线对话证据诊断 | 1,397.793 | 63.651 | 1,334.142 |
| 在线至旅行以外 11 项结束 | 1,924.322 | 1,188.607 | 735.715 |
| 旅行面板 | 6,740.084 | 7,062.003 | −321.919 |
| 整轮在线墙钟 | 6,741.300 | 7,062.750 | −321.450 |

旅行保留同一组的 7 位旅行者。推荐版 14 步、输入 189,165 token、输出 273,437 token、4,077.87 秒。长上下文 15 步、输入 716,202 token、输出 176,823 token、2,956.23 秒。SR 均为 0，SPS 为 42.86% 对 85.71%。两轮推荐版仅第一人的历史相同，首次交付相同。哪怕省去本次对照全部耗时，推荐版单侧仍超过 30 分钟。保留完整组和原生预算。

**可比范围。** 8 项固定历史共 75 次候选交付，跨轮逐题核对选材、顺序和正文摘要全部相同。两轮中对照历史也相同的 10 项有 74 对共同有效。PersonaMem-v2 和 LoCoMo 各少答对一题，InfBench 3 题提高、1 题降低。三项在线任务都是第一题注入相同，第二题起历史分叉。DB 多通过一题。LongMemEval-S 和旅行没有共用原对照历史，排除在严格配对比较外。实际耗时可以按同批负载核对，分数波动不能用来宣称召回改善。此次目录和来源限制修复另有 SDK 验证。未启动 Standard、复序消融或新留出。

**离线复核。** 先行的 30 问证据诊断命中 19,162 段正文向量，未新增编码或调用模型。LoCoMo 全部标注命中 12/15 题，完整交付 14/16 条标注消息。LongMemEval-S 命中 15/15 题，完整交付 27/29 条。与本轮在线交付一致。在线结束后另用约 159 秒复核 163 次判分、15 次首轮注入和 7 次旅行交付。

**运行同一批次。** 在 14 上按[环境准备](#在-14-运行)设置变量和新的 `D`。复用量由运行时可用的已验对照决定。只复查这份归档时直接使用下一段命令。

```bash
cd "$B/checkouts/evolution-ef3a613532"
"$V" benchmarks/evaluate.py --evidence-only --rotation 2026-W51 --jobs 2 --output "$D/offline"
"$V" benchmarks/evaluate.py --rotation 2026-W51 --jobs 6 --output "$D/quick"
```

**只读原件复算。** 两轮都用当时的协议。使用第八轮的干净检出，新版回执结算规则见[复用后的结算](#复用后的结算)。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-ef3a613532"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks PYTHONHASHSEED=0
V="$B/venv/bin/python"
P="$B/receipts/quick-provenance-9d7bf8b-7heHuFcq/quick"
R="$B/receipts/quick-visibility-ef3a613-8pd0ltHU"
D=$(mktemp -d "$B/receipts/verify-ef3a613-XXXXXXXX")
"$V" benchmarks/screen_report.py --root "$B" --run-dir "$R/quick" --output "$D/report.json"
cmp "$D/report.json" "$R/report.json"
"$V" benchmarks/screen_costs.py "$P" "$R/quick" > "$D/costs.json"
"$V" benchmarks/compare_screens.py "$P" "$R/quick" --panels persona locomo redial eventqa-full \
  infbench alfworld db os factcon-sh262k factcon-mh262k > "$D/paired.json"
sha256sum "$R/"{offline,quick}/summary.json "$D/"*.json
```

| 原件，前三项位于 `R`，后两项在 `receipts/quick-costs-ef3a613-CDpRRgx8` | SHA-256 |
| --- | --- |
| `offline/summary.json` | `1fb16dbc5c605069de4a99f9d68ede19215c2dd85a1789a320259e3a4f56a72e` |
| `quick/summary.json` | `6e8004c75db5f7f7c519ddaeb4315769a7428c7c519f59fd0bd5cbf598973f7f` |
| `report.json` | `7d1617334700c1a4433c7a694b7163837bbe96b63b731c730065330e9f77db33` |
| `costs.json` | `fdedca95ada7cca33511c811aef37c4a3ce6a2c483dba12b1bf557c6c7509ca9` |
| `paired.json` | `7a229a8302538ef33ceb89698d1c05b819186e5d0b5a2825e8161d202486a4d0` |

### 连续任务跨周复用实测

2026-12-13 在 14 上用 [59df86f](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/59df86f3b224efbbcac3d5905b91cb0a8a5dfd83) 连续执行两次 Quick 在线子集。第一次强制重算对照，第二次把轮换参数从 `2026-W50` 改为 `2026-W51`，模拟周次切换。两次都使用三个并发进程。每项各取同一条开发序列的前 5 题。每轮仅有 3 条序列，共 15 对有效，0 对失败。没有开新留出。

| 面板 | 重算耗时（秒） | 复用耗时（秒） | 原生对照请求，重算 → 复用 | 推荐版请求，重算 → 复用 |
| --- | ---: | ---: | ---: | ---: |
| DBBench | 301.053 | 103.159 | 20 → 0 | 20 → 20 |
| 常规 Shell OS | 122.132 | 81.362 | 21 → 0 | 17 → 18 |
| ALFWorld | 339.053 | 123.726 | 89 → 0 | 73 → 74 |
| 并行墙钟与总请求 | **339.058** | **123.735** | **130 → 0** | **110 → 112** |

**墙钟缩短 215.323 秒，约 63.5%。** 对照的 15 份原生结果和完整轨迹逐条一致，直接省去 130 次可计请求。推荐版每轮都从空状态重新交互，多用了 2 次请求，因此合计从 240 次减至 112 次。未计入对照维护技能的额外调用。两轮均由 ALFWorld 决定墙钟，服务器负载和实际动作数也会改变耗时。该比例不能外推到整套 Quick、Standard 或 Full。

两个批次分别按[在线历史复核](#核对在线任务的首轮注入)执行，30 次推荐版注入均与 SDK 重放一致。运行 [41f8616](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/41f8616fafaa1f0db82795b1204d44401dd5b6a8) 的成本比较器，替换对照原件摘要或原始批次后重新计算临时回执摘要，均被拒绝。第二轮与第三轮 Quick 的同批次成本报告可逐字节复现。这里没有比较跨批次质量。

同期另跑一次离线 Quick，LoCoMo 的 15 问中 14 问命中至少一条标注消息，12 问命中全部标注消息。LongMemEval-S 的 15 问全部覆盖标注会话。两项并行 67.088 秒，复用 19,110 段正文向量，新增编码、答题和判分调用均为零。与 `a0f5f71` 同批次的题单、交付摘要和命中数一致。

**复现。** 按[在 14 运行](#在-14-运行)设置 `B`、`V`、`PYTHONPATH` 和 `MODEL_ENDPOINT`，先进入运行提交，再进入复核提交。两轮之间不运行其他同配置的在线任务，以便后一次直接引用第一份原件。已有原件时只做最后一步。

```bash
D=$(mktemp -d "$B/receipts/quick-prefix-XXXXXXXX")
cd "$B/checkouts/evolution-59df86f3b2"
"$V" benchmarks/evaluate.py --jobs 3 --panels db os alfworld \
  --rotation 2026-W50 --fresh-controls --output "$D/fresh"
"$V" benchmarks/evaluate.py --jobs 3 --panels db os alfworld \
  --rotation 2026-W51 --output "$D/warm"
cd "$B/checkouts/evolution-41f8616faf"
PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps" \
  "$V" benchmarks/screen_costs.py "$D/fresh" "$D/warm" > "$D/costs.json"
```

14 上的原件目录为 `$B/receipts/quick-prefix-59df86f-93CwHZBV`。两个审计目录分别将三份 `*-history.json` 的完整文件名映射到解析后的内容，再用 `product_baseline.fingerprint` 计算摘要。

| 原件 | SHA-256 |
| --- | --- |
| `fresh/summary.json` | `70f0b07d20e9a208ac46647ec5c6f87ca58ed595a7ca15c9d2fe2366efe7ffef` |
| `warm/summary.json` | `6b3c573f280275265a60c1ac8f9db4a1044958a26d0b0d3b2e574d82214e79f4` |
| `costs.json` | `9032c63a55cb2fb9a72af874c87bdbcd9993e313689948c3d011778b2ef7dccb` |
| `fresh-audit` | `fb71a8f21b3868a0bd9a821bafc3ae3a9dd304bc5facffa70d9f24210d329c7c` |
| `warm-audit` | `ce98e3c87b79dc7a665a6288dc4452c6c3a84167151d0d9f47f1bd3ed2b09fa3` |
| `evidence/summary.json` | `d4ebaf4cc8e88e059125ef4c1ccbf80bcfa095a61294ab61469b3b3cfa35ca93` |
