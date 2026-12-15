---
title: Volume · Python API
pageClass: api-reference api-detail
---

# Volume {#volume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `Volume`](../typescript/volume)

[自定义卷](../../volumes/custom)实现相对路径的列举与字节读取。根目录用空字符串表示，子目录名称带尾斜线。默认元数据和范围读取会先读完整文件。写操作默认拒绝，开放写入时同时实现版本校验与对应的能力标记。

<!-- api:Volume -->

类 · `from best_sandbox import Volume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L79)

**方法索引**　[`listdir`](#volume-listdir) · [`read`](#volume-read) · [`stat`](#volume-stat) · [`read_range`](#volume-read-range) · [`commit`](#volume-commit) · [`unlink`](#volume-unlink) · [`rename`](#volume-rename) · [`mkdir`](#volume-mkdir) · [`rmdir`](#volume-rmdir)

## 成员与类型

| [`Volume`](#volume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-capabilities" data-path="capabilities" href="#volume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities.html">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `listdir`

| [`Volume`](#volume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-listdir" data-path="listdir" href="#volume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="volume-listdir-path" data-path="listdir.path" href="#volume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`Volume`](#volume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-read" data-path="read" href="#volume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="volume-read-path" data-path="read.path" href="#volume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-read-max-bytes" data-path="read.max_bytes" href="#volume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

## `stat`

| [`Volume`](#volume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-stat" data-path="stat" href="#volume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat.html">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="volume-stat-path" data-path="stat.path" href="#volume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read_range`

| [`Volume`](#volume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-read-range" data-path="read_range" href="#volume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="volume-read-range-path" data-path="read_range.path" href="#volume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-read-range-offset" data-path="read_range.offset" href="#volume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="volume-read-range-length" data-path="read_range.length" href="#volume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`Volume`](#volume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-commit" data-path="commit" href="#volume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="volume-commit-path" data-path="commit.path" href="#volume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-commit-content" data-path="commit.content" href="#volume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="volume-commit-version" data-path="commit.version" href="#volume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`Volume`](#volume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-unlink" data-path="unlink" href="#volume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="volume-unlink-path" data-path="unlink.path" href="#volume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`Volume`](#volume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rename" data-path="rename" href="#volume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="volume-rename-source" data-path="rename.source" href="#volume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="volume-rename-target" data-path="rename.target" href="#volume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`Volume`](#volume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-mkdir" data-path="mkdir" href="#volume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="volume-mkdir-path" data-path="mkdir.path" href="#volume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`Volume`](#volume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rmdir" data-path="rmdir" href="#volume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="volume-rmdir-path" data-path="rmdir.path" href="#volume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```python
class Volume(ABC):
    """Host-side file provider. Paths are relative, the root is empty and directory entries end in a slash."""
    capabilities = VolumeCapabilities()

    @abstractmethod
    async def listdir(self, path: str) -> list[str]: ...

    @abstractmethod
    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        """Compare the supplied version before replacing data. A missing version requests creation only."""
        ...

    async def unlink(self, path: str): ...

    async def rename(self, source: str, target: str): ...

    async def mkdir(self, path: str): ...

    async def rmdir(self, path: str): ...
```

<!-- /api -->
