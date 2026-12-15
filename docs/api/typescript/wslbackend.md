---
title: WSLBackend · TypeScript API
pageClass: api-reference api-detail
---

# WSLBackend {#wslbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `WSLBackend`](../python/wslbackend)

在 Windows 宿主上通过 [WSL2](../../backend/wsl) 执行脚本。需要在发行版中安装 Linux Runner 和 Bubblewrap。支持宿主命令，默认使用 FUSE。

<!-- api:WSLBackend -->

类 · `import { WSLBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L165)

## 成员与类型

| [`WSLBackend`](#wslbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-name" data-path="name" href="#wslbackend-name"><code>name</code></a><br><code class="api-type">"wsl"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="wslbackend-volumemode" data-path="volumeMode" href="#wslbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="wslbackend-distribution" data-path="distribution" href="#wslbackend-distribution"><code>distribution</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |

## `constructor`

| [`WSLBackend`](#wslbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-constructor" data-path="constructor" href="#wslbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./wslbackend.html">WSLBackend</a></code><br><small>构造</small> | 通过 wsl.exe 在 WSL2 内启动 Linux Runner，支持宿主命令和实时卷。 |
| <a class="api-member" id="wslbackend-constructor-opts" data-path="constructor.opts" href="#wslbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ distribution?: string; volumeMode?: "sync" &#124; "fuse"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | WSL2 发行版和卷模式。默认选择系统默认发行版，服务卷使用 fuse。 |
| <a class="api-member" id="wslbackend-constructor-opts-distribution" data-path="constructor.opts.distribution" href="#wslbackend-constructor-opts-distribution"><code>opts.<wbr>distribution</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |
| <a class="api-member" id="wslbackend-constructor-opts-volumemode" data-path="constructor.opts.volumeMode" href="#wslbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `open`

| [`WSLBackend`](#wslbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-open" data-path="open" href="#wslbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution.html">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="wslbackend-open-scope" data-path="open.scope" href="#wslbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```ts
/** Run the Linux worker in a WSL2 distribution via wsl.exe, without a shell. */
export declare class WSLBackend implements SandboxBackend {
  readonly name = "wsl";
  readonly volumeMode: "sync" | "fuse";
  readonly distribution?: string;
  constructor(opts?: {
    distribution?: string;
    volumeMode?: "sync" | "fuse";
  });
  open(scope: SessionScope): Promise<BackendExecution>;
}
```

<!-- /api -->
