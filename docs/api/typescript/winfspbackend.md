---
title: WinFspBackend · TypeScript API
pageClass: api-reference api-detail
---

# WinFspBackend {#winfspbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `WinFspBackend`](../python/winfspbackend)

通过 [Windows AppContainer](../../backend/winfsp) 隔离原生程序。实时服务卷需要安装 WinFsp 2.x。宿主命令不可用。

<!-- api:WinFspBackend -->

类 · `import { WinFspBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L184)

## 成员与类型

| [`WinFspBackend`](#winfspbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-name" data-path="name" href="#winfspbackend-name"><code>name</code></a><br><code class="api-type">"winfsp"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="winfspbackend-supportscommands" data-path="supportsCommands" href="#winfspbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">false</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="winfspbackend-volumemode" data-path="volumeMode" href="#winfspbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="winfspbackend-python" data-path="python" href="#winfspbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `constructor`

| [`WinFspBackend`](#winfspbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-constructor" data-path="constructor" href="#winfspbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./winfspbackend.html">WinFspBackend</a></code><br><small>构造</small> | 使用 AppContainer 和 Job Object 启动 Windows 进程。实时服务卷使用 WinFsp，宿主命令不可用。 |
| <a class="api-member" id="winfspbackend-constructor-opts" data-path="constructor.opts" href="#winfspbackend-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./localoptions.html">LocalOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | Windows 解释器和服务卷模式。默认 fuse，sync 不加载 WinFsp。 |
| <a class="api-member" id="winfspbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#winfspbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="winfspbackend-constructor-opts-python" data-path="constructor.opts.python" href="#winfspbackend-constructor-opts-python"><code>opts.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `open`

| [`WinFspBackend`](#winfspbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-open" data-path="open" href="#winfspbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./execution.html">Execution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="winfspbackend-open-scope" data-path="open.scope" href="#winfspbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Run native Windows programs in AppContainer with WinFsp service mounts. */
export declare class WinFspBackend implements SandboxBackend {
  readonly name = "winfsp";
  readonly supportsCommands = false;
  readonly volumeMode: "sync" | "fuse";
  readonly python?: string;
  constructor(opts?: LocalOptions);
  open(scope: SessionScope): Promise<Execution>;
}
```

<!-- /api -->
