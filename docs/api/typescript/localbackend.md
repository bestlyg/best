---
title: localBackend · TypeScript API
pageClass: api-reference api-detail
---

# localBackend {#localbackend}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `local_backend`](../python/local-backend)

macOS 使用 Seatbelt，Linux 使用 Bubblewrap，Windows 使用 [WSL2](../../backend/wsl)。原生 Windows 运行请显式创建 [ProjFSBackend](./projfsbackend) 或 [WinFspBackend](./winfspbackend)。运行镜像请显式创建 [DockerSandboxBackend](./dockersandboxbackend)。

<!-- api:localBackend -->

函数 · `import { localBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L283)

## 参数与返回值

| [`localBackend`](#localbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-options" data-path="options" href="#localbackend-options"><code>options</code></a><br><code class="api-type"><a href="./localbackendoptions">LocalBackendOptions</a> &amp; { distribution?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 本机执行模块设置。Windows 使用 WSL2，macOS 默认 webdav，Linux 默认 fuse。 |
| <a class="api-member" id="localbackend-options-distribution" data-path="options.distribution" href="#localbackend-options-distribution"><code>options.<wbr>distribution</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |
| <a class="api-member" id="localbackend-return" data-path="return" href="#localbackend-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>返回</small> | 按当前平台选择 macOS、Linux 或 WSL2 后端。未支持的平台会报错。 |
| <a class="api-member" id="localbackend-options-volumemode" data-path="options.volumeMode" href="#localbackend-options-volumemode"><code>options.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。 |
| <a class="api-member" id="localbackend-options-python" data-path="options.python" href="#localbackend-options-python"><code>options.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="localbackend-options-runtimepaths" data-path="options.runtimePaths" href="#localbackend-options-runtimepaths"><code>options.<wbr>runtimePaths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选 · 来自 [LocalBackendOptions](./localbackendoptions)</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## 定义与源码注释

```ts
/** Select Seatbelt on macOS, Bubblewrap on Linux or WSL2 on Windows. */
export declare function localBackend(
  options?: LocalBackendOptions & {
    distribution?: string;
  },
): SandboxBackend;
```

<!-- /api -->
