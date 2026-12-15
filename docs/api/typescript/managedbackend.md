---
title: ManagedBackend · TypeScript API
pageClass: api-reference api-detail
---

# ManagedBackend {#managedbackend}

[TypeScript API](../typescript)

通过受信 Unix 套接字连接实例管理器。

<!-- api:ManagedBackend -->

类 · `import { ManagedBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/managed.mts#L74)

## 成员与类型

| [`ManagedBackend`](#managedbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-volumemode" data-path="volumeMode" href="#managedbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>只读 · 属性</small> | 与管理器一致的服务卷模式。默认 sync，按需选择 fuse 或 webdav。 |
| <a class="api-member" id="managedbackend-name" data-path="name" href="#managedbackend-name"><code>name</code></a><br><code class="api-type">"managed"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `constructor`

| [`ManagedBackend`](#managedbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-constructor" data-path="constructor" href="#managedbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./managedbackend.html">ManagedBackend</a></code><br><small>构造</small> | 创建管理器客户端，首次申请计算实例时建立连接。 |
| <a class="api-member" id="managedbackend-constructor-socketpath" data-path="constructor.socketPath" href="#managedbackend-constructor-socketpath"><code>socketPath</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 管理器的私有 Unix 套接字路径。 |
| <a class="api-member" id="managedbackend-constructor-volumemode" data-path="constructor.volumeMode" href="#managedbackend-constructor-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>参数 · 可选 · 默认 `"sync"`</small> | 与管理器执行端一致的服务卷模式，默认 sync。 |

## `status`

| [`ManagedBackend`](#managedbackend) · `status` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-status" data-path="status" href="#managedbackend-status"><code>status()</code></a><br><code class="api-type">Promise&lt;{ instanceId: string &#124; null; leases: number; retired: boolean; }&#91;&#93;&gt;</code><br><small>方法返回</small> | 查询实例编号、租用数量与退役状态，查询本身不申请实例。 |
| <a class="api-member" id="managedbackend-status-return-instanceid" data-path="status.return.instanceId" href="#managedbackend-status-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">string &#124; null</code><br><small>字段 · 必填</small> | 执行后端分配的实例编号。 |
| <a class="api-member" id="managedbackend-status-return-leases" data-path="status.return.leases" href="#managedbackend-status-return-leases"><code>返回值.<wbr>leases</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 当前持有的租约数量。 |
| <a class="api-member" id="managedbackend-status-return-retired" data-path="status.return.retired" href="#managedbackend-status-return-retired"><code>返回值.<wbr>retired</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填</small> | 实例是否已停止接受新任务。 |

## `open`

| [`ManagedBackend`](#managedbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-open" data-path="open" href="#managedbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution.html">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 为会话申请租约。收到中断后，该句柄不能再次提交脚本。 |
| <a class="api-member" id="managedbackend-open-scope" data-path="open.scope" href="#managedbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |
| <a class="api-member" id="managedbackend-open-signal" data-path="open.signal" href="#managedbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## 定义与源码注释

```ts
/** Use a private Unix socket to obtain one non-replayable lease per session. */
export declare class ManagedBackend implements SandboxBackend {
  readonly volumeMode: "sync" | "fuse" | "webdav";
  readonly name = "managed";
  constructor(socketPath: string, volumeMode?: "sync" | "fuse" | "webdav");
  /** Read provider IDs, active lease counts and retirement state without opening a lease. */
  status(): Promise<
    {
      instanceId: string | null;
      leases: number;
      retired: boolean;
    }[]
  >;
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
}
```

<!-- /api -->
