---
title: VOLUME_MAX_BYTES · TypeScript API
pageClass: api-reference api-detail
---

# VOLUME_MAX_BYTES {#volume-max-bytes}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `volumes.VOLUME_MAX_BYTES`](../python/volumes-volume-max-bytes)

数值为 `32 * 1024 * 1024`，即 33,554,432 字节。对应默认文件读取上限、上传上限和单卷同步容量。脚本输出默认限制为 1 MiB。

<!-- api:VOLUME_MAX_BYTES -->

常量 · `import { VOLUME_MAX_BYTES } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L3)

## 成员与类型

| [`VOLUME_MAX_BYTES`](#volume-max-bytes) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-max-bytes-value" data-path="value" href="#volume-max-bytes-value"><code>VOLUME_MAX_BYTES</code></a><br><code class="api-type">number</code><br><small>常量</small> | 64 MiB（67,108,864 字节）。用于默认的单文件读取和上传上限。内联同步与 ZIP 另有总量限制。 |

## 定义与源码注释

```ts
/** Default byte limit for file transfers and staged volume snapshots. */
export declare const VOLUME_MAX_BYTES: number;
```

<!-- /api -->
