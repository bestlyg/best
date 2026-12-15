---
title: check · TypeScript API
pageClass: api-reference api-detail
---

# check {#check}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `volumes.check`](../python/volumes-check)

检查相对 POSIX 路径并原样返回。拒绝空段、`.`、`..`、反斜线和控制字符。

<!-- api:check -->

函数 · `import { check } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L2)

## 参数与返回值

| [`check`](#check) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="check-p" data-path="p" href="#check-p"><code>p</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。 |
| <a class="api-member" id="check-return" data-path="return" href="#check-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 合法路径按原样返回。校验失败时抛出异常。 |

## 定义与源码注释

```ts
export declare function check(p: string): string;
```

<!-- /api -->
