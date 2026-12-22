---
title: MacOSSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# MacOSSandboxBackend {#macossandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `MacOSSandboxBackend`](../python/macossandboxbackend)

使用 [macOS Seatbelt](../../backend/macos)，默认通过 [WebDAV](../../volumes/webdav) 按需读取只读服务卷。默认模式下，可写服务卷同步回写。显式选择 `fuse` 需要 macFUSE 5 和 `koffi`，遇到可写服务卷会拒绝执行。选择 `sync` 可跳过挂载。

<!-- api:MacOSSandboxBackend -->

类 · `import { MacOSSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L46)

**方法索引**　[`constructor`](#macossandboxbackend-constructor) · [`open`](#macossandboxbackend-open) · [`close`](#macossandboxbackend-close) · [`run`](#macossandboxbackend-run)

## 成员与类型

| [`MacOSSandboxBackend`](#macossandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#macossandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="macossandboxbackend-sharedsyncinput" data-path="sharedSyncInput" href="#macossandboxbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="macossandboxbackend-name" data-path="name" href="#macossandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="macossandboxbackend-supportsprocess" data-path="supportsProcess" href="#macossandboxbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="macossandboxbackend-supportscommands" data-path="supportsCommands" href="#macossandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="macossandboxbackend-supportsincremental" data-path="supportsIncremental" href="#macossandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="macossandboxbackend-platform" data-path="platform" href="#macossandboxbackend-platform"><code>platform</code></a><br><code class="api-type">"darwin"</code><br><small>只读 · 属性</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |
| <a class="api-member" id="macossandboxbackend-volumemode" data-path="volumeMode" href="#macossandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"webdav" &#124; "fuse" &#124; "sync"</code><br><small>只读 · 属性</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#macossandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="macossandboxbackend-python" data-path="python" href="#macossandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="macossandboxbackend-runtimepaths" data-path="runtimePaths" href="#macossandboxbackend-runtimepaths"><code>runtimePaths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 属性</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## `constructor`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-constructor" data-path="constructor" href="#macossandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./macossandboxbackend">MacOSSandboxBackend</a></code><br><small>构造</small> | 使用 macOS 的本地隔离环境。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts" data-path="constructor.opts" href="#macossandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./localbackendoptions">LocalBackendOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 默认以 webdav 按需读取只读服务卷，可显式选择 sync 或 fuse。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#macossandboxbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-python" data-path="constructor.opts.python" href="#macossandboxbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-runtimepaths" data-path="constructor.opts.runtimePaths" href="#macossandboxbackend-constructor-opts-runtimepaths"><code>opts.<wbr>runtimePaths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## `open`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-open" data-path="open" href="#macossandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="macossandboxbackend-open-scope" data-path="open.scope" href="#macossandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [SandboxBackend](./sandboxbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="macossandboxbackend-open-signal" data-path="open.signal" href="#macossandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填 · 来自 [SandboxBackend](./sandboxbackend)</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `close`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-close" data-path="close" href="#macossandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `run`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-run" data-path="run" href="#macossandboxbackend-run"><code>run()</code></a><br><code class="api-type">Promise&lt;import("./contracts.mjs").<a href="./backendreply">BackendReply</a>&gt;</code><br><small>方法返回</small> | 无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。 |
| <a class="api-member" id="macossandboxbackend-run-scope" data-path="run.scope" href="#macossandboxbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="macossandboxbackend-run-frame" data-path="run.frame" href="#macossandboxbackend-run-frame"><code>frame</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="macossandboxbackend-run-dispatch" data-path="run.dispatch" href="#macossandboxbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="macossandboxbackend-run-signal" data-path="run.signal" href="#macossandboxbackend-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |

## 定义与源码注释

```ts
/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export declare class MacOSSandboxBackend extends SandboxBackend {
  readonly name: string;
  readonly supportsProcess = true;
  readonly supportsCommands = true;
  readonly supportsIncremental = true;
  readonly platform = "darwin";
  readonly volumeMode: "webdav" | "fuse" | "sync";
  readonly readOnlyFuse = true;
  readonly python: string;
  readonly runtimePaths: readonly string[];
  constructor(opts?: LocalBackendOptions);
  run(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<import("./contracts.mjs").BackendReply>;
}
```

<!-- /api -->
