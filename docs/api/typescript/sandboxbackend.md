---
title: SandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# SandboxBackend {#sandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `SandboxBackend`](../python/sandboxbackend)

[后端抽象类](../../backend/custom)。调用 `SandboxBackend.create` 时，在无状态的 `run` 和管理会话的 `open` 之间二选一。也可以继承基类，声明 `name`，实现 `run` 或覆盖 `open`。命令回调、增量工作区和网络策略均需显式开启。会话先关闭 [BackendExecution](./backendexecution)，最后由后端的 `close` 释放共享资源。

<!-- api:SandboxBackend -->

类 · `import { SandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L313)

**方法索引**　[`run`](#sandboxbackend-run) · [`open`](#sandboxbackend-open) · [`close`](#sandboxbackend-close) · [`create`](#sandboxbackend-create)

## 成员与类型

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" data-path="name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volumemode" data-path="volumeMode" href="#sandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav" &#124; "projfs"</code><br><small>只读 · 属性</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="sandboxbackend-platform" data-path="platform" href="#sandboxbackend-platform"><code>platform</code></a><br><code class="api-type">NodeJS.Platform</code><br><small>只读 · 属性 · 可选</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |
| <a class="api-member" id="sandboxbackend-supportsprocess" data-path="supportsProcess" href="#sandboxbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="sandboxbackend-supportscommands" data-path="supportsCommands" href="#sandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="sandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#sandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="sandboxbackend-sharedsyncinput" data-path="sharedSyncInput" href="#sandboxbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="sandboxbackend-supportsincremental" data-path="supportsIncremental" href="#sandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="sandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#sandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |

## `run`

| [`SandboxBackend`](#sandboxbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-run" data-path="run" href="#sandboxbackend-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./backendreply">BackendReply</a>&gt;</code><br><small>方法返回 · 可选</small> | 无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。 |
| <a class="api-member" id="sandboxbackend-run-scope" data-path="run.scope" href="#sandboxbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="sandboxbackend-run-frame" data-path="run.frame" href="#sandboxbackend-run-frame"><code>frame</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="sandboxbackend-run-dispatch" data-path="run.dispatch" href="#sandboxbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="sandboxbackend-run-signal" data-path="run.signal" href="#sandboxbackend-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |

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

## `create`

| [`SandboxBackend`](#sandboxbackend) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-create" data-path="create" href="#sandboxbackend-create"><code>create()</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>静态 · 方法返回</small> | 创建后端。每次独立完成任务时传 run，按会话分配资源时传 open，二者只能选择一个。 |
| <a class="api-member" id="sandboxbackend-create-options" data-path="create.options" href="#sandboxbackend-create-options"><code>options</code></a><br><code class="api-type">object</code><br><small>参数 · 必填</small> | 后端名称、执行方式、能力声明和可选的共享清理函数。 |
| <a class="api-member" id="sandboxbackend-create-options-name" data-path="create.options.name" href="#sandboxbackend-create-options-name"><code>options.<wbr>name</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 事件中的后端名称。必须是非空字符串，不用于选择驱动。 |
| <a class="api-member" id="sandboxbackend-create-options-close" data-path="create.options.close" href="#sandboxbackend-create-options-close"><code>options.<wbr>close</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a>&#91;"close"&#93;</code><br><small>字段 · 可选</small> | 所有会话结束后释放共享资源。省略时无需额外清理。 |
| <a class="api-member" id="sandboxbackend-create-options-supportscommands" data-path="create.options.supportsCommands" href="#sandboxbackend-create-options-supportscommands"><code>options.<wbr>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否处理命令回调。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-options-sharedsyncinput" data-path="create.options.sharedSyncInput" href="#sandboxbackend-create-options-sharedsyncinput"><code>options.<wbr>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 将工作区的文件数量和字节限制应用到所有同步输入的合计。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-options-supportsincremental" data-path="create.options.supportsIncremental" href="#sandboxbackend-create-options-supportsincremental"><code>options.<wbr>supportsIncremental</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否处理增量工作区的分块与清理。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-options-supportsnetwork" data-path="create.options.supportsNetwork" href="#sandboxbackend-create-options-supportsnetwork"><code>options.<wbr>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否能实施网络策略。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-options-run" data-path="create.options.run" href="#sandboxbackend-create-options-run"><code>options.<wbr>run</code></a><br><code class="api-type">NonNullable&lt;<a href="./sandboxbackend">SandboxBackend</a>&#91;"run"&#93;&gt;</code><br><small>字段 · 二选一</small> | 按调用接收作用域、协议帧和回调。默认 open 将作用域绑定到本次会话。 |
| <a class="api-member" id="sandboxbackend-create-options-open" data-path="create.options.open" href="#sandboxbackend-create-options-open"><code>options.<wbr>open</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a>&#91;"open"&#93;</code><br><small>字段 · 二选一</small> | 按会话返回独立的 BackendExecution 句柄。与 run 互斥。 |

## 定义与源码注释

```ts
/** Implement run for independent calls, or open for a session-owned execution. */
export declare abstract class SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav" | "projfs";
  readonly platform?: NodeJS.Platform;
  readonly supportsProcess: boolean;
  readonly supportsCommands: boolean;
  readonly supportsNetwork: boolean;
  readonly sharedSyncInput: boolean;
  readonly supportsIncremental: boolean;
  readonly readOnlyFuse: boolean;
  /** Stateless entry point, bound to each session by the default open. */
  run?(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;
  /** Override to acquire a session-specific resource. */
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
  /** Called after the sandbox has closed all its sessions. */
  close(): Promise<void>;
  /** Build a backend with exactly one run or open callback and optional shared cleanup. */
  static create(
    options: {
      name: string;
      close?: SandboxBackend["close"];
      supportsCommands?: boolean;
      sharedSyncInput?: boolean;
      supportsIncremental?: boolean;
      supportsNetwork?: boolean;
    } & (
      | {
          run: NonNullable<SandboxBackend["run"]>;
          open?: never;
        }
      | {
          open: SandboxBackend["open"];
          run?: never;
        }
    ),
  ): SandboxBackend;
}
```

<!-- /api -->
