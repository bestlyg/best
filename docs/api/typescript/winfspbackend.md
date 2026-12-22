---
title: WinFspBackend · TypeScript API
pageClass: api-reference api-detail
---

# WinFspBackend {#winfspbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `WinFspBackend`](../python/winfspbackend)

通过 [Windows AppContainer](../../backend/winfsp) 隔离原生程序。实时挂载需要 WinFsp 2.x、本地 NTFS、目录符号链接权限和每卷一个空闲盘符。`sync` 无需驱动。两种模式都需要 Windows 版 `koffi`。宿主命令不可用。

<!-- api:WinFspBackend -->

类 · `import { WinFspBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L220)

## 成员与类型

| [`WinFspBackend`](#winfspbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-supportsprocess" data-path="supportsProcess" href="#winfspbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="winfspbackend-supportscommands" data-path="supportsCommands" href="#winfspbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="winfspbackend-supportsnetwork" data-path="supportsNetwork" href="#winfspbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="winfspbackend-sharedsyncinput" data-path="sharedSyncInput" href="#winfspbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="winfspbackend-readonlyfuse" data-path="readOnlyFuse" href="#winfspbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="winfspbackend-name" data-path="name" href="#winfspbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="winfspbackend-supportsincremental" data-path="supportsIncremental" href="#winfspbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="winfspbackend-volumemode" data-path="volumeMode" href="#winfspbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="winfspbackend-python" data-path="python" href="#winfspbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `constructor`

| [`WinFspBackend`](#winfspbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-constructor" data-path="constructor" href="#winfspbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./winfspbackend">WinFspBackend</a></code><br><small>构造</small> | 使用 AppContainer 和 Job Object 启动 Windows 进程。默认使用 WinFsp 2.x，每个实时卷需要一个空闲盘符和目录符号链接权限。sync 不加载驱动。两种模式均不支持宿主命令。 |
| <a class="api-member" id="winfspbackend-constructor-opts" data-path="constructor.opts" href="#winfspbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ volumeMode?: "sync" &#124; "fuse"; python?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | Windows 解释器和服务卷模式。默认 fuse，sync 不加载 WinFsp。 |
| <a class="api-member" id="winfspbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#winfspbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="winfspbackend-constructor-opts-python" data-path="constructor.opts.python" href="#winfspbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `close`

| [`WinFspBackend`](#winfspbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-close" data-path="close" href="#winfspbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`WinFspBackend`](#winfspbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-open" data-path="open" href="#winfspbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="winfspbackend-open-scope" data-path="open.scope" href="#winfspbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```ts
/** Run native Windows programs in AppContainer with WinFsp service mounts. */
export declare class WinFspBackend extends SandboxBackend {
  readonly name: string;
  readonly supportsIncremental = true;
  readonly volumeMode: "sync" | "fuse";
  readonly python?: string;
  constructor(opts?: { volumeMode?: "sync" | "fuse"; python?: string });
  open(scope: SessionScope): Promise<BackendExecution>;
}
```

<!-- /api -->
