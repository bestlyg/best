# 接入后台任务、生命周期和事件

| 需求 | 调用 |
| --- | --- |
| 只提交观察事件 | `observe(..., wait_for=WaitFor.ACCEPTED)` |
| 同步等待指定处理器 | `observe(..., processors=["review", "curate"], wait_for=WaitFor.PUBLISHED)` |
| 同步索引 | `WaitFor.INDEXED` 或 `await engine.sync_index(access, space)` |
| 立即执行某个实例 | `await engine.run_processor(access, space, "review")` |
| 定时处理或变更触发 | `ProcessingSchedule(space, "review", 60, "interval")` 或 `trigger="on_change"` |

`SpaceProcessor` 实例声明 event_names，调度器订阅这些事件，不需要理解 Reviewer、Curator 或其他业务类型。对于向量索引，可以绑定 `index.processor`（依赖 recall 实例）作为具名任务。

```python
from dataclasses import replace
from best_memory import BestMemory, default_config
from best_memory.runtime import PluginBinding, ProcessingSchedule

cfg = default_config()
cfg = replace(cfg, bindings=cfg.bindings + (
    PluginBinding("episodes", "episode.review", dependencies={"store": "store"}),
    PluginBinding("review", "review.processor", dependencies={"reviewer": "episodes"}),
), processors=("review",),
   schedules=(ProcessingSchedule(space, "review", 60, "on_change"),))

async def authorize(space):
    return await host.resolve_background_access(space)

# async with BestMemory(cfg, authorize=authorize) as runtime:
#     await runtime.engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
```

`interval` 周期消费，`on_change` 在事件到达时唤醒并周期补跑。每次执行由宿主重新提供 AccessContext。授权失效时任务不会提交。任务并发通过每空间每消费者锁和存储偏移 CAS 保持一致。失败后同名任务从已提交位置重试。

用户提交后需要立即继续交互时，用 `WaitFor.ACCEPTED` 返回持久化回执，另行配置形成和向量索引的调度。允许索引的正文在提交后便可走词法召回。向量和派生记录随后台进度补齐，读取仍核对当前版本、撤回和请求范围。宿主可以给形成插件和问答链路注入各自的客户端和容量，独立观察用户等待、更新可见性和后台处理积压。等待指定处理器或索引同步的 API 请求应把相应阶段计入在线耗时。

同一个运行时的计划任务需要共享后台容量时，绑定 `interval.scheduler` 并设置 `max_concurrent_runs`。任何周期或变更触发计划都先等待可用名额，再向宿主取得本次运行的授权。关闭时等待已开始的任务完成，排队任务留待后续运行从原消费偏移继续。这个并发设置仅覆盖该进程调度器启动的任务。同步等待的写入、手动触发和每个处理器内部的模型并发由各自的调用或配置管理。

```toml
scheduler = "background"

[bindings.background]
plugin_id = "interval.scheduler"

[bindings.background.options]
max_concurrent_runs = 2
```

## Advanced 后台画像与索引

宿主需要写入后立即继续交互时，可把默认画像改为变更触发，并给同一召回流水线安排独立的向量索引任务。下例使用同一个 `advanced_config()` 提供的形成、检索和证据校验，宿主提供 `space`、`embedding`、`profile_model` 及服务端的 `authorize`。

```python
from dataclasses import replace

from best_memory import BestMemory, WaitFor, advanced_config, builtin_registry
from best_memory.runtime import EmptyConfig, PluginBinding, ProcessingSchedule

config = advanced_config()
config = replace(
    config,
    eager_processors=(),
    processors=(*config.processors, "index"),
    bindings=(
        *config.bindings,
        PluginBinding("index", "index.processor", dependencies={"recall": config.recall}),
    ),
    schedules=tuple(
        ProcessingSchedule(space, processor, 15, "on_change")
        for processor in ("profile", "index")
    ),
)
registry = builtin_registry()
registry.add("host.embedding", "embedding", EmptyConfig, lambda _: embedding)
registry.add("host.model", "model", EmptyConfig, lambda _: profile_model)

async with BestMemory(config, registry, authorize=authorize, environ={}) as memory:
    receipt, *_ = await memory.engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
    first_context = await memory.engine.recall(access, query, budget=12_000)
    progress = await memory.engine.status(access, space, receipt.operation_id)
```

先返回原始事件的持久化回执，允许落库和建立索引的原文可以先经词法通道召回。画像和向量的可见时间取决于各自的消费偏移。写入接口在本次返回前必须等待原文向量时，使用 `WaitFor.INDEXED`。此处的 `eager_processors=()` 让前台等待写入与索引，画像继续由调度器执行。业务需要等画像完成时，可同步点名 `profile`，或用原有的具名处理器进度核对后台完成情况。

HTTP 工厂可复用该装配，将注册表替换成 `server_registry()` 并绑定宿主认证插件。请求以 `"wait_for": "accepted"` 提交观察。待形成的旧版本遇到更正或撤回时，由同一版本检查约束发布和召回。部署时可独立给后台形成注入专用模型客户端和资源配额，并分别记录积压、新鲜度和前台延迟。

## 事件与观察器

`EventBus.subscribe(name, callback)` 返回取消订阅函数。通知包括 runtime.ready、runtime.closing、source.observed、source.revised、source.withdrawn、memory.published、memory.withdrawn、index.advanced、recall.completed、view.resolved。形成插件另产生 reviewer.completed、curation.completed。事件包括名称、可选空间、引用和变更序号；业务观察器不应把通知作为持久化事实，持久游标来自 SemanticStore.changes/offset。

`processor.completed` 在具名处理器成功返回后触发。`event.processor` 提供配置中的实例名，`event.refs` 列出本次提交的记录版本。处理器没有生成修订时仍会收到该通知，此时引用为空。

```python
from best_memory.events import EventBus

events = EventBus()
async def observe(event):
    print(event.name, event.space, event.seq)
unsubscribe = events.subscribe("memory.published", observe)
# async with BestMemory(config, events=events) as runtime: ...
unsubscribe()
```

宿主也可实现 EventObserver，通过 observers 配置具名 binding。替换调度器时继承 SchedulerFactory 和 Scheduler，工厂接收 engine、配置计划与 authorize；运行时调用 start 和 close。第三方 cron 也可以直接调用 run_processor。

## 生命周期

```mermaid
sequenceDiagram
    participant H as 宿主
    participant R as PluginRuntime
    participant E as MemoryEngine
    participant S as Scheduler
    H->>R: 解析配置、拓扑装配
    R->>E: start
    E->>S: 启动计划
    E-->>H: runtime.ready
    H->>E: observe / recall / run_processor
    H->>S: close 并停止触发
    H->>E: close 并等待在途请求
    H->>R: 逆序释放插件
```

使用 async with BestMemory 或直接 async with MemoryEngine。启动失败时释放已装配资源，结束时停止调度、排空、关闭存储与插件。通过 `engine.status(access, space, operation_id)` 获取提交回执和各消费进度。
