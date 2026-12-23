# 接入原始数据、语义库、记忆正文和向量索引

一次消息接入有四处可能存放数据。先按来源约束选 `SourcePolicy`，再决定每个后端以及由谁持有它的实例。

| 数据 | 默认位置 | 宿主接入点 | 读取方式 |
| --- | --- | --- | --- |
| 原始消息、对象或业务行 | inline 来源可内联 SQLite；动态来源可只留引用，或仅请求内使用 | `SourceProvider` 和 `SourceConnection` | 已观察来源用 `read_evidence`，仅本次请求使用 `read_transient` |
| 语义结构 | 进程内 SQLite | `SemanticStore` → 构造首参 `store` 或配置 `storage` | 引擎按版本、权限和来源链回读 |
| 形成后的记忆正文 | 内联在记忆版本；选用 `files` 后用键和摘要定位 | `MemoryFileStore` → `files` | `read_evidence` / 虚拟文件读取时自动取正文 |
| 用于召回的向量 | 显式启用 embedding 后才建立 | `VectorIndex` → RecallPipeline 的 `vectors`，配套 `embedding` 和向量 Retriever | 查询产生候选版本引用，引擎再回读正文 |

## 让官方预设在退出后可重新打开

`BestMemory.advanced(embedding, model, storage_root="./memory")` 和 `BestMemory.recommended(embedding, storage_root="./memory")` 会创建目录。`memory.sqlite3` 保存原话、版本和结构化关联，`bodies/` 保存派生正文，`vectors.sqlite3` 保存实际参与召回的向量分块、证据版本和原文区间。再次使用同一目录时需沿用同一向量模型和分块配置。索引按可读空间筛选，再执行精确余弦打分。默认行为仍为进程内存储。

新建的 `vectors.sqlite3` 用小端序 Float32 保存分块向量，每个分量占 4 字节。已有维度记录的历史库继续用 Float64 读写，旧 JSON 行仍可读取。可以查询 `SELECT key, value FROM index_metadata WHERE key IN ('dimension', 'precision')` 确认维度和精度。审计时通过 `chunks.ref` 和原文区间定位证据。请勿手工更改精度标记。

安装 `pip install '.[vector]'` 后，内存和 SQLite 索引会对授权范围内的向量分批计算余弦相似度，使用双精度累加。评估环境已包含 NumPy，纯 Python 安装仍能逐条计算。精确检索会遍历全部授权候选，Float32 存储可能改变极接近的分数和名次。切换精度需从来源重建独立的新索引。

通过配置装配时，可将向量绑定的 `plugin_id` 设为 `sqlite.vector`，在 `options` 中指定 `path`，召回通道继续把它作为 `index` 依赖。写入时按来源策略决定是否保存原文、派生正文或向量。

## 让来源留在原系统

继承 `SourceProvider`，定义稳定的 `provider_id`、连接配置类型、对象定位类型，按需声明片段选择器类型。实现 `async read_many(connection, refs, access)`。连接参数用于选择数据集，locator 用于定位对象，selector 表示一条直接证据中引用的片段。宿主的认证客户端在构造 provider 或创建工厂时注入。一个提供方能服务多个不同的连接。

使用标准字符坐标时，将提供方的 `selector_model` 设为 `best_memory.sources.TextSelector`。引擎在发布记忆时校验指向精确来源版本的半开区间，终点必须落在该版本正文内或正好等于正文长度。非法引用在写入记忆和索引前失败。自定义定位模型由提供方校验。

即使上层传入可读写 A、B 的 `AccessContext`，对 A 的 `search` 与 `read_many` 也只会收到 `access.narrow((a,))` 对应的只读范围。适配器从 `access.principal_id` 和 `access.tenant_id` 获取身份，按当前对象在源端复核访问和版本。引擎首次读取已登记的外部来源时，按空间和连接批量回读。开启 `recheck_access_on_use` 时，交付前再按同样的边界独立复核。每个请求引用分别返回一个结果，顺序不限。各阶段的外部回读结束后，再统一核对登记版本和撤回。拒绝、缺正文或实际版本不符的单项及其依赖不会交付。不要依赖写入范围或其他项目来定位数据。要融合 A、B，分别传入两条 `SourceQuery`，由召回插件合并。临时对象外部回读期间如果首次进入存储，核心按已登记来源重新检查，遇到版本变化或撤回会丢弃旧结果。

运行 `python examples/dynamic_source.py`，查看它如何从类定义一直走到撤权后的回读断言。[完整来源适配器与配置](../../examples/dynamic_source.py)

| 来源 | connection.config 举例 | source.locator 与版本 | 提供方的工作 |
| --- | --- | --- | --- |
| 即时消息 | 工作区标识 | message_id；消息修订号 | 按本次主体重新鉴权，回读指定消息并返回真实版本 |
| S3 版本化对象 | bucket、区域 | key；VersionId | 根据宿主授权读取对象，在结果中明确标识实际版本 |
| 平台库或业务表 | 已注册的数据集名 | 行主键；业务修订号 | 将数据集名映射到宿主允许的查询，按主键及范围回读 |
| 已获准长期保存的文本 | 内置 inline 连接 | 可传空 locator；宿主赋版本 | 写入时传 `Source.text`，由内置提供方回读 |

已允许记录引用的受限消息可设置 `persist_reference=True, persist_content=False, index_content=False, persist_derivations=False, recheck_access_on_use=True`。此时用已知引用读取，已有引用和读空间也不能代替原系统的实时授权。仅允许临时读取时，下面的完整示例可独立运行。

```python
import asyncio
from best_memory import (
    AccessContext, MemoryEngine, Source, SourceConnection, SourcePolicy, SourceRef, SpaceRef,
)
from best_memory.sources import InlineSourceProvider
from best_memory.storage import InMemorySemanticStore


async def main():
    space = SpaceRef("demo", "meeting")
    access = AccessContext("demo", "alice", frozenset({space}))
    policy = SourcePolicy(persist_reference=False, persist_content=False,
                          index_content=False, persist_derivations=False)
    connection = SourceConnection("request-input", "inline", policy=policy)
    source = Source(SourceRef(space, "request-input", "m1", "1"), {}, "alice", None,
                    "只在这次请求内使用")
    async with MemoryEngine(InMemorySemanticStore(), own_store=True,
                            providers=[InlineSourceProvider()], connections=[connection]) as engine:
        evidence = await engine.read_transient(access, source)
        assert evidence.text == source.text
        assert await engine.store.source(source.ref) is None


asyncio.run(main())
```

对需要远程复核的输入，把连接换成宿主提供方并开启 `recheck_access_on_use`。提供方逐项返回 `SourceReadResult`，成功时含正文及实际版本，撤权、删除、变更或暂不可用分别返回对应的 `ReadStatus`。来源编辑用新的 `source_version`，撤回用新版本和 `withdrawn=True`。更新、撤回和手工发布的完整程序见[接入指南](../integration.md)。

宿主已确认某条消息及相关来源不得留存时，在写入前排除相应精确版本。已经登记的来源按上述版本协议撤回；本次请求还可以用 `allowed_refs` 收窄可读版本。形成模型发现的疑似限制可交给宿主复核，形成与语义复核的一致结论也可能误读用户的遗忘请求。

提供方暂时无法读取时返回 `ReadStatus.UNAVAILABLE`，让后台形成或索引任务重试。如果该不可变版本只含元数据，返回 `ReadStatus.NO_CONTENT`。内联提供方按这一约定读取无正文的记录。处理器跳过无正文、已删除、拒绝访问或实际版本已变的依据，后续有效的变更继续消费。

## 让外部数据参与同一次召回

`recall(..., source_queries=[...])` 接受一次请求显式选定的连接。官方 RecallPipeline 把每个来源的有序命中作为一个召回通道，与本地全文、结构化或向量候选一起融合。引擎在内存中回读、审核、排序和裁剪。在线结果带有 `Evidence.request_only=True`，不会产生观察事件、记忆修订、全文条目或向量。定时处理器也不会自动查询这些连接。

默认一次请求同时搜索最多四个不同连接。同一连接内仍按输入顺序查询，融合通道也按 `source_queries` 原顺序排列。SDK 与 HTTP 共用此调度方式。若外部服务需要串行，可在原有 `recall.pipeline` 绑定的 `options` 中设 `live_connection_concurrency = 1`，或传给 `RecallPipeline(..., live_connection_concurrency=1)`。这一设置限制单次请求的搜索并发。多个请求共享的外部配额仍由提供方管理。一个搜索失败时，取消并等待其余并发搜索收尾，随后返回该错误。提供方应使用支持异步取消的客户端。

多个候选包含动态来源时，引擎在正文回读结束后批量复核版本及依赖。动态回读期间被撤回或换版的候选会在使用限制判定、补查和重排之前移除。最终交付前仍按原有规则核对实时授权、正文及版本。

```python
from best_memory import SourceQuery

evidence = await engine.recall(
    access, "上次为什么调整毛利口径，现在结果是多少？", 4000,
    source_queries=[
        SourceQuery(project_space, "lark-decisions"),
        SourceQuery(project_space, "xe-margin", {"period": "2026-11"}),
    ],
)
citations = {}
for number, item in enumerate(evidence, 1):
    # 此列表供本次回答使用；宿主控制模型接收范围、工具记录和对话归档。
    citations[number] = item
```

示例假定宿主已注入这些连接、主体及空间，且 `citations` 是请求内字典。引擎先对照本次 `read_spaces` 检查整批查询的空间。任一查询越界时，整批在进入召回插件前被拒绝。多项目入口请先在宿主完成[项目选择与授权取交集](views.md#本次请求的读取范围)。通过 `QueryableSourceProvider` 提供发现能力，按稳定键读取的适配器只需实现 `SourceProvider.read_many`。完整的 Python 构造、插件注册、两个不同留存级别的消息连接和权限撤回见 [dynamic_source.py](../../examples/dynamic_source.py)。注册器接收已经配置好授权客户端的工厂，凭据由宿主管理。

| 接入源 | 查询或回读方式 | 时间、权限与留存 |
| --- | --- | --- |
| Lark | 在 search 中用当前主体的消息搜索 API 找到消息；read_many 按消息 ID、修订号回读 | 禁止保存时将四个 persist/index 开关全部关掉，开启 recheck_access_on_use。返回给调用者的引用使用请求内随机 ID；排序期间撤权或编辑会移除对应命中 |
| XE | query_model 声明指标、期间等允许的参数，使用 Ask-BI 授权入口，按当前项目与用户行权限运行查询 | 无快照的指标结果只能代表本次计算。聚合结果可作为请求内 Source 返回，引用使用本次执行标识。可按版本回读的指标定义可另设允许保存引用的连接 |
| S3 | 已知 bucket/key 时，直接 read_transient；允许保留引用时可 observe 后按需回读。需要源侧发现时，实现有授权前缀的列举或接入已有搜索目录 | 限制 bucket、前缀和主体，版本化桶用 VersionId 固定证据。普通对象列举仅能按键发现，全文搜索需来源端提供。每个桶或数据集分别配置 |
| MySQL | query_model 声明业务过滤参数；适配器选择预注册的参数化只读查询、绑定值并限制行数。按主键回读时同时应用业务授权 | 行版本或快照用于重放。一次性聚合使用请求内引用；主键本身无法还原过去的行值 |

**提供方契约。** `search(connection, request, access, query, limit)` 在来源侧鉴权后，按相关性返回至多 limit 条 Source。引擎把发现范围限制在 request.space 和 request.connection_id 内。可直接返回获准的当次文本，或只给定位符并实现 read_many。声明 query_model 后，参数在外部调用前经过该配置模型校验；无模型时只能传空参数。适配器还需检查允许的数据集、字段、查询模板和业务取值。没有可重读版本的结果应使用每次执行独立的标识，避免把相同条件重算出的数字误作原始快照。需要复核时 read_many 必须能够核验该版本；仅支持当次计算的提供方默认返回 UNAVAILABLE。

**连接策略。** 同一提供方可注册多个 SourceConnection，每个连接自行决定引用、正文、索引、派生的留存级别。在线发现始终走临时链路。对已通过 observe 保存了引用但禁止保存正文的来源，按引用回读和索引召回也会标记 `request_only=True`，引用仍使用登记的原始版本。开启使用时复核时，核心在第一次使用和交付前核对版本、正文和授权。受限视图仍按 allowed_refs 过滤，空集合不会向来源发起查询。历史查询不能混入当次实时结果。来源无命中返回空集合，来源调用错误会使本次请求失败。

**宿主侧的边界。** 召回完成事件只携带常规证据引用。对于 persist_reference=False 的连接，引擎在返回前去掉上游对象引用，改用本次响应的临时引用。正文仍会交给所选排序、资格审核插件和调用者；这些插件处于宿主信任边界。若某连接只允许本地处理，应为它装配本地排序、审核及生成链路，并关闭会保存工具结果、提示词、查询参数或回答的日志与自动会话捕获。单靠引擎的留存配置无法约束外部 SDK、供应商或宿主插件。

### 实时来源的正文与归属

动态查询经常由当前用户发起，但消息可能是同事写的。例如，搜索接口把查询人填入 `speaker` 且没有返回发送时间，而本地已登记这条消息的原作者和时间。若只用登记版本的正文，资格审核就会把同一段话归给不同的人。

从 [9d7bf8b](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/9d7bf8b206829ef7255932c6fa77fb649d16e1cb) 起，`query_source`、`read_transient`、带 `source_queries` 的召回和[实时规则注入](views.md#多条规则如何一起交付)共用以下规则。

| 首次解析时的状态 | 证据归属及交付条件 |
| --- | --- |
| 当前版本已登记 | 使用登记版本的 `speaker` 作为原始来源的发言人和主体，使用其 `occurred_at`。若策略要求外部回读，按登记的定位符和版本取正文，仍需来源授权 |
| 尚未登记 | 提供方负责准确填写发言人和时间。外部回读或排序时出现首次登记，旧临时证据失效，即使版本号和正文相同。下一次读取按登记版本重新判断 |
| 已撤回、版本不符、回读拒绝 | 不交付该条结果，不使用搜索返回的旧正文补齐 |

动态结果继续标记 `request_only=True`。这些检查不会自动调用 `observe` 或把外部正文写入本地。在 14 服务器使用 InMemory 和磁盘 SQLite 检查了首次登记、再次注入、禁存正文和外部撤权。该验证覆盖来源一致性，问答准确率另行评估。

## 把记忆保存到磁盘

下面从默认装配替换语义库并启用独立正文目录，关闭并重开同一配置后读取先前形成的经历。将此脚本保存并运行即可，示例使用临时目录。

```python
import asyncio
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from best_memory import AccessContext, MemoryRef, Source, SourceRef, SpaceRef, assemble, default_config
from best_memory.runtime import PluginBinding


async def main():
    space = SpaceRef("demo", "reports")
    access = AccessContext("demo", "alice", frozenset({space}), frozenset({space}))
    source = Source(SourceRef(space, "inline", "r1", "1"), {}, "alice", None, "Weekly report")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        cfg = default_config()
        bindings = tuple(b for b in cfg.bindings if b.name != cfg.storage) + (
            PluginBinding("store", "sqlite.store", {"path": str(root / "memory.sqlite3")}),
            PluginBinding("body", "local.files", {"path": str(root / "body")}),
            PluginBinding("episode", "episode.review", dependencies={"store": "store"}),
            PluginBinding("review", "review.processor", dependencies={"reviewer": "episode"}),
        )
        cfg = replace(cfg, bindings=bindings, files="body", processors=("review",), eager_processors=("review",))
        async with assemble(cfg) as runtime:
            receipts = await runtime.engine.observe(access, space, [source])
            ref = next(r.ref for r in receipts if isinstance(r.ref, MemoryRef))
            record = await runtime.engine.store.record(ref)
            assert record.content is None and (root / "body" / record.file_key).is_file()
        async with assemble(cfg) as runtime:
            assert (await runtime.engine.read_evidence(access, ref)).text == source.text


asyncio.run(main())
```

`source_versions` 和 `memory_versions` 保存版本，`sources` 和 `memories` 指向当前头。`source_evidence` 保存经历与来源的关系及选择器，`memory_parents` 连接派生版本，`memory_claims` 保存断言。`search_fts` 与变更同事务更新。`changes` 和 `processor_offsets` 供处理器从已提交位置继续消费。正文目录采用 `<sha256>.md`，虚拟路径由视图单独计算。默认向量实现的数据结构以 `(ref, chunk_no)` 为键，保存字符范围及向量。自定义向量后端自行选择表或 collection。[SQLite 表定义](../../src/best_memory/storage/sqlite.py) · [向量实现](../../src/best_memory/plugins/retrieval/vectors.py)

### SQLite 与向量索引布局

**存储结构变更**　从 `7375960` 起，source_evidence 和 memory_parents 在每个记忆版本内独立保存从零开始的 ordinal。SQL 回读按 ordinal 返回直接来源及父版本，选择器跟随对应来源。第三方存储也必须保留发布顺序。ID 排序不能复原原始分组顺序。

旧库缺失顺序列时会拒绝打开。保留原库和外置正文，用新的数据库路径按原始有序记录重放允许保留的版本，再重建派生节点和索引。若只剩无序表，无法保证恢复原顺序，需要向权威来源重新取数。默认 InMemory 新实例无需迁移。

SQLite 的空间主键统一包含 tenant 和 space。来源连接参数由运行时配置持有。当前 DDL 位于 storage/sqlite.py，以下为关键持久表和索引契约。

| 表或索引 | 主键/标识与关键字段 |
| --- | --- |
| spaces | (tenant, space) |
| source_versions | (tenant, space, connection, source, version)，locator、speaker、occurred_at、recorded_at、withdrawn、content |
| sources | (tenant, space, connection, source)，指向当前 version |
| memory_versions | (tenant, space, memory, version)，layer、subject、speaker、title、有效期、正文或 file_key/digest、restrictions、withdrawn |
| memories | (tenant, space, memory)，当前 version |
| source_evidence | 精确的记忆和来源版本，ordinal 为直接来源顺序，selector 数组按顺序保存该来源的一处或多处定位参数。既有单个定位对象可直接回读 |
| memory_parents | 精确的子版本和父版本，ordinal 为父记忆顺序 |
| memory_claims | (tenant, space, memory, version, ordinal)，predicate、value、qualifiers，按空间与 predicate 建索引 |
| search_fts | tenant、space、identity、ref、text；FTS5 与版本发布同事务维护 |
| changes | seq、tenant、space、event_id、event_type、operation_id、object_ref、previous_ref、occurred_at、correlation_id、causation_id、fingerprint |
| processor_offsets | (tenant, space, consumer)，seq |
| VectorIndex（独立） | (ref, chunk_no)，start_char、end_char、embedding；索引代际由 consumer_id 标识 |

SQLite 旧表中如有固定类型 CHECK，请在新库按允许保留的版本重建，详见[升级说明](evolution.md)。未来生效记录会提前进入可用索引，交付时继续核验请求时间。禁止留存正文时，核心检查派生正文及结构字段内的完整原文，无法识别所有改写。禁止派生的来源还应关闭 persist_derivations。

外部持久向量实现可按租户空间、引用身份、版本及 chunk_no 组织集合，内存实现直接使用版本引用和 chunk_no 作为键。正文位置由 MemoryRecord.content 或 file_key/content_hash 唯一确定，虚拟文件路径由视图生成。存储后端不持有宿主的 USER、USER_PROJECT、PROJECT 业务映射。

`MemoryRecord.use_restrictions` 中可混合自然语言字符串与 `SourceTimeWindow`。SQLite 将二者分别保存为 `restrictions` JSON 数组中的字符串与对象，按同一索引查找。第三方语义库须无损还原规则类型、连接和带时区的时间端点，并让 `restriction_refs` 覆盖两类限制。旧字符串记录可按已有格式读取。规则的版本、有效期及来源链随所属记忆版本核验。[范围与发布示例](retrieval.md#宿主声明可执行的来源时间范围)

## 自建后端需要实现什么

| 继承 | 必须提供的行为 | 实例和配置怎么接 |
| --- | --- | --- |
| `SemanticStore` | `source/record` 读取精确版本，`current` 查当前头，`resolve_active/candidates/search_claims` 限定本次 ReadScope。新增必需方法 `restriction_refs(access)`，只查该范围内有使用限制的当前未撤回记忆版本。SQLite 和 InMemory 用部分索引与版本头关联查询，核心继续复核有效期和来源依赖。`observe/publish/receipt` 处理幂等写入，`changes/changes_before/offset/advance/publish_batch` 保证修订与消费偏移一致，`close` 释放连接 | 注册 storage 工厂，配置 `storage="catalog"`；依赖存储的处理器和检索器也指向 catalog。新后端若只实现 ABC，可配 `LexicalRetriever(store)` 或自有 Retriever；`sqlite.fts` 额外依赖 SQLite 的 `search_text` |
| `MemoryFileStore` | `put_immutable(content)` 返回对象键和摘要；`read(key, digest)` 校验并恢复同一正文。正文先写、SQL 后提交，设计对象键时要支持同一内容重试 | 直接传 `files=对象`，或注册 files 工厂并设置 `EngineConfig.files`。宿主对象存储客户端由工厂注入，参考[本地不可变正文实现](../../src/best_memory/storage/files.py) |
| `VectorIndex` | `upsert(chunk)` 按版本及块号覆盖，`remove(ref)` 清理指定版本的全部块，`search(access, embedding, limit, *, allowed=None)` 在可读空间内按完整版本引用先筛选再取 Top-K；`consumer_id` 对应可恢复的索引代际 | 将同一 index 和 embedding 实例传给 RecallPipeline 索引端与 `VectorRetriever(index, embedding)` 查询端。模型、分块或索引代际变化时为重建分配相应消费标识。[向量与召回示例](retrieval.md) |

接入自有表或对象存储时，先决定它承担“原始数据源”还是“派生记忆正文”职责。例如 S3 保存录音转写原件时实现 SourceProvider；用于保存引擎生成的正文时实现 MemoryFileStore。两处的权限、版本标识和写入方向不同。

### 为异步来源写入声明前一版本

异步写入方可向 `MemoryEngine.observe` 传入 `expected_previous_versions`，映射的键是本批将要提交的精确 `SourceRef`，值是宿主观察到的当前来源版本。用 `None` 要求首次登记。来源版本是供应方标识，按精确字符串比较。

```python
receipts = await runtime.engine.observe(
    access,
    space,
    [updated_source],
    expected_previous_versions={updated_source.ref: previous_version},
    wait_for=WaitFor.ACCEPTED,
)
```

已撤回的来源仅在写入方明确指定当前撤回版本时接受重新登记。来源正在使用时，可省略该条件并沿用普通修订。更新成功之后重复提交同一版本和正文可获取原回执，来源当前指针保持原位。收到冲突时，宿主应重新读取自己的来源状态，再决定是否提交新版本。一批来源逐项提交，失败项不会产生新版本、索引或变更事件。

自定义 `SemanticStore.observe` 接收可选的 `condition: SourceWriteCondition | None`。在同一事务内先核验幂等回执，再比较当前版本和撤回状态，最后提交正文、版本头与变更事件。条件冲突使用 `VersionConflict`。SQLite 与 InMemory 不需要变更表结构。[HTTP 请求字段](server.md#观察写入与处理阶段)

### 自定义存储迁移

当前来源回读使用 `SemanticStore.source(ref, current_only=True)`。第三方后端需接受这个关键字，在同一个读取快照内查出精确版本、确认其仍为当前头并排除已撤回的版本。无匹配返回 `None`。省略参数时仍读取指定版本记录，历史交付由 `resolve_active(access, refs, historical=True)` 复核。SQLite 和 InMemory 在打开库时自动创建需要的索引。权限在引擎入口校验，对需实时授权的外部来源仍执行调用前后复核。

撤回关闭该对象此前的历史交付。后续登记同一来源的新版本，或者重新发布同一记忆，只能恢复撤回之后的版本。引擎会将同样的边界应用于派生证据的整条父链。自定义后端的 `resolve_active` 应在同一快照内核对最近的撤回事件；来源版本是提供方的不透明标识，应按提交事件的顺序比较。该规则应用于证据交付，物理删除仍由存储的留存策略负责。

双向事实查询使用 `ClaimQuery.text_value`。当值非 `None` 时，`SemanticStore.search_claims` 仅接受与其完全相同的 JSON 字符串，该条件和空间、主体、谓词、限定字段一同在截断前应用。SQLite 使用既有值列和新索引，打开现有库时自动创建索引。第三方后端需在其结构化查询中实现字符串等值匹配。见[双向事实查询](evolution.md#沿结构化关系查完整证据链)。

指定 `ClaimQuery.subject` 时，内置 SQLite 与 InMemory 从该空间内的主体版本索引读取，再校验当前头、谓词、值和限定字段。仅指定谓词或精确值的查询由断言索引驱动。SQLite 在打开库时创建缺失的主体索引，既有记忆保留原版本和出处。

词法检索通过 `SemanticStore.candidates(access, allowed_refs=...)` 限定本轮统计语料。第三方后端需要接受这个可选关键字参数。省略时枚举原可读范围，显式空集合返回空结果，非空集合只查本次授权范围内的当前未撤回精确版本。它保留该后端无白名单枚举时的相对顺序，以保持同分结果的顺序。SQLite 与 InMemory 从指定版本直接关联当前头，使用现有主键。

常规来源正文 BM25 可通过可选的 `SemanticStore.indexed_source_terms(access, refs)` 批量读取已观察的精确来源版本分词，有无引用白名单均适用。实现应仅返回请求且获准的引用，按 `best_memory.text.terms` 分词，用单空格连接。SQLite 复用写入时同事务更新的全文表，一次读取请求版本。缺少分词的版本沿同一存储读取正文；需要发言人、附加词法特征或原文窗口时使用现有正文路径。

会话窗口通过 `SemanticStore.sources_at_positions(access, ranges)` 获取当前来源引用和定位字段，应用场景见[逐条写入的事件重算](formation.md#逐条写入时重新形成受影响的窗口)。`SourcePositionRange` 指定空间、连接、会话和左闭右开的整数序号区间。字符串与整数会话 ID 分开匹配，布尔定位不计作整数序号。SQLite 与 InMemory 依靠会话位置索引和当前版本头过滤，不读取正文。自定义后端可沿用基类实现，也可用本地索引覆盖这一步；派生前仍由引擎核验具体来源版本及留存策略。

**2026-12-15 变更**　[7ac3d62](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/7ac3d628968a93d9df78a86e67c09e4b01c5450d) 新增必需的 `SemanticStore.changes_before(space, before, limit)`。按租户和空间过滤后，返回 `seq < before` 的最近 `limit` 条 `ChangeEvent`，按序号降序，不修改消费游标。序号可能跨空间交错，不能用序号相减代替条数限制。SQLite 与 InMemory 复用原有空间序号索引，无需迁移。历史事件的引用仍由引擎在当前范围内复核。

**2026-12-15 变更**　从 [e10b7fe](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/e10b7fea33abffdb418a284ffd9b25358d93884a) 起，第三方 `SemanticStore` 需要实现 `source_locators`。内置 SQLite 和 InMemory 已支持，不改变表结构。调用方在传入引用前处理 `allowed_refs`。后端只查请求空间内的精确版本，不能枚举完整目录或通过读取正文来拼装定位信息。

```python
from collections.abc import Mapping, Sequence
from best_memory.models import JSON, ReadScope, SourceRef

# 放入自定义 SemanticStore 实现。定位、撤回和头指针应来自同一读取快照。
async def source_locators(
    self, access: ReadScope, refs: Sequence[SourceRef], *, current_only: bool = False,
) -> Mapping[SourceRef, Mapping[str, JSON]]:
    return {ref: self.locators[ref] for ref in refs
            if access.permits(ref) and ref in self.locators and ref not in self.withdrawn
            and (not current_only or self.heads.get((ref.space, ref.connection_id, ref.source_id)) == ref)}
```

从 [6e03fa0](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/6e03fa0a7ac83b811abcd5da2e9bfe2e4f737568) 起，第三方实现需要接受关键字参数 `current_only`。默认按精确版本查询，可返回未撤回的历史定位。`source.adjacent` 使用 `True`，此时还需比对版本头，示例的 `self.heads` 存储当前 `SourceRef`。原版本已换版时跳过，不把新版本替换进结果。

示例的 `self.withdrawn` 只记录被标记撤回的精确引用。缺失、已撤回或不可读的版本不返回键，合法的空定位信息返回 `{}`。返回定位信息不代表可以交付正文。当前头、授权、历史模式、使用限制和最终撤回仍由核心的回读与 `resolve_active` 处理。未登记的动态来源不为此落库。定位字段本身也要遵守来源的保留策略。

[成对组装和请求扩展](retrieval.md#一起交付请求与响应)使用这个方法。内置后端按租户、空间、连接、来源 ID 和版本构造参数化查询，每批至多 160 个精确引用。14 上测试 640 条每条 4 KiB 的合成来源，逐条读取与批量定位各交替 20 轮，查询数为 640 与 4，中位耗时为 15.98 与 6.63 毫秒。另用 SQLite 授权回调禁读正文列，混合两个空间、重复、撤回和不存在的版本，仅返回 641 个合法定位。以上仅计存储操作。

> **2026-12-14 变更**　[caef01c](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/caef01c3b045aace3fd309f2a3d65aa859bae4a6) 为 `SemanticStore.resolve_active` 增加关键字参数 `unregistered`。第三方后端需要同步更新签名和快照查询。SQLite 和 InMemory 已实现。

实现 `resolve_active(self, access, refs, *, historical=False, unregistered=frozenset())` 时，先过滤不可读空间，再在同一事务快照内按下面两类条件检查。只返回 `refs` 中通过检查的原引用，不能用最新版本替换它。参考 [SQLite 实现](../../src/best_memory/storage/sqlite.py) 和[跨来源撤回测试](../../tests/test_engine.py)。

- `unregistered` 由核心填充，包含外部回读时尚未在本地登记的临时 `SourceRef`。按租户、空间、连接、来源 ID 检查版本头，仅在版本头仍不存在时返回该引用。首次登记、换版和撤回都会使此前的临时结果失效。无需为了检查而写入临时引用、正文或索引。
- 其余引用遵循下表。已在本地登记的实时来源也必须走这条路径。即使两个来源都标记了 `request_only`，它们的本地登记状态仍可能不同。

| 精确版本 | 当前头 | 默认 | historical=True |
| --- | --- | --- | --- |
| v1 可读 | v1 可读 | 返回 v1 | 返回 v1 |
| v1 可读 | v2 可读 | 跳过 | 返回 v1 |
| v1 可读 | v2 撤回或头缺失 | 跳过 | 跳过 |
| 缺失、已撤回或空间不可读 | 任意 | 跳过 | 跳过 |

核心先核验候选，再在交付前对持久记忆、父记忆和原始来源一起复核。历史模式允许检索器提供旧版本，不要求当前索引保留旧版。宿主已有版本引用时可直接调用 `await engine.read_evidence(scope, ref, historical=True)`。有效时间另由 `at` 指定。外部服务的权限复核与存储事务之间没有分布式快照，适配器需验证实际版本与访问权限。

### 共同祖先的版本复核

多条经历、知识或技能可以引用同一父版本，也可以直接引用原始来源。交付前，`RecallSession` 从当前候选反向查找依赖，按完整的版本引用去重，记录每个父版本和来源版本被哪些记忆直接引用。外部回读全部结束后，核心在一次 `resolve_active` 中检查临时来源、持久来源和父记忆，把失效从来源或父节点向所有依赖项传播，保留无关结果。这个步骤只使用请求内已解析的记录，不扫描整个空间，也不要求启用目录视图。

例如 A、B 都依赖 P，C 又同时依赖 A、B。排序期间撤回 P 后，即使底层原文仍可读，A、B 和 C 都不能交付。其他独立来源仍可交付。存储插件只需按上表返回每个有效引用，传递失效由核心处理。可运行回归用例见 [test_shared_parent_withdrawal_preserves_independent_evidence](../../tests/test_evolution.py)。

**性能复测**。在 14 的同一 Python 环境使用默认 InMemory。发布一个来源和 22 个版本号均为 1 的独立记忆，首节点直接引用该来源，后续节点各引用前两个已存在的节点。用 `engine.read_evidence` 直读最后一个版本。按旧、新、新、旧的顺序各建一次实例，每次预热一次后连续读十次。旧版 `e8346ca` 两组中位数为 98.17 和 89.92 毫秒，新版 `da23efb` 为 4.26 和 3.63 毫秒。该测量反映共享依赖密集时的回读成本，未涉及模型推理或问答正确率。

## 从零实现一个正文插件

下面把宿主提供的键值容器包装成 MemoryFileStore。prefix 是插件配置，容器是宿主已构造的依赖。示例演示同一正文重复写入得到同一键，并通过引擎正常回读派生经历。换成对象服务时，应由客户端保证按键写入的不可变语义，并在 read 中核对实际读取内容的摘要。

```python
import asyncio
from dataclasses import dataclass, replace
from hashlib import sha256

from best_memory import AccessContext, MemoryRef, Source, SourceRef, SpaceRef, assemble, builtin_registry, default_config
from best_memory.ports import MemoryFileStore
from best_memory.runtime import PluginBinding, PluginSpec


@dataclass(frozen=True)
class BlobOptions:
    """宿主为这批记忆正文分配的对象键前缀。"""

    prefix: str


class BlobBodies(MemoryFileStore):
    """用内容摘要生成对象键，发布后按摘要验证原文。"""

    def __init__(self, blobs, prefix):
        self.blobs = blobs
        self.prefix = prefix

    async def put_immutable(self, content):
        data = content.encode("utf-8")
        digest = sha256(data).hexdigest()
        key = f"{self.prefix}/{digest}"
        if self.blobs.setdefault(key, data) != data:
            raise ValueError("Immutable body differs")
        return key, digest

    async def read(self, key, digest):
        if key != f"{self.prefix}/{digest}":
            raise ValueError("Invalid body key")
        data = self.blobs[key]
        if sha256(data).hexdigest() != digest:
            raise ValueError("Body digest mismatch")
        return data.decode("utf-8")


async def main():
    blobs = {}
    registry = builtin_registry()
    registry.register(PluginSpec("app.blobs", 1, "files", BlobOptions),
                      lambda opts: BlobBodies(blobs, opts.prefix))
    cfg = default_config()
    cfg = replace(cfg, bindings=cfg.bindings + (
        PluginBinding("bodies", "app.blobs", {"prefix": "reports"}),
        PluginBinding("episode", "episode.review", dependencies={"store": "store"}),
        PluginBinding("review", "review.processor", dependencies={"reviewer": "episode"}),
    ), files="bodies", processors=("review",), eager_processors=("review",))
    space = SpaceRef("demo", "reports")
    access = AccessContext("demo", "alice", frozenset({space}), frozenset({space}))
    async with assemble(cfg, registry) as runtime:
        source = Source(SourceRef(space, "inline", "one", "1"), {}, "alice", None, "Use PDF.")
        receipts = await runtime.engine.observe(access, space, [source])
        ref = next(r.ref for r in receipts if isinstance(r.ref, MemoryRef))
        record = await runtime.engine.store.record(ref)
        assert await runtime.engine.files.put_immutable(source.text) == (record.file_key, record.content_hash)
        assert len(blobs) == 1 and (await runtime.engine.read_evidence(access, ref)).text == source.text


asyncio.run(main())
```
