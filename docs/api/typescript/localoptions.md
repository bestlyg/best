---
title: LocalOptions · TypeScript API
pageClass: api-reference api-detail
---

# LocalOptions {#localoptions}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端)

可指定服务卷模式和 macOS 或 WinFsp 的 Python 解释器。构造器与继承成员见 [Local](./local)。

<!-- api:LocalOptions -->

类型 · `import type { LocalOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L98)

## 成员与类型

| [`LocalOptions`](#localoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localoptions-volumemode" data-path="volumeMode" href="#localoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse" &#124; "webdav"</code><br><small>字段 · 可选</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |
| <a class="api-member" id="localoptions-python" data-path="python" href="#localoptions-python"><code>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | macOS 或原生 Windows 后端使用的 Python 解释器。Linux、WSL2 和 Docker 使用隔离环境中的 python3。 |

## 定义与源码注释

```ts
export type LocalOptions = {
  volumeMode?: "sync" | "fuse" | "webdav";
  python?: string;
};
```

<!-- /api -->
