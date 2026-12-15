---
title: SessionCloseEvent · TypeScript API
pageClass: api-reference api-detail
---

# SessionCloseEvent {#sessioncloseevent}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `SessionCloseEvent`](../python/sessioncloseevent)

会话离开活动列表后发送一次。预启动失败也会触发关闭事件。收到关闭事件不代表所有脚本都成功。

<!-- api:SessionCloseEvent -->

接口 · `import type { SessionCloseEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/plugins.mts#L11)

## 成员与类型

| [`SessionCloseEvent`](#sessioncloseevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessioncloseevent-op" data-path="op" href="#sessioncloseevent-op"><code>op</code></a><br><code class="api-type">"session.close"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="sessioncloseevent-sandboxid" data-path="sandboxId" href="#sessioncloseevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sessioncloseevent-backend" data-path="backend" href="#sessioncloseevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |

## 定义与源码注释

```ts
/** The session has left the registry, including after a failed start. */
export interface SessionCloseEvent {
  readonly op: "session.close";
  readonly sandboxId: string;
  readonly backend: string;
}
```

<!-- /api -->
