---
title: BackendFileTree · TypeScript API
pageClass: api-reference api-detail
---

# BackendFileTree {#backendfiletree}

[TypeScript API](../typescript) · [运行协议](../typescript#运行协议)

卷内相对路径到内容的映射。文件用 Base64 表示，目录为 `null`。

<!-- api:BackendFileTree -->

类型 · `import type { BackendFileTree } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L223)

## 成员与类型

| [`BackendFileTree`](#backendfiletree) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backendfiletree-value" data-path="value" href="#backendfiletree-value"><code>BackendFileTree</code></a><br><code class="api-type">Record&lt;string, string &#124; null&gt;</code><br><small>类型</small> | 键是卷内相对 POSIX 路径。值为 Base64 字符串时表示文件，null 表示目录，空字符串表示零字节文件。 |

## 定义与源码注释

```ts
/** Staged volume entries keyed by relative path, with Base64, incremental size-digest keys or null for directories. */
export type BackendFileTree = Record<string, string | null>;
```

<!-- /api -->
