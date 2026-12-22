---
title: WSLBackend · TypeScript API
pageClass: api-reference api-detail
---

# WSLBackend {#wslbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `WSLBackend`](../python/wslbackend)

在 Windows 宿主上通过 [WSL2](../../backend/wsl) 执行脚本。执行模块随宿主 SDK 提供。发行版需要能读取宿主安装目录，并提供 Bash、Bubblewrap、Node.js 22.19+ 和 util-linux。支持宿主命令。默认使用 FUSE，发行版内需要 `/dev/fuse`、libfuse 2 或 libfuse 3 和卸载工具。执行模块还需能加载 Linux 版 `koffi`。选择 `sync` 可跳过这些挂载依赖。

<!-- api:WSLBackend -->

类 · `import { WSLBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L121)

## 成员与类型

| [`WSLBackend`](#wslbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-supportsnetwork" data-path="supportsNetwork" href="#wslbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="wslbackend-sharedsyncinput" data-path="sharedSyncInput" href="#wslbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="wslbackend-readonlyfuse" data-path="readOnlyFuse" href="#wslbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="wslbackend-name" data-path="name" href="#wslbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="wslbackend-supportsprocess" data-path="supportsProcess" href="#wslbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="wslbackend-supportscommands" data-path="supportsCommands" href="#wslbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="wslbackend-supportsincremental" data-path="supportsIncremental" href="#wslbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="wslbackend-volumemode" data-path="volumeMode" href="#wslbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="wslbackend-distribution" data-path="distribution" href="#wslbackend-distribution"><code>distribution</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |

## `constructor`

| [`WSLBackend`](#wslbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-constructor" data-path="constructor" href="#wslbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./wslbackend">WSLBackend</a></code><br><small>构造</small> | 通过 wsl.exe 在 WSL2 内启动 Linux 执行模块，支持宿主命令和实时卷。 |
| <a class="api-member" id="wslbackend-constructor-opts" data-path="constructor.opts" href="#wslbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ distribution?: string; volumeMode?: "sync" &#124; "fuse"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | WSL2 发行版和卷模式。默认选择系统默认发行版，服务卷使用 fuse。 |
| <a class="api-member" id="wslbackend-constructor-opts-distribution" data-path="constructor.opts.distribution" href="#wslbackend-constructor-opts-distribution"><code>opts.<wbr>distribution</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |
| <a class="api-member" id="wslbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#wslbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `close`

| [`WSLBackend`](#wslbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-close" data-path="close" href="#wslbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`WSLBackend`](#wslbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-open" data-path="open" href="#wslbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="wslbackend-open-scope" data-path="open.scope" href="#wslbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```ts
/** Run the SDK execution module inside WSL2 via wsl.exe and wslpath. */
export declare class WSLBackend extends SandboxBackend {
  readonly name: string;
  readonly supportsProcess = true;
  readonly supportsCommands = true;
  readonly supportsIncremental = true;
  readonly volumeMode: "sync" | "fuse";
  readonly distribution?: string;
  constructor(opts?: {
    distribution?: string;
    volumeMode?: "sync" | "fuse";
  });
  open(scope: SessionScope): Promise<BackendExecution>;
}
```

<!-- /api -->
