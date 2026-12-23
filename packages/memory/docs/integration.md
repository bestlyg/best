# best-memory 宿主接入指南

本包提供可导入的 Python 记忆核心及官方可选插件。宿主负责身份、租户空间授权、来源服务和业务视图策略。

[演化与升级指南](guides/evolution.md) 包含多轮召回、可插拔事实与反馈服务、SQLite 重建和评估方法。

[统一实验装配](guides/advanced.md)提供自述画像、可追溯的操作轨迹、执行结果和技能形成。

[构造方式与可运行示例](guides/assembly.md#如何选择配置)说明离线最小实例、唯一推荐装配 `BestMemory.recommended(embedding)` 和第三方注册表的差异。推荐版只依赖宿主的嵌入接口，普通构造保留配置分层。

## 1. 最小用法

```python
import asyncio
from best_memory import BestMemory, AccessContext, Source, SourceRef, SpaceRef

async def main():
    space = SpaceRef("tenant", "workspace")
    access = AccessContext("tenant", "alice", frozenset({space}), frozenset({space}))
    source = Source(SourceRef(space, "inline", "msg-1", "1"), {}, "alice", None, "Reports use PDF.")
    async with BestMemory(environ={}) as memory:
        await memory.engine.observe(access, space, [source])
        scope = access.narrow([space])
        assert await memory.engine.visible_refs(scope, [source.ref]) == {source.ref}
        assert (await memory.engine.read_evidence(scope, source.ref)).text == source.text
        hit, = await memory.engine.recall(scope, "PDF", 4000)
        print(hit.text)
        assert await memory.engine.recall(scope, "PDF", 4000, allowed_refs=frozenset()) == ()
asyncio.run(main())
```

默认 InMemory 语义与正文，SQLite FTS 全文召回。启用官方形成插件后可自动派生经历，再通过 Curator 整理为知识及技能。构造参数、环境变量、TOML 和默认值的合并见 [装配指南](guides/assembly.md)。

## 2. 架构与依赖

```mermaid
flowchart TD
    A[可信宿主或 AccessResolver] -->|授权与本次选择取交集| R[ReadScope]
    R --> Q[直读、召回、实时来源、规则注入]
    R -->|需要目录时| V[ViewService 多目录融合与索引]
    V -->|目录内的精确版本| Q
    Q --> C[MemoryEngine 证据校验]
    C --> S[SemanticStore 与可选 MemoryFileStore]
    C --> P[SourceProvider 与 SourcePolicy]
    C -->|召回| H[RecallSession 与可插拔 RecallStrategy]
    H --> J[检索、融合、扩展、筛选与组装]
    J --> K[可选 EmbeddingModel 与 VectorIndex]
    A -->|单独授予写范围| W[AccessContext]
    W --> C
    B[BestMemory 与 PluginRuntime] --> C
    B --> T[Scheduler 与 EventBus]
    T --> G[具名 SpaceProcessor]
    G --> I[可选 Reviewer 与 Curator]
    I -->|修订和消费进度| C
```

宿主决定当前身份可以访问哪些空间，再按本次业务选择收窄。核心只接受这次请求的有效范围，复核证据版本、撤回、来源策略和结果预算，原子提交形成修订与消费进度。普通召回不需要打开目录。若宿主还要限定一组版本，可给读取、召回和[具名视图](guides/views.md#指定具名视图允许的精确版本)传入同一个 `allowed_refs`。显式空集合不交付记忆或动态来源。

| 接入任务 | 文档 |
| --- | --- |
| 构造 BestMemory、TOML/环境、第三方插件 | [装配](guides/assembly.md) |
| 原始数据和三类存储 | [存储与来源](guides/storage-sources.md) |
| Reviewer、Curator、通用变更消费 | [形成](guides/formation.md) |
| 检索、向量、融合、重排与自定义完整策略 | [召回](guides/retrieval.md) · [关联片段语义排序](guides/retrieval.md#在每一跳融合语义排名) · [复核关联片段](guides/retrieval.md#复核关联片段) |
| 物理/逻辑目录、权限融合与 index.md | [视图](guides/views.md) |
| 定时、即时、事件与失败恢复 | [生命周期](guides/lifecycle.md) |

## 3. 数据类型与归属

| 类型 | 作用 |
| --- | --- |
| SpaceRef(tenant_id, space_id) | 宿主确定的空间标识 |
| ReadScope | 可信租户、主体和本次有效可读空间集合 |
| AccessContext | 继承 ReadScope，额外声明可写空间 |
| SourceRef(space, connection_id, source_id, source_version) | 原始对象的精确版本 |
| Source、SourceConnection、SourcePolicy、SourceSelector | 原始事件、适配器连接、留存及定位约束 |
| MemoryRef(space, memory_id, version) | 一条记忆的精确版本 |
| MemoryRecord、Layer、Claim | 正文、主体、说话者、时效、层级、结构化断言、来源与父链 |
| Revision、ChangeEvent、CommitReceipt、OperationProgress | 幂等修订、变更日志、提交回执与消费者进度 |
| Candidate、Evidence、TextSpan、TextChunk、VectorChunk | 召回候选、已核验证据、原文区间及向量分块 |

常用路径为来源 → 经历（episode）→ 知识（knowledge）→ 技能（skill）。支持自定义类型，同空间可直接引用来源或组合不同版本的父记忆。核心和存储共同检查依据，具体类型关系通过 dependency_policy 注入。原始数据可由平台表、S3、文件、动态消息或宿主对象回读。语义表、正文存储和向量表的实际布局由各后端决定；SQLite 实现包含版本、当前头、结构断言、来源、父链、变更及消费游标表。

### 核心数据字段

所有引用都带 SpaceRef。宿主注入的 ReadScope 含 tenant_id、principal_id 和本次有效 read_spaces。所有空间必须属于同一租户。写入另需 AccessContext.write_spaces。

| 类型 | 字段与含义 |
| --- | --- |
| SourceRef | space、connection_id、source_id、source_version（连接提供方解释的字符串版本） |
| Source | ref、locator、speaker、occurred_at、text（可空）、withdrawn、recorded_at |
| SourceConnection | connection_id、provider_id、config（提供方验证的映射）、policy |
| SourcePolicy | persist_reference、persist_content、index_content、persist_derivations、recheck_access_on_use |
| SourceReadResult | ref、status、text、actual_version；ReadStatus 为 OK、DENIED、DELETED、CHANGED、UNAVAILABLE |
| MemoryRef | space、memory_id、version（正整数） |
| UseRestriction | ref、speaker、subject、request、model_eligible。最后一项由核心根据限制记录的全部来源计算，见[使用限制插件](guides/retrieval.md#使用限制与模型输入) |
| MemoryRecord | ref、layer、title、subject、speaker、occurred_at、content、sources、parents、claims、effective_from、effective_until、recorded_at、withdrawn、file_key、content_hash、use_restrictions、source_selectors |
| Claim / SourceSelector | predicate、value、qualifiers / source、locator |
| Revision / CommitReceipt | record、expected_version、operation_id / operation_id、ref、seq |
| ChangeEvent | event_id、event_type、space、seq、operation_id、object_ref、previous_ref、occurred_at、correlation_id、causation_id、schema_version |
| RecallRequest | access、query、budget、limit、allowed_refs、at、historical、source_queries、overhead，构造后不可变 |
| Candidate / Evidence | ref、score、channel、spans / ref、text、title、subject、speaker、occurred_at、score、sources、layer、spans、request_only |
| TextChunk / VectorChunk | start_char、end_char、text、embedding_context / ref、chunk_no、start_char、end_char、embedding |
| DirectoryRef / FileRef | provider_id、space、locator；FileRef 可附带 memory_ref |
| Mount / ViewPlan / ViewEntry | path、sources / mounts / name、directories、file、description、synthetic |

```mermaid
classDiagram
    Source --> SourceRef
    Source --> SourceConnection
    SourceConnection --> SourcePolicy
    SourceRef --> SpaceRef
    MemoryRecord --> MemoryRef
    MemoryRecord --> SourceRef : sources
    MemoryRecord --> MemoryRef : parents
    MemoryRecord --> Claim
    MemoryRef --> SpaceRef
    Candidate --> TextSpan
    Evidence --> TextSpan
    RecallSession --> RecallRequest
    RecallRequest --> ReadScope
    AccessContext --|> ReadScope
    ViewPlan --> Mount
    Mount --> DirectoryRef
```

查看源文件 [公共数据契约](../src/best_memory/models.py)、[召回会话](../src/best_memory/recall_session.py)、[视图数据类型](../src/best_memory/plugins/views/contracts.py)。

## 4. 写入、形成、修订与撤回

```python
from best_memory import BestMemory, WaitFor

config = {
    "bindings": {
        "episode": {"plugin_id": "episode.review", "dependencies": {"store": "store"}},
        "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "episode"}},
    },
    "processors": ["review"],
    "eager_processors": ["review"],
}
async with BestMemory(config) as runtime:
    receipts = await runtime.engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
    formed = await runtime.engine.run_processor(access, space, "review")
    status = await runtime.engine.status(access, space, receipts[0].operation_id)
```

observe 的 processors 可覆盖本次要等待的具名实例；默认 eager_processors。手工发布使用 publish(access, revision)。直接读精确版本使用 read_evidence；历史版本可传 historical=True，当前撤回及来源授权仍会核验。编辑来源使用新的 source_version，撤回使用新版本及 withdrawn=True；派生记录的父链随来源失效。已知定位符时用 read_transient 临时读取；按问题发现外部证据时，使用 recall(..., source_queries=[SourceQuery(space, connection_id, parameters)]) 与本地记忆联合召回。返回的 request_only 证据仅供当次使用。[Lark、XE、S3 和 MySQL 的接入与留存](guides/storage-sources.md#让外部数据参与同一次召回)。

## 5. 插件配置表

`EngineConfig` 的字段均为通用装配契约。

| 字段 | 含义 |
| --- | --- |
| bindings | PluginBinding 序列，每项含 name、plugin_id、options、dependencies |
| storage、files | 语义库、可选正文后端的绑定名 |
| connections、providers | 来源连接定义与提供方绑定名集合 |
| processors、eager_processors | 具名空间任务集合及写入默认等待顺序 |
| recall、eligibility | 召回策略与可选自然语言使用限制审核绑定 |
| dependency_policy | 可选的记忆类型依赖约束，允许的直接父类型由宿主配置 |
| views | 业务视图名到 ViewService 绑定名的映射 |
| access | 可选 AccessResolver 绑定 |
| schedules、scheduler、observers | 任务计划、调度器工厂、观察器实例 |

内置插件只在绑定后实例化。下表列出常用的装配位置及可运行示例。

| 目标 | 插件与依赖 | 示例 |
| --- | --- | --- |
| 存储与定时消费 | `memory.store`、`sqlite.store`、`memory.files`、`local.files`、`inline.source`、`interval.scheduler` | [存储](guides/storage-sources.md) · [调度](guides/lifecycle.md) |
| 批量读取精确版本 | `await engine.read_evidence_batch(access, refs, allowed_refs=allowed)` 按首次出现顺序去重，统一复核后省略不可交付项。要求全链时核对返回引用和原序列 | [按序回读轨迹](guides/formation.md#没有任务结果时记录行动) |
| 有执行结果的学习 | `evidence.curate` 的 `failure_layer` 将失败提案和成功技能分开。反馈须实际应用才可作依据 | [分层和过滤](guides/formation.md#从执行反馈形成技能) |
| 没有结果的行动 | `action.trace` 用已观察到工具响应的来源版本形成记录，不推断成功 | [直接构造和具名绑定](guides/formation.md#没有任务结果时记录行动) |
| 从轨迹形成示例 | `action.example.curate` 依赖 store，经 `curate.processor` 消费成功经历，可用 `record_failures` 另存失败尝试 | [形成与失效](guides/formation.md#从成功经历提取操作示例) · [与技能一起召回](guides/retrieval.md#按标题找示例并按层限制交付) |
| 生成和整理记忆 | `episode.review`、`model.review`、`batch.model.review`、`evidence.curate`、`batch.model.curate` 通过 `review.processor` 或 `curate.processor` 接入 | [形成](guides/formation.md) |
| 行和文本形成事实 | `fact.row.review` 接收完整行，`fact.model.review` 依赖 model 并可注入 subjects。用 `fact.reader` 和 `fact.latest` 按生效时间读取 | [完整行](guides/formation.md#业务生效时间和迟到的更正) · [文本和引文](guides/formation.md#从文本抽取带引文的事实) · [时间与冲突](guides/evolution.md#单值和多值的冲突策略) · [逐项更新偏好](guides/evolution.md#按稳定键维护偏好项) |
| 跨段关联 | `evidence.chain` 依赖 model。输入同空间、获准版本的证据，逐段核对连接词并在模型返回后复核整个输入集合 | [接入与边界](guides/evolution.md#用原文检查跨段关联) |
| 控制摘要分组 | `tree.summary` 依赖 model，可将 grouping 绑定到 `balanced.groups` 或宿主实现 | [分组](guides/evolution.md#注入相邻分组策略) |
| 召回编排 | `recall.pipeline` 依赖有序 retrievers，可选 planner、fusion、expanders、ranker、composer、span_selector、vectors、embedding、chunker | [召回](guides/retrieval.md) |
| 按阶段筛选原文 | `passage_filters` 在投影前筛选，`delivery_filters` 在组装后继续收窄。两者均按顺序执行 | [自定义匹配特征](guides/retrieval.md#用相邻词组匹配关联证据) · [排除附录](guides/retrieval.md#交付正文时去掉固定附录) |
| 目录和注入 | `view.service` 依赖 strategy 与 providers，可配置 merge、conflicts、renderer | [视图](guides/views.md) |

第三方插件使用 PluginSpec 和 PluginBinding 注册。配置模型由对应插件定义，配置字段由工厂解释。支持一个服务依赖多条检索通道、多个目录提供方，或多个不同配置的策略实例。默认 registry 可以注册全部官方工厂，仅配置的绑定参与实例化。

## 6. 模型、存储与权限接入

- Model、EmbeddingModel 与具体模型供应商分离；OpenAIModel 和 OpenAIEmbeddingModel 可接受宿主持有客户端。模型凭据由宿主配置管理。
- SemanticStore、MemoryFileStore、VectorIndex 均为抽象类。SQLite、InMemory 和不可变正文是官方实现。持久向量代际必须提供稳定 consumer_id。
- SourceProvider 负责连接与定位参数校验、原系统授权及版本回读。核心检查当前来源和父链，索引与派生受 SourcePolicy 限制。
- RecallStrategy 只能返回经 RecallSession 回读的引用。核心使用实际正文执行区间、授权、时效、撤回和最终预算复核。
- Ask-BI 的 USER、USER_PROJECT、PROJECT 由宿主在可信入口或 AccessResolver 组合并收窄。普通读取、召回和规则注入复用这份 [ReadScope](guides/views.md#本次请求的读取范围)。目录视图按需装配，空挂载没有目录项或目录召回结果。

## 7. 生命周期与验收

使用 async with BestMemory 管理资源，或直接启动并关闭 MemoryEngine。即时、定时和变更事件触发共享具名消费者进度。验证应覆盖默认装配下的观察、回读和召回、官方形成与连续整理、失败后的原子游标、视图授权与空集合、来源撤回、任意策略的证据和预算约束、持久化重启以及配置优先级。

验收时在远程验证环境的固定源码检出目录中执行以下检查，确保使用同一解释器和依赖版本。

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
ruff check src tests benchmarks examples
mypy src
PYTHONPATH=src python examples/optional_plugins.py
PYTHONPATH=src python examples/host_view.py
PYTHONPATH=src python examples/dynamic_source.py
PYTHONPATH=src python examples/evolution.py
```

日常开发按[分级评估](../benchmarks/evaluation-tiers.md#在评估机运行)执行。纯召回改动先用 `--evidence-only` 查看证据交付，再用 `--tier l2-3 --panels locomo` 等单项命令做 3～5 题配对。默认 L3 做跨场景回归。扩大验证时显式选 Quick，出现明显收益时用 Standard 复查。所有开发档都保留完整输入历史和原生交互，不能作为正式成绩。超长原文可单独启用[区间交付](guides/retrieval.md#超长来源的区间交付)。

工具请求和返回各自作为一条来源接入时，可用[成对预算组装](guides/retrieval.md#一起交付请求与响应)配置关联标识与独立证据预留。它只影响已召回证据的取舍，无需启用目录视图或记忆形成插件。

正式验收用 Full，要求每个基准至少 100 对共同有效、覆盖冻结范围并复核原生判分。独立性按用户、历史、任务组和已接触的输入另行检查。参考答案、选择项、题型和证据标注不得进入记忆形成或召回。只在版本冻结后使用最终留出。当前结果见[统一产品基线](../benchmarks/product-baseline.md)。

现有评估回执按各自源码提交和数据指纹保留。[评估报告](../benchmarks/remote-v1-report.md) 与 [独立验证](../benchmarks/remote-v2-report.md) 使用拆分前固定版本，拆分后的表现需重新配对验证。

按宿主规则组装模型上下文可以直接调用 `resolve_injections(engine, scope, request, rules, budget)`。需要挂载目录时用 `runtime.resolve_context(name, scope, request, budget)`。[动态与长期注入](guides/views.md#动态与长期注入)共用[交付前复核](guides/views.md#多条规则如何一起交付)。调用模型前检查 `result.missing`，由宿主决定缺少必需证据时如何处理。
