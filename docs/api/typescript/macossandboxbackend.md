---
title: MacOSSandboxBackend · TypeScript API
pageClass: api-reference api-detail
---

# MacOSSandboxBackend {#macossandboxbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `MacOSSandboxBackend`](../python/macossandboxbackend)

使用 [macOS Seatbelt](../../backend/macos)，默认通过 [WebDAV](../../volumes/webdav) 按需读取只读服务卷。可写服务卷、工作区和目录卷同步回写。可显式选择 `sync` 或 `fuse`。

<!-- api:MacOSSandboxBackend -->

类 · `import { MacOSSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L195)

## 成员与类型

| [`MacOSSandboxBackend`](#macossandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-volumemode" data-path="volumeMode" href="#macossandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>只读 · 属性 · 来自 [BaseLocalBackend](./baselocalbackend)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-name" data-path="name" href="#macossandboxbackend-name"><code>name</code></a><br><code class="api-type">"macos"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="macossandboxbackend-readonlyfuse" data-path="readOnlyFuse" href="#macossandboxbackend-readonlyfuse"><code>readOnlyFuse</code></a><br><code class="api-type">true</code><br><small>只读 · 属性</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="macossandboxbackend-python" data-path="python" href="#macossandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="macossandboxbackend-runtimepaths" data-path="runtimePaths" href="#macossandboxbackend-runtimepaths"><code>runtimePaths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 属性</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## `constructor`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-constructor" data-path="constructor" href="#macossandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./macossandboxbackend">MacOSSandboxBackend</a></code><br><small>构造</small> | 使用 macOS 的本地隔离环境。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts" data-path="constructor.opts" href="#macossandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./localbackendoptions">LocalBackendOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 默认以 webdav 按需读取只读服务卷，可显式选择 sync 或 fuse。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#macossandboxbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-python" data-path="constructor.opts.python" href="#macossandboxbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts-runtimepaths" data-path="constructor.opts.runtimePaths" href="#macossandboxbackend-constructor-opts-runtimepaths"><code>opts.<wbr>runtimePaths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## `open`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-open" data-path="open" href="#macossandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回 · 来自 [BaseLocalBackend](./baselocalbackend)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="macossandboxbackend-open-scope" data-path="open.scope" href="#macossandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [BaseLocalBackend](./baselocalbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```ts
/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export declare class MacOSSandboxBackend extends BaseLocalBackend {
  readonly name = "macos";
  readonly readOnlyFuse = true;
  readonly python: string;
  readonly runtimePaths: readonly string[];
  constructor(opts?: LocalBackendOptions);
}
```

<!-- /api -->
