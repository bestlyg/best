# 为用户拼接可浏览、可搜索的目录

视图由 `best_memory.plugins.views` 独立提供。核心不解析路径或项目身份。通过 ViewService 或 open_view 创建一次授权范围内的 MemoryView，列目录、读文件、搜索时均使用同一 ReadScope。目录条目通过核心 visible_refs 复核，打开版本文件时调用 read_evidence，召回使用 allowed_refs 限定可见范围。没有可用挂载时列表和搜索均返回空集合。

| 子模块 | 接入点与职责 |
| --- | --- |
| `views.contracts` | 数据类、`DirectoryProvider`、融合、重名和索引渲染契约 |
| `views.planning` | 宿主继承 `ViewStrategy` 计算挂载，固定布局可使用 `StaticViewStrategy` |
| `views.service` | 构造 `ViewService`，或通过 `open_view` 传入策略、提供方和可选组件 |
| `views.view`、`views.browse` | `MemoryView` 提供读、列与搜索接口，浏览组件校验挂载树、目录项和版本范围 |
| `views.sql_directory`、`views.local_directory` | 将语义库存储和真实目录投影成供视图挂载的目录 |
| `views.merge`、`views.index` | 递归融合、文件重名处理和动态 `index.md` 的默认实现 |
| `views.registry` | 具名配置与视图组件注册 |

```mermaid
flowchart LR
    A[宿主请求与授权] --> B[ViewStrategy]
    B --> C[ViewPlan / Mount]
    C --> D[DirectoryProvider]
    D --> E[DirectoryMergeStrategy]
    E --> F[NameConflictStrategy]
    E --> G[IndexRenderer]
    E --> H[MemoryView]
    H --> I[核心 visible_refs / read_evidence / recall]
```

## 多个目录合并

```python
from pathlib import Path
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import StaticViewStrategy
from best_memory.plugins.views.service import open_view
from best_memory.plugins.views.local_directory import LocalDirectoryProvider

provider = LocalDirectoryProvider({space_a: Path("/data/a"), space_b: Path("/data/b")})
strategy = StaticViewStrategy(ViewPlan((
    Mount("/reports", (DirectoryRef(provider.provider_id, space_a),
                       DirectoryRef(provider.provider_id, space_b))),
)))
view = await open_view(engine, access, None, strategy, [provider])
entries = await view.list("/reports")
index = await view.read("/reports/index.md")
matches = await view.find("report", "/reports")
```

同名目录递归合并，重名文件使用可稳定回读的来源限定名称，index.md 根据当次实际目录动态生成。真实目录提供方限制空间根、拒绝符号链接和越界访问。

## 按任务检索和定向写入

业务插件确定哪些空间属于当前用户和项目。下面把三个空间的经历合成一个目录。查找时读授权交集，记录时只允许写入用户在该项目中的私有空间。

```python
from best_memory import BestMemory, Source, SourceRef
from best_memory.plugins.injection import ContextRequest
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import StaticViewStrategy

async def use_workspace(model, embedding, access, personal, private, shared):
    roots = tuple(DirectoryRef("sql-memory", s, "episode") for s in (personal, private, shared))
    workspace = StaticViewStrategy(ViewPlan((
        Mount("/notes", roots, tasks=("analysis",), write_space=private),
    )))
    async with BestMemory(preset="qwen38-27b", model=model, embedding=embedding,
                          views={"workspace": workspace}) as memory:
        request = ContextRequest("request-1", "季度口径", task="analysis")
        view = await memory.open_view("workspace", access, request)
        target = view.write_target("/notes")
        note = Source(SourceRef(target, "inline", "note-1", "1"), {}, "user", None, "季度口径采用自然季度")
        await view.observe("/notes", [note])
        await memory.engine.run_processor(access, target, "episodes")
        return await view.search(request.query, 2000)
```

- 直接注入 `ViewStrategy` 自动使用当前语义库。外部目录、自定义融合器和索引可注入完整 `ViewService`。
- 显式检索路径优先，其次是 `ContextRequest.task` 命中的目录，未命中时从根目录查找。匹配到不可用目录不会扩大范围。任务名由业务定义，不能传递基准身份。按召回命中触发的上下文注入沿用该目录策略。
- `Mount(recall=...)` 可以注入无独立索引消费者的 `RecallStrategy`，在策略里使用检索和重排插件。当前目录优先于父目录。结果均由核心核对精确版本、来源、限制和预算。
- `write_space` 必须属于当前挂载的语义空间，还要有读写授权。写入只认显式路径，不能继承父目录写权限。只读访问、指定精确版本白名单和混合目标批次均不可写。目录接收原始来源，后续是否出现文件取决于处理器是否生成相应层的有效记忆。
- 内置并集的独立 SQL 挂载可直接查询当前记忆头，按层筛选后再核验来源。嵌套挂载、外部目录和自定义融合策略仍按真实目录遍历。

默认 `markdown.index` 无模型调用。要动态总结目录，可将 `view.service` 的 `renderer` 指向 `{"plugin_id": "summary.index", "dependencies": {"model": "model"}}` 对应的绑定。该渲染器只传递已获准的当前记忆标题，默认最多 2048 个标题字符、200 个摘要字符。没有合格标题、来源不允许入模或模型暂不可用时只显示链接。生成期间版本改变会拒绝交付。不会持久化动态摘要。

## 目录与索引的版本复核

目录挂载在同一路径时，先收齐目录项并检查空间和版本白名单，再批量核对目标、父记忆和原始来源。后一个文件回读期间，前一个文件如果被撤回，它的名称和说明不会传给重名处理器或索引渲染器。另一个有效的同名文件可以保留原名。

自定义目录或工具也可以直接请求精确版本的可见集合。调用只检查传入的版本，返回 `frozenset`，不持久化结果，无需安装视图插件。

```python
visible = await engine.visible_refs(
    scope, [source_ref, memory_ref], query="report", allowed_refs=approved,
)
if memory_ref in visible:
    evidence = await engine.read_evidence(scope, memory_ref, query="report", allowed_refs=approved)
```

这里的 `approved` 是宿主给出的精确版本集合。空集合不访问来源。取回的引用只描述本次检查的结果，后续读取仍可能返回 `None`。使用限制策略应能处理一批候选。多次核对可能再次回读外部来源或调用判定插件，宿主应考虑对应开销。

- `find` 和 `references` 在递归结束后再跨目录复核。若遍历期间有版本失效，`find` 的实际数量可能低于 `limit`。
- `read("/index.md")` 在异步渲染结束后再检查页面所依据的版本。渲染中有文件失效时抛出 `PermissionError`，调用方可重新列目录。没有绑定版本的外部路径文件由目录提供方控制。外部服务与核心存储之间没有分布式快照。

## 本次请求的读取范围

宿主先校验身份、租户和项目上下文，再用服务端授权与本次业务选择取交集。每个请求只传这一份 `ReadScope` 给引擎、检索器、来源和规则插件。写入时单独传入带有写权限的 `AccessContext`。插件只依赖读取字段，`narrow` 返回只读快照，不转交写权限。核心不会从问题文本推断当前项目，也无法识别宿主误传的完整授权上下文。

```mermaid
flowchart LR
    G[可信授权] --> X[宿主求交集]
    P[已校验的项目选择] --> X
    X --> S[ReadScope.read_spaces]
    S --> R[召回和按引用直读]
    S --> Q[临时数据和动态连接]
    S --> I[按规则注入]
    S --> V[可选目录插件]
    V --> F[挂载融合和动态 index.md]
    V --> N[目录引用集合]
    N -->|进一步收窄| R
```

### 插件接收的只读范围

从 `b3ea72c` 开始，即使读取入口拿到 `AccessContext`，`RecallSession.request.access` 和 `ViewStrategy.resolve` 收到的都是 `ReadScope`。例如读取只包含 A、写入包含 A 和 B，检索器也只能看到 A。写入任务仍由宿主显式提供写上下文。

| 接口 | 收到的范围 | 宿主或插件负责的工作 |
| --- | --- | --- |
| `Retriever.search_scoped`、`EvidenceExpander.expand` | 本次有效读取空间 | 传递 `allowed_refs`，不自行追加空间 |
| `ViewStrategy.resolve` | 本次有效读取空间 | 选择挂载和融合路径 |
| `DirectoryProvider.list_entries`、`read_file` | 所列目录或所读文件的单个空间 | 只访问对应根目录，校验外部对象及版本 |
| `QueryableSourceProvider.search`、`SourceProvider.read_many` | 当前来源的单个空间 | 对外部数据按实际身份鉴权 |

第三方目录插件若原来靠遍历 `access.read_spaces` 实现跨项目融合，需要把组合逻辑移到视图策略。让策略分别挂载 A、B 两个 `DirectoryRef`，指向同一虚拟路径。目录插件会分别收到两次调用，视图合并结果并处理同名文件。核心继续在请求的有效范围内核验记忆引用和使用限制。插件运行在宿主进程内，只应加载受信任的实现。

### 不启用目录的 Python 用法

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def example():
    a, b = SpaceRef("org", "A"), SpaceRef("org", "B")
    both = frozenset({a, b})
    grants = AccessContext("org", "alice", both, both)
    rows = [Source(SourceRef(s, "inline", "memo", "1"), {}, "alice", None, "report " + s.space_id)
            for s in (a, b)]
    async with BestMemory(environ={}) as runtime:
        engine = runtime.engine
        for row in rows:
            await engine.observe(grants, row.ref.space, [row])

        scope = grants.narrow([a])
        assert await engine.read_evidence(scope, rows[1].ref) is None
        assert await engine.read_transient(scope, rows[1]) is None
        assert [h.ref for h in await engine.recall(scope, "report", 100)] == [rows[0].ref]
        assert await engine.recall(scope, "report", 100, allowed_refs=frozenset()) == ()
        assert await engine.recall(grants.narrow([]), "report", 100) == ()
        hits = await engine.recall(grants.narrow([a, b]), "report", 100)
        assert {h.ref.space for h in hits} == both

asyncio.run(example())
```

- `read_evidence` 和 `read_transient` 对范围外的引用返回 `None`。历史读取同样适用。两种点查独立运行证据校验，无需启用召回插件。使用限制判断完成后，交付前还会复核撤回和依赖状态。配置 `recheck_access_on_use=True` 的外部来源可能被多次回读，提供方应支持同一版本的重复读取。见[自定义存储迁移](storage-sources.md#自定义存储迁移)。存储对象的 `record` 和 `source` 是底层接口，业务不能绕过引擎直接访问。
- `engine.query_source(scope, query, SourceQuery(b, "lark"))` 和带相同 `source_queries` 的普通召回在 A 项目请求中拒绝访问 B，抛出 `PermissionError`。即使把 A 放在前面，传入 `source_queries=(SourceQuery(a, "xe"), SourceQuery(b, "lark"))` 也会在进入召回插件前拒绝整批，两个连接都不会收到查询。空读取范围或显式空引用集不调用外部来源，返回空序列。提供方仍需按实际身份校验对象和版本。见[动态来源](../../examples/dynamic_source.py)。
- `allowed_refs=None` 没有额外的版本限制。非空集合只能收窄，使用带版本的完整引用。可读空间内的使用限制仍需执行。未打开目录时无需枚举所有可见文件。全文检索、向量检索与按引用直读也不需要先调用 `store.candidates`。显式选择扫描型检索器时，检索器自身可以遍历候选。

## Ask-BI 三种空间

[可运行的宿主示例](../../examples/host_view.py)里，`WorkspaceAccess` 继承 `best_memory.ports.AccessResolver`。可信入口把已校验的项目 ID 转成空间，构造 `WorkspaceRequest`。项目入口缺少项目时拒绝，个人入口单独选取个人空间。授权和空间映射不能来自客户端提交的列表。

| 业务选择 | 先选取的空间，再与授权取交集 |
| --- | --- |
| A | USER、USER_PROJECT(A)、PROJECT(A) |
| A+B | USER、USER_PROJECT(A)、PROJECT(A)、USER_PROJECT(B)、PROJECT(B) |
| 无交集 | 空范围 |

```python
# 使用示例里的 WorkspaceAccess、WorkspaceStrategy 和已初始化的 runtime
scope = await runtime.resolve_access(request)
hits = await runtime.engine.recall(scope, "report", 4000)
view = await runtime.open_view("workspace", scope, request)
page = await view.read("/reports/index.md")
```

示例中通过 `registry.add("host.access", "access", EmptyConfig, lambda cfg: WorkspaceAccess())` 注册工厂，用 `PluginBinding("scope", "host.access")` 和 `access="scope"` 指向该实例。也可在已有可信入口直接调用 `grants.narrow(selected)`。两条路径任选其一。目录策略只读取 `scope.read_spaces`，可再筛选层级和路径。目录搜索只接受对应子树的引用。空目录不会让搜索扩大到整个请求范围。

绑定 `view.service` 依赖 strategy、providers（有序列表），可选 merge、conflicts、renderer。顶层 `views={"workspace": "service"}` 将目录名映射到服务绑定。目录实例与本次范围绑定，不能跨请求复用。

### 指定具名视图允许的精确版本

宿主已选定一批版本时，把同一份 `allowed_refs` 交给目录和上下文入口。下面沿用 [host_view.py](../../examples/host_view.py) 的 workspace 配置。示例中 `episodes` 是宿主从写入回执收集的经历引用。实际可直接传工作流已审批的版本，不需要预先遍历目录。普通召回去重后可能只返回原始来源，不能把 `SourceRef` 当作派生经历的 `MemoryRef`。

```python
from best_memory.plugins.injection import ContextRequest

approved = frozenset(ref for ref in episodes if ref.space == a.shared)
view = await runtime.open_view("workspace", scope, request, allowed_refs=approved)
visible = await view.references("/reports")
assert visible == approved
assert all(hit.ref in approved for hit in await view.search("report", 4000, "/reports"))
empty = await runtime.open_view("workspace", scope, request, allowed_refs=frozenset())
assert await empty.list() == ()

# 策略需能接收 ContextRequest。示例的 workspace 只挂载目录，没有注入规则。
context = await runtime.resolve_context(
    "workspace", scope, ContextRequest("req-1", "report"), budget=4000, allowed_refs=approved,
)
assert not context.items
```

- `None` 表示只按本次有效空间、挂载和来源策略读取。传集合时先与 `read_spaces` 取交集，再按完整版本匹配。目录在回读正文、处理重名和渲染 index.md 之前排除未选文件。无版本引用的普通路径文件无法匹配，使用该限制时也会隐藏。目录名由提供方产生，引用筛选不替代宿主对可挂载目录的选择。
- 更新后的同名记忆不会自动替换已选版本。旧版本失效后，当前视图不再交付它。需要新版本时由宿主重新选择。撤回、使用限制和依赖校验始终生效。
- 动态规则无需挂载目录，但也受同一集合限制。要允许实时来源，需要传入匹配的真实 `SourceRef`。禁止保存引用的连接不会向宿主返回可跨请求复用的引用。显式空集合跳过目录提供方和实时查询，缺失的必需规则仍会出现在 `missing`。宿主配置的固定文字没有证据引用，由宿主决定是否注入。
- 已经打开视图时，可直接调用 `best_memory.plugins.injection.resolve_context(view, request, budget)`，它使用视图创建时绑定的范围。无需目录时，用下节的 `resolve_injections`。

## 自定义组件

| 抽象 | 责任 | 官方实现 |
| --- | --- | --- |
| ViewStrategy | resolve(request, access) 返回 ViewPlan | StaticViewStrategy 或业务定制 |
| DirectoryProvider | list_entries(directory, access)、read_file(file, access) | sql.directory、local.directory |
| DirectoryMergeStrategy | 合并实际条目与挂载路径 | recursive.union |
| NameConflictStrategy | 分配稳定的重名别名 | source.qualified |
| IndexRenderer | render(path, entries) 动态生成索引内容 | markdown.index、summary.index |

第三方按 [插件注册方法](assembly.md) 绑定组件。ViewService 将这些依赖装配为可命名的视图服务。MemoryView 提供 list/read/find/references/search/observe。search 的 allowed_refs 用当前目录引用计算。

## 动态与长期注入

不挂目录时直接使用注入插件。以下代码假设 `scope` 由上面的可信入口产生，`a` 属于当前项目，`lark` 为宿主已接入的动态连接。

```python
from best_memory import SourceQuery
from best_memory.plugins.injection import ContextRequest, CurrentMemory, InjectionRule, resolve_injections

rules = (
    InjectionRule("procedure", CurrentMemory(a, "close"), required=True),
    InjectionRule("live", SourceQuery(a, "lark")),
)
result = await resolve_injections(runtime.engine, scope, ContextRequest("req-1", "月报"), rules, 4000)
```

`resolve_injections` 直接回读规则选定的记忆或来源。`on_recall_hit=True` 匹配最终返回的精确记忆版本。如果召回去重后只保留同文的原始来源，这条规则不会触发。需要始终尝试读取某项技能时使用默认的 `on_recall_hit=False`。可选 `allowed_refs` 同时限制记忆、命中触发与来源证据。范围外目标不读取，缺失的必需项由宿主处理。宿主提供的固定文案没有空间引用，应在入口筛选。使用目录时，宿主的 ViewStrategy.resolve 为当前主体、项目和租户返回 ViewPlan(mounts, rules)。每次调用 resolve_context 都重新执行策略，规则和目标分开配置。长期规则可由宿主保存在 TOML、应用数据库或部署配置；会话规则由宿主会话状态提供，请求覆盖仅随本次请求提供。引擎无需另存规则或业务 ACL。[完整可运行示例](../../examples/context_injection.py)

```python
from best_memory import SourceQuery
from best_memory.plugins.injection import ContextRequest, CurrentMemory, InjectionRule, Lifetime
from best_memory.plugins.views.contracts import ViewPlan

# 在宿主 ViewStrategy.resolve(request, access) 内构造；mounts 已包含项目技能目录。
rules = (
    InjectionRule("unit", "万元", task="report"),
    InjectionRule("unit", "元", Lifetime.REQUEST, owner="r7", task="report"),
    InjectionRule("language", "英文", Lifetime.SESSION, owner="session-a"),
    InjectionRule("checklist", CurrentMemory(project_space, "month-close"),
                  task="month_close", required=True),
    InjectionRule("incident", CurrentMemory(project_space, "prior-incident"), on_recall_hit=True),
    InjectionRule("margin", SourceQuery(project_space, "xe-margin", {"period": period}),
                  task="month_close", required=True),
)
plan = ViewPlan(mounts, rules)
# 在应用的模型调用入口，runtime 是已打开的 BestMemory。
request = ContextRequest("r7", "生成月结报告", session_id="session-a", task="month_close")
context = await runtime.resolve_context("workspace", access, request, budget=4000)
if any(m.required for m in context.missing):
    raise RuntimeError("Required context is unavailable")
texts = [item.text for item in context.items]
```

| 配置 | 行为 |
| --- | --- |
| lifetime、owner | PERSISTENT 跨请求生效；SESSION 和 REQUEST 分别与 ContextRequest 的 session_id、request_id 精确匹配。宿主先按身份和项目筛选规则 |
| task、on_recall_hit | 默认始终触发。task 与任务名匹配；on_recall_hit 只对 CurrentMemory 生效，要求在本次范围及可选目录的召回结果中命中；两者可以组合 |
| starts_at、ends_at | 带时区的时间窗，含起点、不含终点。规则持续多久与目标内容能否留存独立 |
| key、required | 请求覆盖会话，会话覆盖长期。同键的最高生效层有多个候选时，由宿主策略消解。必带规则先分配预算，同优先级按策略顺序。选中的规则失效时报告缺失，不使用旧值 |
| target | 字符串用于宿主固定文案。CurrentMemory 只回读当前有效版本，使用目录时还必须可见。SourceRef 回读指定的有效来源版本。SourceQuery 独立查询规则选定的实时连接，至多取 8 条 |
| source_spans | 适用于 SourceRef。空元组交付全文，指定一个或多个 TextSpan 则按原文字符位置交付。整条规则共用一次预算分配 |

例如，工具返回已登记为来源，宿主确认其中一段是本次操作的执行回执。规则可只保留来源版本和字符坐标，由插件在注入时读取。

```python
from best_memory import TextSpan
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime, resolve_injections

rule = InjectionRule(
    "export-receipt", tool_result.ref, Lifetime.SESSION, owner="session-a",
    source_spans=(TextSpan(28, 71),),
)
context = await resolve_injections(
    runtime.engine, scope, ContextRequest("r8", "继续处理", session_id="session-a"), (rule,), budget=4000,
)
```

精确来源规则支持从 SDK 或宿主视图策略配置，直接按请求读取空间和可选 `allowed_refs` 回读。使用限制在完整正文上核验，字符裁剪随后执行。任一区间超出原文、来源被撤回或版本已经替换时，规则返回 `unavailable`。区间使用 Python 的字符位置，返回的 `ContextItem.evidence.spans` 保留交付区间。

### 工具返回只在下一次模型调用生效

宿主可以将执行中的状态作为动态来源，在每次准备调用模型时由现有注入插件读取。`execution-state` 连接的提供方按宿主授予的 `ReadScope`、任务 ID 和工具序号返回当时已经确认的结果。查询模型声明 `run_id` 和 `through_step`，提供方按可信宿主的会话记录检查归属和序号。

```python
from best_memory import SourceQuery
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime, resolve_injections

query = SourceQuery(project_space, "execution-state", {"run_id": run_id, "through_step": last_tool_step})
rule = InjectionRule("run-state", query, Lifetime.REQUEST, owner=request_id)
request = ContextRequest(request_id, user_query, session_id=session_id)
state_context = await resolve_injections(memory.engine, scope, request, (rule,), budget=640)
```

同一个任务的下一次模型请求使用新的 `request_id` 和工具序号。通过[动态连接的留存策略](storage-sources.md#让外部数据参与同一次召回)关闭引用、正文、索引和派生写入，结果带有 `request_only=True`。宿主用它组装当前模型请求，工具日志和模型请求归档同样遵守该来源策略。允许长期保留且需要追溯的执行回执可采用上节的精确 `SourceRef` 与原文区间。 24 的独立接入验证覆盖相邻请求隔离、来源撤权、引用匿名化和无本地写入，回执见 `$B/receipts/manual-v0MHTRpB/request-state-sdk.log`。

[可运行的执行状态示例](../../examples/execution_checkpoint.py) 将宿主已经确认的最新工具结果和仍未满足的约束作为同一条动态证据。提供方用已认证的主体、空间、运行标识和预期工具序号查找当前状态。执行器更新状态后，旧序号返回缺失，宿主可以停止当前决策或重新获取新序号。客户端只提交标识，正文从业务执行器实时获取。

```bash
PYTHONPATH=src python examples/execution_checkpoint.py
```

Python 调试可向 `BestMemory.resolve_context(..., trace=trace)` 或 `resolve_injections(..., trace=trace)` 传入 `RecallTrace(timing=True)`。通过具名视图时计入宿主策略耗时。证据回读若访问实时连接，该阶段也计入其访问及最终复核耗时。阶段含义与 [HTTP 响应](server.md) 相同。需要确保证据可用的宿主也应核对约定的规则键是否出现在 `items`，例如视图在本次范围没有选择任何规则时，两份列表都可能为空。

### 多条规则如何一起交付

`resolve_injections` 和 `resolve_context` 都先确定生效的规则，再读取它们需要的证据。多条规则之间可能有外部等待。在分配预算前，核心再次核对适用的使用限制，并按[同一存储快照](storage-sources.md#自定义存储迁移)检查所依赖的记忆、全部祖先和来源版本。动态来源使用真实版本做内部检查，宿主仍按连接策略收到本次响应的匿名引用或可保留引用。

例如，月结技能依赖一份操作手册。技能回读成功后，另一条规则正在查询 XE。若这时手册撤回或技能的父记忆换版，月结技能会进入 `missing`，不会占用 XE 结果的预算。宿主应先检查 `required` 再决定是否调用模型。后续规则不能让已失效的同键旧配置重新生效。

| 情况 | 交付行为 |
| --- | --- |
| 一条规则完成回读后，等待其他规则期间已有证据失效 | 整条规则返回 `unavailable`，其他仍有效的规则继续参与预算分配 |
| 单次动态回读期间首次登记 | 排除该条临时证据。规则没有其他有效命中时返回 `unavailable`。下一次读取按[登记版本的正文与归属](storage-sources.md#实时来源的正文与归属)重新判断 |
| 临时来源在两条规则之间首次登记，版本号相同 | 登记前的临时读取失效。登记后按存储版本重新读取的结果可交付 |
| 来源拒绝、无有效版本、无命中或连接超时 | 该规则返回 `unavailable`。最终公共复核不可用时，所有待复核的证据规则都不可交付。配置和适配器契约错误直接抛出 |
| 剩余预算不足以容纳整条规则 | 该规则返回 `budget`。按正文字数计费，允许零预算 |

结果中的 `items` 标记规则 `key`，动态内容保留 `evidence.request_only`。存储快照只覆盖已经同步的变化。外部系统尚未同步的权限变更仍取决于提供方最近一次回读。宿主负责在调用外部模型和记录会话时遵守连接的留存约束。长期规则不授权保存实时读取的结果，固定文案由宿主按请求范围预先筛选。
