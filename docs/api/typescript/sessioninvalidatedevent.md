---
title: SessionInvalidatedEvent · TypeScript API
pageClass: api-reference api-detail
---

# SessionInvalidatedEvent {#sessioninvalidatedevent}

[TypeScript API](../typescript) · [Python 的 `SessionInvalidatedEvent`](../python/sessioninvalidatedevent)

主动撤销或生命周期过期时触发一次。宿主应停止复用旧终端和句柄，正常关闭只触发关闭事件。

<!-- api:SessionInvalidatedEvent -->

接口 · `import type { SessionInvalidatedEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/plugins.mts#L20)

## 成员与类型

| [`SessionInvalidatedEvent`](#sessioninvalidatedevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessioninvalidatedevent-op" data-path="op" href="#sessioninvalidatedevent-op"><code>op</code></a><br><code class="api-type">"session.invalidated"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，用于区分会话、实例、执行和工作区传输事件。 |
| <a class="api-member" id="sessioninvalidatedevent-sandboxid" data-path="sandboxId" href="#sessioninvalidatedevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sessioninvalidatedevent-backend" data-path="backend" href="#sessioninvalidatedevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="sessioninvalidatedevent-reason" data-path="reason" href="#sessioninvalidatedevent-reason"><code>reason</code></a><br><code class="api-type">(typeof invalidations)&#91;number&#93;</code><br><small>只读 · 字段 · 必填</small> | 身份变更 identity_changed、配置变更 configuration_changed、权限撤销 permission_revoked、过期 instance_expired、回收 instance_reclaimed 或断连 connection_lost。 |

## 定义与源码注释

```ts
export interface SessionInvalidatedEvent {
  readonly op: "session.invalidated";
  readonly sandboxId: string;
  readonly backend: string;
  readonly reason: (typeof invalidations)[number];
}
```

<!-- /api -->
