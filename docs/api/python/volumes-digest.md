---
title: volumes.digest · Python API
pageClass: api-reference api-detail
---

# volumes.digest {#volumes-digest}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `digest`](../typescript/digest)

计算字节串的 SHA-256，返回 64 位小写十六进制字符串。内存卷用它标识内容版本。

<!-- api:volumes.digest -->

函数 · `from best_sandbox.volumes import digest` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L31)

## 参数与返回值

| [`volumes.digest`](#volumes-digest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-digest-data" data-path="data" href="#volumes-digest-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 参与散列的原始字节。处理文本时先选择一致的字符编码。 |
| <a class="api-member" id="volumes-digest-return" data-path="return" href="#volumes-digest-return"><code>返回值</code></a><br><code class="api-type">str</code><br><small>返回</small> | SHA-256 小写十六进制摘要，共 64 个字符。相同内容得到相同版本。 |

## 定义与源码注释

```python
def digest(data: bytes) -> str: ...
```

<!-- /api -->
