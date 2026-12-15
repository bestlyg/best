---
title: Local · TypeScript API
pageClass: api-reference api-detail
---

# Local {#local}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

macOS、Linux、Docker 共享的基类。默认解释器在 Windows 为 `python`，其他系统为 `python3`。

<!-- api:Local -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L102)

## 成员与类型

| [`Local`](#local) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-name" data-path="name" href="#local-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="local-volumemode" data-path="volumeMode" href="#local-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>只读 · 属性</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="local-python" data-path="python" href="#local-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |
| <a class="api-member" id="local-image" data-path="image" href="#local-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |

## `constructor`

| [`Local`](#local) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-constructor" data-path="constructor" href="#local-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./local.html">Local</a></code><br><small>构造</small> | 初始化平台后端共用的解释器和卷模式。 |
| <a class="api-member" id="local-constructor-opts" data-path="constructor.opts" href="#local-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./localoptions.html">LocalOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本地后端的卷模式和 macOS 来宾的 Python 路径。基类默认使用 sync。 |

## `open`

| [`Local`](#local) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-open" data-path="open" href="#local-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./execution.html">Execution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="local-open-scope" data-path="open.scope" href="#local-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
declare abstract class Local implements SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav";
  readonly python: string;
  readonly image?: string;
  constructor(opts?: LocalOptions);
  open(scope: SessionScope): Promise<Execution>;
}
```

<!-- /api -->
