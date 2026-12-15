---
title: Options · TypeScript API
pageClass: api-reference api-detail
---

# Options {#options}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

[内存卷](./memoryvolume)和[目录卷](./directoryvolume)共用的构造选项。要允许写入，在 `capabilities` 中显式指定。

<!-- api:Options -->

类型 · `import type { Options } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L117)

## 成员与类型

| [`Options`](#options) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="options-capabilities" data-path="capabilities" href="#options-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>字段 · 可选</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## 定义与源码注释

```ts
export type Options = {
  capabilities?: VolumeCapabilities;
};
```

<!-- /api -->
