---
title: localBackend · TypeScript API
pageClass: api-reference api-detail
---

# localBackend {#localbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `local_backend`](../python/local-backend)

macOS 选择 Seatbelt，Linux 选择 Bubblewrap。Windows 需要提供 `image` 才能选择 Docker。

<!-- api:localBackend -->

函数 · `import { localBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L154)

## 参数与返回值

| [`localBackend`](#localbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-options" data-path="options" href="#localbackend-options"><code>options</code></a><br><code class="api-type"><a href="./localoptions.html">LocalOptions</a> &amp; { image?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 本机运行器设置。Windows 必须提供 image，macOS 和 Linux 分别默认使用 sync、fuse。 |
| <a class="api-member" id="localbackend-options-image" data-path="options.image" href="#localbackend-options-image"><code>options.<wbr>image</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="localbackend-return" data-path="return" href="#localbackend-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a></code><br><small>返回</small> | 按当前平台选择 macOS、Linux 或 Windows 上的 Docker 后端。未支持的平台会报错。 |
| <a class="api-member" id="localbackend-options-volumemode" data-path="options.volumeMode" href="#localbackend-options-volumemode"><code>options.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="localbackend-options-python" data-path="options.python" href="#localbackend-options-python"><code>options.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalOptions](./localoptions)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

## 定义与源码注释

```ts
/** Select the platform backend. Windows requires a preloaded container image. */
export declare function localBackend(
  options?: LocalOptions & {
    image?: string;
  },
): SandboxBackend;
```

<!-- /api -->
