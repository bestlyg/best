---
title: ExecutionEndEvent · TypeScript API
pageClass: api-reference api-detail
---

# ExecutionEndEvent {#executionendevent}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `ExecutionEndEvent`](../python/executionendevent)

终态事件包含最终状态和总耗时。执行超时只计算轮到本次调用后的时间。对比[执行和排队耗时](../../plugins/events)。

<!-- api:ExecutionEndEvent -->

接口 · `import type { ExecutionEndEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/plugins.mts#L35)

## 成员与类型

| [`ExecutionEndEvent`](#executionendevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionendevent-op" data-path="op" href="#executionendevent-op"><code>op</code></a><br><code class="api-type">"execution.end"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="executionendevent-sandboxid" data-path="sandboxId" href="#executionendevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="executionendevent-backend" data-path="backend" href="#executionendevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="executionendevent-callid" data-path="callId" href="#executionendevent-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="executionendevent-status" data-path="status" href="#executionendevent-status"><code>status</code></a><br><code class="api-type">"succeeded" &#124; "failed" &#124; "timed_out" &#124; "cancelled"</code><br><small>只读 · 字段 · 必填</small> | execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。 |
| <a class="api-member" id="executionendevent-elapsedms" data-path="elapsedMs" href="#executionendevent-elapsedms"><code>elapsedMs</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 从提交到结束的毫秒数，包含启动钩子和排队耗时，不含结束钩子。 |

## 定义与源码注释

```ts
/** Final status and elapsed milliseconds since submission, including queue time. */
export interface ExecutionEndEvent {
  readonly op: "execution.end";
  readonly sandboxId: string;
  readonly backend: string;
  readonly callId: string;
  readonly status: "succeeded" | "failed" | "timed_out" | "cancelled";
  readonly elapsedMs: number;
}
```

<!-- /api -->
