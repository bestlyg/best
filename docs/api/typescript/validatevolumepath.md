---
title: validateVolumePath · TypeScript API
pageClass: api-reference api-detail
---

# validateVolumePath {#validatevolumepath}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `volumes.validate_volume_path`](../python/volumes-validate-volume-path)

检查相对 POSIX 路径并原样返回。拒绝空段、`.`、`..`、反斜线和控制字符。

<!-- api:validateVolumePath -->

函数 · `import { validateVolumePath } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L5)

## 参数与返回值

| [`validateVolumePath`](#validatevolumepath) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="validatevolumepath-path" data-path="path" href="#validatevolumepath-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。 |
| <a class="api-member" id="validatevolumepath-return" data-path="return" href="#validatevolumepath-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 合法路径按原样返回。校验失败时抛出异常。 |

## 定义与源码注释

```ts
/** Validate a nonempty, relative POSIX path within a volume. */
export declare function validateVolumePath(path: string): string;
```

<!-- /api -->
