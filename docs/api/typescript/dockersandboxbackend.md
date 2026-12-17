---
title: DockerSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# DockerSandboxBackend {#dockersandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `DockerSandboxBackend`](../python/dockersandboxbackend)

使用已预拉取的[本地镜像](../../backend/docker)。默认每次执行创建临时容器，可选择会话复用。服务卷同步传递，本地目录可用 [bind](../../volumes/bind)。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `import { DockerSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L337)

## 成员与类型

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-image" data-path="image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-name" data-path="name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">"docker"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-volumemode" data-path="volumeMode" href="#dockersandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync"</code><br><small>只读 · 属性</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="dockersandboxbackend-supportscommands" data-path="supportsCommands" href="#dockersandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">false</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="dockersandboxbackend-lifecycle" data-path="lifecycle" href="#dockersandboxbackend-lifecycle"><code>lifecycle</code></a><br><code class="api-type">"execution" &#124; "session"</code><br><small>只读 · 属性</small> | execution 每次启动临时容器。session 仅在当前会话内复用干净的容器。 |

## `constructor`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-constructor" data-path="constructor" href="#dockersandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./dockersandboxbackend">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-constructor-image" data-path="constructor.image" href="#dockersandboxbackend-constructor-image"><code>image</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-constructor-options" data-path="constructor.options" href="#dockersandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type">{ lifecycle?: "execution" &#124; "session"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 容器生命周期设置。默认每次执行创建临时容器。 |
| <a class="api-member" id="dockersandboxbackend-constructor-options-lifecycle" data-path="constructor.options.lifecycle" href="#dockersandboxbackend-constructor-options-lifecycle"><code>options.<wbr>lifecycle</code></a><br><code class="api-type">"execution" &#124; "session"</code><br><small>字段 · 可选</small> | 默认 execution。session 在同一会话的连续成功调用间复用容器，关闭时回收。 |

## `open`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" data-path="open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回 · 来自 [BaseLocalBackend](./baselocalbackend)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" data-path="open.scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [BaseLocalBackend](./baselocalbackend)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Use a preloaded local container image with no network or host command callbacks. */
export declare class DockerSandboxBackend extends BaseLocalBackend {
  readonly image: string;
  readonly name = "docker";
  readonly volumeMode: "sync";
  readonly supportsCommands = false;
  readonly lifecycle: "execution" | "session";
  constructor(
    image: string,
    options?: {
      lifecycle?: "execution" | "session";
    },
  );
}
```

<!-- /api -->
