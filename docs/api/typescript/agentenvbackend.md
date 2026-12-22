---
title: AgentEnvBackend · TypeScript API
pageClass: api-reference api-detail
---

# AgentEnvBackend {#agentenvbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `AgentEnvBackend`](../python/agentenvbackend)

通过 [AgentENV CLI](../../backend/agentenv) 按模板创建临时环境。宿主需先完成认证，只支持同步卷，不提供脚本命令回调。

<!-- api:AgentEnvBackend -->

类 · `import { AgentEnvBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L376)

## 成员与类型

| [`AgentEnvBackend`](#agentenvbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-volumemode" data-path="volumeMode" href="#agentenvbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav" &#124; "projfs"</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="agentenvbackend-supportsprocess" data-path="supportsProcess" href="#agentenvbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="agentenvbackend-supportscommands" data-path="supportsCommands" href="#agentenvbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="agentenvbackend-supportsnetwork" data-path="supportsNetwork" href="#agentenvbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="agentenvbackend-sharedsyncinput" data-path="sharedSyncInput" href="#agentenvbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="agentenvbackend-supportsincremental" data-path="supportsIncremental" href="#agentenvbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="agentenvbackend-readonlyfuse" data-path="readOnlyFuse" href="#agentenvbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="agentenvbackend-name" data-path="name" href="#agentenvbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `constructor`

| [`AgentEnvBackend`](#agentenvbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-constructor" data-path="constructor" href="#agentenvbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./agentenvbackend">AgentEnvBackend</a></code><br><small>构造</small> | 通过 CLI 创建临时环境，使用同步卷传输，会话释放时删除环境。 |
| <a class="api-member" id="agentenvbackend-constructor-template" data-path="constructor.template" href="#agentenvbackend-constructor-template"><code>template</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="agentenvbackend-constructor-cli" data-path="constructor.cli" href="#agentenvbackend-constructor-cli"><code>cli</code></a><br><code class="api-type">string</code><br><small>参数 · 可选 · 默认 `"aenv"`</small> | AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。 |

## `close`

| [`AgentEnvBackend`](#agentenvbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-close" data-path="close" href="#agentenvbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`AgentEnvBackend`](#agentenvbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-open" data-path="open" href="#agentenvbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="agentenvbackend-open-scope" data-path="open.scope" href="#agentenvbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="agentenvbackend-open-signal" data-path="open.signal" href="#agentenvbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## 定义与源码注释

```ts
/** Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported. */
export declare class AgentEnvBackend extends SandboxBackend {
  readonly name: string;
  constructor(template: string, cli?: string);
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
}
```

<!-- /api -->
