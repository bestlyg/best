---
title: FileStat · Python API
pageClass: api-reference api-detail
---

# FileStat {#filestat}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `FileStat`](../typescript/filestat)

卷的元数据。目录标志区分目录和文件，`size` 以字节计，`version` 用于提交时检查内容是否已变化。未提供的值表示未知。

<!-- api:FileStat -->

类 · `from best_sandbox import FileStat` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L68)

## 成员与类型

| [`FileStat`](#filestat) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="filestat-is-dir" data-path="is_dir" href="#filestat-is-dir"><code>is_dir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 目录标志。普通文件为假，TypeScript 可省略。 |
| <a class="api-member" id="filestat-size" data-path="size" href="#filestat-size"><code>size</code></a><br><code class="api-type">int &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 文件的字节数。未知时留空，0 表示空文件。 |
| <a class="api-member" id="filestat-version" data-path="version" href="#filestat-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 当前内容版本。允许覆盖的文件需要稳定的非空版本，后续提交用它检测并发修改。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class FileStat:
    """Optional byte size and version token used for range reads and conditional updates."""
    is_dir: bool = False
    size: int | None = None
    version: str | None = None
```

<!-- /api -->
