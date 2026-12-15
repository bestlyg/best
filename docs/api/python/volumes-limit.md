---
title: volumes.LIMIT · Python API
pageClass: api-reference api-detail
---

# volumes.LIMIT {#volumes-limit}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `limit`](../typescript/limit)

32 MiB，即 33,554,432 字节。默认读取、上传和单卷同步快照使用这一上限。单次脚本的默认输出上限另为 1 MiB。

<!-- api:volumes.LIMIT -->

常量 · `from best_sandbox.volumes import LIMIT` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L18)

## 成员与类型

| [`volumes.LIMIT`](#volumes-limit) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-limit-value" data-path="value" href="#volumes-limit-value"><code>LIMIT</code></a><br><code class="api-type">int</code><br><small>常量 · 值 `32 * 1024 * 1024` · 调用约定</small> | 32 MiB（33,554,432 字节）。用于内置文件读取、上传和同步快照等容量检查。 |

## 定义与源码注释

```python
LIMIT = 32 * 1024 * 1024
```

<!-- /api -->
