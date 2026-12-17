---
title: SandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# SandboxBackend {#sandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `SandboxBackend`](../python/sandboxbackend)

[后端抽象类](../../backend/custom)。子类声明 `name` 和能力，按会话实现 `open`。返回的 [BackendExecution](./backendexecution) 由会话关闭，后端的 `close` 在所有会话结束后释放共享资源。

<!-- api:SandboxBackend -->

类 · `import { SandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L305)

## 成员与类型

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" data-path="name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volumemode" data-path="volumeMode" href="#sandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav" &#124; "projfs"</code><br><small>只读 · 属性</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="sandboxbackend-supportscommands" data-path="supportsCommands" href="#sandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="sandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#sandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="sandboxbackend-supportsincremental" data-path="supportsIncremental" href="#sandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="sandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#sandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |

## `open`

| [`SandboxBackend`](#sandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-open" data-path="open" href="#sandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 打开当前会话的执行句柄。返回 BackendExecution 句柄，按会话处理执行、取消和回收。 |
| <a class="api-member" id="sandboxbackend-open-scope" data-path="open.scope" href="#sandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="sandboxbackend-open-signal" data-path="open.signal" href="#sandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `close`

| [`SandboxBackend`](#sandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-close" data-path="close" href="#sandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```ts
/** Own shared resources and open an execution handle per session. */
export declare abstract class SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav" | "projfs";
  readonly supportsCommands: boolean;
  readonly supportsNetwork: boolean;
  readonly supportsIncremental: boolean;
  readonly readOnlyFuse: boolean;
  abstract open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution>;
  /** Called after the sandbox has closed all its sessions. */
  close(): Promise<void>;
}
```

<!-- /api -->
