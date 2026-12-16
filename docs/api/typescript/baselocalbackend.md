---
title: BaseLocalBackend · TypeScript API
pageClass: api-reference api-detail
---

# BaseLocalBackend {#baselocalbackend}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

macOS、Linux、Docker 共用的执行基类。具体后端决定卷模式和运行环境。

<!-- api:BaseLocalBackend -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L105)

## 成员与类型

| [`BaseLocalBackend`](#baselocalbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="baselocalbackend-name" data-path="name" href="#baselocalbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="baselocalbackend-volumemode" data-path="volumeMode" href="#baselocalbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>只读 · 属性</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |

## `constructor`

| [`BaseLocalBackend`](#baselocalbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="baselocalbackend-constructor" data-path="constructor" href="#baselocalbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./baselocalbackend.html">BaseLocalBackend</a></code><br><small>构造</small> | 初始化本地执行后端的卷模式。 |
| <a class="api-member" id="baselocalbackend-constructor-volumemode" data-path="constructor.volumeMode" href="#baselocalbackend-constructor-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>参数 · 可选 · 默认 `"sync"`</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |

## `open`

| [`BaseLocalBackend`](#baselocalbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="baselocalbackend-open" data-path="open" href="#baselocalbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution.html">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="baselocalbackend-open-scope" data-path="open.scope" href="#baselocalbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
declare abstract class BaseLocalBackend implements SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav";
  constructor(volumeMode?: "sync" | "fuse" | "webdav");
  open(scope: SessionScope): Promise<BackendExecution>;
}
```

<!-- /api -->
