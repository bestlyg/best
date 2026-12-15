---
title: InstanceOpenEvent · TypeScript API
pageClass: api-reference api-detail
---

# InstanceOpenEvent {#instanceopenevent}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `InstanceOpenEvent`](../python/instanceopenevent)

首次打开后端执行句柄时发送。使用默认延迟启动时，此事件可能晚于第一次 `execution.start`。只读写文件的会话可能没有这个事件。

<!-- api:InstanceOpenEvent -->

接口 · `import type { InstanceOpenEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/plugins.mts#L18)

## 成员与类型

| [`InstanceOpenEvent`](#instanceopenevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instanceopenevent-op" data-path="op" href="#instanceopenevent-op"><code>op</code></a><br><code class="api-type">"instance.open"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="instanceopenevent-sandboxid" data-path="sandboxId" href="#instanceopenevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="instanceopenevent-backend" data-path="backend" href="#instanceopenevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="instanceopenevent-instanceid" data-path="instanceId" href="#instanceopenevent-instanceid"><code>instanceId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | instance.open 记录的后端实例号。具体后端可能不提供。 |

## 定义与源码注释

```ts
/** The backend has opened an execution handle. Provider IDs are optional. */
export interface InstanceOpenEvent {
  readonly op: "instance.open";
  readonly sandboxId: string;
  readonly backend: string;
  readonly instanceId?: string;
}
```

<!-- /api -->
