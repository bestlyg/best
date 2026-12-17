---
title: LocalBackend · TypeScript API
pageClass: api-reference api-detail
---

# LocalBackend {#local-backend-class}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `LocalBackend`](../python/localbackend)

[无状态后端抽象类](../../backend/custom)。实现 `name` 和 `run`，父类会在 `open` 时检查可选的宿主平台，绑定会话作用域并返回句柄。多个会话可以同时使用同一个后端。

<!-- api:LocalBackend -->

类 · `import { LocalBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L223)

## 成员与类型

| [`LocalBackend`](#local-backend-class) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-class-name" data-path="name" href="#local-backend-class-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="local-backend-class-volumemode" data-path="volumeMode" href="#local-backend-class-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav" &#124; "projfs"</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="local-backend-class-supportscommands" data-path="supportsCommands" href="#local-backend-class-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="local-backend-class-supportsnetwork" data-path="supportsNetwork" href="#local-backend-class-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="local-backend-class-supportsincremental" data-path="supportsIncremental" href="#local-backend-class-supportsincremental"><code>supportsIncremental</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="local-backend-class-readonlyfuse" data-path="readOnlyFuse" href="#local-backend-class-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="local-backend-class-platform" data-path="platform" href="#local-backend-class-platform"><code>platform</code></a><br><code class="api-type">NodeJS.Platform</code><br><small>只读 · 属性 · 可选</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |

## `close`

| [`LocalBackend`](#local-backend-class) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-class-close" data-path="close" href="#local-backend-class-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`LocalBackend`](#local-backend-class) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-class-open" data-path="open" href="#local-backend-class-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="local-backend-class-open-scope" data-path="open.scope" href="#local-backend-class-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="local-backend-class-open-signal" data-path="open.signal" href="#local-backend-class-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

## `run`

| [`LocalBackend`](#local-backend-class) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-class-run" data-path="run" href="#local-backend-class-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./backendreply">BackendReply</a>&gt;</code><br><small>方法返回</small> | 无状态后端的单次执行入口。会话句柄已由父类创建，子类只需完成本次调用。 |
| <a class="api-member" id="local-backend-class-run-scope" data-path="run.scope" href="#local-backend-class-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="local-backend-class-run-frame" data-path="run.frame" href="#local-backend-class-run-frame"><code>frame</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="local-backend-class-run-dispatch" data-path="run.dispatch" href="#local-backend-class-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="local-backend-class-run-signal" data-path="run.signal" href="#local-backend-class-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |

## 定义与源码注释

```ts
/** A stateless backend that shares the default session lifecycle. */
export declare abstract class LocalBackend extends SandboxBackend {
  readonly platform?: NodeJS.Platform;
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
  /** Execute a single call without storing session state on the backend. */
  abstract run(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;
}
```

<!-- /api -->
