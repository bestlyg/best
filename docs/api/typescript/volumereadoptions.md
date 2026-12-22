---
title: VolumeReadOptions · TypeScript API
pageClass: api-reference api-detail
---

# VolumeReadOptions {#volumereadoptions}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

`maxBytes` 是单次读取允许的最大字节数。超出时读取失败，避免把截断内容作为完整文件返回。

<!-- api:VolumeReadOptions -->

类型 · `import type { VolumeReadOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L25)

## 成员与类型

| [`VolumeReadOptions`](#volumereadoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumereadoptions-maxbytes" data-path="maxBytes" href="#volumereadoptions-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 本次读取允许返回的最大字节数。超过该值时应使调用失败。 |

## 定义与源码注释

```ts
/** Maximum number of bytes the provider may return in a read. */
export type VolumeReadOptions = {
  maxBytes: number;
};
```

<!-- /api -->
