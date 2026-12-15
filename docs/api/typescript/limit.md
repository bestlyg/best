---
title: limit · TypeScript API
pageClass: api-reference api-detail
---

# limit {#limit}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `volumes.LIMIT`](../python/volumes-limit)

数值为 `32 * 1024 * 1024`，即 33,554,432 字节。对应默认文件读取上限、上传上限和单卷同步容量。脚本输出默认限制为 1 MiB。

<!-- api:limit -->

常量 · `import { limit } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L1)

## 成员与类型

| [`limit`](#limit) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="limit-value" data-path="value" href="#limit-value"><code>limit</code></a><br><code class="api-type">number</code><br><small>常量</small> | 32 MiB（33,554,432 字节）。用于内置文件读取、上传和同步快照等容量检查。 |

## 定义与源码注释

```ts
export declare const limit: number;
```

<!-- /api -->
