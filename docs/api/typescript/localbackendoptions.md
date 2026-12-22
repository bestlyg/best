---
title: LocalBackendOptions · TypeScript API
pageClass: api-reference api-detail
---

# LocalBackendOptions {#localbackendoptions}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端)

可指定服务卷模式。macOS 还可指定 Python 解释器。后端选择见 [localBackend](./localbackend)。

<!-- api:LocalBackendOptions -->

类型 · `import type { LocalBackendOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backends.mts#L35)

## 成员与类型

| [`LocalBackendOptions`](#localbackendoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackendoptions-volumemode" data-path="volumeMode" href="#localbackendoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。 |
| <a class="api-member" id="localbackendoptions-python" data-path="python" href="#localbackendoptions-python"><code>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="localbackendoptions-runtimepaths" data-path="runtimePaths" href="#localbackendoptions-runtimepaths"><code>runtimePaths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## 定义与源码注释

```ts
export type LocalBackendOptions = {
  volumeMode?: "sync" | "fuse" | "webdav";
  python?: string;
  runtimePaths?: readonly string[];
};
```

<!-- /api -->
