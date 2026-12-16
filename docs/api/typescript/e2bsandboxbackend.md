---
title: E2BSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# E2BSandboxBackend {#e2bsandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `E2BSandboxBackend`](../python/e2bsandboxbackend)

通过 [E2B](../../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `import { E2BSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L592)

## 成员与类型

| [`E2BSandboxBackend`](#e2bsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-name" data-path="name" href="#e2bsandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="e2bsandboxbackend-volumemode" data-path="volumeMode" href="#e2bsandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `constructor`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-constructor" data-path="constructor" href="#e2bsandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./e2bsandboxbackend.html">E2BSandboxBackend</a></code><br><small>构造</small> | 为每个活动会话独占租用一台云实例。 |
| <a class="api-member" id="e2bsandboxbackend-constructor-options" data-path="constructor.options" href="#e2bsandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type"><a href="./cloudbackendoptions.html">CloudBackendOptions</a></code><br><small>参数 · 必填</small> | 实例模板、凭证与池设置。卷模式默认为 sync。 |

## `open`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-open" data-path="open" href="#e2bsandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution.html">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="e2bsandboxbackend-open-scope" data-path="open.scope" href="#e2bsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |
| <a class="api-member" id="e2bsandboxbackend-open-signal" data-path="open.signal" href="#e2bsandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `close`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-close" data-path="close" href="#e2bsandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```ts
/** Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace. */
export declare class E2BSandboxBackend implements SandboxBackend {
  readonly name: string;
  readonly volumeMode: "sync" | "fuse";
  constructor(options: CloudBackendOptions);
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
  close(): Promise<void>;
}
```

<!-- /api -->
