---
title: FsspecVolume · Python API
pageClass: api-reference api-detail
---

# FsspecVolume {#fsspecvolume}

[Python API](../python) · [卷与文件](../python#卷与文件)

以只读卷接入 Python 中已有的文件系统。见 [fsspec 文件卷](../../volumes/fsspec)。

<!-- api:FsspecVolume -->

类 · `from best_sandbox import FsspecVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/fsspec.py#L14)

**方法索引**　[`__init__`](#fsspecvolume-init) · [`execution_view`](#fsspecvolume-execution-view) · [`list_tree`](#fsspecvolume-list-tree) · [`metadata_sizes`](#fsspecvolume-metadata-sizes) · [`listdir`](#fsspecvolume-listdir) · [`search_candidates`](#fsspecvolume-search-candidates) · [`commit`](#fsspecvolume-commit) · [`unlink`](#fsspecvolume-unlink) · [`rename`](#fsspecvolume-rename) · [`mkdir`](#fsspecvolume-mkdir) · [`rmdir`](#fsspecvolume-rmdir) · [`iterdir`](#fsspecvolume-iterdir) · [`stat`](#fsspecvolume-stat) · [`read`](#fsspecvolume-read) · [`read_range`](#fsspecvolume-read-range)

## 成员与类型

| [`FsspecVolume`](#fsspecvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-capabilities" data-path="capabilities" href="#fsspecvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="fsspecvolume-composable" data-path="composable" href="#fsspecvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="fsspecvolume-sync-only" data-path="sync_only" href="#fsspecvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="fsspecvolume-range-mode" data-path="range_mode" href="#fsspecvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`FsspecVolume`](#fsspecvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-init" data-path="__init__" href="#fsspecvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./fsspecvolume">FsspecVolume</a></code><br><small>构造</small> | 将已有文件系统映射为只读卷。仅用于可信来源，本机目录使用 DirectoryVolume。 |
| <a class="api-member" id="fsspecvolume-init-filesystem" data-path="__init__.filesystem" href="#fsspecvolume-init-filesystem"><code>filesystem</code></a><br><code class="api-type">AbstractFileSystem</code><br><small>参数 · 必填</small> | 宿主提供的受信 fsspec 文件系统对象，需要支持同步接口。凭据只留在宿主。 |
| <a class="api-member" id="fsspecvolume-init-root" data-path="__init__.root" href="#fsspecvolume-init-root"><code>root</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已授权的非空 POSIX 目录前缀，不含协议。具体前缀格式由文件系统决定。 |

## `execution_view`

| [`FsspecVolume`](#fsspecvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-execution-view" data-path="execution_view" href="#fsspecvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`FsspecVolume`](#fsspecvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-list-tree" data-path="list_tree" href="#fsspecvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="fsspecvolume-list-tree-path" data-path="list_tree.path" href="#fsspecvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="fsspecvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#fsspecvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="fsspecvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#fsspecvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`FsspecVolume`](#fsspecvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-metadata-sizes" data-path="metadata_sizes" href="#fsspecvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="fsspecvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#fsspecvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`FsspecVolume`](#fsspecvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-listdir" data-path="listdir" href="#fsspecvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="fsspecvolume-listdir-path" data-path="listdir.path" href="#fsspecvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`FsspecVolume`](#fsspecvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-search-candidates" data-path="search_candidates" href="#fsspecvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="fsspecvolume-search-candidates-path" data-path="search_candidates.path" href="#fsspecvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="fsspecvolume-search-candidates-glob" data-path="search_candidates.glob" href="#fsspecvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="fsspecvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#fsspecvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="fsspecvolume-search-candidates-limit" data-path="search_candidates.limit" href="#fsspecvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `commit`

| [`FsspecVolume`](#fsspecvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-commit" data-path="commit" href="#fsspecvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="fsspecvolume-commit-path" data-path="commit.path" href="#fsspecvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="fsspecvolume-commit-content" data-path="commit.content" href="#fsspecvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="fsspecvolume-commit-version" data-path="commit.version" href="#fsspecvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`FsspecVolume`](#fsspecvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-unlink" data-path="unlink" href="#fsspecvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="fsspecvolume-unlink-path" data-path="unlink.path" href="#fsspecvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`FsspecVolume`](#fsspecvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-rename" data-path="rename" href="#fsspecvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="fsspecvolume-rename-source" data-path="rename.source" href="#fsspecvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="fsspecvolume-rename-target" data-path="rename.target" href="#fsspecvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`FsspecVolume`](#fsspecvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-mkdir" data-path="mkdir" href="#fsspecvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="fsspecvolume-mkdir-path" data-path="mkdir.path" href="#fsspecvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`FsspecVolume`](#fsspecvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-rmdir" data-path="rmdir" href="#fsspecvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="fsspecvolume-rmdir-path" data-path="rmdir.path" href="#fsspecvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `iterdir`

| [`FsspecVolume`](#fsspecvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-iterdir" data-path="iterdir" href="#fsspecvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="fsspecvolume-iterdir-path" data-path="iterdir.path" href="#fsspecvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `stat`

| [`FsspecVolume`](#fsspecvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-stat" data-path="stat" href="#fsspecvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="fsspecvolume-stat-path" data-path="stat.path" href="#fsspecvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`FsspecVolume`](#fsspecvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-read" data-path="read" href="#fsspecvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="fsspecvolume-read-path" data-path="read.path" href="#fsspecvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="fsspecvolume-read-max-bytes" data-path="read.max_bytes" href="#fsspecvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`FsspecVolume`](#fsspecvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="fsspecvolume-read-range" data-path="read_range" href="#fsspecvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 检查文件大小，再按起止偏移读取所需字节。服务端需要真正支持范围读取。 |
| <a class="api-member" id="fsspecvolume-read-range-path" data-path="read_range.path" href="#fsspecvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="fsspecvolume-read-range-offset" data-path="read_range.offset" href="#fsspecvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="fsspecvolume-read-range-length" data-path="read_range.length" href="#fsspecvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```python
class FsspecVolume(Volume):
    """Read a trusted fsspec filesystem through a fixed, nonempty POSIX prefix."""
    def __init__(self, filesystem: AbstractFileSystem, root: str): ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...
```

<!-- /api -->
