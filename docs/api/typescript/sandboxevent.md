---
title: SandboxEvent · TypeScript API
pageClass: api-reference api-detail
---

# SandboxEvent {#sandboxevent}

[TypeScript API](../typescript) · [生命周期插件](../typescript#生命周期插件) · [Python 的 `SandboxEvent`](../python/sandboxevent)

通用钩子接收此联合类型。根据 `op` 判断事件种类，或使用专用钩子直接获得具体类型。详见[生命周期事件](../../plugins/events)。

<!-- api:SandboxEvent -->

类型 · `import type { SandboxEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/plugins.mts#L78)

## 成员与类型

| [`SandboxEvent`](#sandboxevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxevent-value" data-path="value" href="#sandboxevent-value"><code>SandboxEvent</code></a><br><code class="api-type"><a href="./workspacetransferevent">WorkspaceTransferEvent</a> &#124; <a href="./sessioninvalidatedevent">SessionInvalidatedEvent</a> &#124; <a href="./sessionopenevent">SessionOpenEvent</a> &#124; <a href="./sessioncloseevent">SessionCloseEvent</a> &#124; <a href="./instanceopenevent">InstanceOpenEvent</a> &#124; <a href="./executionstartevent">ExecutionStartEvent</a> &#124; <a href="./executionendevent">ExecutionEndEvent</a></code><br><small>类型</small> | 生命周期事件的联合类型。按 op 区分，再访问该事件独有的字段。 |

## 定义与源码注释

```ts
/** Narrow on op to access event-specific fields. */
export type SandboxEvent =
  | WorkspaceTransferEvent
  | SessionInvalidatedEvent
  | SessionOpenEvent
  | SessionCloseEvent
  | InstanceOpenEvent
  | ExecutionStartEvent
  | ExecutionEndEvent;
```

<!-- /api -->
