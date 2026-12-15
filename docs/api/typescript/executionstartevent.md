---
title: ExecutionStartEvent · TypeScript API
pageClass: api-reference api-detail
---

# ExecutionStartEvent {#executionstartevent}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `ExecutionStartEvent`](../python/executionstartevent)

脚本进入执行队列时发送。可用会话标识和调用编号关联 [ExecutionEndEvent](./executionendevent)。事件不包含脚本正文和环境变量。

<!-- api:ExecutionStartEvent -->

接口 · `import type { ExecutionStartEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/plugins.mts#L26)

## 成员与类型

| [`ExecutionStartEvent`](#executionstartevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionstartevent-op" data-path="op" href="#executionstartevent-op"><code>op</code></a><br><code class="api-type">"execution.start"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="executionstartevent-sandboxid" data-path="sandboxId" href="#executionstartevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="executionstartevent-backend" data-path="backend" href="#executionstartevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="executionstartevent-callid" data-path="callId" href="#executionstartevent-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="executionstartevent-kind" data-path="kind" href="#executionstartevent-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind.html">RuntimeKind</a></code><br><small>只读 · 字段 · 必填</small> | execution.start 中要运行的语言名称。 |

## 定义与源码注释

```ts
/** An enabled execution has entered the queue. Script contents are excluded. */
export interface ExecutionStartEvent {
  readonly op: "execution.start";
  readonly sandboxId: string;
  readonly backend: string;
  readonly callId: string;
  readonly kind: RuntimeKind;
}
```

<!-- /api -->
