---
title: VolumeEntry · Python API
pageClass: api-reference api-detail
---

# VolumeEntry {#volumeentry}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `VolumeEntry`](../typescript/volumeentry)

列举目录时返回一个直接子项。用 `type` 区分文件和目录，文件大小未知时省略 `size`。详见[自定义卷](../../volumes/custom)。

<!-- api:VolumeEntry -->

类 · `from best_sandbox import VolumeEntry` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/volumes.py#L87)

## 成员与类型

| [`VolumeEntry`](#volumeentry) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumeentry-name" data-path="name" href="#volumeentry-name"><code>name</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 单个子项名，不含斜线、父路径或末尾分隔符。目录内不可重名。 |
| <a class="api-member" id="volumeentry-type" data-path="type" href="#volumeentry-type"><code>type</code></a><br><code class="api-type">Literal&#91;'file', 'directory'&#93;</code><br><small>只读 · 字段 · 必填</small> | file 表示普通文件，directory 表示子目录。 |
| <a class="api-member" id="volumeentry-size" data-path="size" href="#volumeentry-size"><code>size</code></a><br><code class="api-type">int &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 仅文件可以提供字节长度。未知时省略，0 表示空文件。 |
| <a class="api-member" id="volumeentry-version" data-path="version" href="#volumeentry-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 提供方给出的可选版本标识。仅宿主使用，不随目录页发送给脚本。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class VolumeEntry:
    """One immediate child. A missing byte size means unknown, never zero."""
    name: str
    type: Literal['file', 'directory']
    size: int | None = None
    version: str | None = None
```

<!-- /api -->
