---
title: createSandboxId · TypeScript API
pageClass: api-reference api-detail
---

# createSandboxId {#createsandboxid}

[TypeScript API](../typescript) · [身份与上下文](../typescript#身份与上下文)

生成去掉短横线的随机 UUID 字符串。此常量的值是函数，调用 `createSandboxId()` 可以生成新的标识。

<!-- api:createSandboxId -->

常量 · `import { createSandboxId } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L11)

## 成员与类型

| [`createSandboxId`](#createsandboxid) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="createsandboxid-return" data-path="return" href="#createsandboxid-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 去掉连字符的随机 UUID，包含 32 个十六进制字符。 |
| <a class="api-member" id="createsandboxid-value" data-path="value" href="#createsandboxid-value"><code>createSandboxId</code></a><br><code class="api-type">() =&gt; string</code><br><small>常量</small> | 无需参数的 ID 生成函数。每次调用独立生成随机值。 |

## 定义与源码注释

```ts
/** Generate a random identifier for a sandbox, session, execution or call. */
export declare const createSandboxId: () => string;
```

<!-- /api -->
