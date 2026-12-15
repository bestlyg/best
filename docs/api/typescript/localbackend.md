---
title: localBackend · TypeScript API
pageClass: api-reference api-detail
---

# localBackend {#localbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `local_backend`](../python/local-backend)

macOS 使用 Seatbelt，Linux 使用 Bubblewrap。Windows 默认使用 [WSL2](../../backend/wsl)，提供 `image` 时选择 Docker。原生 Windows 运行请显式创建 [WinFspBackend](./winfspbackend)。

<!-- api:localBackend -->

函数 · `import { localBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L282)

## 参数与返回值

| [`localBackend`](#localbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-options" data-path="options" href="#localbackend-options"><code>options</code></a><br><code class="api-type"><a href="./localoptions.html">LocalOptions</a> &amp; { image?: string; distribution?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 本机运行器设置。Windows 默认使用 WSL2，显式提供 image 时选择 Docker。macOS 默认 webdav，Linux 默认 fuse。 |
| <a class="api-member" id="localbackend-options-image" data-path="options.image" href="#localbackend-options-image"><code>options.<wbr>image</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="localbackend-options-distribution" data-path="options.distribution" href="#localbackend-options-distribution"><code>options.<wbr>distribution</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |
| <a class="api-member" id="localbackend-return" data-path="return" href="#localbackend-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a></code><br><small>返回</small> | 按当前平台选择 macOS、Linux、WSL2 或带镜像的 Docker 后端。未支持的平台会报错。 |
| <a class="api-member" id="localbackend-options-volumemode" data-path="options.volumeMode" href="#localbackend-options-volumemode"><code>options.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="localbackend-options-python" data-path="options.python" href="#localbackend-options-python"><code>options.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |

## 定义与源码注释

```ts
/** Select the platform backend. Windows uses WSL2 unless a Docker image is specified. */
export declare function localBackend(
  options?: LocalOptions & {
    image?: string;
    distribution?: string;
  },
): SandboxBackend;
```

<!-- /api -->
