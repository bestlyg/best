---
title: LinuxSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# LinuxSandboxBackend {#linuxsandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `LinuxSandboxBackend`](../python/linuxsandboxbackend)

使用 [Bubblewrap](../../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区和物理目录始终同步。

<!-- api:LinuxSandboxBackend -->

类 · `import { LinuxSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L152)

## 成员与类型

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-python" data-path="python" href="#linuxsandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [Local](./local)</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |
| <a class="api-member" id="linuxsandboxbackend-image" data-path="image" href="#linuxsandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选 · 来自 [Local](./local)</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="linuxsandboxbackend-name" data-path="name" href="#linuxsandboxbackend-name"><code>name</code></a><br><code class="api-type">"linux"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="linuxsandboxbackend-volumemode" data-path="volumeMode" href="#linuxsandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `constructor`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-constructor" data-path="constructor" href="#linuxsandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./linuxsandboxbackend.html">LinuxSandboxBackend</a></code><br><small>构造</small> | 用 Bubblewrap 建立本地 Linux 隔离环境。 |
| <a class="api-member" id="linuxsandboxbackend-constructor-opts" data-path="constructor.opts" href="#linuxsandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ volumeMode?: "sync" &#124; "fuse"; python?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 默认以 fuse 访问符合条件的服务卷。可改为 sync 或指定运行器解释器。 |
| <a class="api-member" id="linuxsandboxbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#linuxsandboxbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="linuxsandboxbackend-constructor-opts-python" data-path="constructor.opts.python" href="#linuxsandboxbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |

## `open`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-open" data-path="open" href="#linuxsandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./execution.html">Execution</a>&gt;</code><br><small>方法返回 · 来自 [Local](./local)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="linuxsandboxbackend-open-scope" data-path="open.scope" href="#linuxsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 来自 [Local](./local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export declare class LinuxSandboxBackend extends Local {
  readonly name = "linux";
  readonly volumeMode: "sync" | "fuse";
  constructor(opts?: { volumeMode?: "sync" | "fuse"; python?: string });
}
```

<!-- /api -->
