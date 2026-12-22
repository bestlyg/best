---
title: DatabaseVolume · Python API
pageClass: api-reference api-detail
---

# DatabaseVolume {#databasevolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `DatabaseVolume`](../typescript/databasevolume)

[SQLite 文件卷](../../volumes/database)在 SQLite 中按命名空间持久保存文件和版本。默认只读。使用专用库，单文件原子更新，写入受 SQLite 锁约束。

<!-- api:DatabaseVolume -->

类 · `from best_sandbox import DatabaseVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/database.py#L29)

**方法索引**　[`__init__`](#databasevolume-init) · [`execution_view`](#databasevolume-execution-view) · [`metadata_sizes`](#databasevolume-metadata-sizes) · [`listdir`](#databasevolume-listdir) · [`search_candidates`](#databasevolume-search-candidates) · [`list_tree`](#databasevolume-list-tree) · [`iterdir`](#databasevolume-iterdir) · [`stat`](#databasevolume-stat) · [`read`](#databasevolume-read) · [`read_range`](#databasevolume-read-range) · [`commit`](#databasevolume-commit) · [`mkdir`](#databasevolume-mkdir) · [`unlink`](#databasevolume-unlink) · [`rmdir`](#databasevolume-rmdir) · [`rename`](#databasevolume-rename)

## 成员与类型

| [`DatabaseVolume`](#databasevolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-composable" data-path="composable" href="#databasevolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="databasevolume-sync-only" data-path="sync_only" href="#databasevolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="databasevolume-range-mode" data-path="range_mode" href="#databasevolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="databasevolume-capabilities" data-path="capabilities" href="#databasevolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `__init__`

| [`DatabaseVolume`](#databasevolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-init" data-path="__init__" href="#databasevolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./databasevolume">DatabaseVolume</a></code><br><small>构造</small> | 在 SQLite 中按命名空间持久保存文件和版本。默认只读。使用专用库，单文件原子更新，写入受 SQLite 锁约束。 |
| <a class="api-member" id="databasevolume-init-database" data-path="__init__.database" href="#databasevolume-init-database"><code>database</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 宿主专用 SQLite 文件的绝对路径。只读实例要求库和表已存在。 |
| <a class="api-member" id="databasevolume-init-namespace" data-path="__init__.namespace" href="#databasevolume-init-namespace"><code>namespace</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 非空命名空间。同一数据库内按它隔离路径，由宿主负责授权。 |
| <a class="api-member" id="databasevolume-init-capabilities" data-path="__init__.capabilities" href="#databasevolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `execution_view`

| [`DatabaseVolume`](#databasevolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-execution-view" data-path="execution_view" href="#databasevolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `metadata_sizes`

| [`DatabaseVolume`](#databasevolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-metadata-sizes" data-path="metadata_sizes" href="#databasevolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="databasevolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#databasevolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`DatabaseVolume`](#databasevolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-listdir" data-path="listdir" href="#databasevolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="databasevolume-listdir-path" data-path="listdir.path" href="#databasevolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`DatabaseVolume`](#databasevolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-search-candidates" data-path="search_candidates" href="#databasevolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="databasevolume-search-candidates-path" data-path="search_candidates.path" href="#databasevolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-search-candidates-glob" data-path="search_candidates.glob" href="#databasevolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="databasevolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#databasevolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="databasevolume-search-candidates-limit" data-path="search_candidates.limit" href="#databasevolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `list_tree`

| [`DatabaseVolume`](#databasevolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-list-tree" data-path="list_tree" href="#databasevolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">dict&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="databasevolume-list-tree-path" data-path="list_tree.path" href="#databasevolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#databasevolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="databasevolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#databasevolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `iterdir`

| [`DatabaseVolume`](#databasevolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-iterdir" data-path="iterdir" href="#databasevolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="databasevolume-iterdir-path" data-path="iterdir.path" href="#databasevolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `stat`

| [`DatabaseVolume`](#databasevolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-stat" data-path="stat" href="#databasevolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="databasevolume-stat-path" data-path="stat.path" href="#databasevolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`DatabaseVolume`](#databasevolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-read" data-path="read" href="#databasevolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="databasevolume-read-path" data-path="read.path" href="#databasevolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-read-max-bytes" data-path="read.max_bytes" href="#databasevolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`DatabaseVolume`](#databasevolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-read-range" data-path="read_range" href="#databasevolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="databasevolume-read-range-path" data-path="read_range.path" href="#databasevolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-read-range-offset" data-path="read_range.offset" href="#databasevolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="databasevolume-read-range-length" data-path="read_range.length" href="#databasevolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`DatabaseVolume`](#databasevolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-commit" data-path="commit" href="#databasevolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="databasevolume-commit-path" data-path="commit.path" href="#databasevolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-commit-content" data-path="commit.content" href="#databasevolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="databasevolume-commit-version" data-path="commit.version" href="#databasevolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `mkdir`

| [`DatabaseVolume`](#databasevolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-mkdir" data-path="mkdir" href="#databasevolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="databasevolume-mkdir-path" data-path="mkdir.path" href="#databasevolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `unlink`

| [`DatabaseVolume`](#databasevolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-unlink" data-path="unlink" href="#databasevolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="databasevolume-unlink-path" data-path="unlink.path" href="#databasevolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`DatabaseVolume`](#databasevolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-rmdir" data-path="rmdir" href="#databasevolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="databasevolume-rmdir-path" data-path="rmdir.path" href="#databasevolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`DatabaseVolume`](#databasevolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-rename" data-path="rename" href="#databasevolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="databasevolume-rename-source" data-path="rename.source" href="#databasevolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="databasevolume-rename-target" data-path="rename.target" href="#databasevolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## 定义与源码注释

```python
class DatabaseVolume(Volume):
    """Store files as SQLite blobs in a dedicated database and namespace."""
    def __init__(
        self,
        database: str | Path,
        namespace: str,
        *,
        capabilities: VolumeCapabilities | None = None,
    ): ...

    async def list_tree(
        self, path: str, max_entries: int, max_bytes: int
    ) -> dict[str, list[VolumeEntry]] | None: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str: ...

    async def mkdir(self, path: str): ...

    async def unlink(self, path: str): ...

    async def rmdir(self, path: str): ...

    async def rename(self, source: str, target: str): ...
```

<!-- /api -->
