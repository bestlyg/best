---
title: CommitOptions · TypeScript API
pageClass: api-reference api-detail
---

# CommitOptions {#commitoptions}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

`version` 为字符串时只更新该版本，传 `null` 时只允许新建。自定义卷应在数据源上原子检查版本。

<!-- api:CommitOptions -->

类型 · `import type { CommitOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L18)

## 成员与类型

| [`CommitOptions`](#commitoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commitoptions-version" data-path="version" href="#commitoptions-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>字段 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## 定义与源码注释

```ts
export type CommitOptions = {
  version: string | null;
};
```

<!-- /api -->
