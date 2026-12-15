---
title: WorkspaceTransferEvent · TypeScript API
pageClass: api-reference api-detail
---

# WorkspaceTransferEvent {#workspacetransferevent}

[TypeScript API](../typescript)

观察增量工作区发送和接收的原始字节数。

<!-- api:WorkspaceTransferEvent -->

接口 · `import type { WorkspaceTransferEvent } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/plugins.mts#L45)

## 成员与类型

| [`WorkspaceTransferEvent`](#workspacetransferevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacetransferevent-op" data-path="op" href="#workspacetransferevent-op"><code>op</code></a><br><code class="api-type">"workspace.transfer"</code><br><small>只读 · 字段 · 必填</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="workspacetransferevent-sandboxid" data-path="sandboxId" href="#workspacetransferevent-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="workspacetransferevent-backend" data-path="backend" href="#workspacetransferevent-backend"><code>backend</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="workspacetransferevent-sentbytes" data-path="sentBytes" href="#workspacetransferevent-sentbytes"><code>sentBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 从 SDK 向 Runner 发送的文件正文总字节数。 |
| <a class="api-member" id="workspacetransferevent-receivedbytes" data-path="receivedBytes" href="#workspacetransferevent-receivedbytes"><code>receivedBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 从 Runner 收回的变化文件正文总字节数。 |

## 定义与源码注释

```ts
/** Raw incremental file bytes transferred for one completed Runner request. */
export interface WorkspaceTransferEvent {
  readonly op: "workspace.transfer";
  readonly sandboxId: string;
  readonly backend: string;
  readonly sentBytes: number;
  readonly receivedBytes: number;
}
```

<!-- /api -->
