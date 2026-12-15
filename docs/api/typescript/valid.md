---
title: valid · TypeScript API
pageClass: api-reference api-detail
---

# valid {#valid}

[TypeScript API](../typescript) · [身份与上下文](../typescript#身份与上下文)

校验非空白 Unicode 字符串，拒绝孤立的代理码点。返回原始值，不移除两侧空白。只能做格式检查，身份认证应由应用负责。

<!-- api:valid -->

函数 · `import { valid } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/identity.mts#L8)

## 参数与返回值

| [`valid`](#valid) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="valid-s" data-path="s" href="#valid-s"><code>s</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 待校验的标识字符串。空白值和未配对的 UTF-16 代理项会被拒绝。 |
| <a class="api-member" id="valid-return" data-path="return" href="#valid-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 返回原字符串，保留大小写、前后空格及原始 Unicode 表示。 |

## 定义与源码注释

```ts
/** Validate a nonblank Unicode identifier, preserving its exact spelling. */
export declare function valid(s: string): string;
```

<!-- /api -->
