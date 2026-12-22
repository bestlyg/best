---
title: DirectoryVolume · Python API
pageClass: api-reference api-detail
---

# DirectoryVolume {#directoryvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `DirectoryVolume`](../typescript/directoryvolume)

把已存在的私有宿主目录映射成[目录卷](../../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本默认使用同步副本，本地 Linux 或 Docker 可显式选择 [bind](../../volumes/bind) 直接访问整个目录。宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `from best_sandbox import DirectoryVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L329)

**方法索引**　[`__init__`](#directoryvolume-init) · [`execution_view`](#directoryvolume-execution-view) · [`list_tree`](#directoryvolume-list-tree) · [`metadata_sizes`](#directoryvolume-metadata-sizes) · [`search_candidates`](#directoryvolume-search-candidates) · [`stat`](#directoryvolume-stat) · [`listdir`](#directoryvolume-listdir) · [`iterdir`](#directoryvolume-iterdir) · [`read`](#directoryvolume-read) · [`read_range`](#directoryvolume-read-range) · [`commit`](#directoryvolume-commit) · [`unlink`](#directoryvolume-unlink) · [`mkdir`](#directoryvolume-mkdir) · [`rmdir`](#directoryvolume-rmdir) · [`rename`](#directoryvolume-rename)

## 成员与类型

| [`DirectoryVolume`](#directoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mode" data-path="mode" href="#directoryvolume-mode"><code>mode</code></a><br><code class="api-type">Literal&#91;"sync", "bind"&#93;</code><br><small>属性 · 调用约定</small> | 目录投影模式。sync 准备同步副本，bind 将整个宿主目录交给本地 Linux 或 Docker。 |
| <a class="api-member" id="directoryvolume-root" data-path="root" href="#directoryvolume-root"><code>root</code></a><br><code class="api-type">Path</code><br><small>属性 · 调用约定</small> | 解析后的宿主根目录。调用方需保证执行期间该目录内的条目不会被外部进程替换。 |
| <a class="api-member" id="directoryvolume-capabilities" data-path="capabilities" href="#directoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="directoryvolume-sync-only" data-path="sync_only" href="#directoryvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="directoryvolume-range-mode" data-path="range_mode" href="#directoryvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`DirectoryVolume`](#directoryvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-init" data-path="__init__" href="#directoryvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./directoryvolume">DirectoryVolume</a></code><br><small>构造</small> | 将一个宿主目录映射成卷。默认只读。 |
| <a class="api-member" id="directoryvolume-init-root" data-path="__init__.root" href="#directoryvolume-init-root"><code>root</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。 |
| <a class="api-member" id="directoryvolume-init-capabilities" data-path="__init__.capabilities" href="#directoryvolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VolumeCapabilities()`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="directoryvolume-init-mode" data-path="__init__.mode" href="#directoryvolume-init-mode"><code>mode</code></a><br><code class="api-type">Literal&#91;'sync', 'bind'&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'`</small> | sync 为默认值。bind 直接挂载整个目录，写入立即改变源文件，不能逐文件过滤。 |

## `execution_view`

| [`DirectoryVolume`](#directoryvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-execution-view" data-path="execution_view" href="#directoryvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`DirectoryVolume`](#directoryvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-list-tree" data-path="list_tree" href="#directoryvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="directoryvolume-list-tree-path" data-path="list_tree.path" href="#directoryvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#directoryvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="directoryvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#directoryvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`DirectoryVolume`](#directoryvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-metadata-sizes" data-path="metadata_sizes" href="#directoryvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="directoryvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#directoryvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `search_candidates`

| [`DirectoryVolume`](#directoryvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-search-candidates" data-path="search_candidates" href="#directoryvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="directoryvolume-search-candidates-path" data-path="search_candidates.path" href="#directoryvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-search-candidates-glob" data-path="search_candidates.glob" href="#directoryvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="directoryvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#directoryvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="directoryvolume-search-candidates-limit" data-path="search_candidates.limit" href="#directoryvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `stat`

| [`DirectoryVolume`](#directoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-stat" data-path="stat" href="#directoryvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="directoryvolume-stat-path" data-path="stat.path" href="#directoryvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listdir`

| [`DirectoryVolume`](#directoryvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-listdir" data-path="listdir" href="#directoryvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="directoryvolume-listdir-path" data-path="listdir.path" href="#directoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterdir`

| [`DirectoryVolume`](#directoryvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-iterdir" data-path="iterdir" href="#directoryvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="directoryvolume-iterdir-path" data-path="iterdir.path" href="#directoryvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`DirectoryVolume`](#directoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-read" data-path="read" href="#directoryvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="directoryvolume-read-path" data-path="read.path" href="#directoryvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-read-max-bytes" data-path="read.max_bytes" href="#directoryvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 调用约定</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`DirectoryVolume`](#directoryvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-read-range" data-path="read_range" href="#directoryvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="directoryvolume-read-range-path" data-path="read_range.path" href="#directoryvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-read-range-offset" data-path="read_range.offset" href="#directoryvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="directoryvolume-read-range-length" data-path="read_range.length" href="#directoryvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`DirectoryVolume`](#directoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-commit" data-path="commit" href="#directoryvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="directoryvolume-commit-path" data-path="commit.path" href="#directoryvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-commit-content" data-path="commit.content" href="#directoryvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="directoryvolume-commit-version" data-path="commit.version" href="#directoryvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`DirectoryVolume`](#directoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-unlink" data-path="unlink" href="#directoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="directoryvolume-unlink-path" data-path="unlink.path" href="#directoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `mkdir`

| [`DirectoryVolume`](#directoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mkdir" data-path="mkdir" href="#directoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="directoryvolume-mkdir-path" data-path="mkdir.path" href="#directoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`DirectoryVolume`](#directoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rmdir" data-path="rmdir" href="#directoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="directoryvolume-rmdir-path" data-path="rmdir.path" href="#directoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`DirectoryVolume`](#directoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rename" data-path="rename" href="#directoryvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="directoryvolume-rename-source" data-path="rename.source" href="#directoryvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="directoryvolume-rename-target" data-path="rename.target" href="#directoryvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## 定义与源码注释

```python
class DirectoryVolume(Volume):
    """Project a private host directory. Other processes must not replace its entries during execution."""
    def __init__(
        self,
        root: str | Path,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
        mode: Literal["sync", "bind"] = "sync",
    ): ...

    @property
    def sync_only(self) -> bool:
        """Directory mounts use a staged copy unless explicitly bound."""
        ...

    async def listdir(self, path: str) -> list[VolumeEntry]: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES): ...

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path, content, *, version): ...

    async def unlink(self, path): ...

    async def mkdir(self, path): ...

    async def rmdir(self, path): ...

    async def rename(self, source, target): ...
```

<!-- /api -->
