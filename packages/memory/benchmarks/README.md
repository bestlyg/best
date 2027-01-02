# 评估与复现

## 运行一次并查看结果

在仓库根目录设置 `MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY`，或在启动时按提示输入。首次在本机准备数据可加 `--source USER@HOST` 指向已有评估资产的服务器。

```bash
uv run --no-project scripts/eval.py
```

## 分级运行与样本复核

单项运行选 `--stage`，直接指定原生档位选 `--tier`。两者互斥。未指定时保持日常入口的默认行为。开发阶段都不会自动进入最终留出。

| 目的 | 参数 | 实际范围 | 能回答的问题 |
| --- | --- | --- | --- |
| 日常检查 | `--stage daily` 或 `--tier l2-3` | 通常 5 题或显式 3 题 | 接入、装配和回归是否正常 |
| 候选筛选 | `--stage candidate` | 常规 20 题 | 是否值得扩大验证 |
| 预设发布前验证 | `--stage release` | 完整开发池，原生 Persona 与 MemOS 配对单独取 100 题 | 同一套冻结装配在四个框架中的实际表现 |
| 最终验收 | 单独的 `--tier full` | 各项完整官方协议和独立留出 | 官方范围内能否复现，需通过原生审计 |

Travel 日常抽 1 组、候选抽 4 组、开发池 20 组，保留组内全部任务。ALFWorld 保持连续交互顺序。没有相应原生档位的面板单独列缺口。相同开发题可能在不同阶段重复出现，不能相加。3/3 表示本批 3 项均已处理，正确率与有效数另看。

```bash
uv run --no-project scripts/eval.py --stage daily --panels persona
uv run --no-project scripts/eval.py --stage candidate --panels persona
```

在 24 的干净冻结检出中运行下例。先按下文准备共享服务、冻结清单、生成限流目录和原生 agentmemory 运行时。批次根目录 `RUN` 内保留同一个 `frozen.json`，每个面板写入各自的新子目录。多轮重跑分目录，保留中断记录。

```bash
uv run --no-project scripts/eval.py --stage release --panels factcon-sh32k \
  --root "$B" --output "$RUN/factcon-sh32k" --candidate-preset qwen38-27b \
  --candidate-freeze "$RUN/frozen.json" --generation-gate "$GATE" \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --factcon-agentmemory-runtime "$AGENTMEMORY_RUNTIME"

PYTHONPATH=src:benchmarks "$B/venv/bin/python" -B benchmarks/preset_coverage.py "$RUN"
```

若执行中断并已整批重跑，给覆盖检查追加 `--retry "$RUN/retry-01"`。仅接受首轮明确失败、原题单轮次和冻结配置未变的面板，不会挑两轮中分数更高的一轮。

FactCon 共享向量链路两侧采用相同的传输规则。连接断开、超时等传输异常仅原样重发一次，记录首次错误、请求摘要和尝试次数。错误状态码、模型不符和维度不符直接失败。重试不增加样本量。更换评估代码后单独冻结批次，保留旧失败回执。

LoCoMo 与 LongMemEval-S 的开发上下文归档可用 `--candidate-json-retry-max-tokens 4096`。候选宿主仍以 2,048 token 首发，结构化响应触及上限且返回空正文或不完整 JSON 时，用原请求模板提高一次输出上限。`freeze_advanced.py` 与在线运行使用同一参数，配置摘要随重试上限变化。原生对照的作答和判分沿用各自的原始设置。

## 评估协议测试

评估协议和展示层的回归在 `benchmarks/` 内，前缀同上：`uv run --no-project python -m pytest benchmarks`。`benchmarks/conftest.py` 把同目录、`packages/memory`、`packages/memory/python/src` 和 BestVFS 源码加入 `sys.path`，因此在主仓任意工作目录都能解析 `examples.evaluation_candidate` 与同目录模块。缺第三方依赖时用 `uv run --with requests --with pyyaml --with tiktoken --with rank_bm25 --with 'httpx[socks]' --with onnxruntime` 追加，不改锁文件。

从主仓根目录可运行下面的离线协议回归，不改锁文件、不调用模型。macOS 上使用真实临时目录，避免快照路径经过 `/var` 的符号链接；`NO_PROXY` 和 `no_proxy` 只对此测试进程生效，避免继承宿主代理设置。Linux 可省略 `TMPDIR`。

```bash
NO_PROXY='*' no_proxy='*' TMPDIR=/private/tmp uv run --locked \
  --with requests --with pyyaml --with tiktoken --with rank_bm25 \
  --with onnxruntime --with tokenizers \
  python -m pytest -q $(git ls-files 'packages/memory/benchmarks/test_*.py')
```

配对时 ALFWorld 指定 `--alfworld-baseline skill_nudge_stream_icl`，Travel 指定隔离的 `--travel-hy-memory-url`。Persona 使用 `--memos-worker-pool`，不要再指定数量。LoCoMo 先用 `--archive-for-native-answers`，再用下文的 `answer_dialogue_memos.py` 进行原生配对。基础线、公开归档和未审核的原生结果单列。

MemoryAgentBench 的原生 MemOS OSS 配对使用原始本地归档复判时，逐字核对对照臂实际作答请求和官方模板。复判输出的 `verified_memos_answer_requests` 记录已校验的 MemOS OSS 请求数。未归档的历史回执仍按原生检索和答题交换摘要复算。

覆盖检查只读公开开发汇总与冻结信息。按单项、单批共同有效样本计算 100 对的缺口。每个框架至少一项达量才计入框架覆盖数，仍须逐项复核主对照、独立历史、分数和退化。MemOS 专用回执另看原生报告。即使四个框架的样本量均满足，也不能据此声称通过最终验收。

## 核对本轮预设

新在线主候选统一使用 `preset="qwen38-27b"`。也可显式指定 `--candidate-preset qwen38-27b@1.0.0`。首版沿用在线 Advanced。评估入口从已提交代码加载，并隔离宿主的 `BEST_MEMORY_CONFIG`。终端、中文报告和回执中的 `candidate.preset`、`candidate.preset_version` 反映预设身份。复核时还要比对 `preset_sdk_sha256` 与实际装配的 `settings_sha256`，以及 Git 提交、网关、辅助模型和题单。

本机默认使用 E5 和预算排序。支持共享辅助模型的面板加 `--auxiliary-config`，使用相同预设注入共享向量和交叉重排。Persona 与 MemOS 的原生配对走专用 worker，普通 Persona 和 Search 使用本地向量。辅助模型不一致时分开报告。生成模型标识必须为 `qwen38_27b_junlian_tp4`。

离线证据诊断、指定的历史对照、续跑与独立消融保留各自协议。正式 Full 的自定义候选仍须满足公开对话配对或已冻结 Shopping 等原生协议条件。未支持该装配的 Full 组合会拒绝启动。旧批次按原提交复核，不能沿用旧冻结清单给新预设计分。

这个简化入口默认从 PersonaMem-v2 验证集抽取 5 题。它只运行当前已提交的版本。终端会显示题集、评估框架、模型、对照、实际召回配置及所在目录。原生任务有进度计数时显示题数，长时间没有新计数时显示运行状态。使用 `--remote USER@HOST` 时，入口从本机发送 HEAD 的 Git bundle，远端核对提交后执行。模型密钥经单独 SSH 会话的标准输入传给评估器。远端使用已有的评估依赖和数据，无需登录 GitLab。

长批次可加 `--detach`。评估主机需要 `tmux` 和 `timeout`。提交后 SSH 退出，评估仍在该回执目录的独立会话中执行。启动命令会打印报告目录、`launcher.log` 和 `launcher.exit` 的绝对路径。实时进度可查启动日志及 `launcher.session` 中的 tmux 会话标识。启动器写入退出码，实际完成数与异常项见 `run/report.md`。在线密钥通过一次性私有管道交给评估器，启动后删除管道。

远端资产默认取自 `~/best-memory-eval`。若某个面板的依赖和数据已在独立目录验收，可通过 `--remote USER@HOST --root /absolute/asset-root` 指定同一个远端资产根用于预检及运行。提交、运行和密钥仍沿用统一入口，远端报告继续写到 `~/best-memory-eval/receipts/manual-*/run/`。

每个任务启动时，终端的「调用链」按本轮调度命令和配置列出入口脚本、评估适配器和 BestMemory 构造方法。直接运行 `benchmarks/evaluate.py` 时从该文件开始。中文报告同名小节可点击文件名，查看 GitLab 上对应提交的源码。未推送的版本可以按相对路径在本地打开。调用链用来定位代码，任务实际完成情况见运行结果。

本地运行后直接打开 **`results/latest/report.md`**。先看有效配对、两组差值和本轮实际调用数。复用对照时，耗时不代表两组从头运行。报告里的相对链接可以打开 `summary.json`、各任务的原始 JSON 和日志。开发抽样仅用于迭代，正式复核仍按下文的独立验证流程执行。

| 位置 | 内容 |
| --- | --- |
| 仓库内 `results/日期-时间.微秒-提交号/` | 每轮独立保存的报告、原始记录和日志。Git 忽略整个 `results/` |
| 仓库内 `results/latest/` | 指向最近写出报告的默认本地运行。部分任务失败时也可以查看报告。预检、未生成报告的中断和显式 `--output` 不切换该链接 |
| `~/best-memory-eval/` | 跨工作区复用的 Python 环境、向量模型、数据集和官方框架。可以用 `--root` 指定其他资源目录 |
| `~/best-memory-eval/cache/` | 正文向量缓存和已验证对照的索引。对照复用需要保留索引指向的原始结果 |
| 远端 `~/best-memory-eval/receipts/manual-*/run/` | `--remote` 运行的报告和原始记录，不改本地 `latest` |
| 远端 `~/best-memory-eval/receipts/manual-*/launcher.log`、`launcher.exit` | `--detach` 的启动输出和退出码 |

在准备了 MemoryArena 环境的机器上，本地涉及 travel、math 或 search 的批次通过项目目录链接到资源目录的 `receipts/`，以便原生审计跨工作区追溯历史题组。指定 `--output` 时请使用新目录。需要固定引用某一轮时，请使用带时间和提交号的目录。

### 复核 PersonaMem-v2 本地归档

在评估依赖已就绪的主机上，从仓库根目录执行下列命令。把 `B` 和 `RUN` 设为本轮实际使用的资产目录及输出目录，确保输出文件名尚未使用。

```bash
PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/arena-deps:$B/product-e5-deps" \
  "$B/venv/bin/python" -P benchmarks/replay_persona.py --root "$B" \
  --run-dir "$RUN" --verify-archive --output "$RUN/verification.json"
```

复核使用官方题库、选项和评分函数。从 SQLite 与正文副本回读证据版本和区间，核对向量索引的历史隔离，重新构造候选和长上下文对照请求，并从归档模型回复重新提取答案。报告记录已核对的模型输入、证据、向量分块及有效配对数。整个过程无需模型调用。

留存策略限制了可复核范围。仅可在当次请求使用的来源进入召回候选后，逐题归档保留阶段计数和耗时，省略各通道引用、融合和逐条组装明细。临时证据若没有交付，获准留存的最终上下文仍可复核。临时证据进入最终上下文时，逐题文件只记录留存受限的状态。跨任务组装回放将候选明细受限的题单列为不可用。[来源留存契约](../docs/guides/storage-sources.md#让外部数据参与同一次召回)

获准留存的派生证据有业务有效期时，逐题 `evidence` 会保存 `valid_from` 和 `valid_until`。离线回读按交付的精确记忆版本核对区间，来源发言时间仍从原始记录独立复原。只有 `requests` 和 `context` 表明哪些字段实际进入了模型输入。历史归档可能只有版本引用及正文，可继续按原契约回读。

### 对话评估使用共享辅助模型

在原生数据就绪的 24 上执行。把 `AUX_TOML_ON_24` 设为评估机可读的绝对路径，配置格式见 [Ask-BI 辅助模型示例](askbi_auxiliary.toml)。`--generation-gate` 可选，填写评估机上已有的准入目录，以便后台形成、答题和裁判的生成请求遵守当前共享并发上限。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --panels longmemeval-s --tier l2-3 --auxiliary-config "$AUX_TOML_ON_24"
```

同一命令接受 `--panels locomo`，需已准备固定的 cachly 公开上下文归档。LongMemEval-S 默认配对词法基线，可用 `--published-control maasv-public --published-archive` 指定固定发布归档。公开上下文由原生评估器重答，只能核验重答使用的模型。若尚无 LoCoMo 公开归档，可用 `benchmarks/omni_dialogue.py` 原生入口的 `--baseline lexical --shared-auxiliary` 做开发验证，`--embedding-dir` 指向含已核验 `manifest.json` 的目录。

候选由同一 SDK 装配注入 Conan 向量模型和 alime 重排器。可显式指定 `--candidate-factory examples.evaluation_candidate:complete_with_shared_reranker` 测试完整组合。原生评估读取完整可见历史，运行期按历史写入语义库、正文文件和向量库。回执记录辅助服务收件、模型生成次数、持久化候选、原生回答和判分。重排身份由请求模型和服务清单校验。已启用共享远程向量时，使用独立的运行时索引。

`--auxiliary-config` 也可与自定义 `--candidate-factory module:function` 及可选的 `--candidate-config` 一起使用。工厂签名为 `(*, embedding, model, config_file, storage_root)`，返回正常的 `BestMemory` 实例。用 `storage_root` 创建本轮 SQLite 语义库、本地正文和 SQLite 向量索引，评估器会核对路径。工厂可将注入的 `embedding` 同时用作重排的 `PairScorer`。报告分别记录实际收到的向量、重排响应及宿主工厂、SDK 装配指纹，未使用的角色显示为零。在共享模型路径运行历史会话证据装配时，传 `--candidate-factory examples.evaluation_candidate:session_evidence`。该装配使用向量和 Qwen 选材。[原生 FactCon 入口](omni-protocol.md#24-共享-conan-的原生-agentmemory-配对)

统一入口写出面板的 `*.native-review.json`，中文报告列出上下文、判分和模型实际收件。手动复核时在运行提交的干净检出中执行下列命令，使用本轮报告列出的解释器及项目依赖。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P \
  benchmarks/replay_omni_contexts.py --configured-development \
  --receipt "$RUN/longmemeval-s.json" --panels "$B/receipts/omni-longmemeval-s-panels-v1.json" \
  --dataset "$B/data/longmemeval-official/longmemeval_s_cleaned.json" \
  --omni "$B/upstream/OmniMemEval-ff13e4a5"
```

公开上下文对照另加本轮的 `--archive`。复核从 SQLite 和正文文件重新渲染候选交付，使用归档回复重算原生判分，并核对模型收件，无需新调用。L2 结果用于接入和研发筛选，正式成绩仍需冻结版本及对照复验。


远端支持直接使用随提交检出的 TOML。例如使用 `--auxiliary-config benchmarks/askbi_auxiliary.toml` 和 `--candidate-config examples/advanced_session_evidence.toml`。相对路径以仓库根目录为准并在打包前校验；单独放置的配置仍可使用评估主机上的绝对路径。

指定公开对照时，可以先运行一次只读预检。以下以 24 可读的 Counterparts 发布归档和辅助模型 TOML 为例。预检使用所选归档和数据指纹，采用共享模型时按远端模型配置检查。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --prepare-only --panels locomo --published-control counterparts-public \
  --published-archive "$RELEASE_ARCHIVE_ON_24" --auxiliary-config "$AUX_TOML_ON_24"
```

去掉 `--prepare-only` 可用同一选择开始原生配对。公开归档提供对照侧的检索结果，答题和评分在本轮运行。竞品实时写入与检索需另行同环境验证。

### 在冻结对话候选上复验交付

新产出的 Omni 交付回执使用 `inline-profile-v2`。完整交付的内联画像可带显式条件。回执从已确认引文登记条件键和原文坐标，复核时由原始历史重建，并校验引用和入模摘要。无法按模板复原的内容沿用对应运行器的持久化归档约束，旧回执用绑定的提交重放。[条件画像的接入复核](advanced.md#用原文坐标重建交付的条件画像)

对于持久化开发回执，运行 `benchmarks/replay_dialogue_composition.py`。可加 `--answer-native --omni "$OMNI_UPSTREAM" --native-receipt "$NEW_RECEIPT"`，仅对上下文变化的题按原生协议配对重答。单独传 `--candidate-limit 320` 可提高相对于原回执的交付条数上限，字符预算、组装器和已排序证据保持相同。两侧的条数上限均记入回执。变化题较多时，可用 `--native-count 6` 按历史轮取，配合 `--native-exclude-receipt` 排除发现阶段用过的整份历史。独立复核传入相同的抽样参数和回执。共享网关地址由 `MODEL_ENDPOINT` 指定，密钥由 `BEST_MEMORY_API_KEY` 注入。独立复核时将 `--answer-native` 改为 `--audit-native` 并另指定新的离线 `--output`。复核会读取同一持久化归档、配置、原生题库和保存的生成响应，无需模型密钥。[事实层单因素配置与实测](advanced.md#事实交付消融的同环境原生重答)

```bash
PYTHONPATH="src:benchmarks:$DIALOGUE_ROOT/omni-deps" "$PYTHON" -P \
  benchmarks/replay_dialogue_composition.py --receipt "$FROZEN_RUN/locomo.json" \
  --dataset "$DATASET" --output "$PAIR_DIR/coverage.json" --prefix 30 \
  --candidate-limit 320 --native-count 6 --native-exclude-receipt "$DISCOVERY_RECEIPT" \
  --answer-native --native-receipt "$PAIR_DIR/answers.json" \
  --omni "$OMNI_UPSTREAM" --generation-gate "$SHARED_GATE"
```

`FROZEN_RUN` 包含同一份回执和对应的 `tasks/` 持久化副本。完整回执可省略 `--prefix`。只做离线选材复算时，保留 `--candidate-limit`，省略原生重答及抽样参数。 如果原回执的排序候选未经过组装前筛选，`--composer-config` 可通过 SDK 的 `recall.dependencies.composition_filters` 加入本地片段筛选，再交给指定组装器。回执保存两侧的绑定与筛选顺序。原回执已经过组装前筛选时，回放从实际归档的候选开始，沿用原筛选契约。 共享网关的原生重答在结果中分列答题和裁判的准入等待、HTTP 完整响应及网关返回的 Token 统计。 MemoryAgentBench 开发报告的 `answer_completion` 另外统计共同有效配对中的答题结束原因、达到官方输出上限的题数和其中的二元误判数。分母是每臂有结束原因的题数。统计沿用原生判分。未返回的用量不按零计。该协议使用非流式响应。

组合消融可以复用 `answer_dialogue_limit.run` 和 `audit`，在协议的 `profiles` 中按报告顺序登记各臂，每题按冻结的执行顺序传入同一组臂的交付。在含三个及以上臂的复核中，`common_valid` 和 `common_correct` 使用所有臂均有效的同一题单。 `comparisons` 仍按每对臂各自的共同有效题统计差值和胜负。每份答题与裁判交换只复核一次，任何缺失或失败都不算答错。



### 原生 MemOS 对话配对

#### 开发迭代与分级验收

固定 `--panels`、`--rotation`、模型、预算和评估器。先用 `--tier l2-5`（也可选 `l2-3`），通过后再用 `--tier check-20`。检查异常、时延和逐题差异后，在支持的面板上用 `--tier dev-pool` 跑完整开发池。相同题目的多轮结果不能相加。正式报告仍须按官方范围、样本独立性和至少 100 对共同有效的条件另行验收。旅行、购物和搜索保持原生整组协议。

已有 LoCoMo 或 LongMemEval-S 归档时，先离线回放。以下命令依次检查 5 题、20 题和 120 题。输入须为同一次冻结运行，原件不足时只执行已完成的档位。查看 `valid`、`changed`、`coverage` 和逐题 `baseline_uncovered`，分别判断回放分母、交付变化和证据遗漏。零变化的候选无需重复答题。覆盖率变化需要再经原生答题和判分确认。

```bash
for n in 5 20 120; do
  PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P \
    benchmarks/replay_dialogue_composition.py --receipt "$ADVANCED_RUN/locomo.json" \
    --dataset "$DATASET" --prefix "$n" --candidate ranked_excerpt \
    --output "$OUT/replay-$n.json" || break
done
```

网关压测使用宿主提供的 `MODEL_ENDPOINT`、`BEST_MEMORY_API_KEY`。运行 `PYTHONPATH=src "$B/omni-venv/bin/python" benchmarks/probe_generation.py --output "$OUT/probe.json"`，按 2、4、8、16 路各发送 16 个合成请求。任一请求失败时结束升档。短请求建议值仅供下一轮试探，实际容量依据原生任务有效吞吐、超时和 P95 确定。该测试独立于评估共享限额，避免多个进程同时压测。

Persona 的 worker 池在写入前检查集合状态，异常实例跳过本次写入，原题交由其他健康实例。单实例连续两次发生同类基础设施错误时，调度器暂停该实例，保留已落盘的无效回执。没有健康实例且仍有待办时停止派发。恢复后按原冻结计划续跑未完成历史，已完成的无效项单独补跑、复核、去重。

#### 冻结竞品与并发答题

原生 MemOS 对话与已归档历史重答默认最多准备 32 个独立题对，实际请求逐次经过共享生成目录。可用 `--answer-jobs 4` 降低任务并行数。续跑和复核时按原回执的 `concurrency` 显式传值，旧串行批次传 `--answer-jobs 1`。题内两臂顺序和共享生成上限不变。连续交互任务仍须按轨迹顺序执行。

`4dcbbb3` 让共用同一个 `GenerationGate` 实例的异步请求，按进入等待的顺序申请共享槽位。只有队首轮询文件锁，获准后立即让下一项继续申请。已获准的请求可并发，进程间共享容量、降载和原生题内顺序沿用原规则。24 的独立压测每侧 5 轮，每轮两个进程、37 次模拟请求、4 个在途槽位。尝试分配文件锁的次数中位数 **277 → 67**。长批次每轮的排队 P95 的中位数 **1,421.24 → 1,421.38 毫秒**，短批次 **1,611.14 → 1,611.08 毫秒**。没有调用模型，未据此估计线上速度。原件在 `$B/receipts/phase1-frozen-winners-X21K24gP/async-admission-7o2dCUim`，`control-verification.json` SHA-256 为 `22291caec31c746a56dea5b371a520a07e296cc0543f67c60638ac87f805d6a8`。119 项评估测试通过。定向测试先复现旧实现中后来的请求可越过仍在等待的请求，再核对取消排队后剩余请求仍按顺序发放。

开发时可将 `--worker` 和 `--worker-audit` 一起替换为 `--reuse-memos-from "$PREVIOUS_PAIR_DIR"`。仅限同一驱动、同题序和相同协议、带存储健康证明和独立复核结果的原生归档。校验历史、模型、预算、生成请求、检索正文和判分后复用 MemOS 的写入、检索和有效答案。候选可换版本，裁判或预算改变时需新跑。保留原归档，使用新输出目录，复核时传相同参数和 `--audit-only`。复用结果单列为开发验证，历史耗时与本轮耗时分别统计。

先用共享 Qwen、Conan 和 alime 运行 Advanced 并保存持久化归档。再用独立的 MemOS OSS worker 从同一份完整可见历史写入、检索，两臂在本轮以相同原生提示和裁判重答。入口复用 Advanced 已核验的形成、索引与交付，并逐题核对 MemOS 的真实辅助模型收件和生成响应。同一历史有多道题时只写入一次。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P benchmarks/answer_dialogue_memos.py   --source "$ADVANCED_RUN/locomo.json" --panels "$PANEL" --dataset "$DATASET"   --omni "$OMNI_UPSTREAM" --auxiliary-config benchmarks/askbi_auxiliary.toml   --generation-gate "$SHARED_GATE" --output "$PAIR_DIR" --count 1   --worker "$LOOPBACK_WORKER_URL" --worker-audit "$WORKER_MODEL_LOG"
```

使用新启动且只服务该轮的 [审计 worker](#原生-omni-题单上的-memos-复跑)。两臂使用原评估网关，按现有环境变量注入模型凭据。对照入口使用题单前缀和全量可见历史。写入、检索或模型校验失败保留在计划分母。离线复核使用相同输入并加 `--audit-only`，此时无需 worker URL、worker 日志路径及模型凭据。若底稿使用公开对照，另传同一 `--published-archive` 复核原始回执。

新采集的 `retrieval.json` 通过 `memos_recall_input` 声明查询收件协议。评估器从实际发给 `/product/search` 的 HTTP 请求读取查询，以 UTF-8 的 SHA-256 和该历史的 cube 核对冻结题单，保存逐题 `recall_query_sha256`。离线复核和前置检索复用会用官方问题重算并检查该摘要。历史归档继续按其原有历史、题序及收件证明复核，缺少该标记的批次未采集实际 HTTP 查询摘要。

已有完整开发归档时，可用 `--history-offset` 将不同历史分配给各自的原生 worker。在 LongMemEval-S 中每份历史一道题，`--history-offset 5 --count 5` 运行第 6 至第 10 份。多题历史需要让 `--count` 覆盖完整选中的历史，入口会拒绝截断历史的范围。各组使用同一归档、同一共享模型准入目录和独立输出，保留历史偏移与题序摘要。离线复核需传相同偏移和题数。评分可对已经完整落盘的冻结历史单独启动，其他历史可以继续归档。使用 `--source-snapshot` 固定候选历史，并用 `--require-query-provenance` 校验原生检索。

对已经归档候选、仍在运行原生 MemOS 检索的批次，可用 `audit_dialogue_retrieval.py` 复核已落盘前缀。`FROZEN_SDK` 指向原运行的检出，脚本可以取自较新检出。沿用上面的冻结输入，将 `--count` 设为原计划数，`--retrieval` 指向运行中的 `retrieval.json`，`--output` 指向新的目录。

```bash
PYTHONPATH="$FROZEN_SDK/src:$FROZEN_SDK/benchmarks:$B/omni-deps" \
  "$B/omni-venv/bin/python" -P benchmarks/audit_dialogue_retrieval.py \
  --source "$ADVANCED_RUN/locomo.json" --panels "$PANEL" --dataset "$DATASET" \
  --omni "$OMNI_UPSTREAM" --auxiliary-config "$FROZEN_SDK/benchmarks/askbi_auxiliary.toml" \
  --generation-gate "$SHARED_GATE" --count 120 \
  --retrieval "$PAIR_DIR/retrieval.json" --output "$SNAPSHOT_DIR"
```

输出保存读取时的原始字节、SHA-256、每份历史的计划数、已检索数、可配对上下文数及排除原因。检索全部完成后，可在同一命令加 `--native-prefix "$PAIR_DIR/native.json"`，为当前已落盘的题核对原始请求、网关实际收件和官方判分。支持并行导致的非连续题序，重复题、未核验上下文和其他检索批次的回执会被拒绝。运行无需凭据。部分答题结果标为在途开发数据，SOTA 评定使用结算后的正式范围。

两阶段运行使用原评分入口的 `--history-offset`、`--count` 和 `--source-snapshot`。如果评分时复用了另一冻结候选的原生检索，再传 `--reuse-prefetched-retrieval`。复核从答题回执读取实际并发，校验原生检索的出站查询、存储收件、阶段契约与评分所用的候选快照。

新版 MemOS worker 记录 `qdrant-collections-neo4j-v2`。形成与召回前后核对 Qdrant 集合状态和 Neo4j 的只读查询。Neo4j 收件只保存就绪标记及异常类型，不保存凭据或错误正文。任一依赖在阶段检查中不可用时，该题保留失败回执及原计划分母，当前阶段后续的模型请求停止。早期的 `qdrant-collections-v1` 回执按原健康条件复判。搭配旧 worker 的冻结批次按各自契约执行。

有原生答题证明的在途快照可直接用 `benchmarks/audit_native_evidence.py --receipt "$ADVANCED_RUN/locomo.json" --dataset "$DATASET" --native "$SNAPSHOT_DIR" --memos-retrieval "$SNAPSHOT_DIR/retrieval.json"` 核对实际入模。它检查检索和评分回执的绑定，只报告原生判分已复核的共同有效题，不需要网关凭据。评分使用候选快照时，复核目录同时保存原始快照，并在归因前重新比对观察范围内的整份历史。候选归档可继续追加其他历史。[来源归因与条数消融](sota-reference.md#从在途快照核对原话和条数上限)

同一候选归档、同一原生竞品的无重叠历史分片，可以重复传入 `--native` 与对应的 `--memos-retrieval`。合并时检查作答与裁判的思考设置和输出上限、模型入口、辅助模型配置、数据和候选装配，并拒绝重复问题。输出的 `paired` 统计共同有效分母、双方正确数和逐题胜负。分片的作答并行数和历史偏移可不同，合并结果仍属于原公开开发面板。

在共享模型的 LoCoMo `dev-pool` 上加 `--all-development-histories`，可从原 120 题扩到同一批开发历史的全部合格题。沿用原分区种子、正式题型范围和完整历史。两份保留对话只参与标识层的分区核验。扩展题单写入本轮的 `locomo-public-histories.json`，原题单保留。随后将这一文件传给原生 MemOS 配对和复核命令的 `--panels`。该运行属于公开开发复验。若 Advanced 检索先与公开检索归档配对，该结果与 MemOS 原生配对分别读取。

公开 LoCoMo 完整开发范围支持分两步运行。沿用同一组 `--source`、`--panels`、`--dataset`、`--omni`、`--count`、辅助模型和共享准入目录。在候选已经写出冻结协议后，将 `--prefetch-retrieval`、专用 worker 和它的审计文件传给 `answer_dialogue_memos.py`。用独立目录收集原生写入、逐题召回和实际模型收件。候选归档和检索回执均完成后，去掉 worker 参数及 `--prefetch-retrieval`，用 `--prefetched-retrieval "$PREFETCH/retrieval.json"` 和新的 `--output` 做双臂原生答题、判分与离线复核。双臂继续共用同一原生提示、评分器和生成准入。半份召回归档、题序变化、不同候选协议和缺少健康收件会在配对前被识别。形成和召回阶段的耗时按执行时段记录。若候选归档、原生 MemOS worker 和双臂原生答题均在指定的 24 主机，且模型收件、辅助配置和冻结协议通过核对，分步运行也进入项目同环境判定。复用历史答案、跨主机或缺少 worker 主机信息的分步结果只报告开发准确率。


更换 Advanced 装配时，可以在 `--prefetched-retrieval "$PREFETCH/retrieval.json"` 后加 `--reuse-prefetched-retrieval`。沿用冻结题序、全部可见历史、辅助模型清单、原生协议、预算及原始共享准入目录，在同一 24 服务器执行。只有候选装配、候选归档模式和驱动版本可以改变。入口重新核对竞品写入摘要、实际检索、存储健康及模型收件，绑定原回执字节，再重新运行两臂的原生答案及判分。用新目录保存输出，独立复核时保留该参数并加 `--audit-only`。

原生答题进程中断时，沿用第一次答题的提交、参数及完整输入，把 `--output` 改为新目录，并加入 `--resume-native-from "$INTERRUPTED/native.json"`。原目录保留作原件。入口先核对检查点的完整协议、题序、两臂上下文、实际网关收件和官方判分，再补跑缺少成对回执的题。可以保留并发完成的非连续题，最终回执恢复冻结题序。已落盘的无效配对也保留其原始状态，异常题重答走独立的 `--reanswer-incomplete-from`。汇总包含检查点摘要、已落盘对数及整批累计调用。对新目录执行 `--audit-only` 可独立复核，复核命令省略 `--resume-native-from`。

LoCoMo 正在写入候选归档时，也可先结算按冻结题序已写完的整份历史。`score_committed_dialogue.py` 从生成时冻结的完整题单验证 MemOS 前置检索。每份历史的所有题必须已经归档，已有两臂顺序按全量题单计算。部分回执的复用数量只计已通过核验的实际对照臂，预先登记但尚未写入检查点的回执等待后续纳入。这个入口与普通原生对照一样让两臂重新答题，原生候选的发布上下文成绩仍单列。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P benchmarks/score_committed_dialogue.py \
  --source "$CANDIDATE_ARCHIVE/locomo.json" --panels "$PANEL" --dataset "$DATASET" \
  --omni "$OMNI_UPSTREAM" --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --prefetched-retrieval "$PREFETCH/retrieval.json" --generation-gate "$GATE" \
  --count 1307 --histories 1 --output "$NEW_WAVE"
```

`--count` 使用完整冻结题数，`--histories` 指定从首份开始已完成的历史数。`--prepare-only` 只核验上下文并写出计划。归档继续增长后，保持冻结装配、模型、评分和题序，在新的输出目录提高 `--histories` 并传 `--resume-native-from "$PREVIOUS_WAVE/native.json"`。入口按仍可重建的输入和原生判分逐条复核检查点，已完成的题无需再调用网关。复核单次运行时用原输出目录和相同历史数，加 `--audit-only`。计划记录当时的来源快照摘要，旧波次和已落盘的无效配对保留原件。

候选归档启用 `--history-jobs` 时，每份历史可以独立推进。原生评分入口按冻结题单校验整份快照，允许各历史处于不同进度，要求每份历史内部无缺题地按原序写入。只有通过核验的完整历史可进入评分。

原生对照只覆盖开发池的前若干道题时，可从统一入口显式归档冻结题序的前缀。以下命令重建 LongMemEval-S 的前 30 道，每题保留完整可见历史。`--dialogue-budget` 用于与已有对照对齐实际字符预算。预算和前缀写入运行契约，复核从完整冻结面板重新推导题序。

```bash
uv run --no-project scripts/eval.py --tier dev-pool --panels longmemeval-s \
  --archive-for-native-answers --development-prefix 30 --dialogue-budget 60000 \
  --candidate-preset qwen38-27b --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --generation-gate "$GATE" --output "$CANDIDATE_ARCHIVE"
```

完整开发题单也可按完整历史并行或分轮前置检索。指定从零开始的 `--history-offset` 和选中历史的准确题数 `--count`，每个分片使用独立 worker、审计文件和输出目录。入口按历史首次出现的顺序选取连续历史，保持原题序并拒绝切开历史。评分沿用相同的偏移和题数，使用该分片的检索回执，并可加 `--require-query-provenance` 核验实际出站查询。候选归档仍按冻结的完整题单验证。

收到候选归档的冻结协议和辅助模型清单后，LongMemEval-S 可用同一个前置检索入口准备竞品。将前面的原生运行命令改为读取本轮的 `longmemeval-s.json`、冻结面板和原始数据，加 `--prefetch-retrieval --count 30` 以及专用 MemOS worker 和审计文件。评估器从原开发池复算完整前缀，即使候选还没有落地第一道题也可启动。候选归档后，使用该检索结果和 `score_committed_dialogue.py` 复核已完整写入的历史。归档、检索和答题使用各自的输出目录，沿用同一共享模型准入。

Persona 原生答题可复核宿主装配交付的持久化派生证据。原话和内置画像继续使用可从冻结历史还原的简明回执。对于经历、场景及其他派生产物，逐题回执标记 `delivery_archive`，离线复核会从本轮 `tasks/` 里的 SQLite 和正文文件读回精确版本、实际区间和原生提示。迁移或复跑核验时一起保留 `paired.json` 与对应的 `tasks/`。服务端仍按来源保留策略处理本次请求专用证据。[实际经历回读与限制诊断](advanced.md#原生-persona-复核持久化语义经历)

共享网关有空余槽位时，可以给每个进程分配互不重叠的整份历史。例如，第一份保持 `--histories 1`，第二份使用 `--skip-histories 1 --histories 1`。每轮使用独立输出目录和同一个准入目录。汇总时覆盖完整已归档范围，按波次重复传入 `--resume-native-from`。逐条复核各来源的真实请求和判分，发现两份检查点含同题即拒绝，合并后恢复冻结全量顺序。多进程合并的 `elapsed_seconds` 为各评分进程耗时之和，`elapsed_scope` 标为 `worker_seconds`。

查看在途分波评分时，沿用上述命令、选中检查点覆盖的完整历史范围，并给新输出目录增加 `--audit-checkpoints` 与各波次的 `--resume-native-from`。例如选择 `--histories 3 --audit-checkpoints --resume-native-from "$FIRST/native.json" --resume-native-from "$SECOND/native.json" --resume-native-from "$THIRD/native.json"`。入口保留检查点原字节，核对相同题序、上下文、网关收件与原生判分，按历史汇总共同有效分母、两侧成绩及差值。复核无需模型凭据，也不会生成缺失的答案。原评分任务继续使用各自的输出目录。

#### Counterparts Conan 原生开发对照

在隔离目录检出 [固定 Counterparts 桥接](https://github.com/mlapeter/counterparts-omnimemeval/tree/4521e7f61759768d1dfccc829e6ad9756f9d259a)，安装锁定依赖并更新嵌入入口。`COUNTERPARTS_CONAN_ENDPOINT` 指向共享辅助模型的 `/embeddings` 接口。`COUNTERPARTS_CONAN_AUDIT` 指向本轮收件文件。

```bash
git -C "$COUNTERPARTS_BRIDGE" apply "$BEST_MEMORY_REPO/benchmarks/counterparts_bridge/conan.patch"
cp "$BEST_MEMORY_REPO/benchmarks/counterparts_bridge/conan.ts" "$COUNTERPARTS_BRIDGE/src/conan.ts"
(cd "$COUNTERPARTS_BRIDGE" && bun install --frozen-lockfile --ignore-scripts)
```

从共享原生评分回执提取 `scoring_protocol` 作为写入配置。将 `MODEL_ENDPOINT`、`BEST_MEMORY_API_KEY` 及独立的 `COUNTERPARTS_LOOPBACK_TOKEN` 注入回环代理进程，前两项沿用正式评估凭据。启动后从 `route.json` 读取地址供桥接的 `ANTHROPIC_BASE_URL` 使用。桥接仅接收回环令牌作为 `ANTHROPIC_API_KEY`。逐会话把完整官方可见历史送入 `bun src/bridge.ts add --transport api --model qwen38_27b_junlian_tp4 --dir "$CONTROL_STORE"`。写入完成后再用同一存储执行原生 `search`，按冻结题序归档每道题的检索和向量收件。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P \
  benchmarks/counterparts_bridge/writer_gateway.py --scoring-plan "$FROZEN_SCORING_PROTOCOL" \
  --generation-gate "$GATE" --output "$GATEWAY_RECEIPTS"
```

用固定桥接和 Conan 变体完成每份官方原始历史的写入与原生检索后，可以从双方持久化归档重新答题。`--control` 传入该历史的冻结写入及题单计划、逐会话写入回执、逐题检索回执、Counterparts 查询的向量收件和原生存储目录，多份完整历史可分别传入。计分前核对原文、实际 Qwen 写入模型、Conan 索引标签与维度、实际查询收件、开发分区、问题身份和证据预算。最终收件必须按逐题检索顺序记录真实查询摘要。原生产品阶段的配置信息和接入回执见 [Counterparts 原生记录](sota-reference.md#counterparts-原生写入与召回接线)。

同一份 Counterparts 完整检索归档也可用于后续冻结的题目子集。程序按官方问题和真实 Conan 收件核对整份原生归档，再按本轮题单取交集。运行计划同时列出原归档和实际入选的题数。

统一预设若有个别题发生已记录的召回降级、缺少共享辅助收件或禁止留存正文，计划保留该题并在 `retrieval_excluded` 登记，两臂均跳过该题的评分。报告分开列出原计划、实际答题及共同有效数。归档摘要或源证据与实际交付有差异时，复核仍会拒绝整次输入。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P benchmarks/score_counterparts.py \
  --source "$CANDIDATE_ARCHIVE/locomo.json" --panels "$PANEL" --dataset "$DATASET" \
  --omni "$OMNI_UPSTREAM" --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --control "$CONTROL_PLAN" "$CONTROL_WRITES" "$CONTROL_RETRIEVAL" "$CONTROL_SEARCH_AUDIT" "$CONTROL_STORE" \
  --generation-gate "$GATE" --answer-jobs 4 --output "$COUNTERPARTS_PAIR"
```

`--prepare-only` 在独立目录写出冻结计划和双方实际上下文。正常评分使用相同输入与新目录，默认双方重新作答和判分。已有同协议的 Advanced 原生答题时，可加 `--reuse-advanced-from "$VERIFIED_NATIVE/native.json"`。入口核对题库、原生协议、模型网关及逐题上下文摘要，逐条重建答题和裁判输入并复核真实模型收件。只有有效的 Advanced 作答会复用，缺失及无效的题照常重跑，Counterparts 仍原生作答。计划登记复用回执的摘要和题数。`--prepare-only`、正式运行和 `--audit-only` 使用同一份复用回执。用原运行目录追加 `--audit-only` 可离线重建模型输入并复算原生判分。两侧共享 Qwen 与 Conan，保留各自的原生排序。

后台写入超时时保留首次运行的原件。使用 `python benchmarks/counterparts_bridge/ingest_checkpoint.py --plan "$CONTROL_PLAN" --plan-sha256 "$FROZEN_PLAN_SHA" --writes "$CONTROL_WRITES" --meta "$CONTROL_STORE/meta.json" --failure "$WRITER_EXCHANGES" --model qwen38_27b_junlian_tp4` 核对冻结计划、已写会话、模型收件，以及原生库的会话和产物计数。校验成功后从返回的 `resume_from` 续跑。若写入模型已返回、库中有回执尚未确认的会话，或超时日志与现有写入前缀不一致，先保留两份状态并检查原生写入记录。

两次已复核的 LoCoMo 开发批次可用以下命令比较共同题。它核对原生回执的复核摘要、共享评估协议、两臂先后和 MemOS 的上下文指纹。报告在四侧都有判分的同一分母上列出升降、分历史结果，并按整份历史重抽 Advanced、MemOS 各自的分数变化及两臂分差变化。分臂诊断另用每臂各自的有效分母，在同一上下文下区分答复变化和答复相同时的评分变化。原生分数沿用各自回执，分差变化用于诊断，包含两次运行中实际发生的答题与评分波动。

```bash
python benchmarks/compare_committed_dialogue.py \
  --previous "$PREVIOUS_VERIFIED" --current "$CURRENT_VERIFIED" --output "$NEW_REPORT"
```

`score_committed_dialogue.py --reuse-unchanged-from "$PREVIOUS_VERIFIED"` 用于公开开发迭代。`PREVIOUS_VERIFIED` 指向含 `native.json` 和 `verification.json` 的原生开发目录。保留原题单、网关、模型、预算、原生裁判及两臂顺序，允许候选换用新的配置。评分前先重建当前入模正文，逐侧复核与当前正文一致的历史答案、实际模型响应和原生判分。正文变化、缺判分或缺回执的侧照常作答、判分。如果两侧均通过复核，该题直接写入本次开发回执。

可以同时使用 `--prepare-only` 查看 `scoring_protocol.unchanged_answer_reuse`，其中记录来源摘要、分臂可复用数和双侧可复用数。实际运行后，`verification.json` 分列 `live_calls` 和 `historical_calls`，延迟只统计本轮新调用。复查时传入相同的 `--reuse-unchanged-from` 和 `--audit-only`。复用成绩用于开发消融，独立发布验收仍按冻结原生协议执行。

用 `audit_native_evidence.py` 追溯已独立复核的 LoCoMo 或 LongMemEval-S 原生配对。它从实际语义库与正文重建 Advanced 的模型输入，校验冻结题单、源数据和评分回执。输出按双方答对、单侧答对或双方答错统计，并区分直接原文、带精确引用的派生原话及组装落选。每份原生目录需要 `native.json` 和 `verification.json`。可以重复传入互不重叠的 `--native`，标注只在核验后用于离线统计。

```bash
PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" benchmarks/audit_native_evidence.py \
  --receipt "$ADVANCED_ARCHIVE" --dataset "$OFFICIAL_DATASET" \
  --native "$FIRST_WAVE" --native "$SECOND_WAVE" > "$ASSESSMENT"
```

对比双方实际入模的字面覆盖时，加 `--memos-retrieval "$PREFETCH/retrieval.json"`。不同波次若使用了各自的检索原件，可重复传入这一参数。程序按原生评分回执保存的摘要匹配原件，并逐题复核上下文摘要及字符预算。结果区分双方均包含、只在一侧出现和均未出现，标注原话和参考答案文字分别统计。两个上下文采用相同的大小写、空白和词边界规则。词面出现无法证明语义等价、关系正确或作答时使用了该证据。该统计只读取已评分的公开开发回执，不调用模型。

在 `memos_recall_queries` 中，`verified` 统计出站检索查询摘要与官方原题逐题相符的共同有效配对，`legacy` 统计写入该审计字段前完成的配对。新版回执缺失摘要或与原题不符时停止汇总。

复核 Counterparts Conan 时，每个 `--native` 指向 `score_counterparts.py` 生成并已独立复核的目录。程序从同目录的 `contexts.json` 读取实际交付，逐题匹配题目、字符预算和答题输入摘要。同次命令中的原生目录需使用同一种对照，以便各自保留分母与覆盖统计。

24 的恢复验证读取五道已完成 LoCoMo 原生题，在独立检查点仅保留第 2 和第 4 对。其余三对执行 12 次归档传输回放，线上请求为零。五对的题序、两侧准确率及 10 个原生答题交换全部通过独立复核。修改检查点中已完成题的网关请求摘要会在发出新请求前被拒绝。原件在 `$B/receipts/native-answer-resume-wiKsowCL/`，`replay.json` SHA-256 为 `e81c7f4b153f40355cbeeb345316994fcaa1e813b10a9e4fa302585916d1bdb8`。在新目录生成复验产物。

```bash
B="$HOME/best-memory-eval"
ORIGINAL="$B/receipts/native-answer-resume-wiKsowCL"
REPLAY=$(mktemp -d "$B/receipts/native-answer-resume-recheck-XXXXXXXX")
cp "$ORIGINAL/replay.py" "$REPLAY/"
cd "$ORIGINAL/sdk"
PYTHONPATH="src:benchmarks:$B/omni-deps:$B/arena-deps:$B/product-e5-deps" \
  "$B/omni-venv/bin/python" "$REPLAY/replay.py" > "$REPLAY/replay.json"
```


如果交付只用于后续原生 MemOS 对照，可从统一入口只准备候选上下文。

```bash
uv run --no-project scripts/eval.py --panels locomo --tier dev-pool \
  --all-development-histories --rotation "$FROZEN_ROTATION" --archive-for-native-answers \
  --auxiliary-config benchmarks/askbi_auxiliary.toml --candidate-freeze "$FROZEN_ADVANCED" \
  --generation-gate "$GATE" --output "$CANDIDATE_ARCHIVE"
```

保持冻结题单、SDK 装配和模型参数。形成、索引、召回照常执行，正文与版本、SQLite 数据库、向量索引和实际模型收件保存在本轮目录。准备阶段不读取发布竞品上下文，也不运行答题和裁判。报告显示已复原的上下文数量和缺档数，`locomo.native-review.json` 保存独立核验。后续将 `"$CANDIDATE_ARCHIVE/locomo.json"` 传给 `answer_dialogue_memos.py --source`，完整开发版的题单使用本轮归档的 `locomo-public-histories.json`。准备目录只有证据交付结果，准确率由双臂原生配对结算。

复用完整开发题单的已核验 MemOS 前置检索时，先在 24 从主仓的 `packages/memory` 运行离线检查。`$B` 是评估资产根，`$CANDIDATE_ARCHIVE`、`$GATE`、`$MEMOS_PREFETCH` 分别指向冻结的候选归档目录、原共享生成准入目录和前置检索 `retrieval.json`；`$SCORING_OUTPUT` 是尚未创建的评分目录：

```bash
OMNI="$B/upstream/OmniMemEval-ff13e4a5"
PYTHONPATH="src:../vfs/python/src:benchmarks:$B/omni-deps" \
  "$B/omni-venv/bin/python" benchmarks/answer_dialogue_memos.py \
  --source "$CANDIDATE_ARCHIVE/locomo.json" \
  --panels "$CANDIDATE_ARCHIVE/locomo-public-histories.json" \
  --dataset "$OMNI/data/locomo/locomo10.json" --omni "$OMNI" \
  --auxiliary-config benchmarks/askbi_auxiliary.toml --generation-gate "$GATE" \
  --output "$SCORING_OUTPUT" --count 1307 \
  --prefetched-retrieval "$MEMOS_PREFETCH" --reuse-prefetched-retrieval \
  --check-prefetched-retrieval
```

若要求逐题核验实际发出的检索查询，在离线预检和在线评分中均传 `--require-query-provenance`。本节列出的旧全量 MemOS 检索原件没有 `memos_recall_input` 或 `recall_query_sha256`，在严格模式下会被拒绝，须用当前运行器和专用 MemOS worker 重新采集，不给历史回执补写摘要。通过这一检查不等于核验了所有答题提示。

原生对话评分报告判定项目 SOTA 时，须核对 MemOS 实际出站查询与冻结题面一致。缺少查询溯源的旧回执仍可在兼容模式复核两臂原生分数，报告暂不判定同环境项目 SOTA。

全量复用应省略 `--history-offset`；显式 `0` 会生成分片协议，不能和没有分片字段的全量前置检索混用。检查不需要模型凭据、不创建评分目录，`ready` 是待评分数而非共同有效数。24 上以 `789b060` 复核全量原件，`receipts/locomo-prefetch-cli-w8q1BYsQ/preflight.json` 记录计划 1307、待评分 1303、排除 4，且检查时共享生成并发上限为 2；未创建评分目录。`103b028` 复验回执 `receipts/locomo-prefetch-cli-iQIk1ktb/preflight.json` 另外记录四项排除均为 `missing_validated_advanced_context`；原归档的阶段记录显示对应候选向量查询超时，而非 MemOS 前置检索失败。预检输出 `source_sha256` 和 `retrieval_sha256`，启动评分前用它们确认仍使用同一候选归档和前置检索原件；当前 24 全量归档的两个摘要分别为 `7363e0bcd6645398946b8255d18f6f8556a09c77f8c0ebb369a9c00d4cee62a2` 和 `5782cbdbe63fcaeea846604f201a12ef6fc306b988ed6ef8d3dee53b0125f8dd`。在线运行沿用同一输入，移除 `--check-prefetched-retrieval`，由宿主安全注入已冻结的网关环境；两臂重新答题和判分，不复用历史分数。24 上较早的 1307 题评分审计记录了两臂合计 5,628 次调用、11.49 小时累计 worker 耗时（`elapsed_scope=worker_seconds`），不等于本轮预计墙钟时间。全量评分若中断，保留原目录，按上文用相同冻结输入及提交、`--resume-native-from` 和新输出目录接续，不另起一轮重新评分已提交配对。

如果 MemOS 前置检索仍在运行，可以切出题序已固定且两边均已完成归档的整份开发历史。传入候选归档、前置检索的 `retrieval.json` 和未创建的快照目录。

```bash
PYTHONPATH="python/src:../vfs/python/src:benchmarks:$B/omni-deps" \
  "$B/omni-venv/bin/python" benchmarks/snapshot_dialogue_retrieval.py \
  --candidate "$CANDIDATE_RECEIPT" --retrieval "$MEMOS_PREFETCH" \
  --history-offset "$HISTORY_OFFSET" --count "$QUESTION_COUNT" --output "$RETRIEVAL_SNAPSHOT"
```

偏移从 0 起按历史计数，题数须覆盖所选完整历史。快照保留原始检索文件和逐题回执，包括失败，并记录来源摘要。使用相同的 `--history-offset` 和 `--count` 将派生的 `retrieval.json` 交给原生预检，开启 `--require-query-provenance` 核对实际出站查询。通过预检后才能启动配对评分。

早期 LongMemEval-S 分片若保留原始候选回执摘要、实际出站查询、原生存储与模型收件，可以把完整的检索分片原件交给评分入口。使用 `--prefetched-retrieval`、`--reuse-prefetched-retrieval`、`--reuse-legacy-prefetched-retrieval` 和 `--require-query-provenance`，再以 `--history-offset` 和 `--count` 指定该分片内已闭合的连续历史。入口按冻结开发题序核验父分片，核对数据、模型、预算、共享准入和实际检索，将原始文件字节与评分回执绑定。先加 `--check-prefetched-retrieval` 做离线预检。在线配对与离线复判沿用相同参数，双方重新作答及判分。


要复用形成结果，可在上述归档命令追加 `--save-snapshots`。首次召回前封存 SQLite、正文和向量库，使用候选运行时的存储文件名（TypeScript 为 `memory.node.sqlite3`、`vectors.node.sqlite3`，Python 为 `memory.sqlite3`、`vectors.sqlite3`）。快照完成且每题通过归档核验后，用同一命令、同一题单和配置追加 `--compare-from "$CANDIDATE_ARCHIVE"`，将 `--output` 改为新的目录，并省去 `--save-snapshots`。两轮在同一评估机运行，使用同一冻结候选版本和装配、辅助模型、准入目录和预算。复跑从副本进行真实召回，沿用原形成记录的摘要。本轮形成调用数为零，原生核验会检查。答题和判分仍由后续原生配对入口负责。若需要改变形成策略，应先用新配置重新生成快照。

24 上用 `ecd000a` 从统一入口跑通两轮同配置合成对话。首次准备实际完成 2 次 Qwen 形成请求，恢复轮为 0 次。三份入模上下文、选材摘要及引用顺序逐项一致，两轮各核验 3 次真实 alime 重排，答题和判分调用均为 0。两轮 CLI 墙钟分别为 27.19 秒和 17.70 秒，包含环境预检和共享网关等待。评估测试 119 项通过。回执在 `phase1-frozen-winners-X21K24gP/native-formation-snapshot-cli-6PRO29Pb/verified.json`，SHA-256 为 `eb68a237a7012539041c6456b9dc587093e5d71484562d962549a060c5ae4229`。

把完成的候选回执交给上述 `answer_dialogue_memos.py --source "$ADVANCED_RUN/locomo.json"`。它会复核交付来源、实际装配和共享服务，再按同题、原生提示和评分完成两臂答题。SDK 候选可以按配置跳过某类辅助调用，例如仅对长来源重排。判分入口核验实际收件和入模正文，排除召回失败、辅助终止失败或已有超时回退记录的题。原生 MemOS 仍需提供写入向量、检索重排和存储证明。可沿用前置竞品检索工作流。候选回执单独只证明可重建的交付，不作准确率统计。


复核原生答题或判分缺失时，可传 `--reanswer-incomplete-from "$ORIGINAL_NATIVE_DIR"` 且保留原批次的 `--count`、冻结候选回执、题单、数据集、辅助模型和发布归档参数。用新 `--output` 在同一网关重答，或加 `--audit-only` 复核已有补跑。入口复判原件，从原评分回执取全部未形成共同有效判分且两侧交付可重建的题，两臂重新执行原生回答和判分。缺少任一侧检索回执的题仍留在原批次的缺失分母。补跑结果独立保存在 `answers.json`、`plan.json` 和 `verification.json`。旧归档沿用当时的存储审计口径，补跑结果单列。


日常开发可追加 `--reuse-advanced-answer`，仅复用原始持久化回执中可复建上下文、原生请求、生成收件和判分的 Advanced 作答。MemOS 仍原生写入、检索并重新作答。原 Advanced 作答失败但上下文有效时，本轮照常重答。报告分别记录历史请求和本轮请求，离线复核需要带上同一个参数。这类结果属于跨批次开发配对。需要两臂同轮重答时沿用上面的默认命令。

固定历史竞品及基线后做多臂消融时，调用 `answer_dialogue_limit.run` 的研究入口可以携带同题、同上下文的完整旧回执，包括到达输出上限而没有答案的回执。启动新请求前逐臂核对实际交付摘要并复核已有答案。已归档的作答失败计入计划分母和历史请求数，在共同有效分数中排除。需要重算失败题时，用上面的 `--reanswer-incomplete-from` 并独立报告补跑。


从冻结的 LoCoMo 开发题单逐段配对时，可以在候选归档包含该段所有问题后启动，无需等其他历史完成。用 `--source` 指向仍在增长的原生归档，用 `--source-snapshot` 指向其中某一时刻的回执副本，再传该段的 `--history-offset`、`--count` 和 `--require-query-provenance`。运行器校验快照与原归档中该段的记录逐条相同，直接读取原归档的持久化证据。原生复核按照冻结的完整题序检查该段，未落盘问题会让整段等待。完成判分后复核同一份快照，各段使用原题序下互斥的完整历史。

#### MemoryAgentBench 开发题并发作答

`7163bb15` 在原生入口提供 `--answer-jobs`，统一入口对应 `--mab-answer-jobs`。在有共享生成限流的二值判分开发任务中，SDK 先按题单形成与召回，之后多道题的作答可以同时在途。每题两臂仍依照冻结的先行顺序发起。各臂独立记录次数与实际返回；题对结束即写回执，行按冻结题单排序。默认 `1`。例如在已初始化的 24 评估环境运行：

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --tier l2-5 --panels factcon-sh32k --generation-gate "$GATE" --mab-answer-jobs 4
```

24 的 **5/5** 个真实 FactCon 32K 开发配对，串行与 4 路的 **10/10** 个官方入模、模型答案、双臂顺序和判分一致，复算 **20** 个原生判分。墙钟 **28.28→198.81 秒**。4 路第 5 题单臂经历一次约 180 秒的传输超时，成功重发后该臂总等待 **181.50 秒**，其余 4 道题已独立写入。此样本确认并发和长尾隔离，整轮速度未改善。**145** 项评估契约通过。24 原件 `$HOME/best-memory-eval/receipts/factcon-answer-concurrency-4JbZJCj8/`，`verification.json` SHA-256 为 `4b4af654183f34ac39101afd67e613f4adc6d05258438a0ca568e156e1d4d8cf`。

#### 在同一开发题单复用原生 BM25 作答

内置 TypeScript 候选在同一完整开发题单上做消融时，可在配对命令加入 `--shared-bm25-control <原始配对回执.json>` 并指定新的 `--output` 路径。原始运行须保留 `--local-archive` 的逐题文件。新运行沿用原题单及顺序、原生提示、模型与网关、运行环境、上下文预算和共享生成限流。

运行器从上游语料重做 BM25 排名，从逐题归档核对实际入模请求，并独立复算原生判分。验证后仅候选臂重新生成。结果记录对照原件摘要、复用数量和本批真实请求数。将此结果标为同题归档对照。使用 `merge_memoryagentbench_shards.py --development-screen --regrade` 复核时，逐题归档需与新回执一起保留。

#### 单独采集 MemoryAgentBench 的原生 MemOS 对照

在 `benchmarks/official_memoryagentbench.py` 的同一冻结开发配对命令上添加 `--memos-prefetch-only`，保留 `--baseline memos-oss`、专用 worker、生成准入、共享模型和题单参数。运行器写入 `<output 去掉扩展名>.memos/retrieval.json`，核验原始历史、实际出站查询、模型与存储收件，输出计划、可用和排除题数。此步骤只形成与检索。

启动配对时去掉 `--memos-prefetch-only` 和两个 worker 参数，传入 `--memos-reference <retrieval.json>`，使用新的 `--output`。运行器核对官方数据、题序、限额、环境与模型，记录原件 SHA-256。两臂在本轮重新作答和评分。离线复核由 `merge_memoryagentbench_shards.py --memos-reference <retrieval.json>` 读取同一原件。完整检索需覆盖冻结题单，已报告的无效题保留在计划分母内。

全量取证仍在进行时，可先将原子写入的 `retrieval.json` 复制到独立目录，再在原 `dev-pool` 配对命令中传入 `--memos-reference <快照> --memos-reference-prefix N`。运行器按完整题单计算两臂答题顺序，只评分最先落盘的 N 题。阶段回执保留完整计划、前缀长度与快照摘要。离线复核使用 `--development-screen` 和同一快照。要评估完整面板时使用完整检索收件和新的输出路径。

前 K 题已派发给其他批次时，追加 `--memos-reference-offset K`，在新的输出目录仅评分第 K+1 到第 N 题。原生检索回执仍须覆盖完整的 N 题前缀，离线复核会核对完整题序、该区间和每题原两臂的先行顺序。

开发评分尚未结束时，可用 `merge_memoryagentbench_shards.py --development-screen --completed-prefix --regrade <上游目录> <配置> <数据集>` 复判原评分窗口开头连续落盘的配对。使用原生 MemOS 对照时加 `--memos-reference <原检索快照>`。若评分使用全量原生检索，复判仍校验原始全量检索及查询顺序，只复算已提交前缀中的判分。若评分使用检索分片，复判校验该分片原有的检索窗口。若采用本地归档，复制已落盘回执和对应的逐题文件到同一目录结构。输出保留完整冻结题单与回执摘要，汇总按实际共同有效题计分，并在协议中标记 `completed_prefix`。完整评分窗口可按默认方式复判。

直接运行原生入口产生的单份 MemoryAgentBench 开发筛选回执，可以用 `merge_memoryagentbench_shards.py --development-screen --regrade …` 独立复核。该入口核对冻结抽样、确切题序和全部已选题，按原始判分计算共同有效分母。启用了逐题归档时，同时核对候选的实际入模请求。完整面板的分片汇总沿用原有门槛。

对同一份原生 MemOS 回执也可用 `--candidate ts-ordered-tree` 做树形摘要配对。省去配置候选的 `--candidate-factory`、`--candidate-preset`、`--local-archive` 和 `--record-candidate-delivery`，其余冻结题单、共享模型和预算参数保持一致。候选只读取原始文档块形成有序摘要，MemOS 继续使用原生检索。两臂沿用官方答题与判分，独立复核可从原文和摘要生成收件重建候选的入模正文。这一结果按 TypeScript 树摘要研究配置记录。

对采用 SubEM 的原生 MemOS 开发配对，`merge_memoryagentbench_shards.py` 的 `regrade` 可在复判时统计参考字面覆盖。完整运行回执可通过 `--development-screen --regrade … --memos-reference … --reference-coverage` 使用。独立生成的配对先核验原候选归档和装配，再用 `regrade` 核对两侧入模正文。覆盖分析区分历史中的参考字面和题面已提供的字面，判分沿用原生口径。

## 分析向量耗时与重排深度

启用计时的回执会在 `recall_timing_ms` 中分别记录 `vector.probe`、`vector.embedding`、`vector.search` 和 `ranking`。中文报告按请求汇总各阶段的 P50、P95 和 P99。向量通道总耗时已包含前三项，各通道可能并行，不能把所有列相加。没有计时的旧回执无法反推这些耗时。

以下命令在仓库根目录使用已准备的评估环境执行。第一条命令以固定种子在临时库测试 SQLite 检索，分别运行 Python Float64、NumPy Float64 和 NumPy Float32。输出包括向量净字节数、延迟、相同名次序列的查询数和共同候选的最大分差。时间包含授权筛选、读取、余弦打分和候选构造，不含编码、重排和答题。

```bash
export PYTHONPATH=src:benchmarks:.
EVAL_ROOT="$HOME/best-memory-eval"
"$EVAL_ROOT/venv/bin/python" benchmarks/benchmark_vectors.py --sizes 1000 5000 10000 --dimension 1792 --queries 10

# RUN 为含 summary.json、longmemeval-s.json 和 tasks/ 的已完成开发运行目录
"$EVAL_ROOT/venv/bin/python" benchmarks/replay_rerank_depth.py "$RUN" \
  "$EVAL_ROOT/data/longmemeval-official/longmemeval_s_cleaned.json"
```

第二条命令只读共享 Advanced 的 LongMemEval-S 开发归档。它核对数据和回执摘要、逐题上下文及 160 条重排记录。只处理能完整复原原始排序的单轮请求。以双方判分有效且有标注的题为统计范围，保持原模型的相对顺序，分别重排初排前 20、40、80、160 条，其余候选保持初排顺序。输出直接命中的标注消息数和集齐全部标注的题数。该回放假设缩小批次不改变模型相对顺序，未重跑模型，无法衡量实际延迟、最终证据交付或答题准确率。

## 评估协议

[统一实验装配的开发对照](advanced.md)记录 PersonaMem-v2、AgentMemoryBench ALFWorld、分层交付消融与原生重放。

日常改动从[分级评估入口](evaluation-tiers.md)开始。直接运行 `benchmarks/evaluate.py` 时默认 L3，单项小样使用 L2。扩大验证用 Quick，明显改善后用 Standard 复查。完整验收另走 Full 与独立验证协议。

当前统一版本见[产品能力榜、命令和准入条件](product-baseline.md)。开发档的 `official_persona.py` 支持 Advanced 及自定义装配。下文各旧轮次属于[研究记录](research-archive.md)，按各自提交复现。

[统一远程配对协议](omni-protocol.md) 记录官方数据与运行器版本、冻结面板、模型配置、独立留出和各基准的原生接入方式。已完成的开发轮次报告集中在下表。

| 基准 | 已完成配对报告 |
| --- | --- |
| OmniMemEval PersonaMem-v2 | [推荐版与 Maasv 公开上下文同题重答](omni-persona-maasv-public-dev-v1-report.md)，120 位已暴露开发用户，每人一题 |
| OmniMemEval 全量公开集研究复测 | [LoCoMo 重排对 cachly](omni-locomo-cachly-public-full-v1-report.md)，1,499/1,540 对共同有效 · [LongMemEval-S 混合召回对 Maasv](omni-longmemeval-s-maasv-public-full-v1-report.md)，490/500 对共同有效 |
| OmniMemEval LoCoMo | [全文与混合召回](omni-locomo-dev-v1-report.md) · [混合召回与窗口形成](omni-locomo-dev-v2-report.md) · [交叉编码器重排](omni-locomo-rerank-dev-v3-report.md) · [邻近证据召回](omni-locomo-neighborhood-dev-v4-report.md) · [EverOS 原生产品对照](omni-locomo-everos-dev-v1-report.md) |
| AgentMemoryBench LoCoMo | [第一轮](agentbench-native-v1-report.md) · [顺序窗口](agentbench-native-v2-report.md) · [统一预算复验](agentbench-native-v3-report.md) |
| AgentMemoryBench DBBench | [原生数据库第一轮](agentbench-db-native-v1-report.md) · [原生 SkillNudge 对照](agentbench-db-skillnudge-dev-v4-report.md) · [均衡开发与技能回放](agentbench-db-ranked-balanced-dev-report.md) · [均衡留出复测](agentbench-db-ranked-balanced-holdout-report.md) |
| MemoryAgentBench | [官方 EventQA 配对基线](memoryagentbench-eventqa-dev-v1-report.md) · [完整来源召回](memoryagentbench-eventqa-dev-v2-report.md) · [独立留出及跨任务迁移](memoryagentbench-transfer-v1-report.md) |
| MemoryArena 渐进搜索 | [区间召回与 BM25 的开发复测](memoryarena-search-spans-dev-report.md)，108/110 组共同有效，旧答案提取规则与官方不同 |

[独立留出验证](native-holdout-20261212.md) 汇总 MemoryArena 旅行、AgentMemoryBench ALFWorld 和常规 Shell OS 的原生配对及回执指纹。

[ALFWorld 分层整理](agentbench-alfworld-layered-dev-v1-report.md) 记录自动修订次数与 120 个游戏的配对表现。

[操作示例迁移](omni-protocol.md#alfworld-操作示例迁移)说明如何在 ALFWorld 重用 [DBBench 的操作示例策略](omni-protocol.md#用已完成操作补充技能)，区分离线供给检查、六题接入预检和按场景隔离的配对评估。

## 历史小样评估

启动 `smoke.py` 时提供官方 PersonaMem-v2 数据目录、对应的 32K 历史指纹清单和 AgentMemoryBench 官方仓库。生成模型及 API 地址由参数指定，凭据由 `BEST_MEMORY_API_KEY` 或终端密码输入提供。

评测先依据固定哈希顺序选题。引擎只有授权历史和原问题，四选一选项在最后回答才加入。PersonaMem-v2 沿用参考评测的稳定选项顺序，按字母评分。AgentMemoryBench 使用官方 LoCoMo0 的逐题在线可见历史范围、官方系统提示及 LLM 评判提示。相同模型和输入历史比较内存引擎与全上下文。小样用于接口及诊断，不是完整官方模式的排名。

## 2026-12-10 第一轮

冻结数据指纹：

- PersonaMem CSV `95f2a8a324aab7baf2af937feae12731369e2abf7cad5ab3e170594cb25a3e52`
- PersonaMem 历史与选项清单 `aeeb48ff09aee903dcaad210989fae3ebc7c2d15f98c81792863d6f885026fc3`
- AgentMemoryBench LoCoMo0 `6dd7f95b0220b38ec03175cd19b2f6f3422c3bfe3802dd07f0e43b8bdd27cb61`

模型为 qwen38_27b_junlian_tp4，temperature=0，关闭思考；LoCoMo 裁判使用同一模型。默认内存 SQLite + FTS5 + 原话经历，未启用模型提炼或稠密向量，召回预算 12,000 字符、最多 40 个证据。

| 基准 | 小样 | best-memory | 全上下文 | 召回 P50 | 回答 P50（引擎／全上下文） |
| --- | --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 用户 534，题 16/21/8/3 | 1/4 | 1/4 | 35.5 ms | 0.628 / 1.632 s |
| AgentMemoryBench LoCoMo0 | 题 16/6/49/135，四类各一题 | 1/4 | 2/4 | 21.6 ms | 0.449 / 0.890 s |

两组每题均完成有效评分。Python 引擎已接通小样流程；这批结果没有证明精度领先。回执保存在本地 `results/smoke-v1.json`，包含逐题预测和判分结果；不提交完整对话历史。

```sh
python -m pip install -e '.[evaluation]'
python benchmarks/smoke.py --persona /path/to/PersonaMem-v2 \
    --ledger /path/to/persona-input-ledger.json \
    --agentbench /path/to/AgentMemoryBench --output results/smoke.json \
    --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --count 4
```

## 第二轮：官方 LoCoMo 评分口径和邻近证据插件

仍使用第一轮的 8 道固定题及同模型，保持历史和题序。LoCoMo 采用官方逐会话渲染和答案归一化，按每个可接受金标单独判分并取最佳，额外报告 F1 和 unigram BLEU。第一轮 LoCoMo 使用了列表形式金标，属于初始适配评分，不和第二轮直接做严格消融比较。PersonaMem 两轮采用相同题集和字母判分。

本轮记忆引擎启用同会话邻近原话展开插件；向量与模型提炼未启用。

| 基准 | best-memory | 全上下文 | 召回 P50 | 回答 P50（引擎／全上下文） |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 2/4 | 1/4 | 33.4 ms | 0.561 / 0.941 s |
| AgentMemoryBench LoCoMo0 | 1/4 | 2/4 | 28.7 ms | 0.433 / 0.771 s |

LoCoMo F1 0.185 / 0.274，BLEU 0.089 / 0.183。各组均有完整 4/4 有效评分。原始回执 `results/smoke-v2.json`，运行参数在上面的命令增加 `--profile adjacent`。这次仅验证公开数据的小样问答，不代表 AgentMemoryBench 全部任务与模式的结果。

## 独立留出小样

固定新种子 `smoke-holdout`，使用与第二轮相同的邻近证据配置。PersonaMem 用户 30，题 4/7/14/6；LoCoMo0 题 30/25/61/127。与第二轮的用户和题目不重叠。

| 基准 | best-memory | 全上下文 | 召回 P50 | 回答 P50（引擎／全上下文） |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 2/4 | 3/4 | 40.2 ms | 0.559 / 1.503 s |
| AgentMemoryBench LoCoMo0 | 2/4 | 2/4 | 39.5 ms | 0.439 / 0.748 s |

LoCoMo F1 与 BLEU 两组均为 0.25。全部有效评分，回执 `results/smoke-holdout.json`。第二轮与留出合计每个基准 8 道不同题：PersonaMem 4/8 对 4/8，LoCoMo 3/8 对 4/8。

另使用相同模型对两条合成报告偏好及流程事件执行即时 Reviewer 和 Curator，实际发布 2 条经历、2 条知识和 1 条技能，召回包含有父证据的相关条目。这项是功能冒烟，不计入 benchmark 成绩。

## 2026-12-10 扩大评估：开发集 240 道题

固定种子 `best-memory-dev-v1`，PersonaMem-v2 从 200 用户、5,000 题中按哈希抽取 120 题（92 位用户）；AgentMemoryBench LoCoMo 从官方 10 段会话的四类题中抽取 120 题。每题使用官方可见历史范围，答案与分类均不参与记忆形成或检索。选项在最终生成阶段提供。三轮分别完成 240/240 个有效配对结果，模型仍使用 qwen38_27b_junlian_tp4，temperature=0、关闭思考，LoCoMo 同模型裁判。

| 召回策略 | PersonaMem-v2 | LoCoMo | Persona 召回 P50 | LoCoMo 召回 P50 |
| --- | ---: | ---: | ---: | ---: |
| 全上下文参照 | 42/120 (35.0%) | 93/120 (77.5%) | — | — |
| FTS + 邻近来源（12,000 字符，40 条） | 49/120 (40.8%) | 79/120 (65.8%) | 43 ms | 45 ms |
| 模型查询扩展 + 模型重排 + 邻近（同预算） | 57/120 (47.5%) | 81/120 (67.5%) | 3.13 s | 3.00 s |
| 全文 + 索引来源时间序列（90,000 字符，400 条） | 52/120 (43.3%) | 93/120 (77.5%) | 64 ms | 79 ms |

后两轮候选分别使用时间顺序组织输出。时间序列方案在原证据前呈现前 20 条高分候选供生成参考，因此其实际发送给模型的字符数可能超过引擎召回预算。已完成的这三轮针对相同开发集，不能推断独立留出集的表现。公开对标参照 [Reglos v2](https://arxiv.org/html/2611.06049v2) 同 Qwen3.8-27B、关闭推理的 PersonaMem-v2 67.7%、LoCoMo 87.2%；论文的题集划分、形成和嵌入服务与当前抽样有差异，本轮未达到这些公开分数。AgentMemoryBench 其余五个交互任务与模式仍待正式覆盖。

原始回执保留在本地 `results/`（Git 忽略），逐题预测有模型答复和评分，不复制完整对话。

| 回执 | SHA256 |
| --- | --- |
| dev-120-adjacent.json | b04cdd9b1329dd58635ef4464efed5672f9ca5abbdf1487e3ccc95c0a9257c69 |
| dev-120-model.json | 31bfe93c0395bf177854b7e9a49534d54726102d3ff3fa302868106a57508c53 |
| dev-120-timeline.json | 07a0a0611883a4c4af8c1578a993fc659200ecebd357b25c9e06758b56e8aff3 |

### 扩大评估入口

```sh
python benchmarks/compare.py --persona /path/to/PersonaMem-v2 \
    --ledger /path/to/persona-input-ledger.json \
    --agentbench /path/to/AgentMemoryBench \
    --output results/dev-120.json --base-url "$MODEL_ENDPOINT" \
    --model "$MODEL_NAME" --count 120 --seed best-memory-dev-v1 \
    --profile model --concurrency 3
```

每道题完成后原子保存回执，重跑同协议跳过有效题。使用 `--reuse-baseline` 可以复用相同题集、固定数据指纹与模型的已评分全上下文结果。`--exclude-panel results/dev-120.json` 可基于不同种子选择 PersonaMem 未出现过的用户、LoCoMo 未出现过的题；LoCoMo 的会话仍来自官方十段会话。启用稠密通道时使用 `--profile dense --embedding-dir /path/to/multilingual-e5-small`，该目录需含冻结的 tokenizer、ONNX 权重和文件指纹清单，环境安装 numpy、onnxruntime、tokenizers。历史试验曾增加双阶段答题分析，当前评估入口固定原始回答提示和模型生成参数。失败或超时题保留错误回执，只有二元有效评分计入共同有效题。

### 后续候选与独立留出

长时间停滞的两个诊断保留原回执。初始稠密 E5 方案在 31 个已出回执中有 26 个共同有效（5 个候选模型网关错误），初始 hybrid + thinking 方案 18 个出回执中有 11 个共同有效（含 500、超时和空生成内容）。主动结束这两个进程，未将其计为完整评估轮次。后续 E5 缩短长文本截断到 256 token，并按长度分批降低 padding 开销；双阶段分析使用关闭 thinking 的显式证据分析输出，减少因模型响应无正文导致的失败。

会话窗口候选通过公开的 `publish` 接口保存角色、日期及原始消息版本引用，窗口大小 6、步长 4，原消息依旧保存为 Source。该形成方案在达到可靠评估结果前仅用于实验。

模型笔记候选使用 `--profile notes --personas 20 --seed best-memory-formation-dev-v1`。在写入原话后对授权历史按 24,000 字符分批形成最多 16 条事实笔记，每条都携带真实来源版本引用，通过 `publish` 进入语义库；召回使用全文和来源证据展开。模型只接收历史，不接收评测题目、选项与判分。该配置下抽取 20 位用户中的 120 题以减少重复训练开销，同时仍从全部 LoCoMo 会话抽取 120 题。形成错误保留为对应组的无效结果。该形成方式仅作为实验候选。

独立留出种子 `best-memory-holdout-v1` 使用 `--exclude-panel results/dev-120-adjacent.json`，已程序化核对 PersonaMem 73 位用户无重叠、LoCoMo 120 道题无重叠。LoCoMo 仍沿用官方同十段历史，后续需要更完整的模式评估。开发集中窗口策略的全上下文重新生成，个别答案不同于首轮模型输出，因此仍按本轮配对值报告。

| 评估面板与方案 | PersonaMem-v2 | 同轮参照 | LoCoMo | 同轮参照 |
| --- | ---: | ---: | ---: | ---: |
| 开发集，会话窗口（24K 字符，60 条） | 47/120 (39.2%) | 44/120 (36.7%) | 85/120 (70.8%) | 93/120 (77.5%) |
| 独立留出，索引来源时间序列（90K 字符，400 条） | 62/120 (51.7%) | 53/120 (44.2%) | 91/120 (75.8%) | 91/120 (75.8%) |

完整共同有效题均为 240。窗口回执 `dev-120-windows.json` SHA256 `a379c71f3d7aa1c60f57add43d8b64415116d2cbc724989c26d2cd078cb7a6a5`，留出回执 `holdout-120-timeline.json` SHA256 `9fbf14d56a533ff095e7411ba2b441d75236a9ee15b1ee6134132a2e856f1b37`。留出结果尚未达到公开参照分数。继续进行笔记提炼实验。


### 防过拟合的评估约定

按用户最新目标明确冻结回答提示与评分规则。候选只能通过通用记忆形成、召回及证据组织改变注入内容，检索只使用原问题，形成只使用可见历史，保留的选项只在最终生成时提供。禁止针对题型路由、利用正确答案反向搜索、在验证集上调整提示或选择超参数；公开开发集用于方案决策，冻结配置后使用互斥的用户/题目留出集检验。先前尝试的双阶段回答分析（第二版 63 个有效配对）已停止并移除入口，历史回执保留，所有双阶段答题试验排除在候选选择和 SOTA 验收之外。

官方 PersonaMem-v2 验证拆分：`val.csv` 与 `benchmark.csv` 有 1 个共同用户。使用 `python benchmarks/prepare_persona_ledger.py --persona /path/to/PersonaMem-v2 --output results/official-val-ledger.json` 可从当前本地 32K 历史快照构造验证清单，排除所有 benchmark 用户。当前冻结得到 44 位验证专属用户、136 道题。后续开发评估使用 `--persona-split val --ledger results/official-val-ledger.json --count 120`；正式 benchmark 留出排除之前已用作开发、留出和形成诊断的用户。LoCoMo 可重复传入 `--exclude-panel` 排除已使用的题目。

AgentMemoryBench 官方 LoCoMo 入口：

```sh
python benchmarks/official_locomo.py --agentbench /path/to/AgentMemoryBench \
  --output results/official-locomo-120.json --base-url "$MODEL_ENDPOINT" \
  --model "$MODEL_NAME" --count 120 \
  --exclude results/dev-120-adjacent.json --exclude results/holdout-120-timeline.json
```

该脚本调用原仓库的 `LocomoBaseTask.sync_start_sample` 和 `LocomoSessionWrapper`，原样使用官方系统提示、答案提取和评分函数。模型配置从运行参数及凭据输入注入，避免写入上游 YAML。两臂分别接入 `AgentMemoryBenchMemory` 与官方无记忆全历史路径，确保查询可见的会话范围一致。它是官方 LoCoMo 本地 Task/Session 路线，尚非使用 Controller 和全部交互任务的完整 runner。评分故障超过重试预算时记为无效，避免将网关异常计为答错。

官方 Task/Session 路线已完整跑通。种子 `official-locomo-v1` 排除了前面开发与留出面板的 240 道 LoCoMo 题，另抽 120 道官方题，两臂均得到 120 个有效评分。best-memory 82/120 (68.3%)，官方全历史同模型 82/120 (68.3%)。新面板与之前不同，不能把绝对分数差当作同题回归。这是直接调用官方任务评价逻辑的完整 120 题结果，仍未达到公开参照。原回执 `official-locomo-120.json`，SHA256 `29a66d4309bd42fd6c5c8803c1f8bb883f60ac4ab3374f3e3af6f2ffb190a94a`。

新的无生成提示重排候选 `cross-encoder` 使用预训练 BGE 交叉编码器，通过 `PairScorer` 在已获准的候选中计算 query/document 相关性，输出原证据引用。指定 `--reranker-dir /path/to/bge-reranker-base`，该目录保存带指纹的 ONNX 和 tokenizer 资产。候选与基准使用同一固定回答模型、提示及评分；验证数据为官方 PersonaMem-v2 val-only 面板。

初版模型笔记诊断在形成环节出现了 53 次逐题 JSONDecodeError（同一历史组失败会影响多道题），计划 240 题中已出回执 177 题。Persona 共同有效 102 题，候选与参照均为 41/102；LoCoMo 仅 22 个有效配对，候选 17/22、参照 15/22，此分母不足以评价方案。试验已结束，回执 `formation-120-notes.json` SHA256 `bcb7b91bfade66fc33fe828c12f47c57d54b0eabfb37f14dd31e8895bb1c2d98`。已验证现有 Qwen 网关支持 JSON object 结构化输出，下一轮专门修复形成输出格式并扩大输出容量，保持笔记形成任务和最终回答提示固定。在官方 val-only Persona 面板与固定 LoCoMo 开发面板重跑，避免继续利用 benchmark 问题挑选策略。

从当前官方验证面板起，回执额外记录候选实际注入证据的 source_refs 与 direct_source_refs。评估结束后可独立运行 `benchmarks/coverage.py --receipt ... --persona ... --ledger ... --agentbench ...`，只在 val-only Persona 和固定开发 LoCoMo 面板上计算来源证据覆盖率。Persona 的来源映射只使用可唯一匹配到原话的官方片段；LoCoMo 使用官方 evidence ID。这个工具不在运行时构造或召回路径中，不读取或影响模型的答案生成。

稠密召回 E5 第二轮在形成诊断面板已完成。Persona 119 个共同有效配对（1 个候选超时），44/119 (37.0%) 对参照 50/119 (42.0%)；LoCoMo 120 个共同有效配对，73/120 (60.8%) 对参照 85/120 (70.8%)。此次稠密编码加模型排序未超过全历史参照，继续保留为可选插件，暂不采用为默认。回执 `formation-120-dense-v2.json` SHA256 `637b2c4cb7ea4799484ff067ec70be927a98bb9e775c73f90b50d7d8fcbe2719`。

新增结构化邻域候选 `--profile neighborhood --budget 36000 --limit 80`，使用 FTS、索引来源和同会话相邻补充，通过 `NeighborhoodRanker` 优先选择相关锚点及已核验的相邻原话。禁用逐条重复的经历派生，以减少来源重复项。模型与答题提示、评分器均沿用固定协议。调参只在 `--persona-split val --ledger results/official-val-ledger.json --seed best-memory-val-v1 --locomo-panel results/dev-120-adjacent.json` 面板执行。

### 官方验证集的首轮收敛结果

固定 44 位 val-only 用户中的 120 道题，以及此前冻结的 120 道 LoCoMo 开发题。所有下表项均为 240/240 个有效配对，回答和判分条件与之前相同。交叉编码器一轮重新生成了全历史参照；邻域和完整正文方案复用已验证的相同题目参照。

| 候选 | PersonaMem-v2 | 同轮参照 | LoCoMo | 同轮参照 |
| --- | ---: | ---: | ---: | ---: |
| 时间序列（90K 字符，400 条） | 48/120 | 48/120 | 94/120 | 93/120 |
| BGE 交叉编码器 | 48/120 | 47/120 | 88/120 | 93/120 |
| 邻域排序（36K 字符，80 条） | 49/120 | 48/120 | 94/120 | 93/120 |
| 完整正文（180K 字符，400 条） | 42/120 | 48/120 | 94/120 | 93/120 |

覆盖率以可唯一映射的 107 道 Persona 验证题和全部 120 道 LoCoMo 开发题计算。时间序列在两者上的来源覆盖率分别为 49.5% 和 98.7%；邻域排序为 16.8% 和 91.9%；完整正文达到 100% 和 98.7%。在 Persona 上增加正文覆盖没有提高准确率，说明还需改善证据有效利用和回答模型能力。当前结果不足以证明任何方案达到 SOTA。

| 本地回执 | SHA256 |
| --- | --- |
| val-120-timeline.json | 4f8ee40a65e4adf0cd5d90cd41e52132affe8fd42504fb3d8d8c39f7a15d0d11 |
| val-120-cross-encoder.json | 7f4dcfd03b79b75cd6493a7053ce35ac166feb88f490b38128d4b77d4bfc1c02 |
| val-120-neighborhood.json | 5304192609e83ac96f4456dd0f7c26a41be64e4b6db50cd50feef18551cf4768 |
| val-120-timeline-full-budget.json | 0c90d3384c394e3028b1277cb068f8c4609204caa21bc63d0186bdd19f4c1ab0 |

另起独立模型设置实验，用 `--answer-thinking --answer-max-tokens 8192` 对两臂同时启用生成模型原生 thinking，生成提示保持固定，召回和裁判仍使用关闭 thinking 的原模型配置。不同生成设置的回执不允许复用为相同答题基线。该实验不属于提示调优。

### Mem0 OSS 同环境产品对照

使用单独 Python 3.12 评估环境安装 `mem0ai==2.2.1`，通过真实 Memory.add 和 Memory.search 接入。Mem0 用户隔离空间分别使用本地内存 Qdrant 与内存 SQLite，原生事实提炼提示、更新及混合检索算法保持默认。本地注入与既有稠密实验相同的 multilingual-e5-small ONNX、Qdrant/bm25 官方固定资产（revision `22b8d2af71a76161e18dd432d2cee0eefa66e412`）以及 spaCy en_core_web_sm 3.8.0，模型回调统一使用当前 Qwen 网关配置。公开数据按 24K 字符分批形成，LoCoMo 仅增量写入当前可见历史。无云端 Mem0 账号、无定制 Memory prompt。具体依赖版本、资产指纹和基线回执哈希记录于输出协议。

```sh
uv venv results/mem0-env --python 3.12
uv pip install --python results/mem0-env/bin/python 'mem0ai==2.2.1' numpy onnxruntime tokenizers openai socksio spacy fastembed
uv pip install --python results/mem0-env/bin/python 'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl'
PYTHONPATH=src results/mem0-env/bin/python benchmarks/mem0_compare.py \
  --persona /path/to/PersonaMem-v2 --ledger results/official-val-ledger.json \
  --agentbench /path/to/AgentMemoryBench --persona-split val \
  --locomo-panel results/dev-120-adjacent.json --seed best-memory-val-v1 \
  --baseline results/val-120-timeline.json --output results/val-120-mem0-oss.json \
  --embedding-dir /path/to/multilingual-e5-small --bm25-dir /path/to/pinned/bm25 \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --count 120
```

BM25 目录包含固定版本的 config.json、english.txt 和记录 repo、revision 与文件 SHA256 的 manifest.json。模型凭据从运行环境或交互输入读取。AgentMemoryBench 论文 Table 3 的原始 LoCoMo0–3 指标使用 Qwen3.5-27B、GPT-4o-mini 辅助与 Qwen3-14B 裁判，模型和题集与当前环境有差异。因此此处另运行真实开源产品配对，不直接比较跨模型论文百分比。

### 批量 Reviewer 与稠密时间线候选

`--profile batch-notes --budget 24000 --limit 60` 使用生产 `BatchModelReviewer` 和 `SourceLineageExpander`，按来源事件批量形成带来源版本的经历。原型在前 9 道验证题全部发生形成错误，已提前终止，零个有效配对。回执 `val-120-batch-notes.json` SHA256 `aa8451e700ebde0676cb6099e288e12388d8dd2d55820c524b8d613df279101d`。只检查形成输入及模型输出结构，确认 Qwen 的 JSON object 模式会产生字符串类型的 `notes` 和另外的数组字段。改用明确的 JSON Schema 后，真实回执通过结构约束，但可能包含无法核实的独立主体或引用。新版保留通过原文校验的笔记，淘汰无使用限制的独立无效笔记；结构错误及未核实的使用限制会中止本批，游标保持不变以便重试。新回执使用 `val-120-batch-notes-v2.json`，仍使用同一官方 val-only 验证面板、LoCoMo 开发面板和固定全历史参照。

`--profile semantic-timeline --embedding-dir /path/to/bge-m3 --budget 90000 --limit 400` 使用冻结的 BGE-M3 稠密编码器（`onnx-community/bge-m3-ONNX` revision `25b9af8e87a38eb120cfe87125383677b9cd309e`）、首 token 池化和 L2 归一化。向量、SQLite 全文与来源索引经过 RRF 融合，保留原始来源版本并补充相邻对话证据。该候选沿用时间线证据呈现和回答协议，没有额外的模型检索提示。其模型资产及评估面板指纹写入回执。

### Mem0 OSS 配对结果

完整 240 道计划题均已出回执。239 个共同有效配对，其中 LoCoMo 有 1 个 Mem0 模型调用超时。以下仅统计三臂都有有效评分的题。

| 面板 | 有效题 | best-memory 时间线 | Mem0 OSS 2.2.1 | 全历史 |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 val-only | 120 | 48 (40.0%) | 56 (46.7%) | 48 (40.0%) |
| LoCoMo 开发 | 119 | 93 (78.2%) | 72 (60.5%) | 92 (77.3%) |

Persona 的 best-memory 对 Mem0 有 11 道独赢、19 道独输，LoCoMo 有 28 道独赢、7 道独输。使用同一生成模型、原始回答协议和固定题目，两者擅长的记忆任务仍有差异。Persona 形成策略需继续改进；此开发面板比较尚不足以宣称 SOTA。完整回执 `val-120-mem0-oss.json` SHA256 `d2d36a47e311e54e2f495ca8dc8f195d4e32ed8e8df606e6493c83d3b869851c`。

结构化输出第二版提前结束，共 6 条回执、3 个有效配对（候选 0/3、全历史 2/3），SHA256 `c946e7192f35ab76ccd2e7e464d4da5af6b308ba92fdb2dd06306b8b283ec4be`。模型输出中的使用限制主体可能脱离来源的规范身份，因此第三版根据已核实的请求原文所属来源说话者确定限制主体，保留原有逐字证据和游标约束。此修改来自形成协议故障诊断，未读取题目正确答案。第三版重新执行同一固定评估面板，单独保存 `val-120-batch-notes-v3.json`。

早期实验笔记 `notes` 的 JSON object 复测完成，237 个共同有效配对。Persona 117 道有效题，候选 50/117、参照 46/117，3 道形成 TypeError；LoCoMo 120 道有效题，候选 80/120、参照 93/120。整体得失表明单纯增加模型笔记并未形成通用改进。回执 `val-120-notes-v2.json` SHA256 `227e9e7b9158915ea837e76484b132a17def6cb2560c678df40b9793fdf9666a`。

批量形成第三版因前 23 道中 14 道形成异常提前结束，9 道有效配对候选 2/9、参照 4/9。回执 `val-120-batch-notes-v3.json` SHA256 `1867c9bb6a685b1eb8fdff8a3269947b26335691945b8ee69dd294e61343397b`。故障诊断确认已经逐字核实的使用限制引用可能不在一般笔记的证据数组内。后续版本将此限制独立形成原始请求经历，只引用经过逐字校验的限制来源，常规笔记仍需全部直接证据。第四版用 `val-120-batch-notes-v4.json` 重新评估相同冻结面板。形成失败不会计为有效答案或被隐式降级为另一配置。

新候选 `--profile chunked-timeline --embedding-dir /path/to/multilingual-e5-small --budget 90000 --limit 400`。用通用重叠字符分块（800 字符、160 重叠）建立来源向量索引，保留 RRF 命中区间并由引擎核验和返回实际原文片段。底层结构避免整条长正文因编码器截断而丢失后部信息；证据预算计算使用实际返回片段，保留完整来源版本用于引用。沿用同一固定题集和回答协议。回执新增 `direct_source_spans`，来源级覆盖率仍表示命中的来源引用，涉及分块时须结合区间理解其内容覆盖。

### 交互任务 ALFWorld 接入

原生动作回执按局和评估臂保留脱敏请求摘要、实际返回模型、准入等待和 HTTP 耗时。传输失败及重试各占一条请求，终局按官方环境判分。统一入口分别输出动作收件数和准入等待、HTTP 与整局交互的 P50/P95/P99。离线复核按冻结提示摘要、模型参数、动作轨迹和尝试次数验证回执。这里的 HTTP 耗时覆盖完成响应，首 Token 仍需流式测量。

启用执行记忆的 SDK 装配从原生工具返回和环境动作日志配对实际命令，并通过 `ExecutionMemory.complete(..., execution_receipts=...)` 在局后形成中传递已确认操作。模型提议和工具返回继续保留。工具调用 ID、原生轮次、提议参数和实际观察前缀必须相符。每局回执记录已确认操作数，独立原生重放重新核对。该协议仍以整局环境结果判断成败。

使用 AgentMemoryBench `9dfda8dede15bf16518524e4614ed89344795413` 的官方 `ALFWorld.sync_start_sample` 与原始 `alfworld.yaml` 工具定义。官方容器运行 Python 3.9，best-memory 宿主使用 Python ≥3.11，通过 NDJSON Session 转发原始工具调用和环境反馈。在线模式冻结 `new_std` 的 109 个官方样本以及执行顺序，每道题分别重开官方环境，候选与无记忆参照共享生成模型和工具配置。候选只在配对完成后接受自己的成功轨迹，将原始用户任务、模型工具调用和环境反馈按步骤保存为来源版本，并发布引用全部步骤的完整成功经历。回执保存轨迹以支持按前缀重放、恢复在线状态。

默认 hybrid 只使用成功轨迹。显式设置 `--memory-profile trajectory-feedback --baseline skill_nudge --formation-max-tokens 4096` 后，两边都在同题两次判分完成后各自学习自己的环境反馈。开发用 `--split train_valid --count 120`，留出用 `--split new_std --count 109 --training-receipt <完整开发回执>`，留出阶段只读冻结状态。使用 `--allow-revisions` 或 `--no-allow-revisions` 决定是否允许修订同层目标。两种配置应从空库分别运行。

从 `6b12213` 起，评测程序在每一侧得到原生判分后原子保存 `pending`，每侧的 `history` 和 `native` 记录原始会话与官方结果。在线记忆形成结束后才并入 `rows`。中断后用相同提交、参数和输出路径恢复，程序核验状态指纹、协议、题序与待完成的侧别，只重新执行未取得结果的游戏。若整理时失败，已完成前缀按请求指纹重放，当前题重新整理。未提交的模型响应可能变化。留出拒绝含未整理游戏的训练回执。旧报告请用报告中的提交重放。

2026-12-12，`9f77bf7` 的 `alfworld-feedback-revisable-dev-v2.json` 在第 72 题整理时因操作与替换目标不一致中断。按原协议恢复后再次中断，两份 71 题文件的 SHA-256 均为 `b594e82b893bb75affbc66cef5d52ef3ae8f14550a5b92f009476b525fc1fc3d`，不纳入正式比较。`642b235` 通过生成约束限制操作和可引用的下标，从空库启动 `alfworld-feedback-revisable-dev-v3.json`。该轮沿用旧回执格式，和 v2 的协议仅 engine_tree_sha 不同。新断点协议在 14 上通过模拟第二侧中断、整理失败与篡改快照的恢复验证。

官方 Dockerfile 依赖 ALFWorld `a5d3476e65e3effc2ac9b7f2493979ba6794e2a6` 和 release `0.2.2` 的三个 `json_2.1.1_*.zip` 归档。网络受限时可把该 commit 的 codeload tarball 保存为 `source-a5d3476.tar.gz`，将三个官方下载归档放到同目录。并准备官方依赖中两个 GitHub 分支的归档，具体固定版本见下文。脚本核对所有固定 SHA256 后重建构建上下文。

```sh
python benchmarks/prepare_alfworld_worker.py --upstream /path/to/AgentMemoryBench \
  --assets results/alfworld-assets --output results/alfworld-build
(cd results/alfworld-build && docker-buildx build --load -t best-memory-eval/alfworld:official-local .)
PYTHONPATH=src python benchmarks/official_alfworld.py \
  --agentbench /path/to/AgentMemoryBench --assets-manifest results/alfworld-build/assets-manifest.json \
  --worker-image best-memory-eval/alfworld:official-local --output results/official-alfworld-109.json \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --count 109
```

已验证官方归档的 SHA256 与构建上下文可复现，真实 Qwen 网关支持原生函数工具调用，模拟 Session 的工具请求、观察反馈与成功轨迹已通过真实 best-memory 召回验证。真实 ALFWorld 容器构建和正式任务评估仍在进行，暂未产生 ALFWorld 结果。

远程主机也可使用隔离的 Linux Python 3.9 虚拟环境运行原生 ALFWorld worker。当依赖按上述官方版本与约束安装完成、三个官方数据归档已经解压至构建上下文的 `data/alfworld` 后，将运行参数中的 `--worker-image` 替换为 `--worker-python /path/to/venv/bin/python --worker-root /path/to/alfworld-build`。运行器核对实际 worker 中的官方任务、配置、提示和任务索引文件，并记录解释器 SHA256、实际 Python、平台及 Python 依赖版本。容器与原生虚拟环境分别使用独立回执，且每个配对的两臂都使用同一个环境。

原生 ALFWorld 开发轮可用统一入口比较 Advanced 和 SkillNudge。`ALFWORLD_ROOT` 与 `AUXILIARY_TOML` 设为评估主机上的绝对路径。先加 `--prepare-only` 核对资产，再使用下面的命令执行三局连续开发前缀。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --root "$ALFWORLD_ROOT" --panels alfworld --tier l2-3 \
  --candidate-preset qwen38-27b --auxiliary-config "$AUXILIARY_TOML" \
  --jobs 1
```

Advanced 通过正式 SDK 使用共享向量与重排服务。默认原生 SkillNudge 关闭 few-shot，由同一 Qwen 网关提供模型能力。运行器分别记录 Advanced 交互期间和交互结束后更新期间的辅助服务收件，并验证 SkillNudge 的生成响应模型。可传 `--generation-gate "$GATE"` 复用评估机已初始化的共享限流目录，两臂的动作与记忆请求同时受该目录的在途上限约束。前缀第一局使用空记忆，后续各臂仅接收各自已经完成的交互和原生奖励。

同一命令可加 `--alfworld-baseline stream_icl` 或 `--alfworld-baseline skill_nudge_stream_icl`，并将档位改为 `--tier standard`，从空状态运行 20 局连续前缀。两种对照均使用 Advanced 的 Conan 向量服务，复用固定上游的 FAISS L2 检索、排序、示例格式和提示注入。组合对照沿用最多 3 个技能、2 个示例。原生对照没有重排阶段，Advanced 继续用 alime。准备目录须在 `dbbench-skillnudge-deps/` 提供与运行解释器兼容的 `faiss-cpu`，预检会加载它。报告分别列向量入库、召回示例和有实际注入的局数。这是共享模型下的原生策略复跑，公开论文成绩按原模型和协议单列。

将档位改为 `--tier dev-pool` 可执行 120 局公开开发前缀。运行期间可用原生回放核对已提交的配对。以下命令在评估主机的同版本检出执行，`B` 是评估根目录，`RUN` 是运行回执的 `run` 目录，`AUDIT` 是独立复核目录。

```bash
PYTHONPATH=src:benchmarks "$B/venv/bin/python" -P benchmarks/replay_alfworld.py \
  --agentbench "$ALFWORLD_ROOT/upstream/AgentMemoryBench" \
  --assets-manifest "$ALFWORLD_ROOT/assets/alfworld-build-native-v2/assets-manifest.json" \
  --worker-python "$ALFWORLD_ROOT/assets/alfworld-native-python39/venv/bin/python" \
  --worker-root "$ALFWORLD_ROOT/assets/alfworld-native-python39/worker" \
  --receipt "$RUN/alfworld.json" --completed-prefix --output "$AUDIT/prefix.json"
```

复核校验快照指纹、冻结题序、原生观察、动作和奖励。正在处理且还未提交记忆的一局不会计分。报告记录计划局数、共同有效数和快照摘要。此选项仅用于在线公开开发批次。省略它可按原流程复核完整批次。

连续开发复验可将官方 Advanced 与另一个候选装配分别从空记忆启动。两次运行都保留同期竞品，并分别对各自已提交的前缀做原生复判。冻结同一题序、初态、预算和运行器后，可使用以下命令复算共同前缀，无需模型调用。

```bash
PYTHONPATH=src:benchmarks "$B/venv/bin/python" -P benchmarks/compare_alfworld.py \
  --advanced "$ADVANCED_RUN/alfworld.json" "$ADVANCED_AUDIT" \
  --candidate "$CANDIDATE_RUN/alfworld.json" "$CANDIDATE_AUDIT" \
  --auxiliary-manifest "$AUXILIARY_MANIFEST" \
  --output "$AUDIT/continuous-comparison.json" --report "$AUDIT/report.md"
```

输入须是各自复判所绑定的回执快照。报告从两次运行的共同已复判前缀取分母，分列候选对同期竞品、Advanced 对同期竞品、两个装配以及两次竞品之间的差值。在线召回、整局等待、局后更新、处理器产出和实际入模分别记录。连续局共用历次交互，胜平负仅作为公开开发的描述性结果。

配置化候选的回放报告包含 `candidate_memory_activity`。其中列出执行记忆绑定、即时处理器、各处理器实际运行和发布的记录数、已确认的执行回执数，以及每个证据层的交付局数和条数。使用这些字段核对某次评估实际形成和交付的内容。处理器运行、产生记录和后来入模各自计数。

同一开发批次后续快照可以增加 `--reuse-prefix "$PREVIOUS_RECEIPT" "$PREVIOUS_AUDIT"`。两份快照的协议和已提交轨迹逐项一致时，复用前缀的原生复核，只重放后来完成的局。仍需保留上一版运行快照和原生复核文件，新增报告记录复用局数及这两个文件的摘要。

使用共享生成限流的新批次同时在回执旁保存 `alfworld.generation.jsonl`。该文件只记录本批获得准入的 Qwen 调用耗时和成功状态，共享限流目录内的 `generation.jsonl` 汇集各批调用。复核旧回执时使用原运行器版本。

24 的强对照资产根为 `$B/receipts/alfworld-24-streamicl-Tpw90cqf/root`。固定 `faiss-cpu 1.11.0`，用已有原生成功轨迹验证两种对照各索引、召回并注入一条例子，分别增加 4,264 和 4,256 个字符。原生 streamICL 重新读入轨迹时会剥去一个尾部换行，组合恢复后交付逐字相同。验收文件 `real-trajectory-smoke.json` SHA-256 为 `e56c8fad934d39f822c8797185983d325bbd2bafac0049b3817985c9986a623b`。20 局新配对在 `$B/receipts/manual-cNsoH6aI/run`，首局两臂均成功，组合对照实际向 Conan 发送并核验第一条例子的索引请求。恢复验收不比较答题成绩。2026-12-23 在 24 复查：该旧运行的 `alfworld.json` 保存了 20 行，且无待提交局，但 `status.json` 仍为 `running`、`summary.json` 无任务结算，未发现对应进程。随后使用原检出 `2f42d5e44a95` 的回放器离线复核，原生轨迹 **20/20 对有效**：BestMemory **12/20**，SkillNudge + streamICL **15/20**（−15 个百分点，0 胜、17 平、3 负）。回执 `alfworld-replay-EOAq9GNl/replay.json`，SHA-256 `16576fc86854bd7c8534ef2ae8393cdac7eef1e80908dca00f594231217974b2`。仅计为历史开发证据，不计入主仓新批次或正式覆盖。

三局净负（178、1760、1960）均非空交付：候选初始记忆分别为 42,027、48,000、47,957 字符，均耗尽 20 步且局内没有追加召回；对照初始记忆为 11,488、13,260、14,105 字符，分别在 7、9、8 步完成。大段正文不等于交付了适用线索。原生动作复核：178 中候选从第 2 步进入逐柜搜索，第 19 步才拿到玻璃瓶，对照第 5 步拿到；1760 中两侧都访问了两个台面，随后候选转向冰箱及柜子，对照转向餐桌并在第 5 步拿到生菜；1960 从第 2 步分歧，候选持续搜柜，对照第 3 步已从台面拿到盘子。候选后两局从未执行拿取动作。因此三局的差距首先出现在目标定位阶段，尚不能归因于提示缺失或未采用；三局两侧的原生 `init_prompt` 和归档 `history` 开头均逐条相同，但 `initial_messages_sha` 不同。运行器先复制 `history`，再为实际模型请求注入记忆并生成该摘要，因此不能拿归档开局正文判定提示是否存在。候选的交付记录在这三局分别列出 95、82、62 条引用，全部标为 `source`，没有派生技能层条目。这说明比较时应区分原始轨迹与显式技能，但不能据此认定原始轨迹不含可用线索。后续须从冻结资产独立重建两侧的注入正文，并逐局核对摘要后才能比较可达位置提示。

24 的独立资产根为 `$B/receipts/alfworld-24-runtime-UuTtUMEv/root`，官方上游为 `9dfda8de`，训练清单核对 3,150 局。`worker-native.json` 保存原生 worker 的四步 `look` 动作及终局奖励链路验收，SHA-256 为 `d1c7a95d37f285e06531786dcbcca15818d76b8a369507f61172c1dae4490953`。`roundtrip-retry/verified.json` 记录 Advanced 实际收到两次 Conan 向量和一次 alime 重排，成功回读持久化原文，SHA-256 为 `f67ab59f92ecdc13c8fc3e7a2de19b1674befc67e66e0a10b1260e0f8a4a0b8e`。

三局原生配对 `$B/receipts/manual-vFCdo9nO/run` 已完成，Advanced **2/3**、SkillNudge **1/3**，1 胜、0 负、2 平。Advanced 在线召回 P50/P95/P99 为 332/558/558 毫秒，局后形成和索引 P50 为 19.81 秒。原生交互的候选墙钟 P50 为 259.16 秒，含模型准入、生成、工具及环境。三项分位数各使用三局。`$B/receipts/alfworld-24-streamicl-Tpw90cqf/skillnudge-3-native-replay.json` 独立复核六条轨迹、动作和评分，SHA-256 为 `f9e100a5eb25ad9fcd810f4187658eb8b38fcbe4e1456d110c49aacf88d3c974`。SkillNudge 每五局整理一次，这三局仅用于接入验证。

2026-12-12 在 192.168.110.14 上的原生环境已通过 Python 3.9.25 导入及官方 109 个任务索引初始化，完成第一个真实环境的 Session 消息握手和中止回传。TextWorld 依赖 `pkg_resources`，该虚拟环境固定 `setuptools==80.9.0`。运行时以 `-I` 隔离宿主 Python 3.12 的 `PYTHONPATH`，核验的 worker 依赖清单也由同一隔离解释器生成。原生环境的安装包版本与 Docker 构建分别记录，跨环境分数不可合并。

```sh
B="$HOME/best-memory-eval"
D="$B/assets/alfworld-native-python39"
"$HOME/.local/bin/uv" pip install --python "$D/venv/bin/python" setuptools==80.9.0
PYTHONPATH="src:$B/arena-deps" "$B/venv/bin/python" benchmarks/official_alfworld.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json" \
  --worker-python "$D/venv/bin/python" --worker-root "$D/worker" \
  --output "$B/receipts/alfworld-native-109.json" \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" --count 109
```

该远端环境的 `native-environment-freeze.txt` SHA256 为 `9bdccb9d894d69ddf97a645cee4d44888b58b6daa4dc30f8b94d4cb530ad6f94`，构建资源 manifest SHA256 为 `df9a898d6575ff9a11aeec111664a049841121bdf10ec2da60ad2aa3ff39bcea`。真实模型接口冒烟使用独立回执，正式在线题序从默认 seed 开始。

同环境 SkillNudge 对照使用宿主的 `PYTHONPATH="src:$B/dbbench-skillnudge-deps" "$B/dbbench-venv/bin/python"` 及同一个原生 worker。训练轮增加 `--baseline skill_nudge --split train_valid --count 120 --output "$B/receipts/alfworld-skillnudge-train-v1.json"`。留出轮使用 `--baseline skill_nudge --split new_std --count 109 --training-receipt "$B/receipts/alfworld-skillnudge-train-v1.json" --output "$B/receipts/alfworld-skillnudge-holdout-v1.json"`。其余模型、worker、预算和默认 seed 沿用训练轮。

固定官方 `train_valid` 共有 3,150 个任务和 108 个场景，`new_std` 共有 109 个未见任务和 4 个场景。两边的原始游戏路径和场景 ID 无交集。留出要求训练回执至少有 100 道共同有效题，并核验官方 split、题序、模型、资源和程序指纹。候选恢复训练期的成功轨迹，SkillNudge 恢复原生技能库和待审队列。留出轮仅执行召回与评分，逐题回执保留训练指纹。

通用执行反馈候选在同一开发命令增加 `--memory-profile trajectory-feedback --formation-max-tokens 4096`，使用独立的 `alfworld-feedback-dev-v1.json`。它与 DBBench、Shell 共用形成和召回机制。已判分的成功与失败轨迹可以形成有原始证据的技能，回答提示、原生工具、游戏环境和评分维持原协议。形成响应和请求指纹随回执保存。继续同一开发轮或从其启动 `new_std` 留出时，按原题序重放形成响应，留出保持记忆固定。留出须指向完整的执行反馈开发回执，并提供同一 `--memory-profile` 和 `--formation-max-tokens`。

2026-12-12 在 `192.168.110.14` 用冻结提交 `81ba9a48594907eec84e58914bfcb90cfa91a73a` 完成六题原生冒烟。两臂六题均有效，BestMemory 答对三题，SkillNudge 答对两题。离线重放逐条核对六条形成请求，恢复了三条成功经历、三条失败经历和三条技能。`alfworld-feedback-smoke-v1.json` 的 SHA-256 为 `97cd262b981041feb45f8ab972d48d009c9008e67e463173e8fae2eb2bded312`。同一提交完成了 120 道有效开发配对，留出从完整开发回执恢复原冻结状态。 [执行反馈开发报告](agentbench-alfworld-feedback-dev-v1-report.md)

分层整理候选使用提交 `286977c26b27d72c062551223c87536428793f69` 和独立回执 `alfworld-feedback-layered-dev-v1.json`，沿用 120 道开发题的题序、官方任务与评分、原生 SkillNudge 和各项模型配置。BestMemory 的默认整理检索分别为同层依据和待修订技能分配候选名额。可沿用执行反馈开发命令复现，替换冻结提交和输出路径。各轮留出须重放本轮完整开发回执。 [整理插件接入](../docs/guides/formation.md)

Mem0 对照入口现支持 `--answer-thinking --answer-max-tokens 8192`。这两个参数必须与复用基线的回答协议完全相同，裁判继续使用关闭 thinking 的固定模型配置；模型协议不同的配对禁止合并。

在线检索和最终回答的原生 reasoning 设置可独立配置。`--retrieval-thinking --retrieval-max-tokens 8192` 仅作用于查询扩展、证据重排与使用限制判定；`--answer-thinking --answer-max-tokens 8192` 同时作用于候选和最终回答参照，判分模型维持原先设置。两个配置均独立记录在回执，查询扩展与重排只接收问题正文和已授权的记忆证据。

### 原生 reasoning 完整配对

同模型、相同原始回答提示，两臂同时启用模型原生 thinking（最大输出含推理 8192 tokens）；判分及原检索协议保持固定。240 道计划题均有回执，Persona 2 道全历史返回 RuntimeError，238 个共同有效配对。

| 面板 | 有效题 | best-memory 时间线 | 全历史 |
| --- | ---: | ---: | ---: |
| PersonaMem-v2 val-only | 118 | 68 (57.6%) | 71 (60.2%) |
| LoCoMo 开发 | 120 | 100 (83.3%) | 99 (82.5%) |

Persona 独赢 7、独输 10，LoCoMo 独赢 4、独输 3。与无 thinking 配置相比，两臂得分均提升。因此推理设置的提升不能直接归因为记忆架构，当前结果尚未达成可比 SOTA。回执 `val-120-timeline-native-thinking.json` SHA256 `88c851307937c1d1bae9804eb460f562e01067929721c3708924b5c7cd4c35b1`。该回执用于相同 answer thinking 条件下的 Mem0 再对照，以及查询扩展与证据重排原生 reasoning 的后续候选。仍在冻结开发面板选择架构，正式留出在候选冻结后执行。

### 分块时间线完整结果

固定 Persona val-only 与 LoCoMo 开发各 120 道题，全部 240 个配对有效。Persona 候选 50/120 (41.7%) 对全历史 48/120 (40.0%)，LoCoMo 98/120 (81.7%) 对 93/120 (77.5%)。Persona 独赢 23、独输 21，LoCoMo 独赢 8、独输 3。回执 `val-120-chunked-timeline.json` SHA256 `ba417da6026b8e36090f112098c1989d72b64f814bdf3113ffe91a266a37e74e`。

评估后来源覆盖诊断（107 道可唯一映射 Persona 题、120 道 LoCoMo 题）得到来源级平均覆盖率分别为 98.8% 和 99.2%，其中 Persona 104/107 道全部来源命中。Persona 120 道均存在分块证据，共 7458 个直接来源区间；LoCoMo 29 道存在 33 个区间。来源级覆盖并不等同于某片段包含完整的答案证据。相比之前时间线 Persona 的 49.5% 来源覆盖，分块扩大了可检索来源范围，但当前无 reasoning 答题得分只小幅变化。继续使用相同冻结面板进行原生 thinking 配对，输出到 `val-120-chunked-timeline-native-thinking.json`。

后续模型检索候选采用 `Model.complete_json` 提交 JSON Schema，分别约束查询数组、重排索引及使用限制判定索引。真实 Qwen native thinking 查询扩展已通过结构化输出协议探测。该修改修复模型输出解析故障，语义任务和最终回答提示保持原有契约；既有评估进程继续使用其冻结代码，新版本输出另建回执。

`--profile focused --embedding-dir /path/to/multilingual-e5-small --budget 24000 --limit 80 --answer-thinking --answer-max-tokens 8192` 使用完整来源的重叠向量分块、全文检索和邻域展开，模型重排只返回已选证据（`include_unranked=False`）。该候选用于检测减少无关正文能否提高推理质量，沿用冻结问题、同一回答和裁判配置。对应回执 `val-120-focused-native-thinking.json`。

### 最终独立留出冻结

**后续复核**　以下保留当时的冻结记录。跨分发核对已经发现 LoCoMo 历史和题面重合，PersonaMem-v2 全量也覆盖先前使用的用户。当前有效的独立性判断与重算命令见[历史样本重合审计](evaluation-tiers.md#历史样本重合审计)。

在模型候选继续开发期间，已冻结 [holdout-panel-v1.json](holdout-panel-v1.json) 与 [holdout-exclusions-v1.json](holdout-exclusions-v1.json)。前者指定 PersonaMem-v2 官方 benchmark 的 31 位独立用户共 120 题及 LoCoMo 的 120 道未使用题，后者汇总此前所有配对协议与早期 smoke 的题目身份，包含 935 个排除条目（211 个 Persona 用户身份，含 val-only 用户，450 道 LoCoMo 题）。Persona 按完整用户隔离，LoCoMo 按 `(case, index)` 隔离。预先核对双方均无交集，文件仅保存公开样本标识、类别和数据指纹，留出面板尚未生成或评分任何答案。冻结面板 SHA256 `e1d01a44bfdf49f66db3254c21df48390caf5351911db7e77c86ac3d1eb123ca`，排除清单 SHA256 `dd60495ff936fa11665ef30505a3bfb7cb63bd3ee35651ef28c04ffad8edf682`。

最终候选固定后才使用以下参数覆盖日常 val 评估参数：

```sh
--persona-split benchmark --ledger /path/to/persona-input-ledger.json \
--seed best-memory-frozen-holdout-v1 --count 120 \
--exclude-panel benchmarks/holdout-exclusions-v1.json \
--frozen-panel benchmarks/holdout-panel-v1.json
```

`--frozen-panel` 在任何答题前核对种子、完整样本顺序、原数据及来源清单指纹。LoCoMo 仍使用官方十段会话中的独立题，不能宣称独立会话泛化。最终留出只用于固定候选和对照，若未满足 SOTA 目标，不针对其中个别问题修正模型提示或检索规则。

ALFWorld 的首次官方容器构建在 Python 3.9 上因未固定的 spaCy 3.8.17 sdist 要求 `thinc>=8.3.12`（该 Python 版本没有可安装的发行包）失败。构建上下文生成器固定 `spacy==3.7.5`、`thinc==8.2.5`、`blis==0.7.11`，三者均有 Python 3.9 的 Linux ARM64 官方 wheel 且满足原始 NumPy 上限。任务和环境源码、数据归档及评分仍为同一官方版本。可选 `--wheelhouse /path/to/wheelhouse` 接收经过 PyPI SHA256 验证的本地 wheel，以缩短容器依赖下载。此次预取的六个 wheel 见 [alfworld-wheelhouse-arm64.json](alfworld-wheelhouse-arm64.json)，将其作为 wheelhouse 目录的 `manifest.json` 并放入对应文件即可复现。实际构建重试中，生成器已验证所有 wheel 指纹与 Dockerfile 约束，尚未得到正式 ALFWorld 评估结果。

### 分块时间线与 Mem0 同原生 reasoning 完整对照

两份回执均覆盖同一 val-only Persona 和 LoCoMo 开发面板，共 238 个共同有效配对，Persona 2 道参照生成异常。两者回答均使用同一 Qwen 原生 thinking（8192 tokens），评分模型及提示固定。

| 面板 | 有效题 | 分块时间线 | 原时间线 | Mem0 OSS | 全历史 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 118 | 74 (62.7%) | 68 (57.6%) | 61 (51.7%) | 71 (60.2%) |
| LoCoMo | 120 | 101 (84.2%) | 100 (83.3%) | 74 (61.7%) | 99 (82.5%) |

分块召回相对于 Mem0 在 Persona 独赢 23、独输 10，在 LoCoMo 独赢 33、独输 6。相对于原时间线则分别为 12/6 和 4/3，说明主要改进在长来源分块。当前仍低于已记录的公开参考分数，且正式冻结留出尚未评估，不作 SOTA 声明。回执 `val-120-chunked-timeline-native-thinking.json` SHA256 `a51ec44d36e9cf96bfe9e36f85b4438badd99569bc2ec7e5c8a14d48b4560693`、`val-120-mem0-native-thinking.json` SHA256 `78459271141edee44537badfce7f53f8e712f8b83a79fd668eab4aef3790a4e1`。

下一轮 `--profile consolidated-timeline --embedding-dir /path/to/multilingual-e5-small --budget 90000 --limit 400 --answer-thinking --answer-max-tokens 8192` 在原始经历上通过 `BatchModelCurator` 按主体联合形成知识与技能，保留全部父版本、原始来源、向量及全文召回。真实网关的合成两来源探测成功形成两条知识与一条技能；形成阶段只读取历史，无题目或选项。独立输出 `val-120-consolidated-native-thinking.json`，仍以冻结 val-only 面板为开发依据。

ALFWorld 构建重试发现 pip 对相同版本的本地 wheel 仍重复从网络下载，故生成器先执行 `pip install --no-deps /wheels/*.whl` 安装已核验的六个本地版本，随后按官方依赖清单完整解析并安装剩余依赖。前一次构建已主动停止，修正后重试正在进行。

预装已核验 wheel 后，下一次容器构建在抓取官方 `fast-downward` GitHub 归档时发生连接超时并终止。已从宿主下载官方 requirements 对应的两个原始分支归档，ZIP comment 中记录的提交分别为 `84769171b9d965bf5739eaa7cf6604b0d9697534`（fast-downward `faster_replan`）与 `634f9f91fec732a79dd9e7623675301a53f06623`（TextWorld `handcoded_expert_integration`）。分别保存为 `fast-downward-faster-replan.zip`、`textworld-handcoded-expert-integration.zip`，由生成器校验 SHA256 并将原依赖 URL 替换成本地文件 URI。源码和任务行为不变，避免容器从 GitHub 下载失败。当前重试构建在运行。

### PersonaMem-v2 官方 MCQ 评估入口

公开仓库 [bowen-upenn/PersonaMem-v2](https://github.com/bowen-upenn/PersonaMem-v2) 固定 `d29d91d016add354e459dfeb0d24af08bc402e2a`。新增 `official_persona.py` 直接调用 `PersonaBenchmarkEvaluator.load_chat_history`、`create_mcq_options`、`extract_final_answer`、`check_mcq_correctness`，不自行编写 MCQ 推理或判分提示。原评估器用 Python `hash()` 生成打乱种子，本地采用已冻结 ledger 的稳定种子并逐条核对选项顺序，120 道 val 题全部验证一致。保留原始 system 消息；全历史参照完整保留原始用户/助手角色及顺序，候选用相同系统消息、已召回的带角色证据和原问题。记忆形成与检索仍只使用历史和问题正文。真实 Qwen 网关拒绝追加在最后的 system 消息（HTTP 400 `System message must be at the beginning`），因此两臂均把官方 MCQ 指令逐字附在末尾用户消息中；此传输适配通过真实模型合成探测，报告明确标记该协议差异。

```sh
git clone https://github.com/bowen-upenn/PersonaMem-v2.git results/personamem-v2-upstream
git -C results/personamem-v2-upstream checkout d29d91d016add354e459dfeb0d24af08bc402e2a
uv pip install --target results/persona-official-deps 'timeout-decorator==0.5.0' json-repair tiktoken python-dotenv tqdm pyyaml requests openai
PYTHONPATH=src:results/persona-official-deps python benchmarks/official_persona.py \
  --upstream results/personamem-v2-upstream --persona /path/to/PersonaMem-v2 \
  --ledger results/official-val-ledger.json --embedding-dir /path/to/multilingual-e5-small \
  --output results/official-persona-val-120.json --base-url "$MODEL_ENDPOINT" \
  --model "$MODEL_NAME" --count 120 --answer-thinking --answer-max-tokens 8192
```

此轮仅使用冻结官方 val-only 120 题，候选固定为已验证的分块时间线。在所有候选固定前不运行 benchmark 留出。官方原始 MCQ 提示与现有独立对照协议不同，因此两类结果各自报告。

官方 AgentMemoryBench LoCoMo adapter 现可启用同一分块时间线（`--embedding-dir /path/to/multilingual-e5-small`），每次官方会话增量注入后同步向量索引，仍由原 `LocomoSessionWrapper` 和 `LocomoBaseTask` 执行可见历史、回答及评分逻辑。真实 E5 合成会话测试已验证带日期的来源索引与召回。加入 `--answer-thinking --answer-max-tokens 8192`，仅两臂生成使用 native thinking，官方 judge 保持此前 256-token 非 thinking 配置。通过 `--panel results/official-locomo-120.json` 重用之前官方 Task/Session 的独立 120 题面板（严格校验数据指纹、题目身份与数量）。新回执 `official-locomo-chunked-native-thinking-120.json`。

结构化混合召回 `hybrid-schema-thinking` 已完整出回执，237 个共同有效配对。Persona 67/117 (57.3%)，全历史 71/117 (60.7%)；LoCoMo 100/120 (83.3%)，全历史 99/120 (82.5%)。在冻结开发面板尚未超过分块时间线。回执 `val-120-hybrid-schema-thinking.json` SHA256 `91ea160a07638b04dbfa3b6a03deecbefd207b1cd00b0f53d3e38fc7b5ceecfa`。

### 官方 LoCoMo 复测及其他候选

官方 Task/Session 分块时间线（native thinking）已出完 120 题，117 个有效配对，3 道 judge 超过重试预算。best-memory 89/117 (76.1%)，全历史 90/117 (76.9%)。该面板和此前官方 Task/Session 的 120 道题一致，原非 thinking 设置两臂均 82/120。native thinking 与分块同时改变，分数变化不可单独归因于记忆架构。当前仍未达到官方任务公开参照。回执 `official-locomo-chunked-native-thinking-120.json` SHA256 `6ad4a18dd7920e72061aeed476f865f7e140de5c48e5900666af5d7d541bc995`。

BGE-M3 稠密时间线完成冻结开发面板 240 条回执，226 个有效配对。Persona 48/120 对全历史 48/120；LoCoMo 85/106 对 83/106，14 道网关 HTTP 500。回执 `val-120-semantic-timeline.json` SHA256 `3c33860429b541d38d50310c777b6e784ffdbb188c96a06323c8bbc9f837b651`。

批量 Reviewer 第四版首轮完整回执包含 Persona 109 个有效配对（38/109 对 46/109）、LoCoMo 69 个（49/69 对 54/69）。LoCoMo 因同一时段 51 次 HTTP 500 未达有效题数要求，Persona 还有 10 次 JSON 解析及 1 次超时。首轮原始回执另存 `val-120-batch-notes-v4-first-pass.json`，SHA256 `1c39691663bb20d0f193d64912c4c84ff63fb019b454dde6f40ff764b035690e`。已从 Git commit `99846f1` 提取原代码，并逐一核对回执记录的 engine、harness、helper SHA256 后重新运行同协议无效题，保留有效结果和首轮故障记录。该轮最终报告需等待补跑。

### ALFWorld 官方 x86_64 运行环境

容器网络持续出现 PyPI 下载中断；另外官方 TextWorld `setup.sh` 使用 Inform7 6M62，该官方 Linux 归档仅提供 x86_64、i386、PPC 与 armv6lhf 可执行文件，无法完整安装在此前 ARM64 镜像。改为 `linux/amd64`（本机支持 QEMU x86_64）。官方 Inform7 归档 `I7_6M62_Linux_all.tar.gz` 按原始 setup URL 预取，SHA256 `684e33d37e6fd21a1822233ddf35937f3a365c4a366486a113c5f32015d93cbd`，生成器把归档提前放入原 TextWorld `thirdparty` 目录，保留官方安装程序。其余两个 GitHub 依赖仍使用此前固定的官方分支提交。

`prefetch_alfworld_dependencies.py --log /path/to/pip-build.log --platform amd64 --output /path/to/wheelhouse --reuse /path/to/previous-wheelhouse` 从实际解析日志提取发行文件版本，ARM64 专用文件对应同版本 AMD64 wheel，torch/torchvision 使用官方 CPU index 的 SHA256，其他包使用 PyPI 发布摘要；所有文件逐个校验。当前 AMD64 缓存 276 个发行文件，清单 [alfworld-wheelhouse-amd64.json](alfworld-wheelhouse-amd64.json)。运行 `prepare_alfworld_worker.py` 时传入 `--wheelhouse ... --offline`，pip 及其构建子进程仅使用已缓存包。首次 ARM64 缓存保留为历史诊断。未固定的后续解析依赖仍可能要求补充发行文件。

Docker daemon 拉取 AMD64 base 时认证连接 EOF，宿主从官方 Docker Hub 获取 pinned manifest `sha256:544a8ce1441b102e38eadb427845e876484f5177022fd45f7e1f39b983812333`（`python:3.9-bookworm` 的 AMD64 版本），用 `crane@v0.20.6` 下载并导入。已核对原始 config digest 和七个 layer diff ID，并实际运行返回 Python 3.9.25。记录见 [alfworld-base-amd64.json](alfworld-base-amd64.json)。`--base-manifest` 校验本地 base 镜像后复用其具名 tag。使用 `docker-buildx build --platform linux/amd64 --load -t best-memory-eval/alfworld:official-amd64 .` 运行当前重试；官方任务逻辑及训练/评估数据不变。正式 ALFWorld 评估待镜像可运行后启动。


### 聚焦重排完整结果与多区间证据候选

聚焦重排实际完成 240 道题，227 个共同有效配对。Persona 56/107 (52.3%) 对全历史 65/107 (60.7%)，独赢 6、独输 15；LoCoMo 98/120 (81.7%) 对 99/120 (82.5%)，独赢 5、独输 6。Persona 12 道网关 HTTP 500 与 1 道 RuntimeError 被排除。回执 `val-120-focused-native-thinking.json` SHA256 `ed1d4bbfb6287dcfdb41b93686e9de62c8a206995daf995799ce62b09226cc0c`。严格减少证据量在该候选上未改善分块时间线的结果。

新增 `--profile multi-span-timeline --embedding-dir /path/to/multilingual-e5-small --budget 90000 --limit 400 --answer-thinking --answer-max-tokens 8192`。保持已验证的分块时间线完整配置，每个版本的向量索引由单个最高相关分块扩展至最多三个。召回引擎在完整正文限制校验之后验证命中区间，合并相邻及相交区间，将分离片段按原文顺序呈现。每道题的生成与裁判协议沿用同一冻结开发面板，回执独立记录实际多个原文区间，不根据题目类别、参考答案或选项决定分块数。

ALFWorld AMD64 首次离线安装进入 Fast Downward C++ 编译，在约 20% 进度发生 `g++: internal compiler error: Segmentation fault`（QEMU 环境中 `make -j2`）。当前重试解压同一经过校验的官方归档，只为原始 build.py 调用增加受支持的 `-j1` 编译选项，记录于构建 manifest；训练与评估环境仍使用原源代码、原数据和原任务配置。


### 独立第二开发面板

第一开发面板已经用于多轮架构选型。冻结第二开发面板 [dev-panel-v2.json](dev-panel-v2.json)，Persona 120 题来自 107 位此前未使用且不属于官方 benchmark 的用户，LoCoMo 120 题与此前开发、smoke、官方 Task/Session 面板及最终留出题均无交集。排除文件 [dev-panel-v2-exclusions.json](dev-panel-v2-exclusions.json) 合并原排除清单和冻结最终留出，包含 1175 个公开题目标识。先按种子 `best-memory-dev-v2`、用户 ID 和问题行号的 SHA256 顺序选择 Persona 题，再下载对应历史；选择范围为剩余全部 val-only 用户。只使用公开标识选择面板，结果尚未评分。LoCoMo 仍是原官方十段会话中的独立题。

Persona 数据取自 [官方固定 revision](https://huggingface.co/datasets/bowen-upenn/PersonaMem-v2/tree/ed956dea41521fc4499acbc63f966e0fd3c053ba)。val 和 benchmark CSV 与第一面板快照逐字节一致，下载 107 个 `chat_history_32k_link` 原始历史文件到独立目录 `results/persona-dev-v2/`。重现时使用面板记录的 Persona ID，从官方 val CSV 获取对应 `chat_history_32k_link` 并下载至同相对路径，再执行 `python benchmarks/prepare_persona_ledger.py --persona results/persona-dev-v2 --output results/official-val-ledger-v2.json`。生成 ledger 覆盖该 107 位用户的全部 383 道 val 题，SHA256 `74068572af4a2d9b4bb7459debd9ccb588d68bab103ab2af0f54809aaebb794a`。面板 SHA256 `75855425f56d2275ccaa244378ecf8d8a63c6dcc0cc247f3ccc4f01e1810ad8f`，排除清单 `dbff137e82236e4412a8da7d1cd45ca83bc51b304a40cbb2f6d7e248a4f2bb7f`。

```sh
--persona results/persona-dev-v2 --ledger results/official-val-ledger-v2.json \
--persona-split val --seed best-memory-dev-v2 --count 120 \
--exclude-panel benchmarks/dev-panel-v2-exclusions.json \
--frozen-panel benchmarks/dev-panel-v2.json
```

第二面板用于确认候选对新样本的泛化，最终冻结留出始终独立。第一开发面板的多区间候选严格使用 `--seed best-memory-val-v1 --locomo-panel results/val-120-chunked-timeline-native-thinking.json --reuse-baseline results/val-120-chunked-timeline-native-thinking.json`，只有已经成功评分且同协议的全历史结果可以复用，减少重复模型负载。首次启动因未指定旧 LoCoMo 面板被协议校验拒绝，任何答题开始前已经修正。


### 官方 Persona MCQ 完整结果

官方 evaluator 加载、选项顺序、固定 MCQ 指令、答案提取及评分函数的 120 道冻结 val-only 题均完成有效配对。分块时间线 62/120 (51.7%)，全历史 58/120 (48.3%)；候选独赢 13、独输 9。回执 `official-persona-val-120.json` SHA256 `d196cdb9662fe2d8d75f4873b1a89c8a9a8b64628ad250c8d1c2f33ccc226c87`。两臂使用原生 thinking，官方末尾 system 消息因服务的 Chat Completions 限制按前述方式移入末尾用户消息。该结果与此前自有固定 letter-only 提示的配对是独立协议，当前不足以宣称达到公开 SOTA。

ALFWorld 单线程 QEMU 构建到约 44% 时再次发生编译器进程 Segmentation fault。已启动隔离的 Colima `best-memory-eval` profile（VZ、Rosetta、2 CPU、4 GiB、20 GiB data disk），不切换现有 Docker context。该 VM 的 Rosetta binfmt 已启用、QEMU x86_64 binfmt 已禁用。导入同一经核验的官方 Python 3.9 AMD64 镜像，在 `DOCKER_CONTEXT=colima-best-memory-eval` 下重跑同一构建上下文。正式任务评估仍待镜像及 worker 通过实际运行验证。


下一候选 `--profile contextual-timeline` 只为原分块策略增加 `ContextualChunker`，索引编码时添加证据已有的标题、主题、说话人和发生时间，仍返回可核验的原文区间。其他配置与分块时间线相同，单版本取一个最高相关分块。该机制不读取问题类型、选项或答案，也不新增模型提示；待已有候选评估释放资源后在固定开发面板运行。


隔离 Rosetta VM 中官方镜像构建已成功，Fast Downward、TextWorld、Jericho 均从已校验源码编译。镜像 `best-memory-eval/alfworld:official-amd64` ID `sha256:715cf5a7975bb6233b956044e8373d16b04cd6b93477152319ea3cf3f6573049`，构建日志 SHA256 `035ebe05c98280f700a229e418b768b4ffd657995ced1877d224f7c6eadec337`，`assets-manifest.json` SHA256 `24793ff067e2c0a4cb9d574c2cf83e5d282e6cd0732e8cc83cc02efbdb62257d`。实际使用同一 `OfficialWorker` 初始化官方 `new_std`，返回 109 个不重复的任务索引，正常退出。通过 `DOCKER_CONTEXT=colima-best-memory-eval` 指定隔离容器上下文，在上述官方 ALFWorld 命令中使用 `--count 109`，全量配对在线评估已启动。

公开 Reglos v2 表格已再次核对。Qwen3.8-27B 写入及回答时 PersonaMem-v2 67.7%、LoCoMo 87.2%，Mem0 45.0%/57.8%、MemOS 53.8%/75.7%、EverOS 53.6%/81.5%。论文 LoCoMo 使用 gpt-5.5 评判，两组部署模型相同的名称不意味着评估设置完整一致。当前本地同模型的直接产品对照仍以 Mem0 实际 OSS 实现和全历史为准，公开分数用于追踪跨协议的参考目标。[公开结果](https://arxiv.org/html/2611.06049v2)

### EverOS OSS 本地直接对照

已固定 [EverOS 官方源码](https://github.com/EverMind-AI/EverOS) `1406d94c90975cc8b97dc32695f68ac1f76ad68e`（v1.8.0），使用其原始 `uv.lock` 安装并启动官方服务。参考 [OmniMemEval](https://github.com/MemTensor/OmniMemEval) `f231d8c815a165b8be730cc11976e3c9b08710f2` 的产品配置，当前采用 EverOS 的 v2 原生 API、agentic 搜索及 profile。前一版本的 OmniMemEval 适配器使用旧 `/api/v1/memories` 端点，因此此处明确记录产品版本差异。

本地 `local_model_server.py` 提供 BGE-M3 稠密编码（1024 维）及 BGE reranker base 的 HTTP 协议适配，模型文件使用相同的冻结 ONNX 快照，实际探测已核对 1024 维向量及正确相关性顺序。EverOS 使用相同 Qwen 服务形成记忆，关闭原生 thinking，其内置提炼与 agentic 检索策略保持产品原样。回答阶段使用和候选相同的固定问题、提示、原生 thinking、最大 tokens 及裁判。当前测试本机 health 返回 `version=1.8.0` 并启用 embed/rerank；真实合成消息写入、flush、hybrid 与 agentic 均命中内容；通过最终适配器对两位不同说话人的合成对话做实际写入、投影和召回，两位参与者的证据均可找到。

```sh
PYTHONPATH=src:/path/to/onnx-deps python benchmarks/local_model_server.py \
  --embedding-dir /path/to/bge-m3 --reranker-dir /path/to/bge-reranker-base --port 18739
git clone https://github.com/EverMind-AI/EverOS.git results/everos-upstream
git -C results/everos-upstream checkout 1406d94c90975cc8b97dc32695f68ac1f76ad68e
uv sync --frozen --no-dev --project results/everos-upstream
results/everos-upstream/.venv/bin/everos init --root "$PWD/results/everos-runtime"
```

以环境变量配置 EverOS `EVEROS_LLM__MODEL`、`EVEROS_LLM__BASE_URL` 和 `EVEROS_LLM__API_KEY`（凭据由运行入口注入），并设置：

```sh
export EVEROS_LLM__EXTRA='{"extra_body":{"chat_template_kwargs":{"enable_thinking":false}}}'
export EVEROS_EMBEDDING__MODEL=BAAI/bge-m3
export EVEROS_EMBEDDING__BASE_URL=http://127.0.0.1:18739/v1
export EVEROS_EMBEDDING__API_KEY=local-only
export EVEROS_EMBEDDING__DIM=1024
export EVEROS_RERANK__PROVIDER=vllm
export EVEROS_RERANK__MODEL=BAAI/bge-reranker-base
export EVEROS_RERANK__BASE_URL=http://127.0.0.1:18739/v1
export EVEROS_RERANK__API_KEY=local-only
results/everos-upstream/.venv/bin/everos server start \
  --root "$PWD/results/everos-runtime" --host 127.0.0.1 --port 18740
```

如源代码安装启动时需联网加载 `o200k_base.tiktoken`，将 [官方编码文件](https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken) 放入 `TIKTOKEN_CACHE_DIR`，文件名为其 URL 的 SHA1，内容 SHA256 `446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d`。本机已核验并预取该文件。当前 EverOS 进程使用直接网络以避免宿主 SOCKS 代理的可选依赖，模型服务和数据均同前述评估。

```sh
PYTHONPATH=src python benchmarks/product_compare.py --product everos --server-url http://127.0.0.1:18740 \
  --persona /path/to/PersonaMem-v2 --ledger results/official-val-ledger.json \
  --agentbench /path/to/AgentMemoryBench --upstream results/everos-upstream \
  --embedding-dir /path/to/bge-m3 --reranker-dir /path/to/bge-reranker-base \
  --locomo-panel results/val-120-chunked-timeline-native-thinking.json \
  --baseline results/val-120-chunked-timeline-native-thinking.json \
  --output results/val-120-everos-native-thinking.json \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME" \
  --count 120 --method agentic --limit 20 --budget 90000 \
  --answer-thinking --answer-max-tokens 8192
```

原始会话按可见时间顺序增量写入，每个 case 使用隔离项目，按原说话者登记用户。未标注会话边界的历史按 20 条消息形成一个稳定会话，与公开 Reglos 论文 Appendix B 记录的 OmniMemEval 产品接入配置一致。缺失真实时间戳的消息使用固定起点及序号构造 API 所需单调时间，LoCoMo 保留会话时间并按原序增加毫秒偏移。每次写入与 flush 后等待官方后台投影追平。搜索仅传递问题正文，按参与者调用官方 user memory 检索，保留原生返回的 episode、atomic fact 和 profile，输出预算与其他候选一致。代理形成、召回或答题故障均独立记录，正式配对仍需达到 100 道有效题以上；目前该产品仅完成真实合成验证，等待正式评估资源。

ALFWorld 首批 17 个有效任务配对后，模型网关连续返回 HTTP 502，任务按原协议重试耗尽而退出。当时 best-memory 15/17、无记忆 11/17，原始中断回执 `official-alfworld-109-first-pass.json` SHA256 `f3ad1871de4dbe7c6fbbddabb52a540122ba1f4d67a0842dcdb2ea6bd2d17085`，不作为正式结果。已按相同 engine、环境、题序与模型协议重新启动，从已完成前缀恢复成功轨迹并继续第 18 个任务。


原 `everos_compare.py` 在 commit `87346eb` 开始正式 EverOS 240 题配对评估。保留该提交与真实运行回执用于中断恢复。后续将同一个配对评估编排提取为 `product_compare.py --product everos|memos`，输入面板、参考回执、答案生成与评分逻辑统一，两个产品的原生 API 由各自适配类调用。

### MemOS OSS 本地直接对照

固定 [MemOS 官方源码](https://github.com/MemTensor/MemOS) `3a16e5fe3048a209f722806f4123fa2e533588fd`（MemoryOS 2.0.36），原始 `docker/requirements.txt` 版本安装至独立 Python 3.12 虚拟环境，直接运行官方 `memos.api.server_api`。使用 Neo4j Community `5.26.6`（镜像 `sha256:eef89955a0ff6ce578ec5fb264333818bb2f56e169bcb8dda5bcadad1fc48893`）与 Qdrant `v1.15.3`（官方 ARM64 manifest `sha256:31407c0e8e32eb771b71718f1a4772e2ad47a07557917b21ac96792f40eb8007`，本地镜像 `sha256:05c03b30fb04b42ad05263544402b617b6dd924843204780ea721c6cdca0b4a6`，导入后核验全部 14 个 rootfs layer）。新的容器只绑定本机 18741/18742，使用独立状态及 Neo4j 本地随机密码，未访问原机器已有数据库的数据。

`memos_worker.py` 使用原生产品 API、官方默认 tree textual memory 和上述本地 BGE 编码/重排服务。模型服务统一为 Qwen，形成 token 上限 4096；传输适配仅为目标网关添加标准 native thinking 开关，原始提示与模型任务参数由 MemOS 自身生成。单独的 preference-memory Milvus 后端按官方自部署默认未启用，`UserMemory` 的天然提炼及搜索已验证。原始官方 product health 返回 healthy，真实写入合成 PDF 偏好后，内部向量检索成功。默认 relativity 0.45 会屏蔽分数未校准的真实相关结果，按官方 OmniMemEval 示例 `MEMOS_RELATIVITY=0`、`MEMOS_CONTEXT_FORMAT=mixed`、`MEMOS_SEARCH_MODE=fast`、preference 9 保持其标准对照配置。实际产品 API 返回 PDF 偏好；进一步通过统一 harness 的双人合成例，原写入与召回均成功获取 Alice 的 PDF 和 Bob 的 HTML，未使用评测答案。

```sh
git clone https://github.com/MemTensor/MemOS.git results/memos-upstream
git -C results/memos-upstream checkout 3a16e5fe3048a209f722806f4123fa2e533588fd
uv venv --python 3.12 results/memos-upstream/.venv
uv pip install --python results/memos-upstream/.venv/bin/python \
  -r results/memos-upstream/docker/requirements.txt
uv pip install --python results/memos-upstream/.venv/bin/python --no-deps -e results/memos-upstream
results/memos-upstream/.venv/bin/python benchmarks/memos_worker.py \
  --state results/memos-runtime --neo4j-password-file /path/to/local/password \
  --base-url "$MODEL_ENDPOINT" --model "$MODEL_NAME"
```

同一个配对入口使用 `--product memos --server-url http://127.0.0.1:18743 --upstream results/memos-upstream --method fast --output results/val-120-memos-native-thinking.json` 替换 EverOS 相应参数，其他数据、模型、回答与裁判设置完全相同。每个 case 使用新用户和 cube；按可见历史递增写入，每 20 条未分组消息形成一个稳定会话。该对照尚未完成 100 道有效题。

14 已启动隔离的 MemOS OSS 2.0.36。实际使用 AMD64 的 Neo4j Community 5.26.6 和 Qdrant 1.15.3，两者仅监听本机。BGE-M3 向量与 BGE reranker 本地端点均返回 200。首次健康检查在外网 tokenizer 重试期间超时。之后同一进程监听了本机端口，实际 Product API 健康版本为 1.0.1，合成偏好的同步写入和召回均成功。并行准备的 [GPT-2 固定快照](https://huggingface.co/openai-community/gpt2/tree/607a30d783dfa663caf39e06633721c8d4cfcd7e) 已按文件指纹核验并单独离线加载，但合成冒烟所用进程没有以该固定快照启动。

14 的隔离运行记录位于 `$B/receipts/persona-memos-oss-preflight-eRdnwvPr`。`product-smoke.json` 的 SHA-256 为 `9a256308280dda23dcf41aebeda8ae755bcb9954035647662dd228f7fa275b05`。首轮 Omni PersonaMem-v2 冒烟使用既有 120 道开发题中的固定前三题，两边用官方问题、选项、生成模板及评分。首题的 MemOS 同步写入发生客户端读超时，保留为无效配对。OSS 同环境结果和公开 MemOS Cloud 成绩各自报告。

三题冒烟已结束，2/3 个共同有效配对中两边各答对 2 题，推荐版在另外一题答对。原件 `persona-omni-l2.json` 的 SHA-256 为 `dad6e29a4e17761a47af6cd5713a438f34792444544902701c9d292c94758cfd`。后续在独立端口用冻结的离线 tokenizer 启动第二个 MemOS 进程，再次通过同步写入和召回。新冒烟 `product-pinned-smoke.json` 的 SHA-256 为 `554347d2517087a21f232756af4111bcc53d16a6b725ee097a2ca8759f464fbd`。三题结果来自第一套进程，第二套进程仅验证了合成写入和召回。

#### 原生 Omni 题单上的 MemOS 复跑

##### 统一 Qwen 和远程辅助模型的小样

在 14 的隔离 Neo4j、Qdrant 和 MemOS 文件目录中运行真实 MemOS OSS。两侧都访问 Ask-BI 预发的同一个远程模型服务。默认向量请求使用 Conan-embedding-v1，返回模型标识为 Conan-embedding-v1-0，维度为 1792。重排请求使用 alime-reranker-large-zh，身份由请求与服务清单核对，响应中的排序位置和分数另行验证。Advanced 通过正式 SDK 注入相同的重排模型。该装配与默认 E5 和历史 BGE 试验分别归档。MemOS 的 Product API 沿用同步写入与原生排序。试运行固定为公开开发题单中历史文件最短的一份，按历史长度选择并保留完整可见历史。

MemOS 用 `benchmarks/memos_worker.py --llm-audit <file>` 启动。默认配置在 `benchmarks/askbi_auxiliary.toml`，worker 与评估入口可传同一份 `--auxiliary-config`。小样入口核验模型及网关摘要、服务清单、两侧辅助客户端收到的向量和重排结果，以及原生答题回执。形成和答题分别按统一角色记录采样、思考及输出限制。竞品 worker 同时记录实际导入的 MemOS 版本、Python 源文件指纹和数据库客户端版本。同一配对批次的 worker 运行时必须一致。 新批次关闭 MemOS 客户端的隐式重试，按与 Advanced 相同的传输错误规则和次数显式重发。审计按实际尝试记录响应模型，并用同一次操作的请求摘要判定恢复。原生判分完成但实际模型调用未核验的历史不计入共同有效分母。服务端发行包、权重与路由版本各需独立证据。配对入口使用确定性原生选择题判分。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/<本轮隔离目录>"
uv run --no-project scripts/eval.py --root "$B" --panels persona \
  --memos-audit-file "$D/memos-audit.jsonl" --output "$D/result"
```

运行前由宿主提供 `MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY`。默认连接本地 18863 的 MemOS，可通过 `--memos-worker-url` 指向独立端口。该入口需要专用 worker 和审计文件，运行时目录和索引应与既有实验隔离。报告记录实际辅助调用、双臂原生答题的复核及单题结果。

可先预检原生任务。使用包含固定 OmniMemEval 源码和 Persona 文件的资产根目录，以如下命令冻结三历史题单。此步骤只读取官方历史、选项和已提交的开发排除清单。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps" "$B/omni-venv/bin/python" -P \
  benchmarks/omni_persona_matched_memos.py --root "$B" --count 3 \
  --output "$D/native-plan.json" --prepare-only
```

原生配对回执标记为 `persona-native-tasks-v1`。Maasv 项目继续使用其公开检索归档。未携带新标记的旧 MemOS 回执沿用原来的归档指纹复核。

默认保留原生答题的思考设置。需要诊断思考耗尽输出上限时，可单独启动一轮 `scripts/eval.py --memos-answer-no-thinking`。直接运行原生入口或 worker 池时传入 `--answer-no-thinking`。两臂同时关闭答题思考，题单、预算、排序和原生模板仍走同一协议。结果单列，离线复核从回执读取该轮设置。

加 `--memos-count 3` 可对冻结开发池扩样。每位用户保留一份完整历史，排除单题接入样本。运行前固定题单和两臂先后，顺序在两臂间平衡。每题单独新建 SDK 的持久化目录和 MemOS 的用户及记忆空间。根目录的 `batch.plan.json`、`paired.json` 和 `report.md` 记录实际分母、无效数、耗时及逐题回执。成绩只计双方模型收件及原生评分均齐全的配对。

已结算的原件可离线复核。引导环境沿用 14 的 Omni 依赖。从同一冻结题单重建原生答题模板与评分，原始模型响应来自本轮回执。

```bash
PYTHONPATH="src:benchmarks:$B/omni-deps:$B/product-e5-deps" \
  "$B/omni-venv/bin/python" benchmarks/omni_persona_matched_memos.py \
  --root "$B" --output "$D/result/paired.json" --verify
```

##### 同题补跑 BM25 与 Full Context

可为已有原生竞品批次补跑基础参照。首次运行只冻结启动时已经写出配对回执的历史，按原批次题单顺序排列，保存逐题原件摘要。BM25 使用 SDK 的 `lexical.bm25` 和同一字符、条数预算。Full Context 使用整份原始可见历史，保留发言顺序，按宽预算基础参照单独解释。两臂使用冻结的答题网关、思考开关、采样和判分，交替先后。已有 Advanced 和 MemOS 只复用通过原生复核的成绩。

使用已验收的原生 Python 依赖。这里的 `A` 是包含固定上游源码与 Persona 数据的资产根目录，`P` 是已启动或已结算的配对作业目录，里面有 `result/batch.plan.json`。由同一评估主机的宿主注入 `MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY`。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/<已验收的原生资产>/native-inputs"
P="$B/receipts/<Persona 配对作业>/eval"
OUT="$B/receipts/<新基础参照轮>/result"
export PYTHONPATH="src:benchmarks:$A/omni-deps:$B/product-e5-deps"
"$B/venv/bin/python" benchmarks/omni_persona_baselines.py \
  --root "$A" --batch "$P/result" --output "$OUT" --gate "$P/gate"
"$B/venv/bin/python" benchmarks/omni_persona_baselines.py \
  --root "$A" --batch "$P/result" --output "$OUT" --verify
```

原批次配置了共享限流时，补跑使用同一个限流目录。未配置限流的批次可省略 `--gate`。同一输出目录再次运行时，已结算题从原历史重建并校验，继续处理冻结集合中的缺失题。扩展到已新结算的历史时使用新的输出目录，并可传 `--reuse-from <旧基础参照 result 目录>`。已完成的旧题需要匹配批次、原始竞品回执、两臂答题顺序和实际证据，才会复制原件并跳过模型请求。新的、不匹配的或曾未取得双侧有效判分的题按冻结顺序运行。输出清单绑定复制件的原始摘要。只有补跑新请求时才需要网关凭据和限流目录。逐题 JSON 保存有序来源、输入摘要、实际模型收件和原生判分。汇总给出四臂共同有效数，以及各对照的有效分母、胜负、精确检验和按历史重抽的区间。

##### 分时调度

批量开发轮可由 `scripts/eval_memos_pool.py` 启动。每个 worker 必须有独立 API、Neo4j、Qdrant 端口和状态目录，在同一台 Linux 评估机运行。由运维先按清单启动各自的 Neo4j 与 Qdrant。在清单中，密码文件位置相对清单目录，密码内容由 worker 在启动时读取。示例清单如下。

```json
[
  {"port": 18913, "neo4j_port": 18911, "qdrant_port": 18912, "neo4j_password_file": "slot-1.password"},
  {"port": 18923, "neo4j_port": 18921, "qdrant_port": 18922, "neo4j_password_file": "slot-2.password"}
]
```

```bash
"$B/omni-venv/bin/python" scripts/eval_memos_pool.py \
  --root "$B" --run "$D" --spec "$D/workers.json" --worker-python "$MEMOS_PYTHON" \
  --memos-source "$MEMOS_SOURCE" --count 8
```

`MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY` 由宿主注入。入口自动启动 worker、派发题目并离线复核回执。已经拥有专用 worker 时，可用 `scripts/eval.py --memos-worker-pool <清单> --generation-gate <公共目录> --memos-count 8`，启动每个 worker 时也传入同一 `--generation-gate`。worker 池清单保存各自的本机 `url` 和 `audit` 路径。使用 `scripts/eval_memos_pool.py` 时还会写入各槽位的 `qdrant_port`，派发前读取隔离 Qdrant 的集合状态，服务不可达或集合有存储故障时保留当前进度，等待可用后端再续跑。外置 worker 也可在清单中声明对应的回环端口。已签发回执保持原样，后端恢复后用原批次的续跑入口继续。若 Qdrant 日志出现 `No file descriptors available (os error 24)`，核对进程打开的描述符数和软上限。24 的开发轮曾在 1,024 处耗尽，将两进程的软上限提高到 65,536 后 HTTP 探测恢复，原集合仍有存储错误。识别到红色集合后应换用干净的隔离后端。新部署可在启动 Qdrant 的进程环境为其配置合适的上限。启动参数 `--speed-policy` 可覆盖 [默认分时配置](speed_policy.toml)。

Persona 和对话原生配对的新 worker 会声明 `qdrant-collections-v1`，并保存写入前、写入后及召回后的集合状态和优化器健康位。新库写入前允许没有集合。写入或召回后缺少集合、探测失败或报告存储故障时，该题不进入共同有效计分，失败阶段留在回执。离线验证使用已保存的收件复算。存储探测不保留集合名、错误正文或业务数据，耗时独立于产品写入和召回计时。已冻结的旧版回执仍可按当时的审计口径复核。

单份 Persona 回执中只需重跑 MemOS 时，直接调用 `benchmarks/omni_persona_matched_memos.py`，传入原生数据根目录 `--root`、新回执 `--output`、干净 worker 的 `--worker` 与 `--worker-audit`、原批 `--generation-gate` 和 `--auxiliary-config`，并用 `--reuse-advanced-from <原 paired.json>` 固定原题和原 Advanced。运行和离线 `--verify` 均使用同一路径。新回执绑定原文件摘要，留存原 Advanced 的交付、装配、模型收件和判分。新 MemOS 独立形成和召回。

扩展 Persona 官方公开开发范围时，使用按完整历史配对的入口。它校验公开范围清单、官方题表、32K 历史摘要以及封存清单，排除封存用户及同历史摘要的别名。历史在两侧各写入一次。后续问题仅检索和作答，前一题及其回复不会写回记忆。指定 `--count` 小样冒烟，省略则运行该历史的全部问题。

```bash
# 在 24 的已冻结 checkout 中运行，并为本历史使用专用 MemOS worker。
RUN="$B/receipts/persona-public-group"
mkdir -p "$RUN"
common=(--root "$B" --scope "$SCOPE" --case "$PUBLIC_CASE" --output "$RUN/paired.json")
"$B/omni-venv/bin/python" benchmarks/omni_persona_public_history.py "${common[@]}" --plan
"$B/omni-venv/bin/python" benchmarks/omni_persona_public_history.py "${common[@]}" \
  --worker "$MEMOS_WORKER_URL" --worker-audit "$MEMOS_AUDIT" \
  --generation-gate "$GENERATION_GATE"
"$B/omni-venv/bin/python" benchmarks/omni_persona_public_history.py "${common[@]}" --verify
```

两臂执行顺序应在批次派发前固定，反向顺序使用 `--memos-first`。保留 `paired.plan.json`、两侧实际形成和逐题收件、MemOS 中间检查点、候选持久化存储及逐题交付。统计覆盖率和不确定性时以完整历史为分组单位。一份历史的三题用于工程复验，计作一个历史组。

新批次使用 `scripts/eval_memos_pool.py --auxiliary-transport-retry` 时，MemOS worker 在契约声明向量和重排的同请求传输重试，Advanced 对照自动启用相同协议。传输失败允许重发一次，响应模型、形状和重排位置仍按原规则核验。该选项保留原始题单和判分，每轮在 `paired.plan.json` 中单独固定。原运行的超时回执继续按原条件报告。

包含 `batch.runtime.json` 的批次可以续跑。用原提交、原环境、原辅助配置和原分时策略重新启动隔离后端。给 `scripts/eval_memos_pool.py` 传相同 `--run` 和 `--resume`，省去原来的 `--count`、`--skip` 和 `--answer-no-thinking`。直接接已部署 worker 时，用 `uv run --no-project scripts/eval.py --memos-resume --output <原批次目录>` 并传原 worker 模式，使用池时沿用 `--memos-worker-pool`、`--generation-gate` 和 `--speed-policy`。入口重新核验已经签发的单题回执，包括无效配对。它只调度仍缺回执的历史，未签发的部分产物移动到 `interrupted/`，新的 worker 日志写入独立的重启目录。

上海时区工作日 22:00 至次日 09:00、周末全天可探测更高并发。每个 worker 同时只处理一份历史。接续前一批冻结开发题时，传 `--skip 3` 排除前三题。主机过载、调用错误或无效配对触发降载，正在执行的历史和在途请求正常完成。生成配额在所有参与本轮的 Advanced 与 MemOS worker 间共享。本轮的实际决策见 `result/scheduling.jsonl`，分别记录策略目标、按可用槽位计算的有效上限，以及采样时的实际占用。双槽部署若希望日间只跑一份历史，复制默认 TOML 后将 `normal` 设为 `[[1, 2]]`、`boost` 设为 `[[1, 2], [2, 4]]`，再用 `--speed-policy` 传入。策略快照与摘要保存在本轮目录。

排查向量或重排请求超时时，查看逐题 `paired.advanced.json` 的 `auxiliary_transport_failures`。批大小、耗时与错误类型可与 `auxiliary_audit` 的真实收件核对。Travel 的网关 JSONL 同时记录结束原因、可见正文字符数及工具调用数，可以判断模型身份已核验后原生任务为何仍退出。[真实失败和快照恢复](sota-reference.md#共享辅助模型八历史结算) · [Travel 原生失败](sota-reference.md#travel-共享辅助服务恢复)

##### 修复 Persona 评估器后恢复冻结批次

需要修复续跑自身时，在原批次提交的**独立干净检出**中，仅修改并提交 `benchmarks/omni_persona_matched_memos.py`。新提交的直接父提交必须等于已保存的 `batch.runtime.json` 版本。保留原候选冻结清单、题单和回执，部署独立健康的原生 MemOS worker。已有发行入口支持 `--memos-resume --memos-resume-evaluator-update`。在较早冻结检出中可直接用原生入口。

```bash
export BEST_MEMORY_EVAL_CANDIDATE_FREEZE="$FROZEN_CANDIDATE"
export PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks:$B/omni-deps:$B/arena-deps:$B/product-e5-deps"
"$B/omni-venv/bin/python" -BP benchmarks/omni_persona_matched_memos.py \
  --root "$B" --output "$RUN/paired.json" --resume --resume-evaluator-update \
  --worker-pool "$MEMOS_POOL" --generation-gate "$GENERATION_GATE" \
  --auxiliary-config benchmarks/askbi_auxiliary.toml
```

首次续跑核验冻结清单、实际装配、预算、两侧模型、调度和原生判分，并在 `batch.evaluator-update.json` 绑定新旧提交、实际评估器和所有原回执的摘要。旧回执保留原评估器版本，新回执记实际运行的版本。独立核验在同一个干净子提交运行 `--verify`，沿用相同资产根、辅助配置和输出。评估器修复只用于恢复原有判定和调度流程。SDK、候选、题单、原生判分或配置发生变化时，另起独立评估。

#### 在同一批已排序证据上消融组装器

在 14 上把原生 Advanced 逐题归档传给 `replay_persona_composition.py`。每个输入为 `history-*/questions/*.json`，同一轮每个用户一题。入口按授权重开语义库和正文副本，并先核对默认预算组装能重建原始引用、区间和完整模型上下文，再对照证据效用组装。两臂沿用相同来源覆盖规则、已排序候选、区间及预算。无需重做形成、向量检索和交叉编码。

```bash
PYTHONPATH=".:src:benchmarks:$B/omni-deps:$B/arena-deps" \
  "$B/omni-venv/bin/python" benchmarks/replay_persona_composition.py \
  --root "$B" --contract "$PAIR_TASK/paired.json" --output "$NEW_OUTPUT" \
  "${QUESTION_ARCHIVES[@]}"
```

`QUESTION_ARCHIVES` 为冻结的 Bash 路径数组，`PAIR_TASK` 指向原生配对中的单题目录。加 `--answer` 会使用宿主注入的同一 Qwen 网关，按照冻结的两臂顺序重答，并用原生模板复核评分。`plan.json` 保存输入及设置指纹，`deliveries.json` 保存证据及组装耗时，`answers.json` 随实际答题进度更新。结果用于验证组装环节和下游答题，在线端到端召回需从真实 SDK 调用单独测量。

传 `--candidate source_projection.compose` 可在同一个重排后的候选池上单独比较来源投影。基线为预算组装，候选通过 SDK 插件把派生出处纳入原话排序，重新执行预算校验。加 `--retain-derived` 时，派生证据保留原候选位置，可继续参与预算分配。原生重答支持 `--generation-gate "$GATE"`，与其他评估共用模型准入。

用 `--candidate coverage-exempt --coverage-exempt-layer fact` 可以单独比较事实层独立于来源覆盖的效果。也可把 `--coverage-exempt-layer fact` 加到启用 `--retain-derived` 的来源投影对照中。两种实验均沿用已冻结的候选和交付预算。

同一题单比较多个组装方案时，可传 `--reuse-baseline PATH/answers.json`，引用一份完整的组装重答。入口检查同目录的计划、协议和题目归档摘要，逐题重建基线实际输入并复核原生响应，之后只重新请求候选臂。新回执保留参考文件指纹与复用标记。

中断后，沿用原参数、归档顺序和输出目录，加 `--answer --resume`。入口先复算已有答案和上下文摘要，再从第一对无完整回执的题继续。模型返回空正文的失败计入尝试分母，另一臂仍按同一协议执行。

##### MemoryArena 使用同一辅助模型

Travel 和 Shopping 的开发入口可显式使用同一套远程模型。启动前冻结向量、重排服务清单，运行时复核清单，归档实际收到的向量和排序响应。Advanced 可直接使用默认评估装配，完整候选通过宿主工厂注入同一个重排器。官方长上下文基础组沿用原生交互和判分。

```bash
uv run --no-project scripts/eval.py --panels travel --tier quick \
  --auxiliary-config benchmarks/askbi_auxiliary.toml
uv run --no-project scripts/eval.py --panels shopping --tier l2-3 \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --candidate-factory examples.evaluation_candidate:complete_with_shared_reranker \
  --generation-gate "$GATE"
```

本轮清单见 `auxiliary/manifest.json`。各原生回执记录实际收件，未触发的服务角色保留其调用数。与此前 E5、模型重排或其他控制条件的实验分别归档。

Shopping 启用 `--generation-gate` 后，官方 Agent、属性裁判及 SDK 记忆模型使用同一个生成准入目录。保持 Agent 的官方温度 1 和裁判的温度 0，两臂仍按既定协议复用同一首步动作。逐臂回执记录生成角色、响应模型、耗时及实际调用数，离线复核按角色重算。`d3dc8e6` 在 24 通过 90 项评估契约测试，并重新校验 88 个商品库文件。Advanced 对长上下文的三组已在 `$B/receipts/manual-SoBDbq2d/run` 启动，资产根为 `$B/receipts/shopping-24-runtime-PwKkkYxx/root`。该批为开发阶段基础线，原生外部竞品各需另行对照。

Shopping 可用 `--shopping-batch-episode-memory` 做写入批次消融。每一局官方 runner 完成后，将该局按原顺序产生的动作和观察一次提交给 SDK 的 `engine.observe(..., wait_for=WaitFor.INDEXED)`。同局内的模型输入及历史可见性沿用原生流程，批次在下一局召回前完成。来源版本、原文、顺序和历史摘要可复核。原生对照沿用既有写入协议。候选与对照的输入和评分按实际轨迹各自留存。配置会触发真实形成与索引工作，回执单列两者的开销与答题结果。

Shopping 原生回执同时记录每个购买步骤的环境重置、每次原生工具执行和完整交互耗时。`report.md` 和 `latency.json` 按各自采样单位给出 P50、P95、P99。首次重置可能含商品库冷启动。完整交互计时沿用实际首步复用规则，采样截至原生单步返回。配置的单步批量写入和属性判分分别发生在计时之后。

##### 开发轮怎样跳过重复工作

LoCoMo、LongMemEval-S 和配有原生 agentmemory 的 FactCon 支持三种开发模式。MemoryAgentBench 的共享辅助服务与官方 BM25 配对也支持 `--save-snapshots` 和 `--compare-from`，同时保留两侧重新作答和原生复判。保持模型、辅助服务、题单、轮次、运行环境和调度参数一致。以下示例在评估机上执行，沿用宿主注入的 `MODEL_ENDPOINT`、`BEST_MEMORY_API_KEY` 和已初始化的 `GATE`。将 `RUN` 设为第一条命令输出的绝对路径，目录中应有 `summary.json`。远程运行时所有路径都属于评估机。

```bash
common=(--tier l2-5 --panels longmemeval-s --rotation 2026-W51
        --auxiliary-config benchmarks/askbi_auxiliary.toml --generation-gate "$GATE")
uv run --no-project scripts/eval.py "${common[@]}" --save-snapshots
# 从下面两种重跑方式选择一种
uv run --no-project scripts/eval.py "${common[@]}" --fast-from "$RUN"
uv run --no-project scripts/eval.py "${common[@]}" --compare-from "$RUN"
```

| 模式 | 本轮重新执行 | 原运行需要提供 |
| --- | --- | --- |
| `--save-snapshots` | 两侧从空状态开始。在首次召回前封存存储副本 | 无 |
| `--fast-from` | 从头构建 BestMemory，重新召回、答题和判分 | 冷启动的完整有效对照、逐题归档和 `<panel>.verified.json` |
| `--compare-from` | 将历史库恢复到独立目录，两侧重新执行答题与评分。公开对照沿用其已发布上下文 | 保存过快照的冷启动目录及核验记录 |

三种参数互斥。缺省不保存快照。快速轮与快照重跑均不能再作为复用来源。对照复用要求所有对照题有效，快照重跑检查写入实现、实际装配和存储文件摘要。修改写入逻辑后请重新生成快照。带定时处理器的装配无法封存。开发轮耗时按实际执行阶段理解，正式 Full 禁用这三种参数。

`run/snapshots/<panel>/<历史摘要>/sdk/` 包含语义库、向量库和本地正文。FactCon 还需传入 `--factcon-agentmemory-runtime` 对应的原生安装目录。每个面板独立处理一段历史，确认全部事实落盘并关停服务后，封存 `agentmemory/`，再用新进程从副本开始召回。服务存活后仍需等待完整文本及向量索引。若冷启动触发原生索引重建，必须核对快照中所有仍可检索的当前事实的向量收件及原生完成标志。等待时间和向量收件单列于原生运行目录的 `restore-index.json`，不计入单题召回。使用 BM25 的 MemoryAgentBench 每份历史仅封存 SDK 侧，BM25 从完整原始文档重新构建。该模式可包含多个独立历史，每份历史的快照各自核验摘要并恢复到独立路径。快照含原始历史，请按原数据权限保管。

24 的 FactCon 32K 验证以 `dffc717b` 和同一冻结 Qwen 27B 预设，实际跑完 **3/3** 个冷启动与快照配对。两轮入模文本逐字一致，预设均 **2/3**，BM25 均 **1/3**，核验 12 份原生判分。快照使形成向量批次 **7→0**，冷启动形成 **4.86 秒**。本批总耗时 **22.41→189.33 秒**，暖启动一条 BM25 作答请求重试，累计耗时 **181.51 秒**。以上只证明跳过重复形成，单次总耗时受网关等待影响。原件 `$HOME/best-memory-eval/receipts/shared-bm25-snapshot-176W4i2L/report.md`，复核 `verified.json` SHA-256 为 `8b5d437f653f0d817c3b2abf3620e4a320a155325f7cc41ae79514e3fb7fa640`。

共享辅助服务的对话开发轮和 MemoryAgentBench 开发轮将 SDK 结构化请求单次传输超时设为 90 秒。对话开发轮使用默认 Advanced 和共享生成限流时，单段历史最多并行提取两组独立画像。每个实例仅复用上一轮相同查询和相同候选文本的重排分数，保持原候选顺序和重复位置。

##### 从 MemoryAgentBench 归档重跑召回

MemoryAgentBench 归档的 `question.raw` 是原生召回查询，`question.text` 是答题模板中的格式化问题。重跑只改召回策略时，从公开开发轮的逐题归档导出原始查询。以下命令取冻结顺序中的第 101 至 200 题，要求整个指定范围已经归档。

```bash
PYTHONPATH=src:benchmarks "$B/venv/bin/python" benchmarks/freeze_mab_recall.py \
  --receipt "$RUN/eventqa-full.json" --start 100 --count 100 \
  --output "$NEW/native-recall-queries.json"
```

使用清单的 `samples[].query` 调用 SDK。完整答题提示仍按原生评估构造。清单绑定原生回执和各题归档摘要，离线复判会从官方输入核对召回查询和答题问题。已有公开成绩的协议更正见[原生召回查询复验](advanced.md#memoryagentbench-原生召回查询复验)。

新建的公开开发轮启用本地归档时，`sdk_recall_input` 声明 SDK 入口收件协议。流水线实际收到的请求查询按 UTF-8 计算 SHA-256，摘要同时写入配置臂的原生回执与逐题召回归档。导出和复判均校验对应摘要。请求遇到禁存候选时清除召回归档中的摘要，正式留出也不启用这项归档。旧回执缺少这一协议字段时，沿用原始问题与官方输入的校验。

##### 共享生成服务的并行调度

`scripts/eval.py` 的 `--jobs` 限制同时执行的任务数。Linux 上共用 `--generation-gate` 的多任务评估会在派发前检查 CPU、可用内存和 I/O 等待压力。超过 `benchmarks/speed_policy.toml` 的警戒线后只保留一项新任务的容量，已派发的任务可以正常结束。

LoCoMo 和 LongMemEval-S 的 SDK 开发评估同时使用 `--auxiliary-config` 与 `--generation-gate` 时，每个面板默认按日间最高历史档并行处理至多 4 份独立历史。传 `--history-jobs 1` 可恢复串行。每段历史单独入库，形成、答题与辅助模型调用分别记账。题内两臂先后次序仍由冻结题单决定。并发上限写入运行配置和原生回执，续跑要使用相同配置。正式评估和本地 E5 路径沿用串行历史。

在 Linux 评估机使用 Python 3.11 及以上版本。多个进程共用一个已初始化的生成目录，每个目录只运行一个调度器。确认 `$GATE/limit` 等于策略首档，默认值为 2。

```bash
python benchmarks/shared_gate_controller.py --generation-gate "$GATE" --continuous
```

策略来自 [speed_policy.toml](speed_policy.toml)，可传 `--speed-policy` 指定其他冻结文件。上海时间工作日白天逐档探测 2 → 4 → 8，22:00 到次日 09:00 和周末全天可进一步探测 16 → 24 → 32。上限覆盖整个目录下的所有参评系统、任务和裁判请求。每 30 秒记录在途采样、主机压力、成功数、失败数与生成 P95。任务单独保存生成记录时也向共享目录写入耗时和成败，供同一调度器统计。

每档至少观察 180 秒。持续有请求等待且主机有余量才试升。吞吐增益低于 10% 或 P95 超过前档的 1.5 倍时回退。一次失败暂停试升，30 秒内至少两次失败或主机告急则退到 1 并冷却。降档只约束新请求。调度依据是生成吞吐，成绩仍按原生有效配对计算。

`--continuous` 空闲 10 分钟后恢复初始档并继续等待。改用 `--duration 43200` 可运行最多 12 小时，限时模式空闲 10 分钟退出。正常终止时恢复初始上限。人工调整容量或原生 MemOS 调度器接管时退出，保留接管方设置。正在运行的批次保留原任务数与回执，下一轮才使用新的独立题对和历史并行数。

##### 锁定跨任务的官方 Advanced

先在评估机的干净检出上为当前主候选 `qwen38-27b` 生成一份清单。使用已核验运行的共享辅助模型清单和统一 Qwen 的 `MODEL_ENDPOINT`。生成清单时会重新核验辅助模型服务并启动临时持久化实例，不发起形成或答题。

```bash
PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks:$B/omni-deps" \
  "$B/omni-venv/bin/python" -P benchmarks/freeze_advanced.py \
  --auxiliary-manifest "$SHARED_AUXILIARY_MANIFEST" \
  --budget 48000 --limit 160 --output "$FROZEN_ADVANCED"
```

跨任务复验可在统一入口传 `--candidate-freeze "$FROZEN_ADVANCED"`。它使用同一份已核验的装配清单，执行前检查 SDK 和工厂树、候选配置指纹、Qwen 网关、辅助模型清单、记忆预算和本地持久化；启动实际实例后再次核对插件装配。在运行记录保存清单 SHA-256。远端启动填写评估机上的绝对路径。

例如在 24 使用 `uv run --no-project scripts/eval.py --panels locomo --tier dev-pool --candidate-preset qwen38-27b --auxiliary-config benchmarks/askbi_auxiliary.toml --candidate-freeze "$FROZEN_ADVANCED"`，并按原生对照需要补齐题单和对手参数。Persona 的分组原生命令直接运行已冻结 checkout，可由宿主设置 `BEST_MEMORY_EVAL_CANDIDATE_FREEZE="$FROZEN_ADVANCED"`，沿用相同校验。已运行的历史对照继续使用各自原回执。

##### Qwen 预设的双入口原生验证

24 使用 `21eada99` 从统一入口运行 `qwen38-27b@1.0.0`。FactCon 32K 单跳走 MemoryAgentBench 原生问答及评分，ALFWorld 走 AgentMemoryBench 原生交互。两个入口使用同一 `--candidate-freeze`，核对实际装配摘要 `99d7db03f86e9defb748387a266dcfd3073429fb041a43191d0f9b53ffffaed9`、SDK 配置摘要、预设版本、同一 Qwen 27B 网关、Conan 1,792 维、alime、共享准入及 **48,000 字符、160 条** 上限。原生竞品共用 Conan，无 alime 重排调用。

| 原生公开开发小样 | 共同有效 / 计划 | Qwen 预设 | 具名原生对照 | 胜 / 平 / 负 | 候选召回 P50 / P95 / P99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 3/3 | 2/3 | agentmemory 2/3 | 0 / 3 / 0 | 0.421 / 0.548 / 0.548 秒 |
| ALFWorld 连续开发前缀 | 3/3 | 2/3 | SkillNudge + streamICL 2/3 | 0 / 3 / 0 | 0.373 / 0.672 / 0.672 秒 |

FactCon 独立复算 **6** 个原生判分和 **6** 份答题请求，核对原生对照在形成和召回分别取得 **2,310** 及 **3** 份向量收件，对照召回 P95 **0.826** 秒。候选分别核验向量 **10** 次、重排 **3** 次。原生 ALFWorld 独立复放 **3/3** 对，核对候选 **48/48** 次、对照 **47/47** 次动作模型收件，候选向量和重排分别核验 **7** 及 **2** 次。对照独立召回延迟及两项首 Token 未采集。两项差距均为 **0 个百分点**，此轮用于接入核验。FactCon 32K 采用已原生复跑的 agentmemory 作为指定项目对照，结论单列到 32K 单跳。基础线、其他竞品和正式留出未参与这两个题单。

24 的 `$B/receipts/qwen38-preset-cross-task-McbrgJWk/report.md` 链接题单、模型收件、分阶段延迟与复跑命令。清单 `frozen.json` SHA-256 为 `aa53ccb5b0af1886e8e2c58e4a91d6485b645d40e6db3cec98fd84d696695eed`，跨入口复核 `cross-task-audit.json` 为 `0a1a18c22b51df8f2ab214447a2f31f45ff268bf563386369b78771da6b7db10`。SDK／HTTP **396** 项、评估契约 **146** 项通过。

##### 登记 Qwen 预设前的历史运行

24 的历史统一清单为 `$B/receipts/unified-advanced-48k-WCgvO3Bs/frozen-advanced.json`，SHA-256 为 `fd10a36b8df98dc358857c4b779c1bdc268a56bd9bc68a7e0e8b2398ee9ac4dd`。PersonaMem-v2、LongMemEval-S、LoCoMo、ALFWorld 的启动预检使用 48,000 字符、160 条及同一运行时装配摘要 `0da6d077a17b7ac5fdc7be38f1dd830f37115bb21b67910277574c0c9c221d19`。历史 LongMemEval-S 的 60,000 字符预算被清单拒绝。预检用统一模型构造器核验装配，原生行动入口另外核验。预检未读取测试历史或调用生成。回执 `cross-task-preflight.json` SHA-256 为 `8cc424ffaeb36b831907a5b0157d6e83223e1dcfc008dee8d05accdca2a253e5`。

##### 统一预算的原生开发配对

24 使用上述历史清单运行当时的官方 Advanced。每项的完整可见历史、竞品、原生提示和判分各自固定。生成统一为 Qwen 27B，辅助调用共享 Conan 和 alime，按候选及竞品实际使用记录。本表的小样属于公开开发验证，最终留出保持封存。

| 面板 | 原生主对照 | 共同有效 / 计划 | Advanced | 对照 | 差值 | Advanced 胜 / 平 / 负 | 在线召回 P95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| PersonaMem-v2 | MemOS OSS | 16 / 16 | 4 / 16 | 4 / 16 | 0 个百分点 | 1 / 14 / 1 | Advanced 1.95 秒，MemOS 3.30 秒 |
| AgentMemoryBench · ALFWorld | SkillNudge + streamICL | 3 / 3 | 2 / 3 | 2 / 3 | 0 个百分点 | 0 / 3 / 0 | Advanced 0.62 秒，竞品未采集 |
| LongMemEval-S | MemOS OSS | 3 / 3 | 2 / 3 | 2 / 3 | 0 个百分点 | 0 / 3 / 0 | Advanced 2.21 秒，MemOS 7.91 秒 |
| MemoryAgentBench · FactCon 单跳 32K | 原生 agentmemory | 3 / 3 | 0 / 3 | 3 / 3 | −100 个百分点 | 0 / 0 / 3 | Advanced 0.39 秒，竞品 0.78 秒 |
| LoCoMo | MemOS OSS | 2 / 3 | 1 / 2 | 2 / 2 | −50 个百分点 | 0 / 1 / 1 | Advanced 0.67 秒，MemOS 3.74 秒 |

Persona 的两份完整历史各有 10 和 6 题。两份历史来自已批准的公开开发范围，选样时对 1,158 份项目回执复核了既往接触记录。两个隔离 MemOS 后端分别从空状态写入，按历史交替双臂顺序。原生复核覆盖 16/16 对，两臂上下文全都不同，16 道 Advanced 召回中已登记的快捷分支触发 0 次。本批没有重新运行 BM25 或 Full Context。原件为同目录下 `persona-public-native-rxNLp0rW/report.md`，`verified-rollup.json` 摘要为 `cb20b4dcb0ad95d8d728686b60a1d558dd7788f012b77720933eb66ae5ad1656`。

ALFWorld 从 `train_valid` 冻结三个不同开发场景。按 90 份已识别的原生回执核对接触记录，并排除两份保留面板。首次走原生入口时，轨迹回放包装器被识别为 SDK 的模型插件，统一清单按预期拒绝。提交 `439dea8` 将评估回放挂在原 SDK 模型实例上，严格校验保持生效，126 项评估契约通过。修订后沿用原三局计划，实际候选装配摘要与统一清单逐项一致。原生环境离线复核两臂全部 6 次环境运行。三次首轮召回中，首局空库跳过模型重排，后两局执行检索和重排。Advanced 画像处理器每局触发一次，生成 0 条画像。SkillNudge 的五局整理窗口未满，两次成功轨迹进入 streamICL。三局结果只能反映此轮可见反馈和记忆状态。

ALFWorld 原件为 `alfworld-frozen-live-sZ6UFLxM/alfworld.json`，摘要为 `a28024d5afe13cdab89c758524f02e85669621dd6255484b41fa9e1e3cbdb844`。运行后的自动复核继承了候选冻结环境变量，因离线命令未构造候选而退出。移除该变量后用同一提交执行 `replay_alfworld.py --completed-prefix`，独立复核原始三局，不重新调用模型。`independent-native.json` 摘要为 `ef90193e2539b78718426d1b2979646dad4a531ece05cc7c0c893554699538ff`。`8799798` 补齐离线动作复核的清单校验。保留原冻结环境直接重放三局也已通过，回执 `alfworld-frozen-verification-xaimLhes/verified.json` SHA-256 为 `3373b87c6f009ce7b4e1a17f3abfaab0f0c32f2e4702c7c29b08899d41629d9e`。复核覆盖动作和原生得分，SDK 插件与入模证据保留在原始运行归档。

LongMemEval-S 在 `longmem-public-native-OY0I0Xex` 冻结原开发池前 3 题，同一清单生成 Advanced 上下文，MemOS 从新后端按 48,000 字符重新检索，然后双臂原生重答和独立复核。共同有效 3/3 对，逐题判分一致，12 次答题及裁判响应全部核验。原生答题和评分墙钟 **169.22 秒**，包含网关等待。Advanced 召回快捷分支 **0/3**。`native/pair/verification.json` SHA-256 为 `97e6e3d6da07a2d66a70307993115ff46c964046935835d3ad39030270f2bcf1`。该轮原生 MemOS OSS 同环境复跑已核验，最强竞品覆盖待验证。历史 60,000 字符对照单列。LoCoMo 的三题公开复验运行于 `locomo-public-native-bqjMGrpM`，包含两份完整对话，同配置对照重新运行 MemOS OSS。MemOS 一题触及答题上限且无正文，两道共同有效题已离线独立复核。召回延迟另按三道已完成召回计算。首次自动复核缺少当时的三路并发参数，补齐后重放同一份对照检索和答题回执，新增生成请求为零。复核原件 `offline-audit-It3wCoxf/verified.json` 的 SHA-256 为 `cdbc20fff9939170188119038ed3695144544b8617f373f95f7969c91b988e78`。`689e4bc` 让后续离线复核直接读取原始并发参数。两项对话基准已有旧公开全量回执，当前扩测归入公开复验，独立验证另行冻结。MemoryAgentBench FactCon 单跳 32K 从一份已接触开发历史按冻结计划取三题。原生 agentmemory 从空状态重建，全部题目和两侧判分均已独立复核，原件在 `factcon32k-public-native-Podlecf3`。在 24 打开统一目录的 `report.md` 可查五个面板。运行同目录的 `rollup.py` 可按现有回执刷新 `report.md` 和 `verified-batch.json`，不发起模型调用。在途批次退出前由同目录的观察脚本更新汇总。

统一清单校验 SDK 实现、参数、装配、生成模型、网关、共享辅助模型与记忆预算。原生入口继续保留各自的超时和工具协议。当前 Omni 对话的结构化形成调用设为 90 秒，ALFWorld 和 Persona 入口的相应客户端读取超时为 180 秒。跨任务汇总保留这一差异。

##### FactCon 32K 公开跨长度复验

`--panels factcon-sh32k` 可用 `--tier check-20` 从冻结池分层抽样 20 题，或用 `--tier dev-pool` 跑全部 100 道单跳题。题单位于评估根目录的 `receipts/product-v1-factcon-sh32k-dev-panel.json`。复跑原胜出配置时在 24 的冻结检出运行，传入原 `--candidate-factory examples.evaluation_candidate:session_evidence` 和原 `--candidate-config`，以及 `--auxiliary-config`、`--factcon-agentmemory-runtime`、`--generation-gate`。记录同模型下两臂的原生评分和实际向量收件。加 `--prepare-only` 可在 24 核对冻结题单、输入文件和原生 agentmemory 安装摘要，不发起生成。与原 262K 配对同时报告时，保留 32K 的 100 题完整结果，并另列去除归一化题面重合项后的分母和成绩。

`--tier l2-5` 可在同一个开发池中取五题。以下命令在 24 的已提交检出中使用同一轮换名、同一份 32K 历史及共用 Qwen、Conan、alime 配置，分别运行原 Advanced 和组装前筛选的候选。两次均独立运行原生 agentmemory。作用于 SDK 的唯一配置差异是提供第二次的 TOML 覆盖。归档中保留两次的实际装配、原生判分和完整候选证据。

```bash
uv run --no-project scripts/eval.py --root "$B" --panels factcon-sh32k \
  --tier l2-5 --rotation "$ROTATION" --output "$BASELINE_RUN" \
  --candidate-factory examples.evaluation_candidate:shared_advanced_from_config \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --factcon-agentmemory-runtime "$AGENTMEMORY" --generation-gate "$GATE"

uv run --no-project scripts/eval.py --root "$B" --panels factcon-sh32k \
  --tier l2-5 --rotation "$ROTATION" --output "$CANDIDATE_RUN" \
  --candidate-factory examples.evaluation_candidate:shared_advanced_from_config \
  --candidate-config examples/advanced_ranked_passages.toml \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --factcon-agentmemory-runtime "$AGENTMEMORY" --generation-gate "$GATE"
```

重复消融时，可在第二条命令追加 `--factcon-control-from "$BASELINE_RUN"`。它要求同一开发题单、原生判分、主机、网关、辅助模型和证据预算，候选 SDK 配置可以单独变更。评估器先核验对照的原问题、判分、实际请求及向量收件，再复制对照回执。候选仍从空库独立写入、召回和作答。报告将复用的向量及判分与本轮实际调用分别记录。远端命令传入已完成对照运行的绝对目录。需要两侧同时重跑时省略该参数。

##### 核对原生失分与实际交付

可对已完成归档的 MemoryAgentBench 公开开发配对运行下面的事后诊断。适用面板使用原生子串匹配评分。候选侧从原运行的持久化库重开精确版本和区间，原生 agentmemory 从保存的检索结果重建实发片段。核对模型输入后，统计参考字面是否位于历史、问题和实发证据中，以及有无同时触及输出上限。已有原生判分保持有效，字面出现不代表语义充分。诊断不调用模型，参考答案只在复核过程中读取。

```bash
PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks:$B/memoryagentbench-deps:$B/arena-deps" \
  "$B/venv/bin/python" -P benchmarks/replay_screen_grades.py \
  --root "$B" --run-dir "$BASELINE_RUN" --panel factcon-sh32k --reference-coverage \
  --output "$BASELINE_RUN/reference-coverage.json"
```

直接使用 `--reference-coverage` 还可按实际交付正文的位置统计参考字面首次出现的四分位。只对能按原顺序重建且参考词出现在历史、未出现在题面的证据计算位置。按归一化正文字符统计，区间之间不拼接匹配。报告另分答错和到达原生输出上限，各项仅用于开发诊断。原生评分及宿主选材流程保持原协议。

MemoryAgentBench 原生复判沿用原运行的 Python 和依赖目录。复核器会检查回执记录的依赖版本。不同版本的分句器即使读同一份资源文件，也可能改变长文分块、BM25 排名和入模文本。

| 已接触的公开开发范围 | 共同有效 | Advanced／原生 agentmemory | 交付参考字面 | Advanced 有参考字面的错题／其中触及上限 | Advanced 缺参考字面的错题／其中触及上限 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 单跳 32K，旧统一清单 | 3/3 | 0/3 · 3/3 | 2/3 · 3/3 | 2／1 | 1／1 |
| FactCon 单跳 32K，`8837e14` 当前装配复验 | 3/3 | 0/3 · 3/3 | 2/3 · 3/3 | 2／1 | 1／1 |
| FactCon 单跳 32K，旧统一清单完整开发历史 | 100/100 | 38/100 · 83/100 | 82/100 · 100/100 | 44／30 | 18／15 |
| FactCon 单跳 262K，历史统一清单 | 99/100 | 18/99 · 69/99 | 67/99 · 97/99 | 49／45 | 32／27 |

本次在三份回执合计独立复算 **211** 个已保存判分。两轮 32K 使用同三道题。当前 `8837e14` 的同题复验复用已核验的原生 agentmemory 对照，从空状态重新运行 Advanced，证据正文与旧版 **3/3** 逐字一致，原生判分逐题一致。两版 Advanced 召回 P95 为 **0.39／0.54 秒**，样本量各三。agentmemory 的 **0.78 秒**为原对照的召回耗时。两份冻结清单除 SDK 树外，实际装配的变化只出现在重排器的源码摘要。当前独立审计 `current-32k-three/independent.json` SHA-256 为 `6897e165fe779c8cd6bc6ea87a1b4a32ba9fc0f6132d56cd484cf38dae62848b`，逐题对照 `comparison.json` 为 `c5d8cb8304a45dc804465432801967778141093b3dd7e628fd48253d122159e7`。262K 使用原运行器代码和新增审计逻辑复核，回执 `262k-public.json` 为 `25be1ff20876e550ab99ab867b3013463023752be649535093ea65683e7922ec`。这些文件位于 24 的 `$B/receipts/native-reference-audit-skjDAjDi/`。

旧统一清单上的 32K 完整 100 题扩测已结算，位于 24 的 `$B/receipts/unified-advanced-48k-WCgvO3Bs/factcon32k-unified-100-WD4Vg94C/`。统一清单、预算、评分和共享模型沿用原三题，在线从空状态重跑原生 agentmemory。Advanced 相差 **−45.00 个百分点**，**6 胜、43 平、51 负**。Advanced 和原生 agentmemory 各触及输出上限 **45/100** 和 **5/100** 次，均判错。两方的入模正文字符中位数为 **34,462／6,239.5**。Advanced 召回 P50/P95/P99 为 **0.38/0.59/0.62 秒**，原生 agentmemory 为 **0.52/1.14/1.26 秒**。Advanced 记录的延后检索分支触发 **0/100**。本轮未重新运行基础 BM25 或 Full Context，未测首 Token。100 题均来自一份已接触的公开开发历史。

运行约 **697 秒**。原生 agentmemory 的 **2,310** 次形成向量和 **100** 次召回向量均核验收件。首次复核进程缺少 PyArrow，使用缓存的原生依赖启动独立复核后，按原题、正文和回复重算全部 **200** 个判分，新增生成请求为零。原生回执 `run/factcon-sh32k.json` SHA-256 为 `a306e33f2b5d9b97234030e6784d1d08193a6fd18a6126558448ae25649d7df0`，`reference-coverage.json` 为 `2204a5f3cdbe1ab7d8a8bcef0c96034cc460a3500a5048972f07cecfa3afdbc8`。

##### Travel 原生 Hy-Memory 对照

开发集同时启用原生 Hy-Memory、本地归档和共享生成限流时，两组默认在独立进程与各自的回环环境中并行执行，共用生成配额。传 `--travel-serial-arms` 可切回串行。开发集关闭 Agent 思考时，两侧单次传输超时默认为 60 秒，开启思考时默认为 300 秒。复验需要与曾用 300 秒超时的关闭思考批次对齐时，传 `--travel-no-agent-thinking --travel-agent-timeout-seconds 300`。同一个超时值用于双方 Agent，并从两侧网关收件复核。它不修改记忆形成、Agent 步数或工具。排队和重试会增加总耗时。独立验证探针保留串行及 300 秒超时。双方收到模型标识正确且正文、工具调用均为空的 `stop` 回包时，在同一原生步骤内原样补发一次。协议和报告保存这次补发的收件。再次收到空回包时，仍保留失败及原始轨迹供核验。旧协议继续按原提交复现。

使用固定提交 `d8138b501a755f662a024f7e8eb879613eabf1d3` 的 Hy-Memory SDK。24 已核验依赖并启动原生配对，服务端使用 FastAPI 0.115.14 与 Starlette 0.46.2。各次运行使用空状态目录。模型网关和密钥由宿主注入。启用 `--generation-gate` 时，两端须指定同一个限流目录。限流覆盖官方 Agent、Advanced 宿主模型及 Hy-Memory 形成和召回。报告核对两侧生效的准入身份，并记录 Agent 请求的等待耗时。

```bash
(
  PYTHONPATH="src:benchmarks:$HY_MEMORY_SOURCE" "$HY_MEMORY_PYTHON" benchmarks/hy_memory_travel.py \
    --state "$D/hy-state" --port 18953 --auxiliary-config benchmarks/askbi_auxiliary.toml \
    --generation-gate "$GATE" >"$D/hy.log" 2>&1 &
  worker=$!
  trap 'kill -TERM "$worker" 2>/dev/null || true; wait "$worker" || true' EXIT
  for attempt in {1..120}; do
    kill -0 "$worker" || exit 1
    if curl -fsS --max-time 2 http://127.0.0.1:18953/benchmark-contract >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  curl -fsS --max-time 2 http://127.0.0.1:18953/benchmark-contract >/dev/null || exit 1
  uv run --no-project scripts/eval.py --panels travel --tier quick \
    --auxiliary-config benchmarks/askbi_auxiliary.toml --travel-hy-memory-url http://127.0.0.1:18953 \
    --generation-gate "$GATE"
)
```

两臂使用同一个原生 Agent、题单、环境、工具和确定性判分。Hy-Memory 根据实际记录的工具 ID 配对输入与返回，带工具轨迹走 Working，起始行程和无工具观察走 Chat。返回上下文由 Hy-Memory 的多路检索生成。运行前核对 worker 为空状态、同一 Qwen 网关、共享辅助清单及预算；结束时核对每组完整写入和召回顺序，保留调用、响应模型以及辅助服务的实际触发角色。Travel 的 Qwen 传输重试沿用同一请求，逐次日志保存到 `travel-native-logs/*-gateway.jsonl`。公开榜单配置和成绩单独验证。

原生 Agent 返回 `length` 且正文和工具调用均为空时，可在共享辅助模型的 Travel 新批次添加 `--travel-retry-empty-length`。两臂均可在同一原生步骤内原样补发一次。评估器按请求摘要校验补发，使用新批次的完整配对回执判分。

原生 Hy-Memory 开发对照可以通过 `--travel-memory-timeout-seconds` 设置两臂本机记忆服务 HTTP 请求的超时，包括初始化、写入与召回。这个时限与 Agent 网关时限分别写入协议。省略该参数时使用原生客户端的 300 秒默认值。

对于启用本地归档和共享生成限流的 TypeScript 配置候选，公开开发分片中只有一个完整行程组时，候选臂完成后会保存 `travel-native-logs/candidate-arm.json`。该回执绑定原生行程、记忆交付、网关记录及候选装配。若同批 Hy-Memory 后续失败，可以在新目录以同一冻结协议和新启动的原生 Hy-Memory 实例重跑，向 `official_memoryarena_travel.py` 传入 `--resume-travel-from <中断的 travel.json>`。恢复核对旧候选的原生轨迹、摘要与网关记录，继续执行原生对照，最终仍用官方入口复算双方判分。原候选存储留在恢复来源目录，可通过结果中的 `resumed.candidate_arm_source` 找到。

也可以在新目录添加 `--travel-no-agent-thinking` 运行开发消融，并沿用原 `--rotation`。两侧 Agent 同时关闭思考。Qwen 模型、输出上限、工具、记忆形成角色及评分按本轮协议记录。关闭思考的结果单独报告，需要新的两臂完整原生回执。

完成的 Hy-Memory 配对可用 `benchmarks/audit_travel_results.py --root "$B" --run-dir "$TRAVEL_RUN"` 离线重建原生提交并核对官方评分。该命令同时核对原生计划的步数、模型收件、辅助模型契约和失效调用的同请求重试。

按组分片的配置候选与原生 Hy-Memory `dev-pool` 配对使用 `benchmarks/merge_memoryarena_shards.py --task travel --development-screen`，传入冻结题单、数据、上游目录和各分片的 `--receipt`。合并器复现完整开发题序，核对每份分片的对照指纹及原生 Hy-Memory 收件，再汇总官方 PS、SPS 和 SR。100 位共同有效旅行者的门槛在合并时核验。

Math 或 Physics 开发池还在运行时，可用同一合并器的 `--task math --split dev --completed-papers` 复判已经完整落盘的原生论文分片。传入原冻结题单、数据、上游目录和已完结分片的 `--receipt`。输出保留完整论文清单与计划分片数，并记录参与复判的论文及回执摘要。完整批次结算继续使用默认模式。

运行 `official_memoryarena_math.py` 时可用同一冻结评估版本和原输出路径续跑。运行器先核对各臂的官方逐会话日志与动作摘要。已完整且通过核验的臂直接读取收件，SDK 记忆服务在该臂确实需要执行时才启动。候选已完成时可以续跑进程内的原生长上下文对照，即使候选使用的辅助服务暂时不可用。

###### 重放 Travel 最后一步

`diagnose_travel_finalization.py` 从已复核的单组开发回执重建末步的原生请求。默认离线核对摘要。指定 `--live-rounds` 后，从相同的冻结历史比较工具选择、是否提供工具和是否明确要求收尾。每个结果独立经过官方行程解析和槽位核对，原生整组回执保持原判。新本地归档的 Hy-Memory 原生记忆返回保存在 `travel-native-logs/external-contexts/`，由已结算回执绑定；旧日志中被截断的场次只标记缺档。

```bash
PYTHONPATH="src:benchmarks:$TRAVEL_ROOT/arena-deps:." "$TRAVEL_ROOT/omni-venv/bin/python" \
  benchmarks/diagnose_travel_finalization.py --root "$TRAVEL_ROOT" --run-dir "$TRAVEL_RUN" \
  --output "$NEW_RECEIPT" --live-rounds 1 2 --variants auto none without_tools final_request \
  --generation-gate "$GATE"
```

网关和凭据沿用原生评估的环境注入。离线时省略 `--live-rounds` 和 `--generation-gate`。评估输出记录请求摘要、模型收件和实际输出，使用新文件保存。此入口用于开发阶段的冻结回放，完整轨迹继续用官方 runner 从空状态执行。

已有末步收尾记录时，传 `--variants final_request compact_final_request` 对照原末步请求和完全重复只读工具批次去重后的请求。离线模式先核对原请求摘要并记录正文长度变化。真实重答的 `--live-rounds` 只接受原先实际触发末步收尾的轮次，保持同一末步指令、评分器和历史。原生整组指标继续使用冻结原件。见[开发回执](advanced.md#终答前的完全重复工具返回消融)。

已接触的开发回执可以用 `--variants final_request review_final_request --live-rounds 2 4 5 7` 对照原终答重跑与基于已提交草稿的约束复核。复核输入沿用原始问题、记忆和工具证据，保持关闭工具及原有终答格式。裁判参考只在答复生成后使用。验证划分中的冻结回执不参加这个真实重答实验。见[草稿及答题回执](advanced.md#原生草稿复核与行程字段失分)。

`--variants slot_revision --live-rounds 1 2 3 4 5 6 7` 在相同冻结开发入口改为生成日期、字段和值的 JSON 补丁。引文必须能在实际的用户或工具消息中定位，补丁只能替换合法日期和字段。报告分别记录模型提案、程序校验、合并后正文及原生分数。仍沿用原共享网关并传 `--generation-gate`，结果用于实验对照。见[配对审计及离线复算](advanced.md#把终答变更绑定到日期和字段)。

`--variants final_request constraint_request --live-rounds 1 2 3 4 5 6 7` 对照原终答与追加约束索引的终答。每轮只从当轮用户请求提取一次，两臂共享经过原文校验的日期、字段及条件。模型、历史、工具调用、可见结果和原生判分与其他冻结重答一致。使用已对照复核的同请求重答时，可以只传 `--variants constraint_request`，再按事先固定的轮次映射核对两边回执。见[约束索引和配对结果](advanced.md#从当前请求提取约束索引)。

###### 连续重跑 Travel 收尾消融

开发轮可以为两臂同时加 `--travel-final-response-step`。前 29 步沿用原生 Agent 和工具，第 30 步关闭工具并明确要求提交行程，没有额外增加模型步数。此前已提前提交的旅客不触发收尾介入。模型、航班库、初始行程、原生评分和组内顺序都沿用冻结运行，新生成的行程照常进入下一位旅客的记忆。回执在 `agent_final_response` 绑定实际协议，逐步留存 `final_response` 标记，报告注明使用原生评分器的开发消融。冻结原生榜分继续使用原协议。

```bash
uv run --no-project scripts/eval.py --panels travel --tier quick \
  --rotation 2026-W51-hy-memory-24-complete-v3 --root "$TRAVEL_ROOT" --output "$NEW_RUN" \
  --travel-no-agent-thinking --travel-final-response-step --arena-background \
  --candidate-factory examples.evaluation_candidate:complete_with_shared_reranker \
  --candidate-config examples/complete_background.toml --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --travel-hy-memory-url "$EMPTY_HY_WORKER" --generation-gate "$GATE"
```

每轮使用新的 Hy-Memory worker 和状态目录。组 96 的固定 rotation 用于复验已见旅行组。结束后用 `audit_travel_results.py --root "$TRAVEL_ROOT" --run-dir "$NEW_RUN"` 复算两臂及末步调用。`diagnose_travel_finalization.py` 离线模式还可重建该变体的原文输入。两份回执按协议分别报告。

末步收尾、字段修补和约束索引都属于 Travel 专项诊断。结算回执的 `evaluation_scope` 和中文报告会标明收尾介入；通用成绩由官方 Advanced 和原生协议独立评估。使用 `--auxiliary-config` 时，官方 Advanced 始终由同一个共享辅助模型工厂构建，结算时核对实际 SDK 设置与工厂摘要。生成 gate 和历史并发只影响运行调度。需要复验旧版画像并行与重排缓存时，可以显式指定 `--candidate-factory examples.evaluation_candidate:parallel_advanced_with_shared_reranker`。

用同一原生执行器补跑官方 Full Context 基础线时，指定已结算且复核成功的单组开发回执。使用相同 Qwen、题序、思考、工具、步数、末步规则和共享准入。原生批次沿用原生末步，开启末步收尾的参考继续采用收尾消融口径。官方长上下文保留自己的 120,000 Token 预算，单列为基础线。保存完整返回上下文和每步模型收件。只有整组完成才写 `control.json`，传输失败的原始日志仍在新输出目录。

```bash
PYTHONPATH="src:benchmarks:$TRAVEL_ROOT/arena-deps:." "$TRAVEL_ROOT/omni-venv/bin/python" \
  benchmarks/travel_full_context_control.py --root "$TRAVEL_ROOT" \
  --reference "$TRAVEL_RUN" --output "$NEW_CONTROL_DIR" --generation-gate "$GATE"
```

###### Travel 独立验证底稿探针

`--travel-validation-probe` 在预登记的 v2 验证划分抽取一个完整连续组。保留组内顺序、初始行程、工具和原生评分，沿用双臂末步收尾。启动时登记整份底稿，包括共享该底稿的其他旅行组。若该底稿已派发过探针，或验证全量已经派发，会终止启动。正式覆盖审计读取同一份登记。最终测试划分保持封存，探针结果按验证小样单列。

```bash
uv run --no-project scripts/eval.py --panels travel --tier quick \
  --rotation 2026-W51-travel-independent-closing-v1 --root "$TRAVEL_ROOT" --output "$NEW_RUN" \
  --travel-no-agent-thinking --travel-final-response-step --travel-validation-probe --arena-background \
  --candidate-factory examples.evaluation_candidate:complete_with_shared_reranker \
  --candidate-config examples/complete_background.toml --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --travel-hy-memory-url "$EMPTY_HY_WORKER" --generation-gate "$GATE"
```

24 的 `$B/receipts/travel-intact-new-itinerary-El8NGZ2f` 冻结了组 188 与五位旅客。此前从 45 份已落盘的历史回执核对 30 个开发底稿，组 188 的底稿和原生问题与这些回执无交集。选样文件 `probe-plan.json` 的 SHA-256 为 `6c9ac34ed8ebf5c0c9f33bb0bdf7d105c04988858f8d54d376c6a4c3b5446097`。派发后的 `probe-exposure-audit.json` 为 `c9294b97aee0107c7db33ef7bba49b7e94125722aacdfa153b7d5e93d7e80902`，验证共七个底稿、已登记一个，最终测试八个底稿均无已登记接触。使用同一个资产根运行 `audit_travel_results.py`，它会重抽样并核对实际回执与底稿登记。探针重复运行须使用另外尚未接触的底稿。

24 的开发轮使用 `$B/receipts/travel-24-runtime-l0LwTfur/root` 作为资产根，从空 worker 开始配对 Advanced 与 Hy-Memory。两臂同样关闭 Agent 思考，结果目录为 `$B/receipts/manual-jlen1GdJ/run`。`03112d1` 在 24 通过 89 项评估契约测试。worker 源码、依赖及空状态契约保存在 `$B/receipts/travel-hy-24-nUSf7l1V`。

##### Travel 后台形成开发对照

使用通用完整 SDK 候选和 [TOML 装配](../examples/complete_background.toml)。适配器让原生新增观察只等待持久化提交。SDK 的原处理器和索引任务继续使用本组已提交历史并在变更时唤醒。当前装配将单独超出本次预算、尚无有效区间的原文转换为受限摘录，再交给现有重排和组装。旧候选的空交付回退仍可用对应提交复现。独立原生组运行结束时保存尚未完成的进度并取消在途任务。宿主评估配置只决定何时等待，记忆策略不接收基准或组的身份。

```bash
uv run --no-project scripts/eval.py --panels travel --tier quick \
  --candidate-factory examples.evaluation_candidate:complete_with_shared_reranker \
  --candidate-config "$CANDIDATE_TOML" --arena-background \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --travel-hy-memory-url "http://127.0.0.1:18953" --generation-gate "$GATE"
```

两臂从各自空环境按原生顺序运行。候选每次召回前保存最近提交的序号、各任务已提交的偏移和调度状态，同时记录写入等待、独立的召回模型调用数及累积后台生成尝试。每组另有 `background-before-close.json`。根据偏移与提交序号判断任务是否已处理到当前观察，单次提示中的证据仍以实际归档为准。一臂发生原生 HTTP 请求错误时，开发轮会保留故障和已产生的独立原件，并继续另一臂。故障轮保留失败状态和回执，不能直接用作配对成绩。快速提交与已有同步结果使用不同协议。需要评估快速提交的独立贡献时，使用相同的候选 TOML 冻结对照，比较同步和后台两轮。

##### 历史推荐版配对

[`omni_persona_memos.py`](omni_persona_memos.py) 在冻结的 120 位开发用户上比较实际 MemOS OSS 和 [已审计的推荐版回执](omni-persona-maasv-public-dev-v1-report.md)。MemOS 每人独立建立用户及 cube，以原会话顺序同步写入完整可见历史，再走 Product API 搜索。答题沿用 OmniMemEval 的实际模板、选项、模型、请求预算及 MCQ 判分。旧参考臂保留 `3d32911` 的 SDK、配置、检索与模型响应。新入口按原始历史重建其答题上下文，核对模型请求摘要、原生判分和端点指纹。复用回执省去参考臂的回答请求，两臂实际请求时间不同。

14 已先离线复核 120 份参考上下文及 120 次官方判分，拒绝了题单外的回执，模型调用为零。原件 `$B/receipts/omni-persona-memos-native-Jc96L9TQ/reference-preflight.json` 绑定题单 `52b99f25c6e601049c944407a9e02d80f048f7a92ad748b2b6a3155456d3794d`。独立本机服务使用已验证的 GPT-2 快照、Neo4j、Qdrant、BGE-M3 和 BGE reranker。首轮只派发前 3 题以验证完整链路。同步写入和搜索请求超时设为 900 秒，分别记录写入、召回和回答失败。原始检索上下文和回答保存在 14 的受限回执目录。

在 14 的干净检出中，使用已启动的固定运行时并从环境传入 `MODEL_ENDPOINT`、`BEST_MEMORY_API_KEY`。同一命令可继续未完成的题，已写入的答题结果和失效记录均保留。三题预检与 120 题开发配对使用独立目录。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/omni-persona-memos-XXXXXXXX")
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false
args=(--root "$B" --reference "$B/receipts/omni-persona-3d32911-NtnMZJqv"
      --runtime "$B/receipts/persona-memos-oss-preflight-eRdnwvPr"
      --output "$D/paired.json" --count 3)
V="$B/omni-venv/bin/python"
"$V" -P benchmarks/omni_persona_memos.py run "${args[@]}"
"$V" -P benchmarks/omni_persona_memos.py verify "${args[@]}" > "$D/verification.json"
```

将题数设为 120 可运行全部固定开发题。14 的扩大运行已登记到 `$B/receipts/omni-persona-memos-dev120-IvVXt1c7`。其 `run.sh` 等待三题预检完成并复核，至少有 2 个共同有效配对才开始后续请求。预检记录经逐题核对后保留在新面板，`prefix-provenance.json` 绑定原回执，避免再次生成同一用户的上下文或答题。此配置仍使用一位用户一个隔离的写入和检索周期。

固定 tokenizer 进程的首个原生配对已完成并独立复核。188 条可见消息同步写入用时 772.738 秒，召回 13.659 秒。MemOS 和已审计的推荐版均答对，MemOS 原生答题请求 1 次。该样本在旧进程上曾遇到写入超时。新运行的前缀审计 `prefix-verification.json` 的 SHA-256 为 `dbd419dbaeb582d33ec3c2221ae252e973638c1a9bec813fc6be3ec9a62f9fa0`，绑定原生评估前缀 `79835b0ca6856c071667f18f2d60438fa9559f2ef7880e9069df68013e18d564`。三题已全部完成，来自三位不同用户。固定 tokenizer 的 MemOS OSS 与冻结推荐版均为 **3/3**，无失败，独立复核全部 6 次官方判分。MemOS 同步写入耗时 98.426 至 1,309.097 秒，中位数 772.738 秒。召回中位数 12.701 秒，每题 1 次答题请求。完整原件 `paired.json` 和 `verification.json` 的 SHA-256 分别为 `41091a4f75b40fdc8469d34103be1e0d8121cc75479ec074a974ab622e4a13cf` 与 `794b3697e7b1ecf1be33b9361f3707c6c54f6995f1a9f7a6468e7a313ecc1411`。120 题开发运行已通过前缀校验，保持同一服务与方案，已复用这 3 对结果并继续剩余 117 题。

新复核器还使用旧 18743 进程的两条真实 MemOS 成功回执验证了评分重放。即使为被改动的上下文重算正文摘要，原生答题交换不符时也会拒绝。该检查不计入启动于 18744 的新评估。两项验证原件 `replay-old-live-memos.probe.json` 和 `service-preflight.json` 均位于三题预检目录。

扩大运行原进程在保存 65 条后因答题网关触及输出上限且正文为空退出。`e243c9d` 将这类空回答记为当前题的答题失败，保留已经召回的上下文和调用次数，后续题照常执行。14 的回归在旧入口复现退出，新入口正确保存失败并完成下一题，52 项评估契约测试与 Ruff F 通过。

续跑目录为 `$B/receipts/omni-persona-memos-resume-08u19g2N`，基于原运行检出，仅回移这项空回答处理。恢复前确认协议只更换运行器摘要，并用原生题目、选项和答题请求重新核对 65 次 MemOS 原生判分和 120 次冻结参考判分，新增模型调用为零。续跑从副本保留这 65 条原结果。来源回执、原运行器与恢复版运行器指纹保存在 `resume-provenance.json`，SHA-256 为 `539adc1564ec64192e3356e17d25c542704b7f346e4d4ed72cde32e3419a884c`。

截至前 95 次尝试，14 从续跑回执另存静态前缀，独立复验参考臂的全部 120 个原生判分和 MemOS 前缀中 94 个有效判分。前缀共有 **94/95 个共同有效配对**。同题同模型，推荐版 **58/94**，MemOS OSS **50/94**，推荐版 16 胜、8 负，差 **+8.51 个百分点**。94 位开发用户分组重抽的描述性 95% 区间为 [−2.13, +18.09] 个百分点。两臂答题时间不同，参考臂冻结复用。MemOS 有 1 次回答触及长度上限且正文为空，95 题共发起 100 次答题请求。MemOS 写入及形成的中位数为 226.27 秒，召回中位数为 12.65 秒。核对没有新增模型调用。

原件在 14 的 `$B/receipts/persona-memos-prefix95-wMFQs7WX`。在续跑检出使用相同参考、运行时及 120 题协议，对静态 `paired.json` 执行 `omni_persona_memos.py verify`。静态回执、核对报告 `verification.json` 及 `snapshot.py` 的 SHA-256 分别为 `9345cbce2bd121b39645a60fadee76e0175e3decc1b77b075157e1644328a1d2`、`48c27c1588ccfa01f433ed5a068bae180dfddd76e31608d59b18ad9f53960725`、`5f7f54f6c278613a71df96c6ae8750545ebf13b026d1452ee1e6dc869130cac1`。完整 120 题继续按原协议运行；该前缀未达到正式分母，也未提供独立留出。

14 另取前 **101 次尝试**，逐条核对前 95 次与上面的回执一致。100 位公开开发用户各一题，**100 对共同有效**，推荐版 **59/100** 对 MemOS OSS **52/100**，16 胜 9 负，差 **+7 个百分点**。描述性用户组 95% 区间为 [−2, +17] 个百分点。原生判分复核覆盖推荐版冻结 120 道及 MemOS 前缀有效 100 道，未新增模型调用。MemOS 写入形成 p50 234.38 秒，召回 p50 12.75 秒，实际答题 106 次。此次使用同题、同答题模型和冻结协议，对照答题发生在不同时间。完整 120 题和独立验证有各自的验收范围。

静态原件位于 `$B/receipts/persona-memos-prefix101-6IjvvC36`。`paired.json` SHA-256 为 `b3f47cd46dfdfa60251de17d7afed387d5e12066398fbec7ae38a1af0d46c8bb`，`verification.json` 为 `2cb30af4a28d862f28e0727bc447884390b0a17825415847f78ede53d1aef787`，`provenance.json` 为 `2333742b942a2225b159e860bbc2e346daf4cd66d0f28aeef2108127a8837733`。

正式比较需核对至少 100 个共同有效配对，并单独验证独立留出。MemOS OSS 实跑、MemOS Cloud 榜单和 Maasv 发布上下文重答各自报告。

在同一 Omni 题单上比较当前官方 Advanced 时，使用 `omni_persona_candidate.py`。输入为已审计的原生 MemOS 回执目录，候选用普通 SDK 在独立历史目录写入本地 SQLite、正文和向量索引。官方问题模板、选项、答题模型、预算和判分与竞品回执一致。对照的答题发生在原运行时间。每道候选题保存配置指纹、实际交付、原生请求和分阶段调用量。两侧通过原始历史与官方答题模板复核。此入口使用已暴露的开发题，独立验证仍单独进行。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/omni-advanced-vs-memos-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$B/omni-deps:$B/product-e5-deps"
for phase in run verify; do
  "$B/omni-venv/bin/python" benchmarks/omni_persona_candidate.py "$phase" \
    --root "$B" --reference "$B/receipts/persona-memos-prefix101-6IjvvC36" \
    --count 5 --output "$D/advanced.json"
done
```

运行时通过 `MODEL_ENDPOINT` 和 `BEST_MEMORY_API_KEY` 注入同一答题网关的授权。要覆盖 101 道已核对的题，开始新轮次并固定 `--count 101`。`verify` 复核已经提交的前缀，报告同时提供当时已结算的共同有效数和本轮预定题数。

14 预检在 101 份不同历史上重新核对 MemOS 的 100 个有效原生判分，`$B/receipts/persona-memos-advanced-preflight-2SN9anV4/verified.json` 的摘要为 `1bb9f87f54f24254c2ccb6b4c779e3f0d5abd5060c9cb8236848dbf051e18ed2`。当前 101 题主回执在 `$B/receipts/omni-advanced-vs-memos-LoGFGYZO`，固定运行提交 `9345054`。首题双方均答对。独立审计重建了完整答题上下文和两侧判分，并在候选 SQLite 中核对 361 个二进制向量块、44 条实际交付。候选形成发起 10 次模型调用，召回发起 0 次，答题发起 1 次。首题核对回执在 `$B/receipts/omni-advanced-memos-prefix-73p5reZF/verification.json`，摘要为 `25b51b20d8a91387ac4a4f0655d80f40988e6477f2544bdacce319d76963d8ed`。

另存 8 题静态前缀并独立复算全部 16 个判分、8 份候选实际交付。Advanced 和 MemOS OSS 均答对 4/8，逐题一致。候选发起 97 次形成调用、0 次召回调用和 9 次答题请求。原定 101 题已结算，见下文。前缀回执在 `$B/receipts/omni-advanced-memos-prefix-independent-7RGbkDar/verification.json`，摘要为 `35fe3f2f414ac69e4a4324050f321c313d4e5711567f182d0fe80c8eb0cfb43b`。


101 题开发轮已完整出回执。14 在原版本 `9345054` 的干净检出中重建 100 份 Advanced 上下文，复核两侧各 100 个原生判分。共同有效 99/101 对，来自 99 位不同的公开开发用户。Advanced **58/99（58.59%）**，MemOS OSS **51/99（51.52%）**，差 **+7.07 个百分点**。Advanced 独胜 14 题、独负 7 题，按用户重抽的描述性 95% 区间为 [−2.02, +16.16] 个百分点，精确 McNemar p 值为 0.189。

两个无效配对来自不同历史。一题是 MemOS 答题耗尽输出上限且正文为空，另一题是 Advanced 形成返回的 JSON 截断。Advanced 记录 1,274 次形成、0 次召回阶段生成及 104 次答题请求。形成 P50 为 71.12 秒，在线召回 P50/P95/P99 为 0.289/0.582/1.561 秒。两臂使用相同答题模型和原生协议，辅助模型与原生执行环境有差异，答题发生于不同时间。这是公开开发结果，仍需独立验证及严格同环境主对照。

离线复算原件位于 `$B/receipts/omni-advanced-memos-full-audit-xzczeVnM`。原始回执 SHA-256 为 `414472cc6908a030d7b01891fd4e0ba537ae78c6c80e2b8281f823bb88bee16a`，`verify.log` SHA-256 为 `9b0aa67ed1a405c77661d4b99ef327cd0da1300c93e7653f066b9af1a2a883a6`。上节命令把原生评估入口模式换成 `verify` 可复核。原先冻结的 120 题扩展保存于独立目录 `$B/receipts/omni-advanced-memos-dev120-extension-ikmsG3HA`，保留 101 题原件并执行其余 19 题。

扩展的 **103/120 题静态前缀**已独立复核，原 101 条逐项一致。新增两题均有效，共 **101/103 对有效**。Advanced **59/101（58.42%）**，MemOS OSS **52/101（51.49%）**，差 **+6.93 个百分点**。14 胜、7 负、80 平，描述性 95% 区间 [−1.98, +15.84] 个百分点。回执在 `$B/receipts/omni-advanced-memos-extension-prefix-audit-P060c40L`，`verification.json` SHA-256 为 `f43a3674e733966a8fd17b02946f84e3de75e0aab877c92142af8d450d937412`。这一前缀仍属既有公开开发池，正式结论需要冻结统一版本、对齐辅助模型及独立留出。

在 14 复制这 8 份历史实际使用的语义库、向量库和正文，复用原有形成结果。基线重新召回并对原始答题输入和判分逐题核验。实验只切换 `source.projection`，结合已检索的派生引用链给原话排序，实际交付保留原话。8 题上下文均变化，候选重新发起 8 次答题，并用相同 Omni 模板复算官方判分。Advanced 基线 4/8，投影候选 6/8，2 胜、0 负。两侧均无新的形成和召回阶段模型请求，受控回放的召回 P50 为 387 和 294 毫秒。对照回答来自较早的冻结运行。小样来自已公开的开发用户，候选保持显式启用，原有 101 题按原配置独立结算。

通过 `--candidate-factory examples.evaluation_candidate:preformed_source_projection` 可在普通评估入口启动该候选，也可在 SDK 中用 `BestMemory.advanced(embedding, model, reranker=SourceProjectionRanker())`。复现和回执位于 `$B/receipts/persona-preformed-lineage-native-qVi8sTTH`，`lineage.py` 和 `paired.json` 的摘要分别为 `9084d5472052e79ef19211462773780fbcc0f17f8cef7b833c8b52828b9bca29` 和 `f945644e096a5c083f1fd7fca11931b98d5773eb4f469d219483886c63db68fd`。

在两份已持久化的 LongMemEval-S 开发历史上用相同投影策略检查迁移。两题均重新构造默认 Advanced 原生上下文并独立核对旧判分，再用改动后的原文交付重新答题及判分。Advanced 答对 1/2，投影候选答对 2/2。两侧共用历史中的已形成版本，召回不调用模型。原件在 `$B/receipts/longmem-preformed-lineage-native-JzgPdTSH`，`paired.json` 摘要为 `670ee2172f0516f9a3c62ba330c5672011b06a0e6d7dc1a91e0c120953e0bfb5`。这两题用于迁移筛查，尚需更多独立历史。

批量 Curator 首次完整回执 240 条，Persona 42 个有效配对（30/42 对 29/42），LoCoMo 119 个（91/119 对 98/119）。Persona 出现 80 次模型网关 HTTP 500，LoCoMo 有一次 HTTP 500；未满足 Persona 有效题门槛。已另存 `val-120-consolidated-native-thinking-first-pass.json` SHA256 `8df7b0f2d843ca91457c65e6b739af97b0c42f57e0556382a32399dfe0facda8`，从 commit `c24c0f0` 提取原 engine、compare 与 helpers 并逐一核对回执哈希后仅补跑失败题，保留有效配对和原始故障记录。

覆盖诊断新增开发完成后的实际原文字符区间统计。每道题按可映射的经核验原始证据分别计算直接返回的正文字符比例，重叠区间只计算一次，完整来源按 100% 计，无直接来源按 0% 计。只对 `persona_split=val` 的结果运行，最终官方 benchmark 留出显式拒绝该诊断。已验证当前最优分块时间线 native thinking 回执的 Persona 107 道可映射题平均实际原文覆盖 89.49%，较来源引用级 98.68% 更精确地反映截断；LoCoMo 119 道有可映射正文长度的题平均 99.92%。此结果仅用于整体机制评估，分块和检索不使用 gold 证据。待多区间候选全量完成后在相同面板再次计算。

### 批量 Reviewer 补跑完成

从原 commit `99846f1` 补跑原批量 Reviewer 第四版的无效题后，240 条结果中 234 个共同有效配对（Persona 114、LoCoMo 120）。Persona 40/114 (35.1%) 对全历史 48/114 (42.1%)，独赢 18、独输 26，剩余 6 道 JSONDecodeError；LoCoMo 89/120 (74.2%) 对 93/120 (77.5%)，独赢 5、独输 9。最终回执 `val-120-batch-notes-v4.json` SHA256 `6e78cddfbb48c03840d38800d1321359c2b19bd4dc28582ff24e09bd5d2dd42f`。这轮为非 thinking 协议，应和同轮全历史参照及相同非 thinking 候选比较。当前批量提炼配置未改善准确率；保留原始及补跑回执用于机制分析。

### 新的预训练向量候选

固定 [Qwen3-Embedding-0.6B ONNX 公共快照](https://huggingface.co/onnx-community/Qwen3-Embedding-0.6B-ONNX/tree/c25a394dd583836952667c12f008335071b3f43d) `c25a394dd583836952667c12f008335071b3f43d`。从公开文件元数据核对量化 ONNX 的 LFS SHA256、tokenizer 及对应原始 Git blob 指纹，模型清单为 [qwen3-embedding-0.6b.json](qwen3-embedding-0.6b.json)。按模型卡原生 `last_token` 池化、左填充、L2 归一化及通用 web-search query 指令编码，正文使用原文；ONNX decoder 图的历史 KV 初始化为空，向量维数 1024。固定通用合成探测成功，相关正文相似度 0.7785、无关正文 0.2697。`--profile qwen-embedding-timeline --embedding-dir /path/to/qwen3-embedding-0.6b --budget 90000 --limit 400 --answer-thinking --answer-max-tokens 8192` 仅替换分块时间线的预训练向量模型，未训练任何 benchmark 数据或变更答题、评分提示。正式评估将在现有候选释放资源后运行。

ALFWorld 二次运行在完成 56 个共同有效任务后，原始 Fast Downward 环境复制规划库到 `/tmp` 时触发 ENOSPC。中断前缀 best-memory 42/56、无记忆 35/56，回执 `official-alfworld-109-second-pass.json` SHA256 `9c1a9116b49c57b787090564deb9be2a7e1e1c9c259746a27ed2497eabb55df5`。专用 Colima `best-memory-eval` 中停止后的任务容器已自动删除，清理该专用 VM 的构建缓存释放 11.08 GB，实际剩余 11 GiB，官方镜像 ID 校验一致。重新启动相同协议的 worker，从第 57 个官方任务恢复成功轨迹及前缀结果。


### 多区间时间线完整结果

冻结开发面板共 240 道，234 个共同有效配对。Persona 73/114 (64.0%) 对全历史 70/114 (61.4%)（4 次网关 HTTP 500、2 次 RuntimeError），LoCoMo 100/120 (83.3%) 对 99/120 (82.5%)。与原单区间时间线在相同 114 道有效 Persona 题均为 73/114，各自独赢 6；LoCoMo 100/120 对 101/120，独赢 2、独输 3。该候选未超过当前最优单区间方案。回执 `val-120-multi-span-native-thinking.json` SHA256 `bc057882c378241642d90466972cad259e35f249f8659cee4e61e62fe85dc3eb`。

多区间的 Persona 原始来源平均命中比例从单区间 98.68% 降到 72.04%，107 道可映射题的实际原文字符区间平均覆盖从 89.49% 降为 71.38%。LoCoMo 119 道可映射正文的字符平均覆盖为 100%。这表明固定每来源多个分块会占用更多预算，减少其他来源覆盖；准确率在 Persona 尚未提升。新增通用 `SpanSelector` 抽象与 `CoverageSpanSelector` 插件。先按融合分数为不同来源保留一个最高分匹配，如果仍有字符预算，再按序逐轮追加后续命中。引擎仅允许从已获授权的原始候选区间选择，融合和选择后校验范围，最终 Ranker 与引擎控制实际字符预算。候选 `--profile coverage-span-timeline` 与前述 `multi-span-timeline` 使用相同向量模型和最大 3 片段，仅替换区间预算分配机制。该策略不会读取 gold、题目类别或选项。

## 远程评估运行规范

迁移验收后，测试和完整评估在 `liyigang@192.168.110.24` 执行，按[远端启动命令](evaluation-tiers.md#在评估机运行)准备。仍使用 `$HOME/best-memory-eval/`，源码按 Git revision 导入 `checkouts/<revision>`，原始公共面板、模型快照及回执分别保存在 `data/`、`models/`、`receipts/`。保存 14 和此前本地产出的历史结果。24 上的新回执记录实际执行主机、系统架构、内核、Python/OpenAI/httpx 版本及模型端点。对照回执的复用须同时匹配这些信息、样本面板、数据指纹和回答协议。

24 的 `$B/receipts/travel-24-runtime-l0LwTfur/root` 已核对官方 MemoryArena `6cd9de14` 源码、`da1a37c8` Travel 数据、270 组分组和航班库。通过真实航班查询、原生 `/env/reset` 与统一入口预检，原件 `native-asset-smoke.json` SHA-256 为 `538f90f9ae5ceee82b72ac8ec2a152169ab016f824b7e60cd3a3cbe2b75dbe12`。`$B/receipts/mab-24-runtime-Xp7aqtFR/root` 也已核对 MemoryAgentBench `53802608`、官方 `7ea06698` FactCon 数据和单跳、多跳各 100 题的已登记清单。两个资产根独立于迁移目录。运行时用 `--remote liyigang@192.168.110.24 --root "$ROOT"` 选择对应根，再指定 `--panels travel` 或 `--panels factcon-sh262k factcon-mh262k`。

FactCon 单跳首轮在启动冻结 Recommended 时因配置表示差异中断。`c33e52d` 用与快照相同的 JSON 编码比较完整选项，真实配置变更仍被拒绝。统一入口在同一清单重跑 `--panels factcon-sh262k --tier l2-3 --evidence-only --jobs 1`，124.95 秒内独立复核同一完整历史的三次召回和 1,761 个新编码片段，零答题及判分调用。回执 `$B/receipts/manual-irdkAyfy/run/factcon-sh262k.json` 的 SHA-256 为 `4dedc1c7fcb7db32d75e339660eef5c24e1ea1f089e70cff97809f7549fae05c`。24 的 89 项评估契约通过。

`8f8ee11` 已在 24 通过 Persona 单项预检。入口验证本机 HEAD 的 Git bundle、远端精确提交、干净检出及 `persona: ready`，目录为 `$HOME/best-memory-eval/receipts/manual-f2O68XXX`。预检仅新建隔离检出，读取既有模型、数据和依赖。其他面板以各自的迁移验收为准。

`61108c7` 从原生运行命令逐面板检查解释器、数据、清单和资产等实际输入，再执行 CLI 检查。依赖缺失时报告相对评估根目录的路径，并继续核对剩余面板。24 的 `$HOME/best-memory-eval/receipts/manual-t3yLGcFm` 检查九个面板，Persona 通过，其他八项待发布或验收所列输入。ALFWorld 与 EventQA Full 的帮助命令可加载，但直接运行仍缺输入。预检通过表示所列输入存在且程序可加载；数据指纹、工具环境和原生判分由各面板的运行协议核验。

带 `--prepare-only --evidence-only` 时检查离线召回所需输入，对照的公开上下文归档留给在线答题模式。`af838f0` 已在 24 的 `$HOME/best-memory-eval/receipts/manual-tfQE6ts6` 核对 LoCoMo 与 LongMemEval-S 的离线缺项清单。82 项评估契约测试通过，日志为 `$HOME/best-memory-eval/receipts/offline-preflight-contract-uUtMyA1D/tiers-http.log`，SHA-256 为 `d2856d5b9c71303253cb6b70e641b8631e0441d0abb06ab187f0e193ed9cece3`。

2026 年 12 月 17 日在 24 重新核对了 DBBench 的 MySQL 8.0.44 与 OS Interaction 的三个固定镜像。四个本地 image ID 均和运行器一致，架构为 `linux/amd64`。MySQL 隔离查询及三个 OS 镜像的容器启动与临时读写已在迁移验收中验证。正式评估依赖 `omni-venv`、`dbbench-venv`、`assets` 和 `arena-deps` 尚待发布。镜像可用后仍要等原生入口预检和小样通过，才启用完整面板。

#### 24 的 MemoryArena 原生预检

在 24 以 `0891ba2` 通过 Travel、Shopping 和 Search 的统一入口资产预检。预检目录为 `$B/receipts/manual-UaHF4xRW`，未发送生成请求。Shopping 的三组公开开发配对已在 `$B/receipts/shopping-unified-48k-fVL3DaHn` 结算。使用原跨任务冻结版的 `dc7b6f1` SDK 和工厂树、同一 Qwen／Conan／alime 配置、48,000 字符及 160 条。新检出的 SDK 配置一致，绑定源码摘要不同，因此该批次使用原冻结检出。Advanced PS 12.04%，官方长上下文 6.85%，双方 SR 0/3。已在 24 的 `unified-advanced-48k-WCgvO3Bs/report.md` 补录 Shopping，复核实际装配、配置和冻结清单三项摘要相同。独立复核的 18 份入模中，路由触发 3 份，在线召回 P95 为 750.06 毫秒。[实际入模复核及原生 MAGE 进度](sota-reference.md#统一冻结版-shopping-的原生结算)

#### 用同一冻结 Advanced 跑完 Shopping 原生分区

在 24 用本次检出的 `freeze_advanced.py` 核验官方 Advanced 工厂、共享辅助模型和 **48,000 字符、160 条**记忆预算，保存固定清单。然后在已配置 Qwen 网关的日常入口执行下列命令。变量均指向 24 上的实际路径。完整开发分区包含 **90** 个组六步；开场后的五步用于计算至少 **100** 个共同有效配对的 Full 门槛。报告另列所有有效购买步骤的 PS 和整组 SR。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --tier full --panels shopping --candidate-freeze "$FROZEN_ADVANCED" \
  --auxiliary-config benchmarks/askbi_auxiliary.toml --generation-gate "$GATE" \
  --output "$SHOPPING_DEVELOPMENT"
```

在批准解封后，类别留出由同一命令加 `--validation-from "$SHOPPING_DEVELOPMENT"` 启动，另指定新的输出目录。前序回执必须来自同一主机、代码、装配、模型协议和完整开发分区。只运行过筛选子集时会拒绝启动，留出包含 **60** 个完整组。对照是原生长上下文基础线，原生 MAGE 另按其执行器同题复验。Full 汇总核对范围、实际 SDK 装配和原生分数，仍需按 `audit_memoryarena_shopping.py --native-scores-only` 独立复判。留出复判同时提供 `--development-receipt`。

#### 原生 MAGE Shopping 同题复验

在 24 注入已授权的 `BEST_MEMORY_API_KEY`，从仓库根目录执行。可选择冻结 Advanced 已结算的公开开发组，也可与尚在运行的 Advanced 并行。商品库、面板、上游源码压缩包及 MAGE 人工属性文件按摘要校验。添加 `--preflight` 并使用另一个输出目录可先校验 MAGE 材料。

可用 `--stream-product-catalog` 增量解码完整商品 JSON。可选的 `--preclean-product-catalog` 在解码过程中分批运行原生商品清理，尽早释放会被原生清理删除的字段。两种模式都按原顺序交付完整商品目录，使用冻结的属性文件和 Lucene 索引。启用时，原生运行契约记录读取模式和商店进程源码摘要。加 `--preflight` 可先核验契约，完整结果按下方共同评分入口复判。

受审计的 Shopping Agent 调用收到空白 `stop` 回复时最多重发一次完全相同的请求。两次尝试均写入网关收件，空白回复单独计数。完整原生结果仍须通过官方共同评分。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/memoryarena-mage-source-x4cyOBWh"
M="$B/receipts/mage-shopping-assets-mJSXCoCt"
R="$B/receipts/shopping-unified-48k-fVL3DaHn/run"
G="$B/receipts/phase1-frozen-winners-X21K24gP/gate"
A="$B/assets/memoryarena-shopping-46120a5c"
P="$B/receipts/memoryarena-shopping-panels-v1/panel.json"
DATA="$B/data/memoryarena-da1a37c8/bundled_shopping/data.jsonl"
D="$(mktemp -d "$B/receipts/mage-webshop-XXXXXXXX")"
export PYTHONPATH="$M/agent-deps:$PWD/src:$PWD/benchmarks:$B/omni-deps:$B/arena-deps"
"$B/omni-venv/bin/python" -P benchmarks/run_mage_webshop.py \
  --group 72 --panel "$P" --dataset "$DATA" --best-memory-receipt "$R/shopping.json" \
  --mage-archive "$S/upstream.tar.gz" --assets "$A" --human-attributes "$M/items_human_ins.json" \
  --worker-python "$B/assets/memoryarena-shopping-python39/bin/python" --generation-gate "$G" \
  --asset-verification-receipt "$D/assets-verified.json" --output "$D/run"
MODEL_ENDPOINT="$("$B/omni-venv/bin/python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["protocol"]["endpoint"])' "$R/shopping.json")" \
  "$B/omni-venv/bin/python" -P benchmarks/audit_mage_webshop.py \
  --panel "$P" --dataset "$DATA" --best-memory-receipt "$R/shopping.json" \
  --mage-run "$D/run/native-run" --mage-gateway-audit "$D/run" --generation-gate "$G" \
  --mage-checkout-prices "$D/run/native-run/checkout-prices.jsonl" \
  --upstream "$B/upstream/MemoryArena" --assets "$A" --asset-verification-receipt "$D/assets-verified.json" \
  --output "$D/run/common-scorer.json"
```

原生两侧共用 Qwen 网关、采样、思考开关、4,096 Token 单次生成预算和 20 步动作设置。MAGE 的内部反思、重放和工具保留，按实际网关请求单列调用量与耗时。执行期间关闭使用标准答案的重试，终局由同一评分器复评。复评可复用启动时的商品库校验回执，清单、文件身份或修改状态改变时重新逐文件校验。输出目录包含脱敏网关收件、原生任务和商店日志、同题收件校验及共同评分。

并行运行时，以相同的冻结候选、共享模型和开发范围运行 `benchmarks/official_memoryarena_shopping.py --preflight`，将 `--output` 指向单独的 `shopping-dispatch.json`。这一步只核对输入与资产，不启动环境和推理。上方 MAGE 命令的 `--best-memory-receipt` 改为该派发清单，只执行已经冻结的开发组，生成网关与成交审计。待 Advanced 同组完成后，再用上方评分命令指向真实的 Advanced 回执，并增加 `--mage-source-best-memory-receipt "$D/shopping-dispatch.json"`。

复用已审计的 MAGE 执行产物时，用 `--mage-source-best-memory-receipt` 传入 MAGE 启动时绑定的原始 Advanced 回执或派发清单，并提供 `--mage-gateway-audit`。校验器逐项核对组身份、原生工具资产、模型、采样、预算与网关收件。每组从自己的空会话开始，因此可以在扩大开发范围后复用同一开发组的 MAGE 执行产物。共同评分保留两份摘要，并重新使用同一官方评分器比较两侧的实际成交。

商店直接记录成功成交的会话标识、商品标识和支付价格。启用 `--mage-checkout-prices` 后，评分器逐笔对齐 HTTP 成交序列，同一会话采用最后一次成功成交。这样回溯到先前子题时也能将实际成交记到正确会话。

#### 原生执行任务的同源替换在线对照

[同源替换 TOML](../examples/advanced_action_example_replacement.toml) 与共享模型工厂一起使用。对照复制同一个文件，将末尾 `bindings.recall.dependencies.composer` 的值设为 `composer`。两臂继续形成和检索同样类型的执行示例，并在各自真实完成的任务后更新记忆。仅候选允许用成功示例替换对应的原文。

DBBench 和 ALFWorld 可各自用下面的入口。对照将 `--candidate-config` 设为评估机上对照 TOML 的绝对路径。共享模型、记忆预算、任务前缀和原生竞品照同一协议冻结。两臂各自从空库运行，发生动作分叉后各自维护真实历史。ALFWorld 单独运行，将 `--panels db` 换为 `--panels alfworld`，并加 `--alfworld-baseline skill_nudge_stream_icl`。固定历史的消融成绩另见[执行形成记录](action-formation.md#将确认执行的同源示例迁移到-dbbench)。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --root "$NATIVE_RUNTIME_ROOT" --panels db --tier check-20 --rotation confirmed-delivery-sdk-v1 \
  --candidate-factory examples.evaluation_candidate:advanced_with_shared_execution_examples \
  --candidate-config examples/advanced_action_example_replacement.toml \
  --auxiliary-config benchmarks/askbi_auxiliary.toml --generation-gate "$GATE"
```

#### DBBench 的共享模型原生配对

共享辅助模式选择原生 SkillNudge + streamICL。两侧由同一个固定 MySQL 镜像执行原生任务，答题沿用相同提示、工具、Qwen 设置和确定性评分。两侧共用 Conan 向量，Advanced 使用 alime 重排，原生 streamICL 保留上游 FAISS 排名和注入顺序。Qwen 准入覆盖原生工具交互、记忆形成与读取。报告逐轮核对模型收件、向量索引及实际示例注入。开发小样使用独立存储，其他配置仍可从原生 runner 选择。本轮原生回执按调用 ID 核对实际提交成功且已返回给模型的数据库调用。只有显式启用执行记忆的候选会在写入时消费这些回执。终局奖励仍取官方评分器，原生重放独立比对实际调用回执。历史运行继续按其原有回执协议复核。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --root "$DB_RUNTIME_ROOT" --panels db --tier l2-5 --rotation db-shared-v1 \
  --candidate-preset qwen38-27b --auxiliary-config "$AUXILIARY_TOML" \
  --generation-gate "$GATE"
```

三个路径均位于评估主机。先加 `--prepare-only` 核对数据清单、解释器、FAISS 和 MySQL 镜像。新建资产根时确保 `upstream/AgentMemoryBench` 为固定原生实现，`data/agentbench-db-native/standard.jsonl` 为原生合成数据，并用 `official_dbbench.py --freeze-only` 生成 `receipts/agentbench-db-panel-v1.json`。

24 的首轮配对使用 `$B/receipts/dbbench-24-shared-runtime-vdAfTJHW/root`。标准 Advanced 与原生组合均答对 4/5，全部轨迹及判分独立重放。若要对照仅开启成功示例的装配，将 `--candidate-preset qwen38-27b` 改为 `--candidate-factory examples.evaluation_candidate:advanced_with_shared_execution_examples`，沿用同一题序、预算和共享服务。核对回执时，在本轮冻结代码下用 `replay_dbbench.py --receipt "$RUN/db.json" --auxiliary-manifest "$RUN/auxiliary/manifest.json"`，其余参数指定本次上游、数据、题单、MySQL 镜像和新输出路径。[成绩和分阶段模型收件](sota-reference.md#24-共享模型的原生-dbbench-配对)

在线 DBBench 开发批次尚在运行时，可复制原回执并使用 `--completed-prefix` 提前重放已提交的双臂轨迹。回执分别记录冻结总量、已审计数量和当前待完成任务是否排除。全量复核可传入 `--reuse-prefix <原前缀回执> <独立审计>`，逐条核对旧轨迹和冻结装配后只重放新增任务。仍使用原镜像、上游评分器和共享模型清单。

#### Shell OS Interaction 的共享模型原生配对

复用上节启动参数，使用 Shell 独立资产根、`--panels os` 和固定开发轮换 `--rotation shell-shared-v1`。两臂对照官方 Advanced 和原生 SkillNudge + streamICL，使用独占无网络容器及固定镜像。两臂共用 Qwen 生成准入和 Conan 向量。记录 Advanced 的 alime 重排及原生 FAISS 示例的实际入库、召回和注入。原生 Shell 中间轮次的反馈只作为环境事件，终局回执与官方判分相符后，才传给可消费执行反馈的 SDK 装配。五题开发预检使用常规文件与日志处理任务。

共享模型的 DBBench、Shell 和 ALFWorld 使用相同的记忆模型输出上限 2,048 Token、温度 0 和关闭思考。原生 SkillNudge 的调用边界校验实际发出的选项，输出上限来自 SDK 评估宿主同一配置。原生答题仍按各场景的冻结参数并为两臂对齐。既有运行保留它们的模型上限和回执。

24 的 Shell 独立资产根为 `$B/receipts/os-24-native-runtime-J0GuUaTp/root`。回执结算后，可在运行所用的冻结代码上使用 `replay_os_interaction.py`，指定本轮的 `--agentbench`、`--panel`、`--receipt`、`--auxiliary-manifest` 与新 `--output`。复核只重放已归档的动作，并分别记录实际重新判分和逐字相同的轨迹。[五题实测和版本差异](sota-reference.md#24-共享模型的原生-shell-os-interaction-配对)

批次继续写入时，先复制原子的 OSBench 回执，再用 `--completed-prefix` 独立复核已经落盘的前缀。复核沿用完整冻结题序，阶段结果保留原计划分母，并报告共同有效题上的原生胜平负。 用 `--reuse-prefix <先前回执> <独立复核>` 可以复用同一冻结运行中逐条一致的前缀。输出记录复用范围和新增重放的轨迹与动作数。

在其他机器复建时可从以下仓库下载镜像。DBBench 的仓库清单摘要和容器 image ID 是不同字段，运行前以代码固定的 image ID 复核。

| 运行器用途 | 镜像位置 |
| --- | --- |
| DBBench MySQL 8.0.44 | `registry.gitlab.dipeak.com/dipeak/generic-repository/mysql@sha256:86c1655a3b8743e5044740f37b4b2a4b26bce8c5e8904f0ffe5637bff7fc47ce` |
| OS Interaction default | `registry.gitlab.dipeak.com/dipeak/generic-repository/best-memory/default-offline-apt:020df0d0dcad` |
| OS Interaction packages | `registry.gitlab.dipeak.com/dipeak/generic-repository/best-memory/packages:074d30031daa` |
| OS Interaction ubuntu | `registry.gitlab.dipeak.com/dipeak/generic-repository/best-memory/ubuntu:8921e4b11ce7` |

第一开发面板公开标识及数据指纹现固化为 [dev-panel-v1.json](dev-panel-v1.json)，远程首次重新评估采用 `--persona-split val --seed best-memory-val-v1 --count 120 --locomo-panel benchmarks/dev-panel-v1.json`。远程基线完成后才复用其已评分全历史结果，历史本地回执不满足新的执行环境配对校验。第二开发面板和最终独立留出文件继续使用此前冻结的版本。


### 官方插件拆分后的评估入口

形成、视图与召回编排通过具名插件装配，评估入口显式选择对应形成任务和 RecallPipeline；原始评估回执仍按原源码版本保留。拆分及 source-projection-timeline 候选等待同一远程服务器的完整验证。最终留出清单保持冻结。
