---
title: id · TypeScript API
pageClass: api-reference api-detail
---

# id {#id}

[TypeScript API](../typescript) · [身份与上下文](../typescript#身份与上下文)

生成去掉短横线的随机 UUID 字符串。此常量的值是函数，调用 `id()` 可以生成新的标识。

<!-- api:id -->

常量 · `import { id } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L6)

## 成员与类型

| [`id`](#id) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="id-return" data-path="return" href="#id-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 去掉连字符的随机 UUID，包含 32 个十六进制字符。 |
| <a class="api-member" id="id-value" data-path="value" href="#id-value"><code>id</code></a><br><code class="api-type">() =&gt; string</code><br><small>常量</small> | 无需参数的 ID 生成函数。每次调用独立生成随机值。 |

## 定义与源码注释

```ts
export declare const id: () => string;
```

<!-- /api -->
