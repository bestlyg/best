---
title: MicroVMBackend · TypeScript API
pageClass: api-reference api-detail
---

# MicroVMBackend {#microvmbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `MicroVMBackend`](../python/microvmbackend)

通过 [OpenSSH](../../backend/microvm) 连接已配置的 Linux 来宾机。默认同步，支持选择密钥文件、端口和 SSH 可执行文件。实例本身的创建与销毁归基础设施管理。

<!-- api:MicroVMBackend -->

类 · `import { MicroVMBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L295)

## 成员与类型

| [`MicroVMBackend`](#microvmbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-supportsnetwork" data-path="supportsNetwork" href="#microvmbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="microvmbackend-sharedsyncinput" data-path="sharedSyncInput" href="#microvmbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="microvmbackend-readonlyfuse" data-path="readOnlyFuse" href="#microvmbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="microvmbackend-name" data-path="name" href="#microvmbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="microvmbackend-supportsprocess" data-path="supportsProcess" href="#microvmbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="microvmbackend-supportscommands" data-path="supportsCommands" href="#microvmbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="microvmbackend-supportsincremental" data-path="supportsIncremental" href="#microvmbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="microvmbackend-volumemode" data-path="volumeMode" href="#microvmbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `constructor`

| [`MicroVMBackend`](#microvmbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-constructor" data-path="constructor" href="#microvmbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./microvmbackend">MicroVMBackend</a></code><br><small>构造</small> | 通过 SSH 连接已经运行的 Linux 虚拟机。 |
| <a class="api-member" id="microvmbackend-constructor-host" data-path="constructor.host" href="#microvmbackend-constructor-host"><code>host</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。 |
| <a class="api-member" id="microvmbackend-constructor-opts" data-path="constructor.opts" href="#microvmbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ identityFile?: string; port?: number; ssh?: string; volumeMode?: "sync" &#124; "fuse"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | SSH 身份、端口、可执行文件和卷模式。省略时使用 SSH 默认配置与 sync。 |
| <a class="api-member" id="microvmbackend-constructor-opts-identityfile" data-path="constructor.opts.identityFile" href="#microvmbackend-constructor-opts-identityfile"><code>opts.<wbr>identityFile</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | SSH 私钥文件路径。省略时使用客户端默认的身份配置。 |
| <a class="api-member" id="microvmbackend-constructor-opts-port" data-path="constructor.opts.port" href="#microvmbackend-constructor-opts-port"><code>opts.<wbr>port</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | SSH 端口，1 到 65535 之间的整数。省略时由 SSH 客户端决定。 |
| <a class="api-member" id="microvmbackend-constructor-opts-ssh" data-path="constructor.opts.ssh" href="#microvmbackend-constructor-opts-ssh"><code>opts.<wbr>ssh</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | SSH 客户端可执行文件名或路径，默认 ssh。 |
| <a class="api-member" id="microvmbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#microvmbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `close`

| [`MicroVMBackend`](#microvmbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-close" data-path="close" href="#microvmbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`MicroVMBackend`](#microvmbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-open" data-path="open" href="#microvmbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="microvmbackend-open-scope" data-path="open.scope" href="#microvmbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="microvmbackend-open-signal" data-path="open.signal" href="#microvmbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## 定义与源码注释

```ts
/** Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle. */
export declare class MicroVMBackend extends SandboxBackend {
  readonly name: string;
  readonly supportsProcess = true;
  readonly supportsCommands = true;
  readonly supportsIncremental = true;
  readonly volumeMode: "sync" | "fuse";
  constructor(
    host: string,
    opts?: {
      identityFile?: string;
      port?: number;
      ssh?: string;
      volumeMode?: "sync" | "fuse";
    },
  );
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
}
```

<!-- /api -->
