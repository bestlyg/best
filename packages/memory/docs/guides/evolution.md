# 自定义记忆、证据召回与执行反馈

[可运行示例](../../examples/evolution.py) 仅用 Python 3.11+ 和内存存储。执行 `PYTHONPATH=src python examples/evolution.py`。输入 Atlas，首轮命中一条负责人记录，宿主规划器用主体 Mira 补查，返回项目和交付日期两条事实。示例用本地拼接模型验证装配，生产摘要模型由宿主选择。

```mermaid
flowchart LR
    A[宿主身份与视图] --> B[本次空间与可见引用]
    S[原系统或内联来源] --> C[核心读写和证据链]
    B --> C
    C --> D[(语义库与变更)]
    C --> E[(可选不可变正文)]
    D --> V[(可选向量索引)]
    D --> F[事实查询与冲突策略]
    D --> G[形成与多级摘要]
    G --> C
    D --> H[召回插件]
    V --> H
    H --> I[核心复核与交付]
    I --> J[宿主执行与观察]
    J --> K[可选反馈写入器]
    K --> C
```

## 1. 选择默认行为和插件

`best_memory.plugins.facts.contracts` 定义事实与证据结构，`facts.reader` 负责读取和遍历，`facts.resolution` 提供可替换的冲突策略。按 JSON 行映射、按原文抽取、按发言形成画像分别使用 `facts.row_review`、`facts.model_review`、`facts.profile`。

`best_memory.plugins.experience.actions` 提供轨迹记录和按动作回读，`experience.feedback` 定义执行结果与使用阶段，`experience.lessons` 提炼有独立反馈的经验。两组分别通过各自的 `registry` 维护插件配置和绑定。

裸 `BestMemory()` 使用内存语义库、内联来源和单轮全文召回。插件登记不会启动模型、定时任务或学习。显式配置覆盖环境变量 `BEST_MEMORY_CONFIG`，随后依次为 TOML 和内置值。示例使用 `environ={}` 隔离外部配置。详见[装配指南](assembly.md)。

| 能力 | 工厂 ID | 绑定与调用 |
| --- | --- | --- |
| 类型约束 | `types.policy` | 顶层 `dependency_policy` 指向实例，options.parents 指定每个类型允许的直接父类型 |
| 事实形成 | `fact.row.review`、`fact.model.review` | 按[行字段或引文](formation.md#映射结构化来源行)提取，文本可接入主体解析 |
| 事实查询 | `fact.reader` | 依赖 resolver，可用 `fact.corrections` 或 `fact.latest`，可选注入 `fact.predicates` 共享同义谓词映射 |
| 多级摘要 | `tree.summary` | 依赖 model，可选 grouping，必填 generation，按实例取出 Consolidator |
| 补查 | `model.planner` | 依赖 model，绑定在 recall.dependencies.planner，设置 max_rounds |
| 选择与排序 | `budget.compose` | 绑定在 recall.dependencies.composer，coverage 和 timeline 默认均为 false |
| 反馈 | `evidence.feedback` | 由宿主显式调用 FeedbackRecorder.record，要求观察来源和记忆位于同一空间 |

每个服务通过 `app.runtime.get("实例名", 抽象类)` 获取。应用决定 USER、USER_PROJECT、PROJECT 对应哪些 SpaceRef，按授权与业务选择的交集生成 `ReadScope`。按引用直读和召回直接使用该范围。只有需要目录筛选时才通过可选视图生成 `allowed_refs`，显式空集合表示不交付。插件与模型都处在宿主的信任边界内。

## 2. 类型、来源和时间

`MemoryRecord.layer` 是符合 `[a-z][a-z0-9_-]*` 的开放类型名（如 `episode`、`fact`、`knowledge`、`skill`、`caution` 等，由各插件自主声明）。每条非撤回版本至少引用一项来源或父记忆，允许技能直接来自手册，也允许摘要依赖摘要。所有直接依赖必须在同一空间。SQLite 在事务中验证精确版本和依赖环。自建 SemanticStore 需要同等检查。

```python
from best_memory import BestMemory

config = {
    "dependency_policy": "rules",
    "bindings": {"rules": {"plugin_id": "types.policy", "options": {"parents": {
        "fact": [], "skill": ["fact", "skill"], "summary": ["fact", "summary"],
        "feedback": ["skill"],
    }}}},
}
# async with BestMemory(config) as app: ...
```

空列表表示该类型只能直接引用来源。启用策略时必须列出所有要发布的类型，包括自动形成的类型。需要检查来源种类或其他条件时，实现 `DependencyPolicy.validate(record, parents)`，拒绝时抛出异常。自动 Curator 的 transitions 必须终止，手动同类型派生仍需无环。

将需独立失效的事实拆成多个 MemoryAtom。每个 atom 复用一个 MemoryRecord 和一个 Claim，值为 JSON，语义关系保存在 Claim.qualifiers.links。下例假设 old 是先前事实，new_source 已由 observe 接收，facts 已绑定解析器。

```python
from datetime import UTC, datetime
from best_memory import MemoryRef
from best_memory.plugins.facts.contracts import FactLink, MemoryAtom, Relation
from best_memory.plugins.facts.reader import FactReader

change = MemoryAtom(MemoryRef(space, "delivery-change", 1), "Mira", "delivery", "Monday",
                    sources=(new_source.ref,), valid_from=datetime(2026, 12, 1, tzinfo=UTC),
                    links=(FactLink(Relation.CORRECTS, old.ref),))
await app.engine.publish(access, change.revision("delivery-change-1"))
reader = app.runtime.get("facts", FactReader)
hits = await reader.query(app.engine, access, "Mira", "delivery",
                          valid_at=business_time, known_at=recording_cutoff, allowed_refs=view_refs)
```

- `query` 和 `paths` 的每个节点都是 `FactEvidence`，可按 `(hit.subject, hit.predicate, hit.value)` 获取有类型的断言。值保留 JSON 原类型，`null` 返回 Python 的 `None`，没有命中返回空元组。用 `hit.occurred_at` 读取原文时间，用 `hit.valid_from`、`hit.valid_until` 读取业务有效期。构造 `MemoryAtom` 时可分别传入这两类时间。用 `hit.source_selectors` 追溯该跳获准查看的原文位置，关联目标的内部元数据不会随断言返回。
- 普通召回、精确回读和上下文注入的 `Evidence` 也携带交付版本的 `valid_from`、`valid_until`。区间包含起点、排除终点，缺省端点为 `None`。直接来源没有记忆业务有效期。宿主可将这两个字段与原文时间分别渲染，生产者可在发布时用 `MemoryRecord.effective_from`、`effective_until` 设置区间。
- valid_at 使用业务生效区间，起点包含、终点排除。known_at 按空间变更日志还原当时已记录的版本。两者都需要时区，历史读取仍尊重现时撤回。
- sources 和 parents 是必要依据。FactLink 是对精确版本的语义声明。独立纠正旧事实时，使用新的依据和 CORRECTS，避免把被纠正的版本作为必要父项。
- 默认解析器只在同一空间、主体、谓词和相同适用条件的可见集合中应用 CORRECTS、INVALIDATES、SUPERSEDES。SUPPORTS、CONTRADICTS、REFINES 保留并存。自定义 ConflictResolver.select 只能返回候选引用子集。
- 普通全文召回默认保留候选中的并行事实。需要确定值时调用 FactReader，也可按下文给召回组装配置事实解析。查询当前版本时，`fact.reader` 按空间用 `search_claims` 筛选主体和谓词，再核验版本、依赖、有效期和读取范围。后端应尊重传入的 limit，避免在冲突处理前按默认 40 条截断。只有显式指定 `known_at` 时才分页重放该空间日志。显式空 `allowed_refs` 不查询存储。

### 事实读取和召回共享同义谓词

已有事实可能使用不同会话的字面谓词。用一个 `fact.predicates` 实例声明同义写法，并注入读取器、更正补查器和事实组装器。正向、反向、`known_at` 历史查询和召回会用同一映射比较通过核验的记录。`FactEvidence.predicate` 返回规范键，存储版本、正文及引文沿用其实际记录。

```toml
[bindings.relations]
plugin_id = "fact.predicates"
options.aliases = { "is managed by" = "project_owner", owner = "project_owner" }

[bindings.resolver]
plugin_id = "fact.corrections"

[bindings.facts]
plugin_id = "fact.reader"
dependencies = { resolver = "resolver", predicates = "relations" }

[bindings.more_corrections]
plugin_id = "fact.corrections.expand"
dependencies = { store = "store", predicates = "relations" }

[bindings.budget]
plugin_id = "budget.compose"

[bindings.resolve]
plugin_id = "fact.resolve.compose"
dependencies = { store = "store", resolver = "resolver", delegate = "budget", predicates = "relations" }

[bindings.recall.dependencies]
expanders = ["more_corrections"]
composer = "resolve"
```

Python 直接构造时，将 `best_memory.plugins.facts.contracts.FactPredicates(aliases)` 作为三种构造器的 `predicates` 参数传入。原 `fact.reader.options.predicate_aliases` 用上面的共享绑定替代。若使用 `fact.latest`，单值谓词写规范键 `project_owner`。文本形成可用宿主配置中的同一份映射归一化新事实。别名直接指向规范键。

显式更正仍需相同空间、主体、适用条件和较早的匹配旧值，或显式版本边。在配置了多种写法时，补查按字面键分别查询，合并后最多保留 `versions_per_group` 个新候选供该主题的更正链使用。只报告曾用值的更正保留其真实引文和生效时间。

### 在召回组装时解析已入选候选的事实冲突

将 `fact.resolve.compose` 放在现有组装器外侧，并注入与 `fact.reader` 同一个解析器。组装前只比较已经通过本次召回可见性检查的单断言事实。同空间、主体、谓词和条件的事实才会比较。匹配上的原始文本、其他记忆层和保留下来的事实按原策略排序、组装和验证。启用组装追踪时，因事实版本落选的候选标记为 `fact_version`。

```toml
[bindings.resolver]
plugin_id = "fact.latest"
options.predicates = ["owner"]

[bindings.budget]
plugin_id = "budget.compose"

[bindings.resolve]
plugin_id = "fact.resolve.compose"
dependencies = { store = "store", resolver = "resolver", delegate = "budget" }

[bindings.recall.dependencies]
composer = "resolve"
```

`fact.latest` 的单值谓词由宿主业务指定。仅需尊重显式勘误时可用 `fact.corrections`。组装器处理本次候选中的精确版本。可用下面的 `fact.corrections.expand` 在组装前补回未命中的显式更正。需要完整列举某主体的冲突值时，按主体和谓词调用 `FactReader.query`。记录和原文保留完整，历史查询照常使用请求指定的有效时间。按引用直读仍遵守原有版本和撤回契约。

```toml
[bindings.more_corrections]
plugin_id = "fact.corrections.expand"
options = { anchors = 8, versions_per_group = 16, max_hops = 3 }
dependencies = { store = "store" }

[bindings.recall.dependencies]
expanders = ["more_corrections"]
composer = "resolve"
```

补查按命中事实所在空间、主体和谓词读取一次，每组最多扫描 `versions_per_group` 个最近提交的版本。`max_hops` 默认是 1，配置为 3 时可以沿最多三次显式更正补查。同一适用条件下，先从搜到的 A 补 B，再沿 B 补 C。无明确更正关系的陈述仍由其他召回通道决定是否交付。

若首轮可能只搜到旧原话，在 `more_corrections.options` 增加 `source_anchors = 2`。补查按排序前两条可留存原话查询精确版本的直接事实依赖，每条原话至多读取 `versions_per_group` 个同空间且符合白名单的单断言事实。只有显式更正会新增候选，原召回中的原话仍由正常组装处理。作为起点的旧事实也必须通过路径核验。缺省 `source_anchors = 0`。Python 直接装配可传 `FactCorrectionRecallConfig(source_anchors=2)`。自定义 `SemanticStore` 通过 `facts_from_source` 提供这一反向查询，内置 SQLite 与 InMemory 共用来源依赖索引。

请求会复核路径上的每个版本，包括白名单、有效期、来源撤回、实时授权和用途限制。中间版本缺失或不可用时，这条路径停止。直接命中末端的其他合法通道仍可交付它。历史请求按 `at` 查看当时适用的值，最终证据保留该值的直接出处。可将 `more_corrections` 与已有扩展绑定共同列入 `expanders`。

记录班次例外时，通过 `MemoryAtom(..., conditions={"shift": "night"})` 写入适用条件。已启用上述组装器的应用可以在召回时传入当次业务属性。

```python
evidence = await app.engine.recall(
    access, "Atlas owner", budget=4_000, attributes={"shift": "night"},
)
```

传入属性时，先排除条件缺失或值不匹配的事实，再解析仍适用的有效版本。显式空字典只匹配没有条件的事实。省略属性保留不同条件下的可见陈述，供开放式查询使用。若定位到同一空间、主体和单值谓词，可设 `options.prefer_specific = true`，使已匹配的夜班例外优先于通用值。两个已匹配但条件互不包含的分支各自保留。组装追踪区分 `fact_condition` 与 `fact_version`。

`MemoryView.search(..., attributes=...)` 和 `ContextRequest(..., attributes=...)` 使用同一组装策略。上下文中的属性用于由召回命中触发的规则，固定注入仍按配置读取。属性只表达业务条件，授权范围来自 `ReadScope`，版本白名单及正文原有留存策略也继续生效。

### 单值和多值的冲突策略

`fact.corrections` 处理明确指向某一版本的语义边，以及[声明旧值的文字更正](formation.md#从明确更正中提取旧值)。若同一时点某个属性按业务定义只允许一个值，例如项目只有一位当前负责人，可以将读取器的 resolver 换成 `fact.latest`。参考[完整配置与乱序写入示例](formation.md#业务生效时间和迟到的更正)。

```python
from best_memory.plugins.facts.reader import FactReader
from best_memory.plugins.facts.resolution import LatestEffective, LatestFactConfig

reader = FactReader(LatestEffective(LatestFactConfig(("owner", "report_format"))))
```

| 同一空间、主体和谓词下的情况 | 读取行为 |
| --- | --- |
| 已撤回、当前不可读、尚未生效、已经到期或不在可见集合 | 在比较前排除。冲突策略不能借用不可见的事实 |
| 明确纠正、失效或替代 | 先按精确目标版本处理，随后再比较业务时间 |
| 多个可见版本形成循环更正 | 循环内部的关系不能决定取舍。循环之外的明确更正照常生效 |
| 声明为单值且有生效时间 | 保留生效起点最晚的全部并列事实。迟到的旧事实不会覆盖新值 |
| 没有生效时间，或谓词未声明整体或按项取单值 | 未被明确纠正的值保留。入库时间不能决定业务真值 |
| 一条链有多跳 | 每跳复用同一时点、可见范围和冲突策略，末端再次核验全部前置依据 |

`fact.latest` 不会删除历史，也不保证查询总是返回一条。需要唯一结论时，调用方应在结果仍有冲突时暂缓使用。兴趣、偏好列表等多值属性不要整体声明为单值。对于可能并行存在的工作和个人偏好，分开设置空间或谓词。

#### 让更具体的业务条件覆盖通用设置

如果业务明确规定局部例外覆盖通用默认值，可在 `fact.latest` 的具名实例配置 `prefer_specific`。调用 `FactReader.query` 或 `paths` 时传入宿主确认的 `context`。

```python
bindings["resolve"] = {
    "plugin_id": "fact.latest",
    "options": {"key_fields": {"preference": "topic"}, "prefer_specific": True},
}
hits = await reader.query(engine, access, speaker_id, "preference",
                          context={"device": "mobile", "team": "operations"})
```

在同一主体的同一偏好项中，带有 `device=mobile, team=operations` 的有效断言会覆盖仅有 `device=mobile` 的有效断言和通用默认值。只有 `device=mobile` 与只有 `team=operations` 的断言没有条件包含关系，仍各自保留。在同一条件下照常处理显式更正和生效时间。窄范围事实过期、撤回或不在本次读取范围时，允许读取其余适用事实。省略 `context` 时返回各条件分支。已有解析器可在 `select_applicable` 中提供不同的条件优先级，`select` 仍处理同条件的冲突。

### 按稳定键维护偏好项

`fact.latest` 的 `predicates` 声明整个属性取单值，`key_fields` 声明 JSON 对象中作为项目身份的字段。两者不能声明同一谓词。键必须是非空字符串，缺键、空键和类型错误会抛出 `ValueError`，不会合并为一组。先分空间、主体、谓词和项目，再在组内处理显式纠正和生效时间。白名单外的事件不影响组内结果。并列、没有时间的依据继续保留。以下结构化示例无需模型。

```python
import asyncio
import json
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef
from best_memory.plugins.facts.reader import FactReader
from best_memory.plugins.facts.resolution import LatestEffective, LatestFactConfig


async def choices():
    space = SpaceRef("demo", "settings")
    access = AccessContext("demo", "editor", {space}, {space})
    cfg = {"bindings": {
        "rows": {"plugin_id": "fact.row.review", "dependencies": {"store": "store"},
                 "options": {"connection_id": "inline", "subject_field": "user",
                             "predicates": {"choice": "preference"}, "valid_from_field": "start"}},
        "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "rows"}},
    }, "processors": ["review"], "eager_processors": ["review"]}
    reader = FactReader(LatestEffective(LatestFactConfig(key_fields={"preference": "topic"})))
    events = [(1, "invoice", "PDF"), (2, "language", "ES"), (4, "invoice", "CSV"), (3, "invoice", "HTML")]
    async with BestMemory(cfg, environ={}) as app:
        for day, topic, value in events:
            body = json.dumps({"user": "u", "choice": {"topic": topic, "value": value},
                               "start": f"2024-01-{day:02d}T00:00:00Z"})
            source = Source(SourceRef(space, "inline", str(day), "1"), {}, "editor", None, body)
            await app.engine.observe(access, space, [source])
        hits = await reader.query(app.engine, access, "u", "preference")
        print(sorted((hit.value["topic"], hit.value["value"]) for hit in hits))

asyncio.run(choices())
```

得到 `[('invoice', 'CSV'), ('language', 'ES')]`。迟到的 HTML 只在相应历史时点生效。内置文本提取的字段名为 `key`，改用 `key_fields={"preference": "key"}`。详见[文本形成](formation.md#按项更新同一用户的偏好)与[开发复验](../../benchmarks/fact-evolution.md#偏好按项目独立生效)。

### 按适用条件查询事实

宿主知道一条偏好适用于哪个渠道或用途时，可通过 `MemoryAtom.conditions` 保存精确字符串条件。对于结构化行，用 [`fact.row.review` 的 `condition_fields`](formation.md#让偏好在不同条件下独立演化) 按列复制。来源于外部可信业务数据的条件与断言一起按版本读取。

```python
context = {"channel": "mail", "purpose": "invoice"}
fact = MemoryAtom(
    MemoryRef(space, "alice-mail-invoice", 1), "Alice", "format", "PDF",
    sources=(source.ref,), conditions=context,
)
await engine.publish(access, fact.revision("alice-mail-invoice-v1"))
hits = await reader.query(engine, access, "Alice", "format", context=context)
```

- 显式传入 `context` 时，事实所声明的每项条件都必须匹配，额外请求字段可保留。条件缺一项就排除该事实。传入空映射只查询通用事实，省略 `context` 可查看所有获准的条件分支。
- 冲突策略按完整条件组合分别运行。邮件格式修订不会覆盖门户格式。通用事实与匹配的特定事实可同时交付，由宿主解释优先级。每条 `FactEvidence.conditions` 提供实际命中的条件。
- `paths` 也接受同一份 `context`，逐跳校验。省略 `context` 时，可枚举适用条件彼此相容的路径。同一个条件键在任意两跳取值不同时，这两跳不能连成一条路径。不同条件键可在路径上累积。条件取值和别名由宿主统一。
- 若事实的父记忆声明了 `recall.context`，同一份请求属性也要满足继承的条件。省略 `context` 仍要求这类父记忆通过召回条件。普通召回及重排回退沿用 SDK `recall(..., attributes=...)` 或 HTTP `/v1/recall` 的 `attributes`，最终交付时再次核对引用及来源版本。
- 条件由可信宿主声明，权限仍由原有访问范围、版本与撤回复核处理。普通文本 `profile.review` 保留自述原话，未自动把自然语言例外转换为精确条件。

### 沿结构化关系查完整证据链

当平台已提供结构化字段时，可以[自动映射来源行](formation.md#映射结构化来源行)或直接发布原子事实。例如 `Atlas → owner → Mira` 和 `Mira → delivery → Friday`。用 [完整示例](../../examples/evolution.py) 的事实插件和已登记来源运行以下代码。

```python
owner = MemoryAtom(MemoryRef(space, "owner", 1), "Atlas", "owner", "Mira", (rows[0].ref,))
await engine.publish(access, owner.revision("publish-owner"))
paths = await facts.paths(engine, access, "Atlas", ("owner", "delivery"), max_paths=32, budget=4_000)
for path in paths:
    print([(hit.ref.memory_id, hit.text) for hit in path])
```

每条结果依次给出负责人和交付日期两项 Evidence，可展示每一步的原文、版本及来源。宿主提供起始实体和有序谓词。中间节点按精确字符串连接，建议使用稳定的实体 ID。正向末端允许任意 JSON 值。自然语言解析和别名映射可由宿主在调用前完成。

关系只需保存一次。如果事实是 `Mira → project → Atlas`，可以从项目反查负责人，再沿负责人查询交付日期。反向只匹配 JSON 字符串，`"42"` 与 `42` 是不同的值。返回的 Evidence 仍使用原始断言的主体和值，路径顺序跟随请求方向。

```python
from best_memory.plugins.facts.contracts import FactHop

paths = await facts.paths(
    engine, access, "Atlas", (FactHop("project", reverse=True), "delivery"), max_paths=32,
)
```

反向遍历先按值定位主体，再加载该主体在同一谓词下所有可见的值，最后应用冲突策略。更正记录的值即使与起始实体不同，也能淘汰旧边。显式 `known_at` 只能看到对应时点已经记录的更正。

- 同一个请求可以查多个空间。每条链只能在所在空间延伸。即使另一个项目也有 Mira，也不会用那个项目的数据补链。
- `valid_at`、`known_at`、`query` 和 `allowed_refs` 沿用单跳查询契约。白名单必须包含整条链上的事实版本。历史读取每个空间重放一次。读取末端时若先前的依据被撤回，最后的批量复核会排除整条链。批量复核只验证已选版本和依赖，不提供跨存储事务快照。
- 每步先按空间、主体、谓词解决冲突。多个有效分支都保留，按层限制路径总数。默认 `max_paths=256`，超限抛出 ValueError，宿主可缩小范围后重查。单跳 `query` 仍返回平铺结果，不应用默认的路径数上限。自定义冲突策略应无副作用，最终复核可能再次调用。
- 为模型上下文取证时，可传正整数 `budget` 和可选的 `overhead(evidence, index)`。预算按最终路径正文和渲染开销计费，超过余额的路径整条跳过，并继续检查后续路径。序号从零开始，跳过的路径不占序号；同一依据在两条路径中分别展示时分别计费。模型接入侧应按返回的路径分组渲染。
- 已有普通文本可用[关联片段](retrieval.md#在命中范围内提取关联片段)。词语重合的结果不具有结构化关系的语义保证。

### 从自然语言规划结构化查询

`fact.question` 将问题转换成起始实体和有序的 `FactHop`，供 `FactReader.paths` 执行。宿主把来源已使用的谓词键和关系方向写入配置。计划中的实体必须是题面的完整原文短语，每一步都必须来自配置的词表。

```toml
[bindings.fact_question]
plugin_id = "fact.question"
dependencies = { model = "chat" }
options.max_hops = 4

[bindings.fact_question.options.predicates]
owner = "From a project to the person who owns it"
delivery = "From a person to their delivery date"
```

```python
from best_memory.plugins.facts.planning import FactQuestionPlanner

planner = app.runtime.get("fact_question", FactQuestionPlanner)
plan = (
    await planner.plan(query)
    if access.read_spaces and allowed_refs != frozenset()
    else None
)
paths = (
    await facts.paths(
        app.engine, access, plan.subject, plan.hops, query=query,
        allowed_refs=allowed_refs, budget=4_000,
    )
    if plan is not None
    else ()
)
evidence = paths[0] if len(paths) == 1 else await app.engine.recall(
    access, query, 4_000, allowed_refs=allowed_refs,
)
```

示例在只查到一条完整路径时交付该路径，否则继续普通召回。宿主可按产品语义展示多个已核验分支。规划会增加一次在线模型请求；结构化查询执行仍由现有权限、有效期、冲突策略和原文依赖核验约束。实体匹配按存储中的精确字符串执行。应用维护实体别名时，可以在规划后将可见别名解析为授权范围内的稳定主体 ID，再交给 `FactReader`。规划模型请求失败由宿主的超时与错误策略处理。

宿主掌握已核验的本次可见关系时，可以用 `first_hops` 限定起始实体、谓词和方向。只传允许向规划模型披露的候选键及方向，后续仍用相同的请求范围执行 `FactReader.paths`。

```python
from best_memory.plugins.facts.contracts import FactHop

# 宿主已确认问题中的项目和它的 owner 正向关系可用。
plan = await planner.plan("When is the Atlas owner's delivery?", first_hops={
    "Atlas": (FactHop("owner"),),
})
```

提供空映射，或过滤后没有可用的主体与配置谓词组合时，规划直接弃权，无模型调用。模型返回的首跳必须逐项匹配给定方向，后续跳仍由配置词表及证据读取约束。

当问题用「我」或「本项目」指代可信请求主体时，宿主也可以传入 `contextual_subjects={"acct-42": "当前认证用户"}`。同时在 `first_hops` 中给出 `acct-42` 的已核验首跳。说明由宿主按当前身份或项目解析生成，不能直接使用客户端声明来确定主体。未通过首跳核验的主体说明不会进入模型。

### 在 SDK 与 HTTP 召回中启用事实路径

已经配置 `fact.question` 和 `fact.reader` 的应用，可以把 `fact.path.recall` 接到正常召回入口。下面假设普通召回绑定名为 `recall`，读取器为 `facts`，规划器为 `fact_question`。在同一份配置中添加这些设置。

```toml
recall = "fact_path"

[bindings.fact_path]
plugin_id = "fact.path.recall"
dependencies = { planner = "fact_question", reader = "facts", delegate = "recall" }
options.timeout_seconds = 2.0
```

SDK 的 `engine.recall` 和服务的 `POST /v1/recall` 都会走这套配置。规划和路径查询共用限时。没有计划、没有唯一完整路径、预算放不下或超过限时时，执行原召回插件。历史快照和含请求级动态数据源的请求直接执行原召回插件。规划完成后，召回先暂存并回读整组证据。此时若任一成员失效，丢弃暂存结果，用同一请求范围执行原召回插件。通过暂存核验的多跳事实依然需要整组通过最终交付核验。原召回插件继续维护原来的索引。此项装配独立于 Advanced 的默认配置。

如果多条完整路径的每一步都表达同一空间内相同的主体、谓词和值，并且适用条件和业务有效期相同，普通召回把它们当作同一个结论。它按读取器返回顺序交付第一条能完整放入预算的路径，保留该路径的精确出处。`fact_path_equivalent` 记录其中除第一条外的等价路径数。路径表达不同结论时交给原召回处理。需要列出所有可用出处或同时比对历史时，直接使用 `FactReader.paths`。

给已配置谓词的 `fact.question` 绑定设置 `options.max_plans = 3`，可让一次模型调用提出一条主计划和最多两条备选。Python 中对应 `FactQuestionConfig(predicates=..., max_plans=3)`。`FactQuestionPlanner.plans()` 返回经过同一主体、方向及词表校验的计划，`plan()` 仍只请求一条。普通召回逐个核验完整路径，无法走通的备选不参与交付。若可执行计划支持不同的事实链，记录 `fact_path_conflicting_plans` 并走原召回，避免依赖模型给出的顺位处理冲突。核验共享同一个 `timeout_seconds`，只交付可完整放入预算且仍有权限的组。默认 `max_plans = 1`。

宿主已有实体索引时，可在同一个 `fact.path.recall` 上配置可选依赖 `anchors`。宿主实现 `FactAnchorProvider.first_hops(request)`，返回 `FactAnchorHints`，将优先级较高的主体及首跳放在 `hops` 前面。需要标出可信业务主体时，填入 `contextual_subjects` 及其角色说明。例如，已注册并绑定名为 `host_entities` 的实现时，把前面的 `fact_path` 绑定替换为以下配置。

```toml
[bindings.fact_path]
plugin_id = "fact.path.recall"
dependencies = { planner = "fact_question", reader = "facts", delegate = "recall", anchors = "host_entities" }
options.timeout_seconds = 3.0
options.max_anchor_hops = 16
```

在 Python 工厂中用 `registry.add("host.fact.anchors", "fact_anchors", EmptyConfig, factory)` 登记实现。SDK 与 HTTP 使用同一依赖。只有初次规划未找到完整路径时才查询候选。题面实体和宿主给定的业务主体均按原请求空间、引用名单、有效期和来源策略核对首跳。通过模型使用策略且属于谓词词表的首跳才会进入一次补规划。两次规划与全部读取共用同一限时。

已接入首跳提供方且候选稳定时，可以添加 `options.prefer_verified_anchors = true`。此时先核验首跳，并将可用于模型的第一跳交给首轮规划。找不到可用首跳或初次规划无法走通时，再用完整谓词目录做一次规划。两轮共用原有超时。`fact_path_anchor_planned` 记录先用首跳的规划，缺省沿用完整谓词目录先规划的顺序。

主路径和有续查的路径在暂存后，会用同一请求的业务时点、适用条件、引用名单和读空间重读实际采用的有向关系。事实即使保留原版本，独立发布的更正也可以使它离开当前路径。出现更正、路径分歧或复核超过原路径时限时，本次已暂存的直接路径整组放弃。下一次请求重新选路。尾部补充复核失败时保留普通交付。查询沿用现有冲突解析器与来源校验，追踪记录 `ordered_evidence_publication_unavailable`。

如果任何一轮规划的模型调用发生[可识别的短暂故障](retrieval.md#让同一份原文保留多轮命中)，事实路径直接使用原召回插件，记录 `fact_path_unavailable`。`fact_path_timed_out` 仍记录整个路径阶段用尽等待预算。普通召回继续执行自己配置的授权、来源和预算检查。

应用可设置 `options.fallback_plan_ttl_seconds = 30`，在规划模型短暂故障时尝试使用近期已走通的计划。只有当前主体、读取空间、引用白名单、请求条件、问题和已核验首跳一致时才复用。缓存只在当前实例内持有计划，最多保留 128 条。复用后仍按本次请求重新读取事实、当前版本与引用，在剩余限时内完整核验后交付。分别用 `fact_path_plan_reused` 和 `fact_path_unavailable` 核对是否走缓存计划或普通召回。缺省 `0` 使用普通召回，缓存过期、当前路径断开时也回到普通召回。

#### 随事实路径交付逐字引文

在已有 `fact.path.recall` 绑定上设置 `options.include_source_quotes = true`。Python 直接装配时使用 `FactPathRecallConfig(include_source_quotes=True)`。SDK 和 HTTP 先按路径顺序交付事实正文，再按首次引用顺序交付直接来源的逐字区间。同一来源版本的多处引文合并在一条证据中，保留原文坐标。这些证据共享同一个 `delivery_group`。

每一跳都要对其来源提供完整的字符坐标。SDK 从原版本回读正文，以同一请求的空间、`allowed_refs`、使用限制和现行版本核验事实及引文。预算同时计算事实、引文及宿主展示开销。引文缺失、来源不支持此类定位或全部证据无法放入预算时走普通召回。正式交付前有撤回或更正时整组失效。直接路径、末端续查和重排回退共用该选项。尾部补充只有能整组放入预算时才追加。缺省关闭。

#### 以宿主索引补充末端事实

宿主已有实体关系索引时，可以给 `fact.path.recall` 配置可选依赖 `continuation`。实现 `FactContinuationProvider.next_hops(request, endpoint)`，按同一请求的读取空间查询索引，按优先顺序返回有向 `FactHop`。该索引只给出关系键和方向。SDK 使用事实读取器重新执行原路径加一跳，并按当前版本、条件、引用白名单、来源策略及预算验证正文。只有在同一个方向上结论一致时才尝试追加。

```python
from best_memory import BestMemory, builtin_registry
from best_memory.plugins.facts.path_recall import FactContinuationProvider
from best_memory.runtime import EmptyConfig


class IndexedContinuations(FactContinuationProvider):
    def __init__(self, index):
        self.index = index

    async def next_hops(self, request, endpoint):
        # host_index 返回已按业务优先级排序的 Sequence[FactHop]。
        return await self.index.directions(endpoint, read_spaces=request.access.read_spaces)


def create_memory(host_index, config_file):
    registry = builtin_registry()
    registry.add("host.fact.continue", "fact_continuation", EmptyConfig,
                 lambda _: IndexedContinuations(host_index))
    return BestMemory(registry=registry, config_file=config_file)
```

在已有路径和规划器配置中登记这项绑定。

```toml
[bindings.host_entity_index]
plugin_id = "host.fact.continue"

[bindings.fact_path]
plugin_id = "fact.path.recall"
dependencies = { planner = "fact_question", reader = "facts", delegate = "recall", continuation = "host_entity_index" }
options.timeout_seconds = 2.0
options.max_continuation_hops = 16
```

默认没有 `continuation` 绑定。启用后，追加只使用本次召回还剩的条数、字符和规划时间，无需新增规划模型调用，已配置的使用限制继续生效。若补查超时或追加证据在暂存回读时失效，仍尝试交付原路径。追踪里的 `fact_path_continuation_selected` 记录成功进入交付暂存的附加条数，`fact_path_continuation_timed_out` 记录补查超时。SDK 和 HTTP 都通过同一配置启用。宿主可让索引在后台更新，最终可见性仍以原请求下的读取结果为准。

#### 仅在主计划没有路径时重排整链

有宿主关系索引和 `PairScorer` 时，可以把 `fact.path.rank_fallback` 放在事实路径召回与普通召回之间。发生主计划未命中或主动弃权时，SDK 才向索引请求候选。已有完整路径时沿用原路径及已配置的续查。主计划出现冲突、路径超限或规划不可用时，直接走普通召回。历史读取和含实时来源查询的请求沿用原路径策略的分流。

```python
from best_memory import BestMemory, builtin_registry
from best_memory.plugins.facts.planning import FactQuestion
from best_memory.plugins.facts.ranked_path import FactPathProposalProvider
from best_memory.runtime import EmptyConfig


class IndexedPaths(FactPathProposalProvider):
    def __init__(self, index):
        self.index = index

    async def propose(self, request):
        routes = await self.index.find_paths(
            query=request.query, spaces=request.access.read_spaces,
            allowed_refs=request.allowed_refs, attributes=request.attributes,
        )
        return tuple(FactQuestion(subject, tuple(hops)) for subject, hops in routes)


def create_memory(index, pair_scorer, config_file):
    registry = builtin_registry()
    registry.add("host.fact.paths", "fact_path_proposals", EmptyConfig, lambda _: IndexedPaths(index))
    registry.add("host.fact.score", "scorer", EmptyConfig, lambda _: pair_scorer)
    return BestMemory(registry=registry, config_file=config_file)
```

索引按优先级返回 `(subject, hops)`，其中每跳为 `FactHop(predicate, reverse=False)`。SDK 只接收在题面中出现的起始主体，检查谓词词表、路径长度、事实有效时间、使用条件和最终引用。若同一提案存在互相冲突的路径，跳过这一提案。索引可以在后台维护。SDK 按本次请求回读确切版本的事实和获准原文。

```toml
recall = "fact_path"

[bindings.host_paths]
plugin_id = "host.fact.paths"

[bindings.host_score]
plugin_id = "host.fact.score"

[bindings.path_fallback]
plugin_id = "fact.path.rank_fallback"
dependencies = { proposals = "host_paths", scorer = "host_score" }
options = { max_proposals = 32, max_paths_per_proposal = 16, max_candidates = 32, max_scoring_chars = 2048 }

[bindings.fact_path]
plugin_id = "fact.path.recall"
dependencies = { planner = "fact_question", reader = "facts", delegate = "recall", fallback = "path_fallback" }
options.timeout_seconds = 2.0
```

重排按跳顺序使用已获准的直接原文区间。多处依据共同支撑的事实以正文和全部可用直接引文作为评分项。任何一处所需引文无法使用时，回到已授权的事实正文，避免只送入带未解指代的半段。超过评分字符上限的路径直接跳过，保留组内完整信息。分数最高的路径优先，同分使用候选顺序。宿主模型端口按输入顺序返回有限分数。在线回读、评分和交付暂存使用主路径剩余的同一期限。评分返回后重新解析所选路径，防止新发布的勘误让仍可读取的旧版本进入交付。连接不可用、超时、证据撤回或空结果时使用原召回。所有成功结果以同一组事实交付，HTTP 和 Python SDK 共享装配。观测 `fact_path_ranked_fallback_scored`、`fact_path_ranked_fallback_selected`、`fact_path_ranked_fallback_unavailable` 及 `fact_path.ranked_fallback` 计时。该插件需显式绑定。

#### 在后台预建跨来源事实路径

可以用内置 `fact.path.index` 代替前面的宿主路径提供方。它从直接依据均有原文定位的事实中，以完全相同的字符串值和主体形成正向两跳候选。一条候选须依赖至少两个不同原件，条件也须相容。两端可以各自依赖多份原文，索引逐一保留并复核对应版本。文件只保存候选谓词、匹配键和支撑版本引用。交付仍按请求范围用 `FactReader` 回读实际事实及原文，处理更正、歧义和有效期。

在前面的装配中，加入 `path_index` 到顶层 `processors`，并把 `path_fallback` 的 `dependencies.proposals` 指向它。保留已经配置的 `scorer`。

```toml
# 合并进现有的 processors 列表，保留正在使用的其他处理器。
processors = ["path_index"]

[bindings.path_index]
plugin_id = "fact.path.index"
dependencies.store = "store"
options.path = "./memory/fact-path-index.sqlite3"
options.routes = [["owner", "office"], ["owner", "manager"]]
options.max_proposals = 32

[bindings.path_fallback.dependencies]
proposals = "path_index"
scorer = "host_score"
```

`options.routes` 可省略，按现有事实中的精确字符串连接生成候选。已知业务关系时，用谓词对缩小计算范围。每空间默认最多保存 100,000 个支撑组合。超出上限或构建期间观察到空间变更，新快照不会发布，待后续后台运行重建。`max_anchor_tokens` 默认 16，限制主体匹配长度，在线使用题面完整短语检查。未设置 `path` 时数据仅保存在内存中。持久索引文件应与同一语义库存放和隔离。只有允许持久化并索引的来源参与构建。

```mermaid
sequenceDiagram
    participant Worker as 后台处理器
    participant Store as 语义库和原始来源
    participant Index as 路径候选索引
    participant Recall as SDK 或 HTTP 召回
    Worker->>Store: 读取有原文定位且可索引的当前事实
    Worker->>Index: 提交同空间的路径与版本引用
    Recall->>Index: 按请求范围和主体短语找候选
    Recall->>Store: 回读事实并检查更正、撤回、适用性
    Recall->>Recall: 完整交付事实组或沿用普通召回
```

首次写入及形成事实后，用 `await memory.engine.run_processor(access, space, "path_index")` 生成索引，也可以配置现有的间隔调度让处理器在后台维护。HTTP 管理入口是 `POST /v1/processors/run`，请求体提供 `space_id` 和 `processor`。普通 `POST /v1/recall` 复用同一装配。处理器返回空修订列表，消费进度通过 `processor:path_index` 查看。索引未建好或找不到有效路径时，沿用普通召回。接入后优先核查路径的真实触发率、交付变化及在线延迟。[评估回执](../../benchmarks/evidence-chain.md#在后台预组织跨来源路径)

#### 让高相关的歧义提案触发弃权

可在 `bindings.path_fallback.options` 中设置 `score_ambiguous_abstention = true`。同一个事实提案若存在不同的已核验结论，SDK 把所有获准结论的证据去重后作为一个完整评分项，与可唯一交付的路径一起比较。该项得分最高或同分时，采用普通召回。它只产生弃权决定。其他路径仍须通过原有的授权、冲突和提交复核。所有候选都只能触发弃权时，直接采用普通召回，跳过评分请求。

评分输入继续遵守最大长度、原文区间、留存和模型使用策略。任一分支不获准进入模型，或整组超出评分长度上限时，跳过该评分项。默认按原策略忽略歧义提案。追踪中 `fact_path_ranked_fallback_ambiguous` 记录实际读到多个不同结论的提案，`fact_path_ranked_fallback_abstention_candidates` 记录完整进入评分准备的弃权候选，`fact_path_ranked_fallback_abstained` 记录评分实际选中的弃权。参见[歧义与补充评估](../../benchmarks/evidence-chain.md#核对题面约束并比较歧义处理)。

#### 在普通召回后补充事实链

已绑定 `fact.path.rank_fallback` 时，在同一配置的回退绑定中设置 `supplement_max_tail_items`。设为 `0` 时严格保留原交付，只用剩余条数和字符追加完整事实链。设为正整数时，SDK 可以用完整事实链交换放得下整链所需的最短尾部。交换同时受配置上限、路径条数与原交付分组约束，至少保留一条普通证据。

```toml
[bindings.path_fallback.options]
supplement_max_tail_items = 4
```

在 Python 配置中对应 `config["bindings"]["path_fallback"]["options"]["supplement_max_tail_items"] = 4`。未提供该字段时，继续使用整链替换的回退模式。主计划已有完整路径时，仍由主路径及已配置的续查交付。

普通召回结束后，核心在独立证据会话内暂存补充路径，最后与普通交付共用限制、当前版本、来源撤回与预算核验。若普通交付已包含全链，原结果直接交付。若只重合部分事实，必须能在尾部限额内将重合项换成完整路径组，才能补入。保留的前缀含有路径中的事实、现有组无法完整保留、路径成员失效、出现新勘误、超时或预算不足时，沿用普通交付。绑定继承原事实路径时限，普通召回本身继续使用其独立的时限配置。

`ordered_supplement_added` 和 `ordered_supplement_removed` 记录最后实际交付和交换的条数，`ordered_supplement.recheck` 记录提交前的复核时间。SDK 和 HTTP 复用同一配置。参见[跨任务配对与回执](../../benchmarks/evidence-chain.md#通过-sdk-复验事实链补充)。

### 用原文检查跨段关联

已经有稳定主体、谓词和生效时间时，使用上面的 `FactReader.paths`。若只有几条可见的自然语言证据，可选用 `evidence.chain` 说明它们怎样相连。下面这个函数接受实现 `Model` 的异步实例。

```python
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.plugins.facts.evidence_chain import EvidenceChainReader
from best_memory.runtime import EmptyConfig


async def explain(model):
    space = SpaceRef("demo", "ops")
    access = AccessContext("demo", "reader", {space}, {space})
    registry = builtin_registry()
    registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
    config = {"bindings": {
        "chat": {"plugin_id": "host.chat"},
        "explain": {"plugin_id": "evidence.chain", "dependencies": {"model": "chat"},
                    "options": {"max_chars": 16000, "max_steps": 8}},
    }}
    async with BestMemory(config, registry, environ={}) as app:
        engine = app.engine
        rows = [Source(SourceRef(space, "inline", str(i), "1"), {}, "editor", None, text)
                for i, text in enumerate(("Mira manages Atlas.", "Mira works in Rome."))]
        await engine.observe(access, space, rows)
        query = "Where does the manager of Atlas work?"
        refs = tuple(row.ref for row in rows)
        visible = frozenset(refs)
        hits = await engine.read_evidence_batch(access, refs, query=query, allowed_refs=visible)
        reader = app.runtime.get("explain", EvidenceChainReader)
        return await reader.read(engine, access, query, hits, allowed_refs=visible)
```

也可直接构造 `EvidenceChainReader(ChainConfig(max_steps=4), model)`。宿主可将同一空间 `engine.recall` 返回的证据作为 `hits`。输入是精确版本和原文绝对区间，不能重复版本。单个版本的多个片段用同一条 `Evidence.spans` 表达。若已有请求白名单，读取和解释环节都要传入。

- 模型只收到问题和本次逐段编号的正文。可能提出 `{"chain": [{"id": 0, "via": "Atlas"}, {"id": 1, "via": "Mira"}]}`。编号与真实版本的映射留在本地。每个 `EvidenceStep` 的 `via` 连接上一步和本段，`evidence` 保留对应的版本、来源、正文及区间。首段必须与问题相连。英文匹配忽略大小写，要求完整词边界。不能跨两个不连续片段拼接。
- 模型请求的用户 JSON 以 `max_chars` 为上限。按调用方给出的顺序计入完整原文区间和序列化开销，跳过放不下的区间，再尝试后续候选。没有可纳入的区间时返回空元组。临时来源、受限来源、任一候选不在白名单、连接无法核验或模型等待期间输入失效时同样不交付链。混合空间、重复的输入版本、超范围的片段、非法编号、重复步骤或模型结构不符会抛出 `ValueError`。模型客户端异常向上传递。
- 连接词只证明两段文字有共同表述，无法证明同名实体一致、关系方向正确或结论仍然有效。推理结果仅在本次请求使用。要保留原文和候选集合，可用 `order_refs` 获取排序建议，再用原有版本和区间渲染。无有效跨来源路径时沿用初始顺序。联接用于既有候选，最终访问范围和格式预算仍由调用方及读取入口检查。见[原生多跳开发复验](../../benchmarks/evidence-chain.md)。

```python
order = await reader.order_refs(engine, access, query, hits, allowed_refs=visible)
by_ref = {hit.ref: hit for hit in hits}
ordered = tuple(by_ref[ref] for ref in order)
```

## 3. 从一次召回到有界补查

```mermaid
sequenceDiagram
    participant A as 宿主
    participant R as RecallPipeline
    participant C as RecallSession
    participant P as QueryPlanner
    A->>R: 原问题、可见引用、预算、可选实时来源
    loop 至多 max_rounds 轮
        R->>C: 通道候选、融合结果
        C-->>R: 通过完整正文使用限制的证据
        opt 还有轮次且已配置规划器
            R->>P: 已尝试问题和可见依赖图
            P-->>R: 补查问题或停止
        end
    end
    opt 有可用锚点及扩展提案
        R->>C: 核验锚点和引用范围，回读并复核使用限制
    end
    R->>C: 区间投影
    C-->>R: 允许排序的证据
    R->>C: Ranker 和 EvidenceComposer 选择结果
    C-->>A: 复核版本、撤回、实时授权与预算
```

无需规划模型时可直接绑定[邻近词补查](retrieval.md#用邻近词补查)。以下例子扩展默认绑定，保留全文检索和排序。模型版可把 follow 改为 `{"plugin_id":"model.planner","dependencies":{"model":"host-model"}}`，并注册和绑定宿主 Model。模型规划默认最多读取 8 条，每条前 512 字符。通过 `model.planner` 的 `dependencies.excerpt` 选择 `match.excerpt` 或 `query.excerpt`，分别使用首个命中中心或比较多个窗口。详见[补查摘录和自定义策略](retrieval.md#选择补查模型看到的原文)。自定义规划器可读取 `EvidenceGraph.matches`，其中只包含图内可用证据的原文字符区间。

```python
from best_memory import BestMemory, RecallTrace, builtin_registry
from best_memory.plugins.retrieval.planning import QueryPlanner
from best_memory.runtime import EmptyConfig

class BySubject(QueryPlanner):
    """从当前证据中提取未查询的主体。"""

    async def next_query(self, queries, graph):
        return next((e.subject for e in graph.nodes if e.subject not in queries), None)

registry = builtin_registry()
registry.add("host.subject", "planner", EmptyConfig, lambda cfg: BySubject())
config = {"bindings": {
    "follow": {"plugin_id": "host.subject"},
    "pack": {"plugin_id": "budget.compose", "options": {"coverage": True, "timeline": True}},
    "recall": {"options": {"max_rounds": 2},
               "dependencies": {"planner": "follow", "composer": "pack"}},
}}
async with BestMemory(config, registry) as app:
    trace = RecallTrace()
    hits = await app.engine.recall(access, "Atlas", 4000, allowed_refs=view_refs, trace=trace,
                                   overhead=lambda item, i: len(f"[{i}] ") + 1)
    print(trace.stages)
```

- max_rounds 包含首轮，默认 1。返回 None、空白或重复问题即停止。所有轮次共享原问题和授权范围，实时 SourceQuery 只执行首轮。额外模型或网络调用的许可由宿主决定。
- EvidenceGraph 是本次查询的临时投影，只包含经过资格核验且满足保留和索引条件的持久节点，边指向同集合内直接依据。实时结果不交给补查规划器。模型接收局部编号和裁剪文本。
- Ranker 的预算是全部投影正文长度。自定义 EvidenceComposer.compose(request, ranked) 选择和排列候选。coverage 优先覆盖不同来源，timeline 按相关性逐条尝试加入证据，每次按时间排序后核对整组开销。若插入更早的证据会挤掉更相关的命中，则跳过该条并继续尝试后续候选。相同时间保留入选顺序，时间未知的条目排在最后。overhead 返回标题、序号、换行等额外字符数，必须是非负整数。核心在来源撤权、内容变化和版本淘汰检查之后，按剩余证据的实际交付次序复算格式开销，跳过超限条目。字符预算不等于模型 token 上限。
- 每个请求新建 RecallTrace。candidates 是累计通道候选数，fused 和 resolved 是每轮融合及回读数。expanded、eligible、ranked、composed、delivered 是后续条数，projected_chars 是投影字符总数。内置阶段不记录问题、正文和来源 ID。自定义策略只使用固定阶段名。

## 4. 汇总与反馈

```python
from best_memory.plugins.consolidation import Consolidator
from best_memory.plugins.experience.feedback import ExecutionFeedback, FeedbackRecorder, MemoryUsage, UsageStage

tree = app.runtime.get("summaries", Consolidator)
root = await tree.consolidate(app.engine, access, ordered_refs)
recorder = app.runtime.get("log", FeedbackRecorder)
usage = MemoryUsage(skill_ref, UsageStage.APPLIED)
outcome = ExecutionFeedback(execution_id, succeeded=True, observations=(check_source.ref,), reward=1.0,
                            environment_id="workspace:before-export")
receipt = await recorder.record(app.engine, access, usage, outcome)
```

### 从 Advanced 装配后台摘要

构造 Advanced 时可传入 `summary=SummaryConfig(...)`，由标准插件注册表装配具名的 `summaries`。宿主在处理完一份文档或会话后，把本次已确定的有序版本交给后台任务。写入仍可使用 `WaitFor.ACCEPTED`，普通召回不会等待摘要形成。默认复用传给 Advanced 的模型。需要隔离网关客户端、准入或输出限额时，可注入独立的 `summary_model`。摘要代际应反映实际使用的模型和摘要配置。

```python
from best_memory import BestMemory
from best_memory.plugins.consolidation import Consolidator, SummaryConfig

memory = BestMemory.advanced(
    embedding,
    model,
    storage_root="./memory",
    summary=SummaryConfig("handoff-v1", retry_target_chars=4000),
    summary_model=background_model,
)

async def prepare_overview(app, access, ordered_refs, session_id):
    tree = app.runtime.get("summaries", Consolidator)
    return await tree.compact(
        app.engine, access, ordered_refs,
        subject=f"conversation:{session_id}", limit=8, budget=24000,
    )
```

只在后台使用模型时，直接构造 `BestMemory.advanced(summary=SummaryConfig("overview-v1"), summary_model=background_model)`。普通召回使用本地词法通道，摘要模型只在调用 `summaries` 时运行。可通过 `storage_root` 持久化原文和摘要。

独立部署时，后台任务也可以通过 [HTTP 的 `/v1/summaries/compact`](server.md#通过-http-在后台生成摘要) 传入同样的有序引用和预算。将返回的版本交给 `read_evidence_batch` 或 [HTTP 的 `/v1/evidence/batch`](server.md#调用已配置的处理器与视图)，即可按原顺序交付。使用 `recall(..., allowed_refs=frozenset(refs))` 时由召回按查询选择其中的证据。宿主保存版本清单，随后在当次权限下回读。原来源更正或撤回会影响相关摘要版本的可读性。未配置 `summary` 时仍可在 TOML 中独立绑定 `tree.summary`。

### 按交付预算保留多段摘要

下面按原顺序把经历整理为最多 10 段，总正文不超过 48,000 字符。宿主负责预留标题、分隔符或其他格式开销。输入可直接使用同一空间的有序原始来源版本、记忆版本或两者的组合。可直接用 `TreeConsolidator(SummaryConfig("v1", fanout=4, max_input_chars=16000), model)`，也可以像下方一样从具名绑定取出已装配的插件。

```python
from best_memory.plugins.consolidation import Consolidator


async def ordered_notes(app, access, ordered_refs):
    tree = app.runtime.get("summaries", Consolidator)
    refs = await tree.compact(app.engine, access, ordered_refs, limit=10, budget=48000)
    notes = await app.engine.read_evidence_batch(access, refs)
    if tuple(note.ref for note in notes) != refs:
        raise PermissionError("Summary input is no longer readable")
    return notes
```

```mermaid
flowchart TD
    A[有序版本] --> B[批量回读并核验主体]
    B --> C{数量和正文长度均在预算内}
    C -->|是| D[按顺序返回当前版本引用]
    C -->|多个节点超限| E[按相邻位置和模型输入上限分组]
    C -->|只剩一个节点超限| H[按正文预算生成一次短摘要并核验后交付]
    E --> F[生成前复核当前组，复用已有节点，保留落单项]
    F --> G[保存父版本及顺序]
    G --> B
```

`compact` 至少需要一个版本。能直接放下时返回原引用，无需调用模型。每形成一个节点，就检查它和未处理后缀能否一起交付。数量与长度都达标时保留其余完整节点，避免整层重复压缩。若条数已达标而文字仍过长，继续按相邻项合并。每层批量回读，每次生成前再核对该组全部版本和正文。若证据失效，或任一直接或间接来源不允许模型使用，外发前抛出 `PermissionError`。已经发出的请求无法撤回，发布时仍会复核依赖。只需要根节点时调用 `consolidate`，等同于在相同主体下调用 `compact(limit=1)` 后取出唯一版本。第三方继承 Consolidator 时需实现 `compact(self, engine, access, refs, *, limit, budget=None, subject=None)`，按原顺序返回版本元组。保留来源链只能证明可追溯性，交付事实仍需回读原文核对。

TypeScript 的 `compactFrontier` 可设置 `SummaryDeliveryBudget.groupByCharacterBudget`。启用后，每轮同时按条数和待交付字符量确定相邻分组的宽度，上限仍由 `fanout` 和 `maxInputChars` 约束。默认按条数确定分组宽度。

如果单个输入或最终剩下的单个摘要仍超出正文预算，插件在其完整正文能放入 `max_input_chars` 时尝试一次定长摘要。例如 `compact(engine, access, (long_episode,), limit=1, budget=2048)`。短摘要引用该精确父版本，使用相同 `generation`、父版本和目标字符数时可以复用。模型输入越界或生成正文超过目标时抛出 `ValueError`，超长输出不发布。宿主可将超过模型输入上限的原文拆为多个可追溯的版本再提交。

当单条已留存的原始文档超过模型输入预算时，可配置 `SummaryConfig("document-v2", segment_target_chars=1200)`。插件按实际序列化长度和原文边界切分该版本，每段分别生成摘要并保存原文字符区间，再与其他输入按原序合并。每段正文最多 1,200 字符，较小的交付预算或节点上限优先。启用此选项的连接须允许持久保存原文及派生内容，并支持标准字符区间定位。失败后可用同一配置和版本重试，已提交区间可复用。来源撤回后，区间摘要及其所有上层摘要同步失去可读性。

输入须来自同一可读写空间，并且是能够持久派生的不同版本。未显式传入主体时，所有版本的主体须一致，原始来源以 `speaker` 作为主体。每批按输入位置排列，摘要分别保存直接原始版本和上级摘要或记忆的精确版本，无需先将原文复制成经历。未压缩的原始来源以原 `SourceRef` 返回。默认 `fanout=4`，`max_input_chars=16000`。每层按输入顺序分组，先计算 JSON 转义、括号和分隔符的实际长度，达到条数或字符上限即开始下一组。落单节点保留到下一层。若整层没有任何相邻两项能合并，抛出 `ValueError`，宿主可调大预算或先把长正文拆为可追溯的多个版本化片段。子节点各自提交，失败可使用同一 generation 和有序版本重试，已完成节点会复用。模型或摘要规则变化时更换 generation。来源撤回后整棵依赖该来源的子树和上层摘要不再可读。

整理多人会话时，可设置 `subject="conversation:release-handoff"`。宿主负责从可信业务上下文选定同一会话的有序原始版本，并以稳定的会话标识作为主体。模型收到每条直接原文的发言人及已有的发生时间，父记忆按已有正文传递。输入中的持久记忆必须已经属于指定主体。不同主体各自形成和复用摘要节点，来源权限继续按实际读写空间检查。

```python
root = await tree.consolidate(app.engine, access, ordered_turn_refs, subject="conversation:release-handoff")
```

使用旧版 OpenAI 适配器生成过纯文本摘要时，可以用新的 `SummaryConfig.generation` 从原始父版本重建，避免命中旧节点。若为摘要模型配置了 `text_retry_max_tokens`，也应将此策略纳入 generation 的版本管理。旧摘要没有保存模型停止原因，单看正文无法判定是否曾被截断。[模型适配器配置](retrieval.md#区分模型停止和解析失败)

为 `tree.summary` 设置 `retry_target_chars = 4000`，可在模型适配器抛出 `ModelOutputLimitError` 时尝试一次更短的摘要。重试复核原本同一组的精确版本和来源策略，随后重发完整输入。目标字数用于指导模型，完整的中间摘要仍可参与下一层合并。实际交付必须满足调用方的正文预算；需要把最后一条进一步压缩时，正文超过该预算会拒绝发布。传输失败由宿主任务重试，已提交节点可以复用。

需要将后台摘要和精确原文放入同一个上下文时，可用 `SummaryConfig("overview-v1", node_target_chars=1200, retry_target_chars=800)`。每个新生成的节点最多 1,200 字符，单条交付预算更小则按较小值生成。模型超出硬上限或因输出限额截断时，使用更小的重试目标再次提交完整依据。仍超出硬上限时拒绝发布，保留已提交的其他节点。尺寸限制计入节点版本，已经能直接交付的原始版本沿用原引用。

宿主可用 `SummaryConfig("short-turn-v1", guidance="Use at most four short sentences, without headings or bullet points.")` 声明后台摘要写法。可信宿主也可将同一个选项放入配置文件。将此片段加入已有后台模型绑定 `summary_model` 的 TOML，然后用 `BestMemory(config_file=...)` 或 HTTP 服务的 `--config` 加载。

```toml
[bindings.summaries]
plugin_id = "tree.summary"
dependencies = { model = "summary_model" }

[bindings.summaries.options]
generation = "short-turn-v1"
node_target_chars = 800
retry_target_chars = 300
guidance = "Use at most four short sentences, without headings or bullet points."
```

SDK 将 `guidance` 附加在证据和预算指令之后。修改写法后，下一次形成使用不同的摘要引用。相同配置及精确输入仍可复用。原始版本的授权、保留与撤回规则继续生效。

后台形成可在 `SummaryConfig` 或 `tree.summary` 绑定的 `options` 设置 `max_parallel_groups = 2`，默认串行。启用 `segment_target_chars` 后，单条长来源的区间也按该上限分批并行。同层相邻组在交付条数确定超限时可并行形成，达到名额边界后按实际正文判断是否继续。返回引用始终按原文顺序。某个区间或组失败时，已发出的同批工作完成后才返回错误，重试可复用已经提交的节点。并发设置不改变区间边界或摘要版本标识。该参数限制单次 `compact` 的并发，宿主同时整理多个历史时可在模型适配器设置共享请求上限。使用能接受并发调用的 Model，独立配置后台资源。

同一代际的两个后台实例对相同的精确版本及预算形成同一个节点时，后提交的实例会复用已提交的精确版本及正文。每个实例仍可能独立发出形成请求。若当前版本已变化、来源撤回或节点出处不匹配，继续按正常的并发及证据条款处理。自定义 `SemanticStore` 的提交冲突契约为 `best_memory.ports.VersionConflict`。

如果某一整层的任何相邻节点都超出模型输入上限，或最后一个节点的完整正文超出上限，插件抛出 `SummaryInputBudgetError`。其 `refs` 是仍需处理的有序版本，`minimum_input_chars` 是下一步所需的最小 JSON 输入字符数，包含转义和分隔符。宿主可以在确认模型容量后提高 `max_input_chars`，将 `refs` 连同原主体和交付预算继续提交。继续处理时会再次核验权限及版本，从这一层的已提交节点恢复。

在摘要绑定的 `options` 中设置 `"expand_to_budget": True`，可用剩余条数和正文预算展开已经生成的摘要。组装器先尝试覆盖原始来源最多的节点，每次将能完整放下的子节点替换到原位置。调用前已显式选定的输入版本仍作为展开边界。子节点和来源会用当前请求范围回读核验，过程只读取已提交版本，沿用本轮已经形成的摘要。分隔符和标题仍由宿主预留预算。 摘要交付项按输入位置排列。`Evidence.sources` 提供精确来源版本，在混合原文与父摘要的节点中按来源追溯顺序返回。需要按发生顺序复看原文时，按来源的发生时间或宿主记录的会话序号排序。

### 注入相邻分组策略

不提供 `grouping` 时，每层开始时计算一次宽度。可选的 `balanced.groups` 在每组开始前按剩余节点和交付名额重算宽度。以同一层的 31 个等长段落、10 个交付名额为例，若模型输入容得下四段且摘要足够短，固定宽度可形成七组四段并保留三个原段。均衡策略可形成一组四段、九组三段，模型调用从 7 次增至 10 次。实际分组还受到输入字符和提前交付的影响，缓存命中能减少模型调用。需要减少前后段压缩比例差异时可以试用，先在自己的历史上衡量耗时和事实保留率。

下面的例子可在仓库根目录以 `PYTHONPATH=src:examples` 运行。`LocalDigest` 仅用于检查装配，它拼接原文，不会缩短内容。接入时换成自己的 Model，按模型和摘要规则设置 generation。

```python
import asyncio
from best_memory import BestMemory, builtin_registry
from best_memory.plugins.consolidation import SummaryGrouping
from best_memory.runtime import EmptyConfig
from evolution import LocalDigest

class PairGroups(SummaryGrouping):
    """宿主可选择只合并相邻两项。"""

    def width(self, *, remaining, slots, fanout):
        return 2

async def show_grouping(plugin_id):
    registry = builtin_registry()
    registry.add("host.digest", "model", EmptyConfig, lambda cfg: LocalDigest())
    registry.add("host.pairs", "summary_grouping", EmptyConfig, lambda cfg: PairGroups())
    bindings = {
        "digest": {"plugin_id": "host.digest"},
        "groups": {"plugin_id": plugin_id},
        "summaries": {
            "plugin_id": "tree.summary",
            "options": {"generation": "demo-v1", "fanout": 12, "max_input_chars": 180000},
            "dependencies": {"model": "digest", "grouping": "groups"},
        },
    }
    async with BestMemory({"bindings": bindings}, registry, environ={}) as app:
        groups = app.runtime.get("groups", SummaryGrouping)
        print(groups.width(remaining=31, slots=10, fanout=12))
        # 在这里用上面的 ordered_notes(app, access, ordered_refs) 读取摘要。

asyncio.run(show_grouping("balanced.groups"))  # 4
asyncio.run(show_grouping("host.pairs"))       # 2
```

直接构造时使用 `TreeConsolidator(SummaryConfig("demo-v1", fanout=12, max_input_chars=180000), model, grouping=BalancedGrouping())`。这些类型均在 `best_memory.plugins.consolidation`。只改变分组时继承 `SummaryGrouping`，它只收到本层剩余节点数、剩余交付名额和扇出上限。名额可能为零，此时需要先构建中间层。返回值必须是 2 到 fanout 之间的整数，表示下一组的数量上限。框架按序切分并执行预算、依赖、版本及撤回校验，落单节点可以直接上移。需要更换整个聚合算法时才实现 `Consolidator`。

### 记录执行反馈

反馈依赖使用的精确版本和观察来源。对同一执行和同一版本只写一份最终反馈。阶段依次为 RETRIEVED、INJECTED、APPLIED。执行成功不自动证明记忆有效。宿主可通过 `execution.succeeded` 断言分析执行结果，通过 qualifiers.stage 和 reward 分层。宿主提交 `environment_id` 时，执行结果断言包含 `execution_environment` 限定字段。分析或整理插件可用它识别反馈来自哪个环境。只在需要时用单独的 Curator 消费 feedback 生成新建议，避免让技能修订反向依赖自身。可通过 layers 或视图隔离分析记录。更换记录方式时实现 FeedbackRecorder.record。见[按实际使用阶段和执行结果组织技能、失败与修订目标](formation.md#从执行反馈形成技能)。

## 5. 升级与评估

- 允许破坏性变更。旧 SQLite 库可能含固定类型 CHECK。请保留旧库和对应正文，使用新库回放获准保留的来源与修订，再重建检索索引并核对游标。没有原地自动迁移。纯内存实例可重新创建。
- 更新自有 Curator 模型响应，补齐 operation。详见[形成契约](formation.md#跨层形成)。文件后端配合 lexical.bm25 需绑定 files。对只允许临时读取的来源关闭引用、正文、索引和派生留存，配置实时鉴权，控制宿主日志与模型服务。
- 使用相同输入、模型、上下文预算和官方评分。保留旧回执并为新提交建立独立回执。只用开发集选策略，封存留出集。禁止向记忆或反馈写入标准答案、裁判标签和题型。当前代码验收不能证明榜单成绩。
- 新对话与 MemoryAgentBench 回执记录 context_sha256，启用内置流水线的分支还记录 recall_stages。对话报告执行 `python benchmarks/paired_round_report.py receipt.json --baseline BASE --candidate CAND --panels frozen.json`。报告核验题单哈希、分组和有效题量，缺少面板时只作诊断。至少 100 道共同有效题仍需核对完整题单和独立历史数量。

### 怎样判断下一步该改什么

先定位哪一步丢了信息。从 `best_memory` 导入 `RecallTrace`。创建 `trace = RecallTrace()` 并用 `await engine.recall(scope, query, budget, trace=trace)` 记录各阶段数量。计数只能说明数量变化。需要验证某个事实是否仍在时，使用经过批准的开发样本，在模型调用结束后单独检查证据链、原文区间和生成结果。生产链路不接收标准答案。

| 观察到的现象 | 可调整的部分 | 仅靠这些调整无法解决的限制 |
| --- | --- | --- |
| 问题所需来源无法按版本读回 | 核对 [ReadScope](views.md#本次请求的读取范围)、连接、版本、撤回和索引游标 | 宿主未授权、原文被删除且禁止留存时，检索器不能恢复该内容。跨请求使用需要来源仍可回读或允许派生 |
| 可以直读，召回候选里没有 | 通过 `Retriever` 增加互补通道，检查融合、分块、名额和补查。来源有结构化键时优先尝试[事实路径](#沿结构化关系查完整证据链) | 排序和最终筛选只能处理到达这一步的候选。结构化路径也需要上游有可连接的主体和关系 |
| 候选包含依据，组合时被丢弃 | 逐步比较 `PassageFilter`、`SpanSelector`、`EvidenceComposer` 前后的连续区间，检查缺失的中间关系 | 固定字符或 token 上限无法容纳所有必要原文时，须另测分轮读取或可追溯的摘要，单纯增加候选数会加剧竞争 |
| 证据齐全但回答失败 | 核对来源顺序、同名主体、时间、冲突和终止原因。固定证据复测回答和裁判，隔离模型波动 | 召回不能保证模型推理正确，也无法修正官方评分协议的格式差异。更换模型或生成上限后须另立对照 |
| 开发集有效，留出结果不稳定 | 在没参与选型的历史、场景或表上复验。每个正式对照至少 100 个有效配对，并报告独立分组数 | 同一历史的 100 个问题只覆盖一份历史。更换题号无法消除共享历史，也不能复现闭源产品的索引和线上时延 |

**决定是否启用反馈补查**。在[多跳 32K 的配对复测](../../benchmarks/memoryagentbench-link-expansion-dev-report.md#首轮共享的反馈补查实测)中，对照有 66 题的候选出现参考文字、45 题交付时仍出现、23 题答对。参考文字只是诊断线索，完整的推理依据可能需要多个片段。反馈补查把正确数提高到 24，单跳持平。此结果不足以支持全局开启。需要时可按[示例](retrieval.md#用首轮选择补查关联证据)为特定宿主绑定，先验证新历史上的收益及额外调用成本。
