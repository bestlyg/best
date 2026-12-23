# 让来源形成经历、知识和技能

具名 `curate.processor` 的可选依赖 `related` 接受 `Retriever`，定位同空间的候选记忆版本。默认词法检索只查询已形成的记录，按 Curator 声明的语义层均分候选预算。内置 `EvidenceCurator` 分别为同层依据和目标层的可修订记录保留名额。可通过 `related` 指定自带排序的检索器，例如 SQLite 的 `sqlite.fts`。候选在交给整理器前须通过来源链和使用限制核验。

默认 BestMemory 只保存并召回原始来源。形成能力通过 `best_memory.plugins.formation` 单独装配，核心只认识具名的 `SpaceProcessor` 和通用事务。

| 子模块 | 接入点 |
| --- | --- |
| `formation.contracts` | 继承 `Reviewer`、`Curator` 或批量契约，自定义形成和整理 |
| `formation.reviewers`、`formation.curators` | 从原始来源写经历、从父记忆整理派生证据的官方实现 |
| `formation.processors` | 将形成器、整理器绑定到空间变更消费，按原子事务提交修订和进度 |
| `formation.registry` | 具名配置和官方形成插件注册入口 |

批量整理的 `curate.processor` 可以注入 `revision_selector`。第三方继承 `formation.contracts.RevisionSelector` 并返回同一组提案中保留的引用。可复核的提案以本组父版本为完整依据，处理器在模型复核前重新检查这些版本及其来源。参见[画像复核接入](advanced.md#发布前复核关系)。

```mermaid
flowchart LR
    A[来源变更] --> B[核心变更日志]
    B --> C[ReviewProcessor]
    C --> D[Reviewer]
    D --> E[核心原子发布与游标]
    E --> F[CurateProcessor]
    F --> G[Curator]
    G --> E
```

## 启用官方形成插件

每个策略实例和执行实例分别绑定，多个 reviewer 可以共享存储或模型。以下配置启用即时经历形成。使用构造参数、环境 JSON 或 TOML 均可传入同形的配置。

```python
from best_memory import BestMemory

formation = {
    "bindings": {
        "episode": {"plugin_id": "episode.review", "dependencies": {"store": "store"}},
        "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "episode"}},
    },
    "processors": ["review"],
    "eager_processors": ["review"],
}
# async with BestMemory(formation) as runtime:
#     receipts = await runtime.engine.observe(access, space, sources)
```

直接构造等价于 `MemoryEngine(store, processors={"review": ReviewProcessor(EpisodeReviewer(store))}, eager_processors=("review",), ...)`。使用简便工厂 `create_memory(formation=True)` 可启用官方经历插件；传入模型 `create_memory(model=model, formation=True)` 还会注册模型 Reviewer 与名为 evidence 的 Curator。

```python
from best_memory import create_memory, WaitFor
async with create_memory(formation=True, model=model) as memory:
    await memory.observe(access, space, sources, processors=["episode", "evidence"],
                         wait_for=WaitFor.INDEXED)
```

`observe` 的 processors 是本次等待的有序具名实例集合，省略时使用 eager_processors。ACCEPTED 只提交来源；PUBLISHED 等待指定处理器；INDEXED 在此基础上等待索引处理到本次返回的最后一个提交序号，包括本次处理器提交的派生记录。后来提交的来源可由后续索引调用处理。自定义召回策略通过 `sync_index(..., through_seq=...)` 接收该序号。宿主显式调用 `engine.sync_index(access, space)` 时同步待处理变更。若写入侧要先交付原文、后台再做形成，可以使用 `wait_for=WaitFor.INDEXED, processors=()`。可先提交来源，再调用 `await engine.run_processor(access, space, "review")`。同一处理器的消费标识是 `processor:<实例名>`。

对于交互式写入，可用 `WaitFor.ACCEPTED` 提交来源，并在宿主授权的空间内用 `on_change` 调度形成。把 `index.processor` 作为独立任务，可在派生形成期间同步原文索引，派生发布后再推进索引。形成和索引均由各自的持久化消费进度追踪。通过 `engine.status(access, space, receipt.operation_id)` 可检查指定写入是否已被各任务处理。

`interval.scheduler` 的默认关闭方式会等待在途任务。私有化服务有退出时限或需要保存一份观测截面时，可配置 `cancel_on_close = true`，停止调度并取消尚在执行的任务。已提交的来源和修订仍可用。下次用同一持久化数据库和消费标识启动时，从已提交的消费进度继续。自定义处理器应将变更和进度放进同一事务；外部副作用需自行支持安全重试。

## 从对话形成语义事件与场景

`semantic.episode.review` 消费当前可派生的来源版本。宿主在 `Source.locator` 提供同一会话内连续且唯一的整数 `ordinal` 和 `session`，把发言方和时间放入 `speaker`、`occurred_at`。每批内先按会话、序号和字符预算分组，再由模型判断话题边界并形成带引文的事件。每个事件绑定全部成员的来源版本。引用可用 `engine.read_evidence(access, ref)` 回读，旧版本在成员更正或撤回后失效。

`semantic.scene.curate` 整理同空间、同事件主体的当前事件。时间窗和词面重叠用于提出候选，模型只决定最匹配的候选能否合并。场景记录保留成员的精确事件版本。可选的 `semantic.scene.expand` 从命中的事件或引用的原文发现相关成员，再交给召回流水线核验和组装。`allowed_refs` 与请求空间对场景、成员及成员的原始来源同时生效。扩展提案以 `Expansion.via` 绑定场景版本，核心在最终交付时复核它的完整来源链。来源处理政策同样作用于事件形成和场景整理。

```mermaid
sequenceDiagram
    participant H as 宿主
    participant M as BestMemory
    participant R as 语义事件 Reviewer
    participant C as 场景 Curator
    participant E as 场景 Expander
    H->>M: 提交来源与会话次序
    M->>R: 提供可派生的当前来源
    R-->>M: 提议事件、精确引文与来源版本
    M->>C: 提供新事件及邻近候选场景
    C-->>M: 发布场景版本与成员索引
    H->>M: 提交查询、读取范围与预算
    M->>E: 提供已核验的原文或事件命中
    E-->>M: 按场景版本补充成员候选
    M-->>H: 复核完整来源链并在预算内交付
```

从高级版加装时可直接复用仓库示例。下面的 `embedding`、`model`、`access`、`space` 和 `sources` 由宿主提供，`config_file` 可传入 TOML 文件路径。

```python
from best_memory import WaitFor
from examples.evaluation_candidate import semantic_scenes

async with semantic_scenes(embedding=embedding, model=model, config_file=None) as app:
    await app.engine.observe(access, space, sources, wait_for=WaitFor.INDEXED)
    result = await app.engine.recall(access, "上次交付讨论确定了什么？", 12000)
```

装配顺序为 Advanced 自带的 `profile`、`semantic_events`、`scene_repair`、`scenes`。即时处理用 `PUBLISHED` 或 `INDEXED`，也可用 `ACCEPTED` 批量提交后按相同顺序运行处理器。默认实验装配以一次消费批次为事件分段边界。`semantic.scene.repair` 在来源或事件换版时重建仍有效的场景成员和索引；没有有效成员时撤回场景。修复阶段只使用原场景已存在的当前有效经历，无模型调用。若来源提供方返回 `ReadStatus.UNAVAILABLE`，本批修复失败，消费进度停在上次提交处。连接恢复后再次运行处理器可以用同一事件重新修复。在线召回继续略过当前不可用的证据。新的经历仍由 `scenes` 按主题和时间决定是否纳入修复后的场景。

单独关闭分段时可给宿主工厂传以下 TOML。仅隔离场景阶段时则设置 `eager_processors = ["profile", "semantic_events"]`，并将 `[bindings.recall.dependencies]` 下的 `expanders` 设为 `[]`。同一例子可以在统一评估入口通过 `--candidate-factory examples.evaluation_candidate:semantic_scenes --candidate-config memory.toml` 加载。

```toml
[bindings.semantic.options]
detect_boundaries = false
```

可通过 `bindings.semantic.options.batch_chars` 配置形成字符预算，`bindings.clusters.options` 配置候选时间窗 `max_gap_seconds`、重叠阈值 `min_overlap` 和场景容量 `max_members`。`bindings.related_events.options` 的 `max_anchors`、`scenes_per_anchor`、`max_members` 限制精确版本的锚点数、每个锚点的场景候选数与最终可补查的成员数。场景发布时在语义库存入锚点断言，召回可以按版本查索引，无需枚举空间中的记忆。

如果一个话题横跨多个发言人或会话，宿主可在 `Source.locator` 提供稳定的会话组标识。例如将同一持续会话的消息统一写入 `conversation_group`，再配置事件 Reviewer。

```toml
[bindings.semantic.options]
scene_group_locator_key = "conversation_group"
```

同一事件的全部来源声明相同标识时，事件会记录该会话组。场景整理按组匹配候选，并继续检查主题、时间窗口和模型复核的冲突情况。具有会话组的事件与未分组事件分别整理。未配置的历史按主体匹配。合并时保留场景的原主体，参与者的个人画像仍依据自己的原话形成。宿主应使用可信渠道或业务会话标识，权限继续由请求作用域决定。

应用可以把场景补查的输出切到引用过的原话。原话用精确版本回读、参与正常排序和预算组装，并由核心在交付时再校验场景和全部成员版本。原话可以按已有的来源片段策略投影。`max_members` 同样限定单次补查的原文引用数。

```toml
[bindings.related_events.options]
target = "source"
```

设置 `target = "quote"` 可只补查事件已登记的引用区间。核心从已核验的场景成员读取坐标，按引用版本投影，再执行常规的来源策略和预算校验。没有可见字符区间的候选会被跳过。若希望先完成原选材，再将引文追加到剩余预算，可以将同一插件只绑定为 `delivery_expander`。

```toml
[bindings.related_events.options]
target = "quote"

[bindings.recall.dependencies]
expanders = []
delivery_expander = "related_events"
```

场景可用于补查并省略摘要交付。保留召回扩展，在宿主 TOML 将 `[bindings.composer.options.layer_limits]` 下的 `semantic_scene` 设为 `0`。该设置只影响组装，场景形成及版本索引继续工作。控制形成并发时，可在 `[bindings.semantic_events.options]` 设置 `max_parallel_groups`，并按模型服务容量选择值。

### 用原话作为语义事件正文

需要保留发言归属和原始限定条件时，将事件 Reviewer 的 `body` 设为 `"quotes"`。每个事件以通过精确校验的连续引文作正文，按来源顺序保留发言人和已知时间。相接或重叠的引文合并，间隔内容不写入。标题仍来自同一份形成提案，可用于检索。正文、时间和发言人可追溯到同一批来源版本。缺省值 `"summary"` 使用概述正文。

```toml
[bindings.semantic.options]
body = "quotes"
```

Python 构造实例时可将同一设置合入 `EngineConfig`，对应的绑定选项为 `{"bindings": {"semantic": {"options": {"body": "quotes"}}}}`。两种正文使用相同的 Reviewer 请求，召回阶段无需新调用。取回事件时仍按请求范围、全部原始成员版本及使用限制校验，之后参与常规排序和预算。这个设置作用于后台形成。要比较两种表示，请用同一批来源和形成响应，在各自的存储根中重建事件。

### 从编号原文段形成语义事件

在 `[bindings.semantic.options]` 设置 `citation_mode = "segment"`。普通事件提案按来源编号及该来源内的段落编号引用。SDK 按句界和换行生成段落坐标，保留如 `A. Mina Chen` 和 `J. R. Lowe` 的人名首字母。逐条核验编号后从原始版本恢复对应字符。重复句子仍能指到确切位置。无效编号会使对应事件提案被拒绝。使用限制请求继续提交逐字原话，沿用原有校验。

该选项也适用于 `batch.model.review`。Python 配置可传入 `{"bindings": {"semantic": {"options": {"citation_mode": "segment"}}}}`。段落模式保存精确区间，适合需要回读或补充原话的装配。默认 `"quote"`，由模型提交逐字引文。

`semantic.episode.review`、`batch.model.review` 和 `request.criteria.review` 支持 `truncation_split_depth = 1`。提案响应触及模型输出上限时，SDK 优先按消息拆分。只有一份原文时，在已提供的正文内靠近中点选择句界或词界，分别重试。每次外发前重新核验完整来源的版本及权限，引用坐标以完整原文为准。两半完成后才提交本批及消费进度，仍然截断则保留原进度等待重试。任一半发现使用限制时，该版本只提交限制。语义事件将两半的证据合入同一个事件，批量 Reviewer 保留可以独立检索的笔记。默认深度为 0。

### 保留对话中的提议和明确回应

在 `semantic.episode.review` 的绑定选项设置 `decision_roles = ["assistant", "user"]`。Python 可传入 `SemanticEpisodeConfig(decision_roles=("assistant", "user"))`。顺序是提议方、回应方，取值必须与可信连接器写入的 `Source.speaker` 一致。常规复核在同一语义段内处理会话、序号及角色匹配的相邻发言。此选项增加后台模型调用，默认关闭，也可单独启用。

复核会提出明确的接受、拒绝或附条件回应。每项要求能在对应的提议及回应版本各回切一段唯一连续原话。事件正文按角色展示两段引文，`episode.decision` 声明保留分类和两段引用的版本与坐标。分类由模型提出，原话用于核验回应所指的对象和条件。含使用限制记录的段落跳过这一步；来源版本、授权及策略在模型外发前与交付时照常核验。更正任一依赖来源后，旧事件随该精确版本失去可见性。

如需让同一语义段里的明确回应独立检索，在 Reviewer 的选项里同时设置 `decision_storage = "standalone"`。Python 可使用 `SemanticEpisodeConfig(decision_roles=("assistant", "user"), decision_storage="standalone")`。每对通过复核的发言形成一条短经历，只保存决定类型、两端原话及精确来源版本。普通事件仍单独形成。其他发言更正不会使这条决定失效，两端任一版本更正或撤回仍使旧决定停止交付。端点版本未变时复用已有记录。默认 `"embedded"` 继续把决定记录放在所属事件中。这个选项也可用于窗口处理器的普通语义段，跨窗口回应继续由 `boundary_decisions` 单独处理。

语义事件 Reviewer 仍可从历史形成使用限制。当读取范围存在生效限制时，SDK 需要宿主配置 [使用限制判定策略](retrieval.md#使用限制与模型输入) 才能交付获准的候选。接入时可设置顶层 `eligibility = "usage_limits"`，并把 `usage_limits` 绑定到宿主提供的策略，例如 `model.eligibility`。来源禁止外发时使用宿主可在本地确定性执行的策略。

对已形成的历史启用此项时，已有事件保留其当前版本。窗口处理器会复用成员版本未变的事件。需要给存量历史补作复核时，可以在独立存储根中重新形成，先检查事件和场景的实际产物再切换。新形成的段落按当前配置处理，语义段和序号窗口两侧的发言各自保留原文。

使用 `semantic.window.processor` 时，可在该处理器的 `options` 另设 `boundary_decisions = true`，并在 Reviewer 配置 `decision_roles`。处理器额外检查窗口末位及后一窗口首位。两条发言需处于同一个连接和会话，序号唯一且连续，角色符合配置，正文同在 Reviewer 字符预算内。处理器先检查这两条发言是否形成使用限制；通过后才复核明确回应。已有的事件分段保持原样，只将通过复核的跨窗口决定写成单独事件，保存两份原文各自的版本及精确引文。

启用后，窗口首位来源新增、换版、移动或撤回也会重算前一个窗口的决定。仅后一窗口发生变化时，前一窗口保留已有的普通事件和版本，只读取交界处的来源并复核该决定。前一窗口有来源更正时仍会重新切分。任一端失效时，旧决定停止交付。既有消费游标已经越过的窗口需要按前述方式从来源重新形成。参数缺省关闭，支持 Python 配置及 TOML。

### 复核语义事件的适用条件

在 `[bindings.semantic.options]` 设置 `review_citations = true`，可在事件初次形成后，再检查同一段交互中的条件、例外及更正。复核前再次检查原始版本与模型可见范围。已识别出使用限制的事件段不进行这次复核。模型最多提议三段新增引文，只能选择本段来源中的连续原话。应用可以用 Python 传入相同的 `{"bindings": {"semantic": {"options": {"review_citations": True}}}}`。

SDK 核对引文在相应版本中的唯一位置。概述模式将通过校验的补充引文连同说话人和已知时间附在概述后，引文模式合并原有和新增的来源区间。原概述文本保留，复核模型不会改写事实或撤回声明。换版和撤回沿用全部来源成员的校验。复核增加的是形成时的调用，适合在后台处理。缺省关闭。

### 逐条写入时重新形成受影响的窗口

需要在多次写入之间维护语义事件时，给示例工厂传入以下 TOML。宿主提供稳定的 `session` 和会话内 `ordinal`。处理器按来源连接、会话及 `ordinal // size` 确定窗口，用当前可派生版本重新分段、发布修订并撤回已消失的事件。来源更正或移动时同时处理新旧位置。缺号和有歧义的重复序号会隔开分段，原文仍可按来源策略单独回读。该模式的边界限于单个位置窗口和 Reviewer 的字符预算。

```toml
[bindings.semantic_events]
plugin_id = "semantic.window.processor"
dependencies = { reviewer = "semantic" }
options = { size = 32 }
```

`INDEXED` 和 `PUBLISHED` 可在写入时等待更新。批量写入可先用 `ACCEPTED`，再调用 `run_processor` 或按宿主日程执行，减少对同一窗口的模型调用。选择 `size` 后在同一个处理器实例中保持该值，变更分区应从来源在新装配上重新形成。该可选模式的测试和评估应与批量装配分别记录。

### 形成场景范围内的画像线索

`semantic.scene.profile` 只使用与当前场景主体身份一致、已经持久化且获准用于模型的原话。显式自述沿用 `profile.review` 的事实记录。此插件用 `profile_inference` 发布假设，要求至少两个不同会话中都有可定位的支持引文。`profile_state` 用于临时状态，依据有时间的原话及模型提议的起止点维护有效区间。引擎在区间内回读，配置的 `temporary_seconds` 限制从最近的支持观测起算的最晚失效时间。起止点无法确定时保留原始对话。两类都记录适用条件和已引用的反证，存在反证时标记 `contested`。它们不会进入 `FactReader` 的事实查询，场景或所依赖的原文版本失效时也停止召回。

示例工厂中可按需执行 `app.engine.run_processor(access, space, "scene_profile")`。即时形成时传下列 TOML。应用可配置用作稳定参与者身份的 `participant_locator_key`。缺省使用来源的 `speaker`。

`max_chars` 限制单次形成读取的原话字符数。可选原话均有 `Source.occurred_at` 时，处理器优先选较新的观测，再按时间顺序交给模型。同一时间沿用场景成员和来源的原顺序。缺少观测时间时沿用原顺序选材。宿主补录历史时应提供事件实际发生时间。

```toml
eager_processors = ["profile", "semantic_events", "scene_repair", "scenes", "scene_profile"]

[bindings.scene_assessment.options]
max_chars = 12000
temporary_seconds = 604800
```

## 映射结构化来源行

如果来源已经提供表行或结构化接口，使用可选的 `fact.row.review`，无需让模型重新抽取。宿主将一行序列化为一个来源版本。内置示例使用 InMemory 和 inline，在真实接入中替换为允许派生的连接，按业务主键构造稳定的 source_id。

```python
import asyncio
import json
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef
from best_memory.plugins.facts.reader import FactReader

async def demo():
    space = SpaceRef("demo", "reports")
    spaces = frozenset({space})
    access = AccessContext("demo", "operator", spaces, spaces)
    config = {
        "bindings": {
            "rows": {"plugin_id": "fact.row.review", "dependencies": {"store": "store"},
                     "options": {"connection_id": "inline", "subject_field": "id",
                                 "predicates": {"manager_id": "manager", "office": "location"}}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "rows"}},
            "resolve": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
        },
        "processors": ["review"], "eager_processors": ["review"],
    }
    async with BestMemory(config, environ={}) as app:
        rows = [{"id": "Mira", "manager_id": "Lin", "office": "West"},
                {"id": "Lin", "manager_id": None, "office": "East"}]
        sources = [Source(SourceRef(space, "inline", row["id"], "1"), {}, "hr", None,
                          json.dumps(row)) for row in rows]
        await app.engine.observe(access, space, sources)
        reader = app.runtime.get("facts", FactReader)
        path, = await reader.paths(app.engine, access, "Mira", ("manager", "location"))
        print([hit.text for hit in path])

asyncio.run(demo())
```

这段代码依次返回 Mira 的负责人 Lin 和 Lin 的办公地点 East。直接构造时可从 `best_memory.plugins.facts.row_review` 导入 RowFactConfig、RowFactReviewer，使用 `ReviewProcessor(RowFactReviewer(RowFactConfig("inline", "id", {"office": "location"}), store))`。调度与其他 Reviewer 相同。

- 单个实例只消费一个 connection_id。选用仅提供同一行结构的连接，避免把自由文本发给这个实例。它消费 observe 已登记且允许保留原文和派生内容的来源。结构化字段也属于原文。实时查询结果不会自动进入形成流程。只允许短期使用的数据不能进入此流程。
- 主体为非空字符串，字段名映射到互不重复的谓词。每个版本都提供完整 JSON 对象，缺字段或重复顶层键会拒绝该行，显式 null 是有效值。额外字段不会生成事实。来源字段可能原样写入派生记忆，宿主应先筛除不允许保留的字段。
- 来源提供方声明 `start_char` 和 `end_char` 字符区间契约时，可在 `options` 中设置 `"cite_fields": True`。事实引用使用当前来源版本中覆盖主体、断言字段、声明条件和有效期的最短连续区间。字段不相邻时，区间包括两者之间的原文。读取 `FactEvidence.source_selectors` 取得坐标，也可配置 [`source.lineage` 按引文展开](retrieval.md#按引文展开来源)。交付前沿用本次范围校验。默认沿用整行来源引用，可接入只支持整行回读的提供方。
- 空间内由连接、来源 ID 和谓词共同定位事实。相同连接与谓词只能有一个负责写入的映射。行版本更新会同时更新所有映射字段的依据，撤回会发布相应的撤回版本。映射调整不会自动回填旧行或删除旧谓词。
- 一行的修订和消费进度原子提交。非法行的来源已经被接收，消费停在该事件之前。提交同一来源的正确新版本再执行处理器，旧版本因已非当前而跳过，成功后才消费新版本。查看[路径查询与冲突处理](evolution.md#沿结构化关系查完整证据链)。

### 让偏好在不同条件下独立演化

将 `fact.row.review` 的 `options` 配置为如下结构，并沿用上一节的 `review.processor`。需要按业务时间保留各条件内的最新值时，将解析器设为 `fact.latest`，设置 `predicates=["format"]`。

```python
options = {
    "connection_id": "inline",
    "subject_field": "person",
    "predicates": {"preferred_format": "format"},
    "condition_fields": ["channel", "purpose"],
    "valid_from_field": "starts_at",
}
row = {"person": "Alice", "preferred_format": "PDF", "channel": "mail",
       "purpose": "invoice", "starts_at": "2026-12-01T00:00:00Z"}
```

每个配置的条件列必须是非空字符串。一个独立生效事件分配一个来源 ID，修正同一事件使用相同 ID 的新版本。SDK 只读取已声明的条件列。允许省略 `condition_fields`，此时该映射形成通用事实。形成后调用 `FactReader.query(..., context={"channel": "mail", "purpose": "invoice"})` 查看适用的版本与出处。详见[字面匹配和冲突策略](evolution.md#按适用条件查询事实)。

### 业务生效时间和迟到的更正

把每条独立事件写成一个 `source_id`，使用字段指定业务时间。下面把新任负责人先写入，再写入较早生效的调任。两者到达顺序与业务生效顺序不同。

```python
import asyncio
import json
from datetime import UTC, datetime
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef
from best_memory.plugins.facts.reader import FactReader

async def read_assignments():
    space = SpaceRef("demo", "ops")
    access = AccessContext("demo", "editor", {space}, {space})
    config = {
        "bindings": {
            "assignments": {
                "plugin_id": "fact.row.review",
                "dependencies": {"store": "store"},
                "options": {"connection_id": "inline", "subject_field": "project",
                            "predicates": {"lead": "owner"},
                            "valid_from_field": "start", "valid_until_field": "end"},
            },
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "assignments"}},
            "single": {"plugin_id": "fact.latest", "options": {"predicates": ["owner"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "single"}},
        },
        "processors": ["review"], "eager_processors": ["review"],
    }
    async with BestMemory(config, environ={}) as app:
        def event(key, lead, start, end=None):
            body = json.dumps({"project": "Atlas", "lead": lead, "start": start, "end": end})
            return Source(SourceRef(space, "inline", key, "1"), {}, "hr", None, body)

        await app.engine.observe(access, space, [
            event("first", "Lin", "2024-01-01T00:00:00Z"),
            event("new", "Jia", "2024-03-01T08:00:00+08:00"),
            event("late", "Kai", "2024-02-01T00:00:00Z"),
            event("temporary", "Mo", "2024-03-10T00:00:00Z", "2024-03-12T00:00:00Z"),
        ])
        reader = app.runtime.get("facts", FactReader)
        for month, day in [(2, 2), (3, 1), (3, 10), (3, 12)]:
            when = datetime(2024, month, day, tzinfo=UTC)
            hits = await reader.query(app.engine, access, "Atlas", "owner", valid_at=when)
            print([item.sources[0].source_id for item in hits])

asyncio.run(read_assignments())
```

依次得到 `late`、`new`、`temporary`、`new`。只配置起点或终点也可以。配置过的列必须存在，非空值须为带时区的 ISO 8601 字符串，JSON 的 `null` 表示该端无界。终点必须晚于起点。时间只在 `[start, end)` 生效。临时值结束后可恢复仍有效的前值。若前值已永久失效，应显式关闭其有效期。

同一行的纠错应保留 `source_id` 并递增来源版本。这样当前查询只用新版本，按 `valid_at` 查询旧日期不会自动恢复旧版本。重建某次提交当时已知的信息需要 `known_at`，撤回仍优先。见[单值和多值的冲突策略](evolution.md#单值和多值的冲突策略)。

## 从文本抽取带引文的事实

`fact.model.review` 适合有明确主体和关系的文本，连接需支持以 `start_char` 和 `end_char` 定位原文。下面的函数接收宿主实现的异步 `Model`，也可以传入 `OpenAIModel(client, model_name)`。模型和凭据归宿主管理。没有注册插件时，`BestMemory()` 不会请求模型。

```python
from datetime import UTC, datetime
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.plugins.facts.reader import FactReader
from best_memory.runtime import EmptyConfig

async def read_text_facts(model):
    space = SpaceRef("demo", "operations")
    access = AccessContext("demo", "editor", {space}, {space})
    registry = builtin_registry()
    registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
    config = {
        "bindings": {
            "chat": {"plugin_id": "host.chat"},
            "relations": {
                "plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                "options": {"connection_id": "inline", "predicates": ["owner", "city"],
                            "use_occurred_at": True},
            },
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "relations"}},
            "resolve": {"plugin_id": "fact.latest", "options": {"predicates": ["owner", "city"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
        },
        "processors": ["review"], "eager_processors": ["review"],
    }
    async with BestMemory(config, registry, environ={}) as app:
        at = datetime(2024, 1, 1, tzinfo=UTC)
        await app.engine.observe(access, space, [
            Source(SourceRef(space, "inline", "a", "1"), {}, "", at, "The owner of Atlas is Mira."),
            Source(SourceRef(space, "inline", "b", "1"), {}, "", at, "Mira works in Paris."),
        ])
        facts = app.runtime.get("facts", FactReader)
        chains = await facts.paths(app.engine, access, "Atlas", ("owner", "city"), valid_at=at)
        for chain in chains:
            for hit in chain:
                for selector in hit.source_selectors:
                    raw = await app.engine.read_evidence(access, selector.source)
                    if raw is not None:
                        span = selector.locator
                        print(hit.text, raw.text[span["start_char"]:span["end_char"]])
        return chains
```

- 每条来源独立抽取。默认提交主体、谓词、值和逐字引文。没有发言人的文档将 `speaker` 设为空字符串，事实主体来自引文中的具名实体。绑定了 `subjects` 时，来源能否参与形成及主体归属由该解析器确定。SDK 核对引文在来源中的唯一位置，以及主体、值、键和适用条件在引文中的原文位置。按内置分词检查两端边界，例如源文中的 `JoAnn` 和 `PDFX` 不能作为 `Ann` 和 `PDF` 的依据，截断词语的引文也会被丢弃。结构错误会中止消费并保留原游标。关键决策仍需核对引文与所提关系是否一致。
- 模型提取和表行映射均将已有的来源时间保存在事实的 `occurred_at`，供展示与排序。模型提取的 `use_occurred_at` 默认关闭。只有来源时间确实表示业务生效开始时间才开启，此时同一时间也写入 `valid_from`，来源缺少时间会报错。表行事实的有效期由映射的业务列提供。模型提取的值默认保留原文字符串，按项提取时键和值都来自原文。
- 同一来源版本下相同的主体、谓词、可选的键、值和条件只产生一条事实。换版时新提案绑定新来源版本，依赖旧版本的记录退出当前读取，即使新文本没有提取到事实。撤回不调用模型。
- `Evidence.spans` 定位交付正文，`Evidence.source_selectors` 定位直接依据。白名单仅包含派生记录时不会返回其来源片段定位。再次读取原文应沿用请求范围、白名单和查询条件。历史版本还需按原授权使用历史回读。读取期间发生变更可能得到空结果。

### 用相邻引文核实指代主体

可以在 `fact.model.review` 启用 `resolve_adjacent_subjects`。例如 `Mira manages Atlas. She works in Oslo.` 的第二句直接写明工作地点，紧邻前句给出 `She` 所指的实名。Reviewer 先照常形成事实，再运行相邻主体提取和交叉复核，追加通过校验的记录。事实的关系、取值、条件和有效时间均须来自陈述所在的引文，前段只用于确认主体。

在已有的事实 Reviewer 选项中加入以下三个字段。

```toml
[bindings.relations.options]
connection_id = "inline"
predicates = ["owner", "city"]
citation_mode = "segment"
confirm_grounding = true
resolve_adjacent_subjects = true
batch_chars = 16000
```

Python 配置可使用 `ModelFactConfig(..., citation_mode="segment", confirm_grounding=True, resolve_adjacent_subjects=True)`。每条追加事实带两处精确坐标。两处可以位于同一来源版本，也可以位于同一批次中同连接、同会话标识、序号相邻且发言人一致的两个版本。跨事件处理批次或长文窗口时，只在各批实际送入的范围内查找前一段。启用此选项时，主体由原文实名确认，不能同时绑定以宿主身份为事实主体的 `subjects` 解析器。

模型提案分别提供实际出现的主体词和前段实名。代码校验两个字面量的位置，复核阶段遇到多个可能对象或把群体错配给一人时弃权。任何一处依据被撤回，派生事实都会退出当前交付。两个形成阶段共用现有的消费批次和提交边界。建议在后台调度处理器，并按场景实测触发率及引文质量。[形成与答题诊断](../../benchmarks/fact-evolution.md#按相邻引文核实事实主体)

### 从明确更正中提取旧值

在 `fact.model.review` 的 `options` 中设置 `extract_corrections = true` 和 `use_occurred_at = true`，也可传给 `ModelFactConfig`。适用于来源时间就是业务生效时间的文字，例如「Atlas 的周报格式由 PDF 改为 CSV」。模型在同一条原文中提交现值、可确认被更正的旧值和逐字引文。SDK 核对新旧两个值都在该引文内。只找到现值时，按普通事实处理。旧值、现值及更正关系需要逐条核验的业务也可直接发布带精确 `FactLink` 的 `MemoryAtom`。

`fact.corrections` 和 `fact.latest` 在读取时应用这个旧值，匹配范围限于同空间、同主体、同谓词、同适用条件、同项目键且更早生效的事实。旧记录仍可按原日期读出，撤回更正来源时重新计算现值，后来再次采用旧值的单独声明也可读取。普通召回须显式[启用组装器](evolution.md#在召回组装时解析已入选候选的事实冲突)。这项形成选项缺省关闭。它依据同一条来源中明示的新旧值。需要结合两条消息理解的更正可使用[跨来源事实整理](#从不同来源中的两条事实形成显式更正)。

#### 单独提取更正并保留普通事实

当同一次抽取会漏掉普通事实时，在同一个 Reviewer 中同时设置 `extract_corrections = true` 与 `separate_correction_pass = true`。Python 装配传入 `ModelFactConfig(..., extract_corrections=True, separate_correction_pass=True)`，TOML 在同一 `options` 表加入两个字段。两次调用使用相同的来源、窗口和授权校验。第一轮按普通规则提取，第二轮仅采用能核实新旧值的提案。

合并以同一来源版本、主体、谓词、规范值、适用条件及生效区间为准。匹配的普通记录由带更正依据的记录替换，其余普通事实保留。不同条件、项目或来源的证据分别保留。两个阶段在同一消费批次原子提交，第二阶段失败会保留本批原消费进度，便于重试。该选项默认关闭，可在后台执行额外的形成调用。

#### 用业务词表归并同一事实值

当同一谓词的值有受控写法时，可配置 `value_aliases`。例如周报的原文把旧格式写作 `PDF report format`，更正通知写作 `PDF`。宿主确认两种写法等价后，在事实提取绑定中配置映射。

```toml
[bindings.relations.options.value_aliases.format]
"PDF report format" = "PDF"
"comma-separated values" = "CSV"
```

Python 的 `ModelFactConfig` 接收同结构的 `value_aliases={"format": {"PDF report format": "PDF"}}`。SDK 先独立核对现值、旧值和精确引文，再把两值按谓词映射到规范值。映射按原写法精确匹配，未列出的值保留原样。规范值可用于比较和返回，原文及其坐标仍供逐字回查。配置允许多种写法指向同一规范值，拒绝多级跳转。

### 从不同来源中的两条事实形成显式更正

先用事实 Reviewer 或宿主写入带原文区间、主体、谓词和生效时间的单断言事实，再通过 `curate.processor` 运行 `fact.corrections.curate`。较新的事实与同空间、同主体、同谓词和同适用条件的先前事实比较。整理器只依据两个独立原文版本，并要求模型指出新原话中明确表达勘误的逐字片段。带引文的提案还要经过第二次复核，确认新原话明确替代旧值且适用范围相同。仅时间更晚、条件例外或允许并存的值继续独立保存。

```toml
[bindings.correction_curator]
plugin_id = "fact.corrections.curate"
options.max_quote_chars = 8000
dependencies = { store = "store", model = "model" }

[bindings.correction_formation]
plugin_id = "curate.processor"
dependencies = { curator = "correction_curator" }
```

把 `correction_formation` 加入现有 `processors`，从 SDK 调用 `await app.engine.run_processor(access, space, "correction_formation")`，或交给已配置的后台调度。整理发布一个带 `CORRECTS` 边的事实版本，原事实仍保留。前后任一依据失效时，更正边也会失效。用 `fact.corrections` 读取当前有效事实，或搭配[补查及冲突组装](evolution.md#在召回组装时解析已入选候选的事实冲突)。生效日期沿用输入事实已记录的日期。这项能力默认关闭。

### 从同一引文提取业务有效期

`fact.model.review` 启用 `extract_validity = true` 后，可以从「Atlas 的周报自 2025-01-03 起改用 CSV，至 2025-01-06 之前有效」中提出起止时间。源记录被同步或观测的时间仍保存在 `occurred_at`。使用以下选项时，日期按配置时区对应的当地零点解释。

```toml
[bindings.relations.options]
connection_id = "inline"
predicates = ["format"]
extract_validity = true
date_timezone = "Asia/Shanghai"
extract_corrections = true
```

有效期左闭右开，未声明的一端保持开放。带时区的 ISO 时间戳沿用原文偏移，缺少时区的日期需要 `date_timezone`。两端都须在该事实的同一逐字引文里找到完整字面量。无可用时区的时间戳、倒置区间或引文之外的日期无法成为有效期；没有明确起点的更正也不会发布。普通事实可保持无有效期。同一来源中的相同值如果有不同有效期，会作为不同事实保存。

`extract_validity` 与 `use_occurred_at` 二选一。读取时用 `FactReader.query(..., valid_at=...)` 或普通召回的 `at` 选择业务时点，历史可知范围继续由 `FactReader` 的 `known_at` 控制。

#### 将明确的相对时间锚定到消息时间

在上述 `options` 中增加 `resolve_relative_validity = true`。Python 可传 `ModelFactConfig(..., extract_validity=True, resolve_relative_validity=True, date_timezone="Asia/Shanghai")`。`立即生效`、`from now on` 等明确表述采用该来源版本的 `occurred_at`。`从明天起`、`starting tomorrow` 和 `before tomorrow` 等日历边界按宿主时区解析为当地零点。启用后，提案引文命中已支持的相对时间措辞时，会额外复核起止边界和适用条件。提案漏掉影响适用范围的起点或终点、缺少解析所需的可信来源时间或时区，或当地零点有歧义时，该提案不会发布。无明确边界的普通事实继续只记录观测时间。此选项默认关闭。其他自然语言表述可由宿主解析后通过 `MemoryAtom(valid_from=..., valid_until=...)` 发布。

### 保留原文中的关系短语

来源涵盖不同领域、宿主暂时没有统一谓词表时，可让 `fact.model.review` 使用原文短语作为谓词。启用 `quote_predicate=True` 时省略 `predicates`，并沿用上述模型、处理器和原文定位配置。

来源用具名属性描述某个实体时，提取器要求把该实体作为主体，以原文中命名属性的词组为谓词，并保留赋予它的值。例如 “The owner of Project Atlas is Lin” 对应主体 `Project Atlas`、谓词 `owner of`、值 `Lin`。提取结果仍由原文引证校验。应用若要把这个属性当作单值随时间更新，可在已掌握谓词键后由宿主配置 `fact.latest`。若原有数据采用不同的主体和谓词组织，使用相同的来源版本重建对应形成索引后再切换读取。

```python
from best_memory.plugins.facts.contracts import FactHop

config["bindings"]["relations"]["options"] = {
    "connection_id": "inline",
    "quote_predicate": True,
}
config["bindings"]["resolve"] = {"plugin_id": "fact.corrections"}

# 写入 “Lina manages Atlas.” 和 “Lina works in Oslo.” 后从 Atlas 反查负责人及地点。
paths = await facts.paths(engine, access, "Atlas", (FactHop("manages", reverse=True), "works in"))
```

谓词必须逐字出现在同一段唯一引文中，且通过完整词边界检查。未配置别名时，查询使用该原文短语。已有稳定业务谓词且可以直接匹配对应领域时，可让模型从 `predicates` 中选择。

如果宿主确认几种引文写法指向同一关系且方向一致，可以在自由谓词模式加上 `predicate_aliases`，将原文写法映射到存储中的规范键。

```toml
[bindings.relations.options]
connection_id = "inline"
quote_predicate = true

[bindings.relations.options.predicate_aliases]
"is managed by" = "project_owner"
"owner" = "project_owner"
```

模型仍返回逐字短语。SDK 先核对该短语确实位于原始引文内，再归并谓词，随后按规范键执行取值别名、版本读取和冲突处理。上述两种写法只有在来源均表达同一个项目负责关系时才应共用键。匹配区分大小写，未配置的短语保留原样，映射需直接指向规范键。已有事实保留原存储键及引文，启用这项配置后可在独立索引中重新形成已有来源，再让 `FactReader`、`fact.latest` 和 `fact.question` 使用同一规范键。

### 声明谓词的主体和值

在 `fact.model.review` 中，`predicates` 支持从谓词键到关系说明的映射。关系说明分别写清主体和值代表什么。例如，一条任命通知可以先写负责人再写团队，宿主仍以团队作为图的起点。

```python
predicates = {
    "custodian": "The subject is the system. The value is the person in charge of that system.",
}
config["bindings"]["relations"]["options"]["predicates"] = predicates
config["bindings"]["relations"]["options"]["confirm_grounding"] = True
```

```toml
[bindings.relations.options.predicates]
custodian = "The subject is the system. The value is the person in charge of that system."
```

宿主可以把同一份映射交给 [`fact.question`](evolution.md#从自然语言规划结构化查询) 规划读取。提取模型按说明选择关系方向，启用 `confirm_grounding` 时复核也收到该谓词说明，判断主体和值是否各自有原文支持。SDK 仍按精确来源、字面值和条件验证引用。使用谓词列表时模型只收到允许的键。自由谓词模式 `quote_predicate` 继续从原文复制关系。

### 从引文保留适用条件

如果同一事实在不同地区、场景或对象上有不同取值，在 `fact.model.review` 的 `options` 中配置宿主认识的条件名。默认条件名为空，沿用基本提取协议。

```python
config["bindings"]["relations"]["options"]["condition_keys"] = ["region"]

# 已启用配置并写入例如 “In Europe, Atlas is owned by Mira.”
hits = await facts.query(engine, access, "Atlas", "owner", context={"region": "Europe"})
```

模型为每个配置项返回逐字值或 `null`。SDK 要求所有非空值出现在同一个唯一引文里，值来自同一来源的其他句子也会丢弃该提案。条件是事实身份的一部分，即使主体、谓词和值完全相同，不同条件也各自保留。默认按原文值精确匹配，`context=None` 可浏览各条件下的依据，空字典只选通用事实，多跳会保留相容的条件。SDK 核对引用与原文位置，条件是否完整、标签是否选对仍取决于模型提案。见[条件查询与关系路径](evolution.md#按适用条件查询事实)。

### 使用稳定的适用条件值

宿主已确认多种写法指向同一业务条件时，为每个已声明的条件键配置 `condition_aliases`。例如排班系统使用稳定值 `shift-02`，通知和排班行各使用不同写法。

```toml
[bindings.relations.options]
condition_keys = ["shift"]

[bindings.relations.options.condition_aliases.shift]
overnight = "shift-02"
"night shift" = "shift-02"
```

`fact.row.review` 支持同结构的 `condition_aliases`，条件键取自 `condition_fields`。直接构造 `ModelFactConfig` 或 `RowFactConfig` 时传入 `condition_aliases={"shift": {"overnight": "shift-02", "night shift": "shift-02"}}`。如需两处形成的事实相连，给它们传入同一个可信映射。TOML 和构造配置使用[常规合并规则](assembly.md#配置合并)。

- 文本提取与复核使用原文写法，结构化行使用精确字段值。形成后，`FactEvidence.conditions` 返回规范值，原文和字符引用保留来源写法。
- 查询传规范值，例如 `context={"shift": "shift-02"}`。各条件组内的更正和多跳相容性也使用规范值。未列出的原文值保持字面语义。希望事实路径回退到普通召回后继续按条件筛选事实时，为普通召回配置 [`fact.resolve.compose`](evolution.md#在召回组装时解析已入选候选的事实冲突)。
- 映射按条件键区分，区分大小写，别名必须直接指向规范值。给已有连接补映射时，通过宿主的来源更新或重建流程发布新的事实版本，已有事实按其保存的条件读取。

### 第一人称偏好和多人对话

对于宿主能保证一条消息只包含发言人直接陈述的连接，可以只收录说话者本人的事实。在上面的配置进入 `BestMemory` 前添加以下绑定。这里用报告格式这个可取单值的偏好，宿主可以把稳定标识填入 `Source.speaker`。下例保留原显示名，在 `Source.locator["account_id"]` 注入可信参与者 ID。

```python
bindings = config["bindings"]
bindings["speaker"] = {
    "plugin_id": "fact.speaker.subject",
    "options": {
        "first_person": ["我", "I", "me", "my", "mine", "myself"],
        "participant_locator_key": "account_id",
    },
}
bindings["relations"]["dependencies"]["subjects"] = "speaker"
bindings["relations"]["options"]["predicates"] = ["report_format"]
bindings["resolve"]["options"]["predicates"] = ["report_format"]
```

在已配置的引擎里写入来源，并用同一个 ID 查找事实。这里的 `account_id` 由可信连接器填充。

```python
message = Source(
    SourceRef(space, "inline", "message-42", "1"),
    {"account_id": "member-41"},
    "Lin",
    None,
    "I prefer CSV for reports.",
)
await engine.observe(access, space, [message])
formats = await facts.query(engine, access, "member-41", "report_format")
```

提取请求会带上允许的第一人称词，要求模型从同一引文逐字复制指代词和值，并省略转述、提问和他人陈述。已配置的第一人称词按大小写无关的词界匹配映射到可信发言人。引文、值和来源版本仍逐字核验。配置 `participant_locator_key` 后，形成和分批使用该稳定 ID，原来的显示名仍作为证据发言人。同名异人分别查询，改名前后的陈述使用同一主体。缺少有效 ID 的来源跳过形成。混合转述、嵌套引文、多人录音或仅有通用角色名时需要可信身份边界。未启用解析器时，主体按原文字符串原样保留，同名和代词可能被误合并。精确名单场景可以注入自己的策略。沿用 `read_text_facts` 的模块导入，在 `async with BestMemory` 之前插入下例，替代发言人绑定。

```python
from best_memory.plugins.facts.model_review import FactSubjectResolver

class DirectorySubjects(FactSubjectResolver):
    """由宿主将当前连接的明确名称映射到空间内唯一的实体键。"""

    def __init__(self, directory):
        self.directory = directory

    def resolve(self, source, mention, quote):
        return self.directory.get((source.ref.space, source.ref.connection_id, mention))

# 示例保留业务名以连接下一跳，真实名单由宿主提供。没有唯一匹配的名称不进入映射。
directory = {(space, "inline", name): name for name in ("Atlas", "Mira")}
registry.add("host.directory", "fact_subject", EmptyConfig, lambda cfg: DirectorySubjects(directory))
config["bindings"]["people"] = {"plugin_id": "host.directory"}
config["bindings"]["relations"]["dependencies"]["subjects"] = "people"
```

直接构造使用 `ModelFactReviewer(ModelFactConfig("inline", ("owner",)), model, subjects=policy)`，类均在 `best_memory.plugins.facts.model_review`。路径的下一跳按字符串精确连接。若策略把名字映射成内部键，上游关系的值也必须由宿主提供同一标识，避免依靠相似名字猜测。

### 按来源发言人筛选事实输入

在 `fact.model.review` 的绑定配置中设置 `source_speakers = ["user"]`，或通过 Python 传入 `ModelFactConfig(..., source_speakers=("user",))`。SDK 在组批和发送模型请求前，按连接器填入的 `Source.speaker` 原样匹配。设置空列表时本实例不提取事实，省略时处理连接内所有满足既有规则的来源。该选项只控制事实形成，原始来源仍按其保留策略存储和召回。

在多人对话中用 `fact.speaker.subject` 解析第一人称自述的主体，优先使用宿主注入的稳定参与者 ID。发言人筛选用于限定来源，可与 `condition_keys` 一起使用。身份、授权和适用条件继续由各自的契约处理。

### 按项更新同一用户的偏好

用户换了发票格式，同时保留通知语言。若对整个 `preference` 取最新，会丢掉另一项。给 `fact.latest` 设置 `key_fields`，使每个项目名称独立生效。结构化来源用平台提供的稳定标识。文本来源可选用以下模式，沿用[第一人称](#第一人称偏好和多人对话)中的发言人策略。

```python
bindings["relations"]["options"] = {
    "connection_id": "inline", "predicates": ["preference"],
    "keyed": True, "use_occurred_at": True,
}
bindings["resolve"]["options"] = {"key_fields": {"preference": "key"}}
```

也可直接构造 `ModelFactReviewer(ModelFactConfig("inline", ("preference",), keyed=True, use_occurred_at=True), model, subjects)`。此模式要求同一段唯一引文含主体原词、具体项目名称 `key` 和值 `value`，产出 `{"key": "invoices", "value": "PDF"}` 这样的 JSON 值。同一段中的两项即使值一样，也生成独立事实。只有能确认该发言当时生效时才映射日期。查询时使用 `await reader.query(engine, access, speaker_id, "preference")`。引文定位不能证明偏好永久有效，也不能代替语义核验。见[可运行的结构化示例](evolution.md#按稳定键维护偏好项)。

宿主已定义项目 ID 时，可在 `keyed=True` 的实例中声明 `key_aliases`。模型只能选择该表中的 ID，所选 ID 至少有一个别名出现在同一段已核验的引文中。断言的 `key` 保存项目 ID，`source_selectors` 仍定位到原话。例如先说 “monthly report”，后来改用 “report layout”，两条事实仍由 `fact.latest` 在 `report_format` 项内处理。词组精确匹配，区分大小写。每个别名只属于一个 ID。省略键表时继续保存引文中的项目原词。

```python
bindings["relations"]["options"]["key_aliases"] = {
    "report_format": ["monthly report", "report layout"],
    "invoice_format": ["invoices"],
}
```

也可以在 TOML 里设置同名选项。

```toml
[bindings.relations.options.key_aliases]
report_format = ["monthly report", "report layout"]
invoice_format = ["invoices"]
```

直接构造时向 `ModelFactConfig(..., keyed=True, key_aliases=...)` 传入映射。环境变量 `BEST_MEMORY_CONFIG` 可设置同一 JSON 路径 `bindings.relations.options.key_aliases`。一个键下的别名列表作为整体覆盖，详见[配置合并](assembly.md#配置合并)。已形成的断言保留原项目键。需要迁移时，由宿主发布更正或替换旧来源版本，再消费新变更。

## 保存历史请求的适用条件

`request.criteria.review` 从指定发言人的原话抽取带明确目标和要求的历史请求。例句「找周五晚上六点以后开始、支持无障碍进入的活动」可作为一条有出处的经历。它表达的是当时的请求，后续可按语义召回并回读精确原文版本。画像处理器仍按其自述契约运行。启用后，从新处理器检查点消费允许派生并送模型的来源，保留整段逐字引文及字符坐标。来源更正或撤回后，该经历随即失效。

在已装配 `store` 和 `model` 的配置中绑定后台处理器。下例扩展 Advanced 的现有处理器，`speakers` 取宿主写入的可信发言人值。

```toml
processors = ["profile", "evolution", "episodes", "skills", "lessons", "request_history"]

[bindings.request_history]
plugin_id = "review.processor"
dependencies = { reviewer = "request_criteria" }

[bindings.request_criteria]
plugin_id = "request.criteria.review"
options = { speakers = ["user"], batch_chars = 16000, truncation_split_depth = 2 }
dependencies = { store = "store", model = "model" }
```

通过构造参数 `config_file` 加载此配置，并按宿主现有调度调用 `await app.engine.run_processor(access, space, "request_history")`。使用手动索引时，再调用 `await app.engine.sync_index(access, space)`。处理器继承模型外发、派生权限、消费进度和读时版本校验。模型识别出限制使用的原话时记录限制请求，该条来源的其他内容不由这个处理器形成。部署时可以配置 [`model.eligibility`](retrieval.md#使用限制与模型输入) 或宿主判定策略执行这些限制。缺少策略时，存在生效限制的请求按核心规则拒绝交付受该策略约束的候选。

## 实现自定义 Reviewer 和 Curator

继承 `best_memory.plugins.formation.contracts.Reviewer`，实现 `review(access, source, event) -> Sequence[Revision]`。source 已核验版本和派生留存策略，撤回事件携带撤回状态。经历必须引用原始版本。

继承 `Curator`，实现 `curate(access, parent, event, related=()) -> Sequence[Revision]`。知识和技能引用父记忆版本，由核心核验父链；related 是同空间的可读相关记录。revision 包含预期版本和幂等操作标识。策略只返回提案，提交及游标由核心负责。

形成模型需要处理长文并输出多条事实时，宿主可以给专用 `OpenAIModel` 配置较高的 `json_retry_max_tokens`。碰到因输出长度不足而不完整的 JSON 时，适配器会用相同的形成请求和更高上限重试一次。[构造参数与错误契约](retrieval.md#区分模型停止和解析失败)。

`TreeConsolidator` 的纯文本模型可通过 `OpenAIModel(client, model_name, max_tokens=1024, text_retry_max_tokens=2048)` 装配。生成报告长度截断时，适配器先尝试一次更高的输出上限。只有完成生成并通过正文长度和来源校验的节点才会发布。两次均截断时，该节点保留为未生成，已发布的父版本仍可回读。宿主实现自己的 `Model` 时也应识别模型服务的停止原因，确保 `complete` 返回完整正文。

接入调用模型的处理器时在 Reviewer 或 Curator 类上声明 `uses_model = True`。官方模型实现已声明。引擎要求直接和间接来源均允许 `persist_content`、`persist_derivations` 和 `index_content`，才把正文交给这些处理器。被策略排除的输入不会进入模型，消费进度仍会前进。复制原文或原始字段的 Reviewer 需声明 `copies_content = True`，包括内置的 `episode.review` 和 `fact.row.review`。处理器在回读前要求允许保留引用、正文与派生内容，未通过会跳过该版本并推进游标，撤回事件仍可处理。自定义处理器可直接用 `engine.read_source_for_derivation(scope, ref, copies_content=True)`。只允许派生的场景需使用不复制原始信息的可信本地实现。插件自行转换字段时宿主仍需审查，全文包含检查无法识别所有泄露。不要把禁止派生的动态来源复制到另一个允许持久化的连接。

单条模型 Curator 等待相关记忆检索后，会重新校验父版本、相关版本及各自的来源，再调用 `curate`。若已有输入在这段时间被撤回或失效，处理器抛出 `PermissionError`，该事件的消费进度保留在上一次成功提交的位置。宿主可通过原任务入口重试，处理器会重新读取当前有效版本。

单条模型 Reviewer 在回读来源后、调用 `review` 前也会复核原文及版本。使用时需要重新鉴权的连接会再次回读，失去访问权限或返回正文变化时，本次处理抛出 `PermissionError`，保留消费位置。撤回事件仍交给 Reviewer 处理，其中只有撤回状态与来源元数据。

覆盖 `related_layers(parent)` 可声明整理所需的语义层。返回 `None` 表示接收所有记忆层，空元组表示无需检索相关记录。返回多个层时，默认检索给每层独立名额。

**插件迁移**　自定义 Reviewer、Curator、它们的批量实现及关联检索器将 `access` 标注为 `ReadScope`，去掉对 `write_spaces` 的依赖。引擎以宿主提供的 `AccessContext` 校验目标空间的读写权限。官方处理器向上述回调只传入本次消费空间的只读快照。比如宿主有 A、B 两个空间的读写权限，运行 `await engine.run_processor(access, a, "skills")` 时，回调拿到的 `access.read_spaces` 只有 A。回调返回修订后由引擎使用原始授权提交修订及进度。立即执行与定时执行使用同一约定。

`CurateProcessor.related` 把父记录空间与本次可读范围取交集。若请求已经限定 A，传入 B 的父记录对象会返回空元组，且不会调用关联检索器。宿主仍需在入口做业务授权，谨慎给第三方插件注入存储句柄。进程内 Python 插件可以使用自己的依赖，`ReadScope` 不能隔离任意插件代码。

通过 `Curator.accepts_related(parent, row) -> bool` 进一步筛选已核验的相关记录。该同步方法应无副作用，直接返回 `False` 即可让后续候选使用名额。默认实现允许全部已核验候选。继承 `EvidenceCurator` 时可按下面的例子保留内置修订限制，并排除缺少事件时间的其他同层依据。

```python
from best_memory.plugins.formation.curators import EvidenceCurator

class DatedSupportCurator(EvidenceCurator):
    """只将有时间的其他同层记录用作补充依据。"""

    def accepts_related(self, parent, row) -> bool:
        return super().accepts_related(parent, row) and (
            row.layer != parent.layer or row.occurred_at is not None
        )
```

把实例传给 `CurateProcessor(curator)`，其余装配同本页示例。筛选作用于已取回的有限候选，不额外翻页，批量整理直接消费事件，不经过这个钩子。

```python
from best_memory.plugins.formation.contracts import Reviewer
from best_memory.plugins.formation.processors import ReviewProcessor
from best_memory.runtime import PluginSpec, PluginBinding, EmptyConfig
from best_memory import MemoryRecord, MemoryRef, Layer, ReadScope, Revision
from best_memory.models import identity

class MyReviewer(Reviewer):
    """根据宿主负责的来源契约形成一条经历。"""
    def __init__(self, store):
        self.store = store

    async def review(self, access: ReadScope, source, event):
        if source.withdrawn:
            return ()
        ref = MemoryRef(source.ref.space, identity("example", source.ref.connection_id, source.ref.source_id), 1)
        old = await self.store.current(ref)
        version = old.version if old else 0
        ref = MemoryRef(ref.space, ref.memory_id, version + 1)
        record = MemoryRecord(ref, Layer.EPISODE, "Observation", source.speaker,
                              source.speaker, source.occurred_at, source.text,
                              sources=(source.ref,))
        return (Revision(record, version, identity("example", event.event_id)),)

# registry = builtin_registry()
# registry.register(PluginSpec("app.review", 1, "reviewer", EmptyConfig, ("store",)),
#                   lambda cfg, store: MyReviewer(store))
# Bind "app.review" as strategy, then bind "review.processor" to it.
```

单独处理撤回时可像官方 EpisodeReviewer 一样发布撤回修订；核心会基于当前来源撤回和父链状态拒绝继续回读过期派生版本。

## 批量形成与模型选项

| 官方策略 ID | 需注入依赖 | options |
| --- | --- | --- |
| episode.review | store | 无 |
| fact.row.review | store | connection_id、subject_field、predicates，可选 valid_from_field、valid_until_field、condition_fields、cite_fields |
| fact.model.review | model，可选 subjects | connection_id、predicates、use_occurred_at、keyed 和可选 extract_corrections、separate_correction_pass、source_speakers、batch_chars、batch_across_speakers、source_window_chars、max_parallel_windows、truncation_split_depth |
| profile.review | model | connection_id、speaker、predicates、batch_chars（默认 16000），可选 participant_locator_key 和 excluded_speakers |
| profile.evolution | model | batch_chars（默认 16000）、lookback_events（默认 100）、lookback_scan_events、cross_sessions、cross_session_order、include_observation_times |
| fact.speaker.subject | 无 | first_person，可选 participant_locator_key |
| model.review | store、model | 无 |
| batch.model.review | store、model | batch_chars（默认 16000）、preserve_source_spans（默认 False） |
| evidence.curate | store、model | transitions、outcome_claim、failure_layer、include_related_support、allow_revisions、max_revision_target_chars |
| action.example.curate | store | outcome_claim、record_failures |
| action.trace | 无 | 由宿主调用 record，传入顺序来源版本 |
| action.lesson | model | 无。只消费有独立结果的 action_trace，不消费单独的 feedback |
| batch.model.curate | store、model | batch_chars（默认 16000） |

`model.review` 和 `batch.model.review` 接受直接出处的原始发言人 ID，或出处中两端都符合词法边界的逐字主体名。例如原文中的 `JoAnn Lee` 可以支持同名主体，`Ann Lee` 只命中词的一部分，提案会被拒绝。单条 Reviewer 会将无效输出报告给调用方，批量 Reviewer 会跳过该条无效经历提案。

批量策略继承 `BatchReviewer` 或 `BatchCurator`。通过 `groups(observations)` 按序产生分组，每项是来源或父版本与 `ChangeEvent` 的二元组。默认整批一组。每组由 `review_batch` 或 `curate_batch` 处理。模型插件声明 `uses_model = True`，用 `Model.complete_json(..., schema=...)` 限定响应。分组内有多次模型请求时，Reviewer 可在 `review_guarded` 中为每次外发调用处理器提供的 `check_inputs`。通过处理器入口调用，直接调用单组方法省略引擎复核。

批量 Reviewer 的分组彼此独立且依赖支持并行调用时，可给 `review.processor` 绑定设置 `max_parallel_groups`，默认 1。比如将具名绑定 `review` 的选项写成：

```toml
[bindings.review.options]
max_parallel_groups = 3
```

该设置限制单个空间的一次消费批中同时处理的分组数。任一组完成后，空出的槽位立即接续下一组。发布顺序仍与分组顺序一致。发现失败后停止派发，等已启动的组结束再返回失败。本批修订和偏移保持原子提交。

长历史导入可在同一 `options` 中设置 `max_events_per_commit = 12`，或直接构造 `ReviewProcessor(reviewer, max_events_per_commit=12)`。处理器按 Reviewer 的事件批次上限和该设置中较小的值读取变更，每页形成的修订与消费偏移一起提交。后续页失败时，已提交的事实仍可读取，重试从已提交的偏移继续。默认使用 Reviewer 自己的批次上限。需要联合多条来源形成经历的 Reviewer 应根据所需输入范围选择页大小。此选项限制批次中的变更事件数，模型输入和并发分别由 Reviewer 的 `batch_chars` 等选项以及 `max_parallel_groups` 控制。

批量 Curator 可用 `lookback_events` 启用历史回看，默认 0。默认 `history_refs(store, access, space, before, observations)` 从当前批首序号之前倒序读取最近的同空间事件。插件可覆盖此方法以选择同一空间中严格早于 `before` 的已消费版本。处理器复核后向 `groups` 追加 `(record, None)`。实现需跳过纯历史分组，并保证每条提案使用本轮输入。内置 `profile.evolution` 用该机制处理新旧自述，示例见[跨批次关联](advanced.md#跨批次关联自述)。单独调用 `curate_batch` 不会自动加载历史。

处理器在每组外发前重新检查来源、父版本和传递依赖。若前一组等待期间下一组依据被撤回，当前批次失败，不提交前一组的修订和消费偏移。重试重新读取有效事件，已发送的模型调用可能重复计费。分组不改变消费事务。正文字符阈值不含 JSON 封装，单条超长时独占一组。

`fact.model.review` 默认逐条提取。若调用次数是主要约束，可以显式设 `ModelFactConfig("inline", ("preference",), keyed=True, batch_chars=16000)`，或给同名绑定的 options 增加 `batch_chars`。用一次 `observe` 传入多条来源，或先以 `WaitFor.ACCEPTED` 写入再触发处理器。批量模式最多共同消费 100 条变更，同一连接上连续的相同发言人可分到同一组。多条消息时模型须返回来源编号，单条事实的主体、键、值和引文必须能在该编号的原文上核对。批量与逐条生成的结果可能不同，见[抽取对照](../../benchmarks/fact-evolution.md#逐条与批量事实抽取)。

如果正文给出了明确的具名主体，可以同时启用 `batch_chars` 和 `batch_across_speakers = true`。例如，在交替发言的对话中，将同一连接上的多条消息按字符预算合批。每条事实仍须匹配它自己的来源编号和引文，发布时保留原有发言人与版本。使用 `subjects` 从发言人解析第一人称主体时，继续按参与者分组。

每条关系能由同一句或同一行明确支持时，可在 `fact.model.review` 的 `options` 设置 `citation_mode = "segment"`。SDK 将本轮可见原文按句界或换行切段，同一行内的数字编号与紧随的正文共享一个区间，模型以 `evidence_index` 选择单个段落。多来源请求中，编号在各自的来源内独立计算。SDK 从输入原文恢复段落区间，再验证主体、谓词、取值和适用条件。重复正文可以按编号定位到具体出现位置。越界编号和缺少依据的提案不发布。默认 `citation_mode = "quote"`，适合需要一段连续引文覆盖多句的事实。

### 发布前复核引文是否支持断言

在 `fact.model.review` 的 `options` 设置 `confirm_grounding = true`，或传入 `ModelFactConfig(..., confirm_grounding=True)`。它适用于需要区分否定、假设、举例和实际陈述的来源。提案先通过已有的引文、字面、条件与版本校验，再由绑定的模型逐组复核。每次最多复核 16 条，输入包括逐字引文、原始断言字段以及同一来源版本内引文前后各最多 240 个字符。邻近原文用于识别引文裁掉的否定、转述及限定条件。断言仍须由引文自身支持。复核前重新检查这些精确来源的权限和状态。仅发布被明确接受的提案，沿用原引文坐标、版本与来源。复核响应不合法时批次按原事务规则失败，可重试。

该选项默认关闭。使用后台 `review.processor` 或定时调度可把额外调用留在形成阶段。已经持久化的旧事实沿用原有版本规则；单独启用此选项会复核后续处理的提案。

### 长文档分段形成

长文档的事实输出容易超过模型的生成上限。可为 `fact.model.review` 设置 `source_window_chars` 限制每次提取送出的原文字符数，JSON 封装和提示另行计量。例如：

```toml
[bindings.relations.options]
connection_id = "inline"
quote_predicate = true
source_window_chars = 1200
```

SDK 优先在窗口后半段的换行或句界切分，找不到时依次用空格和字符边界。选择切点时保留 `A. Mina Chen`、`J. R. Lowe` 这类带首字母的人名，找不到符合上限的切点时仍遵守窗口预算。发给模型的窗口内须恰好有一个两端符合词界的逐字引文。SDK 使用完整原文检查词界，并保存精确来源版本与原文坐标。例如完整的 `Atlas 由林负责` 和 `NeoAtlas 由林负责` 同时出现时，引文 `Atlas 由林负责` 只匹配前者。窗口外重复出现同一句话时，当前窗口的唯一命中仍可用于形成。同一文档中重复形成的同一条事实保留第一次核验通过的引用。各段独立提取，跨段关系需要后续整合。每次调用前复核原来源，所有分段成功后再原子提交修订和消费进度。该选项按连接装配，默认关闭。

对已配置分窗的长来源，可在同一 options 中设置 `max_parallel_windows = 4`，也可将同名参数传给 `ModelFactConfig`。默认值为 1。并行时仍按原文顺序合并事实，重复事实保留最早核验的引文。每批已派发调用结束后才返回失败，整次消费保持原子提交。若处理器也配置了 `max_parallel_groups`，宿主可用模型客户端的全局限流约束实际在途请求。

来源长短和事实密度变化较大时，可同时配置 `truncation_split_depth = 2`。首个请求仍遵循原有的分组和窗口设置。只有适配器抛出 `best_memory.ports.ModelOutputLimitError` 才重试。多来源批次按来源顺序分两组，单来源在原窗口内优先沿句界切开。值为 2 时每个初始请求最多尝试 7 次，包含首次请求。默认值 0。分割深度用完或最小片段仍触顶时，整个消费批次失败。

```python
from best_memory import BestMemory

memory = BestMemory(config={
    "bindings": {"relations": {"options": {"truncation_split_depth": 2}}},
})
```

这里的 `relations` 是已经绑定 `fact.model.review` 的实例名。OpenAI 兼容适配器会为明确的长度失败抛出这一异常。自定义 `Model` 适配器可在确认同一情况时抛出该异常。网络异常和普通响应解析失败直接交给既有的失败处理。

需要逐字回溯批量经历时，为 `batch.model.review` 设置 `options={"preserve_source_spans": True}`，也可构造 `BatchModelReviewer(store, model, preserve_source_spans=True)`。来源提供方须支持 `start_char` 和 `end_char`，如内联来源。每条模型引文须唯一且未截断单词。同一来源的相邻或重叠区间会合并，互不相接的区间分别保存。读取经历时可用 `Evidence.source_selectors` 回溯允许读取的直接来源版本。无法定位的普通经历提案会被跳过，使用限制仍遵循原有独立验证。由第三方提供方负责解释定位器。[定位参数与存储](storage-sources.md)

批量经历引用的来源均带事件时间时，经历使用其中最新事件的时间和说话人。时间相同取批次中靠后的来源。部分来源缺少时间时，仍用批次中最后一条被引用的来源作为元数据依据。引文的原始批次顺序照常保留。此规则应用于新形成的经历。

`profile.review` 用于从可信的单人发言中挑选可复用陈述。模型仅返回编号和标签，SDK 以完整原文为事实值。条件、例外、否定词都仍在原文里。它不拆分同一条发言中的多个事实。需要独立关系或标量值时用 `fact.model.review` 或 `fact.row.review`。参见[统一装配](advanced.md)。

## 通用处理器

外部也可以直接继承 `SpaceProcessor`，声明 event_names 和 run。run 通过 `engine.consume_changes(access, space, consumer_id, handler, batch_size=100)` 消费同一空间变更。handler 接收一批 ChangeEvent 并返回 Revision 集合；核心检查目标空间、来源策略、当前父版本并原子提交修订和偏移。用 `engine.read_source_for_derivation` 与 `engine.read_record_for_derivation` 回读当前且授权的正文。按 `processor` 端口注册即可参与立即、写入等待及定时触发。

详见 [生命周期](lifecycle.md) 和 [装配](assembly.md)。


## 跨层形成

发布时，所有非撤回版本均需要直接依据。来源和父记忆可以混合，必须在同一物理空间。支持同类型组合和跨类型派生，旧父版本或成环依赖会被拒绝。可选 [types.policy](evolution.md) 限定可用类型与直接父类型。自定义处理器或宿主可以直接发布 `MemoryRecord(..., layer=Layer.SKILL, sources=(manual.ref,), parents=(incident.ref,))`。来源需要允许长期派生。任一必要依据被修订或撤回后，当前读取重新检查整条依赖链；复核后以新版本重新发布。注入某个 Skill 时只交付选中记忆的正文和出处，依赖正文不会自动展开。

官方 `evidence.curate` 支持配置父层到目标层的关系。需要从完整执行经历直接提炼可迁移技能时，可以如下装配。未配置的父层不由此实例消费生成派生记忆；核心继续验证全部引用。

```python
from best_memory.plugins.formation.curators import EvidenceCurator

curator = EvidenceCurator(store, model, transitions={"episode": "skill"})
```

具名插件的 `options` 可传入 `{"transitions": {"episode": "skill"}}`，采用 TOML 时可使用 `transitions = { episode = "skill" }`。如需逐层形成，使用默认关系。

`EvidenceCurator` 通过 `Model.complete_json` 请求结构化对象，包含 `memories` 数组，每项必须有 title、content、parents、replace 和 operation。create 的 replace 为 null。extend 和 correct 以候选下标指定 replace。extend 保留旧目标的直接来源、定位和父版本，再追加新依据。correct 的新内容须由本轮依据独立支持。每次根据本轮支持证据和可修订目标生成 JSON Schema。没有目标时只允许 create，有目标时用 anyOf 区分新建和修订，引用下标只能选本轮实际提供的值。适配器实现 `complete_json` 时应传递本次 schema，不能按任务名复用旧约束。未启用约束解码的模型也须遵守相同契约。核心继续验证父索引、层间关系与发布版本，形成失败保持消费进度不变。

### 限制单条旧记录参与自动修订的长度

构造 `EvidenceCurator(store, model, max_revision_target_chars=2048)`，或在 `evidence.curate` 的 `options` 中设置 `{"max_revision_target_chars": 2048}`。默认不设上限。配置值必须是正整数，按单条旧正文的字符数计算。长度恰好等于上限时仍可修订，超出时整条跳过，且不占用该层整理名额。同层支持证据不受此修订上限影响。其余目标重新编号，生成约束和写入校验都使用新编号。

原记录仍可召回，原文、来源和版本保持不变。该选项不裁剪正文，不限制新生成内容的长度，也不保证模型输出一定完整。没有可修订目标时，模型仍可创建新记录或不提交。关闭自动修订时所有旧目标都不参与。

### 独立形成与自动修订

`evidence.curate` 的两个布尔选项分别决定模型能引用的支持材料和它可以修订的旧记录。当前父记录始终是第 0 条支持材料。以 Episode → Skill 为例。

| include_related_support | allow_revisions | 可用支持材料 | 可修订目标 |
| --- | --- | --- | --- |
| true | true | 当前经历和同主体的相关经历 | 同主体的相关技能，默认组合 |
| false | true | 当前经历 | 同主体的相关技能 |
| true | false | 当前经历和同主体的相关经历 | 无 |
| false | false | 当前经历 | 无，跳过相关检索 |

例如一次导出任务的完整轨迹已经包含执行结果，不希望把其他导出任务拼成新证据，但仍允许修订原有操作规程，可以这样配置。

```python
from best_memory.plugins.formation.processors import CurateProcessor
from best_memory.plugins.formation.curators import EvidenceCurator

options = {
    "transitions": {"episode": "skill"},
    "outcome_claim": "trajectory.outcome",
    "include_related_support": False,
    "allow_revisions": True,
}
processor = CurateProcessor(EvidenceCurator(store, model, **options))
```

采用具名装配时，把上面的 `options` 传给下节的 `config["bindings"]["curator"]["options"]`。TOML 中使用同名布尔字段。自定义 `related` 检索器的结果仍按同一规则筛选。

内置相关检索按启用的层均分 12 个相关记录名额，当前父记录另计。两层都启用时，同层依据和修订目标各最多 6 条。只启用修订时最多提供 12 条旧目标。宿主注入自己的 `related` 检索器时，按其候选顺序在 12 条总额度内筛选，仍限制可用层和主体。

若需要每次只从一条经历独立提炼，将两个选项都设为 `False`。此时模型可新建或返回空数组，引用其他支持材料或旧目标的提案会被拒绝。仅关闭同层支持时，旧目标的正文仍可见，`extend` 仍继承旧依据。两个开关都不改变用户的读取范围，也不限制宿主手动发布新版本。比较策略时要隔离存储和消费者进度。

### 限制额外依据的正文总量

一条任务经历可能有几千个字符。即使只补充六条，同层材料也可能占满模型输入。可以给 `evidence.curate` 注入可选的 `support_selector`。未绑定时沿用全部入选的同层依据。绑定时须允许 `include_related_support`，显式关闭同时注入选择器会在构造时失败。

```python
from best_memory.plugins.formation.processors import CurateProcessor
from best_memory.plugins.formation.curators import EvidenceCurator
from best_memory.plugins.support import BudgetedSupportSelector, SupportBudget

selector = BudgetedSupportSelector(SupportBudget(max_chars=4096))
processor = CurateProcessor(EvidenceCurator(
    store, model, transitions={"episode": "skill"}, support_selector=selector,
))
```

`support.budget` 按相关检索顺序选择正文完整的记录。上限是额外正文的 Python 字符数之和，必须是正整数。当前父记录始终放在 `supports[0]`，另算预算。修订目标仍由 `allow_revisions` 和 `max_revision_target_chars` 控制。例如候选正文长 5000、3000、1000，预算 4096 时，第一条跳过，后两条按原序作为第 1、2 项送给模型。标题、时间、反馈、协议和当前经历不占该额度。宿主仍需根据模型上下文限制核算完整请求。

**具名装配**　下面沿用宿主已实现的 `model` 对象。在 `registry` 中登记实例工厂，把选择器和整理器分别绑定，再把处理器名加入 `processors`。调用 `await runtime.engine.run_processor(access, space, "form")` 消费已发布经历。需自动执行时，见[调度与消费进度](lifecycle.md)。

```python
from best_memory import BestMemory, builtin_registry
from best_memory.runtime import EmptyConfig

registry = builtin_registry()
registry.add("app.chat", "model", EmptyConfig, lambda cfg: model)
config = {"bindings": {
    "chat": {"plugin_id": "app.chat"},
    "extra": {"plugin_id": "support.budget", "options": {"max_chars": 4096}},
    "curator": {
        "plugin_id": "evidence.curate",
        "options": {"transitions": {"episode": "skill"}},
        "dependencies": {"model": "chat", "store": "store", "support_selector": "extra"},
    },
    "form": {"plugin_id": "curate.processor", "dependencies": {"curator": "curator"}},
}, "processors": ["form"]}
app = BestMemory(config, registry, environ={})
```

**自定义选材**　继承 `SupportSelector`，实现异步 `select(parent, candidates)`。下面的宿主只选关联度最高的一个不同正文版本。在构造 `BestMemory` 前替换上一段的 `extra` 绑定。

```python
from best_memory.plugins.support import SupportSelector

class FirstDifferent(SupportSelector):
    """按检索顺序只补一条与当前正文不同的依据。"""

    async def select(self, parent, candidates):
        for item in candidates:
            if item.content and item.content != parent.content:
                return (item.ref,)
        return ()

registry.add("app.first-different", "support_selector", EmptyConfig, lambda cfg: FirstDifferent())
config["bindings"]["extra"] = {"plugin_id": "app.first-different"}
app = BestMemory(config, registry, environ={})
```

`curate.processor` 的 `related` 检索器负责找候选，`Curator.accepts_related` 在占用名额前过滤单条记录。选材插件只在有额外候选时运行，接收同空间、同主体、已通过派生检查的同层记录。它只返回带精确版本的引用序列，空序列不追加依据。重复、集合外或版本不同的引用会在调用形成模型前被拒绝。整理器按选定顺序重新编号，用原记录解析提案中的父项，不能通过选择器改写正文或增加修订目标。与其他进程内插件一样，仅加载宿主信任的实现。

### 从执行反馈形成技能

宿主可以将真实操作轨迹和可验证的执行结果作为来源，再发布带结构断言的 Episode。例如 `claims=(Claim("trajectory.outcome", False, {"status": "completed"}),)` 表示该次经历已结束但执行失败。`EvidenceCurator(..., transitions={"episode": "skill"}, outcome_claim="trajectory.outcome")` 从该谓词读取观察结果，将每条支持记录的值和限定条件传给形成模型。单独设置 `outcome_claim` 会向模型提供观察结果，不能保证失败提案与技能分层。需要隔离时，再设置 `failure_layer`。这两个参数既能通过具名配置传入，也可直接传给 `EvidenceCurator(store, model, transitions={"episode": "skill"}, outcome_claim="trajectory.outcome", failure_layer="caution")`。

| 宿主实际观察 | 开启独立失败层后的处理 |
| --- | --- |
| 唯一布尔结果为真 | 只使用成功经历支持，允许创建或修订 `skill` |
| 唯一布尔结果为假 | 只使用失败经历支持，允许创建或修订 `caution` |
| 未知 | 跳过，不调用形成模型 |
| 同一结果断言多次出现，或值不是布尔型 | 拒绝本次消费，修正输入后再重试 |

失败层必须与正常流转的所有起点和终点不同，且不能继续自动流转。若开启层依赖约束，应允许 `caution` 依赖 `episode`。成功或失败只描述整次执行，不能归因于某一步操作。模型可以不提出任何新记忆。下例检索通道只交付技能，故障诊断可以另配读取 `caution` 的通道。

从 [`evidence.feedback`](evolution.md#4-汇总与反馈) 学习时，将映射改为 `{"feedback": "skill"}`，谓词改为 `execution.succeeded`。无论是否开启失败分层，只有阶段为 `UsageStage.APPLIED` 的记录可以作为本次提案或其他提案的支持。仅检索或仅注入时保留反馈供分析。

如需用**实际应用的记忆和原始结果**一起形成经验，装配可选的 `feedback.lesson.processor`。它从反馈回读精确记忆版本及完整的结果来源，在每次模型调用前复核原文、版本与来源策略。成功反馈可形成 `skill`，失败反馈可形成 `caution`。失败提醒的检查指引由 SDK 生成，要求比对工具返回并重新核实任务结果。提案须给出一条能在实际结果中唯一定位的原话。命中后另发一次模型请求，复核提案的主张、适用条件和验证方法。通过后将引文区间保留为直接来源。应用的记忆和整个结果组通过反馈父链追溯，任何依赖撤回后，派生经验也失去交付资格。经验的迁移效果仍需任务验证。

```toml
processors = ["learn_from_feedback"]

[bindings.learn_from_feedback]
plugin_id = "feedback.lesson.processor"

[bindings.learn_from_feedback.dependencies]
model = "model"

[bindings.learn_from_feedback.options]
max_chars = 16000
```

将 `learn_from_feedback` 合入实例的后台或手动处理器列表。Python 通过 `await app.engine.run_processor(access, space, "learn_from_feedback")` 触发，HTTP 通过 [`POST /v1/processors/run`](server.md) 触发。先按[执行反馈接入](evolution.md#记录执行反馈)登记已经应用的记忆版本和宿主实际收到的结果来源。字符预算计应用记忆和结果组的正文，超限时整条跳过。选择完整结果组可避免把截断提示当作执行结果。若配置了类型依赖图，允许 `skill` 和 `caution` 依赖 `feedback`。

```python
config = {
    "bindings": {
        "curator": {
            "plugin_id": "evidence.curate",
            "options": {"transitions": {"episode": "skill"},
                        "outcome_claim": "trajectory.outcome", "failure_layer": "caution"},
            "dependencies": {"store": "store", "model": "host-model"},
        },
        "skills": {"plugin_id": "curate.processor", "dependencies": {"curator": "curator"}},
        "search": {"plugin_id": "lexical.bm25",
                   "options": {"layers": ["skill"], "include_sources": False},
                   "dependencies": {"store": "store"}},
    },
    "processors": ["skills"],
}
# host-model 是宿主注册并绑定的 Model 实例。
# await memory.observe(access, space, trace_sources)
# await memory.publish(access, Revision(episode, expected_version=0, operation_id=event_id))
# await memory.run_processor(access, space, "skills")
```

### 从成功经历提取操作示例

`action.example.curate` 是可选的 Curator。它按一次任务生成一条 `example`，与模型提炼的 `skill` 可以并存。提取过程无需模型。仅在允许持久化原文及派生内容的场景使用以下示例。请求、函数参数可能含业务数据，宿主应在接入前完成筛选和脱敏。禁止落库的实时消息请走[临时来源](retrieval.md#临时来源和已存证据一起排序)。

```python
import asyncio
import json
from best_memory import (
    AccessContext, BestMemory, Claim, MemoryRecord, MemoryRef, Revision, Source, SourceRef, SpaceRef,
)

async def run():
    config = {
        "bindings": {
            "actions": {"plugin_id": "action.example.curate", "options": {"outcome_claim": "job.ok"},
                        "dependencies": {"store": "store"}},
            "extract": {"plugin_id": "curate.processor", "dependencies": {"curator": "actions"}},
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                       "options": {"layers": ["example"], "include_sources": False,
                                   "memory_title_only": True}},
            "pack": {"plugin_id": "budget.compose", "options": {"layer_limits": {"example": 1}}},
            "recall": {"dependencies": {"composer": "pack"}},
        },
        "processors": ["extract"],
    }
    space = SpaceRef("demo", "reports")
    spaces = frozenset({space})
    access = AccessContext("demo", "operator", spaces, spaces)
    messages = [
        {"role": "user", "content": "export weekly report"},
        {"role": "assistant", "tool_calls": [
            {"id": "a1", "function": {"name": "export", "arguments": json.dumps({"format": "CSV"})}},
        ]},
        {"role": "tool", "tool_call_id": "a1", "content": "report created"},
    ]
    body = "\n".join(json.dumps(m) for m in messages)
    source = Source(SourceRef(space, "inline", "job-1", "1"), {}, "operator", None, body)
    episode = MemoryRecord(MemoryRef(space, "export-1", 1), "episode", "Export", "reports",
                           "operator", None, body, sources=(source.ref,), claims=(Claim("job.ok", True),))
    async with BestMemory(config, environ={}) as app:
        await app.engine.observe(access, space, [source])
        await app.engine.publish(access, Revision(episode, 0, "job-1-finished"))
        await app.engine.run_processor(access, space, "extract")
        hit, = await app.engine.recall(access, "export report", 500)
        print(json.loads(hit.text))

asyncio.run(run())
```

返回的 `request` 是 `export weekly report`，`actions` 只有一次 `export` 调用。参数保留为字符串。`task_succeeded: true` 来自宿主确认的任务结果，完整示例与紧凑示例都包含此字段。单个动作的执行情况仍由对应的工具回执和 `execution_confirmed` 给出。历史示例仅供参考，不应直接执行。已落库的旧示例可按原版本读取，再次整理其父记录时按现有字段发布修订。

- **输入约定**　宿主把一个已结束任务写成一条 `episode`，正文每行一个 JSON 消息，首条用户请求作为标题。宿主从可信执行反馈写入唯一布尔断言。无该谓词、有使用限制或无已观察操作时跳过，失败默认也跳过。重复断言、非布尔结果、重复调用 ID 或先于调用的响应会令该批消费失败，修正来源及经历后再重试。
- **失败尝试**　将 `actions.options` 设为 `{"outcome_claim": "job.ok", "record_failures": True}`，或直接构造 `ActionExampleConfig("job.ok", record_failures=True)`。失败生成独立的 `failed_attempt`，正文包含 `request`、`task_succeeded: false` 和 `attempted_actions`。如需诊断，显式选择该层。上例搜索只取成功示例。开启依赖策略时增加 `"failed_attempt": ["episode"]`。
- **形成和失效**　后续 `tool` 消息通过 `tool_call_id` 关联到此前的 `assistant.tool_calls[].id`。只保留有响应的函数名、参数及任务请求。一次成功任务中可能包含失败步骤。更正父经历后，旧示例不能再按当前版本读取。重新处理成功版本会发布新修订。源数据撤回同样使依赖它的示例不可读。
- **替换与调度**　直接装配可用 `CurateProcessor(ActionExampleCurator(ActionExampleConfig("job.ok"), store))`，两个示例类位于 `best_memory.plugins.experience.actions`。其他轨迹结构可[实现自己的 Curator](#实现自定义-reviewer-和-curator)并替换 `actions` 绑定。手动发布经历后立即运行具名处理器，或[配置调度](lifecycle.md)消费变更。与技能整理并用时给两个处理器独立名字和游标。启用 `types.policy` 时需允许 `example` 依赖 `episode`。
- **召回**　可与技能[分通道匹配和限制交付](retrieval.md#按标题找示例并按层限制交付)。示例仍受本次请求的有效空间、可选的版本白名单和总预算约束。

### 没有任务结果时记录行动

若宿主只知道调用和工具返回，使用 `action.trace`。宿主在任务结束后提交同一空间、按实际消息顺序排列的精确来源版本。每个来源是一条 JSON 消息。SDK 不会跨任务猜测边界，也不能判断宿主是否漏传了消息。每个调用 ID 只能出现一次，响应必须指向此前的调用。输出 `action_trace` 记下首条用户请求和有响应的调用名称、参数。工具报错也算有响应。没有得到响应的计划、助手正文、工具返回正文和成败标签均不写入派生正文。没有可记录的操作时返回 `None`。

```python
import asyncio
import json
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef
from best_memory.plugins.experience.actions import ActionTraceRecorder


async def run():
    space = SpaceRef("demo", "reports")
    access = AccessContext("demo", "operator", {space}, {space})
    messages = [
        {"role": "user", "content": "export report"},
        {"role": "assistant", "tool_calls": [
            {"id": "a", "function": {"name": "export", "arguments": "{}"}},
        ]},
        {"role": "tool", "tool_call_id": "a", "content": "request accepted"},
    ]
    rows = [Source(SourceRef(space, "inline", f"job-7-{i}", "1"), {}, "operator",
                   None, json.dumps(message)) for i, message in enumerate(messages)]
    config = {"bindings": {"trace": {"plugin_id": "action.trace"}}}
    async with BestMemory(config, environ={}) as app:
        engine = app.engine
        await engine.observe(access, space, rows)
        recorder = app.runtime.get("trace", ActionTraceRecorder)
        refs = tuple(row.ref for row in rows)
        receipt = await recorder.record(engine, access, refs, allowed_refs=frozenset(refs))
        if receipt:
            hit = await engine.read_evidence(access, receipt.ref)
            if hit:
                print(json.loads(hit.text))
            step = await recorder.read_step(engine, access, receipt.ref, 0)
            if step:
                call, *responses = step
                print(call.ref, [response.ref for response in responses])

asyncio.run(run())
```

也可以直接构造 `ActionTraceRecorder()`。上例返回 `{"request": "export report", "observed_actions": [{"arguments": "{}", "name": "export"}]}`。这些参数只能作为历史证据，不能把旧调用自动重放。接入方应在写来源前移除凭据、个人信息和不需要的参数。来源或参数不允许保留时走临时读取，不要启用此插件。

- 所有版本须同时可读、当前、允许保留引用、正文及派生内容，目标空间还需可写。传入 `allowed_refs` 时，缺少任一版本或显式空集都会拒绝整条记录。限制索引的来源不能借此建立可搜索的派生索引。
- 记录按有序来源版本幂等，同一任务重试保持相同的可信主体。来源换版、撤回或失去读取资格会使依赖它的记录不可交付。若启用 `types.policy`，允许 `"action_trace": []` 直接依赖来源。有向量索引时在记录后调用 `await engine.sync_index(access, space)`。
- `read_step` 接收 `observed_actions` 的零基序号，返回原始调用消息与按到达顺序排列的全部工具返回。并行调用可共用一条调用消息，返回按调用 ID 配对。方法复用当前请求的 `ReadScope`、`query` 和精确版本白名单。传入白名单时须允许轨迹、该步的调用和响应，缺一项时返回空元组。旧轨迹没有动作级链接，需要从原始消息重建才能使用此入口。传入 `project_calls=True` 时，首项只交付该次工具调用的原始 JSON 对象及其精确区间，其余项仍是完整的工具返回。
- 如果有独立、可见的执行结果，调用 `record(..., feedback=ExecutionFeedback(execution_id, succeeded, observations, reward))`。传入单独的回执来源版本，不能与轨迹消息重复。结果属于任务整体，正文带 `task_succeeded`，断言为 `execution.succeeded`。同一执行和同一批版本重复提交相反结果会报错。回执也必须在授权空间与可选白名单内，修订或撤回会让依赖它的记录失效。使用示例见[统一装配](advanced.md)。
- 宿主可从首条用户请求选取完整的任务目标，向 `record` 或 `ExecutionMemory.complete` 传入 `task_intent`。例如原请求为 `当前工作区有两个文件。导出销售报表。`，可传 `task_intent="导出销售报表。"`。行动记录和由它形成的成功示例以该原文片段为检索标题，正文仍保留完整请求及来源。省略参数时使用完整请求作为标题。任务目标必须是首条用户请求的非空精确子串，同一执行的重试必须沿用相同目标。
- 仅观察到动作时不应填入推测的布尔结果。需要学习可验证成败时使用上面的 `episode` 方案。三种路径都不会改变推荐配置。见[开发复验](../../benchmarks/action-formation.md)。

### 根据工具回执记录实际执行

当执行器会规范化、改写或替换模型提议时，可信宿主可在原始工具返回的 JSON 信封中登记执行器确认的 `executed_call`。其 `name` 和 `arguments` 必须是实际提交给工具的名称和参数字符串。原先的助手消息与工具返回正文分别保留。

```python
response = {
    "role": "tool",
    "tool_call_id": "a",
    "content": "Exported the CSV report.",
    "executed_call": {"name": "export", "arguments": '{"format":"csv"}'},
}
# 宿主已将 response 与其他消息按原顺序登记为原文版本。
receipt = await completion.complete(
    engine, access, message_refs, feedback, execution_receipts=[response_ref],
)
```

`execution_receipts` 是 `message_refs` 的子集，每项都是同空间的精确工具返回版本。宿主应仅选用执行器提供的可信结构化元数据。用户消息、普通工具正文，以及宿主未选中的字段都不会被当成执行回执。两条指定返回为同一调用报告不同执行动作时，记录失败。

提供回执后，`observed_actions` 中已核实的动作标记为 `execution_confirmed: true`，其余仍有工具响应的提议标记为 `false`。被改写的动作在轨迹中保留 `proposed`，并在 `execution.action_receipts` 里记录回执在来源顺序中的零基下标。成功示例和经验提炼使用已确认的动作参数。原文读取仍返回原始助手调用及工具返回，可以复核这一差异。仅部分步骤获得确认时，成功示例也保留其余步骤的确认标记。整次执行的成败仍来自单独的任务结果回执。撤回原始回执会使依赖它的轨迹和示例失效。

`ActionTraceRecorder.record` 接受同样的 `execution_receipts`。服务端用 `POST /v1/executions` 的同名字段传入这些版本。省略时沿用原始提议和工具返回形成证据。

### 整理技能时读取工具返回

如果相同操作在不同状态下会收到不同结果，可将高级装配的 `lessons` 绑定换成 `action.observed_lesson.processor`。它使用既有的有结果轨迹和动作下标，按精确版本回读 `role=tool` 的字符串 `content`。默认用 `order="recent"`，从最近动作向前选择。可设为 `order="first_and_last"`，优先尝试末次和最早的非空返回，再从最近动作向前补足。超预算的整组跳过。每个动作的多条合格返回一起计费，模型仍按动作原序读取。预算只计返回正文字符，模型模板、任务请求和工具参数另有开销。只有本轮提供了非空工具返回的动作可以作为技能出处。没有可用返回时跳过模型调用，没有给出引用或引用了未提供返回的动作时跳过发布，继续整理后续轨迹。

宿主传入 `execution_receipts` 后，提炼和复核只采用列出的具体工具返回版本。同一调用的其他返回仍可通过原始轨迹回读。省略 `execution_receipts` 时，提炼沿用原始调用与工具返回的匹配关系。

```python
from dataclasses import replace
from best_memory import BestMemory, advanced_config, builtin_registry
from best_memory.runtime import EmptyConfig, PluginBinding

base = advanced_config()
config = replace(base, bindings=tuple(
    PluginBinding("lessons", "action.observed_lesson.processor",
                  {"max_chars": 4_000}, {"model": "model"})
    if binding.name == "lessons" else binding
    for binding in base.bindings
))
registry = builtin_registry()
registry.add("host.embedding", "embedding", EmptyConfig, lambda _: embedding)
registry.add("host.model", "model", EmptyConfig, lambda _: model)

async with BestMemory(config, registry, environ={}) as app:
    # 宿主已用 ActionTraceRecorder 提交含独立结果的轨迹。
    await app.engine.run_processor(access, space, "lessons")
```

直接装配时构造 `ObservedActionLessonProcessor(ActionObservationConfig(max_chars=4_000), model)`，按具名处理器传入引擎。该处理器在同一空间范围读取，模型调用前复核父版本及完整来源链。回读不会为工具结果新增正文存储。启用后生成的技能或失败提醒使用独立 ID，仍依赖完整轨迹。已有消费者使用原游标继续处理后续变更。如需重放历史，为新的处理器实例配置独立名称。该能力为可选实验。[工具返回诊断](../../benchmarks/action-formation.md#相同操作可以得到不同观察)

可以在同一个处理器配置中设置 `preceding_observations = true`，让整理模型对照动作前后的证据。只有当前动作与上一动作都有宿主明确指定的执行回执，两组调用及返回按时间分离，且原助手消息都只发出一个调用时，才会将上一组已确认返回作为 `preceding_observations`。同批的并行调用即使只收到一条回执，也会省略前置关联。它与当前返回共用 `max_chars`。预算不足时仍可保留当前完整返回。`execution.preceding_observations` 记录技能引用中有此前观察的动作下标，可在父轨迹按原始回执版本复核。此前观察只是调用前已收到的信息，任务成功仍以独立结果为准。此模式生成独立的技能版本标识，可分别复验普通观察与带前置观察的形成效果。

在此基础上可设 `preceding_references = true`。处理器先按普通观察的顺序选材，再为前一动作的返回已全部确认且已入选的步骤设置 `preceding_observations_from_step`，指向同一输入中的前一动作下标。输入只携带一份原文，保留普通观察本来能放进预算的动作。前一动作未入选、并行、时间重叠或含未确认返回时省略该链接。引用模式单独标识技能，便于同一批执行轨迹下比较形成结果。

设 `verify_lesson = true` 可在后台复核已提议的技能和失败提醒。复核调用前重新确认父轨迹权限及来源版本，默认只检查提议所引用的动作。再设 `verify_timeline = true`，可将 `max_chars` 预算内已选的动作观察按原顺序交给复核模型。记录的动作总数和下标用于识别缺失观察。宿主确认的执行参数与原提议有差异时，时间线复核分别接收两者，工具返回对应实际执行。未引用的观察可用于发现矛盾，支持引文仍须逐字来自提议所引用动作的返回或已核验前置观察。复核通过的记录保留父轨迹及提议的引用范围。复核只发生在形成处理器内，默认关闭。希望独立调度时，将此处理器装配为后台实例。

对已有 `lessons` 处理器，可在 Python 传入 `ActionObservationConfig(max_chars=4000, verify_lesson=True, verify_timeline=True)`，或在 TOML 启用时间线复核。

```toml
[bindings.lessons]
plugin_id = "action.observed_lesson.processor"
dependencies = { model = "background_model" }

[bindings.lessons.options]
max_chars = 4000
verify_lesson = true
verify_timeline = true
```

已有严格复核可以同时设置 `retain_observed_caution = true`。宿主在可信的执行结果中提供 `ExecutionFeedback(..., environment_id="workspace:state-17")` 时，原失败提议未获支持才可收窄为一条历史观察。SDK 逐字核对动作返回后生成提醒，并限定它与派生记录只能参与同环境召回。标识由宿主生成，应随影响这些观察的状态变化更新。召回时将同一值传给 `attributes={"execution_environment": "workspace:state-17"}`。省略标识时只走严格复核，完整支持的经验仍可发布。成功技能采用原复核。该选项默认关闭。

HTTP 用 `POST /v1/executions` 的 `environment_id` 提交标识，随后通过 `POST /v1/recall` 或召回型 `POST /v1/context` 的 `attributes.execution_environment` 提供当前值。环境匹配只用来判断历史观察是否适用。授权、撤回和精确版本的审计回读继续使用原有契约。先前可选实验发布的无标识窄提醒需要由宿主清理或重建，以适用新规则。

### 从技能回读引用的动作

如果调用方需要同时交付技能及其执行依据，可用 `ActionTraceRecorder.read_lesson_steps` 从技能或失败提醒的精确版本回读。它按父轨迹原序返回 `execution.actions` 的直接引用，以及 `execution.preceding_observations` 标记的前置观察组。两组重叠的动作只返回一次。每组第一项是原始调用消息，其余是原始工具返回。宿主提供 `execution_receipts` 时，只回读确认的精确版本。设 `require_execution_receipts=True` 可要求每个引用步骤至少有一条已确认的工具返回。任一步无法满足时，整批回读返回空元组。并行调用可能共享同一条调用消息。启用 `project_calls=True` 后，同一来源的并行调用会各自带不同绝对区间，渲染时可按 `(Evidence.ref, Evidence.spans)` 去重。

```python
recorder = app.runtime.get("actions", ActionTraceRecorder)
steps = await recorder.read_lesson_steps(
    app.engine, read_scope, lesson_ref, allowed_refs=allowed_refs, query=query, project_calls=True,
)
```

高级装配已有 `actions` 绑定，也可以直接构造 `ActionTraceRecorder()`。使用精确引用白名单时，技能版本、父轨迹版本和所有待交付的动作来源版本都须获准。SDK 在同一次回读中核对这些版本和完整父轨迹依赖。有来源失效或任一引用不可交付时，整个读取返回空元组。这是调用方按需启用的证据读取入口，返回的旧参数应作为证据使用。

### 从成功示例回读原始观察

成功示例来自 `action_trace` 时，调用方可用 `ActionTraceRecorder.read_example_steps` 回读原始调用及工具观察。可传入示例正文 `actions` 的零基下标，例如只检查当前问题相关的步骤。省略 `steps` 时回读全部，返回按原动作顺序排列的组。示例、父轨迹及所选步骤的精确版本都须满足本次读取范围。缺少任一所需证据、结果来源已撤回或没有可定位的父轨迹时，返回空元组。启用 `require_execution_receipts=True` 后，每组仅回读宿主确认的返回版本。任一步没有确认返回时，整批为空。`read_step` 也接受同一选项。每组首项仍是助手的原始提议，实际执行参数在所引用回执的 `executed_call` 中。单步执行确认和整局结果由各自的回执提供。

```python
steps = await recorder.read_example_steps(
    engine, access, example_ref, steps=(0, 2),
    allowed_refs=request_refs, project_calls=True, require_execution_receipts=True,
)
```

### 顺序事件窗口

`window.processor` 是可选的确定性形成插件。宿主来源提供 `locator.session` 和整数 `locator.ordinal` 后，按连接、会话及连续序号区间组织 Episode；默认区间宽度为 4。每条窗口至少有两个可保留原文与派生内容的来源，正文保留发生时间、说话人和各原话，sources 记录精确版本。来源更正、移动或撤回时，受影响窗口重新发布；不足两条时撤回窗口。使用同名实例保持固定窗口大小，调整大小时为新代际分配具名消费者。临时来源和禁止长期派生的源均不会进入窗口。

```python
from best_memory.plugins.formation.processors import WindowProcessor
from best_memory.plugins.retrieval.expansion import SourceLineageExpander
from best_memory.plugins.retrieval.ranking import SourceProjectionRanker

# 通过构造函数装配时，processors={"window": WindowProcessor(size=4)}，
# 并在 observe 中等待 window 或启用它为 eager processor。
# 需要只输出原文时，召回流水线组合 SourceLineageExpander 和 SourceProjectionRanker。
```

等价具名配置使用 `PluginBinding("windows", "window.processor", {"size": 4})`，将 windows 加到 processors 与需要等待的 eager_processors 列表。按会话固定宽度组织是可替换策略，不改变其他形成插件和来源模型。可用[合成来源增量更新示例](../../benchmarks/window-formation.md)验证版本、移动和撤回。

自定义存储需要实现 `SemanticStore.source_locators`。处理变更时，插件先查询事件引用的新旧版本定位，再批量查询本空间内相关连接的当前版本定位。前者保留移动前的会话位置，后者设置 `current_only=True` 排除已被替代的版本。只对受影响窗口内允许持久化原文和派生物的当前成员调用 `read_source_for_derivation`。这减少了其他窗口的正文读取，仍会枚举空间内的当前引用，尚未实现按窗口查找的独立索引。
