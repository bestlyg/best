# Advanced 如何选择记忆处理路径

同一个 `BestMemory.advanced()` 实例可以处理消息和文档。默认使用内存，无需网络和模型。传入 `embedding` 和 `model` 后，同一套路由可以使用向量检索和画像提取。模型版会向宿主模型发送允许派生的用户发言，请先核对连接的外发许可。固定基线见 [Recommended](assembly.md#直接接入推荐版)。

## 离线运行

```python
import asyncio
from best_memory import AccessContext, BestMemory, RecallTrace, Source, SourceRef, SpaceRef

async def main():
    space = SpaceRef("tenant", "project")
    access = AccessContext("tenant", "user", {space}, {space})
    document = Source(
        SourceRef(space, "inline", "handbook", "1"),
        {"source_kind": "document"}, "user", None,
        "Introduction. " * 100 + "Atlas ships on Friday.",
    )
    async with BestMemory.advanced() as memory:
        await memory.engine.observe(access, space, [document])
        trace = RecallTrace()
        hits = await memory.engine.recall(access, "Atlas", 100, trace=trace)
        print(hits[0].text, hits[0].spans, trace.stages)

asyncio.run(main())
```

示例会返回包含 Atlas 的原文窗口、对应坐标和路由计数。传入 `storage_root="./memory"` 可持久化到 SQLite 和正文目录。离线版不创建向量库。若需要模型能力，使用 `BestMemory.advanced(embedding, model, reranker=ranker)`，重排器可省略。只提供其中一个模型，或在离线模式要求画像更新等依赖模型的功能，构造时会报错。

## 每次请求如何选择

| 阶段 | 默认规则 | 观察方式 |
| --- | --- | --- |
| 形成 | `locator["source_kind"]` 显式标记为 `message` 时进入对话处理，其他显式类型只保留原始来源。未标记时排除 `tool`、`system`、`document`。离线版生成经历，模型版再按画像配置筛选发言人，默认只提取用户自述。撤回始终交给原处理器 | 查看来源、经历或画像的版本 |
| 召回 | 普通查询并行使用已配置的全文与向量通道。整句被英文双引号或中文双引号包围时先查全文。通过权限、当前版本和使用限制检查的首条证据含完整短语，且连同格式开销可以交付，才省略向量。否则恢复向量检索后重新融合。引号仅表达偏好，不强制过滤结果 | `retrievers_skipped`、`retrievers_resumed` |
| 重排 | 仅在模型重排器声明可保留初排且合格候选不足两条时省略模型调用。必须执行的筛选器仍运行 | `model_ranker_unneeded` |
| 组装 | 候选均超出预算且没有既有命中区间时，尝试从可见完整来源定位查询窗口。保留原文坐标，扣除格式开销后按原预算和来源覆盖策略组装。显式配置的 `overflow` 优先 | `overflow_excerpts` 记录投影数量，最终交付看 `hits` |

模型版的查询向量编码最多等待 4 秒。超时后沿用已返回的全文等通道候选，追踪记为 `vector_query_timed_out`。没有其他候选时返回编码超时。该上限覆盖本次编码的重试，后台向量索引和重排各自使用原有超时配置。[调整查询编码等待](retrieval.md#限制在线查询编码等待)。

路由计数只在相关路径触发时出现。写入和召回共用一个本地策略实例，策略不读取评测名称、题号、参考答案或评分。`RoutingPolicy.sufficient(request, candidates)` 接收本次完整 `RecallRequest`，自定义策略可用 `request.cost(item, 0)` 检查首条证据的交付成本。引号识别和预算判断是确定性规则。未知任务的收益需要独立评估，历史[开发对照](../../benchmarks/advanced.md)按各自冻结版本解释。

## 替换路由插件

[RoutingPolicy](../../src/best_memory/plugins/routing.py) 定义了形成、延后通道、证据充分性、窗口和重排五个决策。策略应只做本地判断，避免保存或外发来源与证据。可以继承默认策略，只覆盖业务需要的决策。下面让离线实例仅处理明确标记为消息的来源。

```python
from dataclasses import replace
from best_memory import BestMemory, advanced_config, builtin_registry
from best_memory.plugins.routing import AdaptiveRouting
from best_memory.runtime import EmptyConfig

class ExplicitMessages(AdaptiveRouting):
    """只有明确声明的消息才形成对话经历。"""

    def review(self, source):
        return source.locator.get("source_kind") == "message"

registry = builtin_registry()
registry.add("host.routing", "routing", EmptyConfig,
             lambda cfg, **deps: ExplicitMessages(**deps),
             ("overflow",), optional=("vector",))
config = advanced_config(offline=True)
bindings = tuple(replace(b, plugin_id="host.routing") if b.name == "routing" else b
                 for b in config.bindings)
memory = BestMemory(replace(config, bindings=bindings), registry, environ={})
```

`advanced_config()` 默认生成需要宿主提供 `host.model` 和 `host.embedding` 的模型版装配。获取无参入口对应的配置使用 `advanced_config(offline=True)`。手工装配参考[实例构造](assembly.md)。

## 模型版的形成和组装

默认组装让结构化事实按原排名竞争交付名额。同源原文已交付时，事实仍可提供其关系、时效或偏好等结构化信息。原文和事实共用本次请求的权限、版本检查与字数和条数预算。若需复现之前的组装策略，可传入 `BestMemory.advanced(embedding, model, coverage_exempt_layers=())`，或用 `advanced_config(coverage_exempt_layers=())` 生成宿主装配。[开发配对记录](../../benchmarks/advanced.md#事实层独立参与选材)

## 启用画像更新

开发验证可显式使用 `BestMemory.advanced(embedding, model, profile_updates=True)`，也可通过 `advanced_config(profile_updates=True)` 组合宿主插件。这一组合按顺序同步运行 `profile` 和 `evolution`，并为命中的画像事实按精确父版本补查显式变更与适用例外。每条关系保留两个原始报告的版本和依赖，召回仍核对本次范围、白名单、撤回和预算。关系可作为额外依据交付，原自述的历史值继续可查。

处理器依据实际可见的会话位置和原文运行。没有可信先后顺序的自述不推断更新。该选项仍在开发对照中，普通 `BestMemory.advanced(embedding, model)` 只同步形成画像。评估与业务使用同一构造函数。[宿主工厂示例](../../examples/evaluation_candidate.py)

### 由原话补查变化和例外

`BestMemory.advanced(embedding, model, profile_updates=True, profile_source_anchors=8)` 允许独立使用最多 8 条已核验的直接来源作为关系锚点。沿用 `advanced_config(profile_updates=True, profile_source_anchors=8)` 可组合其他插件。零值只使用命中的画像事实。

自定义装配时，`profile.evolution` 以 `index_parent_links=True` 写入前后两个事实版本及其精确来源版本的检索键。`profile.updates.expand` 的 `source_anchors` 配置直接来源的锚点上限，`anchors` 和 `per_relation` 分别控制事实锚点与每类关系的候选数。两类锚点共用本次请求的预算、空间与白名单，任一父版本或来源失效后，旧关系无法交付。来源索引由形成时写入，已有关系如果缺少来源键，需要用原始来源在新的装配中重新形成。

如果命中的事实需要和另一个版本独立比较，可在启用画像变更的装配上给 `updates` 增加下列配置。匹配到变更或例外时，关系和另一端事实都可进入本次候选池。已由检索独立命中的事实沿用原候选来源。补查的事实随触发它的关系复核父版本、授权和撤回。当前陈述、历史陈述和适用条件仍由已有证据和组装策略决定。

```toml
[bindings.updates.options]
include_counterpart = true
```

手工构造时，可将 `ProfileUpdateRecallConfig(source_anchors=8, include_counterpart=True)` 与语义库传给 `ProfileUpdateExpander`。此选项在重排和选材前工作。若目标是补充入模关系的可引用原话，可在交付阶段配置下方的引文补查。

默认补查 `change` 与 `exception`。宿主需要让未解决的矛盾参与选材时，可配置以下类型。冲突按原分类和两份来源版本交付。两侧陈述仍可各自参与检索，是否当前适用由现有事实、时间和条件决定。

```toml
[bindings.updates.options]
relations = ["change", "exception", "conflict"]
include_counterpart = true
```

若需要从已选的变更或例外继续展示原话，可用剩余预算[补交父事实的逐字引文](retrieval.md#从已选关系补交父事实的引文)。引文沿关系实际引用的父版本读取，以原话表达的适用条件为准。

### 在宿主确认任务结束后整理经验

`BestMemory.advanced(embedding, model, execution_lessons=True)` 装配 `execution` 绑定。宿主可同时启用 `profile_updates`。宿主先登记原始消息及单独的结果回执，再调用具名插件的完成入口。下面的 `messages` 是按发送顺序排列的 `Source`，`result` 是宿主从可信执行端拿到并封装的结果 `Source`。只有确认了任务级结果后才调用 `complete`。

```python
from best_memory.plugins.experience.completion import ExecutionMemory
from best_memory.plugins.experience.feedback import ExecutionFeedback

async def remember_execution(app, access, space, run_id, messages, result, succeeded, reward=None):
    engine = app.engine
    await engine.observe(access, space, [*messages, result])
    execution = app.runtime.get("execution", ExecutionMemory)
    feedback = ExecutionFeedback(run_id, succeeded, (result.ref,), reward)
    trace = await execution.complete(engine, access, [message.ref for message in messages], feedback)
    await engine.sync_index(access, space)
    return trace
```

完成插件使用 `action.trace` 建立记录，再同步执行已配置的 `lessons`。有工具响应的操作才进入轨迹，分类为 `skill` 或 `caution` 取决于独立结果，模型也可以返回空提案。回执撤回或换版会让其派生证据失效。重复提交同一版本的回执会复用轨迹，处理器从自己的消费游标继续运行。处理器按本次授权在该空间消费，包括之前尚未处理的变更。

可在 `advanced_config(execution_lessons=True)` 上改绑定实例名或 `action.complete` 的 `processors` 有序列表。宿主也可实现 `ExecutionMemory` 并通过 `execution_memory` 端口注册。只掌握工具操作时保留原始轨迹，按需显式调用 [action.trace](formation.md#没有任务结果时记录行动)。

`BestMemory.advanced(embedding, model, execution_examples=3)` 在同一完成入口增加成功示例。只有宿主明确报告成功才发布 `example`，并且只投影有实际工具返回的调用名称和参数。示例引用原始任务、轨迹和结果版本，可按原任务标题召回，每次请求最多交付配置的条数。它们是历史证据，即使整次执行成功，也不能据此判断单步成功或直接重放旧参数。可以与 `execution_lessons=True` 一起使用。默认 `execution_examples=0`。

执行器改写模型提议时，可向 `complete` 提供 `execution_receipts`。成功示例和经验整理将使用已确认的参数，并保留对原提议和实际执行回执的追溯。[SDK 与 HTTP 接入](formation.md#根据工具回执记录实际执行)

独立装配时，从 `advanced_config(execution_examples=3)` 的 `action_examples`、`examples` 和 `example_search` 三个绑定开始。`action.example.curate` 设置 `from_trace=true` 后消费 `action.trace` 已形成的记录，`outcome_claim` 指定可信结果的谓词。将 `examples` 加入 `action.complete` 的处理器列表，并用 `budget.compose.options.layer_limits.example` 设置交付上限。当回执或消息更正、撤回或不再可读，原示例不再交付。

在仓库根目录运行 `PYTHONPATH=src python examples/advanced.py`。示例自带确定性分类和向量实现，展示同一来源换版、跨批次条件例外、成功回执、技能提案及只交付指定关联和技能。替换成真实模型时允许没有提案。

```python
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, WaitFor
from best_memory.plugins.facts.reader import FactReader

async def remember(embedding, model, reranker=None):
    space = SpaceRef("demo", "alice-personal")
    access = AccessContext("demo", "alice", {space}, {space})
    async with BestMemory.advanced(embedding, model, reranker=reranker) as app:
        source = Source(SourceRef(space, "inline", "format", "1"),
                        {"session": "settings", "ordinal": 1}, "user", None,
                        "I prefer PDF only for invoices.")
        await app.engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
        facts = app.runtime.get("facts", FactReader)
        preferences = await facts.query(app.engine, access, "user", "preference")
        evidence = await app.engine.recall(access, "invoice format", 1200, limit=8)
        return preferences, evidence
```

- 宿主注入 `EmbeddingModel`、`Model` 和可选的 `Ranker`。向量要等维，生成适配器需支持 `complete_json`。模型重排器声明 `uses_model=True` 并明确受限候选出现时是否允许初排。上面的上下文管理器关闭时释放运行时资源，持续服务应在请求外维持实例。
- 默认 `inline` 的 `speaker="user"` 代表单人空间内可信的发言角色。宿主在进入 SDK 前分清人和空间。多人共享空间中不能把不同人都映射成这个角色。为每位可信发言人分别注册实例或替换 Reviewer。用户输入不能声明自己的授权范围。
- 该装配不读取隐含环境覆盖。要叠加配置，使用普通构造的[合并规则](assembly.md)。`advanced_config()` 返回普通 `EngineConfig`，可用 `dataclasses.replace` 更换绑定。自定义注册表需提供 `host.embedding`、`host.model`，启用 `host_ranker=True` 时再提供 `host.ranker`。外部策略沿用现有端口。

### 按编码器的实际限制分块

工具回执中的长数字、代码和公式容易提前耗尽向量模型的输入 token。将宿主的 `PassageMeter` 实例传给 `BestMemory.advanced(embedding, model, passage_meter=meter)`。每个候选窗口先按编码器的实际前缀、特殊 token 和上限计量，超限时再切分。来源版本、原文坐标、查询编码和交付预算沿用原契约。

自定义装配可从 `advanced_config(host_passage_meter=True)` 开始，在注册表中为 `host.passage_meter` 提供 `passage_meter` 端口。计量器应绑定同一个正文编码器。已有持久向量索引切换分块策略时需要重建；默认 InMemory 在新实例中直接使用所选分块。详见[计量器实现和配置示例](retrieval.md#用实际分词器限制向量输入)。

使用仓库冻结的 E5 评估时，可以在支持配置候选的开发入口传入 `--candidate-factory configured_candidate:measured_advanced`。与 `--candidate-preset advanced` 对照，两侧共用形成、查询编码和交付装配。

## 从同一任务的两次执行中学习选材

如果已有能安全重放的业务任务，可以比较默认组装和另一套组装各自交付的整组证据。后台用两次执行的成功差值训练，线上从两组结果中选一组。未传 `paired_utility` 时沿用原始 Advanced 配置。

先在仓库根目录运行 [离线拣货示例](../../examples/paired_utility.py)，无需模型服务。

```bash
PYTHONPATH=src uv run --no-project examples/paired_utility.py
```

示例中同一个仓库的两条登记有时重复，有时分别是两件必需零件。固定只取两条，始终选择同一个策略就会漏掉一类订单。脚本先在两个隔离实例中产生 32 组成对执行，再冻结配置，更换仓库与物料名称后重开三个空库比较。128 次验证只复用两种受控模板，不能据此推断真实任务提升。

### 用宿主回执训练和装配

```python
import json
from dataclasses import asdict

from best_memory import BestMemory
from best_memory.plugins.retrieval.paired_utility import ExecutionPair, PairedUtility


async def fit_policy(engine, access, replays):
    # 每条回执含同一查询、两臂交付、执行结果及输入快照的空间提交序号。
    pairs = (ExecutionPair(r.query, r.baseline, r.alternative,
                           r.baseline_result, r.alternative_result,
                           input_offsets=r.input_offsets) for r in replays)
    policy = await PairedUtility.fit(engine, access, pairs, min_gain=0.05)
    return json.dumps(asdict(policy), allow_nan=False)


def create_runtime(frozen, embedding, model, reranker):
    policy = PairedUtility(**json.loads(frozen))
    return BestMemory.advanced(embedding, model, reranker=reranker, paired_utility=policy)
```

1. 宿主固定任务初态、可见历史、模型、工具、候选顺序和预算。只替换组装器。在隔离副本执行有副作用的任务。两次执行使用同一个非空 `environment_id`、不同的 `execution_id` 和各自独立的结果来源。实际成功与否由宿主核验，单条反馈、召回命中、用户点击、评测答案和裁判标签都不能代替成对执行。
2. 在两次执行之前冻结当前可见历史，保存 `input_offsets = {space: commit.seq}`。每个值是该空间实际输入快照可见的最后一个变更序号。训练器沿变更日志核对输入证据及来源在截止点已提交、执行观察在截止点之后提交，再复核当前授权、留存策略、版本、原文和区间。训练库需保留这些变更日志。业务发生时间晚补时仍按真实提交顺序核对。任务初态和成功标记由宿主负责核验。
3. 训练只保存聚合权重及租户、空间集合和门槛。由宿主保存模型版本、对应回执索引和使用许可。新批次合并仍有效的历史配对重新拟合，移除失效样本后重新冻结。已导出的权重不会因来源撤回自动重算。禁止跨未授权人群共享，受影响版本先停用再重训。
4. 将冻结配置传给 SDK，或把同一个实例交给 `best_memory_server.create_app`。线上无需读取训练回执。不同租户、空间集合变化、历史查询、请求临时来源或必须整组交付的候选沿用原策略。通过 `RecallTrace.stages` 的 `paired_utility.baseline` 与 `paired_utility.alternative` 可查实际分支。停用时移除构造参数。

### 组装决策与适用范围

`paired_utility.compose` 接受 `baseline` 和 `alternative` 两个组装器依赖，配置为上述冻结参数。Advanced 默认候选方案分别使用 `budget.compose` 和 `evidence_utility.compose`，共用已核验的排序、来源覆盖、分层配额和字符预算。需要自定义时，将两项依赖绑定到已完成同条件训练的组装器。替换任一臂都要重新验证。

每组提取四个比例，分别为查询词覆盖、跨条目重复词、通过非查询词连接到命中段落的条目、派生证据与直接来源共现。词面连接只描述结构，不能证明因果关系或消解语义冲突。用备选减原方案的特征差预测两臂成功差值，采用单位 L2 正则的岭回归。平局按零差值处理。结果是相对分数，未经概率校准。

只有原方案需要取舍、两组实际引用或区间不同，且预测收益严格超过 `min_gain` 时才切换。选中一套完整结果后仍由核心完成授权、版本和预算复核。两臂都使用本地组装时不新增模型调用。回放应另留独立任务，比较两种固定策略与学习策略的成功率、胜平负、切换次数和在线 P95。

### 本地验证范围

离线示例中默认、固定备选和学习选择分别成功 64、64 和 128 次。两种模板各重复 64 次，验证项是策略能否根据候选组合改变选择。示例权重只适用于演示，部署时需要用业务回执重新训练。

另用本机 Python 3.12、InMemory、BM25 和 192 条合成来源测量 `engine.recall`，每次最多 160 条、48,000 字符。两种配置交替执行，各预热 4 次后计 100 次。下表单位为毫秒，未计入 HTTP 或模型生成。两批最终均保留原组装，第二批发生了备选试算。

| 场景 | 默认 P50 / P95 / P99 | 成对选择 P50 / P95 / P99 |
| --- | --- | --- |
| 命中内容能全部放入，跳过备选 | 4.43 / 4.88 / 5.17 | 4.45 / 4.89 / 5.02 |
| 所有来源命中公共查询词，需要预算取舍 | 8.59 / 9.37 / 9.51 | 17.77 / 18.90 / 19.66 |

第二批仅组装环节 P95 从 0.15 毫秒升到 9.92 毫秒。私有化部署仍应使用真实流量和目标并发重新测量。

## 数据如何流动

```mermaid
flowchart TD
    A[宿主按有效空间写入版本化来源] --> B[变更日志]
    B --> C[profile 选择自述编号和分类]
    B --> D[episodes 按需保留经历]
    A --> E[actions 核对消息链和工具返回]
    E --> F[有结果的行动记录]
    G[宿主提交实际应用过的记忆和反馈] --> H[feedback]
    H --> I[skills 提炼技能或失败提醒]
    F --> I
    C --> P[按会话顺序关联自述]
    P --> J[语义库及精确原文引用]
    C --> J
    F --> Q[按动作编号独立提炼经验]
    Q --> J
    D --> J
    E --> J
    I --> J
    J --> K[全文和向量候选]
    J --> L[FactReader 专用查询]
    K --> M[RRF 与可替换排序和组装]
    M --> N[核心复核授权 版本 来源 预算]
    L --> N
    N --> O[本次请求的 Evidence]
```

| 具名绑定 | 触发时机 | 数据契约 |
| --- | --- | --- |
| `profile` | 默认写入等待 | `profile.review` 按连接、发言人、会话和正文长度组批。模型只能选编号与分类。已选消息整条原文作为事实值，附精确版本和字符区间 |
| `evolution` | 画像形成后按需调用 | `profile.evolution` 关联更新、例外或冲突，保留两条原话和父版本 |
| `facts` | 请求时调用 | `FactReader` 按主体、谓词、业务时间和知晓时间查询，支持同空间路径和显式纠正。画像用 preference、state、relationship、goal，外部可替换 |
| `episodes` | 宿主按需执行 | `await app.engine.run_processor(access, space, "episodes")` 保留允许复制的原话，独立消费进度 |
| `actions` | 任务结束后 | `ActionTraceRecorder.record` 按真实消息顺序记录有工具返回的动作。没有独立结果时不声明成败 |
| `feedback` | 宿主确认某条已有记忆被使用后 | `FeedbackRecorder.record` 独立记录召回、注入、实际应用。只有 APPLIED 能支持技能 |
| `skills` | 提交轨迹或反馈后显式执行 | `evidence.curate` 只从有效布尔结果提炼。成功进入 skill，失败进入 caution，未知跳过。模型允许返回空提案 |
| `lessons` | 作为行动轨迹另一种整理方法 | `action.lesson` 对一次有反馈的执行独立提炼适用条件、动作下标及结果检查。允许空提案 |
| `recall` | 每次请求 | 复用全文、E5 等宿主向量、RRF 和预算组装。SDK 返回有序证据，宿主负责渲染并用 overhead 计费 |

如果技能整理需要核对工具的实际返回，可将上述 `lessons` 绑定替换为 [`action.observed_lesson.processor`](formation.md#整理技能时读取工具返回)。它按原动作引用回读完整工具返回，只在形成时提供给模型。

动作引用按轨迹中的原始序号去重并排序。模型提交空引用、非整数、越界序号或当前策略不可用的动作时，处理器记录一条告警并跳过该条提案。轨迹与宿主反馈仍可读取，同一次完成中的后续处理器继续执行。需要补录新的依据时，宿主应提交新的可信来源或执行反馈。

模型可以为消息选择一个最相关的画像类别。若同一消息收到多个互相冲突的类别，该消息保留为可回读来源，同批其他有效自述继续形成。越界编号和未知类别仍按无效响应处理。

同一消费批中交错写入的消息按可信的 `locator.session` 归组，组内保持接收顺序，并继续按 `batch_chars` 分段。会话标识为非空字符串或整数，缺少有效标识的消息进入单独的组。画像关联仍使用宿主提供的 `ordinal` 或配置的事件时间确定先后。

如果模型适配器支持并行请求，可在批量导入时用 `BestMemory.advanced(embedding, model, profile_parallelism=3)`，也可在 `advanced_config(profile_parallelism=3)` 中设置。默认并发为 1。每组发给模型前单独核对来源范围和版本。同一消费批按原分组顺序提交修订，模型响应先后可以不同。任何一组失败时，该批的修订和消费进度都不提交，下次执行从上次成功提交的位置继续。

### 为同一会话中的多位参与者形成画像

`BestMemory.advanced(..., profile=...)` 和 `advanced_config(profile=...)` 接收具名画像策略 `ProfileConfig`。省略策略时沿用 `inline` 连接中 `user` 发言人的默认装配。以下示例适用于由宿主提供了可信发言人身份的聊天记录。

```python
from best_memory import BestMemory
from best_memory.plugins.facts.profile import ProfileConfig

profile = ProfileConfig(
    connection_id="inline",
    speaker=None,
    predicates=("preference", "state", "relationship", "goal"),
    excluded_speakers=("assistant", "system", "tool", "developer"),
)
memory = BestMemory.advanced(embedding, model, profile=profile)
```

`profile.review` 和 `profile.span.review` 的 `speaker` 接收单个稳定参与者 ID 或 ID 列表。Python 构造参数和环境 JSON 也可显式给 `None` 或 `null`，处理所选连接内所有有标识的发言人。`excluded_speakers` 再从中排除指定身份，优先于显式名单。原始消息的回读和召回仍按连接策略与读取范围处理。TOML 可直接用 ID 列表。

```toml
[bindings.statements.options]
speaker = ["mira-id", "leon-id"]
```

每条 `Source.speaker` 由宿主从可信参与者信息填写。同一个会话里交错的发言按参与者分别提交给模型。模型负责分类或摘录，事实主体沿用原消息的 ID 和版本。使用 `reader.query(engine, access, "mira-id", "preference")` 只读取该主体已获准的自述。访问范围继续由宿主策略确定。

若连接器要在 `Source.speaker` 保留原消息的显示名，给 Reviewer 配置 `participant_locator_key`，并在每条消息的 `Source.locator` 提供可信的稳定 ID。此时纳入和排除名单均匹配稳定 ID，`FactEvidence.subject` 存储稳定 ID，`FactEvidence.speaker` 保留该版本消息上的显示名。显示名相同的不同人继续独立形成。本人改名后可用同一 ID 查询前后的陈述。缺少定位 ID 的消息跳过画像形成。

```toml
[bindings.statements.options]
speaker = ["account-a", "account-b"]
participant_locator_key = "account_id"
```

### 从一句话提取多条自述

当一条发言同时包含多项事实时，可将 `advanced_config()` 的 `statements` 绑定改为 `profile.span.review`。构造方式沿用 [具名配置](assembly.md#实际装配与扩展)，注册表仍提供 `host.model` 和 `host.embedding`。

```python
from dataclasses import replace
from best_memory import advanced_config

base = advanced_config()
config = replace(base, bindings=tuple(
    replace(binding, plugin_id="profile.span.review") if binding.name == "statements" else binding
    for binding in base.bindings
))
# async with BestMemory(config, registry, environ={}) as app:
#     await app.engine.observe(access, space, sources)
```

模型为每条独立自述返回消息编号、类别和一段连续引文。SDK 将引文定位到唯一原文区间，用精确来源版本和绝对字符区间标识这条事实。引文必须逐字匹配、在同一消息中只出现一次，且首尾都处于词边界。比如从 `I moved to Rome.` 截出的 `moved to Rom` 不会形成事实。同一区间收到不同类别时只放弃该区间。`FactReader` 可分别查询各段事实，来源勘误或撤回后，所有依赖旧版本的片段和关系一起失效。整理器仍按不同消息的顺序关联自述，同一消息的多个片段共用一个时间位置。

首次分类会把停止保留的请求与偏好变更区分开。`profile.review` 选中后会保存整条发言，因此分类指令要求跳过包含遗忘请求的消息。`profile.span.review` 可从同一条发言提取独立自述，引文需排除用户要求遗忘的内容。存量事实需要由宿主通过授权的更正或撤回流程处理，原始消息的可见性由来源留存策略和读取范围决定。

### 按业务条件形成和使用画像

宿主可以声明已经认识的业务条件字段，例如报告用途或值班班次。`BestMemory.advanced()` 收到非空 `condition_keys` 时启用逐字画像 `profile.span.review`，并在原有预算组装器前启用 `fact.resolve.compose`。以下配置可将「我在夜班时偏好 PDF 发票」这类自述保留为带班次的事实。配置中的 `speaker` 须匹配宿主在来源上登记的发言人，使用可信账号字段时沿用 `participant_locator_key`。

```python
from best_memory import BestMemory
from best_memory.plugins.facts.profile import ProfileConfig
from best_memory.plugins.facts.reader import FactReader

profile = ProfileConfig(
    connection_id="inline",
    speaker="user",
    predicates=("preference", "goal", "state"),
    condition_keys=("shift",),
    confirm_self_reports=True,
)

async with BestMemory.advanced(embedding, model, profile=profile) as app:
    await app.engine.observe(access, space, sources)
    attrs = {"shift": "夜班"}  # 条件值由宿主传入，与引文中提取的值逐字匹配。
    facts = app.runtime.get("facts", FactReader)
    preferences = await facts.query(app.engine, access, "user", "preference", context=attrs)
    evidence = await app.engine.recall(access, "发票格式", budget=4000, attributes=attrs)
```

自定义 TOML 装配时，给实际连接到 `review.processor` 的 `profile.span.review` 绑定设置 `options.condition_keys = ["shift"]`，并按[事实组装配置](evolution.md#在召回组装时解析已入选候选的事实冲突)接入 `fact.resolve.compose`。每项非空条件值必须在同一段精确引文内以完整词出现。启用发布前复核时，模型还需核对条件是适用范围而非提及的主题，以及是否遗漏或放宽了范围。同一引文产生冲突的条件提案时会跳过该区间。`FactReader` 返回结构化的 `conditions`，普通证据正文也附带这些已确认的条件，精确原文通过 `source_selectors` 回读。

查询显式传入空对象时，只保留通用画像事实。省略 `context` 或 `attributes` 时可以浏览各条件下的事实。普通召回中的原始来源按既有权限和预算交付，条件匹配作用于已经形成的事实。只需画像时，可用 `FactReader` 或由宿主用 `allowed_refs` 限定候选。来源更正、撤回和禁止持久化的规则保持生效。

### 发布前独立复核画像提案

`profile.review` 和 `profile.span.review` 都支持以下可选项。

```toml
[bindings.statements.options]
confirm_self_reports = true
```

首轮有有效提案时，以发言原文和已定位引文做一次独立判断。模型只能确认原提案，SDK 发布获确认的精确版本和区间。复核检查发言者是否确实自述，以及引文是否保留了影响语义的条件和例外。对于要求停止保留或使用的信息，复核应拒绝相应提案，已落库记忆的撤回由宿主授权后执行。进入第二次模型调用前重新核对来源版本和使用权限。生产中可把画像处理器移出即时等待列表并交由宿主调度。

两个画像插件都可以设置 `truncation_split_depth = 2`，也可在 Python 构造 `ProfileConfig` 时传入同名参数。默认值为 0。模型适配器确认响应触及输出上限时，按完整发言等分并逐组重新核对来源权限及版本。拆至单条发言或达到指定深度后，仍遇截断则上报错误。整组成功后才发布画像并推进处理器消费进度。

### 后台检查未形成自述的发言

为 `profile.review` 或 `profile.span.review` 配置 `review_unselected_reports = true`，可让同一批次对首轮没有有效自述的发言再检查一次。第二轮对每条待复查发言返回一项明确判断。文本支持时补入一条最明确的自述，缺少证据时弃权。第二轮使用相同类别和原文校验，重点检查埋在长发言里的经历、选择和适用条件。若同时开启 `confirm_self_reports`，两轮提案一起接受发布前复核。

#### 提案全部驳回后检查同一发言中的其他自述

使用 `profile.span.review` 且启用确认时，可以增加以下配置。SDK 只复查提案全部被驳回的发言，例如同一发言先提出格式请求，随后明确自述另一种格式偏好。补回的引文需要来自同一原始版本，与之前驳回的区间完全分离，并通过一次独立确认。开启引文修复时，修复后的区间也要满足这个约束。复查给出类别但引文为空时，该条按弃权处理。所有模型调用运行在原画像处理器内，沿用版本、权限和提交规则。

```toml
[bindings.statements.options]
confirm_self_reports = true
review_distinct_after_confirmation = true
```

Python 调用可向 `ProfileConfig` 传入同名参数，并以 `extract_spans=True` 构造 `ProfileReviewer`。HTTP 部署加载相同的具名绑定。默认关闭。

#### 复核时补齐原话中的适用条件

使用 `profile.span.review` 并启用 `confirm_self_reports` 后，可再设置 `repair_self_report_quotes = true`。例如首轮只摘出「我用 CSV」，复核可扩展到原发言中的「只在期末对账时我用 CSV」。普通确认依然是默认选项。

```toml
[bindings.statements]
plugin_id = "profile.span.review"
dependencies = { model = "model" }

[bindings.statements.options]
connection_id = "inline"
speaker = "user"
predicates = ["preference"]
confirm_self_reports = true
repair_self_report_quotes = true
```

SDK 核对复核引文在同一发言中唯一出现，且区间完整包含原引文。启用 `condition_keys` 时，提案已标明而原引文漏掉的条件可以交给复核，只要条件确实出现在同一发言中。最终引文必须同时包含原引文和所有已声明条件，类别、条件值、发言人及原始来源版本沿用提案。包含被要求遗忘内容的提案应在复核中排除；无效或无法唯一定位的引文略过。修复复用同一次后台确认调用，启用时会改变确认响应结构。已有消费游标照常向前，若需重放同一历史，请在独立副本上以该装配重建画像。

```toml
[bindings.statements.options]
review_unselected_reports = true
```

直接构造时可将同名参数传给 `ProfileConfig`。第二轮仍在发送前重新核对来源版本和使用权限，新增事实引用各自的精确原话。只有完整批次成功后才提交事实与消费进度。该选项默认关闭，可把 `profile` 处理器交给后台调度，避免新增模型请求进入用户等待时间。

### 更正与时效

同一来源勘误时保持 `source_id`，提交新的 `source_version`。当前读取会淘汰依赖旧版本的事实和技能。撤回源版本也会使依赖它的历史读取失效。不同发言是独立事件。分类保留条件原文，不自动把后一次发言解释成对所有场景的永久覆盖，也不会将消息时间当作生效时间。要按条件维护确定的状态，请使用[独立业务键和生效时间](evolution.md#按稳定键维护偏好项)及 [fact.latest](formation.md#业务生效时间和迟到的更正)。专用事实查询与普通召回有不同的语义，普通召回可以同时交付新旧陈述。

### 跨批次关联自述

将下面的代码放在 `remember` 的 `async with` 中，第一次写入后、`return` 之前。宿主从可靠的历史顺序填写 `session` 与整数 `ordinal`。前后两次 `observe` 是两个不同事件。

```python
await app.engine.run_processor(access, space, "evolution")
later = Source(SourceRef(space, "inline", "print", "1"),
               {"session": "settings", "ordinal": 2}, "user", None,
               "For invoices going to accounting, use CSV instead.")
await app.engine.observe(access, space, [later])
changes = await app.engine.run_processor(access, space, "evolution")
await app.engine.sync_index(access, space)
for change in changes:
    note = await app.engine.read_evidence(access, change.ref)
    if note:
        print(note.layer, len(note.sources))
```

- 默认仅相同空间、连接、会话和稳定主体的画像事实可组对。缺位置的自述仍可独立读取。单组出现重复位置时跳过该会话。模型选两个不同的编号、主题与可能的关系，SDK 按宿主位置决定 `earlier` 和 `later` 的原话。模型选反顺序也不会逆转历史。
- 若所有会话共用可信的全局 `ordinal`，设置 `changes` 的选项 `{"cross_sessions": True}`。重复序号时跳过对应的跨会话分组。
- 若接入方能提供可信的 `Source.occurred_at`，设置 `{"cross_sessions": True, "cross_session_order": "occurred_at"}`。跨会话边只连接时间严格不同的两条自述，来源需要 `locator.session`，可省略 `locator.ordinal`。相同时间和缺时间的自述仍可在各自会话内按 `ordinal` 整理。这里的时间决定陈述先后，事实生效仍由宿主或独立事实策略处理。
- 若调用方需要同时呈现两段自述的记录时间，在 `changes` 的选项中设置 `include_observation_times = true`。新形成的关联正文会为 `earlier` 和 `later` 分别附上 `earlier_observed_at` 和 `later_observed_at`。值取对应原消息的带时区 ISO 8601 时间，缺失时为 JSON `null`。例如某人在周五提到周一搬家，字段记录的是周五这条消息的时间。
- `profile_evolution` 的 `possible_relation` 可取 `change`、`exception` 或 `conflict`。关系和主题是模型解释，条件以原话为准。`FactReader` 仍按明确的更正边和有效期读取原值。若同一批对同一对父版本返回不同的关系标签，只放弃这一对关系。同批其他有效关系照常发布，两个父版本也可独立回读。任一父版本或来源失效后整条解释不可交付。
- 默认回看本次消费批之前同一空间的 100 条变更，包含来源、其他层和撤回。单组正文上限为 16,000 字符。在原分组内没有可比较陈述时，整理器为每条新自述尝试选取同一分组范围内最近的一条在前依据，两条正文合计须在同一预算内。已有可比较组沿用原分组。跨出回看窗口的陈述无法纳入。本次消费发布的每条关系至少涉及一条新自述。通过具名绑定 `changes` 的 `lookback_events=0` 关闭回看，通过 `batch_chars` 改变分组。参见[批量插件契约](formation.md#批量形成与模型选项)。
- 多人共用空间时，可以给 `changes` 设置 `lookback_scan_events`。启用后，它是消费批之前最多检查的原始变更数，`lookback_events` 则限制每个本批涉及的主体和会话最多接纳多少已有画像版本。开启跨会话整理时，同一主体的跨会话组另有同样的名额。已失效版本及已撤回来源不占名额。事实是否可提供给模型仍由引擎按本次读取范围和来源策略复核。
- 分组边界使新自述与当前组的其它证据无法比较时，整理器默认补入预算内最近的在前自述。在 `[bindings.changes.options]` 下可设 `bridge_by_lexical_overlap = true`，按两条原始自述的共享词比例选择组外依据，得分相同时沿用最近顺序。当前组已经可比较时，只有组外依据的重合度严格高于组内在前依据，才额外提交一组。每条新自述在每个时序分组最多追加一次。关系仍由整理模型判断，主体、来源版本、时序和预算条件继续生效。

```toml
[bindings.changes.options]
lookback_events = 16
lookback_scan_events = 1000
```

### 发布前复核关系

若宿主希望先检查关系提案，在 `evolution` 处理器上注入 `profile.relation.review`。复核模型只读取经过核验的两条原文和先后位置。只有独立判断与提案类别一致时才发布。若中途撤回或更换了用于复核的父版本，这次消费会停止，宿主可在同一处理器上重试。消费和结果仍在同一事务提交。

```python
from dataclasses import replace
from best_memory import BestMemory, advanced_config, builtin_registry
from best_memory.runtime import EmptyConfig, PluginBinding

def with_relation_review(embedding, model, review_model):
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    registry.add("host.reviewer_model", "model", EmptyConfig, lambda cfg: review_model)
    config = advanced_config()
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "revision_selector": "relation_review"})
        if b.name == "evolution" else b for b in config.bindings
    )
    bindings += (
        PluginBinding("reviewer_model", "host.reviewer_model"),
        PluginBinding("relation_review", "profile.relation.review", dependencies={"model": "reviewer_model"}),
    )
    return BestMemory(replace(config, bindings=bindings), registry, environ={})
```

写入来源后，沿用 `await app.engine.run_processor(access, space, "evolution")`。具有有效提案的组会追加一次复核模型调用。复核发生在该处理器的新提案提交前，已发布的修订仍有各自版本。当前装配使用同一会话内的自述。若已为来源提供可信的跨会话顺序，可同时按前一节配置 `changes`。

### 按需并行形成

```python
import asyncio
from best_memory import WaitFor

async def process(engine, access, space, sources):
    await engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
    async with asyncio.TaskGroup() as group:
        for name in ("episodes", "profile"):
            group.create_task(engine.run_processor(access, space, name))
    await engine.sync_index(access, space)
```

两项相互独立，每个消费者分别提交修订和游标。并行调用不提供跨消费者的联合回滚。必须先写入轨迹或反馈再执行依赖它们的 `skills`。处理失败后按原实例名重试。可按[生命周期与调度](lifecycle.md)把触发方式改为定时任务。

### 真实反馈和适用范围

见[可运行示例](../../examples/advanced.py)。一次执行提交一个独立的结果来源。原始消息和结果都要经过精确版本、允许范围、留存策略及撤回检查。SDK 不从工具有返回推断任务成功，不把整次成功归因于其中某一步。未知成败时不传 feedback。不可见的评测正确性、标准答案和标注不允许充当反馈。可复用技能需要可观测完成条件，失败提醒不得当作成功步骤。宿主仍需确定执行前置条件和工具权限。

对有独立结果的一条行动轨迹，可以在 `actions.record(..., feedback=...)` 后选择一种整理方法。

```python
receipts = await app.engine.run_processor(access, space, "lessons")
await app.engine.sync_index(access, space)
for receipt in receipts:
    item = await app.engine.read_evidence(access, receipt.ref)
    if item:
        print(item.layer, item.title, len(item.sources))
```

`lessons` 每条轨迹最多发布一条。成功记录包含 `condition`、`procedure`、`check`，失败记录以 `limitation` 代替步骤。两者保留任务级布尔结果，`actions` 从零编号，指向父轨迹 `observed_actions` 中模型引用的动作。SDK 核验下标和出处，无法藉此确认归因、条件是否充分或程序能在另一环境成功。模型没有收到工具返回正文。按需复核时通过原始记录回执读出精确父版本和来源，重新遵守本次请求范围。

保留 `actions.record` 返回的轨迹版本。审计技能中的某个动作时，将其序号传给 `actions.read_step(engine, access, trace_ref, step)` 读取原始调用和对应工具返回。这个入口可用于独立核对模型的动作引用。[轨迹接入与范围示例](formation.md#没有任务结果时记录行动)

`skills` 可以结合相关支持、修订旧技能，也可处理实际应用过的反馈。两个处理器消费进度独立。同时执行会为同一次任务生成不同提案，可能重复计费。二者都没有随 `observe` 自动开启。

### 请求级工作记忆

调用 `recall` 后得到统一的 `tuple[Evidence, ...]`。同一范围可进一步用 `allowed_refs` 收窄，传空集合时无交付。直接读取无需打开 View。插件可以增加新层，核心不维护固定的分栏清单。`budget.compose` 的 `coverage=True` 会延后同源内容，预算有余时仍可能选到。可选 `balance_layers=True` 按本次候选层首次出现顺序轮流试放，层内保持原先排名。两者均遵守条数、格式费用和层级名额。不要把这两种策略解释成保证相关性、语义冲突已消解或所有层都必然出现。
