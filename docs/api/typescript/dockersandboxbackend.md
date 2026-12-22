---
title: DockerSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# DockerSandboxBackend {#dockersandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `DockerSandboxBackend`](../python/dockersandboxbackend)

使用已预拉取的[本地镜像](../../backend/docker)。默认每次执行创建临时容器，可选择会话复用。服务卷同步传递，本地目录可用 [bind](../../volumes/bind)。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `import { DockerSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L239)

## 成员与类型

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-supportscommands" data-path="supportsCommands" href="#dockersandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="dockersandboxbackend-supportsnetwork" data-path="supportsNetwork" href="#dockersandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="dockersandboxbackend-sharedsyncinput" data-path="sharedSyncInput" href="#dockersandboxbackend-sharedsyncinput"><code>sharedSyncInput</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="dockersandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#dockersandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="dockersandboxbackend-image" data-path="image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-name" data-path="name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-supportsprocess" data-path="supportsProcess" href="#dockersandboxbackend-supportsprocess"><code>supportsProcess</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="dockersandboxbackend-supportsincremental" data-path="supportsIncremental" href="#dockersandboxbackend-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="dockersandboxbackend-volumemode" data-path="volumeMode" href="#dockersandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync"</code><br><small>只读 · 属性</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="dockersandboxbackend-lifecycle" data-path="lifecycle" href="#dockersandboxbackend-lifecycle"><code>lifecycle</code></a><br><code class="api-type">"execution" &#124; "session"</code><br><small>只读 · 属性</small> | execution 每次启动临时容器。session 仅在当前会话内复用干净的容器。 |

## `constructor`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-constructor" data-path="constructor" href="#dockersandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./dockersandboxbackend">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-constructor-image" data-path="constructor.image" href="#dockersandboxbackend-constructor-image"><code>image</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-constructor-options" data-path="constructor.options" href="#dockersandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type">{ lifecycle?: "execution" &#124; "session"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 容器生命周期设置。默认每次执行创建临时容器。 |
| <a class="api-member" id="dockersandboxbackend-constructor-options-lifecycle" data-path="constructor.options.lifecycle" href="#dockersandboxbackend-constructor-options-lifecycle"><code>options.<wbr>lifecycle</code></a><br><code class="api-type">"execution" &#124; "session"</code><br><small>字段 · 可选</small> | 默认 execution。session 在同一会话的连续成功调用间复用容器，关闭时回收。 |

## `close`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-close" data-path="close" href="#dockersandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" data-path="open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" data-path="open.scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```ts
/** Use a preloaded local container image with no network or host command callbacks. */
export declare class DockerSandboxBackend extends SandboxBackend {
  readonly image: string;
  readonly name: string;
  readonly supportsProcess = true;
  readonly supportsIncremental = true;
  readonly volumeMode = "sync";
  readonly lifecycle: "execution" | "session";
  constructor(
    image: string,
    options?: {
      lifecycle?: "execution" | "session";
    },
  );
  open(scope: SessionScope): Promise<BackendExecution>;
}
```

<!-- /api -->
