---
title: VolumeCommitOptions · TypeScript API
pageClass: api-reference api-detail
---

# VolumeCommitOptions {#volumecommitoptions}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

`version` 为字符串时只更新该版本，传 `null` 时只允许新建。自定义卷应在数据源上原子检查版本。

<!-- api:VolumeCommitOptions -->

类型 · `import type { VolumeCommitOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L27)

## 成员与类型

| [`VolumeCommitOptions`](#volumecommitoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecommitoptions-version" data-path="version" href="#volumecommitoptions-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>字段 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## 定义与源码注释

```ts
/** Require a matching version, or null to create a new file. */
export type VolumeCommitOptions = {
  version: string | null;
};
```

<!-- /api -->
