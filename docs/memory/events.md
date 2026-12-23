# 事件、进度与召回跟踪

想知道「保存了几次」可以观察进程内通知；想知道「某次保存是否已经处理完」必须查回执与消费位置；想知道「为什么少返回一条」则看单次召回跟踪。三者的可靠性和统计范围不同。

## 进程内通知 {#notifications}

| 场景 | Python | Node |
| --- | --- | --- |
| 实例就绪 | `runtime.ready` | `engine.ready` |
| 新增、更正、撤回来源 | `source.observed`、`source.revised`、`source.withdrawn` | 同名的提交事件 |
| 记忆发布或撤回 | `memory.published`、`memory.withdrawn` | 同名的提交事件 |
| 处理、索引和召回 | `processor.completed`、`index.advanced`、`recall.completed` | 不假设存在同名事件；用操作进度和请求跟踪 |

Python 中为 `BestMemory` 传入 `events`。`EventBus` 顺序等待异步观察者，普通异常会记录警告并继续分发。观察者做慢速网络请求会增加调用耗时，建议只累计指标。下面的回调不打印正文或版本引用。

```python
from collections import Counter
from best_memory import BestMemory
from best_memory.events import EventBus

counts = Counter()
bus = EventBus()

async def count(message):
    counts[message.name] += 1

unsubscribe = bus.subscribe("source.observed", count)
app = BestMemory(events=bus, environ={})
```

退出应用后调用 `unsubscribe()` 解除这次手工订阅。重复提交同一来源版本不会再次产生新增通知。Node 将 `onEvent` 作为同步回调直接调用，回调应自行处理异常；不能因回调抛错就推断存储未提交。

```ts
import { BestMemory } from "best-memory";

const counts = new Map<string, number>();
const app = new BestMemory({
  onEvent({ name }) { counts.set(name, (counts.get(name) ?? 0) + 1); },
});
```

## 可靠进度看回执 {#progress}

使用 `status(access, space, operationId)` 查询保存时返回的操作 ID，Python 对应 `receipt.operation_id`。对已配置的经历处理器检查 `progress.reached("processor:episodes")`。若结果为假，先检查实例是否登记该消费者，再判断是否积压。若为真，只代表该变更已检查，不保证提取出新记忆。

通知不会因为进程重启自动补发。需要断点续跑的消费者走[变更与偏移](./storage)机制，不能只依赖观察者内存中的计数器。

## 单次查询定位掉量 {#trace}

以下片段假定已有启动的 `app` 与请求级 `scope`。每次查询新建一个跟踪对象，避免并发请求共用可变状态。

```python
from best_memory import RecallTrace

trace = RecallTrace(timing=True, composition=True)
items = await app.engine.recall(scope, "ledger", 256, trace=trace)
print(trace.stages, trace.timings_ms, len(items))
```

```ts
import type { RecallTrace } from "best-memory";

const trace: RecallTrace = {};
const items = await app.engine.recall(scope, "ledger", 256, { trace });
console.log(trace.channels, trace.delivered, trace.used, items.length);
```

Python 流水线可记录以下计数。选配阶段可能缺席，补查可能使同一阶段出现多次，不要把整个列表直接转成只保留最后一项的字典。

| 观察到的变化 | 首先检查 |
| --- | --- |
| `candidates` 多，`fused` 少 | 同一版本是否在多个通道反复命中 |
| `fused` 多，`resolved` 少 | 是否仍可回读精确版本，来源或父记忆是否已失效 |
| `eligible` 多，`ranked` 少 | 片段投影、模型使用限制和重排策略 |
| `ranked` 多，`composed` 少 | 总字符预算、标题开销、组装时去重和覆盖规则 |
| `composed` 与 `delivered` 不同 | 后续过滤、补充和返回前的版本复核 |

Node 的 `channels` 记录通道候选量，`delivered` 与 `used` 来自组装阶段。业务侧以实际返回的条目为准。计时阶段可能嵌套或并行，不能把它们相加当作端到端延迟。见[性能调优](./deployment#performance)。
