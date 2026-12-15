---
title: VolumeCapabilities · Python API
pageClass: api-reference api-detail
---

# VolumeCapabilities {#volumecapabilities}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `VolumeCapabilities`](../typescript/volumecapabilities)

声明卷允许的[八种操作](../../volumes/capabilities)。默认只允许读和列目录。创建、覆盖、删除、改名及目录操作分别授权，允许覆盖已有文件不会自动允许创建。 `read_write()` 返回全部开放的能力对象，`read_only()` 返回只读对象。

<!-- api:VolumeCapabilities -->

类 · `from best_sandbox import VolumeCapabilities` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L37)

## 成员与类型

| [`VolumeCapabilities`](#volumecapabilities) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read" data-path="read" href="#volumecapabilities-read"><code>read</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `True`</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="volumecapabilities-listdir" data-path="listdir" href="#volumecapabilities-listdir"><code>listdir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `True`</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="volumecapabilities-write" data-path="write" href="#volumecapabilities-write"><code>write</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 覆盖已有文件，提交时需提供读取时的版本。默认关闭。 |
| <a class="api-member" id="volumecapabilities-create" data-path="create" href="#volumecapabilities-create"><code>create</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="volumecapabilities-delete" data-path="delete" href="#volumecapabilities-delete"><code>delete</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rename" data-path="rename" href="#volumecapabilities-rename"><code>rename</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="volumecapabilities-mkdir" data-path="mkdir" href="#volumecapabilities-mkdir"><code>mkdir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rmdir" data-path="rmdir" href="#volumecapabilities-rmdir"><code>rmdir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 移除空目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-writable" data-path="writable" href="#volumecapabilities-writable"><code>writable</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 调用约定</small> | 六种修改权限中任意一种为真就返回真。不能据此推断某个具体操作已获准。 |

## `read_write`

| [`VolumeCapabilities`](#volumecapabilities) · `read_write` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read-write" data-path="read_write" href="#volumecapabilities-read-write"><code>read_write()</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 生成八项操作全部开启的能力对象。 |

## `read_only`

| [`VolumeCapabilities`](#volumecapabilities) · `read_only` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read-only" data-path="read_only" href="#volumecapabilities-read-only"><code>read_only()</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 生成只允许读取与列目录的能力对象。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class VolumeCapabilities:
    """Operations the volume permits before session restrictions. The default permits only reading and listing."""
    read: bool = True
    listdir: bool = True
    write: bool = False
    create: bool = False
    delete: bool = False
    rename: bool = False
    mkdir: bool = False
    rmdir: bool = False

    @classmethod
    def read_write(cls): ...

    @classmethod
    def read_only(cls): ...

    @property
    def writable(self): ...
```

<!-- /api -->
