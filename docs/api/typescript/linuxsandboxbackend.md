---
title: LinuxSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# LinuxSandboxBackend {#linuxsandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `LinuxSandboxBackend`](../python/linuxsandboxbackend)

使用 [Bubblewrap](../../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。实时挂载需要 Linux 版 `koffi`。工作区可选[增量传输](../../concepts/workspace#传输与提交)，本地目录默认同步，也可显式选择 [bind](../../volumes/bind)。

<!-- api:LinuxSandboxBackend -->

类 · `import { LinuxSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L93)

**方法索引**　[`constructor`](#linuxsandboxbackend-constructor) · [`open`](#linuxsandboxbackend-open) · [`close`](#linuxsandboxbackend-close) · [`run`](#linuxsandboxbackend-run)

## 成员与类型

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#linuxsandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="linuxsandboxbackend-sharedsyncinput" data-path="sharedSyncInput" href="#linuxsandboxbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="linuxsandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#linuxsandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="linuxsandboxbackend-name" data-path="name" href="#linuxsandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="linuxsandboxbackend-supportsprocess" data-path="supportsProcess" href="#linuxsandboxbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="linuxsandboxbackend-supportscommands" data-path="supportsCommands" href="#linuxsandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="linuxsandboxbackend-supportsincremental" data-path="supportsIncremental" href="#linuxsandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="linuxsandboxbackend-platform" data-path="platform" href="#linuxsandboxbackend-platform"><code>platform</code></a><br><code class="api-type">"linux"</code><br><small>只读 · 属性</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |
| <a class="api-member" id="linuxsandboxbackend-volumemode" data-path="volumeMode" href="#linuxsandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `constructor`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-constructor" data-path="constructor" href="#linuxsandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./linuxsandboxbackend">LinuxSandboxBackend</a></code><br><small>构造</small> | 用 Bubblewrap 建立本地 Linux 隔离环境。 |
| <a class="api-member" id="linuxsandboxbackend-constructor-opts" data-path="constructor.opts" href="#linuxsandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ volumeMode?: "sync" &#124; "fuse"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 默认以 fuse 访问符合条件的服务卷，也可选择 sync。 |
| <a class="api-member" id="linuxsandboxbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#linuxsandboxbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `open`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-open" data-path="open" href="#linuxsandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="linuxsandboxbackend-open-scope" data-path="open.scope" href="#linuxsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [SandboxBackend](./sandboxbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="linuxsandboxbackend-open-signal" data-path="open.signal" href="#linuxsandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填 · 来自 [SandboxBackend](./sandboxbackend)</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `close`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-close" data-path="close" href="#linuxsandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `run`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-run" data-path="run" href="#linuxsandboxbackend-run"><code>run()</code></a><br><code class="api-type">Promise&lt;import("./contracts.mjs").<a href="./backendreply">BackendReply</a>&gt;</code><br><small>方法返回</small> | 无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。 |
| <a class="api-member" id="linuxsandboxbackend-run-scope" data-path="run.scope" href="#linuxsandboxbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="linuxsandboxbackend-run-frame" data-path="run.frame" href="#linuxsandboxbackend-run-frame"><code>frame</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="linuxsandboxbackend-run-dispatch" data-path="run.dispatch" href="#linuxsandboxbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="linuxsandboxbackend-run-signal" data-path="run.signal" href="#linuxsandboxbackend-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |

## 定义与源码注释

```ts
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export declare class LinuxSandboxBackend extends SandboxBackend {
  readonly name: string;
  readonly supportsProcess = true;
  readonly supportsCommands = true;
  readonly supportsIncremental = true;
  readonly platform = "linux";
  readonly volumeMode: "sync" | "fuse";
  constructor(opts?: { volumeMode?: "sync" | "fuse" });
  run(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<import("./contracts.mjs").BackendReply>;
}
```

<!-- /api -->
