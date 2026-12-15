---
title: MacOSSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# MacOSSandboxBackend {#macossandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `MacOSSandboxBackend`](../python/macossandboxbackend)

使用 [macOS Seatbelt](../../backend/macos)，默认通过 [WebDAV](../../volumes/webdav) 按需读取只读服务卷。可写服务卷、工作区和目录卷同步回写。可显式选择 `sync` 或 `fuse`。

<!-- api:MacOSSandboxBackend -->

类 · `import { MacOSSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L145)

## 成员与类型

| [`MacOSSandboxBackend`](#macossandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-volumemode" data-path="volumeMode" href="#macossandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>只读 · 属性 · 来自 [Local](./local)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-python" data-path="python" href="#macossandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [Local](./local)</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |
| <a class="api-member" id="macossandboxbackend-image" data-path="image" href="#macossandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选 · 来自 [Local](./local)</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="macossandboxbackend-name" data-path="name" href="#macossandboxbackend-name"><code>name</code></a><br><code class="api-type">"macos"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `constructor`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-constructor" data-path="constructor" href="#macossandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./macossandboxbackend.html">MacOSSandboxBackend</a></code><br><small>构造</small> | 使用 macOS 的本地隔离环境。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts" data-path="constructor.opts" href="#macossandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./localoptions.html">LocalOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 默认以 webdav 按需读取只读服务卷，可显式选择 sync 或 fuse。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#macossandboxbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-python" data-path="constructor.opts.python" href="#macossandboxbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |

## `open`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-open" data-path="open" href="#macossandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./execution.html">Execution</a>&gt;</code><br><small>方法返回 · 来自 [Local](./local)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="macossandboxbackend-open-scope" data-path="open.scope" href="#macossandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 来自 [Local](./local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export declare class MacOSSandboxBackend extends Local {
  readonly name = "macos";
  constructor(opts?: LocalOptions);
}
```

<!-- /api -->
