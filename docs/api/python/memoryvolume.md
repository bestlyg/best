---
title: MemoryVolume · Python API
pageClass: api-reference api-detail
---

# MemoryVolume {#memoryvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `MemoryVolume`](../typescript/memoryvolume)

以相对路径到内容的映射初始化[内存卷](../../volumes/memory)，文本按 UTF-8 编码。默认只读。复用同一可写对象会共享后续修改。需要任务隔离时为每个会话创建新卷。

<!-- api:MemoryVolume -->

类 · `from best_sandbox import MemoryVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/volumes.py#L194)

**方法索引**　[`__init__`](#memoryvolume-init) · [`execution_view`](#memoryvolume-execution-view) · [`list_tree`](#memoryvolume-list-tree) · [`metadata_sizes`](#memoryvolume-metadata-sizes) · [`iterdir`](#memoryvolume-iterdir) · [`search_candidates`](#memoryvolume-search-candidates) · [`stat`](#memoryvolume-stat) · [`listdir`](#memoryvolume-listdir) · [`read`](#memoryvolume-read) · [`read_range`](#memoryvolume-read-range) · [`commit`](#memoryvolume-commit) · [`unlink`](#memoryvolume-unlink) · [`rename`](#memoryvolume-rename) · [`mkdir`](#memoryvolume-mkdir) · [`rmdir`](#memoryvolume-rmdir)

## 成员与类型

| [`MemoryVolume`](#memoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-composable" data-path="composable" href="#memoryvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="memoryvolume-sync-only" data-path="sync_only" href="#memoryvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="memoryvolume-capabilities" data-path="capabilities" href="#memoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="memoryvolume-range-mode" data-path="range_mode" href="#memoryvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`MemoryVolume`](#memoryvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-init" data-path="__init__" href="#memoryvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./memoryvolume">MemoryVolume</a></code><br><small>构造</small> | 建立内存文件树。释放最后一个引用后数据不会持久保存。 |
| <a class="api-member" id="memoryvolume-init-files" data-path="__init__.files" href="#memoryvolume-init-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, str &#124; bytes&#93; &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 卷内相对路径到文本或字节内容的映射。默认空，文本按 UTF-8 编码并自动建立父目录。 |
| <a class="api-member" id="memoryvolume-init-capabilities" data-path="__init__.capabilities" href="#memoryvolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VolumeCapabilities()`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `execution_view`

| [`MemoryVolume`](#memoryvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-execution-view" data-path="execution_view" href="#memoryvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`MemoryVolume`](#memoryvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-list-tree" data-path="list_tree" href="#memoryvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="memoryvolume-list-tree-path" data-path="list_tree.path" href="#memoryvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#memoryvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="memoryvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#memoryvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`MemoryVolume`](#memoryvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-metadata-sizes" data-path="metadata_sizes" href="#memoryvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="memoryvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#memoryvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `iterdir`

| [`MemoryVolume`](#memoryvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-iterdir" data-path="iterdir" href="#memoryvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="memoryvolume-iterdir-path" data-path="iterdir.path" href="#memoryvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`MemoryVolume`](#memoryvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-search-candidates" data-path="search_candidates" href="#memoryvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="memoryvolume-search-candidates-path" data-path="search_candidates.path" href="#memoryvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-search-candidates-glob" data-path="search_candidates.glob" href="#memoryvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="memoryvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#memoryvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="memoryvolume-search-candidates-limit" data-path="search_candidates.limit" href="#memoryvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `stat`

| [`MemoryVolume`](#memoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-stat" data-path="stat" href="#memoryvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="memoryvolume-stat-path" data-path="stat.path" href="#memoryvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listdir`

| [`MemoryVolume`](#memoryvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-listdir" data-path="listdir" href="#memoryvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="memoryvolume-listdir-path" data-path="listdir.path" href="#memoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`MemoryVolume`](#memoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-read" data-path="read" href="#memoryvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="memoryvolume-read-path" data-path="read.path" href="#memoryvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-read-max-bytes" data-path="read.max_bytes" href="#memoryvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 调用约定</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`MemoryVolume`](#memoryvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-read-range" data-path="read_range" href="#memoryvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="memoryvolume-read-range-path" data-path="read_range.path" href="#memoryvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-read-range-offset" data-path="read_range.offset" href="#memoryvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="memoryvolume-read-range-length" data-path="read_range.length" href="#memoryvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`MemoryVolume`](#memoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-commit" data-path="commit" href="#memoryvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="memoryvolume-commit-path" data-path="commit.path" href="#memoryvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-commit-content" data-path="commit.content" href="#memoryvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="memoryvolume-commit-version" data-path="commit.version" href="#memoryvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`MemoryVolume`](#memoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-unlink" data-path="unlink" href="#memoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="memoryvolume-unlink-path" data-path="unlink.path" href="#memoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`MemoryVolume`](#memoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rename" data-path="rename" href="#memoryvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="memoryvolume-rename-source" data-path="rename.source" href="#memoryvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="memoryvolume-rename-target" data-path="rename.target" href="#memoryvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`MemoryVolume`](#memoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-mkdir" data-path="mkdir" href="#memoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="memoryvolume-mkdir-path" data-path="mkdir.path" href="#memoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`MemoryVolume`](#memoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rmdir" data-path="rmdir" href="#memoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="memoryvolume-rmdir-path" data-path="rmdir.path" href="#memoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```python
class MemoryVolume(Volume):
    """An in-memory file tree with content-based versions. Share an instance only within one trust domain."""
    @property
    def sync_only(self) -> bool:
        """True if a consumer must stage this volume for execution."""
        ...

    def __init__(
        self,
        files: Mapping[str, str | bytes] | None = None,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ): ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def listdir(self, path: str) -> list[VolumeEntry]: ...

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES): ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]: ...

    async def commit(self, path, content, *, version): ...

    async def unlink(self, path): ...

    async def rename(self, source, target): ...

    async def mkdir(self, path): ...

    async def rmdir(self, path): ...
```

<!-- /api -->
