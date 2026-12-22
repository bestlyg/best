---
title: VolumeOptions · TypeScript API
pageClass: api-reference api-detail
---

# VolumeOptions {#volumeoptions}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

[内存卷](./memoryvolume)和[目录卷](./directoryvolume)的第二个构造参数，也是 [OpenDAL 卷](./opendalvolume)的第三个构造参数。省略 `capabilities` 时只允许读取和列目录。参见[只允许更新原文件](../../volumes/capabilities#只允许更新原文件)。

<!-- api:VolumeOptions -->

类型 · `import type { VolumeOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L187)

## 成员与类型

| [`VolumeOptions`](#volumeoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumeoptions-capabilities" data-path="capabilities" href="#volumeoptions-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>字段 · 可选</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## 定义与源码注释

```ts
/** Shared capability options for memory, directory, database and OpenDAL volumes. */
export type VolumeOptions = {
  capabilities?: VolumeCapabilities;
};
```

<!-- /api -->
