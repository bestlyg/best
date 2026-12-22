---
title: E2BSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# E2BSandboxBackend {#e2bsandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `E2BSandboxBackend`](../python/e2bsandboxbackend)

通过 [E2B](../../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `import { E2BSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/cloud.mts#L155)

**方法索引**　[`constructor`](#e2bsandboxbackend-constructor) · [`openExisting`](#e2bsandboxbackend-openexisting) · [`open`](#e2bsandboxbackend-open) · [`close`](#e2bsandboxbackend-close)

## 成员与类型

| [`E2BSandboxBackend`](#e2bsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#e2bsandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="e2bsandboxbackend-sharedsyncinput" data-path="sharedSyncInput" href="#e2bsandboxbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="e2bsandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#e2bsandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="e2bsandboxbackend-name" data-path="name" href="#e2bsandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="e2bsandboxbackend-supportsprocess" data-path="supportsProcess" href="#e2bsandboxbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="e2bsandboxbackend-supportscommands" data-path="supportsCommands" href="#e2bsandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="e2bsandboxbackend-supportsincremental" data-path="supportsIncremental" href="#e2bsandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="e2bsandboxbackend-volumemode" data-path="volumeMode" href="#e2bsandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `constructor`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-constructor" data-path="constructor" href="#e2bsandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./e2bsandboxbackend">E2BSandboxBackend</a></code><br><small>构造</small> | 为每个活动会话独占租用一台云实例。 |
| <a class="api-member" id="e2bsandboxbackend-constructor-options" data-path="constructor.options" href="#e2bsandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type"><a href="./cloudbackendoptions">CloudBackendOptions</a></code><br><small>参数 · 必填</small> | 实例模板、凭证与池设置。卷模式默认为 sync。 |

## `openExisting`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `openExisting` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-openexisting" data-path="openExisting" href="#e2bsandboxbackend-openexisting"><code>openExisting()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 仅取得本后端空闲池中匹配身份、版本和实例 ID 的句柄。未命中会报错，调用方负责关闭句柄。 |
| <a class="api-member" id="e2bsandboxbackend-openexisting-scope" data-path="openExisting.scope" href="#e2bsandboxbackend-openexisting-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 受信宿主提供的会话上下文。 |
| <a class="api-member" id="e2bsandboxbackend-openexisting-instanceid" data-path="openExisting.instanceId" href="#e2bsandboxbackend-openexisting-instanceid"><code>instanceId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已知的云实例标识。 |
| <a class="api-member" id="e2bsandboxbackend-openexisting-signal" data-path="openExisting.signal" href="#e2bsandboxbackend-openexisting-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选 · 默认 `new AbortController().signal`</small> | 已取消的请求不会取出实例。 |

## `open`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-open" data-path="open" href="#e2bsandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="e2bsandboxbackend-open-scope" data-path="open.scope" href="#e2bsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="e2bsandboxbackend-open-signal" data-path="open.signal" href="#e2bsandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `close`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-close" data-path="close" href="#e2bsandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```ts
/** Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace. */
export declare class E2BSandboxBackend extends SandboxBackend {
  readonly name: string;
  readonly supportsProcess = true;
  readonly supportsCommands = true;
  readonly supportsIncremental = true;
  readonly volumeMode: "sync" | "fuse";
  constructor(options: CloudBackendOptions);
  /** Claim only an idle lease of this exact identity and ID. Never allocate. */
  openExisting(
    scope: SessionScope,
    instanceId: string,
    signal?: AbortSignal,
  ): Promise<BackendExecution>;
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
  close(): Promise<void>;
}
```

<!-- /api -->
