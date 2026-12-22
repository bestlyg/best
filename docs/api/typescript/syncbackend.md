---
title: SyncBackend · TypeScript API
pageClass: api-reference api-detail
---

# SyncBackend {#syncbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `SyncBackend`](../python/syncbackend)

用一个异步回调连接已有的隔离执行服务。SDK 负责整理授权文件、核对返回路径和提交差异。详见[同步接入自有服务](../../backend/sync)。

<!-- api:SyncBackend -->

类 · `import { SyncBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/sync.mts#L45)

## 成员与类型

| [`SyncBackend`](#syncbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-supportsprocess" data-path="supportsProcess" href="#syncbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="syncbackend-supportscommands" data-path="supportsCommands" href="#syncbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="syncbackend-supportsnetwork" data-path="supportsNetwork" href="#syncbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="syncbackend-supportsincremental" data-path="supportsIncremental" href="#syncbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="syncbackend-readonlyfuse" data-path="readOnlyFuse" href="#syncbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="syncbackend-sharedsyncinput" data-path="sharedSyncInput" href="#syncbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="syncbackend-name" data-path="name" href="#syncbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="syncbackend-volumemode" data-path="volumeMode" href="#syncbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync"</code><br><small>只读 · 属性</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |

## `constructor`

| [`SyncBackend`](#syncbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-constructor" data-path="constructor" href="#syncbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./syncbackend">SyncBackend</a></code><br><small>构造</small> | 适配已有的隔离执行服务。仅支持同步挂载。 |
| <a class="api-member" id="syncbackend-constructor-execute" data-path="constructor.execute" href="#syncbackend-constructor-execute"><code>execute</code></a><br><code class="api-type">(request: <a href="./syncrequest">SyncRequest</a>, signal: AbortSignal) =&gt; Promise&lt;<a href="./syncresult">SyncResult</a>&gt;</code><br><small>参数 · 必填</small> | 受信的异步回调。每次调用负责把文件送入隔离环境、运行任务并清理，禁止在宿主直接执行脚本。 |
| <a class="api-member" id="syncbackend-constructor-execute-request" data-path="constructor.execute.request" href="#syncbackend-constructor-execute-request"><code>execute.<wbr>request</code></a><br><code class="api-type"><a href="./syncrequest">SyncRequest</a></code><br><small>参数 · 必填</small> | 经过权限过滤的字节快照与本次脚本参数。 |
| <a class="api-member" id="syncbackend-constructor-execute-signal" data-path="constructor.execute.signal" href="#syncbackend-constructor-execute-signal"><code>execute.<wbr>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后终止任务并回收资源。 |
| <a class="api-member" id="syncbackend-constructor-execute-return" data-path="constructor.execute.return" href="#syncbackend-constructor-execute-return"><code>execute.<wbr>return</code></a><br><code class="api-type">Promise&lt;<a href="./syncresult">SyncResult</a>&gt;</code><br><small>返回</small> | 返回输出、退出状态及变更的路径。 |

## `close`

| [`SyncBackend`](#syncbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-close" data-path="close" href="#syncbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`SyncBackend`](#syncbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-open" data-path="open" href="#syncbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="syncbackend-open-scope" data-path="open.scope" href="#syncbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="syncbackend-open-signal" data-path="open.signal" href="#syncbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## 定义与源码注释

```ts
/** Bridge a trusted isolated job API using absolute paths and bytes, without a local execution process. */
export declare class SyncBackend extends SandboxBackend {
  readonly sharedSyncInput = true;
  readonly name: string;
  readonly volumeMode = "sync";
  constructor(
    execute: (
      request: SyncRequest,
      signal: AbortSignal,
    ) => Promise<SyncResult>,
  );
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
}
```

<!-- /api -->
