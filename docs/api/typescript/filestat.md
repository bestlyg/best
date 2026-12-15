---
title: FileStat · TypeScript API
pageClass: api-reference api-detail
---

# FileStat {#filestat}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `FileStat`](../python/filestat)

卷的元数据。目录标志区分目录和文件，`size` 以字节计，`version` 用于提交时检查内容是否已变化。未提供的值表示未知。

<!-- api:FileStat -->

类型 · `import type { FileStat } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L20)

## 成员与类型

| [`FileStat`](#filestat) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="filestat-isdir" data-path="isDir" href="#filestat-isdir"><code>isDir</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 目录标志。普通文件为假，TypeScript 可省略。 |
| <a class="api-member" id="filestat-size" data-path="size" href="#filestat-size"><code>size</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 文件的字节数。未知时留空，0 表示空文件。 |
| <a class="api-member" id="filestat-version" data-path="version" href="#filestat-version"><code>version</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 当前内容版本。允许覆盖的文件需要稳定的非空版本，后续提交用它检测并发修改。 |

## 定义与源码注释

```ts
/** Optional byte size and version token used for range reads and conditional updates. */
export type FileStat = {
  isDir?: boolean;
  size?: number;
  version?: string;
};
```

<!-- /api -->
