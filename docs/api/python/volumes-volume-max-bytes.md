---
title: volumes.VOLUME_MAX_BYTES · Python API
pageClass: api-reference api-detail
---

# volumes.VOLUME_MAX_BYTES {#volumes-volume-max-bytes}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `VOLUME_MAX_BYTES`](../typescript/volume-max-bytes)

32 MiB，即 33,554,432 字节。默认读取、上传和单卷同步快照使用这一上限。单次脚本的默认输出上限另为 1 MiB。

<!-- api:volumes.VOLUME_MAX_BYTES -->

常量 · `from best_sandbox.volumes import VOLUME_MAX_BYTES` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/volumes.py#L26)

## 成员与类型

| [`volumes.VOLUME_MAX_BYTES`](#volumes-volume-max-bytes) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-volume-max-bytes-value" data-path="value" href="#volumes-volume-max-bytes-value"><code>VOLUME_MAX_BYTES</code></a><br><code class="api-type">int</code><br><small>常量 · 值 `64 * 1024 * 1024` · 调用约定</small> | 64 MiB（67,108,864 字节）。用于默认的单文件读取和上传上限。内联同步与 ZIP 另有总量限制。 |

## 定义与源码注释

```python
VOLUME_MAX_BYTES = 64 * 1024 * 1024
```

<!-- /api -->
