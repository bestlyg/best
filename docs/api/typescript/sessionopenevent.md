---
title: SessionOpenEvent · TypeScript API
pageClass: api-reference api-detail
---

# SessionOpenEvent {#sessionopenevent}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `SessionOpenEvent`](../python/sessionopenevent)

打开会话时发送一次。此时已经可用 `box.list()` 查询会话。延迟启动时不会立即分配实例。

<!-- api:SessionOpenEvent -->

接口 · `import type { SessionOpenEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/plugins.mts#L4)

## 成员与类型

| [`SessionOpenEvent`](#sessionopenevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessionopenevent-op" data-path="op" href="#sessionopenevent-op"><code>op</code></a><br><code class="api-type">"session.open"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="sessionopenevent-sandboxid" data-path="sandboxId" href="#sessionopenevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sessionopenevent-backend" data-path="backend" href="#sessionopenevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |

## 定义与源码注释

```ts
/** A new session is visible in the active registry. Compute may still be deferred. */
export interface SessionOpenEvent {
  readonly op: "session.open";
  readonly sandboxId: string;
  readonly backend: string;
}
```

<!-- /api -->
