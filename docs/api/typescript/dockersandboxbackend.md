---
title: DockerSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# DockerSandboxBackend {#dockersandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `DockerSandboxBackend`](../python/dockersandboxbackend)

使用已预拉取的[本地镜像](../../backend/docker)。每次执行创建临时容器，只支持同步卷。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `import { DockerSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L138)

## 成员与类型

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-volumemode" data-path="volumeMode" href="#dockersandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性 · 来自 [Local](./local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="dockersandboxbackend-python" data-path="python" href="#dockersandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [Local](./local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="dockersandboxbackend-image" data-path="image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-name" data-path="name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">"docker"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-supportscommands" data-path="supportsCommands" href="#dockersandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">false</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |

## `constructor`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-constructor" data-path="constructor" href="#dockersandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./dockersandboxbackend.html">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-constructor-image" data-path="constructor.image" href="#dockersandboxbackend-constructor-image"><code>image</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-constructor-opts" data-path="constructor.opts" href="#dockersandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">Pick&lt;<a href="./localoptions.html">LocalOptions</a>, "python"&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 保留 python 选项以兼容已有配置。解释器由容器镜像提供。卷使用 sync，宿主命令回调不可用。 |

## `open`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" data-path="open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./execution.html">Execution</a>&gt;</code><br><small>方法返回 · 来自 [Local](./local)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" data-path="open.scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 来自 [Local](./local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Use a preloaded local container image with no network or host command callbacks. */
export declare class DockerSandboxBackend extends Local {
  readonly image: string;
  readonly name = "docker";
  readonly supportsCommands = false;
  constructor(image: string, opts?: Pick<LocalOptions, "python">);
}
```

<!-- /api -->
