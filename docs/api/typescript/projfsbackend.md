---
title: ProjFSBackend · TypeScript API
pageClass: api-reference api-detail
---

# ProjFSBackend {#projfsbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `ProjFSBackend`](../python/projfsbackend)

在 [Windows AppContainer](../../backend/projfs) 内运行原生解释器。默认用系统 ProjFS 按需读取只读服务卷。可写卷和工作区使用同步视图。选择 `sync` 可在未启用 ProjFS 时运行。宿主命令不可用。

<!-- api:ProjFSBackend -->

类 · `import { ProjFSBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L250)

## 成员与类型

| [`ProjFSBackend`](#projfsbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-name" data-path="name" href="#projfsbackend-name"><code>name</code></a><br><code class="api-type">"projfs"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="projfsbackend-supportscommands" data-path="supportsCommands" href="#projfsbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">false</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="projfsbackend-volumemode" data-path="volumeMode" href="#projfsbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "projfs"</code><br><small>只读 · 属性</small> | 默认通过 Windows ProjFS 按需读取只读服务卷。可写卷、工作区与目录卷使用 sync。显式选择 sync 可跳过系统组件。 |
| <a class="api-member" id="projfsbackend-python" data-path="python" href="#projfsbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `constructor`

| [`ProjFSBackend`](#projfsbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-constructor" data-path="constructor" href="#projfsbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./projfsbackend.html">ProjFSBackend</a></code><br><small>构造</small> | 在 Windows AppContainer 中启动进程，由系统 ProjFS 按需读取只读服务卷。拒绝注册宿主命令。 |
| <a class="api-member" id="projfsbackend-constructor-opts" data-path="constructor.opts" href="#projfsbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ volumeMode?: "sync" &#124; "projfs"; python?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | Windows 解释器和服务卷模式。省略时使用 projfs，sync 无需启用 ProjFS。 |
| <a class="api-member" id="projfsbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#projfsbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "projfs"</code><br><small>字段 · 可选</small> | 默认通过 Windows ProjFS 按需读取只读服务卷。可写卷、工作区与目录卷使用 sync。显式选择 sync 可跳过系统组件。 |
| <a class="api-member" id="projfsbackend-constructor-opts-python" data-path="constructor.opts.python" href="#projfsbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `open`

| [`ProjFSBackend`](#projfsbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-open" data-path="open" href="#projfsbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution.html">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="projfsbackend-open-scope" data-path="open.scope" href="#projfsbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Run in Windows AppContainer with read-only ProjFS service volumes and staged writes. */
export declare class ProjFSBackend implements SandboxBackend {
  readonly name = "projfs";
  readonly supportsCommands = false;
  readonly volumeMode: "sync" | "projfs";
  readonly python?: string;
  constructor(opts?: { volumeMode?: "sync" | "projfs"; python?: string });
  open(scope: SessionScope): Promise<BackendExecution>;
}
```

<!-- /api -->
