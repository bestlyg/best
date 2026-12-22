---
title: CubeSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# CubeSandboxBackend {#cubesandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `CubeSandboxBackend`](../python/cubesandboxbackend)

使用 [Cube](../../backend/cube) 的控制面和私有来宾入口。`endpoint` 与 `sandboxUrl` 都需要提供，默认服务卷模式为 `fuse`。参数结构见 [CubeBackendOptions](./cubebackendoptions)。

<!-- api:CubeSandboxBackend -->

类 · `import { CubeSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/cloud.mts#L458)

**方法索引**　[`constructor`](#cubesandboxbackend-constructor) · [`openExisting`](#cubesandboxbackend-openexisting) · [`open`](#cubesandboxbackend-open) · [`close`](#cubesandboxbackend-close)

## 成员与类型

| [`CubeSandboxBackend`](#cubesandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#cubesandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="cubesandboxbackend-sharedsyncinput" data-path="sharedSyncInput" href="#cubesandboxbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="cubesandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#cubesandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="cubesandboxbackend-supportsprocess" data-path="supportsProcess" href="#cubesandboxbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="cubesandboxbackend-supportscommands" data-path="supportsCommands" href="#cubesandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">true</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="cubesandboxbackend-supportsincremental" data-path="supportsIncremental" href="#cubesandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="cubesandboxbackend-volumemode" data-path="volumeMode" href="#cubesandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="cubesandboxbackend-name" data-path="name" href="#cubesandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `constructor`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-constructor" data-path="constructor" href="#cubesandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./cubesandboxbackend">CubeSandboxBackend</a></code><br><small>构造</small> | 通过兼容 E2B 的控制面申请实例。 |
| <a class="api-member" id="cubesandboxbackend-constructor-options" data-path="constructor.options" href="#cubesandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type"><a href="./cubebackendoptions">CubeBackendOptions</a></code><br><small>参数 · 必填</small> | 在 CloudBackendOptions 上补充控制面和来宾地址，卷模式默认为 fuse。 |

## `openExisting`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `openExisting` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-openexisting" data-path="openExisting" href="#cubesandboxbackend-openexisting"><code>openExisting()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 仅取得本后端空闲池中匹配身份、版本和实例 ID 的句柄。未命中会报错，调用方负责关闭句柄。 |
| <a class="api-member" id="cubesandboxbackend-openexisting-scope" data-path="openExisting.scope" href="#cubesandboxbackend-openexisting-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 受信宿主提供的会话上下文。 |
| <a class="api-member" id="cubesandboxbackend-openexisting-instanceid" data-path="openExisting.instanceId" href="#cubesandboxbackend-openexisting-instanceid"><code>instanceId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 已知的云实例标识。 |
| <a class="api-member" id="cubesandboxbackend-openexisting-signal" data-path="openExisting.signal" href="#cubesandboxbackend-openexisting-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选 · 默认 `new AbortController().signal` · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 已取消的请求不会取出实例。 |

## `open`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-open" data-path="open" href="#cubesandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="cubesandboxbackend-open-scope" data-path="open.scope" href="#cubesandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="cubesandboxbackend-open-signal" data-path="open.signal" href="#cubesandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `close`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-close" data-path="close" href="#cubesandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```ts
/** Use an E2B-compatible control plane and a separately authenticated guest endpoint. */
export declare class CubeSandboxBackend extends E2BSandboxBackend {
  readonly name: string;
  constructor(options: CubeBackendOptions);
}
```

<!-- /api -->
