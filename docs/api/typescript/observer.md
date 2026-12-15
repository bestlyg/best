---
title: Observer · TypeScript API
pageClass: api-reference api-detail
---

# Observer {#observer}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口) · [Python 的 `Observer`](../python/observer)

用 `record` 同步接收[生命周期事件](../../plugins/observer)。`execution.start` 在入队时产生，`execution.end` 带有 `status` 和包括排队时间的 `elapsedMs`。多个观察者可放入 `plugins`。

<!-- api:Observer -->

接口 · `import type { Observer } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L112)

## `record`

| [`Observer`](#observer) · `record` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="observer-record" data-path="record" href="#observer-record"><code>record()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 同步消费一次生命周期通知。慢操作宜交给外部队列。 |
| <a class="api-member" id="observer-record-event" data-path="record.event" href="#observer-record-event"><code>event</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, unknown&gt;&gt;</code><br><small>参数 · 必填</small> | 只包含生命周期元数据的事件对象，字段随 op 变化。 |
| <a class="api-member" id="observer-record-event-op" data-path="record.event.op" href="#observer-record-event-op"><code>event.<wbr>op</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="observer-record-event-backend" data-path="record.event.backend" href="#observer-record-event-backend"><code>event.<wbr>backend</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="observer-record-event-sandboxid" data-path="record.event.sandboxId" href="#observer-record-event-sandboxid"><code>event.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="observer-record-event-instanceid" data-path="record.event.instanceId" href="#observer-record-event-instanceid"><code>event.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 可选 · 调用约定</small> | instance.open 记录的后端实例号。具体后端可能不提供。 |
| <a class="api-member" id="observer-record-event-callid" data-path="record.event.callId" href="#observer-record-event-callid"><code>event.<wbr>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="observer-record-event-kind" data-path="record.event.kind" href="#observer-record-event-kind"><code>event.<wbr>kind</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | execution.start 中要运行的语言名称。 |
| <a class="api-member" id="observer-record-event-elapsedms" data-path="record.event.elapsedMs" href="#observer-record-event-elapsedms"><code>event.<wbr>elapsedMs</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | execution.end 中从提交到结束的耗时毫秒数，包含排队时间。 |
| <a class="api-member" id="observer-record-event-status" data-path="record.event.status" href="#observer-record-event-status"><code>event.<wbr>status</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。 |

## 定义与源码注释

```ts
/** Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path. */
export interface Observer {
  record(event: Readonly<Record<string, unknown>>): void;
}
```

<!-- /api -->
