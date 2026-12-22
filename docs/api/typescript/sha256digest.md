---
title: sha256Digest · TypeScript API
pageClass: api-reference api-detail
---

# sha256Digest {#sha256digest}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `volumes.sha256_digest`](../python/volumes-sha256-digest)

对字节数组异步计算 SHA-256，返回 64 位小写十六进制字符串。

<!-- api:sha256Digest -->

函数 · `import { sha256Digest } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L15)

## 参数与返回值

| [`sha256Digest`](#sha256digest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sha256digest-data" data-path="data" href="#sha256digest-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 参与散列的原始字节。处理文本时先选择一致的字符编码。 |
| <a class="api-member" id="sha256digest-return" data-path="return" href="#sha256digest-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>返回</small> | SHA-256 小写十六进制摘要，共 64 个字符。相同内容得到相同版本。 |

## 定义与源码注释

```ts
/** Return a lowercase SHA-256 hex digest of the supplied bytes. */
export declare function sha256Digest(data: Uint8Array): Promise<string>;
```

<!-- /api -->
